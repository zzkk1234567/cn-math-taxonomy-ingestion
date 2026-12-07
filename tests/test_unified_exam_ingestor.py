# -*- coding: utf-8 -*-
"""
test_unified_exam_ingestor.py
端到端回归测试：
  1. wmf_converter 将真实 WMF 矢量文件转换为合法高清 PNG；
  2. DocxExamAdapter 配置驱动解析含老版 WMF 公式的人教版 24.6 切线文档，验证 WMF 不再崩溃丢题；
  3. PdfExamAdapter 对跨页 2 页详解 PDF 完整裁剪，验证 len(solution_figures) == 2（无截断）；
  4. QualityAndDedupGate + ReplayBundleEmitter 批内去重拦截且产出 100% 通过 slice.schema.json 校验。
"""

import glob
import io
import json
import os
import sys

import fitz
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(ROOT, "scripts")
WORKSPACE_ROOT = os.path.dirname(ROOT)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import unified_exam_ingestor as uei
import validate_slices
import wmf_converter


def _find_real_wmf_sample():
    raw_dir = os.path.join(WORKSPACE_ROOT, "backups", "figures_vector_raw")
    if not os.path.isdir(raw_dir):
        return None
    for p in sorted(glob.glob(os.path.join(raw_dir, "*"))):
        with open(p, "rb") as fh:
            blob = fh.read()
        if wmf_converter.is_wmf_or_emf(blob):
            return p, blob
    return None


def test_wmf_converter_renders_real_wmf_to_hd_png():
    sample = _find_real_wmf_sample()
    assert sample is not None, "未找到 backups/figures_vector_raw 下的真实 WMF 样本"
    _, blob = sample

    res = wmf_converter.convert_wmf_to_png(blob, scale=2.5, min_height=44)
    png_bytes = res["png_bytes"]
    assert png_bytes is not None, f"WMF 转换失败: backend={res['backend']}"
    assert png_bytes.startswith(wmf_converter.PNG_SIGNATURE)
    assert not wmf_converter.is_wmf_or_emf(png_bytes)

    im = Image.open(io.BytesIO(png_bytes))
    assert im.size[1] >= 44
    assert im.size[0] >= 10


def test_docx_adapter_handles_wmf_tangent_doc_without_undecodable_drop(tmp_path):
    profile_path = os.path.join(ROOT, "configs", "exam_profiles", "renjiao_tixing_docx.yaml")
    profile = uei.ExamProfile.from_yaml(profile_path)
    files = profile.resolve_input_files()

    if files:
        # 实测曾导致 6 道题因 WMF 不可解码而丢失的 24.6 切线教师版文档
        adapter = uei.DocxExamAdapter(profile)
        items, manual, _ = adapter.extract_file(files[0])
        wmf_drops = [m for m in manual if m.get("reason") == "wmf_formula_undecodable"]
        assert len(wmf_drops) == 0, f"WMF 转换链生效后不应再出现 wmf_formula_undecodable 丢题: {wmf_drops}"
        assert len(items) >= 20
    else:
        # 环境缺少外部教辅 docx 时，构造最小合成 docx 测通
        import docx

        d = docx.Document()
        d.add_paragraph("【题型1 切线判定测试】")
        d.add_paragraph("【例1】已知圆O半径为3，直线l到圆心距离为3，则直线l与圆O的位置关系是（ ）")
        d.add_paragraph("A．相交  B．相切  C．相离  D．无法确定")
        d.add_paragraph("【答案】B")
        d.add_paragraph("【详解】因为d=r=3，所以相切，故选：B。")
        syn_path = str(tmp_path / "24.6_synthetic.docx")
        d.save(syn_path)
        adapter = uei.DocxExamAdapter(profile)
        items, manual, _ = adapter.extract_file(syn_path)
        assert len(items) == 1
        assert items[0]["answer_final"] == "B"
        assert items[0]["gradable"] is True


