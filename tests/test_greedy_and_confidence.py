# -*- coding: utf-8 -*-
"""
test_greedy_and_confidence.py
专门验证四大融合优化行动项的单元与集成测试套件：
1. 行动项 1（调度层）：加权贪心集合覆盖算法 (greedy_set_cover_selection 与 Score(Q) 效用比)
2. 行动项 2（数据层）：作答信心 (confidence 1/2/3) 与答题用时 (duration_sec) 及高信心错误 2.0x 调度权重
3. 行动项 2（认知层）：低信心猜对 (confidence=1) 安全降级为 tentative 防激进误判
4. 行动项 4（交付层）：35分钟五段式排版与 7 天变式错题销项卡全链路自动化导出
"""

import os
import sys
import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "engine"))

from engine.diagnostic_engine import (
    DiagnosticEngine,
    HybridDiagnosticEngine,
    TrioTrackScheduler,
    greedy_set_cover_selection
)
from engine.api_server import app
from engine.export_adaptive_packs import AdaptivePackExporter


def test_greedy_set_cover_selection_basic():
    """测试加权贪心集合覆盖算法两阶段选择、效用比计算与统计指标"""
    # 构造模拟题库
    candidate_pool = [
        # 高覆盖综合母题 (sub_index=2, standard, 涵盖 3 个微技能)
        {
            "id": "mother_q01",
            "sub_index": 2,
            "difficulty": "standard",
            "skills": ["sk_quad_ext", "sk_lead_cut", "sk_equation"],
            "cost": 6.0
        },
        # 局部短任务题 1 (sub_index=1, basic, 针对单一弱项)
        {
            "id": "short_q01",
            "sub_index": 1,
            "difficulty": "basic",
            "skills": ["sk_quad_ext"],
            "cost": 2.0
        },
        # 局部短任务题 2 (sub_index=1, basic, 针对铅垂割补)
        {
            "id": "short_q02",
            "sub_index": 1,
            "difficulty": "basic",
            "skills": ["sk_lead_cut"],
            "cost": 2.5
        },
        # 高难度综合题 (sub_index=3, advanced, 覆盖圆与综合)
        {
            "id": "adv_q01",
            "sub_index": 3,
            "difficulty": "advanced",
            "skills": ["sk_circle_prop", "sk_lead_cut"],
            "cost": 8.0
        }
    ]

    target_skills_status = {
        "sk_quad_ext": "weak",      # 权重 3.0
        "sk_lead_cut": "tentative", # 权重 2.0
        "sk_equation": "unseen",    # 权重 1.5
        "sk_circle_prop": "weak"    # 权重 3.0
    }

    result = greedy_set_cover_selection(
        candidate_pool=candidate_pool,
        target_skills_status=target_skills_status,
        target_mother_count=1,
        target_short_count=2,
        max_total_items=5,
        min_coverage_ratio=0.90
    )

    selected_ids = result["selected_ids"]
    stats = result["coverage_stats"]

    # 验证母题优先被选出 (mother_q01 覆盖 3 个技能，效用比最高)
    assert "mother_q01" in selected_ids
    assert stats["mother_questions_count"] >= 1
    # 验证覆盖率达到 100% (4 个目标微技能全部被覆盖)
    assert stats["covered_skills_count"] == 4
    assert stats["coverage_ratio"] == 1.0
    assert len(result["uncovered_skills"]) == 0
    # 验证技能覆盖映射
    assert "sk_quad_ext" in result["skill_coverage_map"]
    assert "mother_q01" in result["skill_coverage_map"]["sk_quad_ext"]


def test_greedy_set_cover_with_high_confidence_error_multiplier():
    """测试高信心错误微技能在集合覆盖中获得 2.0x 额外权重倍率优先选出"""
    candidate_pool = [
        {"id": "q_skill_a", "sub_index": 1, "difficulty": "basic", "skills": ["sk_a"], "cost": 3.0},
        {"id": "q_skill_b", "sub_index": 1, "difficulty": "basic", "skills": ["sk_b"], "cost": 3.0},
    ]
    target_skills_status = {
        "sk_a": "weak",  # 基础 3.0
        "sk_b": "weak"   # 基础 3.0，但叠加高信心错误 => 6.0
    }

    result = greedy_set_cover_selection(
        candidate_pool=candidate_pool,
        target_skills_status=target_skills_status,
        target_mother_count=0,
        target_short_count=1,  # 仅选 1 道
        max_total_items=1,
        high_confidence_error_skills={"sk_b"}
    )

    # 应该优先选出权重更高的 sk_b
    assert result["selected_ids"][0] == "q_skill_b"


