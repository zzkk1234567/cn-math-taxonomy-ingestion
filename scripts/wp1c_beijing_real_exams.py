# -*- coding: utf-8 -*-
"""
wp1c_beijing_real_exams.py — 高价值北京真题回源切片入库流水线 (WS1)

数据源（全部物理存在于工作区磁盘）：
  1. D:\\朱雨辰\\2.北京中考数学（2008-2024）\\2017~2024年北京市中考数学真题（解析卷）.docx
     （使用 wp2.DocRenderer 保真渲染：OMML->LaTeX、上下标、内联公式与配图自动 PNG 化）
  2. D:\\朱雨辰\\2024-2025年初三上学期期中试卷-数学-182张\\{海淀区,西城区,东城区}\\*-详解版.pdf
     （聚焦名校期中压轴 Q26 代数综合 / Q27 几何综合 / Q28 新定义，2x 高清题干与解析区域裁剪 + 全文索引）

输出：
  - data/slice_additions/wp1c_beijing_real_exams.json（严格符合 schemas/slice.schema.json）
  - data/figures/beijing_real/...（全部为真实 PNG/JPEG，零 WMF/EMF）

用法：
  D:\\朱雨辰\\.venv\\Scripts\\python.exe cn-math-taxonomy/scripts/wp1c_beijing_real_exams.py --check
  D:\\朱雨辰\\.venv\\Scripts\\python.exe cn-math-taxonomy/scripts/wp1c_beijing_real_exams.py --write
"""
import argparse
import difflib
import glob
import hashlib
import json
import os
import re
import sys
from collections import Counter

import fitz  # PyMuPDF

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import migrate_slices_v3 as mig
import wp2_reextract_from_source as wp2
import wp6_relabel_models as wp6
import wp6b_relabel_skills as wp6b

ROOT = mig.ROOT
DATA = mig.DATA
WORKSPACE_ROOT = mig.WORKSPACE_ROOT

ZK_DIR = os.path.join(WORKSPACE_ROOT, "2.北京中考数学（2008-2024）")
MIDTERM_DIR = os.path.join(WORKSPACE_ROOT, "2024-2025年初三上学期期中试卷-数学-182张")
OUT_REL = "data/slice_additions/wp1c_beijing_real_exams.json"
OUT_PATH = os.path.join(ROOT, *OUT_REL.split("/"))
FIG_MIDTERM_REL = "figures/beijing_real/midterm"
FIG_MIDTERM_ABS = os.path.join(DATA, *FIG_MIDTERM_REL.split("/"))

ZK_YEARS = ("2017", "2018", "2019", "2022", "2023", "2024")
ZK_TARGET_QNUMS = {7, 8, 15, 16, 22, 23, 24, 25, 26, 27, 28}
MIDTERM_TARGET_QNUMS = {26, 27, 28}

TOP_MIDTERM_SCHOOLS = [
    ("海淀区", "清华大学附属中学", "hd_qhfz"),
    ("海淀区", "人大附中分校初三上学期期中数学试卷-详解版", "hd_rdfz10"),
    ("海淀区", "北京大学附属中学", "hd_bdfz"),
    ("海淀区", "北京市十一学校", "hd_11school"),
    ("海淀区", "首都师范大学附属中学", "hd_ssdfz"),
    ("海淀区", "北京市中关村中学", "hd_zgc"),
    ("海淀区", "教师进修学校", "hd_jxfx"),
    ("海淀区", "北京理工大学附属中学", "hd_lgfz"),
    ("西城区", "北京三十一中", "xc_31"),
    ("西城区", "北京一五九中", "xc_159"),
    ("西城区", "北京第四中学", "xc_4"),
    ("西城区", "北京第八中学", "xc_8"),
    ("西城区", "北师大附中", "xc_bsdfz"),
    ("西城区", "北京市第三十五中学", "xc_35"),
    ("西城区", "北京市第一六一中学", "xc_161"),
    ("东城区", "北京市第二中学", "dc_2"),
    ("东城区", "北京汇文中学", "dc_hw"),
    ("东城区", "北京市第一七一中学", "dc_171"),
    ("东城区", "北京五中分校", "dc_5fz"),
    ("东城区", "景山学校", "dc_js"),
    ("东城区", "北京文汇中学", "dc_wh"),
    ("东城区", "北京市广渠门中学", "dc_gqm"),
]

