# -*- coding: utf-8 -*-
"""
test_step_inquiry.py
步骤级原理追问与因果推演系统自动化测试套件 (Test Step Inquiry Suite)。

测试覆盖：
1. StepDAG Schema 结构与拓扑无环依赖校验 (T06, T20, T24)；
2. 四大追问意图 (HOW_DERIVED, WHY_THEOREM, HOW_THINK, WHAT_IF) 同步与流式输出；
3. CAS 符号硬验证与特值反例生成 (T06 k=4 反例, T20 -8m 同号相加辨析, T24 45°等腰直角弦长系数2)；
4. FastAPI 端到端路由测试 (GET /api/tutor/step-dag/{qid}, POST /api/tutor/step-inquire)；
5. 异常输入与边界情况防御测试 (非法 step_id, 不存在题目等)。
"""

import os
import sys
import json
import pytest
from fastapi.testclient import TestClient

# 注入路径
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
TAXONOMY_DIR = os.path.dirname(TESTS_DIR)
WORKSPACE_DIR = os.path.dirname(TAXONOMY_DIR)

for p in [TAXONOMY_DIR, os.path.join(TAXONOMY_DIR, "engine"), WORKSPACE_DIR]:
    if p not in sys.path:
        sys.path.insert(0, p)

from engine.step_dag import StepDAG, StepNode, InquiryType, StepInquiryRequest, StepInquiryResponse
from engine.step_inquiry_engine import StepInquiryEngine
from engine.api_server import app


@pytest.fixture(scope="module")
def inquiry_engine():
    """获取初始化的 StepInquiryEngine 实例"""
    data_path = os.path.join(TAXONOMY_DIR, "data", "step_dags.json")
    assert os.path.exists(data_path), f"缺少 step_dags.json 文件: {data_path}"
    return StepInquiryEngine(dags_path=data_path)


@pytest.fixture(scope="module")
def api_client():
    """获取 FastAPI 测试客户端"""
    return TestClient(app)


# -----------------------------------------------------------------------------
# 1. StepDAG 结构契约与拓扑自洽性测试
# -----------------------------------------------------------------------------
class TestStepDAGTopologyAndContract:
    """StepDAG 拓扑无环与数据契约测试"""

    def test_dags_presence_and_topology(self, inquiry_engine):
        """验证全卷 13 道错题 (T06~T28) 100% 存在且因果拓扑严格无环"""
        required_qids = [
            "T06", "T08", "T16", "T19", "T20", "T21", 
            "T22", "T23", "T24", "T25", "T26", "T27", "T28"
        ]
        assert len(inquiry_engine.dags) >= 13, f"StepDAG 数量不足 13 道: {len(inquiry_engine.dags)}"
        for qid in required_qids:
            dag = inquiry_engine.get_dag(qid)
            assert dag is not None, f"题目 {qid} 缺失 StepDAG"
            assert len(dag.steps) >= 5, f"题目 {qid} 步骤节点过少: {len(dag.steps)}"
            
            # 拓扑校验
            is_valid, err = dag.validate_topology()
            assert is_valid is True, f"题目 {qid} 拓扑验证失败: {err}"
            assert dag.final_conclusion_step_id == dag.steps[-1].step_id

    def test_ancestor_causal_chain(self, inquiry_engine):
        """测试前置依赖递归追溯链"""
        dag = inquiry_engine.get_dag("T06")
        ancestors_step5 = dag.get_ancestors("step_5")
        # step_5 (12 > 4k) 应当追溯到 step_4, step_3, step_2, step_1
        ancestor_ids = [a.step_id for a in ancestors_step5]
        assert "step_4" in ancestor_ids
        assert "step_3" in ancestor_ids
        assert "step_1" in ancestor_ids

    def test_pedagogical_model_naming_compliance(self, inquiry_engine):
        """严格验证 0 处 MOD_ 内部模型泄露，必须为纯中文教学名称"""
        for qid, dag in inquiry_engine.dags.items():
            assert "MOD_" not in dag.model_name
            assert "model_" not in dag.model_name
            for step in dag.steps:
                if step.pedagogical_model:
                    assert "MOD_" not in step.pedagogical_model
                    assert "model_" not in step.pedagogical_model


