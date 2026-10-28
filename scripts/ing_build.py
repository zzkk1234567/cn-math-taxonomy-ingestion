# -*- coding: utf-8 -*-
"""draft-nodes-ingestion 入口：把 16 个草稿节点、47 条先修边、2 处课标补丁、64 道新题并入 data/。

流水线 S0–S6（任务 5.1）：加载、静态检查、预检、剥离、布局与编号、组装、全部检查、对象比较、干跑与报告。
S7–S10（任务 5.2）：事务式写回 `write_transaction`（备份 -> 同目录临时文件 + os.replace 依次替换 -> 回读校验 -> 失败按相反顺序恢复）
与附带更新 `post_update`（草稿 meta、build_primary.py、sw.js、批次副本、入库说明的自动区块）。

命令行（在 cn-math-taxonomy 目录下，PowerShell）：
    python scripts/ing_build.py --dry-run          完整检查并打印报告，不创建、不修改任何文件
    python scripts/ing_build.py --partial          开发用：只检查节点 / 边 / 补丁（已写好的题只做逐题检查），永不写盘
    python scripts/ing_build.py --facts            把报告以 JSON 写到标准输出（供文档引用），永不写盘；可与 --partial 合用
    python scripts/ing_build.py --emit-batch 路径   开发用：把已写好的题按临时 Id_Map 写成批次文件（JSON 数组）后退出，不碰 data/
    python scripts/ing_build.py record-second-pass 把第二遍复核的结果记成 data/second_pass_log.json 的第 F 轮（实现在 ing_review.py）
    python scripts/ing_build.py                    正式入库：检查全部通过后调用 write_transaction

退出码：0 成功（含干跑通过）；1 候选数据未通过检查；2 输入不可用；3 写入失败（回滚后）。
所有检查完毕后统一报告问题，不遇到第一个就退出。

对 design 未明确之处的约定（实现时做的决定）：
  A1  “输入不可用”（退出码 2）只指：数据文件 / 课标文件 / sw.js / build_primary.py / 草稿文件缺失或不可读、
      JSON 非法、数据模块 import 失败。其余一切检查不通过（含数据模块里节点数不是 16、边数不是 47、
      PRE_STATE 与现状不符、cnm_316–331 被占用、完整模式缺少 ing_q*.py）都是退出码 1，
      这样“边数改成 46”之类的负向测试得到退出码 1 与对应的需求编号（design 的错误表把其中一部分归到 2，这里以任务要求为准）。
  A2  --partial / --facts / --emit-batch 永不写盘；--facts 的 stdout 只有一份 JSON，人读文字与问题清单走 stderr。
  A3  --partial 时：题目相关的“预期”（题数、数学题数）标记为“跳过”；已有的题仍做逐题规则、q1 对应、verify 求值检查，
      但不做 64 题总数、advanced ≤ 16、numeric+choice ≥ 58 这类批次总量检查；每个有题的节点仍须恰 4 题。
      完整模式缺少任何 ing_q1–q4.py / ing_figs.py 时报一条 R6.1 问题（列出缺的文件）并跳过题目检查（不再逐题刷屏）。
  A4  新题键序：id, topicId, difficulty, type, prompt, choices, answer, accept, unordered, explanation, verify,
      fixed_from_source, figure, hideChoiceText（choices 在 answer 前同 design 7.8 与最新批次；accept / unordered 在
      explanation 前同现有多数题；figure 放最后同现有全部带图题），其余未知键按原顺序排在最后，由 validate 报“未知字段”。
  A5  新边写入顺序：按本点（topicId）在候选 topics 数组中的位置，再按数据模块里的先后（design 5.1），追加在已有边之后。
  A6  先修子图规模与设计预期表不一致、冗余边 A / B 表条数与 2 / 7 不一致只给出警告，不当作失败
      （它们是回归锚点，不在需求验收数字之内）；“预期 vs 实际”表里的数字不一致才退出 1。
  A7  --emit-batch 拒绝写进 <root>/data 之下；入库前 verify_questions.py --file 会报“topicId 不存在”的格式错误
      （topics.json 里还没有新节点），只看 MISMATCH 行即可。
  任务 5.2 的约定：
  B1  写入计划只包含“内容会变”的文件：目标字节与磁盘字节相同的文件不备份、不写（所以二次运行什么都不写，
      退出 0，三个数据文件与附带文件的字节与第一次运行后完全相同）。
  B2  写入顺序：questions -> dependencies -> topics（数据文件，写完立刻回读：重载磁盘、重做 diff_worlds / draft_ 扫描 /
      总数核对 / 与预期字节逐字节比较），然后 build_primary.py -> sw.js -> data/_qbatches/exam_method.json ->
      docs/exam-method-nodes.md -> exam-validation/draft_nodes.json（草稿最后）。全部写完再回读一次附带文件，
      并确认受保护文件（课标文件、exam-heat.json、build_heat.js、5 份 *_mapping.json）的 SHA-256 与写入前相同。
  B3  备份目录 tempfile.mkdtemp(prefix="ing_backup_")：每个将被写入的文件一份 <序号>_<文件名>.orig（原本不存在的文件只在
      manifest.json 里记 existed=false），写入前打印路径；成功与失败后都保留目录（只含单个文件，请手动清理），
      回滚不使用任何递归删除：原本不存在的文件只删这一个文件，为写它而新建的空目录用 os.rmdir。
  B4  回滚恢复用独立的 _restore_write（同目录临时文件 + os.replace），不经过可注入的 _atomic_write / _replace，
      所以测试把第 k 次写入打成失败时，恢复本身不会被同一个注入点拦住；磁盘字节已等于备份的文件不重写。
  B5  失败注入点（供属性测试 monkeypatch）：模块级 _atomic_write(path, data)、_replace(src, dst)、_verify_written(ctx)。
  B6  “附带文件预检失败”（目标格式不符、自动区块缺失）归为退出码 1（一个字节都没写）；入库说明文档本身缺失归为退出码 2。
  B7  S10 报告沿用 render_text，抬头换成“入库报告（已写入）”，并列出写入 / 未变化的文件和备份目录。
"""
import sys

sys.dont_write_bytecode = True  # 在 import 任何其他模块之前设置：不在 scripts/ 下留下 __pycache__（干跑不创建文件）

import argparse
import copy
import glob
import hashlib
import importlib.util
import json
import os
import re
import tempfile
from collections import Counter
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import ing_lib as L  # noqa: E402
from ing_lib import Problem, InputError  # noqa: E402

# ==========================================================================
# 常量
# ==========================================================================

# 预期数字（Requirement 4.9 / 4.11 / 5.5 / 11.7 / 13.2；design“入库后预期数字”）：key -> (入库前, 入库后)
EXPECTED = {
    "topics": (2222, 2238),
    "edges": (3453, 3500),
    "questions": (9035, 9099),
    "math_topics": (827, 843),
    "junior_topics": (315, 331),
    "math_edges": (1364, 1411),
    "math_questions": (3455, 3519),
    "math_hard": (1162, 1201),
    "math_soft": (202, 210),
    "all_hard": (1943, 1982),
    "all_soft": (1510, 1518),
    "standards_nonempty": (2220, 2238),
    "standards_total": (2222, 2238),
    "mapping_exact": (1144, 1144),
    "mapping_inferred": (1322, 1366),
}
EXPECTED_HARD_ADDED = 39
EXPECTED_SOFT_ADDED = 8
EXPECTED_MAPPING_ADDED = 44          # 映射 +44，全为 inferred（exact 增量 0）
EXPECTED_VOLUMES_AFTER = {"七上": 61, "七下": 58, "八上": 59, "八下": 61, "九上": 55, "九下": 37}
# partial 模式下标记为“跳过”的“入库后”项（题目相关）
SKIP_IN_PARTIAL = frozenset({"questions", "math_questions"})
# 预期 vs 实际 表项 -> 失败时的需求编号
EXPECTED_CODE = {
    "edges": "R4.11", "math_edges": "R4.11", "hard_added": "R4.9", "soft_added": "R4.9",
    "topics": "R13.2", "questions": "R13.2", "math_topics": "R11.8", "junior_topics": "R11.8",
    "math_questions": "R11.8", "math_hard": "R4.9", "math_soft": "R4.9", "all_hard": "R4.9", "all_soft": "R4.9",
    "standards_nonempty": "R5.5", "standards_total": "R5.5", "mapping_exact": "R5.5", "mapping_inferred": "R5.5",
    "mapping_added": "R5.5",
}
# 设计阶段按草稿边算出的先修子图规模（回归锚点，design 9.4）
EXPECTED_SUBGRAPH = {
    "cnm_316": 180, "cnm_317": 171, "cnm_318": 176, "cnm_319": 144, "cnm_320": 195, "cnm_321": 169,
    "cnm_322": 242, "cnm_323": 135, "cnm_324": 225, "cnm_325": 157, "cnm_326": 162, "cnm_327": 181,
    "cnm_328": 182, "cnm_329": 223, "cnm_330": 199, "cnm_331": 239, "cnm_192": 278,
}
EXPECTED_REDUNDANT_A = 2
EXPECTED_REDUNDANT_B = 7

# 课标补丁的目标（Requirement 5.3）
PATCH_STANDARDS = {
    "cnm_192": ("cms-2022:4.GG.60", "cms-2022:4.GG.35", "cms-2022:4.GG.43"),
    "cnm_130": ("cms-2022:4.GG.26", "cms-2022:4.GG.57"),
}
# 固定册次（Requirement 2.3）：draft_192c 必须是九下
FIXED_VOLUMES = {"draft_192c": (9, "下")}

# 新节点 chapter 的节部分允许值（Requirement 3.5）
SECTION_OK = ("综合", "综合应用（补充课题，非已核实的教材栏目）")

TOPIC_KEYS = ("name", "domain", "grade", "semester", "chapter", "type", "description",
              "mastery_criteria", "diagnostic_question", "standards")
NODE_REQUIRED = ("draft_id",) + TOPIC_KEYS
QUESTION_KEY_ORDER = ("id", "topicId", "difficulty", "type", "prompt", "choices", "answer", "accept", "unordered",
                      "explanation", "verify", "fixed_from_source", "figure", "hideChoiceText")
MIN_REASON_CJK = 9                      # design D9：先修理由至少 9 个汉字
DATA_MODULES = ("ing_nodes.py", "ing_edges.py")
Q_MODULES = ("ing_q1.py", "ing_q2.py", "ing_q3.py", "ing_q4.py", "ing_figs.py")
GRADE_CH = {7: "七", 8: "八", 9: "九"}