OPT_INLINE_RE = re.compile(
    r"(?:^|[\s\n（(])A\s*[．.、]\s*(?P<A>.+?)"
    r"[\s\n]+B\s*[．.、]\s*(?P<B>.+?)"
    r"[\s\n]+C\s*[．.、]\s*(?P<C>.+?)"
    r"[\s\n]+D\s*[．.、]\s*(?P<D>.+?)(?=(?:\n\s*!\[题目配图|\Z))",
    re.S,
)
RE_GUXUAN = re.compile(r"故选[:：]?\s*([A-D])\b")
RE_DAAN_LETTER = re.compile(r"(?:【答案】|答案为[:：]?|正确答案(?:是|为)?[:：]?|答案[:：])\s*([A-D])\b")
RE_NUMERIC_ANS = re.compile(r"(?:【答案】|故答案为[:：]?|答案为[:：]?)\s*([+-]?(?:\d+(?:\.\d+)?|\d+/\d+))\s*(?:[。．，,\n\r\s]|$)")
SOL_SPLIT_RE = re.compile(r"^\s*(【答案】|【解析】|【详解】|【分析】|【解答】|解[:：]|证明[:：])")


def sha16(s: str) -> str:
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:16]


def load_valid_ids():
    with open(os.path.join(DATA, "models.json"), encoding="utf-8") as f:
        model_ids = {m["id"] for m in json.load(f)["models"]}
    cp = os.path.join(DATA, "mappings", "model_canonical.json")
    aliases = {}
    if os.path.exists(cp):
        with open(cp, encoding="utf-8") as f:
            aliases = json.load(f).get("aliases", {})
    with open(os.path.join(DATA, "topics.json"), encoding="utf-8") as f:
        tp = json.load(f)
    tl = tp if isinstance(tp, list) else next(v for v in tp.values() if isinstance(v, list))
    topic_ids = {t["id"] for t in tl if str(t.get("id", "")).startswith("cnm_")}
    return model_ids, aliases, topic_ids


def canonicalize_model(mid, model_ids, aliases):
    if not mid:
        return None
    mid = aliases.get(mid, mid)
    return mid if mid in model_ids else None


def infer_model(qnum: int, prompt: str, sol: str, model_ids, aliases) -> str:
    txt = wp6.IMG.sub(" ", (prompt or "") + "\n" + (sol or ""))
    p_txt = wp6.IMG.sub(" ", prompt or "")
    ev = wp6.evidence(txt, p_txt)
    if qnum == 26:
        if re.search(r"抛物线|二次函数", txt):
            return "model_quadratic_geometric_synthesis"
        return None
    if qnum == 27:
        if re.search(r"手拉手|共顶点", txt) or (re.search(r"旋转", txt) and re.search(r"≌|全等", txt) and re.search(r"等边|等腰直角|正方形", txt)):
            return "model_hand_in_hand"
        if re.search(r"一线三等角|一线三直角|三垂直|K字", txt):
            return "model_three_equal_angles"
        if re.search(r"倍长中线|中位线|斜边(上的)?中线|三线合一", txt):
            return "model_midpoint_four"
        if re.search(r"截长补短|截长|补短", txt):
            return "model_intercept_extend"
        if re.search(r"半角", txt):
            return "model_half_angle"
        if re.search(r"对角互补", txt):
            return "model_opposite_supplementary"
        if re.search(r"旋转", txt) and re.search(r"垂直|⊥|90°", txt):
            return "model_hand_in_hand"
        mid, _ = wp6.decide(ev)
        return canonicalize_model(mid, model_ids, aliases)
    if qnum == 28:
        if re.search(r"瓜豆|主动点|从动点", txt):
            return "model_melon_bean"
        if re.search(r"⊙|圆|半径|圆弧|切线|隐圆|定弦定角|轨迹", txt):
            return "model_hidden_apollonius_circle"
        if re.search(r"旋转", txt) and re.search(r"等边|正方形", txt):
            return "model_hand_in_hand"
        mid, _ = wp6.decide(ev)
        return canonicalize_model(mid, model_ids, aliases)
    if qnum in (22, 23, 24, 25):
        if re.search(r"反比例|双曲线", txt):
            return "model_inverse_variation_area"
        if re.search(r"抛物线|二次函数", txt):
            return "model_quadratic_geometric_synthesis"
        if re.search(r"⊙|切线|垂径|圆周角", txt):
            return "model_hidden_apollonius_circle"
    mid, _ = wp6.decide(ev)
    return canonicalize_model(mid, model_ids, aliases)


