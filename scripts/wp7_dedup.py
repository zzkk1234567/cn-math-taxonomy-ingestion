# -*- coding: utf-8 -*-
"""
wp7_dedup.py — 题库质量提升方案 WP7：题干去重

对象：上游工作包生效后，归一化题干相同（dedup.stem_hash 相同）的未退役条目组。
来源：同一道题同时收录在合并版母题 docx 与 ZKSX 单册、或十年真题 PDF 的两个分类章节中。

每组选一条主条目，其余以 reason=duplicate_of 退役，并写入 dedup.canonical_id；
迁移脚本据此生成 data/slice_id_aliases.json（退役 id → 现存替代 id），供下游跳转。

主条目选择（依次比较）：
  1. 在活跃池（usable/verified）优先于 draft；
  2. 阻断问题少；
  3. 不缺图、配图多；
  4. 经过整题重渲染（WP2/WP3-A，公式保真）优先；
  5. 题干中公式（$…$ 与公式图）多；
  6. 没有“模型与专题不符”嫌疑；
  7. id 自然序。

防误合并（stem_hash 去掉了配图与标点，两道只差公式的题可能撞上）：
  * 小问序号必须相同；
  * 解答文字（去配图）相似度 ≥ 0.6；两题公式图数量不同时要求 ≥ 0.8；
  * 两题公式图数量相同时，逐张比较感知哈希（距离 ≤ 12/384）。
  任一不满足的成员不并入，保留原状并列入 manual_review。

决策以 requires_stem_hash 为前提；主条目必须存在、未退役、题干哈希相同，否则迁移失败。

用法（cn-math-taxonomy 目录下）：
  python scripts/wp7_dedup.py --check
  python scripts/wp7_dedup.py --write
"""
import argparse
import difflib
import json
import os
import re
import sys
from collections import Counter, defaultdict

import migrate_slices_v3 as mig

ROOT = mig.ROOT
DATA = mig.DATA
DEC_REL = "data/slice_decisions/wp7_dedup.json"
DEC_PATH = os.path.join(ROOT, *DEC_REL.split("/"))
ACTIVE = ("usable", "verified")
RERENDER = mig.RERENDER_PATCH_FILES
IMG = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
TEXT = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")
SOL_MIN, SOL_MIN_UNEQUAL_FORMULA, AHASH_MAX = 0.60, 0.80, 12
_AH = {}


def ahash(rel):
    if rel not in _AH:
        try:
            from PIL import Image
            im = Image.open(os.path.join(DATA, *rel.split("/"))).convert("L").resize((32, 12))
            px = list(im.getdata())
            m = sum(px) / len(px)
            _AH[rel] = [1 if v > m else 0 for v in px]
        except Exception:
            _AH[rel] = None
    return _AH[rel]


def formula_imgs(s):
    return [r for alt, r in IMG.findall(s or "") if alt == "公式"]


def fig_imgs(s):
    return [r for alt, r in IMG.findall(s or "") if alt != "公式"]


def text_of(s):
    return "".join(TEXT.findall(IMG.sub("", s or "")))[:800]


def natural(i):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", i)]


