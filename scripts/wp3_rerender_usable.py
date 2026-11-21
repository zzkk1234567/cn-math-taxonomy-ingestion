# -*- coding: utf-8 -*-
"""
wp3_rerender_usable.py — 题库质量提升方案 WP3（A 部分）：已可用 docx 题的保真重渲染

对象：旧库 content_quality=usable、来自母题 docx（extractor=mother_topic_*）、且未被其他工作包
补丁或退役的条目（2026-11-20 共 465 条）。原切片器丢失了这些题的 OMML 公式、上下标、行内公式图、
ZKSX 配图，并照抄了推广水印和“写在空里”的填空答案。

做法：复用 wp2_reextract_from_source.reextract(mode="usable")，在其对齐校验之外再加一道
**内容一致性保护**（这些题已在活跃池中，误改的代价比 WP2 高）：
  * 题干：旧题干（去配图/标签/水印后的汉字序列）须有 ≥85% 出现在新题干中；
  * 解答：旧解答与新解答的汉字序列，至少一个方向的包含率 ≥60%（旧解答过短时跳过）。
  不满足的不打补丁，转人工。其中“题干一致、但旧解答在源文件本题解答中几乎找不到（<30%）”的，
  说明旧库答案张冠李戴，**降为 draft**（以旧题干 SHA-256 为前提），不再进入练习池。

产出（由 migrate_slices_v3.py 重放）：
  data/slice_patches/wp3_rerender_usable.json
  data/slice_decisions/wp3_rerender_usable.json   （错切题族合并后的退役 + 张冠李戴降级）

用法（cn-math-taxonomy 目录下）：
  python scripts/wp3_rerender_usable.py --check
  python scripts/wp3_rerender_usable.py --write
"""
import argparse
import difflib
import json
import os
import re
import sys
from collections import Counter

import migrate_slices_v3 as mig
import wp2_reextract_from_source as wp2

ROOT = wp2.ROOT
DATA = wp2.DATA
PATCH_PATH = os.path.join(DATA, "slice_patches", "wp3_rerender_usable.json")
DECISION_PATH = os.path.join(DATA, "slice_decisions", "wp3_rerender_usable.json")
OWN = {"data/slice_patches/wp3_rerender_usable.json", "data/slice_decisions/wp3_rerender_usable.json"}
PROMPT_MIN = 0.85
SOLUTION_MIN = 0.60
MISMATCH_MAX = 0.30


def cjk(s):
    s = wp2.strip_ads(s or "")
    s = wp2.LABEL.sub("", s)
    return wp2.cjk_key(s)


def containment(a, b):
    """a 的汉字序列中有多大比例按顺序出现在 b 中。"""
    if not a:
        return 1.0
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return sum(m.size for m in sm.get_matching_blocks()) / len(a)