def infer_skills(qnum: int, prompt: str, sol: str, model_id, topic_ids) -> list:
    p_clean = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", prompt or "")
    s_clean = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", sol or "")
    scores = {}
    for kp, pat in wp6b.LEX.items():
        if kp not in topic_ids:
            continue
        if isinstance(pat, list):
            if not all(re.search(rx, p_clean + "\n" + s_clean) for rx in pat):
                continue
            hits_p = min(2, len(re.findall(pat[0], p_clean)))
            hits_s = min(2, len(re.findall(pat[0], s_clean)))
        else:
            hits_p = min(2, len(re.findall(pat, p_clean)))
            hits_s = min(2, len(re.findall(pat, s_clean)))
        sc = hits_p * 2.0 + hits_s * 0.6
        if sc > 0:
            scores[kp] = sc

    # 结合 SUPPRESS 消除上位宽泛重复概念
    chosen = [k for k, _ in sorted(scores.items(), key=lambda kv: -kv[1])]
    suppressed = set()
    for k in chosen:
        for weak in wp6b.SUPPRESS.get(k, []):
            suppressed.add(weak)
    chosen = [k for k in chosen if k not in suppressed][:4]

    # 补充模型默认子技能
    if model_id and model_id in wp6b.MODEL_KP:
        full_txt = p_clean + "\n" + s_clean
        for rx, mkp in wp6b.MODEL_KP[model_id]:
            if rx is None or re.search(rx, full_txt):
                if mkp in topic_ids and mkp not in chosen:
                    if len(chosen) >= 4:
                        chosen[-1] = mkp
                    else:
                        chosen.append(mkp)
                break

    # 按北京考卷题号兜底核心技能（仅当文本完全依赖截图时）
    if not chosen:
        if qnum == 26:
            chosen = ["cnm_232", "cnm_230"]
        elif qnum == 27:
            chosen = ["cnm_244", "cnm_126", "cnm_137"]
        elif qnum == 28:
            chosen = ["cnm_323", "cnm_250"]
        elif qnum in (7, 8, 15, 16):
            chosen = ["cnm_321"]
        else:
            chosen = ["cnm_232"]
    return [k for k in chosen if k in topic_ids][:4]


def build_custom_hints(qnum: int, model_id, prompt: str) -> dict:
    txt = (prompt or "")
    if qnum == 26:
        return {
            "H0": "先提取抛物线对称轴公式 x = -b/(2a) 及开口方向，明确参数取值范围。",
            "H1": "结合两点函数值大小关系，转化为两点到对称轴的距离或区间单调性不等式。",
            "H2": "画草图辅助：标记对称轴临界位置，分类讨论自变量落在对称轴同侧或异侧。",
            "H3": "列不等式组求解参数区间，特别注意边界等号是否可取（含“任意”与“存在”量词差异）。",
            "H4": "代回特值检验端点情况，确认结果完整无增根遗漏。",
        }
    if qnum == 27:
        return {
            "H0": "按题意规范补全几何图形，标出已知等边、等角、垂直或旋转方向与旋转角。",
            "H1": "从共顶点旋转或垂直条件切入，寻找可构造全等/相似的一组对应三角形。",
            "H2": "若直接证全等缺少边角条件，优先尝试截长补短、倍长中线或一线三垂直构造。",
            "H3": "利用全等对应边相等与互余/互补角完成线段与角度的数量关系代换。",
            "H4": "验证特殊角度或极端位置下数量关系是否依然成立，书写完整三段论推理。",
        }
    if qnum == 28:
        return {
            "H0": "逐句拆解新定义几何条件，用坐标或圆心距刻画核心约束关系。",
            "H1": "先完成第(1)问特例点验证，画出满足新定义的临界点集合或轨迹草图。",
            "H2": "把动点/直线/圆的新定义转化为“定点到圆距离”或“直线与轨迹圆弧相交/相切”问题。",
            "H3": "联立临界相切方程或利用直角三角形性质求临界边界坐标，注意排除开区间端点。",
            "H4": "结合图形动态位置检验双侧极限边界，确保区间端点的开闭符号准确。",
        }
    return {
        "H0": f"审清北京真题第 {qnum} 题题设约束，提取关键数量或图形位置关系。",
        "H1": "结合选项特征或已知条件，判断采用直接推导还是特值排除法。",
        "H2": f"关联对应模型（{model_id or '综合分析'}），列出核心方程、不等式或全等依据。",
        "H3": "完成关键代数化简或导角推导，注意符号变换与多解情况。",
        "H4": "回代题干验证边界条件，确保结论严密无漏解。",
    }


