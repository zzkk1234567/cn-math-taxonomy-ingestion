# -*- coding: utf-8 -*-
"""
migrate_slices_v3.py — 切片题库 v2.x → v3 统一结构迁移（题库质量提升方案 WP0，非破坏式）

只读 data/sliced_mother_questions.json，生成 data/sliced_questions_v3.json：
  * 6 种来源字段变体统一为 schemas/slice.schema.json 定义的单一结构；
  * status 初值只由 content_quality 推出（placeholder → draft，其余 → usable）。
    WP0 不退役、不改题面内容，退役与修复分别由 WP1~WP7 完成；
  * issues 是确定性规则检出的问题标记（只标记、不修复），作为后续工作包的待办清单；
  * 旧字段中无法归入统一结构的，原样保存在 legacy 下，迁移无损；
  * 输出不含时间戳，同一输入重复运行结果字节级一致，便于 diff 与冻结。

原文件保持不动：现有 11 个下游模块（含 GATE-00 PASS 0.5）继续读取旧结构，
待各工作包完成、下游切换后再决定旧文件去留。

用法（在 cn-math-taxonomy 目录下）：
  python scripts/migrate_slices_v3.py --backup     # 先备份原文件（记录 SHA-256），再生成 v3
  python scripts/migrate_slices_v3.py              # 只生成 v3
  python scripts/migrate_slices_v3.py --dry-run    # 只打印统计，不写任何文件
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
LEGACY_PATH = os.path.join(DATA, "sliced_mother_questions.json")
V3_PATH = os.path.join(DATA, "sliced_questions_v3.json")
ALIAS_PATH = os.path.join(DATA, "slice_id_aliases.json")
DECISIONS_DIR = os.path.join(DATA, "slice_decisions")
PATCHES_DIR = os.path.join(DATA, "slice_patches")
ADDITIONS_DIR = os.path.join(DATA, "slice_additions")
LABELS_DIR = os.path.join(DATA, "slice_labels")
EXAM_SCORES_DIR = os.path.join(DATA, "slice_exam_scores")
ANSWER_EXTRACTION_DIR = os.path.join(DATA, "slice_answer_extraction")
VERIFY_DIR = os.path.join(DATA, "slice_verify")
HINTS_DIR = os.path.join(DATA, "slice_hints")
CANONICAL_PATH = os.path.join(DATA, "mappings", "model_canonical.json")
MODELS_PATH = os.path.join(DATA, "models.json")
WORKSPACE_ROOT = os.path.dirname(ROOT)  # 子模块上一级（根仓库 .gitignore 已排除 backups/）
BACKUP_DIR = os.path.join(WORKSPACE_ROOT, "backups", "slices")
SCHEMA_VERSION = "3.1.0"

# ---- 问题标记 -------------------------------------------------------------
ISSUE_LIST = [
    "placeholder_answer",          # 答案/解析为占位模板句
    "heading_only",                # 题干只是“考向N …”之类的标题，不是题
    "template_stem",               # 几何模型泛化模板题，题干条件不确定、无唯一答案
    "lost_superscript_suspect",    # 疑似上标丢失（3.6×105、x2+…），数学内容可能错误
    "formula_lost_suspect",        # 疑似公式对象丢失（“（）÷（）”“反比例函数（x＜0）”“A（﹣4，）”）
    "ocr_garbage_suspect",         # 疑似 OCR 乱码
    "ad_watermark",                # 夹带推广水印（“关注公众号…”“加微信…”），多出现在 docx 分页处，常伴随题干截断
    "solution_in_prompt",          # 题干中混入解答（“解：…”“【答案】…”），学生作答时直接可见
    "answer_in_blank_suspect",     # 解析版 docx 把填空答案写在空里（“为抛物线的  顶点 ，”），学生作答时直接可见
    "needs_figure",                # 题干写“如图”但无任何配图
    "answer_equals_solution",      # answer 与 explanation 完全相同，没有简洁最终答案
    "options_unparsed",            # 题干含 A~D 选项但 options 未结构化
    "duplicate_stem",              # 归一化题干与其他条目重复
    "generic_hints",               # H0~H4 为多题共用模板，与本题无关
    "model_topic_mismatch_suspect",  # 模型与所属专题明显不符（查表标注副作用）
    "annotated_stem_figure",         # 题干切图含教师手写笔迹/答案标注，不得进入闭卷学生池
]
# 出现即不得进入练习/判分池的问题（WP10 GATE-13 --strict 使用）
BLOCKING_ISSUES = {
    "placeholder_answer", "heading_only", "template_stem",
    "lost_superscript_suspect", "formula_lost_suspect", "ocr_garbage_suspect",
    "ad_watermark", "solution_in_prompt", "answer_in_blank_suspect", "needs_figure",
}
GENERIC_HINT_MIN_SHARE = 5  # 同一套提示被 ≥5 条题目共用即视为通用模板

IMG_MD = re.compile(r"!\[[^\]]*\]\([^)]*\)")
HEADING = re.compile(r"^(考向|题型|类型|模型|专题|方法|考点)\s*[\d一二三四五六七八九十]*")
LOST_SUP = re.compile(r"×10\d{1,2}(?!\d)|[a-z]2\+|x2[＝=+\-]")
# 公式对象（OMML/OLE）被抽取丢弃后留下的空壳；只判题干（去掉配图标记后），这是下限估计
FORMULA_LOST = re.compile(
    r"[÷×+＋\-－=＝]\s*（）|（）\s*[÷×+＋\-－=＝]"                      # （）÷（）
    r"|其中\s*[a-zA-Z]\s*[，,]\s*[a-zA-Z]?\s*[．.]"                      # 其中a，b．
    r"|(反比例函数|一次函数|二次函数|抛物线|直线)\s*（\s*[xk]\s*[＜<>＞≠]"  # 反比例函数（x＜0）
    r"|[＝=]\s*[，。,．]"                                                 # 原式＝，
    r"|[A-Z]\s*（\s*[^，,（）]{0,6}[，,]\s*）"                            # A（﹣4，）
)
GARBAGE = re.compile(r"[\ufffd□]|\?\?|[\u0400-\u04ff]{2,}|(?:\b[lI1]\s){3,}")
AD_WATERMARK = re.compile(r"加微信|微信[:：号]|zxcz\d+|QQ群|公众号|关注.{0,6}(获取|领取)|"
                          r"截图扫码|www\.\w+\.(com|cn)|微信\s*\d{5,}")
SOLUTION_IN_PROMPT = re.compile(r"(?:^|\n|\s)(解[:：]|【详解】|【解析】|【解答】|【分析】|【答案】|"
                                r"故选[:：]?\s*[A-D]|[（(]\d[）)]\s*(证明|解)[:：])")
ANSWER_IN_BLANK = re.compile(r"[ \u3000\xa0]{1,3}[^\s\u3000\xa0，。；]{1,24}[ \u3000\xa0]{1,3}[．。，；)）]")
INLINE_LATEX = re.compile(r"\$[^$]+\$")
OPTIONS = re.compile(r"A[．.、]\s*.+B[．.、].+C[．.、].+D[．.、]", re.S)
PUNCT = re.compile(r"[\s\u3000，。、；：？！“”‘’（）《》【】…—·,.;:?!\"'()\[\]{}<>_＿]+")
LEADING_NO = re.compile(r"^\s*\d+\s*[．.、]")

# (id 正则, extractor, label_source)；按顺序匹配
EXTRACTORS = [
    (r"^sliced_\d+yr_", "ten_year_pdf", "topic_lookup"),
    (r"^sliced_bjzk_", "beijing_zhongkao", "topic_lookup"),
    (r"^mother_hb_", "mother_handbook_ocr", "topic_lookup"),
    (r"^sliced_geom_", "geometry_template", "topic_lookup"),
    (r"^sliced_t\d+_ex\d+", "mother_topic_exercise", "topic_lookup"),
    (r"^sliced_t\d+_m\d+", "mother_topic_example", "topic_lookup"),
    (r"^sliced_micro_algebra_", "micro_algebra", "curated"),
    (r"^sliced_q\d+_", "targeted_step", "curated"),
]

# 旧字段 → 统一结构时被“吸收”的键；其余键一律进入 legacy
CONSUMED_KEYS = {
    "id", "name", "prompt", "content", "answer", "explanation", "type",
    "figures", "figure", "solution_figure", "difficulty", "variation_type", "hints",
    "model_id", "skills", "source_file", "source", "source_type", "mother_source",
    "topic_number", "topic_name", "chapter", "page", "mother_index", "sub_index", "sub_title",
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_text(s):
    return IMG_MD.sub("", s or "").strip()


def stem_hash(prompt):
    t = clean_text(prompt)
    t = LEADING_NO.sub("", t)
    t = PUNCT.sub("", t)
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:16]


def as_int(v):
    if v is None or v == "":
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def as_str(v):
    if v is None or v == "":
        return None
    return str(v)


def classify_extractor(qid):
    for pat, ext, src in EXTRACTORS:
        if re.match(pat, qid):
            return ext, src
    return "other", "topic_lookup"


def convert_item(it):
    qid = it["id"]
    extractor, label_source = classify_extractor(qid)
    prompt = it.get("prompt") or it.get("content") or ""

    figures = []
    for f in (it.get("figures") or []):
        if f and f not in figures:
            figures.append(f)
    if it.get("figure") and it["figure"] not in figures:
        figures.append(it["figure"])
    sol_figs = [it["solution_figure"]] if it.get("solution_figure") else []

    legacy = {k: v for k, v in it.items() if k not in CONSUMED_KEYS}
    legacy["type"] = it.get("type")
    if "content" in it and it["content"] != it.get("prompt"):
        legacy["content"] = it["content"]  # 当前数据中不存在此情况，保留以防无损性被破坏

    hints = it.get("hints") or {}
    hints = {k: str(hints.get(k, "")) for k in ("H0", "H1", "H2", "H3", "H4")}

    cq = it.get("content_quality")
    status = "draft" if cq == "placeholder" else "usable"

    return {
        "id": qid,
        "status": status,
        "issues": [],  # 由 annotate_issues 统一填写
        "title": as_str(it.get("name")),
        "prompt": prompt,
        "options": None,
        "answer_type": "choice" if it.get("type") == "choice" else "unknown",
        "answer_final": None,
        "answer_raw": it.get("answer"),
        "gradable": False,
        "solution": it.get("explanation"),
        "figures": figures,
        "solution_figures": sol_figs,
        "needs_figure": False,
        "difficulty": it.get("difficulty"),
        "variation_type": it.get("variation_type"),
        "hints": hints,
        "labels": {
            "model_id": it.get("model_id"),
            "skills": list(it.get("skills") or []),
            "label_source": label_source,
        },
        "provenance": {
            "extractor": extractor,
            "source_file": as_str(it.get("source_file")),
            "source_name": as_str(it.get("source")),
            "source_type": as_str(it.get("source_type")),
            "mother_source": as_str(it.get("mother_source")),
            "topic_number": as_str(it.get("topic_number")),
            "topic_name": as_str(it.get("topic_name")),
            "chapter": as_str(it.get("chapter")),
            "page": as_int(it.get("page")),
            "mother_index": as_int(it.get("mother_index")),
            "sub_index": as_int(it.get("sub_index")),
            "sub_title": as_str(it.get("sub_title")),
            "exam_score": None,
            "exam_score_source": None,
        },
        "dedup": {"stem_hash": stem_hash(prompt), "group_size": 1, "canonical_id": None},
        "verify": {"method": None, "result": None, "at": None, "note": None},
        "legacy": legacy,
        "decisions": [],
        "patches": [],
    }


# 整题重渲染的补丁（题干与解答均由源文件重新生成）：只有这类补丁才能豁免“公式丢失/填空外露”的旧库痕迹判定。
# 局部补丁（WP3-B 公式替换、WP3c 插图）只改动局部，判定仍以修改后的文本为准。
RERENDER_PATCH_FILES = {"data/slice_patches/wp2_reextract_from_source.json",
                        "data/slice_patches/wp3_rerender_usable.json"}


def annotate_issues(items, old_items=None):
    """确定性规则打问题标记。只标记，不修改题面、答案与状态之外的任何内容。"""
    hint_share = Counter(json.dumps(x["hints"], ensure_ascii=False, sort_keys=True) for x in items)
    groups = Counter(x["dedup"]["stem_hash"] for x in items)
    old_by_id = {o["id"]: o for o in (old_items or [])}
    for x in items:
        issues = set()
        patched = {f for pt in x["patches"] for f in pt["fields"]}
        # 整题由源文件保真渲染：WP2/WP3-A 的重渲染补丁，或 data/slice_additions 中的新题
        rerendered = (any(pt["file"] in RERENDER_PATCH_FILES for pt in x["patches"])
                      or bool((x.get("legacy") or {}).get("added_by")))
        # 判定只看纯文字：配图与 $LaTeX$ 公式先剥离，避免把公式内的 x^{2} 等当作问题
        p = INLINE_LATEX.sub(" ", clean_text(x["prompt"]))
        # 解答被补丁替换后，检查新解答（而不是旧库 answer_raw）；否则检查 answer_raw
        ans = x["answer_raw"] if "solution" not in patched else (x["solution"] or "")
        text = INLINE_LATEX.sub(" ", (x["prompt"] or "") + (ans or ""))
        if x["legacy"].get("content_quality") == "placeholder" and "solution" not in patched:
            issues.add("placeholder_answer")
        if HEADING.match(p) and len(p) < 40:
            issues.add("heading_only")
        if x["provenance"]["extractor"] == "geometry_template":
            issues.add("template_stem")
        if LOST_SUP.search(INLINE_LATEX.sub(" ", text)):
            issues.add("lost_superscript_suspect")
        if FORMULA_LOST.search(p) and not rerendered:
            issues.add("formula_lost_suspect")
        if GARBAGE.search(text):
            issues.add("ocr_garbage_suspect")
        if AD_WATERMARK.search(text + (x["solution"] or "")):
            issues.add("ad_watermark")
        if SOLUTION_IN_PROMPT.search(clean_text(x["prompt"])):
            issues.add("solution_in_prompt")
        if not rerendered and ANSWER_IN_BLANK.search(clean_text(x["prompt"])):
            issues.add("answer_in_blank_suspect")
        if "如图" in (x["prompt"] or "") and not x["figures"] and "![" not in (x["prompt"] or ""):
            x["needs_figure"] = True
            issues.add("needs_figure")
        else:
            x["needs_figure"] = False
        o = old_by_id.get(x["id"], {})
        legacy_expl = o.get("explanation") if o else x["solution"]
        if (x["answer_raw"] and x["answer_raw"] == legacy_expl
                and "placeholder_answer" not in issues and not rerendered):
            issues.add("answer_equals_solution")
        if x["options"] is None and OPTIONS.search(p):
            issues.add("options_unparsed")
        n = groups[x["dedup"]["stem_hash"]]
        x["dedup"]["group_size"] = n
        if n > 1:
            issues.add("duplicate_stem")
        if hint_share[json.dumps(x["hints"], ensure_ascii=False, sort_keys=True)] >= GENERIC_HINT_MIN_SHARE:
            issues.add("generic_hints")
        if (x["labels"]["label_source"] == "topic_lookup"
                and x["labels"]["model_id"] == "model_linear_function_extremum"
                and "一次函数" not in (x["provenance"]["topic_name"] or "")):
            issues.add("model_topic_mismatch_suspect")
        if any(d.get("reason") == "annotated_stem_figure" for d in (x.get("decisions") or [])):
            issues.add("annotated_stem_figure")
        x["issues"] = [i for i in ISSUE_LIST if i in issues]
        if "annotated_stem_figure" in issues and "annotated_stem_figure" not in x["issues"]:
            x["issues"].append("annotated_stem_figure")
        # 初始状态：仍是占位答案 → draft；其余 → usable（之后再重放处置决策）
        x["status"] = "draft" if "placeholder_answer" in issues else "usable"


PATCHABLE = {"prompt", "solution", "figures"}


def model_registry():
    """(合法 model_id 集合, 别名 → 规范 id)。models.json 不改动；别名只在标签层生效。"""
    with open(MODELS_PATH, encoding="utf-8") as f:
        ids = {m["id"] for m in json.load(f)["models"]}
    aliases = {}
    if os.path.exists(CANONICAL_PATH):
        with open(CANONICAL_PATH, encoding="utf-8") as f:
            aliases = json.load(f).get("aliases", {})
    return ids, aliases


def apply_labels(items, exclude=(), upto=None):
    """重放 data/slice_labels/*.json（按文件名排序）的标签改写（模型 model_id 和/或技能 skills）。

    安全约束：改模型的条目绑定 requires_model_before，改技能的条目绑定 requires_skills_before；
    旧标签已变 → 迁移失败。新 model_id 必须是 models.json 中的规范 id（不能是别名）或 null；
    新 skills 必须全部是 topics.json 中存在的知识点 id。
    """
    if not os.path.isdir(LABELS_DIR):
        return []
    ids, aliases = model_registry()
    topic_ids = None
    by_id = {x["id"]: x for x in items}
    applied = []
    for name in sorted(os.listdir(LABELS_DIR)):
        if not name.endswith(".json"):
            continue
        rel = "data/slice_labels/" + name
        if rel in exclude or (upto and name >= upto):
            continue
        with open(os.path.join(LABELS_DIR, name), encoding="utf-8") as f:
            lf = json.load(f)
        n = 0
        for e in lf["labels"]:
            x = by_id.get(e["id"])
            if x is None:
                raise SystemExit("[标签失败] %s：条目 %s 不存在" % (rel, e["id"]))
            if "model_id" in e["set"]:
                if x["labels"]["model_id"] != e["requires_model_before"]:
                    raise SystemExit("[标签失败] %s：%s 的旧标签已变化（%s ≠ %s），请重新生成"
                                     % (rel, e["id"], x["labels"]["model_id"], e["requires_model_before"]))
                mid = e["set"]["model_id"]
                if mid is not None and (mid not in ids or mid in aliases):
                    raise SystemExit("[标签失败] %s：%s 的新模型 %s 不是规范 id" % (rel, e["id"], mid))
                x["labels"]["model_id"] = mid
                x["labels"]["label_source"] = e["set"]["label_source"]
            if "skills" in e["set"]:
                if list(x["labels"]["skills"]) != list(e["requires_skills_before"]):
                    raise SystemExit("[标签失败] %s：%s 的旧技能已变化（%s ≠ %s），请重新生成"
                                     % (rel, e["id"], x["labels"]["skills"], e["requires_skills_before"]))
                if topic_ids is None:
                    topic_ids = load_topic_ids()
                bad = [k for k in e["set"]["skills"] if k not in topic_ids]
                if bad:
                    raise SystemExit("[标签失败] %s：%s 的技能 %s 不在 topics.json 中" % (rel, e["id"], bad))
                x["labels"]["skills"] = list(e["set"]["skills"])
                x["labels"]["skill_source"] = e["set"]["skill_source"]
            x["patches"].append({"wp": lf["wp"], "fields": ["labels"], "file": rel})
            n += 1
        applied.append((rel, n))
    return applied


def load_topic_ids():
    with open(os.path.join(DATA, "topics.json"), encoding="utf-8") as f:
        t = json.load(f)
    tl = t if isinstance(t, list) else next(v for v in t.values() if isinstance(v, list))
    return {x["id"] for x in tl}


def apply_exam_scores(items, exclude=(), upto=None):
    """重放 data/slice_exam_scores/*.json（按文件名排序）的真题分值标注。

    分值不改动题干/答案/标签，只写 provenance.exam_score / exam_score_source。
    安全约束：每条绑定 requires_prompt_sha16_before（题干当前哈希前16位）；
    题干已被后续补丁改动而不一致 \u2192 迁移失败，而不是静默套用过期的分值对应关系。
    """
    if not os.path.isdir(EXAM_SCORES_DIR):
        return []
    by_id = {x["id"]: x for x in items}
    applied = []
    for name in sorted(os.listdir(EXAM_SCORES_DIR)):
        if not name.endswith(".json"):
            continue
        rel = "data/slice_exam_scores/" + name
        if rel in exclude or (upto and name >= upto):
            continue
        with open(os.path.join(EXAM_SCORES_DIR, name), encoding="utf-8") as f:
            sf = json.load(f)
        n = 0
        for e in sf["scores"]:
            x = by_id.get(e["id"])
            if x is None:
                raise SystemExit("[分值失败] %s：条目 %s 不存在" % (rel, e["id"]))
            cur = hashlib.sha256((x["prompt"] or "").encode("utf-8")).hexdigest()[:16]
            want = e.get("requires_prompt_sha16_before")
            if cur != want:
                raise SystemExit("[分值失败] %s：%s 的题干已变化（%s ≠ %s），分值对应关系失效，请重新核验"
                                 % (rel, e["id"], cur, want))
            score = e["set"]["exam_score"]
            if not isinstance(score, int) or isinstance(score, bool) or score <= 0:
                raise SystemExit("[分值失败] %s：%s 的分值 %r 非正整数" % (rel, e["id"], score))
            x["provenance"]["exam_score"] = score
            x["provenance"]["exam_score_source"] = e["set"]["exam_score_source"]
            x["patches"].append({"wp": sf["wp"], "fields": ["exam_score"], "file": rel})
            n += 1
        applied.append((rel, n))
    return applied


VERIFY_RANK = {
    None: 0,
    "extract_checked": 1,
    "second_pass": 2,
    "blind_verified": 2,
    "sympy": 3,
    "cas_verified": 3,
    "manual": 4,
}


def apply_hints(items, exclude=(), upto=None):
    """重放 data/slice_hints/*.json（按文件名排序）的题目专属 H0–H4 微提示补丁。

    安全约束：每条绑定 requires_prompt_sha16_before；H0–H4 必须齐全且非空。
    """
    if not os.path.isdir(HINTS_DIR):
        return []
    by_id = {x["id"]: x for x in items}
    applied = []
    for name in sorted(os.listdir(HINTS_DIR)):
        if not name.endswith(".json"):
            continue
        rel = "data/slice_hints/" + name
        if rel in exclude or (upto and name >= upto):
            continue
        with open(os.path.join(HINTS_DIR, name), encoding="utf-8") as f:
            hf = json.load(f)
        n = 0
        for e in hf["hints"]:
            x = by_id.get(e["id"])
            if x is None:
                raise SystemExit("[提示失败] %s：条目 %s 不存在" % (rel, e["id"]))
            cur = hashlib.sha256((x["prompt"] or "").encode("utf-8")).hexdigest()[:16]
            want = e.get("requires_prompt_sha16_before")
            if cur != want:
                raise SystemExit("[提示失败] %s：%s 的题干已变化（%s ≠ %s），提示前提失效，请重新生成"
                                 % (rel, e["id"], cur, want))
            h = e["set"]["hints"]
            for hk in ("H0", "H1", "H2", "H3", "H4"):
                if not isinstance(h.get(hk), str) or not h[hk].strip():
                    raise SystemExit("[提示失败] %s：%s 缺少非空 %s" % (rel, e["id"], hk))
            x["hints"] = {hk: h[hk].strip() for hk in ("H0", "H1", "H2", "H3", "H4")}
            x["patches"].append({"wp": hf["wp"], "fields": ["hints"], "file": rel})
            n += 1
        applied.append((rel, n))
    return applied


def apply_verify(items, exclude=(), upto=None):
    """重放 data/slice_verify/*.json（按文件名排序）的盲解/符号核验结果。

    支持多轮核验单调升级（VERIFY_RANK：extract_checked < blind_verified < cas_verified < manual）：
    - 仅允许对 usable / verified 条目执行（拒绝 retired / draft）；
    - 严格校验 requires_content_sha16_before；
    - 仅当新核验等级严格高于当前等级时覆盖（不降级）；
    - 仅真实盲解 / CAS 求解 / 人工复核 agree 才推进为 verified。
    """
    if not os.path.isdir(VERIFY_DIR):
        return []
    by_id = {x["id"]: x for x in items}
    applied = []
    for name in sorted(os.listdir(VERIFY_DIR)):
        if not name.endswith(".json"):
            continue
        rel = "data/slice_verify/" + name
        if rel in exclude or (upto and name >= upto):
            continue
        with open(os.path.join(VERIFY_DIR, name), encoding="utf-8") as f:
            vf = json.load(f)
        n = 0
        for e in vf["verifications"]:
            x = by_id.get(e["id"])
            if x is None:
                raise SystemExit("[核验失败] %s：条目 %s 不存在" % (rel, e["id"]))
            basis = (x["prompt"] or "") + "\x00" + (x["solution"] or "") + "\x00" + (x["answer_final"] or "")
            have = hashlib.sha256(basis.encode("utf-8")).hexdigest()[:16]
            want = e.get("requires_content_sha16_before")
            if have != want:
                raise SystemExit("[核验失败] %s：%s 的题干/解答/答案已变化（%s ≠ %s），核验结论前提失效，请重新核验"
                                 % (rel, e["id"], have, want))
            if x["status"] not in ("usable", "verified"):
                raise SystemExit("[核验失败] %s：%s 当前状态是 %s，无法施加核验"
                                 % (rel, e["id"], x["status"]))
            s = e["set"]
            valid_methods = (
                "extract_checked",
                "blind_verified",
                "cas_verified",
                "second_pass",
                "sympy",
                "manual",
            )
            true_verify_methods = (
                "blind_verified",
                "cas_verified",
                "second_pass",
                "sympy",
                "manual",
            )
            new_method = s["verify"]["method"]
            if new_method not in valid_methods:
                raise SystemExit("[核验失败] %s：%s 的核验方法 %r 不在枚举内" % (rel, e["id"], new_method))
            if s["verify"]["result"] not in ("agree", "disagree", "adjudicated"):
                raise SystemExit("[核验失败] %s：%s 的核验结论 %r 不在枚举内" % (rel, e["id"], s["verify"]["result"]))
            cur_method = (x.get("verify") or {}).get("method")
            if VERIFY_RANK.get(new_method, 0) <= VERIFY_RANK.get(cur_method, 0) and cur_method is not None:
                continue
            x["verify"] = dict(s["verify"])
            # 仅真实盲解 / CAS 求解 / 人工复核通过才推进至 verified；extract_checked 保持 usable
            if s["verify"]["result"] == "agree" and new_method in true_verify_methods:
                x["status"] = "verified"
            x["patches"].append({"wp": vf["wp"], "fields": ["verify"], "file": rel})
            n += 1
        applied.append((rel, n))
    return applied


def apply_answer_extraction(items, exclude=(), upto=None):
    """重放 data/slice_answer_extraction/*.json（按文件名排序）的答案提取结果（WP4）。

    只设置 answer_type / options / answer_final / gradable 四个字段，不改题干/解答/标签。
    安全约束：每条绑定 requires_prompt_sha16_before（题干当前哈希前16位，与 apply_exam_scores 口径一致，
    对旧库来源和新增(additions)来源的条目统一生效），题干已被后续改动而不一致 → 迁移失败，而不是
    静默套用过期的提取结果。
    """
    if not os.path.isdir(ANSWER_EXTRACTION_DIR):
        return []
    by_id = {x["id"]: x for x in items}
    applied = []
    for name in sorted(os.listdir(ANSWER_EXTRACTION_DIR)):
        if not name.endswith(".json"):
            continue
        rel = "data/slice_answer_extraction/" + name
        if rel in exclude or (upto and name >= upto):
            continue
        with open(os.path.join(ANSWER_EXTRACTION_DIR, name), encoding="utf-8") as f:
            af = json.load(f)
        n = 0
        for e in af["answers"]:
            x = by_id.get(e["id"])
            if x is None:
                raise SystemExit("[答案提取失败] %s：条目 %s 不存在" % (rel, e["id"]))
            have = hashlib.sha256((x["prompt"] or "").encode("utf-8")).hexdigest()[:16]
            want = e.get("requires_prompt_sha16_before")
            if have != want:
                raise SystemExit("[答案提取失败] %s：%s 旧库题干已变化（%s ≠ %s），提取结果前提失效，请重新生成"
                                 % (rel, e["id"], have, want))
            s = e["set"]
            if s["answer_type"] not in ("choice", "numeric", "expression", "fill", "proof", "open", "unknown"):
                raise SystemExit("[答案提取失败] %s：%s 的 answer_type %r 不在枚举内" % (rel, e["id"], s["answer_type"]))
            if s["answer_type"] == "choice":
                if not s.get("options") or len(s["options"]) < 2:
                    raise SystemExit("[答案提取失败] %s：%s 是选择题但 options 不足2个" % (rel, e["id"]))
                keys = {o["key"] for o in s["options"]}
                if s["answer_final"] not in keys:
                    raise SystemExit("[答案提取失败] %s：%s 的 answer_final %r 不在 options %s 中"
                                     % (rel, e["id"], s["answer_final"], sorted(keys)))
            if not s.get("answer_final"):
                raise SystemExit("[答案提取失败] %s：%s 的 answer_final 为空" % (rel, e["id"]))
            x["answer_type"] = s["answer_type"]
            x["options"] = s.get("options")
            x["answer_final"] = s["answer_final"]
            x["gradable"] = bool(s.get("gradable"))
            x["patches"].append({"wp": af["wp"], "fields": ["answer_extraction"], "file": rel})
            n += 1
        applied.append((rel, n))
    return applied


def canonicalize_models(items):
    """标签层模型合并：别名 → 规范 id（不改 models.json，下游引擎照常读取）。"""
    ids, aliases = model_registry()
    n = 0
    for x in items:
        mid = x["labels"]["model_id"]
        if mid in aliases:
            # 不写入 patches：上游生成脚本（WP3-A/B）把“有其他补丁”视为已处理，记录会改变它们的目标集合
            x["labels"]["model_id"] = aliases[mid]
            n += 1
    return n


def apply_additions(items, exclude=(), upto=None):
    """追加 data/slice_additions/*.json 中的新题（按文件名排序）。

    新题已是 v3 结构；status / issues / dedup 由后续 annotate_issues、apply_decisions、refresh_dedup 统一计算。
    安全约束：id 不得与旧库或其他新增文件冲突；legacy.added_by 必须等于所在文件；
    每条绑定 requires_content_sha16（题干 + 解答），文件被手改即迁移失败。
    """
    if not os.path.isdir(ADDITIONS_DIR):
        return []
    seen = {x["id"] for x in items}
    applied = []
    for name in sorted(os.listdir(ADDITIONS_DIR)):
        if not name.endswith(".json"):
            continue
        rel = "data/slice_additions/" + name
        if rel in exclude or (upto and name >= upto):
            continue
        with open(os.path.join(ADDITIONS_DIR, name), encoding="utf-8") as f:
            af = json.load(f)
        n = 0
        for it in af["items"]:
            if it["id"] in seen:
                raise SystemExit("[新增失败] %s：id %s 已存在" % (rel, it["id"]))
            if (it.get("legacy") or {}).get("added_by") != rel:
                raise SystemExit("[新增失败] %s：%s 的 legacy.added_by 与所在文件不符" % (rel, it["id"]))
            sha = hashlib.sha256(((it.get("prompt") or "") + "\x00" + (it.get("solution") or ""))
                                 .encode("utf-8")).hexdigest()[:16]
            if sha != it["legacy"].get("requires_content_sha16"):
                raise SystemExit("[新增失败] %s：%s 内容与生成时不一致（文件被手改？），请重新生成" % (rel, it["id"]))
            x = json.loads(json.dumps(it, ensure_ascii=False))
            x["issues"], x["decisions"], x["patches"] = [], [], []
            x["dedup"] = {"stem_hash": stem_hash(x["prompt"]), "group_size": 1, "canonical_id": None}
            x["provenance"].setdefault("exam_score", None)
            x["provenance"].setdefault("exam_score_source", None)
            items.append(x)
            seen.add(x["id"])
            n += 1
        applied.append((rel, n))
    return applied


def apply_patches(items, old_items, exclude=()):
    """重放 data/slice_patches/*.json（按文件名排序）的内容补丁。

    安全约束：每条补丁绑定旧库 prompt 的 SHA-256 前 16 位；旧库内容变化 → 迁移失败。
    补丁只能改 prompt / solution / figures；answer_raw 永远保留旧库原文以便追溯。
    """
    if not os.path.isdir(PATCHES_DIR):
        return []
    by_id = {x["id"]: x for x in items}
    old_by_id = {o["id"]: o for o in old_items}
    applied = []
    for name in sorted(os.listdir(PATCHES_DIR)):
        if not name.endswith(".json"):
            continue
        rel = "data/slice_patches/" + name
        if rel in exclude:
            continue
        with open(os.path.join(PATCHES_DIR, name), encoding="utf-8") as f:
            pf = json.load(f)
        n = 0
        for pt in pf["patches"]:
            x = by_id.get(pt["id"])
            if x is None:
                raise SystemExit("[补丁失败] %s：条目 %s 不存在" % (rel, pt["id"]))
            old_prompt = old_by_id[pt["id"]].get("prompt") or old_by_id[pt["id"]].get("content") or ""
            want = pt.get("requires_legacy_prompt_sha16")
            have = hashlib.sha256(old_prompt.encode("utf-8")).hexdigest()[:16]
            if want != have:
                raise SystemExit("[补丁失败] %s：%s 旧库题干已变化（%s ≠ %s），补丁前提失效，请重新生成"
                                 % (rel, pt["id"], have, want))
            before = pt.get("requires_prompt_sha16_before")
            if before is not None:
                cur = hashlib.sha256((x["prompt"] or "").encode("utf-8")).hexdigest()[:16]
                if cur != before:
                    raise SystemExit("[补丁失败] %s：%s 应用前题干已被更早的补丁改变（%s ≠ %s），请重新生成"
                                     % (rel, pt["id"], cur, before))
            bad = set(pt["set"]) - PATCHABLE
            if bad:
                raise SystemExit("[补丁失败] %s：%s 试图修改不允许的字段 %s" % (rel, pt["id"], sorted(bad)))
            for k, v in pt["set"].items():
                x[k] = list(v) if k == "figures" else v
            x["dedup"]["stem_hash"] = stem_hash(x["prompt"])
            x["patches"].append({"wp": pf["wp"], "fields": sorted(pt["set"]), "file": rel})
            n += 1
        applied.append((rel, n))
    return applied


def apply_decisions(items, old_items=None, exclude=()):
    """重放 data/slice_decisions/*.json（按文件名排序）。

    安全约束：每条决策必须声明前提——requires_issue（目标条目当前确实带有该问题标记），
    或 requires_legacy_prompt_sha16（旧库题干未变）；
    若旧库内容变化导致条件不再成立，迁移直接失败，而不是静默地把一道好题退役。
    """
    ALIAS_TARGETS.clear()
    if not os.path.isdir(DECISIONS_DIR):
        return []
    by_id = {x["id"]: x for x in items}
    old_by_id = {o["id"]: o for o in (old_items or [])}
    applied = []
    for name in sorted(os.listdir(DECISIONS_DIR)):
        if not name.endswith(".json"):
            continue
        rel = "data/slice_decisions/" + name
        if rel in exclude:
            continue
        with open(os.path.join(DECISIONS_DIR, name), encoding="utf-8") as f:
            dec = json.load(f)
        wp = dec["wp"]
        n = 0
        for d in dec["decisions"]:
            x = by_id.get(d["id"])
            if x is None:
                raise SystemExit("[决策失败] %s：条目 %s 不存在" % (rel, d["id"]))
            need = d.get("requires_issue")
            need_sha = d.get("requires_legacy_prompt_sha16")
            need_stem = d.get("requires_stem_hash")
            if not need and not need_sha and not need_stem:
                raise SystemExit("[决策失败] %s：%s 未声明任何前提（requires_issue / "
                                 "requires_legacy_prompt_sha16 / requires_stem_hash）" % (rel, d["id"]))
            if need_stem and x["dedup"]["stem_hash"] != need_stem:
                raise SystemExit("[决策失败] %s：%s 的归一化题干已变化（%s ≠ %s），去重前提失效，请重新生成"
                                 % (rel, d["id"], x["dedup"]["stem_hash"], need_stem))
            cid = d.get("canonical_id")
            if cid is not None:
                c = by_id.get(cid)
                if c is None or c is x or c["dedup"]["stem_hash"] != x["dedup"]["stem_hash"]:
                    raise SystemExit("[决策失败] %s：%s 的主条目 %s 不存在或题干不同" % (rel, d["id"], cid))
                if c["status"] == "retired":
                    raise SystemExit("[决策失败] %s：%s 的主条目 %s 已退役" % (rel, d["id"], cid))
                x["dedup"]["canonical_id"] = cid
            if need and need not in x["issues"]:
                raise SystemExit("[决策失败] %s：%s 已不再带有 %s 标记，决策前提失效，请复核"
                                 % (rel, d["id"], need))
            if need_sha:
                o = old_by_id.get(d["id"]) or {}
                have = hashlib.sha256((o.get("prompt") or o.get("content") or "").encode("utf-8")).hexdigest()[:16]
                if have != need_sha:
                    raise SystemExit("[决策失败] %s：%s 旧库题干已变化（%s ≠ %s），决策前提失效，请复核"
                                     % (rel, d["id"], have, need_sha))
            x["status"] = d["set_status"]
            if d.get("reason") == "annotated_stem_figure" and "annotated_stem_figure" not in x["issues"]:
                x["issues"].append("annotated_stem_figure")
            x["decisions"].append({"wp": wp, "set_status": d["set_status"],
                                   "reason": d["reason"], "file": rel})
            ev = d.get("evidence") or {}
            tgt = cid or ev.get("merged_into") or ev.get("canonical")
            ALIAS_TARGETS[d["id"]] = tgt if tgt != d["id"] else None
            n += 1
        applied.append((rel, n))
    return applied


ALIAS_TARGETS = {}  # 本次重放中各条目最后一条决策给出的替代条目（去重主条目 / 合并目标 / 复制组主条目）


def refresh_dedup(items):
    """决策重放后，按“未退役条目”重新计算题干重复组：已去重的组不再标 duplicate_stem。"""
    live = Counter(x["dedup"]["stem_hash"] for x in items if x["status"] != "retired")
    for x in items:
        if x["status"] == "retired":
            continue
        n = live[x["dedup"]["stem_hash"]]
        x["dedup"]["group_size"] = n
        iss = set(x["issues"])
        if n > 1:
            iss.add("duplicate_stem")
        else:
            iss.discard("duplicate_stem")
        x["issues"] = [i for i in ISSUE_LIST if i in iss]


def frozen_baseline_sha():
    """冻结基线：backups/slices/MANIFEST.json 中最后一条登记的 sha256（没有登记则不校验）。"""
    mp = os.path.join(BACKUP_DIR, "MANIFEST.json")
    if not os.path.exists(mp):
        return None
    with open(mp, encoding="utf-8") as f:
        m = json.load(f)
    return m[-1]["sha256"] if m else None


def build_aliases(items):
    """退役 id → 现存替代 id 的映射（链式解析到底）。没有替代的（标题、模板题、残片）target 为 null。"""
    by_id = {x["id"]: x for x in items}
    out = {}
    for x in sorted((y for y in items if y["status"] == "retired"), key=lambda y: y["id"]):
        last = x["decisions"][-1] if x["decisions"] else {}
        t, seen = ALIAS_TARGETS.get(x["id"]), {x["id"]}
        while t and t in by_id and by_id[t]["status"] == "retired" and t not in seen:
            seen.add(t)
            t = ALIAS_TARGETS.get(t)
        if t and (t not in by_id or by_id[t]["status"] == "retired"):
            t = None
        out[x["id"]] = {"target": t, "target_status": by_id[t]["status"] if t else None,
                        "reason": last.get("reason"), "wp": last.get("wp")}
    return out


def build_state(exclude=(), upto=None):
    """在内存中重建 v3 条目（不写盘）。exclude 为要忽略的补丁/决策文件（data/... 相对路径），
    供生成脚本取得“自己生效之前”的状态，保证重复运行结果一致。"""
    # 旧库是所有补丁/决策的冻结基线。生成脚本若在旧库被改动后运行，会悄悄缩小目标集合、
    # 用更少的结果覆盖自己的产出（2026-11-21 实际发生过一次）。因此基线不一致时一律拒绝。
    have = sha256_file(LEGACY_PATH)
    want = frozen_baseline_sha()
    if want and have != want:
        raise SystemExit("[旧库已变化] data/sliced_mother_questions.json 当前 sha256=%s…，与冻结基线 %s… 不一致。"
                         "生成脚本拒绝运行，以免用错误的目标集合覆盖已有补丁。请先决定：恢复旧库，或在 "
                         "backups/slices/MANIFEST.json 中登记新基线并重新生成全部补丁。" % (have[:16], want[:16]))
    with open(LEGACY_PATH, encoding="utf-8") as f:
        old_items = json.load(f)["items"]
    exclude = set(exclude)
    if upto:
        # 只保留文件名排在 upto 之前的补丁/决策（即上游工作包），供生成脚本取得“上游状态”
        for d_, pre in ((PATCHES_DIR, "data/slice_patches/"), (DECISIONS_DIR, "data/slice_decisions/")):
            if os.path.isdir(d_):
                exclude |= {pre + n for n in os.listdir(d_) if n.endswith(".json") and n >= upto}
    items = [convert_item(it) for it in old_items]
    apply_additions(items, exclude, upto)
    apply_patches(items, old_items, exclude)
    apply_answer_extraction(items, exclude, upto)
    apply_exam_scores(items, exclude, upto)
    canonicalize_models(items)   # 先归并别名，标签文件的 requires_model_before 以归并后的标签为准
    apply_labels(items, exclude, upto)
    apply_hints(items, exclude, upto)
    annotate_issues(items, old_items)
    apply_decisions(items, old_items, exclude)
    apply_verify(items, exclude, upto)
    refresh_dedup(items)
    return items, old_items


def build_counts(items):
    return {
        "total": len(items),
        "by_status": dict(sorted(Counter(x["status"] for x in items).items())),
        "by_issue": {i: sum(1 for x in items if i in x["issues"]) for i in ISSUE_LIST},
    }


def atomic_write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)


def backup_legacy(src_sha, version):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    name = "sliced_mother_questions.v%s.%s.json" % (version, src_sha[:12])
    dst = os.path.join(BACKUP_DIR, name)
    if not os.path.exists(dst):
        shutil.copy2(LEGACY_PATH, dst)
    dst_sha = sha256_file(dst)
    if dst_sha != src_sha:
        raise SystemExit("[备份失败] 备份文件 SHA-256 与原文件不一致：%s" % dst)
    manifest_path = os.path.join(BACKUP_DIR, "MANIFEST.json")
    manifest = []
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as f:
            manifest = json.load(f)
    if not any(m.get("sha256") == src_sha for m in manifest):
        manifest.append({
            "file": name,
            "original": "cn-math-taxonomy/data/sliced_mother_questions.json",
            "version": version,
            "sha256": src_sha,
            "size": os.path.getsize(dst),
            "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
            "reason": "题库质量提升方案 WP0 迁移前基线备份",
        })
        atomic_write_json(manifest_path, manifest)
    return dst


def migrate(do_backup=False, dry_run=False):
    src_sha = sha256_file(LEGACY_PATH)
    want = frozen_baseline_sha()
    if want and src_sha != want:
        raise SystemExit("[旧库已变化] 当前 sha256=%s…，冻结基线 %s…；拒绝生成 v3。" % (src_sha[:16], want[:16]))
    with open(LEGACY_PATH, encoding="utf-8") as f:
        legacy = json.load(f)
    old_items = legacy["items"]
    version = str(legacy.get("version"))

    if do_backup and not dry_run:
        dst = backup_legacy(src_sha, version)
        print("[备份] %s  sha256=%s" % (dst, src_sha))

    items = [convert_item(it) for it in old_items]
    added = apply_additions(items)
    for rel, n in added:
        print("[新增] %s：%d 条" % (rel, n))
    patched = apply_patches(items, old_items)
    for rel, n in patched:
        print("[补丁] %s：%d 条" % (rel, n))
    extracted = apply_answer_extraction(items)
    for rel, n in extracted:
        print("[答案提取] %s：%d 条" % (rel, n))
    scored = apply_exam_scores(items)
    for rel, n in scored:
        print("[分值] %s：%d 条" % (rel, n))
    n_can = canonicalize_models(items)
    if n_can:
        print("[标签] 模型别名归并：%d 条" % n_can)
    labeled = apply_labels(items)
    for rel, n in labeled:
        print("[标签] %s：%d 条" % (rel, n))
    hinted = apply_hints(items)
    for rel, n in hinted:
        print("[提示] %s：%d 条" % (rel, n))
    annotate_issues(items, old_items)
    applied = apply_decisions(items, old_items)
    for rel, n in applied:
        print("[决策] %s：%d 条" % (rel, n))
    verified = apply_verify(items)
    for rel, n in verified:
        print("[核验] %s：%d 条" % (rel, n))
    refresh_dedup(items)
    aliases = build_aliases(items)

    # 无损性自检：每条旧记录的每个键要么被吸收，要么在 legacy 中
    for it, x in zip(old_items, items):
        lost = [k for k in it if k not in CONSUMED_KEYS and k not in x["legacy"]]
        if lost:
            raise SystemExit("[无损性失败] %s 丢失字段 %s" % (it["id"], lost))

    declared_a, declared_b = legacy.get("total_sliced"), legacy.get("total_slices")
    doc = {
        "schema_version": SCHEMA_VERSION,
        "schema": "schemas/slice.schema.json",
        "generated_by": "scripts/migrate_slices_v3.py",
        "source": {
            "path": "data/sliced_mother_questions.json",
            "sha256": src_sha,
            "version": version,
            "declared_total_sliced": declared_a,
            "declared_total_slices": declared_b,
            "actual_items": len(old_items),
            "count_conflict": len({declared_a, declared_b, len(old_items)} - {None}) > 1,
        },
        "status_policy": {
            "retired": "不是题或无法修复；检索、组卷、判分一律排除",
            "draft": "题干可用但答案/解析/配图不全；检索、组卷、判分一律排除",
            "usable": "题干、答案、配图齐全且文本已清洗；可检索、可组卷，不可自动判分",
            "verified": "answer_final 已经盲解或 SymPy 核验；gradable=true 时可自动判分",
            "initial": "按 content_quality 推出初值（placeholder→draft，其余→usable），"
                       "再按文件名顺序重放 data/slice_decisions/*.json 中的处置决策",
        },
        "additions_applied": [{"file": rel, "count": n} for rel, n in added],
        "patches_applied": [{"file": rel, "count": n} for rel, n in patched],
        "answer_extraction_applied": [{"file": rel, "count": n} for rel, n in extracted],
        "exam_scores_applied": [{"file": rel, "count": n} for rel, n in scored],
        "labels_applied": [{"file": rel, "count": n} for rel, n in labeled] + (
            [{"file": "data/mappings/model_canonical.json", "count": n_can}] if n_can else []),
        "hints_applied": [{"file": rel, "count": n} for rel, n in hinted],
        "decisions_applied": [{"file": rel, "count": n} for rel, n in applied],
        "verifications_applied": [{"file": rel, "count": n} for rel, n in verified],
        "blocking_issues": sorted(BLOCKING_ISSUES),
        "counts": build_counts(items),
        "items": items,
    }

    c = doc["counts"]
    print("[迁移] 源 v%s，%d 条，sha256=%s" % (version, len(items), src_sha[:16]))
    if doc["source"]["count_conflict"]:
        print("[提示] 旧库计数自相矛盾：total_sliced=%s，total_slices=%s，实际=%d；v3 以实际条数为准"
              % (declared_a, declared_b, len(old_items)))
    print("[状态] %s" % c["by_status"])
    print("[问题] %s" % {k: v for k, v in c["by_issue"].items() if v})
    if dry_run:
        print("[dry-run] 未写入任何文件")
        return doc
    atomic_write_json(V3_PATH, doc)
    print("[写入] %s" % V3_PATH)
    atomic_write_json(ALIAS_PATH, {
        "description": "切片题库退役 id → 现存替代 id。下游（训练包、测试、FSRS 历史）遇到退役 id 时按 target 跳转；"
                       "target 为 null 表示没有替代（标题、模板题、残片），应从引用中移除。由 migrate_slices_v3.py 生成，勿手改。",
        "generated_by": "scripts/migrate_slices_v3.py",
        "source_sha256": src_sha,
        "count": len(aliases),
        "with_target": sum(1 for v in aliases.values() if v["target"]),
        "aliases": aliases,
    })
    print("[写入] %s（%d 条，其中有替代 %d 条）" % (ALIAS_PATH, len(aliases),
                                            sum(1 for v in aliases.values() if v["target"])))
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser(description="切片题库 v2.x → v3 迁移（非破坏式）")
    ap.add_argument("--backup", action="store_true", help="迁移前把原文件备份到 <根>/backups/slices/")
    ap.add_argument("--dry-run", action="store_true", help="只打印统计，不写文件")
    args = ap.parse_args(argv)
    migrate(do_backup=args.backup, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