def legacy_solution(o):
    a, e = o.get("answer") or "", o.get("explanation") or ""
    return a if len(a) >= len(e) else e


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)

    # 只看上游工作包（文件名排在本脚本产出之前）生效后的状态，下游补丁不影响本脚本的目标集合
    items, old_items = mig.build_state(upto="wp3_rerender_usable")
    legacy = {x["id"]: x for x in old_items}

    def touched_elsewhere(x):
        return (any(p["file"] not in OWN for p in x.get("patches", []))
                or any(d["set_status"] == "retired" and d["file"] not in OWN for d in x.get("decisions", [])))

    targets = [x for x in items
               if legacy.get(x["id"], {}).get("content_quality") == "usable"
               and x["provenance"]["extractor"].startswith("mother_topic")
               and not touched_elsewhere(x)]
    r = wp2.reextract(items, legacy, targets, mode="usable")
    manual = list(r["manual"])

    # ---- 内容一致性保护 -----------------------------------------------------
    kept, rejected_heads = [], set()
    demote = []
    for p in r["patches"]:
        o = legacy[p["id"]]
        cp = containment(cjk(o.get("prompt")), cjk(p["set"]["prompt"]))
        ls, ns = cjk(legacy_solution(o)), cjk(p["set"]["solution"])
        cs = max(containment(ns, ls), containment(ls, ns)) if len(ls) >= 6 else 1.0
        p["evidence"]["guard"] = {"prompt_containment": round(cp, 3), "solution_containment": round(cs, 3)}
        if cp >= PROMPT_MIN and cs >= SOLUTION_MIN:
            kept.append(p)
            continue
        rejected_heads.add(p["id"])
        if cp >= PROMPT_MIN and len(ls) >= 6:
            # 与源文件本题完整解答再比一次：旧解答在整段解答里也找不到 → 旧库答案张冠李戴
            full = cjk(p["evidence"].get("_full_solution", "")) or ns
            if containment(ls, full) < MISMATCH_MAX:
                demote.append({"id": p["id"], "set_status": "draft", "reason": "legacy_answer_mismatch",
                               "requires_legacy_prompt_sha16": wp2.sha16(o.get("prompt")),
                               "evidence": dict(p["evidence"], legacy_solution_head=(legacy_solution(o) or "")[:60])})
                continue
        manual.append({"id": p["id"], "reason": "guard_failed", "guard": p["evidence"]["guard"],
                       "source_file": p["evidence"].get("source_file")})
    # 错切题族：sub1 的合并补丁未通过保护时，其余小问也不退役
    merges = [m for m in r["merges"] if m["evidence"].get("merged_into") not in rejected_heads]
    for m in manual:
        m.pop("_full_solution", None)
    for p in kept:
        p["evidence"].pop("_full_solution", None)
    for d in demote:
        d["evidence"].pop("_full_solution", None)

    # 自检
    used = {}
    for rd in r["renderers"].values():
        used.update(rd.used_images)
    need = {f for p in kept for f in re.findall(r"\]\((figures/[^)]+)\)", p["set"]["prompt"] + p["set"]["solution"])}
    if need - set(used):
        raise SystemExit("[自检失败] 补丁引用了未知图片：%s" % sorted(need - set(used))[:5])

    cnt = Counter(m["reason"] for m in manual)
    print("[WP3-A] 目标 %d 条；补丁 %d 条（整题合并 %d）；合并后退役 %d 条；张冠李戴降级 %d 条；转人工 %d 条 %s" % (
        len(targets), len(kept), sum(1 for p in kept if "merged_family" in p["evidence"]),
        len(merges), len(demote), len(manual), dict(cnt)))
    if not args.write:
        return {"patches": kept, "merges": merges, "demote": demote, "manual": manual, "need": need, "used": used}

    wp2.export_images(need, used)
    out = {
        "wp": "WP3",
        "title": "已可用 docx 题保真重渲染（公式/上下标/配图/水印/填空答案）",
        "generated_by": "scripts/wp3_rerender_usable.py",
        "guard": {"prompt_min": PROMPT_MIN, "solution_min": SOLUTION_MIN, "mismatch_max": MISMATCH_MAX},
        "sources": {k: r["src_sha"][k] for k in sorted(r["src_sha"])},
        "summary": {"targets": len(targets), "patched": len(kept), "manual_review": len(manual),
                    "manual_by_reason": dict(cnt), "images_referenced": len(need)},
        "manual_review": manual,
        "patches": kept,
    }
    _write(PATCH_PATH, out)
    _write(DECISION_PATH, {
        "wp": "WP3",
        "title": "WP3-A：错切题族合并后的退役；旧库答案张冠李戴的降级",
        "generated_by": "scripts/wp3_rerender_usable.py",
        "summary": dict(Counter(d["reason"] for d in merges + demote)),
        "decisions": merges + demote,
    })
    return 0


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, path)
    print("[写入] %s" % path)


if __name__ == "__main__":
    r = main()
    sys.exit(r if isinstance(r, int) else 0)