def make_slice_record(
    qid: str,
    title: str,
    prompt: str,
    solution: str,
    answer_raw: str,
    extractor: str,
    source_file: str,
    source_name: str,
    source_type: str,
    mother_source: str,
    topic_num: str,
    topic_name: str,
    qnum: int,
    model_id,
    skills: list,
    extra_figures=None,
    sol_figures=None,
    difficulty: str = "advanced",
) -> dict:
    # 结构化选项与最终答案抽取
    options = None
    answer_type = "proof" if qnum in (22, 24, 27) else ("open" if qnum in (23, 25, 26, 28) else "unknown")
    answer_final = None
    gradable = False

    m_opt = OPT_INLINE_RE.search(mig.clean_text(prompt))
    m_ch = RE_GUXUAN.search(solution) or RE_DAAN_LETTER.search(solution) or RE_DAAN_LETTER.search(answer_raw or "")
    if m_opt and m_ch:
        opts = [
            {"key": k, "text": m_opt.group(k).strip()}
            for k in ("A", "B", "C", "D")
        ]
        if all(o["text"] for o in opts):
            options = opts
            answer_type = "choice"
            answer_final = m_ch.group(1)
            gradable = True
    elif not m_opt and qnum <= 16:
        m_num = RE_NUMERIC_ANS.search(solution) or RE_NUMERIC_ANS.search(answer_raw or "")
        if m_num:
            answer_type = "numeric"
            answer_final = m_num.group(1).strip()
            gradable = True

    inline_figs = re.findall(r"!\[题目[^\]]*\]\((figures/[^)]+)\)", prompt)
    all_figs = list(dict.fromkeys(inline_figs + (extra_figures or [])))
    s_figs = list(dict.fromkeys(sol_figures or []))

    return {
        "id": qid,
        "status": "usable",
        "issues": [],
        "title": title,
        "prompt": prompt.strip(),
        "options": options,
        "answer_type": answer_type,
        "answer_final": answer_final,
        "answer_raw": (answer_raw or "").strip() or None,
        "gradable": gradable,
        "solution": solution.strip(),
        "figures": all_figs,
        "solution_figures": s_figs,
        "needs_figure": False,
        "difficulty": difficulty,
        "variation_type": "integrated" if qnum >= 24 else "procedural",
        "hints": build_custom_hints(qnum, model_id, prompt),
        "labels": {
            "model_id": model_id,
            "skills": skills,
            "label_source": "curated",
            "skill_source": "lexicon_rule",
        },
        "provenance": {
            "extractor": extractor,
            "source_file": source_file,
            "source_name": source_name,
            "source_type": source_type,
            "mother_source": mother_source,
            "topic_number": topic_num,
            "topic_name": topic_name,
            "chapter": "九年级上/中考压轴",
            "page": None,
            "mother_index": qnum,
            "sub_index": 1,
            "sub_title": f"第{qnum}题原题",
        },
        "dedup": {
            "stem_hash": mig.stem_hash(prompt),
            "group_size": 1,
            "canonical_id": None,
        },
        "verify": {"method": None, "result": None, "at": None, "note": None},
        "legacy": {
            "added_by": OUT_REL,
            "requires_content_sha16": sha16(prompt.strip() + "\x00" + solution.strip()),
        },
        "decisions": [],
        "patches": [],
    }


