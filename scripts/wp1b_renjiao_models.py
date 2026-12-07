# -*- coding: utf-8 -*-
"""
wp1b_renjiao_models.py — 题库质量提升方案 WP1b：为最缺题的解题模型补充新题

来源：D:\\朱雨辰\\初中母题（人教版+通用版）\\初中数学母题（人教版.分年级）下的“教师版”docx
（342 个，此前从未进入切片题库）。这些文件按“【题型N 名称】→【例N】/【变式N-k】→【答案】/【分析】/【详解】/【解答】”
组织，每个题型正好对应一个解题模型，比按专题查表标注可靠得多。

做法：
  1. 只处理 MAPPING 中**人工审定**的（文件, 题型号）→ model_id；题型名必须含预期关键词，否则直接失败；
  2. 复用 WP2 的 DocRenderer 保真渲染（OMML→$LaTeX$、上下标、行内公式图、配图、填空答案挖空、水印剔除）；
  3. 每道【例】/【变式】整题作为一条新切片（不拆小问），题干到第一个【答案】/【分析】/【详解】/【解答】为止；
  4. 选择题拆出 options，并从【答案】或“故选X”取 answer_final（gradable 仍为 false，待 WP8 核验）；
  5. 题干写“如图”却没有配图、题干含解答、没有解答的，不收录，列入 manual_review。

产出：data/slice_additions/wp1b_renjiao_models.json（由 migrate_slices_v3.py 追加），图片在 figures/renjiao/<代号>/。
新题 status 由迁移按与旧库相同的口径计算（有源解答 → usable）；skills 留空、label_source=curated，待 WP6 补标。

用法（cn-math-taxonomy 目录下）：
  python scripts/wp1b_renjiao_models.py --check
  python scripts/wp1b_renjiao_models.py --write
"""
import argparse
import difflib
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict

import migrate_slices_v3 as mig
import wp2_reextract_from_source as wp2

ROOT = mig.ROOT
DATA = mig.DATA
SRC_ROOT = os.path.join(wp2.WORKSPACE_ROOT, "初中母题（人教版+通用版）", "初中数学母题（人教版.分年级）")
OUT_REL = "data/slice_additions/wp1b_renjiao_models.json"
OUT_PATH = os.path.join(ROOT, *OUT_REL.split("/"))

# （相对 SRC_ROOT 的文件, 题型号）→ (model_id, 题型名必须包含的关键词)
MAPPING = {
    (r"6.九年级下册\26.1 反比例函数【十大题型】（人教版）（教师版）.docx", 5): ("model_inverse_variation_area", "k的几何意义"),
    (r"6.九年级下册\26.1 反比例函数【十大题型】（人教版）（教师版）.docx", 6): ("model_inverse_variation_area", "k的几何意义"),
    (r"6.九年级下册\26.1 反比例函数【十大题型】（人教版）（教师版）.docx", 10): ("model_inverse_variation_area", "几何图形综合"),
    (r"3.八年级上册\第一套\12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx", 4): ("model_three_equal_angles", "一线三等角"),
    (r"3.八年级上册\第一套\12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx", 5): ("model_midpoint_rotation", "倍长中线"),
    (r"3.八年级上册\第一套\12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx", 6): ("model_intercept_extend", "截长补短"),
    (r"3.八年级上册\第一套\12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx", 7): ("model_hand_in_hand", "手拉手"),
    (r"3.八年级上册\第一套\12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx", 8): ("model_angle_bisector", "角平分线"),
    (r"3.八年级上册\第一套\12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx", 9): ("model_half_angle", "半角"),
    (r"3.八年级上册\第二套\12.4 全等三角形中的经典模型【六大题型】（人教版）（教师版）.docx", 4): ("model_three_equal_angles", "一线三等角"),
    (r"3.八年级上册\第二套\12.4 全等三角形中的经典模型【六大题型】（人教版）（教师版）.docx", 5): ("model_midpoint_rotation", "倍长中线"),
    (r"3.八年级上册\第二套\12.4 全等三角形中的经典模型【六大题型】（人教版）（教师版）.docx", 6): ("model_intercept_extend", "截长补短"),
    (r"3.八年级上册\第一套\11.6 三角形中的八大经典模型【八大题型】（人教版）（教师版）.docx", 2): ("model_figure8_dart", "8字"),
    (r"3.八年级上册\第一套\11.6 三角形中的八大经典模型【八大题型】（人教版）（教师版）.docx", 4): ("model_figure8_dart", "飞镖"),
    (r"3.八年级上册\第二套\11.5 角度计算中的经典模型【八大题型】（人教版）（教师版）.docx", 3): ("model_figure8_dart", "8字"),
    (r"3.八年级上册\第二套\11.5 角度计算中的经典模型【八大题型】（人教版）（教师版）.docx", 4): ("model_figure8_dart", "飞镖"),
    (r"6.九年级下册\27.8 相似三角形的常见模型【八大题型】（人教版）（教师版）.docx", 7): ("model_hand_in_hand", "手拉手"),
    (r"6.九年级下册\27.8 相似三角形的常见模型【八大题型】（人教版）（教师版）.docx", 8): ("model_three_equal_angles", "一线三角"),
    (r"3.八年级上册\第一套\13.6 轴对称图形中的最值问题十大考点（人教版）（教师版）.docx", 10): ("model_fermat_point", "费马点"),
}