def test_high_confidence_error_cognitive_inference():
    """测试高信心错误 (confidence=3, result=wrong) 触发 2.0x 补弱排程权重与后验断崖下跌"""
    topics = [
        {"id": "T1", "name": "反比例函数铅垂割补", "external": False, "diagnostic_question": {"question": "Q1", "answer": "1"}},
        {"id": "T2", "name": "一次函数动点最值", "external": False, "diagnostic_question": {"question": "Q2", "answer": "1"}},
    ]
    deps = []
    questions = [
        {"id": "T1_q1", "topicId": "T1", "difficulty": "standard", "skills": ["sk_lead_cut"], "prompt": "P1", "answer": "1"},
        {"id": "T2_q1", "topicId": "T2", "difficulty": "standard", "skills": ["sk_min_sum"], "prompt": "P2", "answer": "1"},
    ]
    engine = HybridDiagnosticEngine(topics, deps, questions)
    session = engine.create_session(["T1", "T2"], limit=10)

    # 作答 T1: 信心为 3 (确定)，但答错
    session = engine.apply_answer(
        session=session,
        topic_id="T1",
        result="wrong",
        extra={
            "qid": "T1_q1",
            "confidence": 3,
            "duration_sec": 45.0,
            "first_error_skill": "sk_lead_cut"
        }
    )

    # 1. 验证打标与记录
    assert len(session.high_confidence_errors) == 1
    hce = session.high_confidence_errors[0]
    assert hce["topic_id"] == "T1"
    assert hce["first_error_skill"] == "sk_lead_cut"
    assert hce["confidence"] == 3
    assert hce["duration_sec"] == 45.0

    # 2. 验证权重翻倍 (2.0x)
    assert session.skill_weight_multipliers.get("sk_lead_cut") == 2.0

    # 3. 验证三轨补弱排程优先级置顶
    cands = engine.scheduler.get_track_candidates(session)
    assert "T1" in cands["weak"]
    assert cands["weak"][0] == "T1"


def test_low_confidence_guess_prevent_premature_mastery():
    """测试低信心猜对 (confidence=1, result=correct) 安全保留为 tentative，防止激进判定 mastered"""
    topics = [
        {"id": "T_target", "name": "目标综合模型", "external": False, "diagnostic_question": {"question": "QT?", "answer": "1"}},
        {"id": "T_anc", "name": "先修概念基础", "external": False, "diagnostic_question": {"question": "QA?", "answer": "1"}}
    ]
    deps = [
        {"topicId": "T_target", "prerequisiteId": "T_anc", "strength": "hard"}
    ]
    questions = [
        {"id": "T_target_q1", "topicId": "T_target", "difficulty": "standard", "skills": ["sk_target"], "prompt": "PT1", "answer": "1"}
    ]
    engine = HybridDiagnosticEngine(topics, deps, questions)
    session = engine.create_session(["T_target"], limit=10)

    # 学生第 1 题猜对：confidence = 1 (纯猜 / 直觉)
    session = engine.apply_answer(
        session=session,
        topic_id="T_target",
        result="correct",
        extra={"qid": "T_target_q1", "confidence": 1, "duration_sec": 8.0}
    )

    # 验证目标节点未被激进锁定为 mastered，而是处于 tentative
    st = session.status.get("T_target", {})
    assert st.get("s") == "tentative"
    assert st.get("src") == "low_confidence_guess"
    # 验证祖先节点也未被误判为 mastered
    assert session.status.get("T_anc", {}).get("s") != "mastered"