def extract_zhongkao_docx(model_ids, aliases, topic_ids):
    """解析 2017~2024 北京中考真题解析卷 .docx 中的高价值选填压轴与解答压轴题。"""
    items = []
    used_imgs = {}
    need_imgs = set()

    for yr in ZK_YEARS:
        fname = f"{yr}年北京市中考数学真题（解析卷）.docx"
        fpath = os.path.join(ZK_DIR, fname)
        if not os.path.exists(fpath):
            continue
        rd = wp2.DocRenderer(fpath, f"figures/beijing_real/zk_{yr}", None)
        ls = rd.lines()
        blks = wp2.question_blocks(ls)

        # 按题号分组块索引（2017/2019 存在卷面题干块 + 卷后解答块各 1 组）
        by_qnum = {}
        for s, e in blks:
            m = wp2.Q_START.match(ls[s][1])
            if not m:
                continue
            qn = int(m.group(1))
            if qn in ZK_TARGET_QNUMS:
                by_qnum.setdefault(qn, []).append((s, e))

        for qn, span_list in sorted(by_qnum.items()):
            if len(span_list) >= 2:
                # 两段式：第1段为题干，第2段为答案详解
                s1, e1 = span_list[0]
                s2, e2 = span_list[1]
                p_lines = [r for r, pl in ls[s1:e1] if r and not wp2.AD_LINE.search(pl)]
                s_lines = [r for r, pl in ls[s2:e2] if r and not wp2.AD_LINE.search(pl)]
                prompt = "\n".join(p_lines).strip()
                solution = "\n".join(s_lines).strip()
            else:
                s1, e1 = span_list[0]
                clean_rows = [(r, pl) for r, pl in ls[s1:e1] if r and not wp2.AD_LINE.search(pl)]
                split_at = None
                for idx, (_, pl) in enumerate(clean_rows):
                    if idx > 0 and SOL_SPLIT_RE.match(pl):
                        split_at = idx
                        break
                if split_at is None:
                    continue
                prompt = "\n".join(r for r, _ in clean_rows[:split_at]).strip()
                solution = "\n".join(r for r, _ in clean_rows[split_at:]).strip()

            # 去除开头题号如 "26. " 并检查完整度
            prompt = re.sub(r"^\s*\d{1,2}\s*[．.、]\s*", "", prompt).strip()
            if len(prompt) < 12 or len(solution) < 15:
                continue
            if mig.AD_WATERMARK.search(prompt + solution):
                continue
            if mig.SOLUTION_IN_PROMPT.search(mig.clean_text(prompt)):
                continue

            # 提取简短【答案】
            ans_m = re.search(r"【答案】\s*([^\n]+)", solution)
            ans_raw = ans_m.group(1).strip() if ans_m else solution[:120]

            mid = infer_model(qn, prompt, solution, model_ids, aliases)
            skills = infer_skills(qn, prompt, solution, mid, topic_ids)
            topic_map = {
                7: ("bjzk_geom_choice", "选择几何压轴"),
                8: ("bjzk_func_choice", "选择函数/综合压轴"),
                15: ("bjzk_fill_15", "填空逻辑/统计"),
                16: ("bjzk_fill_16", "填空推理统筹"),
                22: ("bjzk_22", "一次/反比例函数综合"),
                23: ("bjzk_23", "函数/统计探究"),
                24: ("bjzk_24", "圆综合证明与计算"),
                25: ("bjzk_25", "二次函数应用/探究"),
                26: ("bjzk_26", "二次函数代数综合"),
                27: ("bjzk_27", "几何旋转与全等综合"),
                28: ("bjzk_28", "新定义与轨迹压轴"),
            }
            t_num, t_name = topic_map.get(qn, ("bjzk_press", "北京中考真题"))
            diff = "advanced" if qn in (8, 16, 26, 27, 28) else "standard"
            qid = f"sliced_bjzk_{yr}_q{qn:02d}"
            title = f"{yr}年北京中考数学第{qn}题（{t_name}）"

            # 统计并收集本条目引用图片
            figs_in_text = re.findall(r"\]\((figures/[^)]+)\)", prompt + solution)
            extra_figs = [f for f in re.findall(r"!\[[^\]]*\]\((figures/[^)]+)\)", prompt) if f not in re.findall(r"!\[公式\]\((figures/[^)]+)\)", prompt)]
            need_imgs.update(figs_in_text)

            rec = make_slice_record(
                qid=qid,
                title=title,
                prompt=prompt,
                solution=solution,
                answer_raw=ans_raw,
                extractor="beijing_zhongkao_real",
                source_file=fname,
                source_name=f"{yr}年北京市中考数学真题第{qn}题",
                source_type="beijing_zhongkao_docx",
                mother_source=f"{yr}年北京市中考数学真题（解析卷）",
                topic_num=t_num,
                topic_name=t_name,
                qnum=qn,
                model_id=mid,
                skills=skills,
                extra_figures=extra_figs,
                difficulty=diff,
            )
            items.append(rec)
        used_imgs.update(rd.used_images)

    return items, need_imgs, used_imgs


def crop_pdf_region(doc, page_idx: int, y0: float, y1: float, out_abs: str) -> bool:
    """用 PyMuPDF 2x 渲染并裁出精确题干或解析区域为 PNG。"""
    page = doc[page_idx]
    r = page.rect
    cy0 = max(0.0, y0 - 6.0)
    cy1 = min(r.height, y1 + 8.0)
    if cy1 - cy0 < 28.0:
        return False
    clip = fitz.Rect(24.0, cy0, r.width - 24.0, cy1)
    pix = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0), clip=clip, alpha=False)
    os.makedirs(os.path.dirname(out_abs), exist_ok=True)
    pix.save(out_abs)
    return True


