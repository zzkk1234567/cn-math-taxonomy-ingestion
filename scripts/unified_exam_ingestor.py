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

SOL_SPLIT_RE = re.compile(r"^\s*(【\s*(?:答案|解析|详解|分析|解答|试题解析)\s*】|解[:：]|证明[:：])")
LECTURE_SECTION_STOP_RE = re.compile(
    r"^\s*(?:"
    r"知识点睛|思维导图|课程总结|课后总结|出门测|课前测|巩固练习|知识梳理|方法总结|课堂小结"
    r"|考点检测[一二三四五六七八九十\d]*|考点定位|考点点拨|例题精讲|错题原题"
    r"|题型\s*[一二三四五六七八九十\d]+|模块\s*[一二三四五六七八九十\d]+"
    r"|例\s*\d+\s*[:：]|(?:选择题|填空题|解答题)\s*[（(]"
    r"|[一二三四五六七八九十]+、"
    r")"
)
SOLVE_HEADER_RE = re.compile(r"^[一二三四五]\s*[．.、]\s*(解答题|选择题|填空题)")
OPT_INLINE_RE = re.compile(
    r"(?:^|[\s\n（(])A\s*[．.、]\s*(?P<A>.+?)"
    r"[\s\n]+B\s*[．.、]\s*(?P<B>.+?)"
    r"[\s\n]+C\s*[．.、]\s*(?P<C>.+?)"
    r"[\s\n]+D\s*[．.、]\s*(?P<D>.+?)(?=(?:\n\s*!\[|\Z))",
    re.S,
)
RE_GUXUAN = re.compile(r"故选[:：]?\s*([A-D])(?![A-Za-z])")
RE_DAAN_LETTER = re.compile(
    r"(?:【\s*答案\s*】|答案为[:：]?|正确答案(?:是|为)?[:：]?|答案[:：])\s*([A-D])(?![A-Za-z])"
)
RE_NUMERIC_ANS = re.compile(
    r"(?:【\s*答案\s*】|故答案为[:：]?|答案为[:：]?)\s*\$?\s*([+-]?(?:\d+(?:\.\d+)?|\d+/\d+))\s*\$?\s*(?:[。．，,\n\r\s]|$)"
)
CTRL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\u200b\ufeff]")
HEADER_FOOTER_RE = re.compile(r"^(?:第\s*\d+\s*页\s*/?\s*共\s*\d+\s*页|第\s*\d+\s*页|\d{1,3})$")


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
    source_aliases: Dict[str, str] = field(default_factory=dict)

    def resolve_display_name(self, fname: str) -> str:
        if fname in self.source_aliases:
            return self.source_aliases[fname]
        import fnmatch
        for pat, alias in self.source_aliases.items():
            if any(ch in pat for ch in "*?[") and fnmatch.fnmatch(fname, pat):
                return alias
        return fname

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
            source_aliases={str(k): str(v) for k, v in (raw.get("source_aliases") or {}).items()},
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


