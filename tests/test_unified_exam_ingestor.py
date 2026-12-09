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
    if sample is None:
        pytest.skip("独立子仓快照未包含外部 backups/figures_vector_raw WMF 样本")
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


def test_pdf_adapter_spaced_tags_reset_qnums_and_alias_sanitization(tmp_path):
    """验证空格【 答案 】标签、多节重置题号 allow_reset_qnums 及 source_aliases 脱敏。"""
    import fitz

    pdf_path = tmp_path / "private_student_session1.pdf"
    doc = fitz.open()
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text((45, 80), "1. 已知抛物线顶点在原点，求其对称轴对应的选项。\nA. x=0  B. x=1  C. x=2  D. x=3", fontname="china-s", fontsize=11)
    p1.insert_text((58, 160), "【 答案 】\nA", fontname="china-s", fontsize=11)
    p1.insert_text((58, 200), "【 解析 】\n由抛物线对称性可知顶点在原点时对称轴为 y 轴，故选 A。", fontname="china-s", fontsize=11)
    p1.insert_text((45, 300), "1. 第二小节重置题号：已知圆的半径为 5，求其直径的长度。", fontname="china-s", fontsize=11)
    p1.insert_text((58, 380), "【答案】10", fontname="china-s", fontsize=11)
    p1.insert_text((58, 420), "【解析】直径等于半径的两倍，即 2×5=10，故答案为 10。", fontname="china-s", fontsize=11)
    doc.save(str(pdf_path))
    doc.close()

    profile = uei.ExamProfile(
        batch_id="test_reset_alias",
        wp="WP1h",
        title="重置题号与脱敏测试",
        source_format="pdf",
        layout_mode="anchored_pdf",
        extractor="test_special_pdf",
        source_type="beijing_special_pdf",
        figure_dir_prefix="figures/test_reset",
        output_rel="data/slice_additions/test_reset.json",
        pdf_options={"zoom": 1.2, "scan_last_pages": 0, "allow_reset_qnums": True},
        source_aliases={"*student_session1.pdf": "北京初三数学短期专项训练（第1讲）.pdf"},
    )
    adapter = uei.PdfExamAdapter(profile)
    items, manual = adapter.extract_file(str(pdf_path), write_figs=True, fig_base_abs=str(tmp_path))
    assert len(items) == 2, f"应提取出 2 道重置题号题目，实际 {len(items)}，manual={manual}"
    assert items[0]["answer_type"] == "choice" and items[0]["answer_final"] == "A" and items[0]["gradable"] is True
    assert items[1]["answer_type"] == "numeric" and items[1]["answer_final"] == "10" and items[1]["gradable"] is True
    for it in items:
        assert "private_student" not in json.dumps(it, ensure_ascii=False)
        assert it["provenance"]["source_file"] == "北京初三数学短期专项训练（第1讲）.pdf"


def test_pdf_adapter_two_part_layout_pairs_stem_and_solution(tmp_path):
    """验证两段式 PDF（前卷全题干 + 后卷参考答案与详解）按题号精准配对裁剪。"""
    import fitz

    pdf_path = tmp_path / "twopart_exam.pdf"
    doc = fitz.open()
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text((45, 80), "1. 下列图形中既是轴对称图形又是中心对称图形的是（  ）\nA. 正三角形  B. 平行四边形  C. 正方形  D. 等腰梯形", fontname="china-s", fontsize=11)
    p1.insert_text((45, 220), "2. 已知一元二次方程的一个根为 2，求常数项的值。", fontname="china-s", fontsize=11)
    p2 = doc.new_page(width=595, height=842)
    p2.insert_text((45, 70), "参考答案", fontname="china-s", fontsize=13)
    p2.insert_text((45, 130), "1. C\n【详解】正方形既是轴对称图形又是中心对称图形，故选：C。", fontname="china-s", fontsize=11)
    p2.insert_text((45, 260), "2. 4\n【详解】代入方程求得常数项为 4，故答案为 4。", fontname="china-s", fontsize=11)
    doc.save(str(pdf_path))
    doc.close()

    profile = uei.ExamProfile(
        batch_id="test_twopart",
        wp="WP1i",
        title="两段式测试",
        source_format="pdf",
        layout_mode="two_part_pdf",
        extractor="test_twopart_pdf",
        source_type="beijing_midterm_pdf",
        figure_dir_prefix="figures/test_twopart",
        output_rel="data/slice_additions/test_twopart.json",
        pdf_options={"zoom": 1.2, "scan_last_pages": 0},
    )
    adapter = uei.PdfExamAdapter(profile)
    items, manual = adapter.extract_file(str(pdf_path), write_figs=True, fig_base_abs=str(tmp_path))
    assert len(items) == 2, f"两段式应配对 2 题，实际 {len(items)}，manual={manual}"
    assert items[0]["answer_type"] == "choice" and items[0]["answer_final"] == "C" and items[0]["gradable"] is True
    assert items[1]["answer_type"] == "numeric" and items[1]["answer_final"] == "4" and items[1]["gradable"] is True
    assert len(items[0]["figures"]) >= 1 and len(items[0]["solution_figures"]) >= 1


