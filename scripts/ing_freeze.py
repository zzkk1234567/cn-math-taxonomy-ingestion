#!/usr/bin/env python3
"""一次性固化工具：把 exam-validation/draft_nodes.json 固化成数据模块，并校验固化结果。

只在入库前使用，不属于入库流水线：ing_build.py 运行时不得 import 本文件，
也不得打开草稿文件（草稿入库后不再是权威来源）。

用法（在项目目录下）：
  python scripts/ing_freeze.py --emit [--out-dir DIR] [--draft PATH] [--force]
      读取草稿，在 DIR（默认 scripts/）生成 ing_nodes.py、ing_edges.py 骨架。
      目标文件已存在时拒绝覆盖，除非加 --force（人工补全后的文件不要被冲掉）。
  python scripts/ing_freeze.py --check [--module-dir DIR] [--draft PATH] [--require-reasons]
      逐节点对比数据模块与草稿，只允许白名单内的有意差异，其余差异一律失败。
      --require-reasons：要求所有先修理由都已改写到至少 9 个汉字（任务 1.3 完成后使用）。

白名单（有意差异）：
  节点：grade / semester / chapter（design.md 3.2 节方案表）；
        std_note、sources、以及 PATCHES 等草稿里没有的新增数据不参与对比。
  先修：理由。草稿里汉字不足 9 个的 14 条要改写，cnm_192 的 4 条新边草稿没有理由要补写。
退出码：0 通过；1 有白名单之外的差异；2 输入不可用。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import importlib.util  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT_DRAFT = os.path.join(ROOT, "exam-validation", "draft_nodes.json")

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
MIN_REASON_CJK = 9
# 白名单的规模：草稿里理由不足 9 个汉字的边数，以及 cnm_192 没有理由的新边数
EXPECTED_SHORT_REASONS = 14
EXPECTED_MISSING_REASONS = 4

# 逐节点必须与草稿完全相同的字段
STRICT_FIELDS = ("name", "domain", "type", "description", "mastery_criteria", "diagnostic_question")
# 允许有意改动的字段
WHITELIST_FIELDS = ("grade", "semester", "chapter")
LINK_FIELDS = ("split_of", "gap")  # 对应草稿的 splitOf / gap

EXIT_OK, EXIT_DIFF, EXIT_INPUT = 0, 1, 2


def cjk_count(text) -> int:
    return len(CJK_RE.findall(text or ""))


def say(msg: str = "") -> None:
    print(msg)


# --------------------------------------------------------------------------
# 读草稿
# --------------------------------------------------------------------------
def load_draft(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            draft = json.load(fh)
    except (OSError, ValueError) as exc:
        raise SystemExit_(EXIT_INPUT, "无法读取草稿文件 %s：%s" % (path, exc))
    if not isinstance(draft, dict) or not isinstance(draft.get("nodes"), list):
        raise SystemExit_(EXIT_INPUT, "草稿文件格式不对（缺少 nodes 数组）：%s" % path)
    return draft


class SystemExit_(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def draft_edges(draft: dict) -> list:
    """草稿里的先修边，顺序：各节点自己的 prerequisites，然后 cnm_192 的新先修（草稿没有理由和强度，
    强度按需求 4.2 取 hard，理由留空待补）。返回 (topicId, prerequisiteId, strength, reason) 列表。"""
    edges = []
    for node in draft["nodes"]:
        for pre in node.get("prerequisites", []):
            edges.append((node["id"], pre["id"], pre["strength"], pre.get("reason", "")))
    patch192 = (draft.get("patchExisting") or {}).get("cnm_192") or {}
    for pid in patch192.get("newPrerequisites", []):
        edges.append(("cnm_192", pid, "hard", ""))
    return edges


def draft_patch_standards(draft: dict) -> dict:
    out = {}
    for tid, patch in (draft.get("patchExisting") or {}).items():
        out[tid] = [(s["id"], s["confidence"]) for s in patch.get("standards", [])]
    return out


# --------------------------------------------------------------------------
# --emit
# --------------------------------------------------------------------------
def lit(value) -> str:
    """JSON 字符串字面量同时是合法的 Python 字面量（ensure_ascii=False 保留中文）。"""
    return json.dumps(value, ensure_ascii=False)


def render_nodes(draft: dict) -> str:
    out = [
        '"""16 个草稿节点的数据模块（唯一权威来源）。',
        "",
        "由 ing_freeze.py --emit 从 exam-validation/draft_nodes.json 生成的骨架，之后人工补全：",
        "  - grade / semester / chapter 仍是草稿值，任务 1.2 按 design.md 3.2 节方案表替换；",
        '  - std_note 为空，任务 1.2 给每个节点补一句课标映射说明；',
        "  - sources 暂存草稿的 evidence 原文，任务 1.2 整理成「卷名 + 题号」；",
        "  - PATCHES 只有目标课标，pre / move_to_chapter 等由任务 1.2 补全。",
        '"""',
        "from __future__ import annotations",
        "",
        "import sys",
        "",
        "sys.dont_write_bytecode = True",
        "",
        "NODES = [",
    ]
    for node in draft["nodes"]:
        out.append("    {")
        out.append("        %s: %s," % (lit("draft_id"), lit(node["id"])))
        if "splitOf" in node:
            out.append("        %s: %s," % (lit("split_of"), lit(node["splitOf"])))
        if "gap" in node:
            out.append("        %s: %s," % (lit("gap"), lit(node["gap"])))
        for key in ("name", "domain", "grade", "semester", "chapter", "type", "description"):
            out.append("        %s: %s," % (lit(key), lit(node[key])))
        out.append("        %s: [" % lit("mastery_criteria"))
        for item in node["mastery_criteria"]:
            out.append("            %s," % lit(item))
        out.append("        ],")
        dq = node["diagnostic_question"]
        out.append("        %s: {" % lit("diagnostic_question"))
        for key in dq:
            out.append("            %s: %s," % (lit(key), lit(dq[key])))
        out.append("        },")
        out.append("        %s: [" % lit("standards"))
        for std in node["standards"]:
            out.append("            (%s, %s)," % (lit(std["id"]), lit(std["confidence"])))
        out.append("        ],")
        out.append('        "std_note": "",  # TODO(1.2)')
        out.append("        %s: [" % lit("sources"))
        for ev in node.get("evidence", []):
            out.append("            %s," % lit(ev))
        out.append("        ],")
        out.append("    },")
    out.append("]")
    out.append("")
    out.append("# 已有节点的补丁。post 是目标值；pre（补丁前的字段值）和 move_to_chapter 由任务 1.2 补全。")
    out.append("PATCHES = {")
    for tid, stds in draft_patch_standards(draft).items():
        out.append("    %s: {" % lit(tid))
        out.append('        "pre": {},  # TODO(1.2)')
        out.append('        "post": {')
        out.append("            %s: [" % lit("standards"))
        for sid, conf in stds:
            out.append("                (%s, %s)," % (lit(sid), lit(conf)))
        out.append("            ],")
        out.append("        },")
        out.append("    },")
    out.append("}")
    out.append("")
    return "\n".join(out)