# -----------------------------------------------------------------------------
# 2. 四大追问意图与 CAS 验证推演测试
# -----------------------------------------------------------------------------
class TestStepInquiryIntentsAndCAS:
    """四维意图与符号推演验证"""

    def test_how_derived_intent(self, inquiry_engine):
        """测试推导细化 (HOW_DERIVED) 展开原子微步"""
        req = StepInquiryRequest(
            question_id="T06",
            step_id="step_5",
            inquiry_type=InquiryType.HOW_DERIVED
        )
        resp = inquiry_engine.inquire(req)
        assert resp.success is True
        assert len(resp.sub_derivations) >= 3
        assert "12 - 4k > 0" in resp.explanation
        assert "12 > 4k" in resp.explanation
        assert resp.knowledge_point["id"] == "cnm_089"
        assert resp.exam_point["id"] == "EP.INEQUALITY.SOLVE"

    def test_why_theorem_intent(self, inquiry_engine):
        """测试定理依据 (WHY_THEOREM)"""
        req = StepInquiryRequest(
            question_id="T06",
            step_id="step_2",
            inquiry_type=InquiryType.WHY_THEOREM
        )
        resp = inquiry_engine.inquire(req)
        assert resp.success is True
        assert "判别式" in resp.theorem_justification or "Δ" in resp.theorem_justification
        assert "EP.QUAD_EQ.DISCRIMINANT" == resp.exam_point["id"]
        assert "cnm_201" == resp.knowledge_point["id"]

    def test_how_think_intent(self, inquiry_engine):
        """测试做题心法与思路启发 (HOW_THINK)"""
        req = StepInquiryRequest(
            question_id="T06",
            step_id="step_5",
            inquiry_type=InquiryType.HOW_THINK
        )
        resp = inquiry_engine.inquire(req)
        assert resp.success is True
        assert "正向移项法" in resp.explanation
        assert "草稿纸" in resp.scaffolding_question or "关键词" in resp.scaffolding_question

    def test_what_if_counter_example_t06(self, inquiry_engine):
        """测试反事实辩驳 (WHAT_IF)：T06 k=4 反例生成"""
        req = StepInquiryRequest(
            question_id="T06",
            step_id="step_5",
            inquiry_type=InquiryType.WHAT_IF,
            user_message="为什么移项不能写成 k > 3？"
        )
        resp = inquiry_engine.inquire(req)
        assert resp.success is True
        assert resp.counter_example is not None
        assert resp.counter_example["test_value"] == "k = 4"
        assert resp.counter_example["calculated_delta"] == -4
        assert "无实根" in resp.counter_example["contradiction"]
        assert "自相矛盾" in resp.explanation

    def test_what_if_counter_example_t20(self, inquiry_engine):
        """测试反事实辩驳 (WHAT_IF)：T20 -4m 与 -4m 抵消误区辨析"""
        req = StepInquiryRequest(
            question_id="T20",
            step_id="step_t20_3",
            inquiry_type=InquiryType.WHAT_IF,
            user_message="请问老师，-4m 和 -4m 不是正好抵消变成 0 吗？"
        )
        resp = inquiry_engine.inquire(req)
        assert resp.success is True
        assert resp.counter_example is not None
        assert "-8m" in resp.counter_example["correct_value"]
        assert "同号两数相加" in resp.explanation

    def test_what_if_counter_example_t24(self, inquiry_engine):
        """测试反事实辩驳 (WHAT_IF)：T24 45° 等腰直角弦长系数 2 辨析"""
        req = StepInquiryRequest(
            question_id="T24",
            step_id="step_t24_4",
            inquiry_type=InquiryType.WHAT_IF,
            user_message="为什么计算弦长平方时漏乘了系数 2？"
        )
        resp = inquiry_engine.inquire(req)
        assert resp.success is True
        assert resp.counter_example is not None
        assert "2*(1 + 4*k)" in resp.counter_example["correct_formula"] or "2*(x1 - x2)^2" in resp.counter_example["correct_formula"]

    @pytest.mark.anyio
    async def test_stream_generation(self, inquiry_engine):
        """测试异步 SSE 流式生成器"""
        req = StepInquiryRequest(
            question_id="T06",
            step_id="step_5",
            inquiry_type=InquiryType.HOW_DERIVED
        )
        events = []
        async for ev in inquiry_engine.inquire_stream(req):
            events.append(ev)

        assert len(events) >= 3
        assert events[0]["type"] == "meta"
        assert events[-1]["type"] == "done"
        assert any(e["type"] == "chunk" for e in events)