def test_pdf_adapter_max_qnum_section_stop_and_visual_short_solution(tmp_path):
    """验证 max_qnum>35、stop_section_headers 截断讲义正文、allow_visual_short_solution 放宽纯图短解析。"""
    import fitz

    pdf_path = tmp_path / "lecture_special.pdf"
    doc = fitz.open()
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text((45, 70), "36. 已知圆的半径为 6，求该圆的周长（保留 pi 的系数形式）。", fontname="china-s", fontsize=11)
    p1.insert_text((58, 140), "【答案】12", fontname="china-s", fontsize=11)
    p1.insert_text((58, 180), "【解析】由圆周长公式直接计算得到结果为 12。", fontname="china-s", fontsize=11)
    p1.insert_text((45, 280), "知识点睛", fontname="china-s", fontsize=13)
    p1.insert_text((45, 315), "思维导图：本章核心定理与切线性质汇总内容不应进入第36题解析。", fontname="china-s", fontsize=11)
    p1.insert_text((45, 420), "52. 如图，已知切线长定理应用，求线段长度的值。", fontname="china-s", fontsize=11)
    p1.insert_text((58, 490), "【答案】\n【解析】", fontname="china-s", fontsize=11)
    p1.insert_text((45, 620), "53. 另一道缺少解析的测试题干内容展示。", fontname="china-s", fontsize=11)
    p1.insert_text((58, 690), "【答案】3\n【解析】无解析", fontname="china-s", fontsize=11)
    doc.save(str(pdf_path))
    doc.close()

    profile = uei.ExamProfile(
        batch_id="test_lecture_opts",
        wp="WP1h",
        title="讲义增强特性测试",
        source_format="pdf",
        layout_mode="anchored_pdf",
        extractor="test_special_pdf",
        source_type="beijing_special_pdf",
        figure_dir_prefix="figures/test_lecture",
        output_rel="data/slice_additions/test_lecture.json",
        pdf_options={
            "zoom": 1.2,
            "scan_last_pages": 0,
            "allow_reset_qnums": True,
            "max_qnum": 120,
            "stop_section_headers": True,
            "allow_visual_short_solution": True,
        },
    )
    adapter = uei.PdfExamAdapter(profile)
    items, manual = adapter.extract_file(str(pdf_path), write_figs=True, fig_base_abs=str(tmp_path))
    assert len(items) == 2, f"应提取 36 与 52 两题，实际 {len(items)}，manual={manual}"
    assert "思维导图" not in items[0]["solution"] and "知识点睛" not in items[0]["solution"]
    assert items[0]["provenance"]["sub_title"] == "第1题（原编号36）"
    assert items[1]["provenance"]["sub_title"] == "第2题（原编号52）"
    assert len(items[1]["solution_figures"]) >= 1
    assert any(m["qnum"] == 53 and m["reason"] == "empty_solution" for m in manual)