def render_edges(draft: dict) -> str:
    out = [
        '"""47 条新增先修边的数据模块（唯一权威来源）。',
        "",
        "由 ing_freeze.py --emit 从草稿生成的骨架。端点是 draft_ id 或已有的 cnm_xxx。",
        "任务 1.3 改写 14 条不足 9 个汉字的理由，并给 cnm_192 的 4 条新边补理由（reason 现为空串）。",
        '"""',
        "from __future__ import annotations",
        "",
        "import sys",
        "",
        "sys.dont_write_bytecode = True",
        "",
        "# (topicId, prerequisiteId, strength, reason)",
        "EDGES = [",
    ]
    last_child = None
    for child, parent, strength, reason in draft_edges(draft):
        if last_child is not None and child != last_child:
            out.append("")
        last_child = child
        out.append("    (%s, %s, %s, %s)," % (lit(child), lit(parent), lit(strength), lit(reason)))
    out.append("]")
    out.append("")
    return "\n".join(out)


def cmd_emit(args) -> int:
    draft = load_draft(args.draft)
    out_dir = os.path.abspath(args.out_dir)
    targets = {
        os.path.join(out_dir, "ing_nodes.py"): render_nodes(draft),
        os.path.join(out_dir, "ing_edges.py"): render_edges(draft),
    }
    existing = [p for p in targets if os.path.exists(p)]
    if existing and not args.force:
        say("拒绝覆盖已存在的文件（人工补全后的内容会丢失）；确需重新生成请加 --force：")
        for p in existing:
            say("  " + p)
        return EXIT_INPUT
    os.makedirs(out_dir, exist_ok=True)
    for path, text in targets.items():
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        say("已生成 " + path)
    edges = draft_edges(draft)
    hard = sum(1 for e in edges if e[2] == "hard")
    say("节点 %d 个，先修边 %d 条（hard %d、soft %d）" % (len(draft["nodes"]), len(edges), hard, len(edges) - hard))
    return EXIT_OK