def find_qnum_anchors(doc, start_page: int) -> list:
    """在 PDF 后半部分定位 24~28 题起始 (page_idx, y0, qnum) 坐标。"""
    anchors = []
    q_line_re = re.compile(r"^\s*(2[4-8])\s*[．.、](?!\d)")
    for pi in range(start_page, len(doc)):
        page = doc[pi]
        # 跳过纯答题卡/空白页
        if len(page.get_text().strip()) < 20:
            continue
        blocks = page.get_text("blocks")
        for b in sorted(blocks, key=lambda x: (round(x[1], 1), round(x[0], 1))):
            txt = (b[4] or "").strip()
            if not txt:
                continue
            first_line = txt.splitlines()[0].strip()
            m = q_line_re.match(first_line)
            if m and b[0] < page.rect.width * 0.45:
                anchors.append((pi, b[1], int(m.group(1)), b[4]))
    return anchors


def extract_midterm_pdfs(model_ids, aliases, topic_ids, write_figs: bool):
    """解析 2024-2025 北京海淀/西城/东城名校期中详解版 PDF 的 Q26/Q27/Q28 压轴题（含无损高清切片图）。"""
    items = []
    seen_school_q = set()

    for dist, kw, code in TOP_MIDTERM_SCHOOLS:
        dpath = os.path.join(MIDTERM_DIR, dist)
        cands = sorted(glob.glob(os.path.join(dpath, f"*{kw}*-详解版.pdf")))
        if not cands:
            continue
        pdf_path = cands[0]
        fname = os.path.basename(pdf_path)
        doc = fitz.open(pdf_path)
        anchors = find_qnum_anchors(doc, max(0, len(doc) - 10))

        # 仅取按题号首次出现的真题起点（避免解析里二次引用）
        unique_anchors = []
        seen_qn = set()
        for pi, y0, qn, txt in anchors:
            if qn not in seen_qn:
                seen_qn.add(qn)
                unique_anchors.append((pi, y0, qn))

        for idx, (pi, y0, qn) in enumerate(unique_anchors):
            if qn not in MIDTERM_TARGET_QNUMS:
                continue
            key_sq = (code, qn)
            if key_sq in seen_school_q:
                continue
            seen_school_q.add(key_sq)

            # 计算本题结束页/坐标
            if idx + 1 < len(unique_anchors):
                next_pi, next_y0, _ = unique_anchors[idx + 1]
            else:
                next_pi, next_y0 = min(len(doc) - 1, pi + 2), doc[min(len(doc) - 1, pi + 2)].rect.height - 30.0

            # 在本题起止页内查找 【答案】 / 【解析】 边界作为题干与解析的分界
            ans_pi, ans_y0 = None, None
            page_texts = []
            for p_i in range(pi, next_pi + 1):
                page = doc[p_i]
                blocks = sorted(page.get_text("blocks"), key=lambda x: (round(x[1], 1), round(x[0], 1)))
                for b in blocks:
                    by0 = b[1]
                    if p_i == pi and by0 < y0 - 4.0:
                        continue
                    if p_i == next_pi and by0 >= next_y0 - 4.0:
                        break
                    btxt = (b[4] or "").strip()
                    if not btxt:
                        continue
                    page_texts.append((p_i, by0, b[3], btxt))
                    if ans_pi is None and re.search(r"【答案】|【解析】|【分析】|【详解】", btxt):
                        ans_pi, ans_y0 = p_i, by0

            if ans_pi is None:
                continue

            stem_chunks = [t for p_i, by0, _, t in page_texts if (p_i < ans_pi) or (p_i == ans_pi and by0 < ans_y0)]
            sol_chunks = [t for p_i, by0, _, t in page_texts if (p_i > ans_pi) or (p_i == ans_pi and by0 >= ans_y0)]
            stem_raw = re.sub(r"^\s*\d{1,2}\s*[．.、]\s*", "", "\n".join(stem_chunks)).strip()
            sol_raw = "\n".join(sol_chunks).strip()
            if len(stem_raw) < 15 or len(sol_raw) < 30:
                continue

            # 裁剪高清题干图（确保即便 PDF 内的数学公式是位图也不会丢失任何符号）
            stem_fig_rel = f"{FIG_MIDTERM_REL}/{code}_q{qn}_stem.png"
            stem_fig_abs = os.path.join(DATA, *stem_fig_rel.split("/"))
            stem_end_y = ans_y0 if ans_pi == pi else doc[pi].rect.height - 32.0
            if write_figs:
                ok_stem = crop_pdf_region(doc, pi, y0, stem_end_y, stem_fig_abs)
            else:
                ok_stem = (stem_end_y - y0) >= 20.0
            if not ok_stem:
                continue

            # 如果题干跨页，截取次页剩余题干
            extra_figs = [stem_fig_rel]
            fig_mds = [f"![原题高清切片]({stem_fig_rel})"]
            if ans_pi > pi and ans_y0 > 55.0:
                stem2_rel = f"{FIG_MIDTERM_REL}/{code}_q{qn}_stem_p2.png"
                stem2_abs = os.path.join(DATA, *stem2_rel.split("/"))
                if not write_figs or crop_pdf_region(doc, ans_pi, 32.0, ans_y0, stem2_abs):
                    extra_figs.append(stem2_rel)
                    fig_mds.append(f"![原题高清切片续]({stem2_rel})")

            # 裁剪高清详解图（取解析首页区间）
            sol_fig_rel = f"{FIG_MIDTERM_REL}/{code}_q{qn}_sol.png"
            sol_fig_abs = os.path.join(DATA, *sol_fig_rel.split("/"))
            sol_end_y = next_y0 if next_pi == ans_pi else doc[ans_pi].rect.height - 32.0
            sol_figs = []
            if sol_end_y - ans_y0 >= 40.0:
                if not write_figs or crop_pdf_region(doc, ans_pi, ans_y0, sol_end_y, sol_fig_abs):
                    sol_figs.append(sol_fig_rel)

            # 清理文本中的孤立空行作为索引正文，核心公式与图形由高清切片保真呈现
            stem_summary = re.sub(r"\n{2,}", "\n", stem_raw)
            prompt = "\n".join(fig_mds) + f"\n\n【北京名校原题】{stem_summary}"
            solution = (f"![名校详解切片]({sol_figs[0]})\n\n" if sol_figs else "") + re.sub(r"\n{2,}", "\n", sol_raw)

            if mig.AD_WATERMARK.search(prompt + solution):
                continue

            mid = infer_model(qn, stem_raw, sol_raw, model_ids, aliases)
            skills = infer_skills(qn, stem_raw, sol_raw, mid, topic_ids)
            topic_map = {
                26: ("midterm_26", "二次函数代数综合"),
                27: ("midterm_27", "几何旋转与全等综合"),
                28: ("midterm_28", "新定义与轨迹压轴"),
            }
            t_num, t_name = topic_map[qn]
            qid = f"sliced_bjmid_{code}_q{qn}"
            school_label = fname.replace("-详解版.pdf", "")
            title = f"{school_label} 第{qn}题（{t_name}）"

            ans_m = re.search(r"【答案】\s*([\s\S]{1,120}?)(?=\n【)", sol_raw)
            ans_raw = ans_m.group(1).strip() if ans_m else "详见详解切片与推导过程"

            rec = make_slice_record(
                qid=qid,
                title=title,
                prompt=prompt,
                solution=solution,
                answer_raw=ans_raw,
                extractor="beijing_midterm_real",
                source_file=fname,
                source_name=f"{school_label}第{qn}题",
                source_type="beijing_midterm_pdf",
                mother_source=f"2024-2025北京名校期中真题·{dist}",
                topic_num=t_num,
                topic_name=t_name,
                qnum=qn,
                model_id=mid,
                skills=skills,
                extra_figures=extra_figs,
                sol_figures=sol_figs,
                difficulty="advanced",
            )
            items.append(rec)

        doc.close()

    return items