# 第二批（2026-11-21）：题型与模型并非一一对应，逐题要求【分析】/【详解】中出现模型特征（全部正则须命中）
_ARROW = [r"圆", r"共线|最大值|最小值|最值"]
_MELON = [r"(在|沿)[^，。；]{0,14}(射线|直线|圆|线段)[^，。；]{0,8}上(运动|移动)|轨迹|随[^，。；]{0,8}(运动|移动)"]
_MID4 = [r"中线|中位线|三线合一|中点"]
_BIS = [r"平分", r"⊥|垂|∥|平行|截取|≌|全等"]
MAPPING2 = {
    (r"5.九年级上册\第一套\24.1 圆的基本认识【九大题型】（人教版）（教师版）.docx", 9): ("model_arrow_heart", "圆上点的距离的最值", _ARROW),
    (r"5.九年级上册\第一套\24.14 圆章末十大题型总结（拔尖篇）（人教版）（教师版）.docx", 4): ("model_arrow_heart", "点与圆的位置关系", _ARROW),
    (r"5.九年级上册\第一套\23.1 图形的旋转【十大题型】（人教版）（教师版）.docx", 10): ("model_melon_bean", "旋转中的最值", _MELON),
    (r"5.九年级上册\第二套\23.1 旋转【十大题型】（人教版）（教师版）.docx", 9): ("model_melon_bean", "旋转中的最值", _MELON),
    (r"3.八年级上册\第一套\13.10 轴对称章末十大题型总结（拔尖篇）（人教版）（教师版）.docx", 10): ("model_midpoint_four", "斜边中线", _MID4),
    (r"4.八年级下册\18.4 矩形的性质与判定【九大题型】（人教版）（教师版）.docx", 9): ("model_midpoint_four", "斜边的中线", _MID4),
    (r"4.八年级下册\18.6 三角形的中位线【九大题型】（人教版）（教师版）.docx", 5): ("model_midpoint_four", "中位线求最值", _MID4),
    (r"4.八年级下册\18.6 三角形的中位线【九大题型】（人教版）（教师版）.docx", 9): ("model_midpoint_four", "中位线有关的证明", _MID4),
    (r"4.八年级下册\21.3 期中期末专项复习之平行四边形二十二大必考点（人教版）（教师版）.docx", 18): ("model_midpoint_four", "中点四边形", _MID4),
    (r"3.八年级上册\第一套\13.2 等腰三角形的性质与判定【十大题型】（人教版）（教师版）.docx", 4): ("model_midpoint_four", "三线合一证明", _MID4),
    (r"3.八年级上册\第二套\16.3 期中期末专项复习之轴对称十六大必考点（人教版）（教师版）.docx", 8): ("model_midpoint_four", "三线合一证明", _MID4),
    (r"3.八年级上册\第一套\13.5 角平分线的判定与性质【八大题型】（人教版）（教师版）.docx", 3): ("model_angle_bisector", "角平分线的性质证明", _BIS),
    (r"3.八年级上册\第一套\13.5 角平分线的判定与性质【八大题型】（人教版）（教师版）.docx", 6): ("model_angle_bisector", "性质与判定综合", _BIS),
    (r"3.八年级上册\第一套\13.10 轴对称章末十大题型总结（拔尖篇）（人教版）（教师版）.docx", 8): ("model_angle_bisector", "角平分线的综合应用", _BIS),
    (r"3.八年级上册\第二套\12.3 角的平分线的性质【七大题型】（人教版）（教师版）.docx", 4): ("model_angle_bisector", "角平分线的性质与全等", _BIS),
    (r"3.八年级上册\第二套\16.2 期中期末专项复习之全等三角形十六大必考点（人教版）（教师版）.docx", 14): ("model_angle_bisector", "综合求值", _BIS),
    (r"3.八年级上册\第二套\16.2 期中期末专项复习之全等三角形十六大必考点（人教版）（教师版）.docx", 15): ("model_angle_bisector", "综合证明", _BIS),
    (r"5.九年级上册\第一套\24.11 圆的常用辅助线及作法四大题型（人教版）（教师版）.docx", 3): ("model_opposite_supplementary", "对角互补", [r"对角互补|共圆"]),
}
MAPPING = {k: (v[0], v[1], None) for k, v in MAPPING.items()}
MAPPING.update(MAPPING2)