# 附带文件（相对仓库根，用 / 分隔）
BUILD_PRIMARY_REL = "scripts/build_primary.py"
SW_REL = "sw.js"
BATCH_REL = "data/_qbatches/exam_method.json"
DOC_REL = "docs/exam-method-nodes.md"
DRAFT_REL = "exam-validation/draft_nodes.json"
# 入库说明里由脚本整体替换的自动区块名（骨架里的标记必须恰好是这些名字；缺失 -> R12.7，不自动新建）
AUTO_BLOCKS = ("idmap", "gaps", "sources", "subgraph", "redundancy", "numbers")
# 入库前后哈希必须不变的文件（Requirement 5.7、10.1）
PROTECTED_RELS = ("data/cn-curriculum-standards.json", "data/exam-heat.json", "exam-validation/build_heat.js")
PROTECTED_GLOBS = ("exam-validation/*_mapping.json",)


# ==========================================================================
# 小工具
# ==========================================================================

def _emit(msg="", stream=None):
    print(msg, file=stream if stream is not None else sys.stdout)


def _rel(path, root):
    try:
        return os.path.relpath(path, root).replace("\\", "/")
    except ValueError:
        return path


def _read_text(path, rel):
    """读文本文件（UTF-8）；失败抛 InputError（退出码 2），message 含文件名。"""
    try:
        with open(path, "rb") as f:
            return f.read().decode("utf-8")
    except OSError as e:
        raise InputError("%s：无法读取（%s）" % (rel, e.strerror or e), [path])
    except UnicodeDecodeError as e:
        raise InputError("%s：不是合法的 UTF-8（%s）" % (rel, e), [path])


def _by_id(items):
    out = {}
    for t in items:
        out.setdefault(t.get("id"), t)
    return out


def _is_math_id(x):
    return str(x).startswith("cnm_")


# ==========================================================================
# S0：加载输入
# ==========================================================================

def load_standards(root):
    """data/cn-curriculum-standards.json -> {id: item}。缺失 / 非法抛 InputError（退出码 2）。只读。"""
    rel = "data/cn-curriculum-standards.json"
    path = os.path.join(root, *rel.split("/"))
    text = _read_text(path, rel)
    try:
        obj = json.loads(text)
    except ValueError as e:
        raise InputError("%s：不是合法的 JSON（%s）" % (rel, e), [path])
    items = L.std_items_from_file(obj)
    if not isinstance(items, dict) or not items:
        raise InputError("%s：找不到 items 数组" % rel, [path])
    return items


def read_aux(root):
    """预检要看的文本文件：build_primary.py、sw.js 的内容；草稿文件只检查存在性（不读内容）。缺失抛 InputError。"""
    aux = SimpleNamespace()
    aux.build_primary = _read_text(os.path.join(root, "scripts", "build_primary.py"), "scripts/build_primary.py")
    aux.sw = _read_text(os.path.join(root, "sw.js"), "sw.js")
    draft = os.path.join(root, "exam-validation", "draft_nodes.json")
    if not os.path.isfile(draft):
        raise InputError("exam-validation/draft_nodes.json：文件不存在（只检查存在性，运行时不读取其内容）", [draft])
    aux.draft_path = draft
    return aux


def _load_module(path, name):
    """按文件路径加载一个数据模块（每次重新执行，不写字节码，不注册到 sys.modules）。"""
    sp = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod


def resolve_spec(spec, partial):
    """得到数据规格 SimpleNamespace(NODES, PATCHES, LAYOUT, EDGES, QUESTIONS, missing, dir)。

    spec 为 None：从 scripts/ 目录加载；为路径字符串：从该目录加载；为带 NODES 等属性的对象：原样使用。
    返回 (spec, problems, fatal)。数据模块缺失 / import 失败抛 InputError（退出码 2）；
    ing_q*.py / ing_figs.py 缺失：partial 时忽略，完整模式记 missing（由调用方报 R6.1 问题）。
    fatal=True 表示静态结构不对，后面的组装无法继续。
    """
    if spec is not None and not isinstance(spec, (str, os.PathLike)):
        s = SimpleNamespace(NODES=getattr(spec, "NODES"), PATCHES=getattr(spec, "PATCHES"),
                            LAYOUT=getattr(spec, "LAYOUT"), EDGES=getattr(spec, "EDGES"),
                            QUESTIONS=getattr(spec, "QUESTIONS", {}) or {},
                            missing=list(getattr(spec, "missing", []) or []), dir="（内存对象）")
        probs, fatal = static_checks(s)
        return s, probs, fatal

    d = os.path.abspath(spec) if spec is not None else HERE
    errs, mods = [], {}
    for fn in DATA_MODULES:
        p = os.path.join(d, fn)
        if not os.path.isfile(p):
            errs.append("%s：数据模块不存在" % fn)
    if errs:
        raise InputError("；".join(errs), [os.path.join(d, fn) for fn in DATA_MODULES])

    saved_path = list(sys.path)
    sys.path.insert(0, d)           # q 模块里的 `import ing_figs` 从 spec 目录找
    sys.modules.pop("ing_figs", None)
    try:
        try:
            nodes_mod = _load_module(os.path.join(d, "ing_nodes.py"), "ing_spec_nodes")
            edges_mod = _load_module(os.path.join(d, "ing_edges.py"), "ing_spec_edges")
        except Exception as e:  # noqa: BLE001 —— 数据模块无法 import 一律归为输入不可用
            raise InputError("数据模块无法加载：%s: %s" % (type(e).__name__, e), [])
        questions, missing = {}, []
        dup_problems = []
        for fn in Q_MODULES:
            p = os.path.join(d, fn)
            if not os.path.isfile(p):
                missing.append(fn)
                continue
            if fn == "ing_figs.py":
                continue
            try:
                m = _load_module(p, "ing_spec_" + fn[:-3])
            except Exception as e:  # noqa: BLE001
                raise InputError("%s 无法加载：%s: %s" % (fn, type(e).__name__, e), [p])
            q = getattr(m, "QUESTIONS", None)
            if not isinstance(q, dict):
                raise InputError("%s 缺少 QUESTIONS 字典（以 draft_id 为键）" % fn, [p])
            for k, v in q.items():
                if k in questions:
                    dup_problems.append(Problem("R6.1", k, "draft_id 在多个题目模块里重复出现（%s）" % fn))
                    continue
                questions[k] = v
    finally:
        sys.path[:] = saved_path
        sys.modules.pop("ing_figs", None)

    s = SimpleNamespace(NODES=nodes_mod.NODES, PATCHES=nodes_mod.PATCHES, LAYOUT=nodes_mod.LAYOUT,
                        EDGES=edges_mod.EDGES, QUESTIONS=questions, missing=missing, dir=d)
    probs, fatal = static_checks(s)
    return s, dup_problems + probs, fatal


def static_checks(s):
    """数据模块的静态检查：16 个节点、draft_id 唯一、必填字段、边 / 题的形状。返回 (problems, fatal)。

    边数 47（39 hard + 8 soft）与 64 题的数量检查放在 check_candidate 里调 check_edge_structure / batch_rules，
    这里不重复产生同样的问题。
    """
    out, fatal = [], False
    nodes = s.NODES
    if not isinstance(nodes, (list, tuple)) or not all(isinstance(n, dict) for n in nodes):
        return [Problem("R1.8", "ing_nodes.NODES", "NODES 必须是由字典组成的列表")], True
    if len(nodes) != L.NEW_NODE_COUNT:
        out.append(Problem("R1.8", "ing_nodes.NODES", "草稿节点数应为 %d，实际 %d" % (L.NEW_NODE_COUNT, len(nodes))))
        fatal = True
    seen, dups = set(), []
    for n in nodes:
        d = n.get("draft_id")
        if not (isinstance(d, str) and d.startswith("draft_")):
            out.append(Problem("R1.8", str(d), "节点缺少以 draft_ 开头的 draft_id"))
            fatal = True
        elif d in seen and d not in dups:
            dups.append(d)
        seen.add(d)
    if dups:
        out.append(Problem("R1.8", "、".join(dups), "draft_id 重复"))
        fatal = True
    for n in nodes:
        miss = [k for k in NODE_REQUIRED if k not in n]
        if miss:
            out.append(Problem("R3.1", str(n.get("draft_id")), "节点缺少字段：" + "、".join(miss)))
            fatal = True
            continue
        sts = n["standards"]
        if not (isinstance(sts, (list, tuple)) and all(isinstance(x, (list, tuple, dict)) and
                                                       (len(x) >= 2 if not isinstance(x, dict) else True)
                                                       for x in sts)):
            out.append(Problem("R5.8", str(n.get("draft_id")), "standards 必须是 (id, confidence) 元组的列表"))
            fatal = True

    p = s.PATCHES
    if not isinstance(p, dict) or not all(isinstance(v, dict) and isinstance(v.get("pre"), dict) and
                                          isinstance(v.get("post"), dict) for v in p.values()):
        out.append(Problem("R5.3", "ing_nodes.PATCHES", "PATCHES 必须是 {节点 id: {pre, post}} 的字典"))
        fatal = True
    elif set(p) != set(PATCH_STANDARDS):
        out.append(Problem("R5.3", "ing_nodes.PATCHES", "补丁节点应恰为 %s，实际 %s"
                           % ("、".join(sorted(PATCH_STANDARDS)), "、".join(sorted(p)) or "无")))
    if not isinstance(s.LAYOUT, dict):
        out.append(Problem("R3.7", "ing_nodes.LAYOUT", "LAYOUT 必须是字典"))
        fatal = True

    edges = s.EDGES
    if not (isinstance(edges, (list, tuple)) and all(isinstance(e, (list, tuple)) and len(e) == 4 and
                                                     all(isinstance(x, str) for x in e) for e in edges)):
        out.append(Problem("R4.10", "ing_edges.EDGES", "EDGES 必须是 (本点, 先修, strength, reason) 四个字符串的元组列表"))
        fatal = True
    if not (isinstance(s.QUESTIONS, dict) and all(isinstance(v, (list, tuple)) and all(isinstance(q, dict) for q in v)
                                                  for v in s.QUESTIONS.values())):
        out.append(Problem("R6.1", "QUESTIONS", "QUESTIONS 必须是 {draft_id: [题字典, …]}"))
        fatal = True
    elif not fatal:
        unknown = sorted(set(s.QUESTIONS) - seen)
        if unknown:
            out.append(Problem("R6.1", "、".join(unknown), "题目数据的 draft_id 不在 NODES 里"))
    return out, fatal


# ==========================================================================
# 预检
# ==========================================================================