# --------------------------------------------------------------------------
# --check
# --------------------------------------------------------------------------
def load_module(path: str, name: str):
    if not os.path.isfile(path):
        raise SystemExit_(EXIT_INPUT, "找不到数据模块：" + path)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:  # 数据模块写坏了也要给出文件名
        raise SystemExit_(EXIT_INPUT, "数据模块 %s 无法导入：%s: %s" % (path, type(exc).__name__, exc))
    return mod


def norm_standards(items) -> list:
    """课标条目可以写成 (id, confidence) 元组，也可以写成带 id / confidence 键的字典。"""
    out = []
    for item in items:
        if isinstance(item, dict):
            out.append((item.get("id"), item.get("confidence")))
        else:
            out.append((item[0], item[1]))
    return out


def check_nodes(draft: dict, nodes: list, errors: list, notes: list) -> None:
    draft_by_id = {n["id"]: n for n in draft["nodes"]}
    ids = [n.get("draft_id") for n in nodes]
    if len(ids) != len(set(ids)):
        dup = sorted({i for i in ids if ids.count(i) > 1}, key=str)
        errors.append("节点：draft_id 重复 %s" % dup)
    missing = sorted(set(draft_by_id) - set(ids))
    extra = sorted(set(ids) - set(draft_by_id), key=str)
    if missing:
        errors.append("节点：数据模块缺少草稿节点 %s" % missing)
    if extra:
        errors.append("节点：数据模块多出草稿里没有的节点 %s" % extra)

    whitelisted = {f: 0 for f in WHITELIST_FIELDS}
    for node in nodes:
        did = node.get("draft_id")
        src = draft_by_id.get(did)
        if src is None:
            continue
        for field in STRICT_FIELDS:
            if node.get(field) != src.get(field):
                errors.append("节点 %s：字段 %s 与草稿不同\n    数据模块：%r\n    草稿：    %r"
                              % (did, field, node.get(field), src.get(field)))
        got = norm_standards(node.get("standards", []))
        want = [(s["id"], s["confidence"]) for s in src["standards"]]
        if got != want:
            errors.append("节点 %s：standards 的 id / confidence 与草稿不同\n    数据模块：%r\n    草稿：    %r"
                          % (did, got, want))
        want_links = {"split_of": src.get("splitOf"), "gap": src.get("gap")}
        for field in LINK_FIELDS:
            if node.get(field) != want_links[field]:
                errors.append("节点 %s：%s 与草稿不同（数据模块 %r，草稿 %r）"
                              % (did, field, node.get(field), want_links[field]))
        for field in WHITELIST_FIELDS:
            if node.get(field) != src.get(field):
                whitelisted[field] += 1
    notes.append("白名单内的节点差异：grade %d 个、semester %d 个、chapter %d 个"
                 % (whitelisted["grade"], whitelisted["semester"], whitelisted["chapter"]))


def check_patches(draft: dict, patches, errors: list) -> None:
    want = draft_patch_standards(draft)
    if not isinstance(patches, dict):
        errors.append("补丁：ing_nodes.PATCHES 缺失或不是字典")
        return
    for tid, stds in want.items():
        patch = patches.get(tid)
        if not isinstance(patch, dict):
            errors.append("补丁 %s：数据模块里没有这个补丁" % tid)
            continue
        got = norm_standards((patch.get("post") or {}).get("standards", []))
        if got != stds:
            errors.append("补丁 %s：post.standards 与草稿不同\n    数据模块：%r\n    草稿：    %r" % (tid, got, stds))
    for tid in patches:
        if tid not in want:
            errors.append("补丁 %s：草稿里没有这个补丁" % tid)