TX = re.compile(r"^【(?:题型|考点)\s*(\d+)\s*(.*?)】\s*$")
STOP = re.compile(r"^【(题型|考点|知识点)\s*\d+")
QSTART = re.compile(r"^【(例|变式)\s*(\d+)(?:-(\d+))?】\s*")
NUMSTART = re.compile(r"^\s*(\d{1,2})\s*[．.、](?!\d)\s*")
MARK = re.compile(r"^\s*【(答案|分析|详解|解答|解析)】")
ANS_LINE = re.compile(r"^\s*【答案】\s*(.*)$")
OPT_LINE = re.compile(r"^\s*A\s*[．.、]")
OPT_SPLIT = re.compile(r"(?:(?<=^)|(?<=[\s\t]))([A-D])\s*[．.、]\s*")
GUXUAN = re.compile(r"故选[:：]?\s*([A-D])\b")
REGION = re.compile(r"^[（(]([^）)]{2,24})[）)]")
FIG = re.compile(r"!\[题目配图\]\(([^)]+)\)")
BLANK_TOKEN = re.compile(r"⟦(.*?)⟧", re.S)
BLANK_FILL = "\u3000\u3000\u3000\u3000"
CJK = re.compile(r"[\u4e00-\u9fff]")
NEAR_DUP = 0.90  # 与现有未退役条目的题干汉字序列相似度达到此值即视为同一道题（换了地区标注、公式写法不同）


def cjk_key(s):
    return "".join(CJK.findall(re.sub(r"!\[[^\]]*\]\([^)]*\)|\$[^$]*\$", "", s or "")))[:200]


def near_duplicates(items):
    """新题与上游（本脚本产出之前）未退役条目的近似重复。返回 {新题 id: (现有 id, 相似度)}。"""
    state, _ = mig.build_state(upto="wp1b_renjiao_models")
    pool = [(cjk_key(x["prompt"]), x["id"]) for x in state if x["status"] != "retired"]
    out = {}
    for it in items:
        ka = cjk_key(it["prompt"])
        if len(ka) < 12:
            continue
        best = (0.0, None)
        for kb, xid in pool:
            if abs(len(kb) - len(ka)) > 0.6 * len(ka):
                continue
            sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
            if sm.quick_ratio() < NEAR_DUP:
                continue
            r = sm.ratio()
            if r > best[0]:
                best = (r, xid)
        if best[0] >= NEAR_DUP:
            out[it["id"]] = (best[1], round(best[0], 3))
    return out


def sha16(s):
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:16]


def file_code(rel):
    m = re.search(r"(\d{2})\.(\d+)", os.path.basename(rel))
    sec = "%s_%s" % (m.group(1), m.group(2)) if m else sha16(rel)[:6]
    return sec + ("b" if "第二套" in rel else "a")


def parse_options(line):
    parts = OPT_SPLIT.split(line.strip())
    opts, it = [], iter(parts[1:])
    for key, text in zip(it, it):
        opts.append({"key": key, "text": text.strip()})
    return opts if [o["key"] for o in opts] == ["A", "B", "C", "D"][:len(opts)] and len(opts) >= 2 else None


def sections(lines):
    """正文中各题型的 (题型号, 名称, 起始行, 结束行)：取每个题型标题的最后一次出现（第一次在目录里）。"""
    last = {}
    for k, (_, p) in enumerate(lines):
        m = TX.match(p)
        if m:
            last[int(m.group(1))] = (k, m.group(2).strip())
    pos = sorted((k, n, name) for n, (k, name) in last.items())
    out = []
    for i, (k, n, name) in enumerate(pos):
        e = pos[i + 1][0] if i + 1 < len(pos) else len(lines)
        out.append((n, name, k, e))
    return out


def questions(lines, s, e):
    starts = [k for k in range(s + 1, e) if QSTART.match(lines[k][1])]
    if not starts:
        # “四大题型”类文件不用【例】，而是 1．2．3． 顺序编号；只接受严格递增的编号，避免把解答中的编号当成题
        want = 1
        for k in range(s + 1, e):
            m = NUMSTART.match(lines[k][1])
            if m and int(m.group(1)) == want:
                starts.append(k)
                want += 1
    for i, k in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else e
        for t in range(k + 1, end):
            if STOP.match(lines[t][1]):
                end = t
                break
        yield k, end


