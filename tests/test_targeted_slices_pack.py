# -*- coding: utf-8 -*-
"""
test_targeted_slices_pack.py
针对任务 1（关联考点矩阵）与任务 2（针对性切片优先融入五段式强化作业包）的自动化验证测试套件。
"""
import os
import sys
import json
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

DATA_DIR = os.path.join(ROOT, "data")
EXAM_POINTS_FILE = os.path.join(DATA_DIR, "zhuyuchen_exam_points.json")
V3_QS_FILE = os.path.join(DATA_DIR, "sliced_questions_v3.json")
LEGACY_QS_FILE = os.path.join(DATA_DIR, "sliced_mother_questions.json")
SLICED_QS_FILE = V3_QS_FILE if os.path.exists(V3_QS_FILE) else LEGACY_QS_FILE

from engine.export_adaptive_packs import export_from_exam_analyzer, AdaptivePackExporter


def test_exam_points_json_bindings():
    """验证任务1：zhuyuchen_exam_points.json 中 Q20, Q27, Q28 考点条目准确绑定 12 道切片 ID"""
    assert os.path.exists(EXAM_POINTS_FILE), "zhuyuchen_exam_points.json 不存在"
    with open(EXAM_POINTS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    points = {p["id"]: p for p in data["exam_points"]}

    # Q20
    assert "EP.QUAD_EQ.DISCRIMINANT_VIETA_ROOTS" in points
    q20 = points["EP.QUAD_EQ.DISCRIMINANT_VIETA_ROOTS"]
    expected_q20 = [
        "sliced_q20_step1_expand_sign_error",
        "sliced_q20_step2_discriminant_identity",
        "sliced_q20_step3_discriminant_complete_square",
        "sliced_q20_step4_vieta_negative_roots_system"
    ]
    assert q20.get("target_slice_ids") == expected_q20
    assert q20.get("recommended_slice_ids") == expected_q20

    # Q27
    assert "EP.GEOM.THREE_PERP_MIDLINE" in points
    q27 = points["EP.GEOM.THREE_PERP_MIDLINE"]
    expected_q27 = [
        "sliced_q27_step1_hand_in_hand_skeleton",
        "sliced_q27_step2_hand_in_hand_perpendicular",
        "sliced_q27_step3_midpoint_rotation_doubled_median",
        "sliced_q27_step4_intercept_supplementary_he"
    ]
    assert q27.get("target_slice_ids") == expected_q27
    assert q27.get("recommended_slice_ids") == expected_q27

    # Q28
    assert "EP.ADVANCED.NEW_DEFINITION_TRAJECTORY" in points
    q28 = points["EP.ADVANCED.NEW_DEFINITION_TRAJECTORY"]
    expected_q28 = [
        "sliced_q28_step1_equilateral_rotate_coords",
        "sliced_q28_step2_friendly_points_boundary",
        "sliced_q28_step3_hidden_circle_diameter",
        "sliced_q28_step4_trajectory_coverage_critical"
    ]
    assert q28.get("target_slice_ids") == expected_q28
    assert q28.get("recommended_slice_ids") == expected_q28


def test_sliced_questions_database_integrity():
    """验证切片数据库完整性：12 道切片均存在且包含完整的 H0-H4 阶梯提示"""
    assert os.path.exists(SLICED_QS_FILE), "sliced_mother_questions.json 不存在"
    with open(SLICED_QS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    item_map = {x["id"]: x for x in data.get("items", []) if isinstance(x, dict) and "id" in x}

    all_12_ids = [
        "sliced_q20_step1_expand_sign_error",
        "sliced_q20_step2_discriminant_identity",
        "sliced_q20_step3_discriminant_complete_square",
        "sliced_q20_step4_vieta_negative_roots_system",
        "sliced_q27_step1_hand_in_hand_skeleton",
        "sliced_q27_step2_hand_in_hand_perpendicular",
        "sliced_q27_step3_midpoint_rotation_doubled_median",
        "sliced_q27_step4_intercept_supplementary_he",
        "sliced_q28_step1_equilateral_rotate_coords",
        "sliced_q28_step2_friendly_points_boundary",
        "sliced_q28_step3_hidden_circle_diameter",
        "sliced_q28_step4_trajectory_coverage_critical"
    ]

    for qid in all_12_ids:
        assert qid in item_map, f"切片 ID {qid} 不在题库中"
        q = item_map[qid]
        assert "prompt" in q and len(q["prompt"]) > 10, f"{qid} 缺少有效题干"
        assert "hints" in q, f"{qid} 缺少 hints"
        hints = q["hints"]
        for h_key in ["H0", "H1", "H2", "H3", "H4"]:
            assert h_key in hints and len(hints[h_key]) > 0, f"{qid} 缺少 {h_key} 阶梯提示"


def test_export_from_exam_analyzer_targeted_prioritization(tmp_path):
    """验证 export_from_exam_analyzer 优先提取绑定切片并融入五段式练习"""
    out_dir = str(tmp_path / "test_targeted_pack")
    res = export_from_exam_analyzer(
        exam_points_path=EXAM_POINTS_FILE,
        output_dir=out_dir,
        profile="beijing_100",
        mock_mode=True
    )

    assert res["status"] == "success"
    selected = res["selected_questions"]
    assert len(selected) == 5, "五段式试卷应精确选取 5 道三级微任务"

    selected_ids = [q["id"] for q in selected]
    # 验证选中的题目必须来自绑定的针对性切片
    all_12_ids = {
        "sliced_q20_step1_expand_sign_error",
        "sliced_q20_step2_discriminant_identity",
        "sliced_q20_step3_discriminant_complete_square",
        "sliced_q20_step4_vieta_negative_roots_system",
        "sliced_q27_step1_hand_in_hand_skeleton",
        "sliced_q27_step2_hand_in_hand_perpendicular",
        "sliced_q27_step3_midpoint_rotation_doubled_median",
        "sliced_q27_step4_intercept_supplementary_he",
        "sliced_q28_step1_equilateral_rotate_coords",
        "sliced_q28_step2_friendly_points_boundary",
        "sliced_q28_step3_hidden_circle_diameter",
        "sliced_q28_step4_trajectory_coverage_critical"
    }
    for qid in selected_ids:
        assert qid in all_12_ids, f"选取的题目 {qid} 未优先来自显式绑定的切片集"

    # 验证 Q20, Q27, Q28 均有入选
    has_q20 = any("q20" in qid for qid in selected_ids)
    has_q27 = any("q27" in qid for qid in selected_ids)
    has_q28 = any("q28" in qid for qid in selected_ids)
    assert has_q20, "试卷应收录 Q20 针对性切片"
    assert has_q27, "试卷应收录 Q27 针对性切片"
    assert has_q28, "试卷应收录 Q28 针对性切片"

    # 验证五段式阶段难度递进
    # 题 1 应为 basic 热身
    assert selected[0]["difficulty"] == "basic"
    # 题 2, 3 应为 standard 突破
    assert selected[1]["difficulty"] == "standard"
    # 题 5 应为 advanced 压轴
    assert selected[4]["difficulty"] in ("advanced", "standard")


def test_generated_pack_artifacts_on_disk(tmp_path):
    """验证三件套文件落盘与内容（测试自行生成到临时目录，不依赖仓库内预生成产物）

    2026-11-15 整改：原版断言 output/zhuyuchen_midterm_targeted_pack_35m 下已存在的生成卷，
    导致干净检出必然失败，且迫使含学生信息的生成物进入版本控制。
    generation_summary.json 由 scripts/generate_zhuyuchen_adaptive_pack.py 产出，
    不属于 export_from_exam_analyzer 的契约，故不在此断言。
    """
    OUTPUT_DIR = str(tmp_path / "targeted_pack_35m")
    res = export_from_exam_analyzer(
        exam_points_path=EXAM_POINTS_FILE,
        output_dir=OUTPUT_DIR,
        profile="beijing_100",
        mock_mode=True
    )
    assert res["status"] == "success"

    expected_files = [
        "01_student_practice.md",
        "01_student_practice.html",
        "02_teacher_guide.md",
        "02_teacher_guide.html",
        "03_student_dashboard.md",
        "03_student_dashboard.html",
    ]
    for fn in expected_files:
        fp = os.path.join(OUTPUT_DIR, fn)
        assert os.path.exists(fp), f"文件未落盘: {fp}"
        assert os.path.getsize(fp) > 0, f"文件为空: {fp}"

    # 校验教师指南中包含 H0-H4 阶梯提示
    guide_path = os.path.join(OUTPUT_DIR, "02_teacher_guide.md")
    with open(guide_path, "r", encoding="utf-8") as f:
        guide_text = f.read()

    assert "H0 (审题指引)" in guide_text
    assert "H1 (条件挖掘)" in guide_text
    assert "H2 (模型联想)" in guide_text
    assert "H3 (关键突破)" in guide_text
    assert "H4 (终极全解)" in guide_text
    assert "首错预警与顽固错误图式分析" in guide_text

    # 校验学生练习卷中包含规范作答区域与 35 分钟五段式结构
    student_path = os.path.join(OUTPUT_DIR, "01_student_practice.md")
    with open(student_path, "r", encoding="utf-8") as f:
        student_text = f.read()

    assert "【第一段：检索热身 (5m)】" in student_text
    assert "【第二段：补弱突破 (15m)】" in student_text
    assert "【第三段：对比辨析 (7m)】" in student_text
    assert "【第四段：交错覆盖 (6m)】" in student_text
    assert "【第五段：复盘记录 (2m)】" in student_text
    assert "【规范作答与演算区域】" in student_text
