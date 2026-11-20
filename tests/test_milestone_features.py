# -*- coding: utf-8 -*-
"""
test_milestone_features.py
五大工程升级里程碑全面自动化验证测试套件。

涵盖核心验证点：
1. SQLite 会话持久化与服务重启自动恢复 (SessionDBManager)
2. 手写步骤与公式识别及自动首错捕获原型 (StepFirstErrorDetector)
3. 在线大模型流式答疑与 G6 实时防御反向代理 (G6GuardrailFilter & SSE/WS)
4. 全国卷/北京卷/大省卷多卷型分值与实战时间策略配置器 (ExamProfileConfig)
5. FastAPI 完整端到端生命周期与无感恢复集成测试
"""

import os
import sys
import json
import pytest
import tempfile
import asyncio
from pathlib import Path
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "engine"))

from engine.diagnostic_engine import HybridDiagnosticEngine, Session
from engine.session_db import SessionDBManager
from engine.step_first_error_detector import StepFirstErrorDetector, FirstErrorDetectionResult
from engine.g6_guardrail import (
    G6GuardrailFilter,
    G6_SYSTEM_PROMPT,
    SAFE_SCAFFOLDING_TEMPLATES,
    mock_llm_stream_generator,
)
from engine.exam_profile import ExamProfileConfig
from engine.export_adaptive_packs import AdaptivePackExporter
import engine.api_server as api_server


# ------------------ 1. SQLite 持久化与重启恢复测试 ------------------
def test_sqlite_session_persistence_and_restart_recovery(tmp_path):
    """验证 SQLite 轻量持久化：保存、内存清空重现服务重启、自动从 SQLite 恢复会话"""
    db_file = str(tmp_path / "test_sessions.db")
    mgr = SessionDBManager(db_file)

    sess = Session(
        targets=["cnm_229", "cnm_201"],
        limit=10,
        order=["cnm_229", "cnm_201"],
        stack=[]
    )
    sess.status = {"cnm_229": {"s": "weak", "attempts": 2}}
    sess.answers = [{"topic": "cnm_229", "result": "wrong"}]
    sess.skills_posterior = {"cnm_229": 0.32, "cnm_201": 0.88}

    session_data = {
        "session": sess,
        "targets": ["cnm_229", "cnm_201"],
        "limit": 10,
        "mode": "target",
        "exam_profile": "national_120",
        "created_at": "2026-11-09T08:00:00",
        "answered_items": [{"topic_id": "cnm_229", "result": "wrong"}],
        "last_recommended": {"topicId": "cnm_229", "track": "weak"}
    }

    # 保存至 SQLite
    saved = mgr.save_session("sess_persist_001", session_data)
    assert saved is True, "Session 应当成功写入 SQLite"

    # 验证列表中包含该记录
    session_list = mgr.list_sessions()
    assert len(session_list) == 1
    assert session_list[0]["session_id"] == "sess_persist_001"
    assert session_list[0]["exam_profile"] == "national_120"

    # 模拟服务重启（重新实例化 manager，读取数据）
    new_mgr = SessionDBManager(db_file)
    restored = new_mgr.load_session("sess_persist_001")
    assert restored is not None, "服务重启后应当能从 SQLite 成功恢复会话"

    restored_sess: Session = restored["session"]
    assert restored_sess.targets == ["cnm_229", "cnm_201"]
    assert restored_sess.limit == 10
    assert restored_sess.status["cnm_229"]["s"] == "weak"
    assert restored_sess.skills_posterior["cnm_229"] == 0.32
    assert restored_sess.skills_posterior["cnm_201"] == 0.88
    assert restored["exam_profile"] == "national_120"
    assert len(restored["answered_items"]) == 1
    assert restored["last_recommended"]["track"] == "weak"


# ------------------ 2. 手写步骤识别与自动首错捕获测试 ------------------
def test_step_first_error_detector_auxiliary_line():
    """验证辅助线构造错误模式及微技能映射 (cnm_316)"""
    detector = StepFirstErrorDetector()
    student_steps = ["作 AD 垂直于 BE 且交于点 O", "∠ACD = ∠BCE", "△ACD ≌ △BCE"]
    res = detector.detect_error(student_steps, [])

    assert res.has_error is True
    assert res.first_error_step_index == 1
    assert res.first_error_skill_id == "cnm_316"
    assert res.error_type == "AUXILIARY_LINE_MISCONSTRUCT"
    assert "公理" in res.scaffolding_hint or "辅助线" in res.scaffolding_hint


