# -*- coding: utf-8 -*-
"""
wp1b3_hidden_circle.py — 题库质量提升方案 WP1b（第三批）：《专题02 巧用隐圆（解析版）》

背景：WP6 第一阶段后，活跃池里“隐形圆与阿氏圆”模型只剩 5 道（之前的 100 多道几乎都是挂错的普通圆证明题）。
来源：D:\\朱雨辰\\初中几何模型资料杂集\\专题02 巧用隐圆（解析版）.docx
  一．选择题 1–3；二．填空题 4–12；三．解答题 13–15。每题题干后紧跟“解：”/“（1）证明：”开头的完整解答。
  （同目录《辅助圆思想.docx》的公式和字母几乎全是图片，渲染后文字不可用，本批不收。）

做法：
  1. 复用 WP2 的 DocRenderer 保真渲染，复用 WP1b-2 的清洗、选项解析、近似重复检查；
  2. 题号按 1..15 顺序切分（行首可带配图）；解答从第一行“解：”“证明：”“（1）证明/解：”开始；
  3. **模型逐题人工指定**（QUESTION_MODEL），并要求解答中有对应证据（MODEL_EVIDENCE），不符即失败：
     多数题是隐形圆（定点定长、定弦定角、四点共圆、直径所对直角）；第 7 题是共顶点等腰直角三角形构造全等（手拉手），
     第 8 题是主动点带从动点走直线（瓜豆原理），不按文件名一律标成隐圆；
  4. 不收录：没有解答、题干没有设问、“如图”却无图、与现有题库（完整流水线、排除本文件）近似重复（≥0.90）。
     技能（skills）留空，由 WP6 第二阶段脚本统一重标。

产出：data/slice_additions/wp1b3_hidden_circle.json（由 migrate_slices_v3.py 追加），图片在 figures/mcoll/yy/。

用法（cn-math-taxonomy 目录下）：
  python scripts/wp1b3_hidden_circle.py --check
  python scripts/wp1b3_hidden_circle.py --write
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
import wp1b2_model_collections as mc

ROOT = mig.ROOT
DATA = mig.DATA
FNAME = "专题02 巧用隐圆（解析版）.docx"
SRC_PATH = os.path.join(mc.SRC_DIR, FNAME)
CODE = "yy"
OUT_REL = "data/slice_additions/wp1b3_hidden_circle.json"
OUT_PATH = os.path.join(ROOT, *OUT_REL.split("/"))
N_QUESTIONS = 15

HC = "model_hidden_apollonius_circle"
# 题号 → (模型, 人工判定理由)
QUESTION_MODEL = {
    1: (HC, "OM⊥PC，M 在以 OC 为直径的圆上（直径所对直角）"),
    2: (HC, "∠QNB=90°，N 在以 QB 为直径的圆上"),
    3: (HC, "∠AGC=90°，A、C、G、D 四点共圆，G 的轨迹为弧"),
    4: (HC, "∠OEB=135° 定弦定角，E 的轨迹为弧"),
    5: (HC, "MK 为定长，M 在以 K 为圆心的半圆上（定点定长）"),
    6: (HC, "∠APC=120° 定弦定角，P 的轨迹为弧"),
    7: ("model_hand_in_hand", "以 AO 为边作等腰直角△AOF，与△BOC 共顶点，△AOB≌△FOC，再用三角形三边关系"),
    8: ("model_melon_bean", "主动点 F 在线段上，从动点 G 在直线上（瓜豆：种直线得直线）"),
    9: (HC, "∠AQC=90°，Q 在以 AC 为直径的圆上"),
    10: (HC, "C 在⊙D 上，∠COB=∠CAB（同弧圆周角）为定值，C 在射线上运动"),
    11: (HC, "PQ=4 定长，中点 O 到正方形顶点距离为 2，轨迹为圆弧"),
    12: (HC, "∠APB=90°，P 在以 AB 为直径的圆上，求圆外一点到圆的最小距离"),
    13: (HC, "OE=2 定长，E 在以 O 为圆心的半圆上，求 OF 最小值"),
    14: (HC, "A、P、O、E 四点共圆，O 在△APE 的外接圆上"),
    15: (HC, "隐圆问题综合：定点定长、直径所对直角、翻折定长、切线"),
}
MODEL_EVIDENCE = {
    HC: r"为直径的(半)?圆|为圆心|为半径|四点共圆|共圆|外接圆|轨迹[^。，]{0,8}(圆|弧)|路径[^。，]{0,12}(圆|弧|弧长)|\\hat\{|⊙|隐圆",
    "model_hand_in_hand": r"等腰直角|≌",
    "model_melon_bean": r"主动点|从动点|直线轨迹",
}
# 个别题的证据写法不在通用正则里，逐题补充（人工核对过解答原文）
QUESTION_EVIDENCE = {
    10: r"∠COB\s*[＝=]\s*∠CAB",          # 同弧所对圆周角相等（A、O、B、C 共圆），C 在射线上运动
    11: r"2\\pi|2π|π\s*×|路线长",          # 中点 O 到顶点距离为定长 2，路线为 3/4 圆周
}
# 源文件的文字错误（人工核对后更正；原文必须恰好出现一次，否则失败）
TEXT_FIXES = {
    # 解答为“∵AQ⊥CQ”，即过点 C 作直线 AP 的垂线；原文“点c”“直线记”是录入错误
    9: [("过点c作直线记的垂线", "过点C作直线AP的垂线")],
}
SECTION = re.compile(r"^\s*([一二三四五六])\s*[．、.]\s*(选择题|填空题|解答题)\s*$")
SEC_TYPE = {"选择题": "choice", "填空题": "fill", "解答题": "unknown"}   # 取值见 schema 的 answer_type 枚举
QHEAD = re.compile(r"^(\s*(?:!\[[^\]]*\]\([^)]+\)\s*)*)(\d{1,2})\s*[．.](?!\d)\s*")
SOL_START = re.compile(r"^\s*(?:!\[[^\]]*\]\([^)]+\)\s*)*(?:[（(]\s*\d\s*[）)]\s*)?(?:解|证明)\s*[：:]")
ANSWER_IS = re.compile(r"故答案为[：:]?\s*([^\n]+?)\s*[．。.]?\s*$", re.M)


def sha16(s):
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:16]


def split_questions(lines):
    """按题号 1..N 顺序切分；返回 [{n, sec, q:(s,e), sol:s}]。"""
    sec, want, out = None, 1, []
    starts = []
    for i, (_, p) in enumerate(lines):
        sm = SECTION.match(p)
        if sm:
            sec = sm.group(2)
            continue
        qm = QHEAD.match(p)
        if qm and int(qm.group(2)) == want and sec:
            starts.append((i, want, sec))
            want += 1
    if want - 1 != N_QUESTIONS:
        raise SystemExit("[切分失败] 只找到 %d 道题（应为 %d）" % (want - 1, N_QUESTIONS))
    sec_lines = [i for i, (_, p) in enumerate(lines) if SECTION.match(p)]
    for k, (s, n, sec) in enumerate(starts):
        e = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        e = min([e] + [t for t in sec_lines if t > s])
        sol = next((t for t in range(s + 1, e) if SOL_START.match(lines[t][1])), None)
        out.append({"n": n, "sec": sec, "q": (s, e), "sol": sol})
    return out


def build(q, lines):
    n, (s, e), si = q["n"], q["q"], q["sol"]
    if si is None:
        return None, "no_solution", {}
    head = lambda t: QHEAD.sub(r"\1", t, count=1)
    stem_l = mc.clean_lines(lines, s, si, head)
    sol_l = mc.clean_lines(lines, si, e, None)
    stem = mc.BLANK_TOKEN.sub(mc.BLANK_FILL, "\n".join(r for r, _ in stem_l)).strip()
    sol = mc.BLANK_TOKEN.sub(r"\1", "\n".join(r for r, _ in sol_l)).strip()
    ev = {"solution_source": "inline"}
    for old, new in TEXT_FIXES.get(n, []):
        if stem.count(old) != 1:
            raise SystemExit("[文字更正失败] 第 %d 题找不到（或不止一处）：%s" % (n, old))
        stem = stem.replace(old, new)
        ev.setdefault("text_fixes", []).append([old, new])
    if not sol:
        return None, "no_solution", ev
    if len(mc.cjk_key(stem)) < 12 or not (wp2.ASK_CUE.search(wp2.IMG_MD.sub("", stem)) or mc.ASK2.search(stem)):
        return None, "no_question_in_stem", ev
    if mig.SOLUTION_IN_PROMPT.search(mig.clean_text(stem)):
        return None, "solution_in_stem", ev
    figs = sorted(set(mc.FIG.findall(stem)))
    if "如图" in stem and not figs:
        return None, "figure_missing", ev
    model, why = QUESTION_MODEL[n]
    evid = MODEL_EVIDENCE[model] + ("|" + QUESTION_EVIDENCE[n] if n in QUESTION_EVIDENCE else "")
    if not re.search(evid, sol):
        raise SystemExit("[模型证据缺失] 第 %d 题人工指定为 %s，但解答中找不到证据（%s）" % (n, model, MODEL_EVIDENCE[model]))
    ev["model_rule"] = "manual: " + why
    options, answer_final, answer_raw = None, None, None
    answer_type = SEC_TYPE[q["sec"]]
    opt_lines = [r for r, p in stem_l if mc.OPT_LINE.match(p)]
    if opt_lines:
        options = mc.parse_options(" ".join(opt_lines))
    if answer_type == "choice":
        if not options:
            return None, "options_unparsed", ev
        gx = [g for g in mc.GUXUAN.findall(sol) if g in {o["key"] for o in options}]
        answer_final = gx[-1] if gx else None
        answer_raw = answer_final
    else:
        am = ANSWER_IS.findall(sol)
        answer_raw = am[-1].strip() if am else None
    sub_title = "%s%d" % (q["sec"], n)
    item = {
        "id": "sliced_mc_%s_q%d" % (CODE, n), "status": "usable", "issues": [],
        "title": "巧用隐圆 · %s" % sub_title,
        "prompt": stem, "options": options, "answer_type": answer_type, "answer_final": answer_final,
        "answer_raw": answer_raw, "gradable": False, "solution": sol, "figures": figs, "solution_figures": [],
        "needs_figure": False, "difficulty": "advanced", "variation_type": "integrated",
        "hints": {"H0": "", "H1": "", "H2": "", "H3": "", "H4": ""},
        "labels": {"model_id": model, "skills": [], "label_source": "curated"},
        "provenance": {"extractor": "model_collection_docx", "source_file": FNAME, "source_name": q["sec"],
                       "source_type": "geometry_model_collection_docx", "mother_source": None,
                       "topic_number": CODE, "topic_name": os.path.splitext(FNAME)[0], "chapter": None,
                       "page": None, "mother_index": n, "sub_index": 1, "sub_title": sub_title},
        "dedup": {"stem_hash": "0" * 16, "group_size": 1, "canonical_id": None},
        "verify": {"method": None, "result": None, "at": None, "note": None},
        "legacy": dict({"added_by": OUT_REL, "requires_content_sha16": sha16(stem + "\x00" + sol),
                        "source_paragraphs": [s, e], "answer_paragraphs": None}, **ev),
        "decisions": [], "patches": [],
    }
    return item, None, ev


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)

    rd = wp2.DocRenderer(SRC_PATH, "figures/mcoll/%s" % CODE, None)
    lines = rd.lines()
    with open(SRC_PATH, "rb") as fh:
        src_sha = hashlib.sha256(fh.read()).hexdigest()
    items, manual = [], []
    for q in split_questions(lines):
        it, why, _ = build(q, lines)
        if it is None:
            manual.append({"source_file": FNAME, "block": "%s%d" % (q["sec"], q["n"]), "paragraph": q["q"][0], "reason": why})
        else:
            items.append(it)

    # 近似重复：与完整流水线（排除本文件）的未退役条目、以及本批已收录条目比较
    state, _ = mig.build_state(exclude=(OUT_REL,))
    pool = [(mc.cjk_key(x["prompt"]), x["id"]) for x in state if x["status"] != "retired"]
    kept = []
    for it in items:
        ka = mc.cjk_key(it["prompt"])
        best = (0.0, None)
        for kb, xid in pool + kept:
            if abs(len(kb) - len(ka)) > 0.6 * max(len(ka), 1):
                continue
            sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
            if sm.quick_ratio() < mc.NEAR_DUP:
                continue
            r = sm.ratio()
            if r > best[0]:
                best = (r, xid)
        if best[0] >= mc.NEAR_DUP:
            manual.append({"source_file": FNAME, "block": it["provenance"]["sub_title"],
                           "paragraph": it["legacy"]["source_paragraphs"][0], "reason": "near_duplicate",
                           "existing_id": best[1], "similarity": round(best[0], 3)})
            it["_drop"] = True
        else:
            kept.append((ka, it["id"]))
    items = [x for x in items if not x.get("_drop")]

    need = {f for x in items for f in re.findall(r"\]\((figures/[^)]+)\)", x["prompt"] + x["solution"])}
    if need - set(rd.used_images):
        raise SystemExit("[自检失败] 引用了未知图片：%s" % sorted(need - set(rd.used_images))[:5])
    per_model = Counter(x["labels"]["model_id"] for x in items)
    print("[WP1b-3] 新题 %d 条 %s；未收录 %d 条 %s；引用图片 %d 张" % (
        len(items), dict(per_model), len(manual), [(m["block"], m["reason"], m.get("existing_id")) for m in manual], len(need)))
    if not args.write:
        return {"items": items, "manual": manual, "need": need, "lines": lines}

    wp2.export_images(need, rd.used_images)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"wp": "WP1b", "title": "专题合集 docx：巧用隐圆（隐形圆，含 1 道手拉手、1 道瓜豆）",
                   "generated_by": "scripts/wp1b3_hidden_circle.py",
                   "question_models": {str(k): {"model_id": v[0], "reason": v[1]} for k, v in QUESTION_MODEL.items()},
                   "sources": {FNAME: src_sha},
                   "summary": {"items": len(items), "by_model": dict(per_model), "manual_review": len(manual)},
                   "manual_review": manual, "items": items}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, OUT_PATH)
    print("[写入] %s" % OUT_PATH)
    return 0


if __name__ == "__main__":
    r = main()
    sys.exit(r if isinstance(r, int) else 0)