# -----------------------------------------------------------------------------
# 3. FastAPI 端到端 Web API 路由集成测试
# -----------------------------------------------------------------------------
class TestFastAPIStepInquiryRoutes:
    """Web API 路由与边界测试"""

    def test_get_step_dag_success(self, api_client):
        """测试 GET /api/tutor/step-dag/{question_id}"""
        resp = api_client.get("/api/tutor/step-dag/T06")
        assert resp.status_code == 200
        data = resp.json()
        assert data["question_id"] == "T06"
        assert len(data["steps"]) == 7

    def test_get_step_dag_not_found(self, api_client):
        """测试查询不存在的题目返回 404"""
        resp = api_client.get("/api/tutor/step-dag/NON_EXISTENT_QID")
        assert resp.status_code == 404
        assert "未找到题目" in resp.json()["detail"]

    def test_post_step_inquire_json(self, api_client):
        """测试 POST /api/tutor/step-inquire 标准 JSON 响应"""
        payload = {
            "question_id": "T06",
            "step_id": "step_5",
            "inquiry_type": "HOW_DERIVED",
            "user_message": "这步是怎么推导出来的？"
        }
        resp = api_client.post("/api/tutor/step-inquire", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["question_id"] == "T06"
        assert data["step_id"] == "step_5"
        assert "正向移项" in data["explanation"] or "12 > 4k" in data["explanation"]

    def test_post_step_inquire_stream(self, api_client):
        """测试 POST /api/tutor/step-inquire?stream=true SSE 流式响应"""
        payload = {
            "question_id": "T06",
            "step_id": "step_5",
            "inquiry_type": "WHY_THEOREM",
            "user_message": "这里用了什么定理？"
        }
        resp = api_client.post("/api/tutor/step-inquire?stream=true", json=payload)
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]
        text = resp.text
        assert "data: " in text
        assert '"type": "meta"' in text
        assert '"type": "done"' in text

    def test_invalid_step_id_graceful_handling(self, api_client):
        """测试传入无效 step_id 时的优雅降级响应"""
        payload = {
            "question_id": "T06",
            "step_id": "step_invalid_999",
            "inquiry_type": "HOW_DERIVED"
        }
        resp = api_client.post("/api/tutor/step-inquire", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is False
        assert "不存在步骤编号" in data["explanation"]


# -----------------------------------------------------------------------------
# 4. 几何辅助线推荐策略 (GeometricModelReasoner 动力总成) 专项测试
# -----------------------------------------------------------------------------
class TestGeometricModelAuxiliaryLineRecommendation:
    """几何辅助线感知、CAS 驱动推演与双轨载荷富集测试"""

    def test_t27_step1_three_perpendiculars_how_think_rule(self, inquiry_engine):
        """测试追问 T27 step_1 (一线三垂直与直角旋转) 的 HOW_THINK"""
        req = StepInquiryRequest(
            question_id="T27",
            step_id="step_1",
            inquiry_type=InquiryType.HOW_THINK,
            user_message="遇到这种90度旋转怎么能想到做辅助线？"
        )
        resp = inquiry_engine.inquire(req)
        assert resp.success is True
        assert resp.geometric_model_recommendation is not None
        rec = resp.geometric_model_recommendation
        assert rec["model_type"] == "three_perpendiculars"
        assert rec["rule_identifier"] == "OneLineThreePerpendicularsRule"
        assert "一线三垂直" in rec["model_name"]
        assert rec["congruence_criterion"] == "角角边 (AAS)"
        assert "垂线" in rec["auxiliary_line_action"]
        assert "AAS" in rec["transformation_motive"]
        assert len(rec["construction_steps"]) >= 3
        assert rec["cas_deduction"]["is_verified"] is True
        # 验证说明正文中渲染了辅助线推荐块
        assert "【几何辅助线启发与模型推荐】" in resp.explanation
        assert "一线三垂直/K字型全等相似模型" in resp.explanation
        assert "同角的余角相等" in resp.explanation

    def test_t27_step4_double_length_median_how_think_rule(self, inquiry_engine):
        """测试追问 T27 step_4 (倍长中线与中点旋转) 的 HOW_THINK"""
        req = StepInquiryRequest(
            question_id="T27",
            step_id="step_4",
            inquiry_type=InquiryType.HOW_THINK,
            user_message="看到中点为什么能想到倍长？"
        )
        resp = inquiry_engine.inquire(req)
        assert resp.success is True
        assert resp.geometric_model_recommendation is not None
        rec = resp.geometric_model_recommendation
        assert rec["model_type"] == "double_length_median"
        assert rec["rule_identifier"] == "DoubleLengthMedianRule"
        assert "倍长中线" in rec["model_name"]
        assert rec["congruence_criterion"] == "边角边 (SAS)"
        assert "倍长" in rec["auxiliary_line_action"]
        assert "SAS" in rec["transformation_motive"]
        assert len(rec["construction_steps"]) >= 3
        assert rec["cas_deduction"]["is_verified"] is True
        # 验证正文结构化包含口诀与推演
        assert "【几何辅助线启发与模型推荐】" in resp.explanation
        assert "倍长中线与中心对称模型" in resp.explanation
        assert "平行四边形" in resp.explanation
        assert "遇中线，倍长看" in resp.explanation

    def test_t27_grounded_llm_mode_dual_track(self, inquiry_engine):
        """测试大模型模式 (grounded_llm) 下双轨协同：注入事实底座与生成点拨"""
        # 测试一线三垂直步骤
        req_perp = StepInquiryRequest(
            question_id="T27",
            step_id="step_1",
            inquiry_type=InquiryType.HOW_THINK,
            handler_mode="grounded_llm"
        )
        resp_perp = inquiry_engine.inquire(req_perp)
        assert resp_perp.success is True
        assert resp_perp.handler_mode == "grounded_llm"
        assert resp_perp.geometric_model_recommendation is not None
        assert resp_perp.geometric_model_recommendation["model_type"] == "three_perpendiculars"
        assert "一线三垂直" in resp_perp.explanation

        # 测试倍长中线步骤
        req_med = StepInquiryRequest(
            question_id="T27",
            step_id="step_4",
            inquiry_type=InquiryType.HOW_THINK,
            handler_mode="grounded_llm"
        )
        resp_med = inquiry_engine.inquire(req_med)
        assert resp_med.success is True
        assert resp_med.handler_mode == "grounded_llm"
        assert resp_med.geometric_model_recommendation is not None
        assert resp_med.geometric_model_recommendation["model_type"] == "double_length_median"
        assert "倍长中线" in resp_med.explanation

    def test_t27_how_derived_intent_geometric_enrichment(self, inquiry_engine):
        """测试推导展开 (HOW_DERIVED) 同样富集几何辅助线指导"""
        req = StepInquiryRequest(
            question_id="T27",
            step_id="step_2",
            inquiry_type=InquiryType.HOW_DERIVED
        )
        resp = inquiry_engine.inquire(req)
        assert resp.success is True
        assert resp.geometric_model_recommendation is not None
        assert "【几何辅助线启发与模型推荐】" in resp.explanation

    def test_fastapi_t27_geometric_recommendation_endpoint(self, api_client):
        """测试 Web API 路由返回中带完整几何辅助线推荐载荷"""
        payload = {
            "question_id": "T27",
            "step_id": "step_4",
            "inquiry_type": "HOW_THINK",
            "user_message": "中点模型怎么想到的？"
        }
        resp = api_client.post("/api/tutor/step-inquire", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert "geometric_model_recommendation" in data
        assert data["geometric_model_recommendation"]["model_type"] == "double_length_median"
        assert "遇中线，倍长看" in data["geometric_model_recommendation"]["pedagogical_tip"]