def check_edges(draft: dict, edges: list, require_reasons: bool, errors: list, notes: list) -> None:
    want = {}
    for child, parent, strength, reason in draft_edges(draft):
        want[(child, parent)] = (strength, reason)
    short = [k for k, (_, r) in want.items() if r and cjk_count(r) < MIN_REASON_CJK]
    missing = [k for k, (_, r) in want.items() if not (r or "").strip()]
    if len(short) != EXPECTED_SHORT_REASONS or len(missing) != EXPECTED_MISSING_REASONS:
        errors.append("白名单前提不成立：草稿里理由不足 %d 个汉字的有 %d 条（应为 %d），没有理由的有 %d 条（应为 %d）"
                      % (MIN_REASON_CJK, len(short), EXPECTED_SHORT_REASONS, len(missing), EXPECTED_MISSING_REASONS))
    allowed_reason_change = set(short) | set(missing)

    got = {}
    for i, edge in enumerate(edges):
        if not (isinstance(edge, (tuple, list)) and len(edge) == 4):
            errors.append("先修边 #%d：应为 (topicId, prerequisiteId, strength, reason) 四元组，实际 %r" % (i, edge))
            continue
        child, parent, strength, reason = edge
        key = (child, parent)
        if key in got:
            errors.append("先修边：%s ← %s 重复" % key)
        got[key] = (strength, reason)

    for key in sorted(set(want) - set(got)):
        errors.append("先修边：数据模块缺少 %s ← %s" % key)
    for key in sorted(set(got) - set(want)):
        errors.append("先修边：数据模块多出草稿里没有的 %s ← %s" % key)

    changed = 0
    pending = []
    for key in sorted(set(want) & set(got)):
        w_strength, w_reason = want[key]
        g_strength, g_reason = got[key]
        if g_strength != w_strength:
            errors.append("先修边 %s ← %s：strength 与草稿不同（数据模块 %r，草稿 %r）" % (key + (g_strength, w_strength)))
        if g_reason != w_reason:
            if key in allowed_reason_change:
                changed += 1
                if not (g_reason or "").strip():
                    errors.append("先修边 %s ← %s：理由被改成了空" % key)
            else:
                errors.append("先修边 %s ← %s：理由与草稿不同，但这条不在白名单内\n    数据模块：%r\n    草稿：    %r"
                              % (key + (g_reason, w_reason)))
        if cjk_count(g_reason) < MIN_REASON_CJK:
            pending.append(key)

    hard = sum(1 for v in got.values() if v[0] == "hard")
    notes.append("先修边：数据模块 %d 条（hard %d、soft %d），草稿 %d 条"
                 % (len(got), hard, len(got) - hard, len(want)))
    notes.append("白名单内的理由改动：已改 %d / %d 条（14 条过短 + 4 条缺失）" % (changed, len(allowed_reason_change)))
    notes.append("仍不足 %d 个汉字的理由：%d 条" % (MIN_REASON_CJK, len(pending)))
    if require_reasons and pending:
        for key in pending:
            errors.append("先修边 %s ← %s：理由汉字数不足 %d（--require-reasons）：%r"
                          % (key + (MIN_REASON_CJK, got[key][1])))


def cmd_check(args) -> int:
    draft = load_draft(args.draft)
    module_dir = os.path.abspath(args.module_dir)
    nodes_mod = load_module(os.path.join(module_dir, "ing_nodes.py"), "_ing_freeze_nodes")
    edges_mod = load_module(os.path.join(module_dir, "ing_edges.py"), "_ing_freeze_edges")
    nodes = getattr(nodes_mod, "NODES", None)
    edges = getattr(edges_mod, "EDGES", None)
    if not isinstance(nodes, list):
        raise SystemExit_(EXIT_INPUT, "ing_nodes.py 里没有 NODES 列表")
    if not isinstance(edges, list):
        raise SystemExit_(EXIT_INPUT, "ing_edges.py 里没有 EDGES 列表")

    errors, notes = [], []
    check_nodes(draft, nodes, errors, notes)
    check_patches(draft, getattr(nodes_mod, "PATCHES", None), errors)
    check_edges(draft, edges, args.require_reasons, errors, notes)

    for line in notes:
        say(line)
    if errors:
        say("")
        say("发现 %d 处白名单之外的差异：" % len(errors))
        for line in errors:
            say("  - " + line)
        return EXIT_DIFF
    say("固化检查通过：节点 %d 个，除白名单内的有意差异外与草稿一致" % len(nodes))
    return EXIT_OK


# --------------------------------------------------------------------------
def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="一次性固化工具：草稿 → 数据模块骨架，并校验等价")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--emit", action="store_true", help="生成 ing_nodes.py / ing_edges.py 骨架")
    mode.add_argument("--check", action="store_true", help="对比数据模块与草稿")
    parser.add_argument("--draft", default=DEFAULT_DRAFT, help="草稿文件路径（默认 exam-validation/draft_nodes.json）")
    parser.add_argument("--out-dir", default=HERE, help="--emit 的输出目录（默认 scripts/）")
    parser.add_argument("--module-dir", default=HERE, help="--check 读取数据模块的目录（默认 scripts/）")
    parser.add_argument("--force", action="store_true", help="--emit 时允许覆盖已存在的文件")
    parser.add_argument("--require-reasons", action="store_true", help="--check 时要求所有理由已改写到至少 9 个汉字")
    args = parser.parse_args(argv)
    try:
        return cmd_emit(args) if args.emit else cmd_check(args)
    except SystemExit_ as exc:
        say(exc.message)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