def preflight(world, spec, aux):
    """预检（Requirement 1.7、8.14）：返回 [Problem]。

    1. 每个补丁节点的现状要么是补丁前（PRE_STATE），要么是补丁后（二次运行）；两者都不是 -> R8.14。
    2. cnm_316–331：全不存在，或全部存在且名称与数据模块一致（本脚本上次写入的）；否则 R1.7 并列出被占用的 id。
    3. build_primary.py 里找得到初中知识点数校验（315 或 331）；sw.js 的 VERSION 是 v3 或 v4。
    """
    out = []
    byid = _by_id(world["topics"].obj)

    for tid, patch in spec.PATCHES.items():
        cur = byid.get(tid)
        if cur is None:
            out.append(Problem("R8.14", tid, "补丁目标节点不在 topics.json 中"))
            continue
        try:
            reverted = L.revert_patch(cur, patch["pre"])
            if reverted == cur:
                continue                                   # 补丁前状态
            if L.apply_patch(reverted, patch) == cur:
                continue                                   # 已入库状态（strip_own 会还原）
        except Exception as e:  # noqa: BLE001
            out.append(Problem("R8.14", tid, "无法比较补丁状态：%s: %s" % (type(e).__name__, e)))
            continue
        pre_t = L.revert_patch(cur, patch["pre"])
        post_t = L.apply_patch(pre_t, patch)
        fields = sorted(set(patch["pre"]) | {k for k in patch["post"] if k != "std_note"})
        diff = [f for f in fields if cur.get(f) != pre_t.get(f) and cur.get(f) != post_t.get(f)]
        out.append(Problem("R8.14", tid, "现状既不是补丁前（PRE_STATE）也不是补丁后的状态，不能安全覆盖；"
                           "现状与两者都不符的字段：%s" % ("、".join(diff) or "（整体）")))

    names = {n["draft_id"]: n["name"] for n in spec.NODES if isinstance(n, dict) and "name" in n}
    spec_names = sorted(names.values())
    present = [i for i in sorted(L.OWN_IDS) if i in byid]
    if present:
        if len(present) != len(L.OWN_IDS):
            missing = [i for i in sorted(L.OWN_IDS) if i not in byid]
            out.append(Problem("R1.7", "、".join(present),
                               "cnm_316–cnm_331 部分被占用（已有 %d 个，缺 %s），不是本脚本上次写入的完整结果：%s"
                               % (len(present), "、".join(missing),
                                  "；".join("%s(%s)" % (i, byid[i].get("name")) for i in present))))
        else:
            have = sorted(byid[i].get("name") for i in present)
            if have != spec_names:
                bad = [i for i in present if byid[i].get("name") not in spec_names]
                out.append(Problem("R1.7", "、".join(bad) or "cnm_316–cnm_331",
                                   "cnm_316–cnm_331 已存在，但名称与数据模块不一致，不是本脚本上次写入的：%s"
                                   % "；".join("%s(%s)" % (i, byid[i].get("name")) for i in (bad or present))))

    for fn, label in ((lambda: L.replace_build_primary_count(aux.build_primary), "build_primary.py"),
                      (lambda: L.replace_sw_version(aux.sw), "sw.js")):
        try:
            fn()
        except Problem as p:
            out.append(p)
    return out


# ==========================================================================
# S2–S4：布局与编号、组装候选数据
# ==========================================================================

def layout_order(spec):
    """按 LAYOUT 排列 NODES（章内顺序即新 id 的分配顺序）。返回 (节点列表, [Problem])。

    检查：LAYOUT 的键能解析成“册 第N章 章名”；每个节点恰出现一次且其 chapter 属于所列的章；
    LAYOUT 里被迁入的已有节点（cnm_192）必须是带 move_to_chapter 的补丁节点，且目标章一致（R3.7）。
    """
    problems = []
    nodes = {n["draft_id"]: n for n in spec.NODES}
    moved = {tid: p for tid, p in spec.PATCHES.items() if "move_to_chapter" in p}
    ordered, seen = [], set()
    for key, items in spec.LAYOUT.items():
        parts = tuple(str(key).split(" "))
        if len(parts) != 3:
            problems.append(Problem("R3.7", str(key), "LAYOUT 的键应写成“册 第N章 章名”"))
            continue
        for x in items:
            if x in seen:
                problems.append(Problem("R3.7", str(x), "LAYOUT 中重复出现"))
                continue
            seen.add(x)
            if x in nodes:
                got = L.parse_chapter(nodes[x]["chapter"])
                if got is None or got[:3] != parts:
                    problems.append(Problem("R3.7", x, "节点 chapter(%r) 不属于 LAYOUT 里列的章 %r" % (nodes[x]["chapter"], key)))
                ordered.append(nodes[x])
            elif x in moved:
                got = L.parse_chapter(moved[x]["post"].get("chapter"))
                if got is None or got[:3] != parts:
                    problems.append(Problem("R3.7", x, "迁入节点的目标章(%r) 不属于 LAYOUT 里列的章 %r"
                                            % (moved[x]["post"].get("chapter"), key)))
            else:
                problems.append(Problem("R3.7", str(x), "LAYOUT 里列出的节点既不是草稿节点也不是迁移节点"))
    for d, n in nodes.items():
        if d not in seen:
            problems.append(Problem("R3.7", d, "节点没有出现在 LAYOUT 里"))
            ordered.append(n)
    for tid in moved:
        if tid not in seen:
            problems.append(Problem("R3.7", tid, "迁移节点没有出现在 LAYOUT 里"))
    return ordered, problems


def clean_topic(n, nid):
    """草稿节点 -> 写入 topics.json 的对象：去掉 draft_id / split_of / gap / std_note / sources / prerequisites，
    字段与键序同 cnm_314：id, name, domain, grade, semester, chapter, type, description, mastery_criteria,
    diagnostic_question, external, standards（带 note）。"""
    return {
        "id": nid,
        "name": n["name"],
        "domain": n["domain"],
        "grade": n["grade"],
        "semester": n["semester"],
        "chapter": n["chapter"],
        "type": n["type"],
        "description": n["description"],
        "mastery_criteria": list(n["mastery_criteria"]),
        "diagnostic_question": copy.deepcopy(n["diagnostic_question"]),
        "external": False,
        "standards": L.make_standards(n["standards"], n.get("std_note")),
    }


def order_question(d):
    """按 QUESTION_KEY_ORDER 排键，未知键保持原顺序排在最后。"""
    keys = [k for k in QUESTION_KEY_ORDER if k in d] + [k for k in d if k not in QUESTION_KEY_ORDER]
    return {k: d[k] for k in keys}


def materialize(st, spec):
    """S3 + S4：布局、分配 id、组装 topics / edges / questions / 补丁。返回 (cand, problems)。

    cand 为 None 表示布局无法继续（章不存在等）。st 是 strip_own 的返回值；不修改入参，不碰磁盘。
    """
    problems = []
    nodes, lp = layout_order(spec)
    problems += lp

    moved = [L.apply_patch(t, spec.PATCHES[t["id"]]) for t in st.moved]
    try:
        layout = L.plan_layout(st.topics, nodes, moved)
        id_map = L.assign_ids(layout)
    except Problem as p:
        problems.append(p)
        return None, problems

    moved_ids = {t["id"] for t in moved}
    topics, new_nodes = [], []     # new_nodes: [(draft_node, 正式 id)]，数组顺序
    for t in layout:
        if "draft_id" in t:
            nid = id_map[t["draft_id"]]
            topics.append(clean_topic(t, nid))
            new_nodes.append((t, nid))
        elif t["id"] in spec.PATCHES and t["id"] not in moved_ids:
            topics.append(L.apply_patch(t, spec.PATCHES[t["id"]]))
        else:
            topics.append(t)

    pos = {t["id"]: i for i, t in enumerate(topics)}
    far = len(topics) + 1
    indexed = []
    for i, (c, p, s, r) in enumerate(spec.EDGES):
        indexed.append((pos.get(id_map.get(c, c), far), i, {
            "topicId": id_map.get(c, c), "prerequisiteId": id_map.get(p, p), "strength": s, "reason": r}))
    new_edges = [e for _, _, e in sorted(indexed, key=lambda x: (x[0], x[1]))]

    raw_q = []
    for n, nid in new_nodes:
        for k, q in enumerate(spec.QUESTIONS.get(n["draft_id"], []), 1):
            if "id" in q or "topicId" in q:
                problems.append(Problem("R6.9", "%s_q%d" % (nid, k), "数据模块里的题字典不应写 id / topicId（由构建按 Id_Map 填）"))
            d = {kk: copy.deepcopy(v) for kk, v in q.items() if kk not in ("id", "topicId")}
            d["id"] = "%s_q%d" % (nid, k)
            d["topicId"] = nid
            raw_q.append(order_question(d))
    new_questions, shown = L.extract_shown(raw_q)

    cand = SimpleNamespace(
        topics=topics, new_edges=new_edges, dependencies=list(st.dependencies) + new_edges,
        new_questions=new_questions, questions=list(st.questions) + new_questions, shown=shown,
        id_map=id_map, new_ids=[nid for _, nid in new_nodes], new_nodes=new_nodes,
        moved_ids=sorted(moved_ids))
    return cand, problems


# ==========================================================================
# 统计
# ==========================================================================

def world_stats(topics, edges, questions):
    """报告与“预期 vs 实际”用的数字（键与 EXPECTED 对应）。"""
    core = [t for t in topics if not t.get("external")]
    math_t = [t for t in core if _is_math_id(t.get("id"))]
    junior = [t for t in math_t if L.JUNIOR_RE.match(t["id"])]
    math_e = [e for e in edges if _is_math_id(e.get("topicId"))]
    conf = Counter(s.get("confidence") for t in core for s in (t.get("standards") or []) if isinstance(s, dict))
    vols = Counter()
    for t in junior:
        vols["%s%s" % (GRADE_CH.get(t.get("grade"), t.get("grade")), t.get("semester"))] += 1
    return {
        "topics": len(topics), "edges": len(edges), "questions": len(questions),
        "math_topics": len(math_t), "junior_topics": len(junior),
        "primary_topics": sum(1 for t in math_t if str(t["id"]).startswith("cnm_p")),
        "required_topics": sum(1 for t in math_t if str(t["id"]).startswith("cnm_h") and t.get("grade") in (10, 11)),
        "elective_topics": sum(1 for t in math_t if str(t["id"]).startswith("cnm_h") and t.get("grade") in (12, 13, 14)),
        "math_edges": len(math_e),
        "math_hard": sum(1 for e in math_e if e.get("strength") == "hard"),
        "math_soft": sum(1 for e in math_e if e.get("strength") == "soft"),
        "all_hard": sum(1 for e in edges if e.get("strength") == "hard"),
        "all_soft": sum(1 for e in edges if e.get("strength") == "soft"),
        "math_questions": sum(1 for q in questions if _is_math_id(q.get("topicId"))),
        "standards_nonempty": sum(1 for t in core if t.get("standards")),
        "standards_total": len(core),
        "mapping_exact": conf.get("exact", 0), "mapping_inferred": conf.get("inferred", 0),
        "volumes": dict(vols),
    }