def _extract_structured_answer(
    prompt: str,
    solution: str,
    answer_raw: Optional[str],
    blanks: Optional[List[str]] = None,
    has_visual_stem: bool = False,
):
    """统一从题干/解答/填空挖空中抽取 (options, answer_type, answer_final, gradable)。"""
    options = None
    answer_type = "unknown"
    answer_final = None
    gradable = False

    p_clean = mig.clean_text(prompt)
    m_opt = OPT_INLINE_RE.search(p_clean)
    if m_opt:
        opts = [{"key": k, "text": m_opt.group(k).strip()} for k in ("A", "B", "C", "D")]
        if all(o["text"] for o in opts):
            options = opts
            answer_type = "choice"
            m_sol = RE_GUXUAN.search(solution) or RE_DAAN_LETTER.search(solution)
            m_raw = RE_DAAN_LETTER.search(answer_raw or "") or (
                re.match(r"^\s*([A-D])(?![A-Za-z])", answer_raw or "") if answer_raw else None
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

    # PDF 矢量公式选择题兜底：题干含高清截图且含 A/B/C/D 选项标记但选项文本在文字层为空
    if has_visual_stem and all(re.search(rf"(?:^|[\s\n（(]){k}\s*[．.、]", p_clean) for k in ("A", "B", "C", "D")):
        m_sol = RE_GUXUAN.search(solution) or RE_DAAN_LETTER.search(solution)
        m_raw = RE_DAAN_LETTER.search(answer_raw or "") or (
            re.match(r"^\s*([A-D])(?![A-Za-z])", answer_raw or "") if answer_raw else None
        )
        c_sol = m_sol.group(1) if m_sol else None
        c_raw = m_raw.group(1) if m_raw else None
        if c_sol and c_raw and c_sol != c_raw:
            return None, "answer_conflict", None, False
        cand = c_sol or c_raw
        if cand in ("A", "B", "C", "D"):
            opts = [{"key": k, "text": f"见原题图选项 {k}"} for k in ("A", "B", "C", "D")]
            return opts, "choice", cand, True

    # 单空填空答案（DocRenderer 挖空）优先检查纯数值
    if blanks and len(blanks) == 1:
        bval = blanks[0].strip().strip("$").strip()
        if re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\d+/\d+)$", bval):
            return None, "numeric", bval, True
        if bval and len(bval) <= 30:
            return None, "fill", bval, False

    if not re.search(r"[（(]\s*2\s*[）)]|证明", p_clean):
        if answer_raw and re.match(r"^\s*\$?\s*([+-]?(?:\d+(?:\.\d+)?|\d+/\d+))\s*\$?\s*$", answer_raw):
            val = re.match(r"^\s*\$?\s*([+-]?(?:\d+(?:\.\d+)?|\d+/\d+))\s*\$?\s*$", answer_raw).group(1)
            return None, "numeric", val, True
        m_num = RE_NUMERIC_ANS.search(answer_raw or "") or RE_NUMERIC_ANS.search(solution)
        if m_num:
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
    page: Optional[int] = None,
    crop_bounds: Optional[List[Dict[str, Any]]] = None,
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
            "page": page,
            "mother_index": mother_index,
            "sub_index": 1,
            "sub_title": sub_title,
            "exam_score": None,
            "exam_score_source": None,
            **({"crop_bounds": crop_bounds} if crop_bounds else {}),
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
    """统一 PDF 详解卷解析适配器：支持多页跨页题干与详解无截断裁剪、多节题号重置及两段式卷面。"""

    def __init__(self, profile: ExamProfile):
        self.profile = profile

    @staticmethod
    def _clean_pdf_text(text: str) -> str:
        return CTRL_CHAR_RE.sub("", text or "").strip()

    @staticmethod
    def _is_header_footer(b, page_h: float, txt: str) -> bool:
        if (b[1] < 28.0 or b[3] > page_h - 28.0) and HEADER_FOOTER_RE.match(txt.strip()):
            return True
        if re.match(r"^第\s*\d+\s*页\s*/?\s*共\s*\d+\s*页$", txt.strip()):
            return True
        return False

    @staticmethod
    def _extract_ans_raw(sol_raw: str) -> Optional[str]:
        m = re.search(r"【\s*答案\s*】\s*([^\n]+)", sol_raw)
        if m and m.group(1).strip():
            return m.group(1).strip()
        m2 = re.search(r"【\s*答案\s*】\s*\n+\s*([^\n]+)", sol_raw)
        if m2:
            cand = m2.group(1).strip()
            if cand and not cand.startswith("【"):
                return cand
        return None

    @staticmethod
    def _is_empty_solution(
        sol_raw: str,
        *,
        allow_visual_short: bool = False,
        has_sol_figs: bool = False,
    ) -> bool:
        if re.search(r"【\s*解析\s*】\s*无解析", sol_raw):
            return True
        if allow_visual_short and has_sol_figs and re.search(
            r"【\s*(?:答案|解析|详解|解答|分析|试题解析)\s*】", sol_raw
        ):
            return False
        stripped = re.sub(r"【\s*[^】]{1,8}\s*】|\s+", "", sol_raw)
        return len(stripped) < 12

    @staticmethod
    def _crop_region(
        doc,
        page_idx: int,
        y0: float,
        y1: float,
        out_abs: str,
        zoom: float = 2.0,
        margin_x: float = 24.0,
        pad_top: float = 6.0,
        pad_bottom: float = 8.0,
    ) -> bool:
        import fitz

        page = doc[page_idx]
        r = page.rect
        cy0 = max(0.0, y0 - pad_top)
        cy1 = min(r.height, y1 + pad_bottom)
        if cy1 - cy0 < 24.0:
            return False
        clip = fitz.Rect(margin_x, cy0, max(margin_x + 40.0, r.width - margin_x), cy1)
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, alpha=False)
        os.makedirs(os.path.dirname(out_abs), exist_ok=True)
        pix.save(out_abs)
        return True

    def _build_pdf_item(
        self,
        *,
        display_name: str,
        code: str,
        qn: int,
        seq_idx: Optional[int],
        stem_raw: str,
        sol_raw: str,
        stem_figs: List[str],
        sol_figs: List[str],
        crop_jobs: List[Tuple],
        collect_crops: bool,
        page: Optional[int] = None,
        crop_bounds: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        base_title = os.path.splitext(display_name)[0]
        allow_visual_short = bool((self.profile.pdf_options or {}).get("allow_visual_short_solution", False))
        if self._is_empty_solution(
            sol_raw,
            allow_visual_short=allow_visual_short,
            has_sol_figs=bool(sol_figs),
        ):
            return None, {"source_file": display_name, "qnum": qn, "reason": "empty_solution"}
        min_sol_len = 4 if (allow_visual_short and bool(sol_figs)) else 12
        if len(stem_raw) < 8 or len(sol_raw) < min_sol_len:
            return None, {"source_file": display_name, "qnum": qn, "reason": "too_short"}

        stem_md = "\n".join(f"![原题高清切片]({f})" for f in stem_figs)
        sol_md = "\n".join(f"![详解高清切片]({f})" for f in sol_figs)
        prompt = (stem_md + "\n\n" if stem_md else "") + re.sub(r"\n{2,}", "\n", stem_raw)
        solution = (sol_md + "\n\n" if sol_md else "") + re.sub(r"\n{2,}", "\n", sol_raw)

        ans_raw = self._extract_ans_raw(sol_raw)
        options, answer_type, answer_final, gradable = _extract_structured_answer(
            stem_raw, sol_raw, ans_raw, has_visual_stem=bool(stem_figs)
        )
        if answer_type == "answer_conflict":
            return None, {"source_file": display_name, "qnum": qn, "reason": "answer_conflict"}

        if seq_idx is not None:
            tag = f"s{seq_idx:03d}"
            sub_title = f"第{seq_idx}题（原编号{qn}）"
            m_idx = seq_idx
        else:
            tag = f"q{qn:02d}"
            sub_title = f"第{qn}题"
            m_idx = qn

        qid = re.sub(r"[^A-Za-z0-9_]", "_", f"sliced_{self.profile.batch_id}_{code}_{tag}")
        rec = _build_v3_record(
            qid=qid,
            title=f"{base_title} {sub_title}",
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
            source_file=display_name,
            source_name=f"{base_title}{sub_title}",
            mother_source=base_title,
            topic_number=tag,
            topic_name=base_title,
            mother_index=m_idx,
            sub_title=sub_title,
            page=page,
            crop_bounds=crop_bounds,
        )
        if collect_crops:
            rec["_crop_jobs"] = crop_jobs
        return rec, None

    def _extract_two_part_file(
        self,
        doc,
        path: str,
        display_name: str,
        code: str,
        *,
        write_figs: bool,
        collect_crops: bool,
        out_root_abs: str,
        zoom: float,
        margin_x: float,
        target_set: Optional[set],
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        q_line_re = re.compile(r"^\s*(\d{1,2})\s*[．.、](?!\d)")
        split_page = None
        for pi in range(1, len(doc)):
            txt = doc[pi].get_text("text") or ""
            if re.search(r"(?m)^\s*参考答案", txt):
                split_page = pi
                break
        if split_page is None:
            return [], [{"source_file": display_name, "qnum": 0, "reason": "no_two_part_split"}]

        # 1. 前半部分 [0, split_page)：提取题干锚点
        stem_anchors = []
        seen_stem = set()
        for pi in range(0, split_page):
            page = doc[pi]
            blocks = sorted(page.get_text("blocks"), key=lambda b: (round(b[1], 1), round(b[0], 1)))
            for b in blocks:
                txt = self._clean_pdf_text(b[4])
                if not txt or self._is_header_footer(b, page.rect.height, txt):
                    continue
                m = q_line_re.match(txt.splitlines()[0].strip())
                if m and b[0] < page.rect.width * 0.25:
                    qn = int(m.group(1))
                    if 1 <= qn <= 35 and qn not in seen_stem:
                        if not stem_anchors or qn > stem_anchors[-1][2]:
                            seen_stem.add(qn)
                            stem_anchors.append((pi, b[1], qn))

        stem_map = {}
        for idx, (pi, y0, qn) in enumerate(stem_anchors):
            if idx + 1 < len(stem_anchors):
                next_pi, next_y0, _ = stem_anchors[idx + 1]
            else:
                next_pi = split_page - 1
                next_y0 = doc[next_pi].rect.height - 28.0
            chunks = []
            for p_i in range(pi, next_pi + 1):
                page = doc[p_i]
                blocks = sorted(page.get_text("blocks"), key=lambda b: (round(b[1], 1), round(b[0], 1)))
                for b in blocks:
                    if p_i == pi and b[1] < y0 - 4.0:
                        continue
                    if p_i == next_pi and b[1] >= next_y0 - 4.0:
                        break
                    txt = self._clean_pdf_text(b[4])
                    if txt and not self._is_header_footer(b, page.rect.height, txt):
                        chunks.append(txt)
            stem_raw = re.sub(r"^\s*\d{1,2}\s*[．.、]\s*", "", "\n".join(chunks)).strip()
            stem_map[qn] = (pi, y0, next_pi, next_y0, stem_raw)

        # 2. 后半部分 [split_page, len(doc))：跳过汇总表格，提取逐题详解锚点
        sol_anchors = []
        seen_sol = set()
        for pi in range(split_page, len(doc)):
            page = doc[pi]
            blocks = sorted(page.get_text("blocks"), key=lambda b: (round(b[1], 1), round(b[0], 1)))
            for b in blocks:
                txt = self._clean_pdf_text(b[4])
                if not txt or self._is_header_footer(b, page.rect.height, txt):
                    continue
                first = txt.splitlines()[0].strip()
                m = q_line_re.match(first)
                if m and b[0] < page.rect.width * 0.22:
                    qn = int(m.group(1))
                    if qn in stem_map and qn not in seen_sol:
                        if not sol_anchors or qn > sol_anchors[-1][2]:
                            seen_sol.add(qn)
                            sol_anchors.append((pi, b[1], qn))

        sol_map = {}
        for idx, (pi, y0, qn) in enumerate(sol_anchors):
            if idx + 1 < len(sol_anchors):
                next_pi, next_y0, _ = sol_anchors[idx + 1]
            else:
                next_pi = len(doc) - 1
                next_y0 = doc[next_pi].rect.height - 28.0
            chunks = []
            for p_i in range(pi, next_pi + 1):
                page = doc[p_i]
                blocks = sorted(page.get_text("blocks"), key=lambda b: (round(b[1], 1), round(b[0], 1)))
                for b in blocks:
                    if p_i == pi and b[1] < y0 - 4.0:
                        continue
                    if p_i == next_pi and b[1] >= next_y0 - 4.0:
                        break
                    txt = self._clean_pdf_text(b[4])
                    if txt and not self._is_header_footer(b, page.rect.height, txt):
                        chunks.append(txt)
            sol_raw = "\n".join(chunks).strip()
            # 对两段式首行形如 "5．C" 补充标准【答案】标记便于结构化抽取
            m_head_ans = re.match(r"^\s*\d{1,2}\s*[．.、]\s*([A-D]|[+-]?(?:\d+(?:\.\d+)?|\d+/\d+))\b", sol_raw)
            if m_head_ans and not re.search(r"【\s*答案\s*】", sol_raw):
                sol_raw = f"【答案】{m_head_ans.group(1)}\n" + sol_raw
            sol_map[qn] = (pi, y0, next_pi, next_y0, sol_raw)

        items, manual = [], []
        for qn in sorted(stem_map):
            if target_set and qn not in target_set:
                continue
            if qn not in sol_map:
                manual.append({"source_file": display_name, "qnum": qn, "reason": "no_solution"})
                continue
            sp_i, sy0, s_npi, s_ny0, stem_raw = stem_map[qn]
            ap_i, ay0, a_npi, a_ny0, sol_raw = sol_map[qn]

            stem_figs, sol_figs, crop_jobs, crop_bounds = [], [], [], []
            for p_i in range(sp_i, s_npi + 1):
                cy0 = sy0 if p_i == sp_i else 28.0
                is_last_stem = (p_i == s_npi)
                cy1 = max(cy0 + 24.0, s_ny0 - 2.0) if is_last_stem else doc[p_i].rect.height - 28.0
                pb = 0.0 if is_last_stem else 8.0
                if cy1 - cy0 < 24.0:
                    continue
                suffix = "" if p_i == sp_i else f"_p{p_i - sp_i + 1}"
                rel = f"{self.profile.figure_dir_prefix}/{code}_q{qn:02d}_stem{suffix}.png"
                abs_p = os.path.join(out_root_abs, *rel.split("/"))
                if write_figs:
                    if self._crop_region(doc, p_i, cy0, cy1, abs_p, zoom=zoom, margin_x=margin_x, pad_bottom=pb):
                        stem_figs.append(rel)
                        crop_bounds.append({"file": rel, "role": "stem", "page": p_i + 1, "y0": round(cy0, 1), "y1": round(cy1, 1)})
                else:
                    stem_figs.append(rel)
                    crop_bounds.append({"file": rel, "role": "stem", "page": p_i + 1, "y0": round(cy0, 1), "y1": round(cy1, 1)})
                    if collect_crops:
                        crop_jobs.append((path, p_i, cy0, cy1, abs_p, zoom, margin_x, 6.0, pb))

            for p_i in range(ap_i, a_npi + 1):
                cy0 = ay0 if p_i == ap_i else 28.0
                is_last_sol = (p_i == a_npi)
                cy1 = a_ny0 if is_last_sol else doc[p_i].rect.height - 28.0
                pb = 0.0 if is_last_sol else 8.0
                if cy1 - cy0 < 24.0:
                    continue
                suffix = "" if p_i == ap_i else f"_p{p_i - ap_i + 1}"
                rel = f"{self.profile.figure_dir_prefix}/{code}_q{qn:02d}_sol{suffix}.png"
                abs_p = os.path.join(out_root_abs, *rel.split("/"))
                if write_figs:
                    if self._crop_region(doc, p_i, cy0, cy1, abs_p, zoom=zoom, margin_x=margin_x, pad_bottom=pb):
                        sol_figs.append(rel)
                        crop_bounds.append({"file": rel, "role": "solution", "page": p_i + 1, "y0": round(cy0, 1), "y1": round(cy1, 1)})
                else:
                    sol_figs.append(rel)
                    crop_bounds.append({"file": rel, "role": "solution", "page": p_i + 1, "y0": round(cy0, 1), "y1": round(cy1, 1)})
                    if collect_crops:
                        crop_jobs.append((path, p_i, cy0, cy1, abs_p, zoom, margin_x, 6.0, pb))

            rec, man = self._build_pdf_item(
                display_name=display_name,
                code=code,
                qn=qn,
                seq_idx=None,
                stem_raw=stem_raw,
                sol_raw=sol_raw,
                stem_figs=stem_figs,
                sol_figs=sol_figs,
                crop_jobs=crop_jobs,
                collect_crops=collect_crops,
                page=sp_i + 1,
                crop_bounds=crop_bounds,
            )
            if rec:
                items.append(rec)
            elif man:
                manual.append(man)
        return items, manual

    def extract_file(
        self,
        path: str,
        *,
        write_figs: bool = False,
        fig_base_abs: Optional[str] = None,
        collect_crops: bool = False,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        import fitz

        fname = os.path.basename(path)
        display_name = self.profile.resolve_display_name(fname)
        code = sha16(display_name)[:8]
        opts = self.profile.pdf_options or {}
        zoom = float(opts.get("zoom", 2.0))
        margin_x = float(opts.get("margin_x", 24.0))
        scan_last = int(opts.get("scan_last_pages", 0))
        allow_reset = bool(opts.get("allow_reset_qnums", False))
        max_qnum = int(opts.get("max_qnum", 35))
        stop_section_headers = bool(opts.get("stop_section_headers", False))
        allow_visual_short = bool(opts.get("allow_visual_short_solution", False))
        target_set = set(self.profile.target_qnums) if self.profile.target_qnums else None
        out_root_abs = fig_base_abs or DATA

        doc = fitz.open(path)
        if self.profile.layout_mode == "two_part_pdf":
            items, manual = self._extract_two_part_file(
                doc,
                path,
                display_name,
                code,
                write_figs=write_figs,
                collect_crops=collect_crops,
                out_root_abs=out_root_abs,
                zoom=zoom,
                margin_x=margin_x,
                target_set=target_set,
            )
            doc.close()
            return items, manual

        start_page = max(0, len(doc) - scan_last) if scan_last > 0 else 0
        q_line_re = re.compile(r"^\s*(\d{1,3})\s*[．.、](?!\d)")
        x_limit_ratio = 0.22 if allow_reset else 0.45

        anchors = []
        seen_qn = set()
        seen_sol_since_last = True
        for pi in range(start_page, len(doc)):
            page = doc[pi]
            if len(page.get_text().strip()) < 10:
                continue
            blocks = sorted(page.get_text("blocks"), key=lambda b: (round(b[1], 1), round(b[0], 1)))
            for b in blocks:
                txt = self._clean_pdf_text(b[4])
                if not txt or self._is_header_footer(b, page.rect.height, txt):
                    continue
                if SOL_SPLIT_RE.search(txt):
                    seen_sol_since_last = True
                m = q_line_re.match(txt.splitlines()[0].strip())
                if m and b[0] < page.rect.width * x_limit_ratio:
                    qn = int(m.group(1))
                    if not (1 <= qn <= max_qnum):
                        continue
                    if allow_reset:
                        if seen_sol_since_last:
                            anchors.append((pi, max(24.0, b[1] - 4.0), qn))
                            seen_sol_since_last = False
                    else:
                        if qn not in seen_qn:
                            seen_qn.add(qn)
                            anchors.append((pi, max(24.0, b[1] - 4.0), qn))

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
            sol_end_pi, sol_end_y0 = next_pi, next_y0
            page_texts = []
            stopped_by_section = False
            for p_i in range(pi, next_pi + 1):
                if stopped_by_section:
                    break
                page = doc[p_i]
                blocks = sorted(page.get_text("blocks"), key=lambda b: (round(b[1], 1), round(b[0], 1)))
                for b in blocks:
                    by0 = b[1]
                    if p_i == pi and by0 < y0 - 4.0:
                        continue
                    if p_i == next_pi and by0 >= next_y0 - 4.0:
                        break
                    btxt = self._clean_pdf_text(b[4])
                    if not btxt or self._is_header_footer(b, page.rect.height, btxt):
                        continue
                    if ans_pi is None and SOL_SPLIT_RE.search(btxt):
                        ans_pi, ans_y0 = p_i, by0
                    elif (
                        stop_section_headers
                        and ans_pi is not None
                        and ((p_i > ans_pi) or (p_i == ans_pi and by0 > ans_y0 + 8.0))
                        and b[0] < page.rect.width * 0.60
                        and len(btxt.splitlines()[0].strip()) <= 40
                        and LECTURE_SECTION_STOP_RE.match(btxt.splitlines()[0].strip())
                    ):
                        sol_end_pi, sol_end_y0 = p_i, max(24.0, by0 - 4.0)
                        stopped_by_section = True
                        break
                    page_texts.append((p_i, by0, b[3], btxt))

            if ans_pi is None:
                manual.append({"source_file": display_name, "qnum": qn, "reason": "no_solution"})
                continue

            stem_chunks = [
                t for p_i, by0, _, t in page_texts
                if ((p_i < ans_pi) or (p_i == ans_pi and by0 < ans_y0)) and not SOL_SPLIT_RE.search(t)
            ]
            sol_chunks = [t for p_i, by0, _, t in page_texts if (p_i > ans_pi) or (p_i == ans_pi and by0 >= ans_y0)]
            stem_raw = re.sub(r"^\s*\d{1,3}\s*[．.、]\s*", "", "\n".join(stem_chunks)).strip()
            sol_raw = "\n".join(sol_chunks).strip()
            min_sol_len = 4 if allow_visual_short else 12
            if len(stem_raw) < 8 or len(sol_raw) < min_sol_len:
                manual.append({"source_file": display_name, "qnum": qn, "reason": "too_short"})
                continue

            seq_idx = (idx + 1) if allow_reset else None
            tag = f"s{seq_idx:03d}" if seq_idx is not None else f"q{qn:02d}"

            # 多页题干裁剪（末页严格止于【答案】锚点上方 -2.0pt 且 pad_bottom=0，杜绝底边渗漏答案）
            stem_figs, crop_jobs, crop_bounds = [], [], []
            for p_i in range(pi, ans_pi + 1):
                cy0 = y0 if p_i == pi else 24.0
                is_last_stem = (p_i == ans_pi)
                cy1 = max(cy0 + 24.0, ans_y0 - 2.0) if is_last_stem else doc[p_i].rect.height - 24.0
                pb = 0.0 if is_last_stem else 8.0
                if cy1 - cy0 < 24.0:
                    continue
                suffix = "" if p_i == pi else f"_p{p_i - pi + 1}"
                rel = f"{self.profile.figure_dir_prefix}/{code}_{tag}_stem{suffix}.png"
                abs_p = os.path.join(out_root_abs, *rel.split("/"))
                if write_figs:
                    if self._crop_region(doc, p_i, cy0, cy1, abs_p, zoom=zoom, margin_x=margin_x, pad_bottom=pb):
                        stem_figs.append(rel)
                        crop_bounds.append({"file": rel, "role": "stem", "page": p_i + 1, "y0": round(cy0, 1), "y1": round(cy1, 1)})
                else:
                    stem_figs.append(rel)
                    crop_bounds.append({"file": rel, "role": "stem", "page": p_i + 1, "y0": round(cy0, 1), "y1": round(cy1, 1)})
                    if collect_crops:
                        crop_jobs.append((path, p_i, cy0, cy1, abs_p, zoom, margin_x, 6.0, pb))

            # 多页详解完整裁剪（遍历 ans_pi..sol_end_pi 每一页，彻底消除跨页截断并尊重讲义板块停止边界）
            sol_figs = []
            for p_i in range(ans_pi, sol_end_pi + 1):
                cy0 = ans_y0 if p_i == ans_pi else 24.0
                is_last_sol = (p_i == sol_end_pi)
                cy1 = sol_end_y0 if is_last_sol else doc[p_i].rect.height - 24.0
                pb = 0.0 if is_last_sol else 8.0
                if cy1 - cy0 < 24.0:
                    continue
                suffix = "" if p_i == ans_pi else f"_p{p_i - ans_pi + 1}"
                rel = f"{self.profile.figure_dir_prefix}/{code}_{tag}_sol{suffix}.png"
                abs_p = os.path.join(out_root_abs, *rel.split("/"))
                if write_figs:
                    if self._crop_region(doc, p_i, cy0, cy1, abs_p, zoom=zoom, margin_x=margin_x, pad_bottom=pb):
                        sol_figs.append(rel)
                        crop_bounds.append({"file": rel, "role": "solution", "page": p_i + 1, "y0": round(cy0, 1), "y1": round(cy1, 1)})
                else:
                    sol_figs.append(rel)
                    crop_bounds.append({"file": rel, "role": "solution", "page": p_i + 1, "y0": round(cy0, 1), "y1": round(cy1, 1)})
                    if collect_crops:
                        crop_jobs.append((path, p_i, cy0, cy1, abs_p, zoom, margin_x, 6.0, pb))

            rec, man = self._build_pdf_item(
                display_name=display_name,
                code=code,
                qn=qn,
                seq_idx=seq_idx,
                stem_raw=stem_raw,
                sol_raw=sol_raw,
                stem_figs=stem_figs,
                sol_figs=sol_figs,
                crop_jobs=crop_jobs,
                collect_crops=collect_crops,
                page=pi + 1,
                crop_bounds=crop_bounds,
            )
            if rec:
                items.append(rec)
            elif man:
                manual.append(man)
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
            try:
                existing_items, _ = mig.build_state()
            except SystemExit:
                excl = [profile.output_rel]
                for sub, prefix in (
                    (mig.LABELS_DIR, "data/slice_labels/"),
                    (mig.HINTS_DIR, "data/slice_hints/"),
                    (mig.VERIFY_DIR, "data/slice_verify/"),
                ):
                    if os.path.isdir(sub):
                        excl.extend(prefix + n for n in os.listdir(sub) if n.endswith(".json"))
                existing_items, _ = mig.build_state(exclude=tuple(excl))
            existing_items = [
                x for x in existing_items
                if (x.get("legacy") or {}).get("added_by") != profile.output_rel
            ]
        self.existing_ids = {x["id"] for x in existing_items}
        self.active_hashes = {x["dedup"]["stem_hash"] for x in existing_items if x["status"] != "retired"}
        self.active_cjk = []
        for x in existing_items:
            if x["status"] != "retired":
                ck = cjk_key(x.get("prompt") or "")
                if len(ck) >= self.min_cjk_len:
                    self.active_cjk.append((ck, x["id"], set(ck[i : i + 2] for i in range(len(ck) - 1))))

    def filter(self, candidates: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        kept: List[Dict[str, Any]] = []
        rejected: List[Dict[str, Any]] = []
        seen_ids = set(self.existing_ids)
        seen_hashes = set(self.active_hashes)
        batch_cjk: List[Tuple[str, str, set]] = []
        pool_cjk: List[Tuple[str, str, set]] = list(self.active_cjk)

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
                    ck_len = len(ck)
                    ck_bg = set(ck[i : i + 2] for i in range(ck_len - 1))
                    min_bg = max(1, int(len(ck_bg) * 0.65))
                    hit = None
                    for kb, xid, kb_bg in pool_cjk:
                        if abs(len(kb) - ck_len) > 0.25 * max(ck_len, len(kb)):
                            continue
                        if len(ck_bg & kb_bg) < min_bg:
                            continue
                        sm = difflib.SequenceMatcher(None, ck, kb, autojunk=False)
                        if sm.quick_ratio() >= self.threshold and sm.ratio() >= self.threshold:
                            hit = (xid, round(sm.ratio(), 3))
                            break
                    if hit:
                        is_in_batch = any(xid == hit[0] for _, xid, _ in batch_cjk)
                        rejected.append(
                            {
                                "id": qid,
                                "reason": "near_duplicate_in_batch" if is_in_batch else "near_duplicate_existing",
                                "existing_id": hit[0],
                                "similarity": hit[1],
                            }
                        )
                        continue
                    entry = (ck, qid, ck_bg)
                    batch_cjk.append(entry)
                    pool_cjk.append(entry)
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
            display_name = self.profile.resolve_display_name(os.path.basename(fpath))
            with open(fpath, "rb") as fh:
                sources_sha[display_name] = hashlib.sha256(fh.read()).hexdigest()
            if self.profile.source_format == "docx":
                adapter = DocxExamAdapter(self.profile)
                its, mans, imgs = adapter.extract_file(fpath)
                candidates.extend(its)
                manual.extend(mans)
                used_images.update(imgs)
            elif self.profile.source_format == "pdf":
                adapter = PdfExamAdapter(self.profile)
                its, mans = adapter.extract_file(fpath, write_figs=False, collect_crops=write)
                candidates.extend(its)
                manual.extend(mans)
            else:
                raise ValueError(f"不支持的 source_format: {self.profile.source_format}")

        gate = QualityAndDedupGate(self.profile, existing_items=self.existing_items)
        kept, gate_rejected = gate.filter(candidates)
        manual.extend(gate_rejected)

        # 仅对通过去重与质量门禁的 kept 题目渲染 PDF 高清切片（杜绝孤儿图片）
        if write and self.profile.source_format == "pdf":
            import fitz

            jobs_by_pdf: Dict[str, List[Tuple]] = {}
            for rec in kept:
                for job in rec.pop("_crop_jobs", []):
                    if len(job) == 9:
                        pdf_p, p_i, cy0, cy1, abs_p, zoom, margin_x, pt, pb = job
                    else:
                        pdf_p, p_i, cy0, cy1, abs_p, zoom, margin_x = job
                        pt, pb = 6.0, 8.0
                    jobs_by_pdf.setdefault(pdf_p, []).append((p_i, cy0, cy1, abs_p, zoom, margin_x, pt, pb))
            for pdf_p, jobs in jobs_by_pdf.items():
                doc = fitz.open(pdf_p)
                for p_i, cy0, cy1, abs_p, zoom, margin_x, pt, pb in jobs:
                    PdfExamAdapter._crop_region(
                        doc, p_i, cy0, cy1, abs_p, zoom=zoom, margin_x=margin_x, pad_top=pt, pad_bottom=pb
                    )
                doc.close()
        else:
            for rec in kept:
                rec.pop("_crop_jobs", None)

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