def test_pdf_adapter_lecture12_q6_crosspage_stop_and_q7_tail_banner_and_provenance(tmp_path):
    """回归用例：
    - 第6题场景：跨页解析保留第2页上半末步，遇到「考点检测二」「考点定位」「考点点拨」即截断，不产生第3页串页图；
    - 第7题场景：题干末页下界止于【答案】上方（不渗漏），解析末尾遇到「解答题（每题12分，共24分）」即截断，且答案仍为 D；
    - 落盘 provenance.page（1-based）与 provenance.crop_bounds。
    """
    import fitz

    pdf_path = tmp_path / "lec12_regression.pdf"
    doc = fitz.open()

    # Page 1: 第6题题干 + 解析前半
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text((45, 70), "6. 如图，AB是圆O的直径，点C在圆O上，求证PC是圆O的切线并求三角形PBC的面积。", fontname="china-s", fontsize=11)
    p1.insert_text((58, 220), "【答案】（1）证明见解析；（2）9/4", fontname="china-s", fontsize=11)
    p1.insert_text((58, 260), "【解析】（1）连接OC，由直径所对圆周角为直角得证。", fontname="china-s", fontsize=11)

    # Page 2: 第6题跨页末步 + 下一节考点检测二（须截断）
    p2 = doc.new_page(width=595, height=842)
    p2.insert_text((58, 80), "（2）继续推导得 CH = 3/2，所以 S_PBC = 9/4。", fontname="china-s", fontsize=11)
    p2.insert_text((60, 260), "考点检测二", fontname="china-s", fontsize=13)
    p2.insert_text((60, 300), "考点定位：定长辅助圆与中位线", fontname="china-s", fontsize=11)

    # Page 3: 后续考点点拨例题 + 第7题选择题 + 尾标解答题横幅
    p3 = doc.new_page(width=595, height=842)
    p3.insert_text((60, 70), "考点点拨", fontname="china-s", fontsize=13)
    p3.insert_text((60, 100), "例1：干扰例题不应进入第6题解析。", fontname="china-s", fontsize=11)
    p3.insert_text((45, 220), "7. 如图，点A(2,0), B(0,2), BC=1, M为AC中点，则OM的最大值为（ ）", fontname="china-s", fontsize=11)
    p3.insert_text((45, 260), "A. 1   B. 2   C. 3   D. 4", fontname="china-s", fontsize=11)
    p3.insert_text((58, 340), "【答案】D", fontname="china-s", fontsize=11)
    p3.insert_text((58, 380), "【解析】取OD=OA=2，由中位线知OM=CD/2，最大值选D。", fontname="china-s", fontsize=11)
    p3.insert_text((60, 520), "解答题（每题12分，共24分）", fontname="china-s", fontsize=13)

    doc.save(str(pdf_path))
    doc.close()

    profile = uei.ExamProfile(
        batch_id="test_lec12_reg",
        wp="WP1h",
        title="第12讲回归测试",
        source_format="pdf",
        layout_mode="anchored_pdf",
        extractor="beijing_9a_special_pdf",
        source_type="beijing_special_pdf",
        figure_dir_prefix="figures/test_lec12_reg",
        output_rel="data/slice_additions/test_lec12_reg.json",
        pdf_options={
            "zoom": 1.2,
            "scan_last_pages": 0,
            "allow_reset_qnums": True,
            "max_qnum": 120,
            "stop_section_headers": True,
            "allow_visual_short_solution": True,
        },
    )
    adapter = uei.PdfExamAdapter(profile)
    items, manual = adapter.extract_file(str(pdf_path), write_figs=True, fig_base_abs=str(tmp_path))
    assert len(items) == 2, f"应提取2题，实际 {len(items)}，manual={manual}"

    q6, q7 = items[0], items[1]
    # 第6题保留第2页上半跨页末步，切掉考点检测二及第3页例1
    assert "S_PBC" in q6["solution"]
    assert "考点检测二" not in q6["solution"]
    assert "考点定位" not in q6["solution"]
    assert "干扰例题" not in q6["solution"]
    assert len(q6["solution_figures"]) == 2
    assert q6["provenance"]["page"] == 1
    assert len(q6["provenance"]["crop_bounds"]) >= 3

    # 第7题答案仍为 D，解析切掉尾标「解答题」，且题干裁剪下界严格小于【答案】顶边
    assert q7["answer_final"] == "D"
    assert q7["gradable"] is True
    assert "解答题" not in q7["solution"]
    assert q7["provenance"]["page"] == 3
    stem_bounds = [b for b in q7["provenance"]["crop_bounds"] if b["role"] == "stem"]
    sol_bounds = [b for b in q7["provenance"]["crop_bounds"] if b["role"] == "solution"]
    assert stem_bounds and sol_bounds
    assert stem_bounds[-1]["y1"] < sol_bounds[0]["y0"]