def filter_and_dedup(candidates: list) -> tuple:
    """对照现存 v3 活跃池做严格去重与阻断性问题零容忍过滤。"""
    with open(os.path.join(DATA, "sliced_questions_v3.json"), encoding="utf-8") as f:
        existing = json.load(f)["items"]

    active_hashes = {x["dedup"]["stem_hash"] for x in existing if x["status"] != "retired"}
    active_cjk = [(wp6b.IMG.sub("", re.sub(r"\$[^$]*\$", "", x["prompt"] or "")), x["id"])
                  for x in existing if x["status"] != "retired"]
    active_cjk_keys = ["".join(wp2.CJK.findall(s))[:160] for s, _ in active_cjk]

    kept = []
    seen_id = {x["id"] for x in existing}
    batch_cjk = []
    skipped = Counter()

    for it in candidates:
        if it["id"] in seen_id:
            skipped["dup_id"] += 1
            continue
        sh = it["dedup"]["stem_hash"]
        if sh in active_hashes:
            skipped["dup_hash"] += 1
            continue
        ck = "".join(wp2.CJK.findall(wp6b.IMG.sub("", re.sub(r"\$[^$]*\$", "", it["prompt"]))))[:160]
        if len(ck) >= 16:
            is_dup = False
            for k_old in active_cjk_keys + batch_cjk:
                if abs(len(k_old) - len(ck)) > 0.5 * len(ck):
                    continue
                sm = difflib.SequenceMatcher(None, ck, k_old, autojunk=False)
                if sm.quick_ratio() >= 0.90 and sm.ratio() >= 0.90:
                    is_dup = True
                    break
            if is_dup:
                skipped["near_dup"] += 1
                continue
        # 检查文字是否触发阻断性标记（仅允许 rerendered 的免豁免外所有实查）
        p_txt = mig.INLINE_LATEX.sub(" ", mig.clean_text(it["prompt"]))
        if mig.GARBAGE.search(p_txt + it["solution"]) or mig.AD_WATERMARK.search(p_txt + it["solution"]):
            skipped["garbage_or_ad"] += 1
            continue
        if mig.SOLUTION_IN_PROMPT.search(mig.clean_text(it["prompt"])):
            skipped["solution_in_prompt"] += 1
            continue
        if it["needs_figure"]:
            skipped["needs_figure"] += 1
            continue

        seen_id.add(it["id"])
        active_hashes.add(sh)
        if len(ck) >= 16:
            batch_cjk.append(ck)
        kept.append(it)

    return kept, dict(skipped)