def rank(x, blocking):
    p = x["prompt"] or ""
    return (0 if x["status"] in ACTIVE else 1,
            len(set(x["issues"]) & blocking),
            1 if "needs_figure" in x["issues"] else 0,
            -len(fig_imgs(p)),
            0 if any(pt["file"] in RERENDER for pt in x["patches"]) else 1,
            -(len(formula_imgs(p)) + p.count("$") // 2),
            1 if "model_topic_mismatch_suspect" in x["issues"] else 0,
            natural(x["id"]))


def consistent(a, b):
    """返回 (是否同一道题, 证据)。"""
    if a["provenance"]["sub_index"] != b["provenance"]["sub_index"]:
        return False, {"why": "sub_index", "a": a["provenance"]["sub_index"], "b": b["provenance"]["sub_index"]}
    ta, tb = text_of(a["solution"]), text_of(b["solution"])
    sim = 1.0 if (len(ta) < 10 or len(tb) < 10) else difflib.SequenceMatcher(None, ta, tb, autojunk=False).ratio()
    fa, fb = formula_imgs(a["prompt"]), formula_imgs(b["prompt"])
    ev = {"solution_similarity": round(sim, 3), "formula_images": [len(fa), len(fb)]}
    if len(fa) == len(fb) and fa:
        worst = 0
        for ra, rb in zip(fa, fb):
            ha, hb = ahash(ra), ahash(rb)
            if ha is None or hb is None:
                return False, dict(ev, why="image_unreadable")
            worst = max(worst, sum(1 for u, v in zip(ha, hb) if u != v))
        ev["formula_ahash_max"] = worst
        if worst > AHASH_MAX:
            return False, dict(ev, why="formula_images_differ")
    need = SOL_MIN if len(fa) == len(fb) else SOL_MIN_UNEQUAL_FORMULA
    if sim < need:
        return False, dict(ev, why="solution_differs")
    return True, ev


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)

    items, _ = mig.build_state(upto="wp7_dedup")  # 只看上游工作包生效后的状态
    blocking = set(mig.BLOCKING_ISSUES)
    groups = defaultdict(list)
    for x in items:
        if x["status"] != "retired":
            groups[x["dedup"]["stem_hash"]].append(x)

    decisions, manual = [], []
    stat = Counter()
    for h in sorted(groups):
        xs = groups[h]
        if len(xs) < 2:
            continue
        stat["groups"] += 1
        xs = sorted(xs, key=lambda y: rank(y, blocking))
        canon = xs[0]
        skills = sorted({s for y in xs for s in y["labels"]["skills"]})
        merged = 0
        for y in xs[1:]:
            ok, ev = consistent(canon, y)
            if not ok:
                manual.append(dict({"id": y["id"], "canonical_candidate": canon["id"], "reason": "dedup_guard"}, **ev))
                continue
            merged += 1
            decisions.append({
                "id": y["id"], "set_status": "retired", "reason": "duplicate_of",
                "canonical_id": canon["id"], "requires_stem_hash": h,
                "evidence": dict(ev, canonical=canon["id"], group_size=len(xs), skills_union=skills,
                                 member_status=y["status"],
                                 canonical_rank=[canon["status"], len(set(canon["issues"]) & blocking)])})
            stat["retired_active" if y["status"] in ACTIVE else "retired_draft"] += 1
        stat["merged_groups"] += 1 if merged else 0
    decisions.sort(key=lambda d: natural(d["id"]))
    manual.sort(key=lambda m: natural(m["id"]))

    print("[WP7] 重复组 %d 个（未退役条目）；合并 %d 组：退役活跃题 %d 条、draft %d 条；防误合并拦下 %d 条 %s" % (
        stat["groups"], stat["merged_groups"], stat["retired_active"], stat["retired_draft"], len(manual),
        dict(Counter(m["why"] for m in manual))))
    if not args.write:
        return {"decisions": decisions, "manual": manual, "items": items}

    tmp = DEC_PATH + ".tmp"
    os.makedirs(os.path.dirname(DEC_PATH), exist_ok=True)
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"wp": "WP7", "title": "题干去重：每组保留一条主条目，其余退役并登记别名",
                   "generated_by": "scripts/wp7_dedup.py",
                   "guard": {"solution_min": SOL_MIN, "solution_min_unequal_formula": SOL_MIN_UNEQUAL_FORMULA,
                             "formula_ahash_max": AHASH_MAX},
                   "summary": {"groups": stat["groups"], "merged_groups": stat["merged_groups"],
                               "retired_active": stat["retired_active"], "retired_draft": stat["retired_draft"],
                               "manual_review": len(manual)},
                   "manual_review": manual, "decisions": decisions}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, DEC_PATH)
    print("[写入] %s" % DEC_PATH)
    return 0


if __name__ == "__main__":
    r = main()
    sys.exit(r if isinstance(r, int) else 0)