def build_item(rel, code, sec_n, sec_name, model, lines, k, end):
    m = QSTART.match(lines[k][1])
    if m:
        kind, a, b, head = m.group(1), m.group(2), m.group(3), QSTART
    else:
        m = NUMSTART.match(lines[k][1])
        kind, a, b, head = "题", m.group(1), None, NUMSTART
    body = []
    for t in range(k, end):
        r, p = lines[t]
        r2, p2 = wp2.AD_INLINE.sub("", r).rstrip(), wp2.AD_INLINE.sub("", p).rstrip()
        if wp2.AD_LINE.search(p2):
            continue
        if t == k:
            r2, p2 = head.sub("", r2, count=1), head.sub("", p2, count=1)
        if r2 or p2:
            body.append((r2, p2))
    sol_i = next((i for i, (_, p) in enumerate(body) if MARK.match(p)), None)
    if sol_i is None:
        return None, "no_solution"
    stem_l, sol_l = body[:sol_i], body[sol_i:]
    stem = BLANK_TOKEN.sub(BLANK_FILL, "\n".join(r for r, _ in stem_l)).strip()
    blanks = [z for z in BLANK_TOKEN.findall("\n".join(r for r, _ in stem_l))]
    sol = BLANK_TOKEN.sub(r"\1", "\n".join(r for r, _ in sol_l)).strip()
    if not stem:
        return None, "empty_stem"
    if mig.SOLUTION_IN_PROMPT.search(mig.clean_text(stem)):
        return None, "solution_in_stem"
    figs = sorted(set(FIG.findall(stem)))
    if "如图" in stem and not figs:
        return None, "figure_missing"
    ans_raw = None
    for r, p in sol_l:
        am = ANS_LINE.match(r)
        if am:
            ans_raw = BLANK_TOKEN.sub(r"\1", am.group(1)).strip() or None
            break
    options, answer_final, answer_type = None, None, "unknown"
    opt_lines = [r for r, p in stem_l if OPT_LINE.match(p)]
    if opt_lines:
        options = parse_options(" ".join(opt_lines))
    if options:
        answer_type = "choice"
        cand = None
        if ans_raw:
            mm = re.match(r"^\s*([A-D])\b", ans_raw)
            cand = mm.group(1) if mm else None
        gx = GUXUAN.findall(sol)
        if gx and cand and gx[-1] != cand:
            return None, "answer_conflict"
        cand = cand or (gx[-1] if gx else None)
        if cand in {o["key"] for o in options}:
            answer_final = cand
    region = REGION.match(head.sub("", lines[k][1], count=1))
    sub_title = ("第%s题" % a) if kind == "题" else "%s%s%s" % (kind, a, ("-" + b) if b else "")
    qid = "sliced_rj_%s_t%d_%s%s%s" % (code, sec_n, {"例": "e", "变式": "v", "题": "q"}[kind], a, ("_" + b) if b else "")
    item = {
        "id": qid, "status": "usable", "issues": [], "title": "%s · %s" % (sec_name, sub_title),
        "prompt": stem, "options": options, "answer_type": answer_type, "answer_final": answer_final,
        "answer_raw": ans_raw, "gradable": bool(options and answer_final), "solution": sol, "figures": figs, "solution_figures": [],
        "needs_figure": False, "difficulty": "standard", "variation_type": "procedural",
        "hints": {"H0": "", "H1": "", "H2": "", "H3": "", "H4": ""},
        "labels": {"model_id": model, "skills": [], "label_source": "curated"},
        "provenance": {"extractor": "renjiao_tixing_docx", "source_file": os.path.basename(rel),
                       "source_name": sec_name, "source_type": "renjiao_teacher_docx",
                       "mother_source": region.group(1) if region else None,
                       "topic_number": re.search(r"(\d{2}\.\d+)", os.path.basename(rel)).group(1),
                       "topic_name": re.sub(r"（人教版）.*$", "", os.path.basename(rel)).strip(),
                       "chapter": rel.split("\\")[0], "page": None, "mother_index": sec_n, "sub_index": 1,
                       "sub_title": sub_title},
        "dedup": {"stem_hash": "0" * 16, "group_size": 1, "canonical_id": None},
        "verify": {"method": None, "result": None, "at": None, "note": None},
        "legacy": {"added_by": OUT_REL, "requires_content_sha16": sha16(stem + "\x00" + sol),
                   "source_paragraphs": [k, end], "blank_answers": blanks},
        "decisions": [], "patches": [],
    }
    return item, None


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)

    by_file = defaultdict(dict)
    for (rel, n), v in MAPPING.items():
        by_file[rel][n] = v
    items, manual, used, src_sha = [], [], {}, {}
    per_model = Counter()
    for rel in sorted(by_file):
        path = os.path.join(SRC_ROOT, rel)
        code = file_code(rel)
        rd = wp2.DocRenderer(path, "figures/renjiao/%s" % code, None)
        lines = rd.lines()
        with open(path, "rb") as fh:
            src_sha[os.path.basename(rel)] = hashlib.sha256(fh.read()).hexdigest()
        secs = {n: (name, s, e) for n, name, s, e in sections(lines)}
        for n, (model, kw, require) in sorted(by_file[rel].items()):
            if n not in secs:
                raise SystemExit("[映射失败] %s 中找不到题型 %d" % (rel, n))
            name, s, e = secs[n]
            if kw not in name:
                raise SystemExit("[映射失败] %s 题型 %d 名为“%s”，不含预期关键词“%s”" % (rel, n, name, kw))
            for k, end in questions(lines, s, e):
                it, why = build_item(rel, code, n, name, model, lines, k, end)
                if it is not None and require:
                    miss = [rx for rx in require if not re.search(rx, mig.clean_text(it["solution"]))]
                    if miss:
                        it, why = None, "model_evidence_missing"
                if it is None:
                    manual.append({"source_file": os.path.basename(rel), "tixing": n, "paragraph": k,
                                   "head": lines[k][1][:40], "reason": why})
                    continue
                items.append(it)
                per_model[model] += 1
        used.update(rd.used_images)

    nd = near_duplicates(items)
    kept = []
    for it in items:
        if it["id"] in nd:
            continue
        ka = cjk_key(it["prompt"])
        hit = None
        if len(ka) >= 12:
            for kb, kid in kept:
                sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
                if sm.quick_ratio() >= NEAR_DUP and sm.ratio() >= NEAR_DUP:
                    hit = (kid, round(sm.ratio(), 3))
                    break
        if hit:
            nd[it["id"]] = hit
        else:
            kept.append((ka, it["id"]))
    for x in [y for y in items if y["id"] in nd]:
        manual.append({"source_file": x["provenance"]["source_file"], "tixing": x["provenance"]["mother_index"],
                       "paragraph": x["legacy"]["source_paragraphs"][0], "head": x["prompt"][:40],
                       "reason": "near_duplicate_in_batch" if nd[x["id"]][0].startswith("sliced_rj_") else "near_duplicate_existing",
                       "existing_id": nd[x["id"]][0], "similarity": nd[x["id"]][1]})
        per_model[x["labels"]["model_id"]] -= 1
    items = [y for y in items if y["id"] not in nd]
    ids = Counter(x["id"] for x in items)
    dup = [i for i, c in ids.items() if c > 1]
    if dup:
        raise SystemExit("[id 冲突] %s" % dup[:5])
    need = {f for x in items for f in re.findall(r"\]\((figures/[^)]+)\)", x["prompt"] + x["solution"])}
    if need - set(used):
        raise SystemExit("[自检失败] 引用了未知图片：%s" % sorted(need - set(used))[:5])
    print("[WP1b] 新题 %d 条 %s；未收录 %d 条 %s；选择题 %d（有答案 %d）；引用图片 %d 张" % (
        len(items), dict(per_model), len(manual), dict(Counter(m["reason"] for m in manual)),
        sum(1 for x in items if x["answer_type"] == "choice"), sum(1 for x in items if x["answer_final"]), len(need)))
    if not args.write:
        return {"items": items, "manual": manual, "need": need, "used": used}

    wp2.export_images(need, used)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"wp": "WP1b", "title": "人教版教师版【题型】→ 解题模型：补充最缺题模型的新题",
                   "generated_by": "scripts/wp1b_renjiao_models.py",
                   "mapping": [{"file": os.path.basename(r), "tixing": n, "model_id": v[0], "keyword": v[1],
                                "require": v[2]} for (r, n), v in sorted(MAPPING.items())],
                   "sources": src_sha,
                   "summary": {"items": len(items), "by_model": dict(per_model), "manual_review": len(manual)},
                   "manual_review": manual, "items": items}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, OUT_PATH)
    print("[写入] %s" % OUT_PATH)
    return 0


if __name__ == "__main__":
    r = main()
    sys.exit(r if isinstance(r, int) else 0)