def test_api_server_confidence_and_dashboard_stats():
    """测试 API 服务端完整接入 confidence 与 duration_sec 并正确产出 dashboard 统计"""
    client = TestClient(app)

    # 1. 开启会话 (limit >= 5)
    res_start = client.post("/api/session/start", json={"targets": ["cnm_229", "cnm_201"], "limit": 6})
    assert res_start.status_code == 200
    sess_id = res_start.json()["session_id"]

    # 2. 调度第一题
    res_next = client.get(f"/api/session/next?session_id={sess_id}")
    assert res_next.status_code == 200
    item1 = res_next.json()

    # 3. 提交高信心错误作答 (confidence=3, wrong)
    sub_payload = {
        "session_id": sess_id,
        "topic_id": item1["topic_id"],
        "question_id": item1["question"]["id"],
        "result": "wrong",
        "first_error_skill": item1["topic_id"],
        "confidence": 3,
        "duration_sec": 38.5,
        "user_answer": "因忽略负号致使判别式符号相反"
    }
    res_sub = client.post("/api/session/submit", json=sub_payload)
    assert res_sub.status_code == 200
    sub_data = res_sub.json()
    assert sub_data["is_high_confidence_error"] is True
    assert sub_data["confidence"] == 3
    assert sub_data["duration_sec"] == 38.5
    assert sub_data["skill_weight_multipliers"].get(item1["topic_id"]) == 2.0

    # 4. 获取仪表盘，校验 high_confidence_errors 与 time_and_mastery_stats
    res_dash = client.get(f"/api/session/dashboard?session_id={sess_id}")
    assert res_dash.status_code == 200
    dash_data = res_dash.json()
    assert "high_confidence_errors" in dash_data
    assert len(dash_data["high_confidence_errors"]) >= 1
    hce = dash_data["high_confidence_errors"][0]
    assert hce["confidence"] == 3
    assert hce["duration_sec"] == 38.5

    assert "time_and_mastery_stats" in dash_data
    t_stats = dash_data["time_and_mastery_stats"]
    assert t_stats["total_duration_sec"] >= 38.0
    assert t_stats["confidence_distribution"]["sure_3"] >= 1


def test_five_stage_and_7day_tracker_export(tmp_path):
    """测试五段式排版与 7 天变式销项卡成功导出与内容校验"""
    exporter = AdaptivePackExporter(output_dir=str(tmp_path))
    sample_items = exporter.select_sample_items(count=5)
    assert len(sample_items) >= 3

    # 执行全量导出
    results = exporter.export_all(items=sample_items)

    # 1. 验证学生版包含 35 分钟五段式标题与反思表
    with open(results["student_practice_md"], "r", encoding="utf-8") as f:
        st_content = f.read()
    assert "【第一段：检索热身 (5m)】" in st_content
    assert "【第二段：补弱突破 (15m)】" in st_content
    assert "【第三段：对比辨析 (7m)】" in st_content
    assert "【第四段：交错覆盖 (6m)】" in st_content
    assert "【第五段：复盘记录 (2m)】" in st_content
    assert "6 列极简反思表" in st_content or "实际用时" in st_content

    # 2. 验证教师导学案包含五段式教研指导与顽固错误预警
    with open(results["teacher_guide_md"], "r", encoding="utf-8") as f:
        tc_content = f.read()
    assert "【第一段：检索热身 (5m)】" in tc_content
    assert "【第二段：补弱突破 (15m)】" in tc_content
    assert "【第五段：复盘记录 (2m)】" in tc_content
    assert "H0 - H4" in tc_content

    # 3. 验证学情看板包含 7 天变式错题销项追踪表与验收标准
    with open(results["student_dashboard_md"], "r", encoding="utf-8") as f:
        db_content = f.read()
    assert "7 天变式错题销项追踪表" in db_content
    assert "建议销项日期 (Day +7)" in db_content
    assert "近迁移变式题目编号" in db_content
    assert "遮答案重做 + 变式通过方可销项" in db_content

    # 4. 验证 HTML 版本转换为真实 table 标签
    with open(results["student_dashboard_html"], "r", encoding="utf-8") as f:
        html_content = f.read()
    assert "<table>" in html_content
    assert "<th>原错题代号</th>" in html_content or "<th>建议销项日期 (Day +7)</th>" in html_content
