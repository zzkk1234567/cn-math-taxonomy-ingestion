# -*- coding: utf-8 -*-
"""
unified_exam_ingestor.py
配置驱动的“带答案解析试卷”统一接入引擎 (UnifiedExamIngestor)。

替代复制粘贴式的 wp1b / wp1c / wp1d / wp1e / wp1f 脚本扩张，收敛为 5 段标准管道：
  1. ExamProfile        — 加载 YAML/JSON 声明式试卷配置
  2. DocxExamAdapter    — 复用增强版 wp2.DocRenderer（含 WMF→PNG 转换），支持 tixing / numbered / two_part 版式
  3. PdfExamAdapter     — 基于 PyMuPDF，支持配置化题号锚点与完整多页跨页题干/解析高清裁剪（无截断）
  4. QualityAndDedupGate— 基于全量活跃池（mig.build_state）执行精确 stem_hash + 汉字序列近似去重与阻断过滤
  5. ReplayBundleEmitter— 原子输出符合 schemas/slice.schema.json 的 data/slice_additions/<batch>.json

用法（在工作区或 cn-math-taxonomy 目录下）：
  python cn-math-taxonomy/scripts/unified_exam_ingestor.py --profile cn-math-taxonomy/configs/exam_profiles/renjiao_tixing_docx.yaml --check
  python cn-math-taxonomy/scripts/unified_exam_ingestor.py --profile <yaml> --write [--out data/slice_additions/xxx.json]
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
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import yaml

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import migrate_slices_v3 as mig
import wmf_converter
import wp1b_renjiao_models as rj
import wp2_reextract_from_source as wp2

ROOT = mig.ROOT
DATA = mig.DATA
WORKSPACE_ROOT = mig.WORKSPACE_ROOT

SOL_SPLIT_RE = re.compile(r"^\s*(【答案】|【解析】|【详解】|【分析】|【解答】|【试题解析】|解[:：]|证明[:：])")
SOLVE_HEADER_RE = re.compile(r"^[一二三四五]\s*[．.、]\s*(解答题|选择题|填空题)")
OPT_INLINE_RE = re.compile(
    r"(?:^|[\s\n（(])A\s*[．.、]\s*(?P<A>.+?)"
    r"[\s\n]+B\s*[．.、]\s*(?P<B>.+?)"
    r"[\s\n]+C\s*[．.、]\s*(?P<C>.+?)"
    r"[\s\n]+D\s*[．.、]\s*(?P<D>.+?)(?=(?:\n\s*!\[|\Z))",
    re.S,
)
RE_GUXUAN = re.compile(r"故选[:：]?\s*([A-D])\b")
RE_DAAN_LETTER = re.compile(r"(?:【答案】|答案为[:：]?|正确答案(?:是|为)?[:：]?|答案[:：])\s*([A-D])\b")
RE_NUMERIC_ANS = re.compile(
    r"(?:【答案】|故答案为[:：]?|答案为[:：]?)\s*\$?\s*([+-]?(?:\d+(?:\.\d+)?|\d+/\d+))\s*\$?\s*(?:[。．，,\n\r\s]|$)"
)


def sha16(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


def cjk_key(text: str, limit: int = 200) -> str:
    cleaned = re.sub(r"!\[[^\]]*\]\([^)]*\)|\$[^$]*\$", "", text or "")
    return "".join(wp2.CJK.findall(cleaned))[:limit]


@dataclass
class ExamProfile:
    batch_id: str
    wp: str
    title: str
    source_format: str            # "docx" | "pdf"
    layout_mode: str              # "tixing" | "numbered" | "two_part" | "anchored_pdf"
    extractor: str
    source_type: str
    figure_dir_prefix: str
    output_rel: str
    source_root: str = ""
    files: List[str] = field(default_factory=list)
    target_qnums: Optional[List[int]] = None
    pdf_options: Dict[str, Any] = field(default_factory=dict)
    dedup: Dict[str, Any] = field(default_factory=lambda: {"enabled": True, "near_dup_threshold": 0.90, "min_cjk_len": 12})
    defaults: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_yaml(cls, path: str) -> "ExamProfile":
        with open(path, "r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}
        required = ("batch_id", "wp", "title", "source_format", "layout_mode", "extractor", "source_type", "figure_dir_prefix", "output_rel")
        missing = [k for k in required if not raw.get(k)]
        if missing:
            raise ValueError(f"Profile {path} 缺少必填字段: {missing}")
        return cls(
            batch_id=str(raw["batch_id"]),
            wp=str(raw["wp"]),
            title=str(raw["title"]),
            source_format=str(raw["source_format"]).lower(),
            layout_mode=str(raw["layout_mode"]).lower(),
            extractor=str(raw["extractor"]),
            source_type=str(raw["source_type"]),
            figure_dir_prefix=str(raw["figure_dir_prefix"]).rstrip("/"),
            output_rel=str(raw["output_rel"]),
            source_root=str(raw.get("source_root") or ""),
            files=list(raw.get("files") or []),
            target_qnums=[int(x) for x in raw["target_qnums"]] if raw.get("target_qnums") else None,
            pdf_options=dict(raw.get("pdf_options") or {}),
            dedup=dict(raw.get("dedup") or {"enabled": True, "near_dup_threshold": 0.90, "min_cjk_len": 12}),
            defaults=dict(raw.get("defaults") or {}),
        )

    def resolve_input_files(self, override_files: Optional[List[str]] = None) -> List[str]:
        candidates = override_files if override_files else self.files
        base = os.path.join(WORKSPACE_ROOT, *re.split(r"[\\/]+", self.source_root)) if self.source_root else WORKSPACE_ROOT
        resolved: List[str] = []
        for entry in candidates:
            if os.path.isabs(entry):
                pattern = entry
            else:
                pattern = os.path.join(base, *re.split(r"[\\/]+", entry))
            matches = sorted(glob.glob(pattern))
            if matches:
                resolved.extend(matches)
            elif os.path.exists(pattern):
                resolved.append(pattern)
        return resolved


def _extract_structured_answer(prompt: str, solution: str, answer_raw: Optional[str], blanks: Optional[List[str]] = None):
    """统一从题干/解答/填空挖空中抽取 (options, answer_type, answer_final, gradable)。"""
    options = None
    answer_type = "unknown"
    answer_final = None
    gradable = False

    m_opt = OPT_INLINE_RE.search(mig.clean_text(prompt))
    if m_opt:
        opts = [{"key": k, "text": m_opt.group(k).strip()} for k in ("A", "B", "C", "D")]
        if all(o["text"] for o in opts):
            options = opts
            answer_type = "choice"
            m_sol = RE_GUXUAN.search(solution) or RE_DAAN_LETTER.search(solution)
            m_raw = RE_DAAN_LETTER.search(answer_raw or "") or (
                re.match(r"^\s*([A-D])\b", answer_raw or "") if answer_raw else None
            )
            c_sol = m_sol.group(1) if m_sol else None
            c_raw = m_raw.group(1) if m_raw else None
            if c_sol and c_raw and c_sol != c_raw:
                return None, "answer_conflict", None, False
            cand = c_sol or c_raw
            if cand in ("A", "B", "C", "D"):
                answer_final = cand
                gradable = True
            return options, answer_type, answer_final, gradable

    # 单空填空答案（DocRenderer 挖空）优先检查纯数值
    if blanks and len(blanks) == 1:
        bval = blanks[0].strip().strip("$").strip()
        if re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\d+/\d+)$", bval):
            return None, "numeric", bval, True
        if bval and len(bval) <= 30:
            return None, "fill", bval, False

    m_num = RE_NUMERIC_ANS.search(answer_raw or "") or RE_NUMERIC_ANS.search(solution)
    if m_num and not re.search(r"[（(]\s*2\s*[）)]|证明", mig.clean_text(prompt)):
        return None, "numeric", m_num.group(1).strip(), True

    return options, answer_type, answer_final, gradable


def _build_v3_record(
    *,
    qid: str,
    title: str,
    prompt: str,
    solution: str,
    answer_raw: Optional[str],
    options: Optional[List[Dict[str, str]]],
    answer_type: str,
    answer_final: Optional[str],
    gradable: bool,
    figures: List[str],
    solution_figures: List[str],
    profile: ExamProfile,
    source_file: str,
    source_name: str,
    mother_source: Optional[str],
    topic_number: Optional[str],
    topic_name: Optional[str],
    mother_index: Optional[int],
    sub_title: Optional[str],
    extra_legacy: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    defaults = profile.defaults or {}
    clean_p = prompt.strip()
    clean_s = solution.strip()
    legacy = {
        "added_by": profile.output_rel,
        "requires_content_sha16": sha16(clean_p + "\x00" + clean_s),
    }
    if extra_legacy:
        legacy.update(extra_legacy)

    return {
        "id": qid,
        "status": "usable",
        "issues": [],
        "title": title,
        "prompt": clean_p,
        "options": options,
        "answer_type": answer_type,
        "answer_final": answer_final,
        "answer_raw": (answer_raw or "").strip() or None,
        "gradable": bool(gradable and answer_final),
        "solution": clean_s,
        "figures": list(dict.fromkeys(figures)),
        "solution_figures": list(dict.fromkeys(solution_figures)),
        "needs_figure": False,
        "difficulty": defaults.get("difficulty", "standard"),
        "variation_type": defaults.get("variation_type", "procedural"),
        "hints": {"H0": "", "H1": "", "H2": "", "H3": "", "H4": ""},
        "labels": {
            "model_id": defaults.get("model_id", None),
            "skills": list(defaults.get("skills") or []),
            "label_source": defaults.get("label_source", "curated"),
        },
        "provenance": {
            "extractor": profile.extractor,
            "source_file": source_file,
            "source_name": source_name,
            "source_type": profile.source_type,
            "mother_source": mother_source,
            "topic_number": topic_number,
            "topic_name": topic_name,
            "chapter": defaults.get("chapter"),
            "page": None,
            "mother_index": mother_index,
            "sub_index": 1,
            "sub_title": sub_title,
            "exam_score": None,
            "exam_score_source": None,
        },
        "dedup": {
            "stem_hash": mig.stem_hash(clean_p),
            "group_size": 1,
            "canonical_id": None,
        },
        "verify": {"method": None, "result": None, "at": None, "note": None},
        "legacy": legacy,
        "decisions": [],
        "patches": [],
    }


class DocxExamAdapter:
    """统一 DOCX 解析适配器（复用增强版 wp2.DocRenderer，内置 WMF→PNG 自动转换）。"""

    def __init__(self, profile: ExamProfile):
        self.profile = profile

    def _check_wmf_decodable(self, rel: str, used_images: Dict[str, Any]) -> bool:
        if rel not in used_images:
            return True
        _, blob, ct = used_images[rel]
        if ct not in ("image/x-wmf", "image/x-emf"):
            return True
        conv = wmf_converter.convert_wmf_to_png(blob)
        return bool(conv.get("png_bytes"))

    def extract_file(self, path: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
        fname = os.path.basename(path)
        code = rj.file_code(path)
        fig_dir_rel = f"{self.profile.figure_dir_prefix}/{code}"
        rd = wp2.DocRenderer(path, fig_dir_rel, None)
        lines = rd.lines()

        items: List[Dict[str, Any]] = []
        manual: List[Dict[str, Any]] = []

        if self.profile.layout_mode == "two_part":
            items, manual = self._extract_two_part(fname, code, lines, rd.used_images)
        else:
            items, manual = self._extract_tixing_or_numbered(path, fname, code, lines, rd.used_images)

        # WMF 可解码性核验（借助 wmf_converter 后仅在所有后端均失败时才入 manual_review）
        kept = []
        for x in items:
            refs = set(re.findall(r"\]\((figures/[^)]+)\)", x["prompt"] + x["solution"]))
            bad = sorted(r for r in refs if not self._check_wmf_decodable(r, rd.used_images))
            if bad:
                manual.append(
                    {
                        "source_file": fname,
                        "id": x["id"],
                        "reason": "wmf_formula_undecodable",
                        "bad_images": bad[:3],
                    }
                )
            else:
                kept.append(x)
        return kept, manual, rd.used_images

    def _extract_tixing_or_numbered(self, path: str, fname: str, code: str, lines, used_images):
        items, manual = [], []
        secs = rj.sections(lines)
        if secs:
            spans = [(n, name, s, e) for n, name, s, e in secs]
        else:
            start_idx = next((k for k, (_, p) in enumerate(lines) if SOLVE_HEADER_RE.match(p)), 0)
            spans = [(1, os.path.splitext(fname)[0], start_idx, len(lines))]

        target_set = set(self.profile.target_qnums) if self.profile.target_qnums else None
        for sec_n, sec_name, s, e in spans:
            for k, end in rj.questions(lines, s, e):
                it, why = rj.build_item(path, code, sec_n, sec_name, self.profile.defaults.get("model_id"), lines, k, end)
                if it is None:
                    manual.append(
                        {
                            "source_file": fname,
                            "tixing": sec_n,
                            "paragraph": k,
                            "head": lines[k][1][:40],
                            "reason": why,
                        }
                    )
                    continue
                if target_set and it["provenance"].get("mother_index") not in target_set:
                    continue
                it["id"] = re.sub(r"[^A-Za-z0-9_]", "_", f"sliced_{self.profile.batch_id}_{it['id']}")
                it["provenance"]["extractor"] = self.profile.extractor
                it["provenance"]["source_type"] = self.profile.source_type
                it["provenance"].setdefault("exam_score", None)
                it["provenance"].setdefault("exam_score_source", None)
                it["dedup"]["stem_hash"] = mig.stem_hash(it["prompt"])
                it["legacy"]["added_by"] = self.profile.output_rel
                it["legacy"]["requires_content_sha16"] = sha16(it["prompt"] + "\x00" + it["solution"])
                items.append(it)
        return items, manual

    def _extract_two_part(self, fname: str, code: str, lines, used_images):
        items, manual = [], []
        blks = wp2.question_blocks(lines)
        target_set = set(self.profile.target_qnums) if self.profile.target_qnums else None
        by_qnum: Dict[int, List[Tuple[int, int]]] = {}
        for s, e in blks:
            m = wp2.Q_START.match(lines[s][1])
            if not m:
                continue
            qn = int(m.group(1))
            if target_set and qn not in target_set:
                continue
            by_qnum.setdefault(qn, []).append((s, e))

        for qn, span_list in sorted(by_qnum.items()):
            if len(span_list) >= 2:
                s1, e1 = span_list[0]
                s2, e2 = span_list[1]
                p_lines = [r for r, pl in lines[s1:e1] if r and not wp2.AD_LINE.search(pl)]
                s_lines = [r for r, pl in lines[s2:e2] if r and not wp2.AD_LINE.search(pl)]
                prompt_raw = "\n".join(p_lines).strip()
                sol_raw = "\n".join(s_lines).strip()
            else:
                s1, e1 = span_list[0]
                clean_rows = [(r, pl) for r, pl in lines[s1:e1] if r and not wp2.AD_LINE.search(pl)]
                split_at = next((idx for idx, (_, pl) in enumerate(clean_rows) if idx > 0 and SOL_SPLIT_RE.match(pl)), None)
                if split_at is None:
                    manual.append({"source_file": fname, "qnum": qn, "reason": "no_solution"})
                    continue
                prompt_raw = "\n".join(r for r, _ in clean_rows[:split_at]).strip()
                sol_raw = "\n".join(r for r, _ in clean_rows[split_at:]).strip()

            blanks = [b for b in wp2.BLANK_TOKEN.findall(prompt_raw)]
            prompt = wp2.BLANK_TOKEN.sub(wp2.BLANK_FILL, prompt_raw)
            prompt = re.sub(r"^\s*\d{1,3}\s*[．.、]\s*", "", prompt).strip()
            solution = wp2.BLANK_TOKEN.sub(r"\1", sol_raw).strip()

            if len(prompt) < 10 or len(solution) < 10:
                manual.append({"source_file": fname, "qnum": qn, "reason": "too_short"})
                continue

            ans_m = re.search(r"【答案】\s*([^\n]+)", solution)
            ans_raw = ans_m.group(1).strip() if ans_m else None
            options, answer_type, answer_final, gradable = _extract_structured_answer(prompt, solution, ans_raw, blanks)
            if answer_type == "answer_conflict":
                manual.append({"source_file": fname, "qnum": qn, "reason": "answer_conflict"})
                continue

            figs = re.findall(r"!\[题目[^\]]*\]\((figures/[^)]+)\)", prompt)
            qid = re.sub(r"[^A-Za-z0-9_]", "_", f"sliced_{self.profile.batch_id}_{code}_q{qn:02d}")
            rec = _build_v3_record(
                qid=qid,
                title=f"{os.path.splitext(fname)[0]} 第{qn}题",
                prompt=prompt,
                solution=solution,
                answer_raw=ans_raw,
                options=options,
                answer_type=answer_type,
                answer_final=answer_final,
                gradable=gradable,
                figures=figs,
                solution_figures=[],
                profile=self.profile,
                source_file=fname,
                source_name=f"{os.path.splitext(fname)[0]}第{qn}题",
                mother_source=os.path.splitext(fname)[0],
                topic_number=f"q{qn:02d}",
                topic_name=os.path.splitext(fname)[0],
                mother_index=qn,
                sub_title=f"第{qn}题",
            )
            items.append(rec)
        return items, manual


class PdfExamAdapter:
    """统一 PDF 详解卷解析适配器：支持多页跨页题干与多页跨页详解完整无截断裁剪。"""

    def __init__(self, profile: ExamProfile):
        self.profile = profile

    @staticmethod
    def _crop_region(doc, page_idx: int, y0: float, y1: float, out_abs: str, zoom: float = 2.0, margin_x: float = 24.0) -> bool:
        import fitz

        page = doc[page_idx]
        r = page.rect
        cy0 = max(0.0, y0 - 6.0)
        cy1 = min(r.height, y1 + 8.0)
        if cy1 - cy0 < 24.0:
            return False
        clip = fitz.Rect(margin_x, cy0, max(margin_x + 40.0, r.width - margin_x), cy1)
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, alpha=False)
        os.makedirs(os.path.dirname(out_abs), exist_ok=True)
        pix.save(out_abs)
        return True

    def extract_file(self, path: str, *, write_figs: bool = False, fig_base_abs: Optional[str] = None) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        import fitz

        fname = os.path.basename(path)
        code = sha16(fname)[:8]
        opts = self.profile.pdf_options or {}
        zoom = float(opts.get("zoom", 2.0))
        margin_x = float(opts.get("margin_x", 24.0))
        scan_last = int(opts.get("scan_last_pages", 0))
        target_set = set(self.profile.target_qnums) if self.profile.target_qnums else None
        out_root_abs = fig_base_abs or DATA

        doc = fitz.open(path)
        start_page = max(0, len(doc) - scan_last) if scan_last > 0 else 0
        q_line_re = re.compile(r"^\s*(\d{1,2})\s*[．.、](?!\d)")

        anchors = []
        seen_qn = set()
        for pi in range(start_page, len(doc)):
            page = doc[pi]
            if len(page.get_text().strip()) < 10:
                continue
            blocks = sorted(page.get_text("blocks"), key=lambda b: (round(b[1], 1), round(b[0], 1)))
            for b in blocks:
                txt = (b[4] or "").strip()
                if not txt:
                    continue
                m = q_line_re.match(txt.splitlines()[0].strip())
                if m and b[0] < page.rect.width * 0.45:
                    qn = int(m.group(1))
                    if qn not in seen_qn:
                        seen_qn.add(qn)
                        anchors.append((pi, b[1], qn))

        items, manual = [], []
        for idx, (pi, y0, qn) in enumerate(anchors):
            if target_set and qn not in target_set:
                continue
            if idx + 1 < len(anchors):
                next_pi, next_y0, _ = anchors[idx + 1]
            else:
                next_pi = len(doc) - 1
                next_y0 = doc[next_pi].rect.height - 20.0

            ans_pi, ans_y0 = None, None
            page_texts = []
            for p_i in range(pi, next_pi + 1):
                page = doc[p_i]
                blocks = sorted(page.get_text("blocks"), key=lambda b: (round(b[1], 1), round(b[0], 1)))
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
                    if ans_pi is None and SOL_SPLIT_RE.search(btxt):
                        ans_pi, ans_y0 = p_i, by0

            if ans_pi is None:
                manual.append({"source_file": fname, "qnum": qn, "reason": "no_solution"})
                continue

            stem_chunks = [t for p_i, by0, _, t in page_texts if (p_i < ans_pi) or (p_i == ans_pi and by0 < ans_y0)]
            sol_chunks = [t for p_i, by0, _, t in page_texts if (p_i > ans_pi) or (p_i == ans_pi and by0 >= ans_y0)]
            stem_raw = re.sub(r"^\s*\d{1,2}\s*[．.、]\s*", "", "\n".join(stem_chunks)).strip()
            sol_raw = "\n".join(sol_chunks).strip()
            if len(stem_raw) < 10 or len(sol_raw) < 15:
                manual.append({"source_file": fname, "qnum": qn, "reason": "too_short"})
                continue

            # 多页题干裁剪
            stem_figs = []
            for p_i in range(pi, ans_pi + 1):
                cy0 = y0 if p_i == pi else 24.0
                cy1 = ans_y0 if p_i == ans_pi else doc[p_i].rect.height - 24.0
                if cy1 - cy0 < 24.0:
                    continue
                suffix = "" if p_i == pi else f"_p{p_i - pi + 1}"
                rel = f"{self.profile.figure_dir_prefix}/{code}_q{qn:02d}_stem{suffix}.png"
                abs_p = os.path.join(out_root_abs, *rel.split("/"))
                if not write_figs or self._crop_region(doc, p_i, cy0, cy1, abs_p, zoom=zoom, margin_x=margin_x):
                    stem_figs.append(rel)

            # 多页详解完整裁剪（遍历 ans_pi..next_pi 每一页，彻底消除跨页截断）
            sol_figs = []
            for p_i in range(ans_pi, next_pi + 1):
                cy0 = ans_y0 if p_i == ans_pi else 24.0
                cy1 = next_y0 if p_i == next_pi else doc[p_i].rect.height - 24.0
                if cy1 - cy0 < 24.0:
                    continue
                suffix = "" if p_i == ans_pi else f"_p{p_i - ans_pi + 1}"
                rel = f"{self.profile.figure_dir_prefix}/{code}_q{qn:02d}_sol{suffix}.png"
                abs_p = os.path.join(out_root_abs, *rel.split("/"))
                if not write_figs or self._crop_region(doc, p_i, cy0, cy1, abs_p, zoom=zoom, margin_x=margin_x):
                    sol_figs.append(rel)

            stem_md = "\n".join(f"![原题高清切片]({f})" for f in stem_figs)
            sol_md = "\n".join(f"![详解高清切片]({f})" for f in sol_figs)
            prompt = (stem_md + "\n\n" if stem_md else "") + re.sub(r"\n{2,}", "\n", stem_raw)
            solution = (sol_md + "\n\n" if sol_md else "") + re.sub(r"\n{2,}", "\n", sol_raw)

            ans_m = re.search(r"【答案】\s*([^\n]+)", sol_raw)
            ans_raw = ans_m.group(1).strip() if ans_m else None
            options, answer_type, answer_final, gradable = _extract_structured_answer(stem_raw, sol_raw, ans_raw)
            if answer_type == "answer_conflict":
                manual.append({"source_file": fname, "qnum": qn, "reason": "answer_conflict"})
                continue

            qid = re.sub(r"[^A-Za-z0-9_]", "_", f"sliced_{self.profile.batch_id}_{code}_q{qn:02d}")
            rec = _build_v3_record(
                qid=qid,
                title=f"{os.path.splitext(fname)[0]} 第{qn}题",
                prompt=prompt,
                solution=solution,
                answer_raw=ans_raw,
                options=options,
                answer_type=answer_type,
                answer_final=answer_final,
                gradable=gradable,
                figures=stem_figs,
                solution_figures=sol_figs,
                profile=self.profile,
                source_file=fname,
                source_name=f"{os.path.splitext(fname)[0]}第{qn}题",
                mother_source=os.path.splitext(fname)[0],
                topic_number=f"q{qn:02d}",
                topic_name=os.path.splitext(fname)[0],
                mother_index=qn,
                sub_title=f"第{qn}题",
            )
            items.append(rec)
        doc.close()
        return items, manual


class QualityAndDedupGate:
    """统一质量拦截 + 跨库/批内去重门禁。"""

    def __init__(self, profile: ExamProfile, existing_items: Optional[List[Dict[str, Any]]] = None):
        self.profile = profile
        dedup_cfg = profile.dedup or {}
        self.enabled = bool(dedup_cfg.get("enabled", True))
        self.threshold = float(dedup_cfg.get("near_dup_threshold", 0.90))
        self.min_cjk_len = int(dedup_cfg.get("min_cjk_len", 12))

        if existing_items is None:
            existing_items, _ = mig.build_state()
        self.existing_ids = {x["id"] for x in existing_items}
        self.active_hashes = {x["dedup"]["stem_hash"] for x in existing_items if x["status"] != "retired"}
        self.active_cjk = [
            (cjk_key(x.get("prompt") or ""), x["id"])
            for x in existing_items
            if x["status"] != "retired" and len(cjk_key(x.get("prompt") or "")) >= self.min_cjk_len
        ]

    def filter(self, candidates: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        kept: List[Dict[str, Any]] = []
        rejected: List[Dict[str, Any]] = []
        seen_ids = set(self.existing_ids)
        seen_hashes = set(self.active_hashes)
        batch_cjk: List[Tuple[str, str]] = []

        for it in candidates:
            qid = it["id"]
            p_clean = mig.clean_text(it["prompt"])
            p_no_latex = mig.INLINE_LATEX.sub(" ", p_clean)
            full_text = p_no_latex + "\n" + (it.get("solution") or "")

            if mig.AD_WATERMARK.search(full_text):
                rejected.append({"id": qid, "reason": "ad_watermark"})
                continue
            if mig.GARBAGE.search(full_text):
                rejected.append({"id": qid, "reason": "ocr_garbage_suspect"})
                continue
            if mig.SOLUTION_IN_PROMPT.search(p_clean):
                rejected.append({"id": qid, "reason": "solution_in_prompt"})
                continue
            if "如图" in it["prompt"] and not it.get("figures") and "![" not in it["prompt"]:
                rejected.append({"id": qid, "reason": "needs_figure"})
                continue

            if self.enabled:
                if qid in seen_ids:
                    rejected.append({"id": qid, "reason": "duplicate_id"})
                    continue
                sh = it["dedup"]["stem_hash"]
                if sh in seen_hashes:
                    rejected.append({"id": qid, "reason": "duplicate_stem_hash"})
                    continue
                ck = cjk_key(it["prompt"])
                if len(ck) >= self.min_cjk_len:
                    hit = None
                    for kb, xid in self.active_cjk + batch_cjk:
                        if abs(len(kb) - len(ck)) > 0.6 * len(ck):
                            continue
                        sm = difflib.SequenceMatcher(None, ck, kb, autojunk=False)
                        if sm.quick_ratio() >= self.threshold and sm.ratio() >= self.threshold:
                            hit = (xid, round(sm.ratio(), 3))
                            break
                    if hit:
                        is_in_batch = any(xid == hit[0] for _, xid in batch_cjk)
                        rejected.append(
                            {
                                "id": qid,
                                "reason": "near_duplicate_in_batch" if is_in_batch else "near_duplicate_existing",
                                "existing_id": hit[0],
                                "similarity": hit[1],
                            }
                        )
                        continue
                    batch_cjk.append((ck, qid))
                seen_ids.add(qid)
                seen_hashes.add(sh)

            kept.append(it)

        return kept, rejected


class ReplayBundleEmitter:
    """将清洗后的条目原子写出为 migrate_slices_v3.py 可直接重放的 slice_additions JSON。"""

    def __init__(self, profile: ExamProfile):
        self.profile = profile

    def build_bundle(self, items: List[Dict[str, Any]], manual: List[Dict[str, Any]], sources_sha: Dict[str, str]) -> Dict[str, Any]:
        return {
            "wp": self.profile.wp,
            "title": self.profile.title,
            "generated_by": "scripts/unified_exam_ingestor.py",
            "profile_batch_id": self.profile.batch_id,
            "sources": sources_sha,
            "summary": {
                "items": len(items),
                "gradable": sum(1 for x in items if x.get("gradable")),
                "manual_review": len(manual),
                "manual_by_reason": dict(Counter(m.get("reason", "unknown") for m in manual)),
            },
            "manual_review": manual,
            "items": items,
        }

    def emit(self, bundle: Dict[str, Any], out_path: Optional[str] = None) -> str:
        target = out_path or os.path.join(ROOT, *self.profile.output_rel.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        tmp = target + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(bundle, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        os.replace(tmp, target)
        return target


class UnifiedExamIngestor:
    """五段式统一解析卷接入总控。"""

    def __init__(self, profile: ExamProfile, existing_items: Optional[List[Dict[str, Any]]] = None):
        self.profile = profile
        self.existing_items = existing_items

    def run(self, *, write: bool = False, override_files: Optional[List[str]] = None, out_path: Optional[str] = None) -> Dict[str, Any]:
        files = self.profile.resolve_input_files(override_files)
        if not files:
            raise SystemExit(f"[UnifiedExamIngestor] 未定位到任何输入文件（profile={self.profile.batch_id}）")

        candidates: List[Dict[str, Any]] = []
        manual: List[Dict[str, Any]] = []
        used_images: Dict[str, Any] = {}
        sources_sha: Dict[str, str] = {}

        for fpath in files:
            with open(fpath, "rb") as fh:
                sources_sha[os.path.basename(fpath)] = hashlib.sha256(fh.read()).hexdigest()
            if self.profile.source_format == "docx":
                adapter = DocxExamAdapter(self.profile)
                its, mans, imgs = adapter.extract_file(fpath)
                candidates.extend(its)
                manual.extend(mans)
                used_images.update(imgs)
            elif self.profile.source_format == "pdf":
                adapter = PdfExamAdapter(self.profile)
                its, mans = adapter.extract_file(fpath, write_figs=write)
                candidates.extend(its)
                manual.extend(mans)
            else:
                raise ValueError(f"不支持的 source_format: {self.profile.source_format}")

        gate = QualityAndDedupGate(self.profile, existing_items=self.existing_items)
        kept, gate_rejected = gate.filter(candidates)
        manual.extend(gate_rejected)

        emitter = ReplayBundleEmitter(self.profile)
        bundle = emitter.build_bundle(kept, manual, sources_sha)

        written_path = None
        if write:
            if self.profile.source_format == "docx" and used_images:
                need = {
                    f
                    for x in kept
                    for f in re.findall(r"\]\((figures/[^)]+)\)", x["prompt"] + x["solution"])
                }
                if need:
                    wp2.export_images(need, used_images)
            written_path = emitter.emit(bundle, out_path=out_path)

        return {
            "files": files,
            "candidates": len(candidates),
            "kept": len(kept),
            "manual_review": len(manual),
            "bundle": bundle,
            "written_path": written_path,
        }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="配置驱动统一解析卷接入引擎 (UnifiedExamIngestor)")
    ap.add_argument("--profile", required=True, help="YAML 配置文件路径")
    ap.add_argument("--input", nargs="*", help="可选：覆盖配置中的输入文件列表")
    ap.add_argument("--out", help="可选：覆盖输出 JSON 路径")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="试跑并统计，不写盘")
    g.add_argument("--write", action="store_true", help="导出配图并写出 slice_additions 补丁包")
    args = ap.parse_args(argv)

    profile = ExamProfile.from_yaml(args.profile)
    ingestor = UnifiedExamIngestor(profile)
    res = ingestor.run(write=args.write, override_files=args.input, out_path=args.out)

    s = res["bundle"]["summary"]
    print(
        f"[UnifiedExamIngestor:{profile.batch_id}] 源文件 {len(res['files'])} 个 | "
        f"候选 {res['candidates']} | 通过 {res['kept']}（可判分 {s['gradable']}）| "
        f"转人工 {res['manual_review']} {s['manual_by_reason']}"
    )
    if res["written_path"]:
        print(f"[写入] {res['written_path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
