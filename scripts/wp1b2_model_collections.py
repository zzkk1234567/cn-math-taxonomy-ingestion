# -*- coding: utf-8 -*-
"""
wp1b2_model_collections.py — 题库质量提升方案 WP1b（第二批）：专题合集 docx 中的胡不归 / 阿氏圆 / 瓜豆原理

来源：D:\\朱雨辰\\初中几何模型资料杂集\\ 下两份带完整解析的专题合集
  * 胡不归-阿氏圆问题-5.31.docx：“一．胡不归问题”“二．阿氏圆问题”两节
  * 瓜豆原理.docx：“一、种直线得直线”“二、种曲线得曲线”“三、种圆得圆”三节

做法：
  1. 按节标题确定模型（SOURCES，人工审定；节标题必须含关键词，否则失败）；
  2. 复用 WP2 的 DocRenderer 保真渲染；题目分三类：典型例题（自带【分析】/【解答】）、变式训练与
     “中考真题”（解答在文末“参考答案”区，按“变式训练N-M”和“1. 2. …”编号对回原题）；
  3. 题干到第一个【分析】/【解答】/【详解】为止；【小结】不计入解答；去掉排版残留的“    图1”；
     题图锚定在解答行开头的移回题干；胡不归/阿氏圆混合文件中的中考题只看最后一个小问判定模型
     （有相似且无三角函数/特殊角/垂线 → 阿氏圆；有三角函数/特殊角/垂线 → 胡不归；都没有 → 转人工）；
  4. 不收录：没有解答、题干没有设问、“如图”却无图、与现有题库或本批其他题近似重复。
     参考答案只有一个结果、没有过程的，标 solution_source=answer_key_brief。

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
EXAM_HEAD = re.compile(r"^\s*中考真题\s*$")
KEY_HEAD = re.compile(r"^\s*参考答案\s*$")
NUMQ = re.compile(r"^\s*(\d{1,2})\s*[.．](?!\d)\s*\S")
ASK2 = re.compile(r"_{3,}|＿{2,}|最小值|最大值|最值|取值范围|路径长|轨迹|坐标为")
LEAD_IMGS = re.compile(r"^((?:!\[[^\]]*\]\([^)]+\)\s*)+)(?=【)")
NUM_HEAD = re.compile(r"^(\s*(?:!\[[^\]]*\]\([^)]+\)\s*)*)\d{1,2}\s*[.．]\s*")
BLOCK_HEAD = re.compile(r"^(\s*(?:!\[[^\]]*\]\([^)]+\)\s*)*)\s*(典型例题|变式训练)\s*\d+\s*[-－—]\s*\d+\s*")
# 混合文件（胡不归与阿氏圆同在一个文件）中“中考真题”的模型判定：只看最后一个小问的构造方式
TRIG = r"sin|cos|tan|30°|45°|60°|垂线段最短|⊥"
EXAM_RULES = {"hbg": True}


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


def parse(lines, sections, code):
    """返回题目列表：{kind, n, m, model, sec, q:(s,e), key:(s,e,is_header)|None}。"""
    # 1) 答案区起点：“参考答案”，或第一个重复出现的“变式训练N-M”
    seen, ans_start = set(), len(lines)
    for i, (_, p) in enumerate(lines):
        if KEY_HEAD.match(p):
            ans_start = i
            break
        bm = BLOCK.match(p)
        if bm:
            key = (bm.group(1), bm.group(2), bm.group(3))
            if key in seen:
                ans_start = i
                break
            seen.add(key)
    # 答案区前一两行常重复一次文档标题（“胡不归--阿氏圆问题”），一并划入答案区
    t0 = cjk_key(lines[0][1]) if lines else ""
    for k in range(ans_start - 1, max(ans_start - 4, 0), -1):
        if lines[k][1].strip() and cjk_key(lines[k][1]) == t0:
            ans_start = k
    models = {mid for _, mid in sections}
    out, cur_model, cur_name, exam, want = [], None, None, False, 1
    i = 0
    while i < ans_start:
        p = lines[i][1]
        sm = SECTION.match(p)
        if sm:
            name = sm.group(2).strip()
            hit = [mid for kw, mid in sections if kw in name]
            cur_model, cur_name = (hit[0], name) if hit else (None, name)
            i += 1
            continue
        if EXAM_HEAD.match(p):
            exam, want = True, 1
            i += 1
            continue
        bm = BLOCK.match(p)
        nm = NUMQ.match(p)
        start_exam = bool(nm and int(nm.group(1)) == want and (exam or (out and out[-1]["kind"] == "变式训练")))
        if (bm and cur_model) or start_exam:
            j, sol_started = i + 1, False
            while j < ans_start:
                q = lines[j][1]
                if BLOCK.match(q) or SECTION.match(q) or SUMMARY.match(q) or EXAM_HEAD.match(q):
                    break
                nq = NUMQ.match(q)
                if nq and int(nq.group(1)) == (want + 1 if start_exam else 1) and not sol_started:
                    break
                if nq and not start_exam:
                    nxt = [lines[t][1] for t in range(j + 1, min(j + 6, ans_start)) if lines[t][1].strip()][:2]
                    if any(BLOCK.match(z) for z in nxt):
                        break  # “2.构造相似三角形……”这类方法小标题，后面紧跟下一个典型例题
                if SOL.match(q):
                    sol_started = True
                elif sol_started and LECTURE_NUM.match(q):
                    break
                j += 1
            if start_exam:
                exam = True
                out.append({"kind": "中考真题", "n": want, "m": 0, "model": None, "sec": "中考真题", "q": (i, j), "key": None})
                want += 1
            else:
                out.append({"kind": bm.group(1), "n": int(bm.group(2)), "m": int(bm.group(3)), "model": cur_model,
                            "sec": cur_name, "q": (i, j), "key": None})
            i = j
            continue
        i += 1
    # 2) 答案区：变式训练N-M → 答案；“中考真题”后的 1. 2. … → 中考题答案
    keys, exam, want, marks = {}, False, 1, []
    for k in range(ans_start, len(lines)):
        p = lines[k][1]
        bm = BLOCK.match(p)
        if bm:
            marks.append((k, (bm.group(1), int(bm.group(2)), int(bm.group(3))), True))
            exam = False
        elif EXAM_HEAD.match(p):
            exam, want = True, 1
            marks.append((k, None, False))
        elif exam and re.match(r"^\s*(?:!\[[^\]]*\]\([^)]+\)\s*)*%d\s*[.．]" % want, lines[k][0]):
            marks.append((k, ("中考真题", want, 0), False))
            want += 1
    for idx, (k, key, is_header_line) in enumerate(marks):
        if key is None:
            continue
        end = marks[idx + 1][0] if idx + 1 < len(marks) else len(lines)
        keys[key] = (k + 1 if is_header_line else k, end, is_header_line)
    for q in out:
        q["key"] = keys.get((q["kind"], q["n"], q["m"]))
        if q["kind"] == "中考真题" and len(models) == 1:
            q["model"] = next(iter(models))
    return out


def classify_exam(code, sol):
    """只看最后一个小问（最值问通常在最后）：有相似且无三角函数/特殊角/垂线 → 阿氏圆；有三角函数/特殊角/垂线 → 胡不归。"""
    if not EXAM_RULES.get(code):
        return None, None
    seg = re.split(r"[（(]\s*[2-5]\s*[）)]", sol)[-1]
    trig, sim = re.search(TRIG, seg), re.search(r"∽", seg)
    if sim and not trig:
        return "model_apollonius_circle", "last_part: ∽ without trig"
    if trig:
        return "model_hu_bu_gui", "last_part: %s" % trig.group(0)
    return None, None


def clean_lines(lines, s, e, strip_head):
    body = []
    for t in range(s, e):
        r, p = lines[t]
        r2, p2 = wp2.AD_INLINE.sub("", r).rstrip(), wp2.AD_INLINE.sub("", p).rstrip()
        if wp2.AD_LINE.search(p2) or KEY_HEAD.match(p2):
            continue
        if t == s and strip_head is not None:
            r2, p2 = strip_head(r2), strip_head(p2)
        r2 = LAYOUT_CAPTION.sub("", r2).rstrip()
        if r2 or p2:
            body.append((r2, p2))
    return body


def build(fname, code, q, lines):
    kind, n, m = q["kind"], q["n"], q["m"]
    s, e = q["q"]
    if kind == "中考真题":
        head = lambda t: NUM_HEAD.sub(r"\1", t, count=1)
    else:
        head = lambda t: BLOCK_HEAD.sub(r"\1", t, count=1)
    body = clean_lines(lines, s, e, head)
    si = next((k for k, (_, p) in enumerate(body) if SOL.match(p)), None)
    stem_l = body if si is None else body[:si]
    sol_l = [] if si is None else body[si:]
    source = "inline"
    if not sol_l and q["key"]:
        ks, ke, _ = q["key"]
        khead = (lambda t: NUM_HEAD.sub(r"\1", t, count=1)) if kind == "中考真题" else None
        kl = [(r, p) for r, p in clean_lines(lines, ks, ke, khead) if not EXAM_HEAD.match(p)]
        if kl:
            sol_l = [("【答案】" + kl[0][0], "【答案】" + kl[0][1])] + kl[1:]
            source = "answer_key" if (len(kl) > 1 or re.search(r"解[:：]|提示|∵|∴", kl[0][1])) else "answer_key_brief"
    if not sol_l:
        return None, "no_solution", {}
    stem = BLANK_TOKEN.sub(BLANK_FILL, "\n".join(r for r, _ in stem_l)).strip()
    sol = BLANK_TOKEN.sub(r"\1", "\n".join(r for r, _ in sol_l)).strip()
    ev = {"solution_source": source}
    # 版式：题图锚定在解答某行开头（“![](...)【解答】…”）时移回题干
    if "如图" in stem and not FIG.findall(stem):
        sl = sol.split("\n")
        for k2, line in enumerate(sl):
            lm = LEAD_IMGS.match(line)
            if lm:
                stem = stem + "\n" + lm.group(1).strip()
                sl[k2] = line[lm.end():]
                sol = "\n".join(sl)
                ev["figure_relocated_from_solution"] = True
                break
    if len(cjk_key(stem)) < 12 or not (wp2.ASK_CUE.search(wp2.IMG_MD.sub("", stem)) or ASK2.search(stem)):
        return None, "no_question_in_stem", ev
    if mig.SOLUTION_IN_PROMPT.search(mig.clean_text(stem)):
        return None, "solution_in_stem", ev
    figs = sorted(set(FIG.findall(stem)))
    if "如图" in stem and not figs:
        return None, "figure_missing", ev
    model = q["model"]
    if model is None:
        model, rx = classify_exam(code, sol)
        if model is None:
            return None, "model_ambiguous", ev
        ev["model_rule"] = rx
    options, answer_final, answer_type, answer_raw = None, None, "unknown", None
    if source.startswith("answer_key"):
        answer_raw = re.sub(r"^【答案】", "", sol.split("\n")[0]).strip() or None
    opt_lines = [r for r, p in stem_l if OPT_LINE.match(p)]
    if opt_lines:
        options = parse_options(" ".join(opt_lines))
    if options:
        answer_type = "choice"
        keys = {o["key"] for o in options}
        cand = None
        if answer_raw:
            mm = re.match(r"^\s*([A-D])\b", answer_raw)
            cand = mm.group(1) if mm else None
        gx = [g for g in GUXUAN.findall(sol) if g in keys]
        if gx and cand and gx[-1] != cand:
            return None, "answer_conflict", ev
        cand = cand or (gx[-1] if gx else None)
        answer_final = cand if cand in keys else None
    if kind == "中考真题":
        sub_title, qid = "中考真题%d" % n, "sliced_mc_%s_z%d" % (code, n)
    else:
        sub_title = "%s%d-%d" % (kind, n, m)
        qid = "sliced_mc_%s_%s%d_%d" % (code, "e" if kind == "典型例题" else "v", n, m)
    item = {
        "id": qid, "status": "usable", "issues": [], "title": "%s · %s" % (q["sec"], sub_title),
        "prompt": stem, "options": options, "answer_type": answer_type, "answer_final": answer_final,
        "answer_raw": answer_raw, "gradable": False, "solution": sol, "figures": figs, "solution_figures": [],
        "needs_figure": False, "difficulty": "advanced", "variation_type": "integrated",
        "hints": {"H0": "", "H1": "", "H2": "", "H3": "", "H4": ""},
        "labels": {"model_id": model, "skills": [], "label_source": "curated"},
        "provenance": {"extractor": "model_collection_docx", "source_file": fname, "source_name": q["sec"],
                       "source_type": "geometry_model_collection_docx", "mother_source": None,
                       "topic_number": code, "topic_name": os.path.splitext(fname)[0], "chapter": None,
                       "page": None, "mother_index": n, "sub_index": max(m, 1), "sub_title": sub_title},
        "dedup": {"stem_hash": "0" * 16, "group_size": 1, "canonical_id": None},
        "verify": {"method": None, "result": None, "at": None, "note": None},
        "legacy": dict({"added_by": OUT_REL, "requires_content_sha16": sha16(stem + "\x00" + sol),
                        "source_paragraphs": [s, e], "answer_paragraphs": list(q["key"][:2]) if q["key"] else None},
                       **ev),
        "decisions": [], "patches": [],
    }
    return item, None, ev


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
        for q in parse(lines, sections, code):
            it, why, ev = build(fname, code, q, lines)
            if it is None:
                manual.append({"source_file": fname, "block": "%s%d-%d" % (q["kind"], q["n"], q["m"]),
                               "paragraph": q["q"][0], "reason": why})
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
                   "summary": {"items": len(items), "by_model": dict(per_model), "manual_review": len(manual),
                               "brief_answer_only": sum(1 for x in items
                                                        if x["legacy"].get("solution_source") == "answer_key_brief")},
                   "manual_review": manual, "items": items}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, OUT_PATH)
    print("[写入] %s" % OUT_PATH)
    return 0


if __name__ == "__main__":
    r = main()
    sys.exit(r if isinstance(r, int) else 0)
