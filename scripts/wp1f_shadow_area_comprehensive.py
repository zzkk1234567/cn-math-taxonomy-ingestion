# -*- coding: utf-8 -*-
"""
wp1f_shadow_area_comprehensive.py — 题库质量提升方案 WP1（第六批）：
补齐人教版九上《第24章 圆》两个教材主干题型——"求与圆有关的阴影部分面积的技巧"
与"圆中的计算与证明的综合大题专项训练"（两套教辅资料各出1个教师版docx）。与
WP1d/WP1e做法一致：这两个主题本身不对应任何解题模型（model_id），只是技巧/
综合应用，因此不做模型人工指定，全部题型全部例题变式一律收录。

背景：2026-12-04圆章节教材覆盖率核查（circle_chapter_coverage_check.md）发现
题库对"阴影部分面积技巧+综合大题训练"合计87条题目覆盖率为0%。

来源（2个教师版docx，均在 初中母题（人教版+通用版）\初中数学母题（人教版.分年级）\
5.九年级上册\ 下）：
  第一套\24.10 求与圆有关的阴影部分的面积的技巧五大题型（人教版）（教师版）.docx
    —— 标准【题型N 名称】结构（直接法/和差法/割补法/整体法/等面积变形法），
       复用 wp1b_renjiao_models 的 sections()/questions()/build_item()。
  第二套\24.10 圆中的计算与证明的综合大题专项训练（50道）（人教版）（教师版）.docx
    —— 该文件没有【题型N】小节标题，是"一．解答题（共50小题）"下的纯编号1-50
       大题列表。做法：手动定位"一．解答题"标题行作为唯一伪题型区段的起点，
       交给 rj.questions()（NUMSTART 回退分支，本身就支持纯编号1.2.3...场景）
       识别50道题边界，再用 rj.build_item() 统一解析（答案/分析/详解/解答标记
       通用，不需要额外适配）。

做法（与WP1d/WP1e一致）：
  1. 不做 MAPPING 筛选——文件内全部题型、全部【例】/【变式】/编号题一律收录，
     model_id 统一为 None，skills 留空（label_source=curated），待 WP6b 技能
     重标脚本按文本内容统一打标；
  2. 去重：与现有活跃题库、以及本批次内部（两套资料对同一题型各出的题很可能命
     中）做基于汉字序列的相似度去重，similarity>=0.90 判定为重复，保留先出现者，
     重复的计入 manual_review 不收录；
  3. 不收录：没有解答、题干没有设问、"如图"却无图、选择题答案冲突、题干混入解
     答（SOLUTION_IN_PROMPT 启发式判定，如"(2)证明：..."被误判，按既定规则直
     接跳过不收录，不做特例豁免）。

产出：data/slice_additions/wp1f_shadow_area_comprehensive.json（由
migrate_slices_v3.py 追加），图片在 figures/renjiao/<代码>/（24_10a=24.10第一套，
24_10b=24.10第二套）。

用法（cn-math-taxonomy 目录下）：
  python scripts/wp1f_shadow_area_comprehensive.py --check
  python scripts/wp1f_shadow_area_comprehensive.py --write
"""
import argparse
import difflib
import hashlib
import json
import os
import re
import sys
from collections import Counter

import migrate_slices_v3 as mig
import wp2_reextract_from_source as wp2
import wp1b_renjiao_models as rj

ROOT = mig.ROOT
DATA = mig.DATA
SRC_ROOT = rj.SRC_ROOT
OUT_REL = "data/slice_additions/wp1f_shadow_area_comprehensive.json"
OUT_PATH = os.path.join(ROOT, *OUT_REL.split("/"))

FILE_A = "5.九年级上册\\第一套\\24.10 求与圆有关的阴影部分的面积的技巧五大题型（人教版）（教师版）.docx"
FILE_B = "5.九年级上册\\第二套\\24.10 圆中的计算与证明的综合大题专项训练（50道）（人教版）（教师版）.docx"
FILES = [FILE_A, FILE_B]

# 第二套文件没有【题型N】小节标题，用这个正则定位"一．解答题（共N小题）"起始行，
# 作为唯一伪题型区段的起点（questions() 会从 s+1 开始找编号，自动落入 NUMSTART
# 回退分支）。
SOLVE_HEADER = re.compile(r"^[一二三四五]\s*[．.、]\s*解答题")