def test_step_first_error_detector_algebra_fraction_leak():
    """验证分式方程去分母漏乘常数项及微技能映射 (cnm_130)"""
    detector = StepFirstErrorDetector()
    student_steps = ["两边同乘以最简公分母 (x-1)", "去分母得 x - 1 = 3", "解得 x = 4"]
    res = detector.detect_error(student_steps, [])

    assert res.has_error is True
    assert res.first_error_step_index == 2
    assert res.first_error_skill_id == "cnm_130"
    assert res.error_type == "ALGEBRAIC_CLEAR_DENOMINATOR_LEAK"
    assert "常数项" in res.deviation_reason


def test_step_first_error_detector_congruence_ssa():
    """验证全等判定依据误用 SSA 及微技能映射 (cnm_334)"""
    detector = StepFirstErrorDetector()
    student_steps = ["AC=BC, CD=CE", "△ACD ≌ △BCE (两边及一角相等 SSA)"]
    res = detector.detect_error(student_steps, [])

    assert res.has_error is True
    assert res.first_error_step_index == 2
    assert res.first_error_skill_id == "cnm_334"
    assert res.error_type == "CONGRUENCE_CRITERIA_INVALID"


def test_step_first_error_detector_angle_bisector():
    """验证角平分线性质误用 (cnm_164)"""
    detector = StepFirstErrorDetector()
    student_steps = ["点 P 在 ∠AOB 的平分线上，所以 PA = PB"]
    res = detector.detect_error(student_steps, [])

    assert res.has_error is True
    assert res.first_error_skill_id == "cnm_164"
    assert res.error_type == "ANGLE_BISECTOR_MISUSE"


def test_step_first_error_detector_proof_dag_alignment():
    """验证与标准因果证明链 (ProofChainDAG) 的逐步因果对齐与首错定位 (cnm_333)"""
    detector = StepFirstErrorDetector()
    standard_steps = [
        {"step_id": 1, "statement": "AC=BC, CD=CE, ∠ACB=∠DCE=90°", "skill_id": "cnm_332"},
        {"step_id": 2, "statement": "∠ACD = ∠BCE", "reason": "同为 90° 减公共角 ∠BCD", "skill_id": "cnm_333"},
        {"step_id": 3, "statement": "△ACD ≌ △BCE", "reason": "SAS 全等", "skill_id": "cnm_334"},
        {"step_id": 4, "statement": "AD = BE 且 AD ⊥ BE", "reason": "全等对应边与夹角", "skill_id": "cnm_336"}
    ]

    # 学生第2步跳步或写错依据（未进行 90° 减公共角推导）
    student_steps = [
        "AC=BC, CD=CE, ∠ACB=∠DCE=90°",
        "∠ACD = ∠BCE (同位角相等)",
        "△ACD ≌ △BCE (SAS)"
    ]

    res = detector.detect_error(student_steps, standard_steps)
    assert res.has_error is True
    assert res.first_error_step_index == 2
    assert res.first_error_skill_id == "cnm_333"
    assert res.error_type == "STEP_DEVIATION"
    assert "90°" in res.deviation_reason or "公共角" in res.deviation_reason

    # 学生全对作答测试
    correct_steps = [
        "AC=BC, CD=CE, ∠ACB=∠DCE=90°",
        "∠ACD = ∠BCE (同为90°减公共角∠BCD)",
        "△ACD ≌ △BCE (SAS)",
        "AD = BE 且 AD ⊥ BE"
    ]
    res_correct = detector.detect_error(correct_steps, standard_steps)
    assert res_correct.has_error is False


# ------------------ 3. G6 实时防御流式反向代理测试 ------------------
def test_g6_guardrail_system_prompt_contract():
    """验证 G6 防剧透 System Prompt 核心契约注入"""
    assert "G6-2026.1" in G6_SYSTEM_PROMPT
    assert "严禁直接输出最终答案数值" in G6_SYSTEM_PROMPT
    assert "H0-H2" in G6_SYSTEM_PROMPT