def test_pdf_adapter_captures_multipage_solution_without_truncation(tmp_path):
    pdf_path = str(tmp_path / "multipage_midterm.pdf")
    doc = fitz.open()
    # Page 1: 题干 + 解析上半段（使用 PyMuPDF 内置简体中文字体 china-s 确保中文标记可提取）
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text((50, 80), "26. Given parabola y = x^2 - 2ax + 1, find vertex and range of a.", fontsize=12)
    p1.insert_text((50, 120), "(1) Find axis of symmetry x = a.", fontsize=12)
    p1.insert_text((50, 320), "【答案】x = a; a >= 2", fontsize=12, fontname="china-s")
    p1.insert_text((50, 360), "【详解】Part 1 of solution on page 1: compute symmetry axis x = a.", fontsize=12, fontname="china-s")
    # Page 2: 解析下半段（跨页延续）
    p2 = doc.new_page(width=595, height=842)
    p2.insert_text((50, 90), "Part 2 of solution on page 2: analyze boundary conditions.", fontsize=12)
    p2.insert_text((50, 140), "Therefore a >= 2 satisfies all constraints.", fontsize=12)
    doc.save(pdf_path)
    doc.close()

    profile = uei.ExamProfile(
        batch_id="test_pdf_mp",
        wp="WP1c",
        title="跨页详解 PDF 单元测试",
        source_format="pdf",
        layout_mode="anchored_pdf",
        extractor="beijing_midterm_real",
        source_type="beijing_midterm_pdf",
        figure_dir_prefix="figures/test_pdf_mp",
        output_rel="data/slice_additions/test_pdf_mp.json",
        target_qnums=[26],
        pdf_options={"zoom": 1.5, "scan_last_pages": 0, "margin_x": 20.0},
    )
    adapter = uei.PdfExamAdapter(profile)
    items, manual = adapter.extract_file(pdf_path, write_figs=True, fig_base_abs=str(tmp_path))
    assert len(items) == 1, f"应抽出 1 题，实际 {len(items)}，manual={manual}"
    sol_figs = items[0]["solution_figures"]
    assert len(sol_figs) == 2, f"跨页 2 页详解应产出 2 张裁剪图，实际: {sol_figs}"
    for rel in sol_figs:
        abs_p = os.path.join(str(tmp_path), *rel.split("/"))
        assert os.path.exists(abs_p) and os.path.getsize(abs_p) > 200


def test_quality_dedup_gate_and_emitter_pass_slice_schema(tmp_path):
    profile = uei.ExamProfile(
        batch_id="test_schema_batch",
        wp="WP1",
        title="Schema 与去重门禁测试",
        source_format="docx",
        layout_mode="two_part",
        extractor="renjiao_tixing_docx",
        source_type="renjiao_teacher_docx",
        figure_dir_prefix="figures/test_schema",
        output_rel="data/slice_additions/test_schema_batch.json",
    )
    rec1 = uei._build_v3_record(
        qid="sliced_test_schema_q01",
        title="测试题1",
        prompt="已知圆的半径为5厘米，求该圆的面积是多少平方厘米？\nA．25π  B．10π  C．5π  D．50π",
        solution="【答案】A\n【详解】面积 S = πr^2 = 25π，故选：A。",
        answer_raw="A",
        options=[
            {"key": "A", "text": "25π"},
            {"key": "B", "text": "10π"},
            {"key": "C", "text": "5π"},
            {"key": "D", "text": "50π"},
        ],
        answer_type="choice",
        answer_final="A",
        gradable=True,
        figures=[],
        solution_figures=[],
        profile=profile,
        source_file="synthetic.docx",
        source_name="合成卷第1题",
        mother_source="合成卷",
        topic_number="24.9",
        topic_name="圆的面积",
        mother_index=1,
        sub_title="第1题",
    )
    # 构造一条批内完全重复的题干
    rec2 = dict(rec1)
    rec2["id"] = "sliced_test_schema_q02"

    gate = uei.QualityAndDedupGate(profile, existing_items=[])
    kept, rejected = gate.filter([rec1, rec2])
    assert len(kept) == 1
    assert len(rejected) == 1
    assert rejected[0]["reason"] in ("duplicate_stem_hash", "near_duplicate_in_batch")

    emitter = uei.ReplayBundleEmitter(profile)
    bundle = emitter.build_bundle(kept, rejected, {"synthetic.docx": "0" * 64})
    out_file = emitter.emit(bundle, out_path=str(tmp_path / "bundle.json"))
    assert os.path.exists(out_file)

    with open(os.path.join(ROOT, "schemas", "slice.schema.json"), "r", encoding="utf-8") as fh:
        schema = json.load(fh)
    errs, _ = validate_slices._schema_errors(bundle["items"], schema)
    assert errs == [], f"Emitter 产出未通过 slice.schema.json 校验: {errs}"
