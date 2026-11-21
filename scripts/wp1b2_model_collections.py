# -*- coding: utf-8 -*-
"""
wp1b2_model_collections.py — 题库质量提升方案 WP1b（第二批）：专题合集 docx 中的胡不归 / 阿氏圆 / 瓜豆原理

来源：D:\\朱雨辰\\初中几何模型资料杂集\\ 下两份带完整解析的专题合集
  * 胡不归-阿氏圆问题-5.31.docx：“一．胡不归问题”“二．阿氏圆问题”两节
  * 瓜豆原理.docx：“一、种直线得直线”“二、种曲线得曲线”“三、种圆得圆”三节
组织方式：“典型例题N-M / 变式训练N-M” → 题干 → 【分析】/【解答】 → 【小结】。

做法：
  1. 按节标题确定模型（SECTION_MODEL，人工审定；节标题必须含关键词，否则失败）；
  2. 复用 WP2 的 DocRenderer 保真渲染；块边界 = 下一个“典型例题/变式训练”、下一个节标题、【小结】，
     或解答开始后出现的“1.”“2.”式模型讲解编号；
  3. 题干到第一个【分析】/【解答】/【详解】为止；【小结】不计入解答；去掉排版残留的“    图1”；
  4. 不收录：没有解答（变式训练多数无解析）、题干没有设问、“如图”却无图、与现有题库或本批其他题近似重复。

产出：data/slice_additions/wp1b2_model_collections.json（由 migrate_slices_v3.py 追加），图片在 figures/mcoll/<代号>/。

用法（cn-math-taxonomy 目录下）：
  python scripts/wp1b2_model_collections.py --check
  python scripts/wp1b2_model_collections.py --write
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

ROOT = mig.ROOT
DATA = mig.DATA
SRC_DIR = os.path.join(wp2.WORKSPACE_ROOT, "初中几何模型资料杂集")
OUT_REL = "data/slice_additions/wp1b2_model_collections.json"
OUT_PATH = os.path.join(ROOT, *OUT_REL.split("/"))

# 文件 → (代号, [(节标题关键词, model_id), ...])
SOURCES = {
    "胡不归-阿氏圆问题-5.31.docx": ("hbg", [("胡不归", "model_hu_bu_gui"), ("阿氏圆", "model_apollonius_circle")]),
    "瓜豆原理.docx": ("gd", [("种直线得直线", "model_melon_bean"), ("种曲线得曲线", "model_melon_bean"),
                            ("种圆得圆", "model_melon_bean")]),
}
SECTION = re.compile(r"^\s*([一二三四五六])\s*[．、.]\s*(\S.*)$")
BLOCK = re.compile(r"^\s*(典型例题|变式训练)\s*(\d+)\s*[-－—]\s*(\d+)\s*")
SOL = re.compile(r"^\s*【(分析|解答|详解|解析)】")
SUMMARY = re.compile(r"^\s*【小结】")
LECTURE_NUM = re.compile(r"^\s*\d\s*[.．]\s*\S|^\s*\d\s*[.．]?\s*$")
LAYOUT_CAPTION = re.compile(r"[ \u3000]{3,}图\s*\d+\s*$")
FIG = re.compile(r"!\[题目配图\]\(([^)]+)\)")
BLANK_TOKEN = re.compile(r"⟦(.*?)⟧", re.S)
BLANK_FILL = "\u3000\u3000\u3000\u3000"
OPT_LINE = re.compile(r"^\s*A\s*[．.、]")
OPT_SPLIT = re.compile(r"(?:(?<=^)|(?<=[\s\t]))([A-D])\s*[．.、]\s*")
GUXUAN = re.compile(r"故选[:：]?\s*([A-D])\b")
CJK = re.compile(r"[\u4e00-\u9fff]")
NEAR_DUP = 0.90


def sha16(s):
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:16]


def cjk_key(s):
    return "".join(CJK.findall(re.sub(r"!\[[^\]]*\]\([^)]*\)|\$[^$]*\$", "", s or "")))[:200]


def parse_options(line):
    parts = OPT_SPLIT.split(line.strip())
    opts, it = [], iter(parts[1:])
    for key, text in zip(it, it):
        opts.append({"key": key, "text": text.strip()})
    return opts if [o["key"] for o in opts] == ["A", "B", "C", "D"][:len(opts)] and len(opts) >= 2 else None


def blocks(lines, sections):
    """产出 (节模型, 节名, kind, n, m, 起始行, 结束行)。"""
    cur_model = cur_name = None
    i = 0
    while i < len(lines):
        p = lines[i][1]
        sm = SECTION.match(p)
        if sm:
            name = sm.group(2).strip()
            hit = [mid for kw, mid in sections if kw in name]
            cur_model, cur_name = (hit[0], name) if hit else (None, name)
            i += 1
            continue
        bm = BLOCK.match(p)
        if bm and cur_model:
            j, sol_started = i + 1, False
            while j < len(lines):
                q = lines[j][1]
                if BLOCK.match(q) or SECTION.match(q) or SUMMARY.match(q):
                    break
                if SOL.match(q):
                    sol_started = True
                elif sol_started and LECTURE_NUM.match(q):
                    break
                elif not sol_started and re.match(r"^\s*\d\s*[.．]?\s*$", q):
                    break
                j += 1
            yield cur_model, cur_name, bm.group(1), int(bm.group(2)), int(bm.group(3)), i, j
            i = j
            continue
        i += 1


def build(fname, code, model, sec_name, kind, n, m, lines, s, e):
    body = []
    for t in range(s, e):
        r, p = lines[t]
        r2, p2 = wp2.AD_INLINE.sub("", r).rstrip(), wp2.AD_INLINE.sub("", p).rstrip()
        if wp2.AD_LINE.search(p2):
            continue
        if t == s:
            r2, p2 = BLOCK.sub("", r2, count=1), BLOCK.sub("", p2, count=1)
        r2 = LAYOUT_CAPTION.sub("", r2).rstrip()
        if r2 or p2:
            body.append((r2, p2))
    si = next((k for k, (_, p) in enumerate(body) if SOL.match(p)), None)
    if si is None:
        return None, "no_solution"
    stem = BLANK_TOKEN.sub(BLANK_FILL, "\n".join(r for r, _ in body[:si])).strip()
    sol = BLANK_TOKEN.sub(r"\1", "\n".join(r for r, _ in body[si:])).strip()
    if len(cjk_key(stem)) < 12 or not wp2.ASK_CUE.search(wp2.IMG_MD.sub("", stem)):
        return None, "no_question_in_stem"
    if mig.SOLUTION_IN_PROMPT.search(mig.clean_text(stem)):
        return None, "solution_in_stem"
    figs = sorted(set(FIG.findall(stem)))
    if "如图" in stem and not figs:
        return None, "figure_missing"
    options, answer_final, answer_type = None, None, "unknown"
    opt_lines = [r for r, p in body[:si] if OPT_LINE.match(p)]
    if opt_lines:
        options = parse_options(" ".join(opt_lines))
    if options:
        answer_type = "choice"
        gx = GUXUAN.findall(sol)
        if gx and gx[-1] in {o["key"] for o in options}:
            answer_final = gx[-1]
    sub_title = "%s%d-%d" % (kind, n, m)
    qid = "sliced_mc_%s_%s%d_%d" % (code, "e" if kind == "典型例题" else "v", n, m)
    item = {
        "id": qid, "status": "usable", "issues": [], "title": "%s · %s" % (sec_name, sub_title),
        "prompt": stem, "options": options, "answer_type": answer_type, "answer_final": answer_final,
        "answer_raw": None, "gradable": False, "solution": sol, "figures": figs, "solution_figures": [],
        "needs_figure": False, "difficulty": "advanced", "variation_type": "integrated",
        "hints": {"H0": "", "H1": "", "H2": "", "H3": "", "H4": ""},
        "labels": {"model_id": model, "skills": [], "label_source": "curated"},
        "provenance": {"extractor": "model_collection_docx", "source_file": fname, "source_name": sec_name,
                       "source_type": "geometry_model_collection_docx", "mother_source": None,
                       "topic_number": code, "topic_name": os.path.splitext(fname)[0], "chapter": None,
                       "page": None, "mother_index": n, "sub_index": m, "sub_title": sub_title},
        "dedup": {"stem_hash": "0" * 16, "group_size": 1, "canonical_id": None},
        "verify": {"method": None, "result": None, "at": None, "note": None},
        "legacy": {"added_by": OUT_REL, "requires_content_sha16": sha16(stem + "\x00" + sol),
                   "source_paragraphs": [s, e]},
        "decisions": [], "patches": [],
    }
    return item, None


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)

    items, manual, used, src_sha = [], [], {}, {}
    for fname in sorted(SOURCES):
        code, sections = SOURCES[fname]
        path = os.path.join(SRC_DIR, fname)
        rd = wp2.DocRenderer(path, "figures/mcoll/%s" % code, None)
        lines = rd.lines()
        with open(path, "rb") as fh:
            src_sha[fname] = hashlib.sha256(fh.read()).hexdigest()
        found = {kw for kw, _ in sections if any(SECTION.match(p) and kw in p for _, p in lines)}
        if found != {kw for kw, _ in sections}:
            raise SystemExit("[映射失败] %s 缺少节标题：%s" % (fname, sorted({kw for kw, _ in sections} - found)))
        for model, sec_name, kind, n, m, s, e in blocks(lines, sections):
            it, why = build(fname, code, model, sec_name, kind, n, m, lines, s, e)
            if it is None:
                manual.append({"source_file": fname, "block": "%s%d-%d" % (kind, n, m), "paragraph": s, "reason": why})
                continue
            items.append(it)
        used.update(rd.used_images)

    # 近似重复：与上游未退役条目、以及本批已收录条目
    state, _ = mig.build_state(upto="wp1b2_model_collections")
    pool = [(cjk_key(x["prompt"]), x["id"]) for x in state if x["status"] != "retired"]
    kept = []
    for it in items:
        ka = cjk_key(it["prompt"])
        best = (0.0, None)
        for kb, xid in pool + kept:
            if abs(len(kb) - len(ka)) > 0.6 * max(len(ka), 1):
                continue
            sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
            if sm.quick_ratio() < NEAR_DUP:
                continue
            r = sm.ratio()
            if r > best[0]:
                best = (r, xid)
        if best[0] >= NEAR_DUP:
            manual.append({"source_file": it["provenance"]["source_file"], "block": it["provenance"]["sub_title"],
                           "paragraph": it["legacy"]["source_paragraphs"][0], "reason": "near_duplicate",
                           "existing_id": best[1], "similarity": round(best[0], 3)})
            it["_drop"] = True
        else:
            kept.append((ka, it["id"]))
    items = [x for x in items if not x.get("_drop")]

    dup = [i for i, c in Counter(x["id"] for x in items).items() if c > 1]
    if dup:
        raise SystemExit("[id 冲突] %s" % dup[:5])
    need = {f for x in items for f in re.findall(r"\]\((figures/[^)]+)\)", x["prompt"] + x["solution"])}
    if need - set(used):
        raise SystemExit("[自检失败] 引用了未知图片：%s" % sorted(need - set(used))[:5])
    per_model = Counter(x["labels"]["model_id"] for x in items)
    print("[WP1b-2] 新题 %d 条 %s；未收录 %d 条 %s；引用图片 %d 张" % (
        len(items), dict(per_model), len(manual), dict(Counter(m["reason"] for m in manual)), len(need)))
    if not args.write:
        return {"items": items, "manual": manual, "need": need, "used": used}

    wp2.export_images(need, used)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"wp": "WP1b", "title": "专题合集 docx：胡不归 / 阿氏圆 / 瓜豆原理",
                   "generated_by": "scripts/wp1b2_model_collections.py",
                   "sections": {f: [{"keyword": kw, "model_id": mid} for kw, mid in v[1]] for f, v in SOURCES.items()},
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