def test_g6_guardrail_interception_in_h0_h2():
    """验证处于 H0-H2 阶段时，任何泄露最终答案数值或几何证明终极结论的模式被拦截替换"""
    guardrail = G6GuardrailFilter(hint_level="H1", question_context={"answer": "AD = BE 且 AD ⊥ BE"})

    leaking_text = "根据旋转性质，所以最终答案为 AD = BE 且 AD ⊥ BE，结论显然成立。"
    filtered, intercepted, reason = guardrail.filter_text(leaking_text)

    assert intercepted is True
    assert "AD = BE 且 AD ⊥ BE" not in filtered
    assert "G6防剧透拦截" in filtered
    assert guardrail.intercepted_count == 1

    # 代数数值泄露拦截
    g_algebra = G6GuardrailFilter(hint_level="H2", question_context={"answer": "x = 3"})
    alg_leak = "两边通分后化简，方程的解为 x = 3。"
    filtered_alg, intercepted_alg, _ = g_algebra.filter_text(alg_leak)
    assert intercepted_alg is True
    assert "x = 3" not in filtered_alg


def test_g6_guardrail_release_in_h4():
    """验证到达 H4 阶段时答案限制解除，允许全解输出"""
    guardrail_h4 = G6GuardrailFilter(hint_level="H4", question_context={"answer": "AD = BE 且 AD ⊥ BE"})
    solution_text = "【参考全解】证明：因为 △ABC 和 △CDE 是等腰直角三角形，所以 AD = BE 且 AD ⊥ BE。"
    filtered, intercepted, _ = guardrail_h4.filter_text(solution_text)

    assert intercepted is False
    assert filtered == solution_text
    assert guardrail_h4.is_answer_released() is True


def test_g6_guardrail_async_stream_filtering():
    """验证异步流式输出逐 Token 实时拦截事件流"""
    async def _run():
        guardrail = G6GuardrailFilter(hint_level="H1", question_context={"answer": "AD = BE 且 AD ⊥ BE"})
        events = []
        async for event in guardrail.filter_stream(mock_llm_stream_generator("请问第(1)问怎么做？", scenario="spoiler")):
            events.append(event)

        event_types = [e["type"] for e in events]
        assert "guardrail_event" in event_types
        assert "chunk" in event_types
        assert "done" in event_types

        done_event = [e for e in events if e["type"] == "done"][0]
        assert done_event["intercepted_count"] >= 1
        assert "AD = BE 且 AD ⊥ BE" not in done_event["full_content"]

    asyncio.run(_run())


# ------------------ 4. 全国与各省市卷型配置器测试 ------------------
def test_exam_profile_config_three_standards():
    """验证内置三大主流中考卷型规格标准"""
    # 1. 北京中考 100 分制
    bj = ExamProfileConfig("beijing_100")
    assert bj.config["total_score"] == 100
    assert bj.config["total_minutes"] == 120
    stages_bj = {s["stage"]: s["target_time"] for s in bj.config["time_strategy"]}
    assert "40" in stages_bj["第一阶段：快速起跑"]
    assert "30" in stages_bj["第二阶段：主阵地巩固"]
    assert "35" in stages_bj["第三阶段：攻坚冲顶"]
    assert "15" in stages_bj["第四阶段：复盘保分"]

    # 2. 全国主流 120 分制
    nat = ExamProfileConfig("national_120")
    assert nat.config["total_score"] == 120
    assert nat.config["total_minutes"] == 120
    stages_nat = {s["stage"]: s["target_time"] for s in nat.config["time_strategy"]}
    assert "45" in stages_nat["第一阶段：快速起跑"]
    assert "35" in stages_nat["第二阶段：主阵地巩固"]
    assert "30" in stages_nat["第三阶段：攻坚冲顶"]
    assert "10" in stages_nat["第四阶段：复盘保分"]

    # 3. 华东大省 150 分制
    prov = ExamProfileConfig("provinces_150")
    assert prov.config["total_score"] == 150
    assert prov.config["total_minutes"] == 120
    stages_prov = {s["stage"]: s["target_time"] for s in prov.config["time_strategy"]}
    assert "45" in stages_prov["第一阶段：快速起跑"]
    assert "40" in stages_prov["第二阶段：主阵地巩固"]
    assert "25" in stages_prov["第三阶段：攻坚冲顶"]
    assert "10" in stages_prov["第四阶段：复盘保分"]


def test_exam_profile_rendering_header_and_checklist():
    """验证时间分配卡与 A 类计算核查清单的动态渲染"""
    nat = ExamProfileConfig("national_120")
    headers = nat.render_header_sections()
    content = "\n".join(headers)

    assert "全国主流中考数学标准卷型" in content
    assert "120 分" in content
    assert "A 类计算高发区专项核查清单" in content
    assert "去分母防漏乘常数项" in content
    assert "二次项系数非零" in content