LABEL = {
    "topics": "topics 总数", "edges": "edges 总数", "questions": "questions 总数",
    "math_topics": "数学知识点", "junior_topics": "初中知识点", "math_edges": "数学先修边",
    "math_questions": "数学题", "math_hard": "数学 hard 边", "math_soft": "数学 soft 边",
    "all_hard": "全库 hard 边", "all_soft": "全库 soft 边",
    "standards_nonempty": "standards 非空知识点", "standards_total": "正式知识点",
    "mapping_exact": "课标映射 exact", "mapping_inferred": "课标映射 inferred",
}


def expected_rows(base, cand, new_edges, partial_q):
    """“预期 vs 实际”表的全部行：[{key, label, expected, actual, status, code, reason}]，status ∈ 一致 / 差异 / 跳过。"""
    rows = []

    def add(key, label, exp, act, code, reason, skip=False):
        status = "跳过" if skip else ("一致" if (type(exp) is type(act) and exp == act) else "差异")
        rows.append({"key": key, "label": label, "expected": exp, "actual": act, "status": status,
                     "code": code, "reason": reason})

    for key, (b, a) in EXPECTED.items():
        code = EXPECTED_CODE.get(key, "R11.8")
        add(key + ".before", LABEL[key] + "（入库前）", b, base[key], "R13.2",
            "入库前基线与预期不符（工作区数据在本功能之外被改动过？）")
        add(key + ".after", LABEL[key] + "（入库后）", a, cand[key], code, "候选数据与预期不符",
            skip=(partial_q and key in SKIP_IN_PARTIAL))
    hard = sum(1 for e in new_edges if e.get("strength") == "hard")
    soft = sum(1 for e in new_edges if e.get("strength") == "soft")
    add("hard_added", "新增 hard 边", EXPECTED_HARD_ADDED, hard, "R4.9", "hard 增量与预期不符")
    add("soft_added", "新增 soft 边", EXPECTED_SOFT_ADDED, soft, "R4.9", "soft 增量与预期不符")
    add("mapping_added", "课标映射增量（inferred）", EXPECTED_MAPPING_ADDED,
        cand["mapping_inferred"] - base["mapping_inferred"], "R5.5", "映射增量与预期不符")
    add("mapping_exact_added", "课标映射增量（exact）", 0, cand["mapping_exact"] - base["mapping_exact"], "R5.5",
        "补丁与新节点不应新增 exact 映射")
    for v, n in EXPECTED_VOLUMES_AFTER.items():
        add("volume." + v, "初中 %s 节点数（入库后）" % v, n, cand["volumes"].get(v, 0), "R11.8", "册次分布与预期不符")
    return rows


# ==========================================================================
# S5：候选数据检查（1.6、1.7 的全部检查 + validate.py + verify_questions.verify_all）
# ==========================================================================

def run_validate_py(topics, edges, questions, std_items, require_coverage, skip_msgs=()):
    """调 validate.py 的 check_topics / check_deps / check_graph / check_topic_standards / question_errors。

    validate.errors 是模块级全局列表：调用前保存、调用后还原，不让它残留；不调 validate.main / report_*（它们会打印）。
    skip_msgs：已由 batch_rules 报告过的 question_errors 原文，不再重复。返回 [Problem("VAL", …)]。
    """
    V = L._validate()
    saved = list(V.errors)
    try:
        del V.errors[:]
        ids = V.check_topics(topics)
        prereqs, dependents = V.check_deps(edges, ids)[:2]
        V.check_graph(ids, prereqs, dependents)
        V.check_topic_standards(ids, std_items)
        found = list(V.errors)
    finally:
        V.errors[:] = saved
    qerrs, qstats = V.question_errors(list(questions), ids, require_coverage=require_coverage)
    out = []
    for m in found:
        out.append(Problem("VAL", m.split(" ", 1)[0], "validate.py：" + m))
    skip = set(skip_msgs)
    for m in qerrs:
        if m in skip:
            continue
        out.append(Problem("VAL", m.split(" ", 1)[0], "validate.question_errors：" + m))
    auto = qstats["by_type"].get("numeric", 0) + qstats["by_type"].get("choice", 0)
    if require_coverage and qstats["total"] and auto < V.MIN_AUTO_SHARE * qstats["total"]:
        out.append(Problem("VAL", "题库", "numeric + choice 占比 %.1f%% < %d%%"
                           % (100.0 * auto / qstats["total"], V.MIN_AUTO_SHARE * 100)))
    return out


def run_verify_all(questions):
    """对 questions 调 verify_questions.verify_all（只在内存里用，不写 verification_report.json）。

    过滤方式与 verify_questions.main 相同：结构有问题的 choice / numeric 题不进表达式比较，计入 unverifiable。
    返回 dict(auto_verified=[id], mismatch=[…], unverifiable=[id], expression_errors=[…])。
    """
    vq, V = L._vq(), L._validate()
    ok = [q for q in questions if isinstance(q, dict) and isinstance(q.get("id"), str) and q.get("type") in V.Q_TYPES]

    def structurally_ok(q):
        if q["type"] == "choice":
            ch = q.get("choices")
            return (isinstance(ch, list) and all(isinstance(c, dict) and "key" in c and "text" in c for c in ch)
                    and q.get("answer") in [c["key"] for c in ch])
        if q["type"] == "numeric":
            return V.parse_numeric_answer(q.get("answer")) is not None
        return True

    safe = [q for q in ok if structurally_ok(q)]
    res = vq.verify_all(safe)
    bad = {q["id"] for q in ok} - {q["id"] for q in safe}
    res["unverifiable"] = list(res["unverifiable"]) + sorted(bad)
    return res


def batch_stats(new_questions):
    """本批题的构成（facts 与 7.6 汇总核对用）。"""
    n = len(new_questions)
    return {
        "total": n,
        "by_difficulty": dict(Counter(q.get("difficulty") for q in new_questions)),
        "by_type": dict(Counter(q.get("type") for q in new_questions)),
        "with_verify": sum(1 for q in new_questions if q.get("verify")),
        "without_verify": sum(1 for q in new_questions if not q.get("verify")),
        "with_fixed_from_source": sum(1 for q in new_questions if q.get("fixed_from_source")),
        "with_figure": sum(1 for q in new_questions if q.get("figure")),
        "with_accept": sum(1 for q in new_questions if q.get("accept")),
        "unordered": sum(1 for q in new_questions if q.get("unordered")),
    }


def _contiguity_problems(topics, keys):
    """R3.7：给定章键的初中知识点在数组里连续，且同章新节点的 id 随位置升序。"""
    out = []
    by_key = {}
    for i, t in enumerate(topics):
        if L.JUNIOR_RE.match(str(t.get("id"))):
            p = L.parse_chapter(t.get("chapter"))
            if p:
                by_key.setdefault(p[:3], []).append(i)
    for k in sorted(keys):
        idx = by_key.get(k, [])
        if idx and idx[-1] - idx[0] + 1 != len(idx):
            out.append(Problem("R3.7", " ".join(k), "该章的知识点在 topics.json 中不连续（位置 %d–%d 共 %d 个）"
                               % (idx[0], idx[-1], len(idx))))
    return out


