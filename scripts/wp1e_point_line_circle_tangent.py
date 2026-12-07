# -*- coding: utf-8 -*-
"""
wp1e_point_line_circle_tangent.py — 题库质量提升方案 WP1（第五批）：
补齐人教版九上《第24章 圆》两个教材主干题型——"点和圆、直线和圆的位置关系"与
"切线的判定和性质"（两套教辅资料共3个教师版docx），同WP1d做法：这几个主题本身
不对应任何解题模型（model_id），只是基础定理/判定方法应用，因此不做模型人工
指定，全部题型全部例题变式一律收录。

背景：2026-12-04圆章节教材覆盖率核查发现题库对这两个主题覆盖率均为0%（点和圆/
直线和圆位置关系+切线判定性质两套共105条，题库现有0条对应）。

来源（3个教师版docx，均在 初中母题（人教版+通用版）\初中数学母题（人教版.分年级）\5.九年级上册\ 下）：
  第一套\24.5 点和圆、直线和圆的位置关系【九大题型】（人教版）（教师版）.docx
  第一套\24.6 切线的判定和性质【九大题型】（人教版）（教师版）.docx
  第二套\24.6 直线与圆的位置关系及切线的判定与性质【十大题型】（人教版）（教师版）.docx

做法：复用 wp1b_renjiao_models 的 sections()/questions()/build_item() 等（文档结构
完全一致），和 WP2 的 DocRenderer 保真渲染（OMML→LaTeX、上下标、行内图、填空挖空）；
不做 MAPPING 筛选，文件内全部【题型】、全部【例】/【变式】一律收录，model_id 统一为
None，skills 留空（label_source=curated），待 WP6b 技能重标脚本按文本内容统一打标；
去重：与现有活跃题库、以及本批次内部做基于汉字序列的相似度去重，similarity>=0.90
判定为重复，保留先出现者；不收录：没有解答、题干没有设问、"如图"却无图、选择题答案冲突。

产出：data/slice_additions/wp1e_point_line_circle_tangent.json（由 migrate_slices_v3.py
追加），图片在 figures/renjiao/<代码>/（代码形如 24_5a=24.5第一套、24_6b=24.6第二套）。

用法（cn-math-taxonomy 目录下）：
  python scripts/wp1e_point_line_circle_tangent.py --check
  python scripts/wp1e_point_line_circle_tangent.py --write
"""
import argparse
import difflib
import hashlib
import io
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
OUT_REL = "data/slice_additions/wp1e_point_line_circle_tangent.json"
OUT_PATH = os.path.join(ROOT, *OUT_REL.split("/"))

FILES = [
    "5.九年级上册\\第一套\\24.5 点和圆、直线和圆的位置关系【九大题型】（人教版）（教师版）.docx",
    "5.九年级上册\\第一套\\24.6 切线的判定和性质【九大题型】（人教版）（教师版）.docx",
    "5.九年级上册\\第二套\\24.6 直线与圆的位置关系及切线的判定与性质【十大题型】（人教版）（教师版）.docx",
]


def near_duplicates(items):
    """新题与当前活跃题库（完整重放，不加 upto 截断）未退役条目的近似重复。
    不用 upto 历史快照：本批次是在 WP2/WP3/WP6/WP7/WP10 等全部已完成之后新增的，
    若按本脚本文件名截断会把排在它之后的下游补丁/决策都排除掉，与当前真实活跃题库不一致
    （WP1d 曾实测触发 wp10_resolve_strict_blockers.json 的前提哈希失配）。返回 {新题 id: (现有 id, 相似度)}。"""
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
        if not secs:
            raise SystemExit("[解析失败] %s 未找到任何【题型N】小节" % rel)
        for n, name, s, e in secs:
            for k, end in rj.questions(lines, s, e):
                it, why = rj.build_item(rel, code, n, name, None, lines, k, end)
                if it is None:
                    manual.append({"source_file": os.path.basename(rel), "tixing": n, "paragraph": k,
                                   "head": lines[k][1][:40], "reason": why})
                    continue
                it["legacy"]["added_by"] = OUT_REL
                items.append(it)
        used.update(rd.used_images)

    # 去重：先对上游活跃题库，再在本批次内部顺序比对（两套资料同题型各出的题很可能命中）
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

    # 自检：个别源文件（本批次 24.6 第一套）用老版公式编辑器把部分证明过程的数学符号
    # 整段渲染成了几十张极小的 WMF 图片（非整页扫描图，是逐符号的行内公式），当前
    # Pillow 库没有 WMF 解码器，export_images() 遇到会直接抛 OSError。逐题检查引用
    # 的图片里是否有解码失败的 WMF/EMF，有则整题移入 manual_review，不强行收录
    # 残缺公式的题目。
    def wmf_undecodable(rel):
        rid, blob, ct = used[rel]
        if ct not in ("image/x-wmf", "image/x-emf"):
            return False
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(blob))
            try:
                im.load(dpi=192)
            except TypeError:
                im.load()
            return False
        except Exception:
            return True

    bad_wmf = {f for f in {r for x in items for r in re.findall(r"\]\((figures/[^)]+)\)", x["prompt"] + x["solution"])}
               if f in used and wmf_undecodable(f)}
    if bad_wmf:
        kept2 = []
        for x in items:
            refs = set(re.findall(r"\]\((figures/[^)]+)\)", x["prompt"] + x["solution"]))
            if refs & bad_wmf:
                manual.append({"source_file": x["provenance"]["source_file"], "tixing": x["provenance"]["mother_index"],
                               "paragraph": x["legacy"]["source_paragraphs"][0], "head": x["prompt"][:40],
                               "reason": "wmf_formula_undecodable", "bad_images": sorted(refs & bad_wmf)[:3]})
            else:
                kept2.append(x)
        items = kept2

    ids = Counter(x["id"] for x in items)
    dup = [i for i, c in ids.items() if c > 1]
    if dup:
        raise SystemExit("[id 冲突] %s" % dup[:5])
    need = {f for x in items for f in re.findall(r"\]\((figures/[^)]+)\)", x["prompt"] + x["solution"])}
    if need - set(used):
        raise SystemExit("[自检失败] 引用了未知图片：%s" % sorted(need - set(used))[:5])
    print("[WP1e] 新题 %d 条；未收录 %d 条 %s；选择题 %d（有答案 %d）；引用图片 %d 张" % (
        len(items), len(manual), dict(Counter(m["reason"] for m in manual)),
        sum(1 for x in items if x["answer_type"] == "choice"), sum(1 for x in items if x["answer_final"]), len(need)))
    if not args.write:
        return {"items": items, "manual": manual, "need": need, "used": used}

    wp2.export_images(need, used)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"wp": "WP1", "title": "人教版九上圆章节主干题型（第五批）：点和圆、直线和圆的位置关系 + 切线的判定和性质"
                                          "（两套教辅资料全部题型全部收录，无模型指定）",
                   "generated_by": "scripts/wp1e_point_line_circle_tangent.py",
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