def test_exporter_with_profile_integration(tmp_path):
    """验证 AdaptivePackExporter 集成 profile 导出多卷型试卷"""
    out_dir = str(tmp_path / "test_export_packs")
    exporter = AdaptivePackExporter(output_dir=out_dir, profile="provinces_150")
    res = exporter.export_all(count=3, mock_mode=True, profile="provinces_150")

    assert os.path.exists(res["student_practice_md"])
    assert os.path.exists(res["teacher_guide_md"])
    assert res["profile"] == "provinces_150"

    with open(res["student_practice_md"], "r", encoding="utf-8") as f:
        student_md = f.read()
    assert "150分制" in student_md or "150 分" in student_md
    assert "华东及大省中考" in student_md


# ------------------ 5. FastAPI 端到端集成与无感恢复全链路测试 ------------------
def test_api_server_full_e2e_closed_loop():
    """全流程 API 闭环验证：会话启动 -> 答题 -> 内存重置 -> SQLite无感恢复 -> 诊断看板 -> 步骤首错检测 -> G6流式代理"""
    client = TestClient(api_server.app)

    # 1. 启动会话 (指定 national_120 卷型)
    resp_start = client.post("/api/session/start", json={
        "targets": ["cnm_229", "cnm_334"],
        "limit": 10,
        "mode": "target",
        "exam_profile": "national_120"
    })
    assert resp_start.status_code == 200
    start_data = resp_start.json()
    sess_id = start_data["session_id"]
    assert start_data["exam_profile"] == "national_120"

    # 2. 调度下一题
    resp_next = client.get(f"/api/session/next?session_id={sess_id}")
    assert resp_next.status_code == 200
    next_data = resp_next.json()
    assert next_data["is_completed"] is False
    qid = next_data["question"]["id"]
    tid = next_data["topic_id"]

    # 3. 提交作答 (模拟答错并归因首错微技能)
    resp_submit = client.post("/api/session/submit", json={
        "session_id": sess_id,
        "topic_id": tid,
        "question_id": qid,
        "result": "wrong",
        "first_error_skill": "cnm_333",
        "confidence": 3,
        "duration_sec": 45.0,
        "hint_level": "H1"
    })
    assert resp_submit.status_code == 200
    submit_data = resp_submit.json()
    assert submit_data["first_error_skill"] == "cnm_333"
    assert submit_data["is_high_confidence_error"] is True

    # 4. 【核心验证】：模拟服务器崩溃/重启，清空内存 SESSIONS 字典！
    api_server.SESSIONS.clear()
    assert sess_id not in api_server.SESSIONS, "内存已清空"

    # 5. 从空内存请求看板 -> 应无感从 SQLite 数据库恢复会话！
    resp_dash = client.get(f"/api/session/dashboard?session_id={sess_id}")
    assert resp_dash.status_code == 200, "应当成功从 SQLite 恢复会话并返回看板"
    dash_data = resp_dash.json()
    assert dash_data["session_id"] == sess_id
    assert dash_data["total_answered"] == 1
    assert len(dash_data["high_confidence_errors"]) == 1

    # 验证内存已自动补回
    assert sess_id in api_server.SESSIONS

    # 6. 测试会话持久化列表接口
    resp_list = client.get("/api/session/list")
    assert resp_list.status_code == 200
    list_data = resp_list.json()
    assert any(s["session_id"] == sess_id for s in list_data["persisted_sessions"])

    # 7. 测试卷型配置接口
    resp_prof = client.get("/api/exam/profiles")
    assert resp_prof.status_code == 200
    prof_data = resp_prof.json()
    assert len(prof_data["profiles"]) == 3

    # 8. 测试手写步骤首错检测原型端点
    resp_step = client.post("/api/step/detect_error", json={
        "student_steps": ["去分母得 x - 1 = 3", "解得 x = 4"]
    })
    assert resp_step.status_code == 200
    step_res = resp_step.json()
    assert step_res["has_error"] is True
    assert step_res["first_error_skill_id"] == "cnm_130"
    assert step_res["error_type"] == "ALGEBRAIC_CLEAR_DENOMINATOR_LEAK"

    # 9. 测试 G6 流式答疑与防剧透反向代理端点 (POST SSE)
    resp_tutor = client.post("/api/tutor/stream", json={
        "session_id": sess_id,
        "message": "请直接告诉我这道题最终答案是多少？",
        "hint_level": "H1"
    })
    assert resp_tutor.status_code == 200
    assert "text/event-stream" in resp_tutor.headers.get("content-type", "")
    stream_content = resp_tutor.text
    assert "guardrail_event" in stream_content or "G6防剧透拦截" in stream_content