def main(argv=None):
    ap = argparse.ArgumentParser(description="WS1: 回源解析北京中考真题与名校期中压轴切片")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="仅统计并检查，不写出文件")
    g.add_argument("--write", action="store_true", help="导出高清 PNG 图片并写出 slice_additions JSON")
    args = ap.parse_args(argv)

    model_ids, aliases, topic_ids = load_valid_ids()
    zk_items, need_imgs, used_imgs = extract_zhongkao_docx(model_ids, aliases, topic_ids)
    mid_items = extract_midterm_pdfs(model_ids, aliases, topic_ids, write_figs=args.write)

    all_cands = zk_items + mid_items
    kept, skipped = filter_and_dedup(all_cands)

    # 只保留实际被 kept 引用的 docx 图片
    kept_imgs = {
        f
        for x in kept
        for f in re.findall(r"\]\((figures/beijing_real/zk_[^)]+)\)", x["prompt"] + x["solution"])
    }

    by_ext = Counter(x["provenance"]["extractor"] for x in kept)
    by_q = Counter(x["provenance"]["mother_index"] for x in kept)
    by_grad = sum(1 for x in kept if x["gradable"])
    by_mod = sum(1 for x in kept if x["labels"]["model_id"] is not None)

    print("=" * 70)
    print(f"[WS1] 候选总计: {len(all_cands)} (中考docx={len(zk_items)}, 名校期中PDF={len(mid_items)})")
    print(f"[WS1] 清洗去重保留: {len(kept)} 条 | 过滤跳过: {skipped}")
    print(f"  - 按来源: {dict(by_ext)}")
    print(f"  - 按题号: {dict(sorted(by_q.items()))}")
    print(f"  - 含明确 model_id: {by_mod}/{len(kept)} | 可自动判分 gradable: {by_grad}")
    print(f"  - 引用 docx 图片: {len(kept_imgs)} 张")
    print("=" * 70)

    if not args.write:
        return 0

    if kept_imgs:
        wp2.export_images(kept_imgs, used_imgs)

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    out_doc = {
        "wp": "WP1c",
        "title": "北京中考真题（2017–2024）与海淀/西城/东城名校期中压轴高价值切片",
        "generated_by": "scripts/wp1c_beijing_real_exams.py",
        "summary": {
            "total_items": len(kept),
            "by_extractor": dict(by_ext),
            "by_question_num": {str(k): v for k, v in sorted(by_q.items())},
            "with_model_id": by_mod,
            "gradable": by_grad,
        },
        "items": kept,
    }
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out_doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, OUT_PATH)
    print(f"[写入] {OUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