def check_candidate(ctx):
    """S5：对候选数据做全部检查，返回 [Problem]（不抛异常、不提前退出）。

    同时把后面报告要用的中间结果放进 ctx：redundant_A / redundant_B / verification / diff / rows / warnings / base_stats / cand_stats。
    """
    st, cand, spec, partial = ctx.st, ctx.cand, ctx.spec, ctx.partial
    topics, edges, new_edges = cand.topics, cand.dependencies, cand.new_edges
    byid = _by_id(topics)
    new_ids = list(cand.new_ids)
    patch_ids = sorted(spec.PATCHES)
    problems, warnings = [], []

    # --- Id_Map（R1.1）---
    if set(cand.id_map.values()) != set(L.OWN_IDS) or len(set(cand.id_map.values())) != len(cand.id_map):
        problems.append(Problem("R1.1", "Id_Map", "新 id 应恰为 cnm_316 至 cnm_331 共 16 个，实际 %s"
                                % "、".join(sorted(cand.id_map.values()))))

    # --- 节点字段与章节（R2.4、R3.1、R3.4、R3.5）---
    for n, nid in cand.new_nodes:
        p = L.parse_chapter(n["chapter"])
        if p is None:
            problems.append(Problem("R3.4", nid, "chapter 无法解析为“册 第N章 章名 [节]”：%r" % n["chapter"]))
        elif p[3] not in SECTION_OK:
            problems.append(Problem("R3.5", nid, "chapter 的节应为“综合”或“综合应用（补充课题，非已核实的教材栏目）”，实际 %r" % p[3]))
        if "中考题型专题" in n["chapter"]:
            problems.append(Problem("R3.5", nid, "chapter 不得含“中考题型专题”：%r" % n["chapter"]))
    for tid, patch in spec.PATCHES.items():
        if "move_to_chapter" not in patch or tid not in byid:
            continue
        t = byid[tid]
        p = L.parse_chapter(t.get("chapter"))
        want = "%s%s" % (GRADE_CH.get(t.get("grade"), t.get("grade")), t.get("semester"))
        if p is None or p[0] != want:
            problems.append(Problem("R2.4", tid, "迁移后 chapter(%r) 应能解析且册为 %s（与 grade / semester 一致）" % (t.get("chapter"), want)))

    # --- 册次与位置（R2.1–R2.6、R3.8）---
    fixed = {cand.id_map[d]: v for d, v in FIXED_VOLUMES.items() if d in cand.id_map}
    for tid, patch in spec.PATCHES.items():
        if "move_to_chapter" in patch and "grade" in patch["post"]:
            fixed[tid] = (patch["post"]["grade"], patch["post"].get("semester"))
    problems += L.check_nodes(topics, edges, new_ids + [t for t in cand.moved_ids], expected_volumes=fixed)
    problems += L.check_edges(topics, new_edges)

    # --- 边结构、cnm_192 的 4 条 hard、环（R4.x）---
    problems += L.check_edge_structure(topics, st.dependencies, new_edges, new_ids,
                                       expected_counts=L.EXPECTED_EDGE_COUNTS, min_reason_cjk=MIN_REASON_CJK)
    d192 = cand.id_map.get("draft_192a"), cand.id_map.get("draft_192b"), cand.id_map.get("draft_192c"), cand.id_map.get("draft_192d")
    for tid in cand.moved_ids:
        got = sorted(e["prerequisiteId"] for e in new_edges
                     if e["topicId"] == tid and e["prerequisiteId"] in cand.id_map.values())
        hard = sorted(e["prerequisiteId"] for e in new_edges
                      if e["topicId"] == tid and e["strength"] == "hard" and e["prerequisiteId"] in cand.id_map.values())
        want = sorted(x for x in d192 if x)
        if tid == "cnm_192" and (got != want or hard != want):
            problems.append(Problem("R4.2", tid, "应为 %s 新增 4 条 hard 先修，指向 %s；实际指向新节点的边 %s，其中 hard %s"
                                    % (tid, "、".join(want), "、".join(got) or "无", "、".join(hard) or "无")))
    problems += L.check_cycle(topics, edges)

    # --- 冗余 hard 边（只报告，R4.7）---
    A, B = L.redundancy_report(st.dependencies, new_edges)
    ctx.redundant_A, ctx.redundant_B = A, B
    if len(A) != EXPECTED_REDUNDANT_A or len(B) != EXPECTED_REDUNDANT_B:
        warnings.append("冗余 hard 边条数与设计预期不同：A 表 %d 条（预期 %d），B 表 %d 条（预期 %d）"
                        % (len(A), EXPECTED_REDUNDANT_A, len(B), EXPECTED_REDUNDANT_B))

    # --- 课标（R5.x）---
    problems += L.check_standards(topics, ctx.std_items, only_ids=new_ids + patch_ids)
    for tid, want in PATCH_STANDARDS.items():
        t = byid.get(tid)
        if t is None or tid not in spec.PATCHES:
            continue
        sts = t.get("standards") or []
        if sorted(s.get("id") for s in sts) != sorted(want) or any(s.get("confidence") != "inferred" for s in sts):
            problems.append(Problem("R5.3", tid, "standards 应恰为 %s 且均为 inferred；实际 %s"
                                    % ("、".join(want), "、".join("%s(%s)" % (s.get("id"), s.get("confidence")) for s in sts) or "空")))

    # --- 布局连续（R3.7）---
    keys = {L.parse_chapter(n["chapter"])[:3] for n, _ in cand.new_nodes if L.parse_chapter(n["chapter"])}
    for tid in cand.moved_ids:
        p = L.parse_chapter(byid[tid].get("chapter")) if tid in byid else None
        if p:
            keys.add(p[:3])
    problems += _contiguity_problems(topics, keys)
    pos = {t["id"]: i for i, t in enumerate(topics)}
    by_key_new = {}
    for n, nid in cand.new_nodes:
        p = L.parse_chapter(n["chapter"])
        if p:
            by_key_new.setdefault(p[:3], []).append(nid)
    for k, ids in by_key_new.items():
        if ids != sorted(ids, key=lambda x: pos[x]) or sorted(ids) != ids:
            problems.append(Problem("R3.7", " ".join(k), "同一章的新节点应按 id 升序依次排列：%s" % "、".join(ids)))

    # --- 题库 ---
    q_full = ctx.q_full          # 完整模式且题目模块齐全：做 64 题总量检查
    if ctx.spec.missing and not ctx.partial:
        problems.append(Problem("R6.1", "、".join("scripts/" + m for m in ctx.spec.missing),
                                "完整模式缺少题目数据模块（64 题由任务 7.x 编写）；已跳过题目相关检查。可用 --partial 检查节点 / 边 / 补丁"))
    batch_msgs = set()
    if q_full or partial:
        new_by_id = {nid: byid[nid] for nid in new_ids}
        have = sorted({q["topicId"] for q in cand.new_questions})
        if partial:
            bp = L.batch_rules(cand.new_questions, new_by_id, existing_math_questions=[q for q in st.questions if _is_math_id(q.get("topicId"))],
                               shown=cand.shown, node_ids=have, node_count=None, total_questions=None,
                               max_advanced=None, min_numeric_choice=None)
        else:
            bp = L.batch_rules(cand.new_questions, new_by_id, existing_math_questions=[q for q in st.questions if _is_math_id(q.get("topicId"))],
                               shown=cand.shown, node_ids=new_ids)
        problems += bp
        prefix = "validate.question_errors："
        batch_msgs = {p.message[len(prefix):] for p in bp if p.message.startswith(prefix)}
    problems += run_validate_py(topics, edges, cand.questions, ctx.std_items,
                                require_coverage=q_full, skip_msgs=batch_msgs)

    # --- 全库 verify_all（内存中，不写报告）---
    ver = run_verify_all(cand.questions)
    ctx.verification = ver
    new_qids = {q["id"] for q in cand.new_questions}
    for m in ver["mismatch"]:
        problems.append(Problem("R7.10", m["id"], "verify 与 answer 不一致或无法求值：%s（answer=%r，verify=%r）"
                                % (m.get("detail"), m.get("answer"), m.get("verify"))))
    ctx.new_auto_verified = sum(1 for i in ver["auto_verified"] if i in new_qids)

    # --- draft_ 残留（R1.6）---
    problems += L.scan_world_draft({"topics": topics, "dependencies": edges, "questions": cand.questions})

    # --- 对象比较（R13.x、R8.8）---
    allowed = L.make_allowed(n_questions=L.BATCH_TOTAL if q_full else None)
    ctx.diff = L.diff_worlds(L.strip_as_world(st), {"topics": topics, "dependencies": edges, "questions": cand.questions}, allowed)
    problems += ctx.diff.problems

    # --- 预期 vs 实际 ---
    ctx.base_stats = world_stats(st.topics_full, st.dependencies, st.questions)
    ctx.cand_stats = world_stats(topics, edges, cand.questions)
    ctx.rows = expected_rows(ctx.base_stats, ctx.cand_stats, new_edges, partial_q=not q_full)
    for r in ctx.rows:
        if r["status"] == "差异":
            problems.append(Problem(r["code"], r["label"], "预期 %r，实际 %r（%s）" % (r["expected"], r["actual"], r["reason"])))

    # --- 先修子图规模（回归锚点，只警告）---
    pm = L.prereq_map(edges)
    ctx.sizes = {nid: L.subgraph_size(pm, nid) for nid in new_ids}
    for tid in cand.moved_ids:
        ctx.sizes[tid] = L.subgraph_size(pm, tid)
    ctx.size_before = {tid: L.subgraph_size(L.prereq_map(st.dependencies), tid) for tid in cand.moved_ids}
    for k, v in sorted(EXPECTED_SUBGRAPH.items()):
        if k in ctx.sizes and ctx.sizes[k] != v:
            warnings.append("先修子图规模与设计预期不同：%s 预期 %d，实际 %d" % (k, v, ctx.sizes[k]))
    ctx.warnings = warnings
    return problems


# ==========================================================================
# 流水线与报告
# ==========================================================================

def run_pipeline(root, spec_arg, partial, build_only=False):
    """S0–S6：加载 -> 静态检查 -> 预检 -> 剥离 -> 布局与编号 -> 组装 -> 检查 -> 对象比较。

    返回 ctx（SimpleNamespace）；ctx.problems 是已收集的全部问题，ctx.cand 为 None 表示没能组装候选数据。
    build_only=True 时在组装之后就返回（--emit-batch 用）。输入不可用抛 InputError（退出码 2）。不写任何文件。
    """
    ctx = SimpleNamespace(root=root, partial=partial, problems=[], warnings=[], cand=None, st=None, spec=None,
                          world=None, std_items=None, q_full=False, rows=[], diff=None, verification=None,
                          new_auto_verified=0, redundant_A=[], redundant_B=[], sizes={}, size_before={},
                          base_stats=None, cand_stats=None)
    ctx.world = L.load_world(root)
    ctx.std_items = load_standards(root)
    aux = read_aux(root)
    spec, spec_problems, fatal = resolve_spec(spec_arg, partial)
    ctx.spec = spec
    ctx.problems += spec_problems
    ctx.q_full = (not partial) and not spec.missing
    if fatal:
        return ctx
    ctx.problems += preflight(ctx.world, spec, aux)

    data = {name: ctx.world[name].obj for name in L.DATA_FILES}
    try:
        ctx.st = L.strip_own(data, L.pre_state_from_patches(spec.PATCHES), L.moved_ids_from_patches(spec.PATCHES))
    except Problem as p:
        ctx.problems.append(p)
        return ctx
    cand, mp = materialize(ctx.st, spec)
    ctx.problems += mp
    ctx.cand = cand
    if cand is None or build_only:
        return ctx
    ctx.problems += check_candidate(ctx)
    return ctx


def print_problems(problems, stream):
    _emit("发现 %d 个问题（未写入任何文件）：" % len(problems), stream)
    for i, p in enumerate(problems, 1):
        _emit("  %d. [%s] %s: %s" % (i, p.code, p.where, p.message), stream)
    codes = Counter(p.code for p in problems)
    _emit("按编号：" + "，".join("%s×%d" % (k, v) for k, v in sorted(codes.items())), stream)


def _fmt_val(f, v):
    if f == "standards":
        return "%d 条" % len(v or [])
    return str(v)


def modified_details(ctx):
    """被覆盖的已有条目（Requirement 8.10）：[{id, fields, text}]。"""
    out = []
    st, cand = ctx.st, ctx.cand
    base = _by_id(st.topics_full)
    new = _by_id(cand.topics)
    base_pos = {t["id"]: i for i, t in enumerate(st.topics_full)}
    cand_pos = {t["id"]: i for i, t in enumerate(cand.topics)}
    # 迁移节点的“入库前下标”：二次运行时 topics_full 里它还停在上次迁入的位置，所以按补丁前所在章的章末推算
    # （入库前它就是该章最后一个知识点），保证首次与二次运行的报告一致。
    for tid, patch in ctx.spec.PATCHES.items():
        pre_ch = L.parse_chapter(patch["pre"].get("chapter")) if "move_to_chapter" in patch else None
        if pre_ch:
            idx = [i for i, t in enumerate(st.topics)
                   if L.JUNIOR_RE.match(str(t.get("id"))) and (L.parse_chapter(t.get("chapter")) or ())[:3] == pre_ch[:3]]
            if idx:
                base_pos[tid] = max(idx) + 1
    for tid in sorted(ctx.diff.modified.get("topics", {})):
        changed = ctx.diff.modified["topics"][tid]
        patch = ctx.spec.PATCHES.get(tid)
        fields = [k for k in patch["post"] if k != "std_note"] if patch else list(changed)
        parts = ["%s %s→%s" % (f, _fmt_val(f, base[tid].get(f)), _fmt_val(f, new[tid].get(f))) for f in fields]
        if base_pos.get(tid) != cand_pos.get(tid):
            parts.append("数组下标 %s→%s" % (base_pos.get(tid), cand_pos.get(tid)))
        out.append({"id": tid, "fields": changed, "text": "%s: %s" % (tid, ", ".join(parts))})
    return out