def near_duplicates(items):
    """新题与当前活跃题库（完整重放，不加 upto 截断）未退役条目的近似重复。
    不用 upto 历史快照：本批次是在 WP2/WP3/WP6/WP7/WP10 等全部已完成之后新增的，
    若按本脚本文件名截断会把排在它之后的下游补丁/决策都排除掉，与当前真实活跃
    题库不一致（WP1d 曾实测触发 wp10_resolve_strict_blockers.json 的前提哈希失
    配）。返回 {新题 id: (现有 id, 相似度)}。"""
    state, _ = mig.build_state()
    pool = [(rj.cjk_key(x["prompt"]), x["id"]) for x in state if x["status"] != "retired"]
    out = {}
    for it in items:
        ka = rj.cjk_key(it["prompt"])
        if len(ka) < 12:
            continue
        best = (0.0, None)
        for kb, xid in pool:
            if abs(len(kb) - len(ka)) > 0.6 * len(ka):
                continue
            sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
            if sm.quick_ratio() < rj.NEAR_DUP:
                continue
            r = sm.ratio()
            if r > best[0]:
                best = (r, xid)
        if best[0] >= rj.NEAR_DUP:
            out[it["id"]] = (best[1], round(best[0], 3))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)

    items, manual, used, src_sha = [], [], {}, {}

    for rel in FILES:
        path = os.path.join(SRC_ROOT, *rel.split("\\"))
        code = rj.file_code(rel)
        rd = wp2.DocRenderer(path, "figures/renjiao/%s" % code, None)
        lines = rd.lines()
        with open(path, "rb") as fh:
            src_sha[os.path.basename(rel)] = hashlib.sha256(fh.read()).hexdigest()

        secs = rj.sections(lines)
        if secs:
            # 第一套：标准【题型N 名称】结构
            spans = [(n, name, s, e) for n, name, s, e in secs]
        else:
            # 第二套：没有【题型N】小节，整份文件当作唯一一个伪题型区段，
            # 起点取"一．解答题（共N小题）"标题行（questions() 从 s+1 开始找编号）。
            start = next((k for k, (_, p) in enumerate(lines) if SOLVE_HEADER.match(p.strip())), None)
            if start is None:
                raise SystemExit("[解析失败] %s 既无【题型N】小节，也找不到"
                                  "\"一．解答题\"标题行，无法定位题目区段" % rel)
            spans = [(1, "圆中的计算与证明综合大题", start, len(lines))]

        for n, name, s, e in spans:
            for k, end in rj.questions(lines, s, e):
                it, why = rj.build_item(rel, code, n, name, None, lines, k, end)
                if it is None:
                    manual.append({"source_file": os.path.basename(rel), "tixing": n, "paragraph": k,
                                   "head": lines[k][1][:40], "reason": why})
                    continue
                # rj.build_item() 硬编码写入的是 wp1b_renjiao_models 自己的 OUT_REL，
                # 这里改回本脚本的 OUT_REL，否则 apply_additions() 的 added_by 校验会失败。
                it["legacy"]["added_by"] = OUT_REL
                items.append(it)
        used.update(rd.used_images)

    # 去重：先对上游活跃题库，再在本批次内部顺序比对（两套资料同一主题各出的题
    # 很可能命中，24.10a 和 24.10b 也可能与此前WP1d已收录的24.9弧长扇形面积题重合）
    nd = near_duplicates(items)
    kept = []
    for it in items:
        if it["id"] in nd:
            continue
        ka = rj.cjk_key(it["prompt"])
        hit = None
        if len(ka) >= 12:
            for kb, kid in kept:
                sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
                if sm.quick_ratio() >= rj.NEAR_DUP and sm.ratio() >= rj.NEAR_DUP:
                    hit = (kid, round(sm.ratio(), 3))
                    break
        if hit:
            nd[it["id"]] = hit
        else:
            kept.append((ka, it["id"]))
    for x in [y for y in items if y["id"] in nd]:
        manual.append({"source_file": x["provenance"]["source_file"], "tixing": x["provenance"]["mother_index"],
                       "paragraph": x["legacy"]["source_paragraphs"][0], "head": x["prompt"][:40],
                       "reason": ("near_duplicate_in_batch" if nd[x["id"]][0] in {y["id"] for y in items}
                                  else "near_duplicate_existing"),
                       "existing_id": nd[x["id"]][0], "similarity": nd[x["id"]][1]})
    items = [y for y in items if y["id"] not in nd]

    ids = Counter(x["id"] for x in items)
    dup = [i for i, c in ids.items() if c > 1]
    if dup:
        raise SystemExit("[id 冲突] %s" % dup[:5])
    need = {f for x in items for f in re.findall(r"\]\((figures/[^)]+)\)", x["prompt"] + x["solution"])}
    if need - set(used):
        raise SystemExit("[自检失败] 引用了未知图片：%s" % sorted(need - set(used))[:5])
    print("[WP1f] 新题 %d 条；未收录 %d 条 %s；选择题 %d（有答案 %d）；引用图片 %d 张" % (
        len(items), len(manual), dict(Counter(m["reason"] for m in manual)),
        sum(1 for x in items if x["answer_type"] == "choice"), sum(1 for x in items if x["answer_final"]), len(need)))
    if not args.write:
        return {"items": items, "manual": manual, "need": need, "used": used}

    wp2.export_images(need, used)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"wp": "WP1", "title": "人教版九上圆章节主干题型（第六批）：求与圆有关的阴影部分的面积的技巧"
                                          " + 圆中的计算与证明的综合大题专项训练（两套教辅资料全部题型全部收录，"
                                          "无模型指定）",
                   "generated_by": "scripts/wp1f_shadow_area_comprehensive.py",
                   "sources": src_sha,
                   "summary": {"items": len(items), "manual_review": len(manual),
                               "manual_by_reason": dict(Counter(m["reason"] for m in manual))},
                   "manual_review": manual, "items": items}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, OUT_PATH)
    print("[写入] %s" % OUT_PATH)
    return 0


if __name__ == "__main__":
    r = main()
    sys.exit(r if isinstance(r, int) else 0)