def build_facts(ctx, problems):
    """报告的 JSON 形式（--facts 输出，供文档引用）。cand 为 None 时只含 ok / problems。"""
    facts = {"ok": not problems, "mode": "partial" if ctx.partial else "full",
             "problems": [{"code": p.code, "where": p.where, "message": p.message} for p in problems],
             "warnings": list(ctx.warnings)}
    if ctx.cand is None or ctx.base_stats is None:
        return facts
    b, c, cand = ctx.base_stats, ctx.cand_stats, ctx.cand
    new_edges = cand.new_edges
    facts["counts"] = {
        "topics": {"before": b["topics"], "after": c["topics"], "added": len(cand.new_ids)},
        "edges": {"before": b["edges"], "after": c["edges"], "added": len(new_edges),
                  "hard": sum(1 for e in new_edges if e["strength"] == "hard"),
                  "soft": sum(1 for e in new_edges if e["strength"] == "soft")},
        "questions": {"before": b["questions"], "after": c["questions"], "added": len(cand.new_questions),
                      "complete": ctx.q_full},
    }
    facts["math"] = {k: {"before": b[k], "after": c[k]} for k in
                     ("math_topics", "junior_topics", "primary_topics", "required_topics", "elective_topics",
                      "math_edges", "math_hard", "math_soft", "math_questions")}
    facts["all_edges"] = {k: {"before": b[k], "after": c[k]} for k in ("all_hard", "all_soft")}
    facts["volumes"] = {"before": b["volumes"], "after": c["volumes"]}
    facts["id_map"] = dict(cand.id_map)
    facts["subgraph_sizes"] = dict(ctx.sizes)
    facts["subgraph_before"] = dict(ctx.size_before)
    facts["redundancy"] = {
        "A": [[e["topicId"], e["prerequisiteId"]] for e in ctx.redundant_A],
        "B": [[e["topicId"], e["prerequisiteId"]] for e in ctx.redundant_B],
        "A_count": len(ctx.redundant_A), "B_count": len(ctx.redundant_B)}
    new_maps = sum(len(t["standards"]) for t in cand.topics if t["id"] in cand.id_map.values())
    patch_maps = {tid: {"before": len(_by_id(ctx.st.topics_full)[tid].get("standards") or []),
                        "after": len(_by_id(cand.topics)[tid].get("standards") or [])} for tid in ctx.spec.PATCHES}
    facts["standards"] = {
        "nonempty": {"before": b["standards_nonempty"], "after": c["standards_nonempty"]},
        "total": {"before": b["standards_total"], "after": c["standards_total"]},
        "exact": {"before": b["mapping_exact"], "after": c["mapping_exact"]},
        "inferred": {"before": b["mapping_inferred"], "after": c["mapping_inferred"]},
        "added": c["mapping_inferred"] + c["mapping_exact"] - b["mapping_inferred"] - b["mapping_exact"],
        "new_node_mappings": new_maps, "patch_mappings": sum(v["after"] - v["before"] for v in patch_maps.values()),
        "patched": patch_maps}
    facts["modified"] = [{"id": m["id"], "fields": m["fields"], "text": m["text"]} for m in modified_details(ctx)] \
        if ctx.diff is not None else []
    facts["batch"] = batch_stats(cand.new_questions) if ctx.q_full else None
    ver = ctx.verification
    facts["verification"] = None if ver is None else {
        "auto_verified": len(ver["auto_verified"]), "mismatch": len(ver["mismatch"]),
        "unverifiable": len(ver["unverifiable"]), "new_auto_verified": ctx.new_auto_verified,
        "complete": ctx.q_full}
    facts["expected_vs_actual"] = [{"item": r["label"], "expected": r["expected"], "actual": r["actual"],
                                    "status": r["status"]} for r in ctx.rows]
    if ctx.diff is not None:
        facts["diff"] = ctx.diff.counts
    return facts


def render_text(ctx, facts, label=None, header=None):
    """人读的报告（Markdown 风格）。cand 为 None 时返回空串。header 给定时直接用作抬头（入库成功后用）。"""
    if ctx.cand is None or "counts" not in facts:
        return ""
    cand = ctx.cand
    cnt = facts["counts"]
    names = {t["id"]: t.get("name", "") for t in cand.topics}
    partial_note = "" if ctx.q_full else "（题目相关项：%s）" % (
        "--partial 跳过总量检查，已编写 %d 题" % len(cand.new_questions) if ctx.partial else
        "缺少题目数据模块，已跳过")
    lines = []
    lines.append(header if header else
                 "== 入库报告（%s） ==" % (("%s：未创建、未修改任何文件" % label) if label else "检查阶段，未写入任何文件"))
    lines.append("")
    lines.append("新增：节点 %d；边 %d（hard %d / soft %d）；题 %d%s；被修改的已有条目 %d 个"
                 % (cnt["topics"]["added"], cnt["edges"]["added"], cnt["edges"]["hard"], cnt["edges"]["soft"],
                    cnt["questions"]["added"], partial_note, len(facts.get("modified", []))))
    lines.append("总数：topics %d→%d；edges %d→%d；questions %d→%d%s"
                 % (cnt["topics"]["before"], cnt["topics"]["after"], cnt["edges"]["before"], cnt["edges"]["after"],
                    cnt["questions"]["before"], cnt["questions"]["after"], "" if ctx.q_full else "（未含 64 题，仅供参考）"))
    m = facts["math"]
    lines.append("数学：知识点 %d→%d（初中 %d→%d）；先修边 %d→%d（hard %d→%d，soft %d→%d）；题 %d→%d%s"
                 % (m["math_topics"]["before"], m["math_topics"]["after"], m["junior_topics"]["before"],
                    m["junior_topics"]["after"], m["math_edges"]["before"], m["math_edges"]["after"],
                    m["math_hard"]["before"], m["math_hard"]["after"], m["math_soft"]["before"], m["math_soft"]["after"],
                    m["math_questions"]["before"], m["math_questions"]["after"], "" if ctx.q_full else "（未含 64 题）"))
    s = facts["standards"]
    lines.append("课标映射：exact %d→%d；inferred %d→%d（+%d，其中新节点 %d 条、补丁 %d 条）；standards 非空 %d→%d / %d→%d"
                 % (s["exact"]["before"], s["exact"]["after"], s["inferred"]["before"], s["inferred"]["after"],
                    s["added"], s["new_node_mappings"], s["patch_mappings"],
                    s["nonempty"]["before"], s["nonempty"]["after"], s["total"]["before"], s["total"]["after"]))
    v = facts["volumes"]
    lines.append("初中按册次：" + "　".join("%s %d→%d" % (k, v["before"].get(k, 0), v["after"].get(k, 0))
                                          for k in ("七上", "七下", "八上", "八下", "九上", "九下")))
    ver = facts.get("verification")
    if ver:
        lines.append("verify_all（内存中，未写 verification_report.json）：auto_verified %d（其中新题 %d），mismatch %d，unverifiable %d%s"
                     % (ver["auto_verified"], ver["new_auto_verified"], ver["mismatch"], ver["unverifiable"],
                        "" if ctx.q_full else "（题目不全，数字仅供参考）"))
    lines.append("")
    lines.append("### 被覆盖的已有条目（%d 条）" % len(facts.get("modified", [])))
    if facts.get("modified"):
        for mm in facts["modified"]:
            lines.append("- " + mm["text"])
    else:
        lines.append("- 0 条")
    lines.append("")
    lines.append("### Id_Map")
    lines.append(L.render_id_map(cand.id_map, names))
    lines.append("")
    lines.append("### 冗余 hard 边")
    lines.append(L.render_redundancy(ctx.redundant_A, ctx.redundant_B, names))
    lines.append("")
    lines.append("### 每个新节点的先修子图规模（不含自身；cnm_192 为迁移节点，另列入库前的值）")
    lines.append(L.render_subgraph_table(ctx.sizes, names, expected=EXPECTED_SUBGRAPH))
    if ctx.size_before:
        lines.append("")
        lines.append("入库前：" + "；".join("%s %d" % (k, x) for k, x in sorted(ctx.size_before.items())))
    lines.append("")
    lines.append("### 预期 vs 实际")
    rows = [[r["label"], r["expected"], r["actual"], r["status"]] for r in ctx.rows]
    lines.append(L._md_table(["项目", "预期", "实际", "结果"], rows))
    diffs = [r for r in ctx.rows if r["status"] == "差异"]
    if diffs:
        lines.append("")
        lines.append(L.render_expected_actual([(r["label"], r["expected"], r["actual"], r["reason"]) for r in diffs]))
    if ctx.diff is not None:
        c = ctx.diff.counts
        lines.append("")
        lines.append("对象比较（相对剥离后的基线）：新增 topic %d、edge %d、question %d；删除 %d；被修改 %d"
                     % (c["topics"]["added"], c["dependencies"]["added"], c["questions"]["added"],
                        sum(c[k]["removed"] for k in L.DIFF_KINDS), c["modified_total"]))
    if ctx.warnings:
        lines.append("")
        lines.append("### 警告（不影响退出码）")
        for w in ctx.warnings:
            lines.append("- " + w)
    return "\n".join(lines)


# ==========================================================================
# S7–S10：写回计划、附带更新、事务、回滚（任务 5.2）；其后是命令行。
# --dry-run / --partial / --facts 永不进入这里。
# ==========================================================================

# ---- 底层写入原语（失败注入点：测试可 monkeypatch 这两个函数，让第 k 次调用抛 OSError）----

def _tmp_path(path):
    d, b = os.path.split(path)
    return os.path.join(d, ".%s.ing-tmp" % b)


def _replace(src, dst):
    """原子替换。独立成函数，是失败注入点之一（模拟“临时文件已写好、替换失败”）。"""
    os.replace(src, dst)


def _atomic_write(path, data):
    """同目录临时文件 + os.replace：要么整体换成新内容，要么原文件不变。失败时清掉临时文件（只删这一个文件）并抛出。"""
    tmp = _tmp_path(path)
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        _replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _restore_write(path, data):
    """回滚专用写入：与 _atomic_write 同样的做法，但不经过可注入的 _atomic_write / _replace。"""
    tmp = _tmp_path(path)
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _read_bytes_or_none(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def _sha256(path):
    b = _read_bytes_or_none(path)
    return None if b is None else hashlib.sha256(b).hexdigest()


def protected_hashes(root):
    """受保护文件 -> SHA-256（不存在记 None）。入库前后必须相同（Requirement 5.7、10.1）。"""
    rels = list(PROTECTED_RELS)
    for g in PROTECTED_GLOBS:
        rels += sorted(_rel(p, root) for p in glob.glob(os.path.join(root, *g.split("/"))))
    return {r: _sha256(os.path.join(root, *r.split("/"))) for r in rels}


# ---- 写入计划 ----

def _make_update(root, rel, data, kind):
    """一个待写文件：rel、path、data（目标字节）、orig（磁盘上现有字节，不存在为 None）、changed。"""
    path = os.path.join(root, *rel.split("/"))
    try:
        orig = _read_bytes_or_none(path)
    except OSError as e:
        raise InputError("%s：无法读取（%s）" % (rel, e.strerror or e), [path])
    return SimpleNamespace(rel=rel, path=path, data=data, orig=orig, kind=kind, changed=(orig != data))


def data_file_updates(ctx):
    """三个数据文件的写入计划，顺序 questions -> dependencies -> topics（dump_bytes 的字节）。"""
    c = ctx.cand
    items = (("questions", c.questions), ("dependencies", c.dependencies), ("topics", c.topics))
    return [_make_update(ctx.root, L.DATA_FILES[name], L.dump_bytes(obj), "data") for name, obj in items]


def render_numbers(facts):
    """“本次数字”区块：入库前后数字、hard / soft 增量、课标映射变化、被覆盖的已有条目。"""
    cnt, m, ae, s, v = facts["counts"], facts["math"], facts["all_edges"], facts["standards"], facts["volumes"]

    def row(label, b, a):
        return (label, b, a, "%+d" % (a - b))

    rows = [
        row("topics 总数", cnt["topics"]["before"], cnt["topics"]["after"]),
        row("edges 总数", cnt["edges"]["before"], cnt["edges"]["after"]),
        row("questions 总数", cnt["questions"]["before"], cnt["questions"]["after"]),
        row("数学知识点", m["math_topics"]["before"], m["math_topics"]["after"]),
        row("其中初中知识点", m["junior_topics"]["before"], m["junior_topics"]["after"]),
        row("数学先修边", m["math_edges"]["before"], m["math_edges"]["after"]),
        row("数学 hard 边", m["math_hard"]["before"], m["math_hard"]["after"]),
        row("数学 soft 边", m["math_soft"]["before"], m["math_soft"]["after"]),
        row("数学题", m["math_questions"]["before"], m["math_questions"]["after"]),
        row("全库 hard 边", ae["all_hard"]["before"], ae["all_hard"]["after"]),
        row("全库 soft 边", ae["all_soft"]["before"], ae["all_soft"]["after"]),
        row("standards 非空知识点", s["nonempty"]["before"], s["nonempty"]["after"]),
        row("课标映射 exact", s["exact"]["before"], s["exact"]["after"]),
        row("课标映射 inferred", s["inferred"]["before"], s["inferred"]["after"]),
    ]
    for k in ("七上", "七下", "八上", "八下", "九上", "九下"):
        rows.append(row("初中 %s 知识点" % k, v["before"].get(k, 0), v["after"].get(k, 0)))
    out = [L._md_table(["项目", "入库前", "入库后", "变化"], rows), ""]
    out.append("新增边 %d 条（hard %d / soft %d）；新增题 %d 道；课标映射共 +%d 条（新节点 %d 条、补丁 %d 条，全部 inferred）。"
               % (cnt["edges"]["added"], cnt["edges"]["hard"], cnt["edges"]["soft"], cnt["questions"]["added"],
                  s["added"], s["new_node_mappings"], s["patch_mappings"]))
    out.append("")
    out.append("被覆盖的已有条目（%d 条）：" % len(facts.get("modified", [])))
    if facts.get("modified"):
        out += ["- " + mm["text"] for mm in facts["modified"]]
    else:
        out.append("- " + L.EMPTY_TEXT)
    return "\n".join(out)


def render_auto_blocks(ctx):
    """入库说明的自动区块内容 {区块名: Markdown}。纯函数，输出只取决于候选数据（不含时间戳），所以二次运行字节相同。"""
    cand = ctx.cand
    names = {t["id"]: t.get("name", "") for t in cand.topics}
    facts = build_facts(ctx, [])
    groups = L.group_by_gap(ctx.spec.NODES, cand.id_map)
    sub = L.render_subgraph_table(ctx.sizes, names, expected=EXPECTED_SUBGRAPH)
    if ctx.size_before:
        sub += "\n\n入库前的先修子图节点数（迁移节点）：" + "；".join(
            "%s %d" % (k, x) for k, x in sorted(ctx.size_before.items())) + "。"
    return {
        "idmap": L.render_id_map(cand.id_map, names),
        "gaps": L.render_gap_table(groups, names),
        "sources": L.render_sources_table(ctx.spec.NODES, cand.id_map),
        "subgraph": sub,
        "redundancy": L.render_redundancy(ctx.redundant_A, ctx.redundant_B, names),
        "numbers": render_numbers(facts),
    }


def doc_skeleton():
    """docs/exam-method-nodes.md 的骨架：标题、自动区块标记（内容为空）、四个人写小节的占位标题。

    人写的内容由任务 13.1 完善；ing_build.py 只替换标记之间的内容，标记之外一个字节不动。
    """
    def block(title, name):
        return "## %s\n\n%s\n" % (title, L.wrap_auto_block(name, ""))

    parts = [
        "# 中考方法型节点入库说明\n",
        "本文件记录 16 个中考方法型知识点（`cnm_316`–`cnm_331`）及其 47 条先修边、64 道题的入库情况。"
        "下面标有 自动区块标记（ing:auto:begin 加区块名） 的区块由 `python scripts/ing_build.py` 在入库成功时整体生成，"
        "请不要手改；区块之外的文字由人维护，脚本不会改动。\n",
        block("新节点与 Id_Map", "idmap"),
        block("缺口对应表", "gaps"),
        block("出处表", "sources"),
        block("先修子图规模", "subgraph"),
        block("冗余 hard 边", "redundancy"),
        block("本次数字", "numbers"),
        "## 来源与声明\n\n（待补充，见任务 13.1。）\n",
        "## cnm_192 册次调整原因\n\n（待补充，见任务 13.1。）\n",
        "## 权威来源与重跑方法\n\n"
        "属性测试需用 `d:\\朱雨辰\\.venv\\Scripts\\python.exe` 运行，`tests/requirements-dev.txt` 固定 `hypothesis==6.170.11`。"
        "其余内容待补充（见任务 13.1）。\n",
        "## 已知局限\n\n（待补充，见任务 13.1。）\n",
    ]
    return "\n".join(parts)


def post_update(ctx):
    """S9 附带更新的写入计划（纯计算，不写盘）：返回 (updates, problems)。

    顺序：build_primary.py（315 -> 331 两处）、sw.js（v3 -> v4）、data/_qbatches/exam_method.json（64 题副本）、
    docs/exam-method-nodes.md（只换自动区块）、exam-validation/draft_nodes.json（逐行文本替换 status / idMap，最后写）。
    目标格式不符时返回 Problem 而不是抛出（退出码 1，一个字节没写）；文件缺失或不可读抛 InputError（退出码 2）。
    """
    root, cand = ctx.root, ctx.cand
    ups, problems = [], []

    def text_update(rel, fn):
        """fn(text) -> 新文本，或 None（fn 已自行把问题记入 problems）。Problem 异常也记入 problems。"""
        text = _read_text(os.path.join(root, *rel.split("/")), rel)
        try:
            new = fn(text)
        except Problem as p:
            problems.append(p)
            return
        if new is not None:
            ups.append(_make_update(root, rel, new.encode("utf-8"), "aux"))

    def doc_fn(text):
        blocks = render_auto_blocks(ctx)
        bad = False
        for name in AUTO_BLOCKS:        # 缺哪个区块就报哪个，不自动新建
            try:
                text = L.replace_auto_block(text, name, blocks[name])
            except Problem as p:
                problems.append(p)
                bad = True
        return None if bad else text

    text_update(BUILD_PRIMARY_REL, lambda t: L.replace_build_primary_count(t))
    text_update(SW_REL, lambda t: L.replace_sw_version(t))
    ups.append(_make_update(root, BATCH_REL, L.dump_bytes(cand.new_questions), "aux"))
    text_update(DOC_REL, doc_fn)
    text_update(DRAFT_REL, lambda t: L.replace_draft_meta(t, cand.id_map))   # 草稿文件放最后
    return ups, problems


# ---- 回读校验（S8，失败注入点）----

def _verify_written(ctx):
    """写完三个数据文件后重新读磁盘：字节与预期一致，重做对象比较、draft_ 扫描、总数核对。返回 [Problem]。"""
    try:
        w2 = L.load_world(ctx.root)
    except InputError as e:
        return [Problem("R8.15", "回读", e.message)]
    c, st = ctx.cand, ctx.st
    problems = []
    expect = {"questions": c.questions, "dependencies": c.dependencies, "topics": c.topics}
    for name, obj in expect.items():
        if w2[name].bytes != L.dump_bytes(obj):
            problems.append(Problem("R8.15", L.DATA_FILES[name], "回读的字节与预期写入的内容不同"))
    modified = {tid: frozenset(k for k in p["post"] if k != "std_note") for tid, p in ctx.spec.PATCHES.items()}
    totals = {"topics": len(st.topics_full) + len(c.new_ids),
              "dependencies": len(st.dependencies) + len(c.new_edges),
              "questions": len(st.questions) + len(c.new_questions)}
    allowed = L.make_allowed(n_topics=len(c.new_ids), n_edges=len(c.new_edges), n_questions=len(c.new_questions),
                             modified=modified, may_move=list(c.moved_ids), totals=totals)
    problems += L.diff_worlds(L.strip_as_world(st), w2, allowed).problems
    problems += L.scan_world_draft(w2)
    return problems


class TransactionFailure(Exception):
    """写入事务内部的失败（带需求编号与说明），触发回滚。"""


def make_backup(todo):
    """把将被改动或创建的每个文件的原始字节备份到 tempfile.mkdtemp(prefix="ing_backup_")，返回目录路径。"""
    d = tempfile.mkdtemp(prefix="ing_backup_")
    manifest = {}
    for i, u in enumerate(todo):
        entry = {"path": u.path, "existed": u.orig is not None}
        if u.orig is not None:
            name = "%02d_%s.orig" % (i, os.path.basename(u.path))
            with open(os.path.join(d, name), "wb") as f:
                f.write(u.orig)
            entry["backup"] = name
        manifest[u.rel] = entry
    with open(os.path.join(d, "manifest.json"), "wb") as f:
        f.write(L.dump_bytes(manifest))
    return d


def _ensure_parent(path, created):
    """为 path 补建缺失的父目录（一般都已存在）；新建的目录记入 created，回滚时 os.rmdir。"""
    missing, d = [], os.path.dirname(path)
    while d and not os.path.isdir(d):
        missing.append(d)
        d = os.path.dirname(d)
    for m in reversed(missing):
        os.mkdir(m)
        created.append(m)


def rollback(done, created_dirs):
    """按相反顺序恢复 done 里的文件。返回 (已恢复 rel 列表, 错误说明列表)。不使用递归删除。"""
    restored, errors = [], []
    for u in reversed(done):
        try:
            if u.orig is None:
                if os.path.lexists(u.path):
                    os.remove(u.path)               # 原本不存在：只删这一个文件
            elif _read_bytes_or_none(u.path) != u.orig:
                _restore_write(u.path, u.orig)
            restored.append(u.rel)
        except OSError as e:
            errors.append("%s：恢复失败（%s）" % (u.rel, e.strerror or e))
        try:
            os.remove(_tmp_path(u.path))
        except OSError:
            pass
    for d in reversed(created_dirs):
        try:
            os.rmdir(d)
        except OSError:
            pass
    return restored, errors


def write_transaction(ctx, updates):
    """S7 + S8 + S9：事务式写回。updates 是 data_file_updates + post_update 的写入计划（按写入顺序）。

    只写“内容会变”的文件；先备份，再依次同目录临时文件 + os.replace；数据文件写完回读校验；附带文件写完再回读，
    并核对受保护文件哈希。任一步失败（OSError 等）：按相反顺序恢复所有已写文件，打印失败文件与原因，返回 3。
    成功返回 0 并打印入库报告。--dry-run / --partial / --facts 永不进入这里。
    """
    todo = [u for u in updates if u.changed]
    skipped = [u for u in updates if not u.changed]
    before_hash = protected_hashes(ctx.root)

    if todo:
        try:
            backup = make_backup(todo)
        except OSError as e:
            _emit("备份失败，没有写入任何文件：%s" % (e.strerror or e), sys.stderr)
            return 3
        _emit("备份目录：%s（含将被改动文件的原始字节与 manifest.json；确认无误后可手动删除）" % backup)
        sys.stdout.flush()
    else:
        backup = None

    done, created = [], []
    current = None
    try:
        data_ups = [u for u in todo if u.kind == "data"]
        aux_ups = [u for u in todo if u.kind != "data"]
        for u in data_ups:
            current = u.rel
            _ensure_parent(u.path, created)
            done.append(u)                  # 先登记再写：写到一半失败也会被检查 / 恢复
            _atomic_write(u.path, u.data)
        current = "回读校验"
        probs = _verify_written(ctx)
        if probs:
            raise TransactionFailure("；".join("[%s] %s: %s" % (p.code, p.where, p.message) for p in probs[:10])
                                     + ("（共 %d 个问题）" % len(probs) if len(probs) > 10 else ""))
        for u in aux_ups:
            current = u.rel
            _ensure_parent(u.path, created)
            done.append(u)
            _atomic_write(u.path, u.data)
        current = "附带文件回读"
        for u in done:
            if _read_bytes_or_none(u.path) != u.data:
                raise TransactionFailure("%s 回读的字节与预期写入的内容不同" % u.rel)
        after_hash = protected_hashes(ctx.root)
        if after_hash != before_hash:
            bad = [r for r in after_hash if after_hash[r] != before_hash.get(r)]
            raise TransactionFailure("受保护文件的哈希在写入后发生变化：" + "、".join(bad))
    except BaseException as e:  # noqa: BLE001 —— 含 KeyboardInterrupt：先回滚再按原样抛出
        reason = ("%s：%s" % (type(e).__name__, e.strerror or e)) if isinstance(e, OSError) else str(e) or type(e).__name__
        _emit("写入失败：%s —— %s" % (current, reason), sys.stderr)
        restored, errors = rollback(done, created)
        if restored:
            _emit("已按相反顺序恢复：" + "、".join(restored), sys.stderr)
        if errors:
            _emit("恢复过程中的错误（请用备份目录手动恢复）：" + "；".join(errors), sys.stderr)
        if backup:
            _emit("备份目录（保留）：%s" % backup, sys.stderr)
        _emit("已回滚，退出码 3。", sys.stderr)
        if not isinstance(e, Exception):
            raise
        return 3

    facts = build_facts(ctx, [])
    _emit(render_text(ctx, facts, header="== 入库报告（已写入） =="))
    _emit("")
    _emit("### 文件写入")
    for u in done:
        _emit("- 已写入 %s%s" % (u.rel, "" if u.orig is not None else "（新建）"))
    for u in skipped:
        _emit("- 未变化 %s" % u.rel)
    if not todo:
        _emit("所有目标文件已是入库后的内容，没有需要写入的文件。")
    if backup:
        _emit("备份目录保留：%s" % backup)
    return 0


def parse_args(argv):
    ap = argparse.ArgumentParser(prog="ing_build.py", description="把 16 个草稿节点并入正式数据（见文件头说明）")
    ap.add_argument("command", nargs="?", choices=["record-second-pass"], help="子命令（实现留到任务 5.2）")
    ap.add_argument("--dry-run", action="store_true", help="完整检查并打印报告，不创建、不修改任何文件")
    ap.add_argument("--partial", action="store_true",
                    help="开发用：只检查节点 / 边 / 补丁（题目模块可缺失，跳过 64 题与总数检查），永不写盘")
    ap.add_argument("--facts", action="store_true", help="把报告以 JSON 写到标准输出（永不写盘）")
    ap.add_argument("--emit-batch", metavar="PATH", help="开发用：把已写好的题按临时 Id_Map 写成批次文件（JSON 数组）后退出")
    return ap.parse_args(argv)


def cmd_emit_batch(args, root, spec):
    path = os.path.abspath(args.emit_batch)
    data_dir = os.path.normcase(os.path.join(root, "data"))
    if os.path.normcase(path) == data_dir or os.path.normcase(path).startswith(data_dir + os.sep):
        _emit("--emit-batch 不允许写进 %s 之下：%s" % (os.path.join(root, "data"), path), sys.stderr)
        return 2
    try:
        ctx = run_pipeline(root, spec, True, build_only=True)
    except InputError as e:
        _emit("输入不可用：" + e.message, sys.stderr)
        return 2
    if ctx.cand is None:
        print_problems(ctx.problems, sys.stderr)
        return 1
    if ctx.problems:
        _emit("（以下问题不阻止生成批次；完整检查请运行 --partial）", sys.stderr)
        print_problems(ctx.problems, sys.stderr)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(L.dump_bytes(ctx.cand.new_questions))
    _emit("已写出批次文件：%s（%d 题，临时 Id_Map：%s … %s）" % (
        path, len(ctx.cand.new_questions), *(sorted(ctx.cand.id_map.values())[i] for i in (0, -1))))
    _emit("提示：入库前 verify_questions.py --file 会因 topics.json 里还没有新节点报“topicId 不存在”的格式错误，请只看 MISMATCH 行。")
    if os.path.splitdrive(path)[0].lower() != os.path.splitdrive(root)[0].lower():
        _emit("警告：批次文件与仓库不在同一个盘符上，verify_questions.py --file 会在写报告时因 os.path.relpath 跨盘符而崩溃（Windows）。"
              "请把 --emit-batch 的路径放在仓库所在盘符（例如与仓库同盘的临时目录）。", sys.stderr)
    return 0


def main(argv=None, root=None, spec=None):
    """命令行入口。root 可注入数据根目录；spec 可注入数据模块目录（路径字符串）或带 NODES 等属性的对象（测试用）。"""
    args = parse_args(argv)
    root = os.path.abspath(root) if root else DEFAULT_ROOT
    if args.command == "record-second-pass":
        import ing_review                      # 懒加载：只有这个子命令需要
        return ing_review.record_second_pass(root)
    if args.emit_batch:
        return cmd_emit_batch(args, root, spec)

    never_write = args.dry_run or args.partial or args.facts
    human = sys.stderr if args.facts else sys.stdout
    try:
        ctx = run_pipeline(root, spec, args.partial)
    except InputError as e:
        _emit("输入不可用：" + e.message, sys.stderr)
        return 2

    problems = ctx.problems
    facts = None
    try:
        facts = build_facts(ctx, problems)
        text = render_text(ctx, facts, label=("--dry-run" if args.dry_run else "--partial" if args.partial else "--facts" if args.facts else None))
    except Exception as e:  # noqa: BLE001 —— 报告生成失败不应吞掉已收集的问题
        text = ""
        problems = problems + [Problem("REPORT", "报告", "报告生成失败：%s: %s" % (type(e).__name__, e))]
        facts = facts or {"ok": False, "problems": [], "warnings": []}

    if args.facts:
        facts["ok"] = not problems
        _emit(json.dumps(facts, ensure_ascii=False, indent=2))
    if problems:
        print_problems(problems, human)
        if text:
            _emit("", human)
            _emit(text, human)
        return 1
    if never_write:
        if not args.facts:
            _emit(text)
            _emit("")
            _emit("检查全部通过（%s），没有创建或修改任何文件。" % ("--partial" if args.partial else "--dry-run"))
        else:
            _emit(text, human)
        return 0
    # 正式入库：先把全部写入计划（含附带文件的文本替换）在内存里算好；计划有问题则一个字节都不写。
    try:
        updates = data_file_updates(ctx)
        aux, aux_problems = post_update(ctx)
    except InputError as e:
        _emit("输入不可用：" + e.message, sys.stderr)
        return 2
    if aux_problems:
        print_problems(aux_problems, sys.stderr)
        return 1
    return write_transaction(ctx, updates + aux)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
