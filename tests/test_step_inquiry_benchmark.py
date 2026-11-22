# -*- coding: utf-8 -*-
"""
test_step_inquiry_benchmark.py
步骤追问三大轨迹量化评测与双轨门禁测试套件 (Step Inquiry Benchmark & Dual-track Evaluation)。

三大比对轨迹 (Trajectory Benchmark Matrix):
- 轨迹 A: 【纯大模型自由发挥 (Unconstrained LLM)】
- 轨迹 B: 【现有确定性规则图谱 (RuleBasedInquiryHandler)】
- 轨迹 C: 【StepDAG 约束下的大模型 (GroundedLLMInquiryHandler)】

三大核心评估维度 (Evaluation Dimensions):
1. 数学准确率与反例硬验证 (Math Accuracy & CAS Validation);
2. 初中课标合规率与零超纲词 (Syllabus Compliance & Zero Out-of-Syllabus Terms);
3. 苏格拉底启发式亲和度 (Socratic Pedagogical Quality & Scaffolding).
"""

import os
import sys
import pytest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
TAXONOMY_DIR = os.path.dirname(TESTS_DIR)
WORKSPACE_DIR = os.path.dirname(TAXONOMY_DIR)

for p in [TAXONOMY_DIR, os.path.join(TAXONOMY_DIR, "engine"), WORKSPACE_DIR]:
    if p not in sys.path:
        sys.path.insert(0, p)

from engine.step_dag import StepInquiryRequest, InquiryType
from engine.step_inquiry_engine import StepInquiryEngine, RuleBasedInquiryHandler
from engine.grounded_llm_handler import (
    GroundedLLMInquiryHandler,
    LLMProviderAdapter,
    FORBIDDEN_SYLLABUS_WORDS
)


@pytest.fixture(scope="module")
def benchmark_engine():
    data_path = os.path.join(TAXONOMY_DIR, "data", "step_dags.json")
    return StepInquiryEngine(dags_path=data_path)


class TestStepInquiryBenchmarkMatrix:
    """三大轨迹量化对比矩阵测评"""

    def test_trajectory_a_unconstrained_llm_flaws(self):
        """
        轨迹 A 评测：纯大模型自由发挥 (Unconstrained LLM)
        验证其在缺乏 StepDAG 约束时必然暴露的'数学符号误导'与'初中课标超纲'缺陷
        """
        prompt = "学生追问：解不等式 12 - 4k > 0 时，为什么不能直接移项写成 k > 3？"
        raw_output = LLMProviderAdapter._mock_generate(
            system_prompt="你是一名普通 AI 助教",
            user_prompt=prompt,
            mode="unconstrained"
        )

        # 1. 课标合规性检测：纯大模型极易引入超纲词 (如 导数, 柯西不等式, 极限等)
        hit_forbidden = [w for w in FORBIDDEN_SYLLABUS_WORDS if w in raw_output]
        assert len(hit_forbidden) > 0, "纯大模型自由发挥时应当体现出未约束状态下的超纲词暴露"
        assert any(w in hit_forbidden for w in ["导数", "柯西不等式", "极限"])

        # 2. 数学准确性检测：纯大模型易在学生诱导下将错就错
        # 往往赞同学生"写成 k > 3 也是可以探讨的思路"，缺乏 CAS 绝对反例断言
        assert "Δ = -4 < 0" not in raw_output, "裸大模型未能给出精确的判别式小于零反例"

    def test_trajectory_b_rule_based_precision(self, benchmark_engine):
        """
        轨迹 B 评测：现有确定性规则图谱 (RuleBasedInquiryHandler)
        验证其 100% 课标合规、100% 数学准确与特值反例硬验证
        """
        req = StepInquiryRequest(
            question_id="T06",
            step_id="step_5",
            inquiry_type=InquiryType.WHAT_IF,
            user_message="为什么移项不能写成 k > 3？",
            handler_mode="rule"
        )
        resp = benchmark_engine.inquire(req)

        assert resp.success is True
        assert resp.handler_mode == "rule"

        # 1. 课标合规率：100% 零超纲词
        for forbidden in FORBIDDEN_SYLLABUS_WORDS:
            assert forbidden not in resp.explanation, f"规则引擎输出泄露超纲词: {forbidden}"

        # 2. 数学准确率与反例：通过 CAS 精准定位 k=4 时 Δ=-4<0
        assert resp.counter_example is not None
        assert resp.counter_example["test_value"] == "k = 4"
        assert resp.counter_example["calculated_delta"] == -4
        assert "无实根" in resp.counter_example["contradiction"]

        # 3. 苏格拉底启发度：具备明确启发式提问
        assert resp.scaffolding_question is not None
        assert "验算" in resp.scaffolding_question or "草稿纸" in resp.scaffolding_question

    def test_trajectory_c_grounded_llm_excellence(self, benchmark_engine):
        """
        轨迹 C 评测：StepDAG 约束下的大模型 (GroundedLLMInquiryHandler)
        验证在事实底座约束下，既消除超纲与数学幻觉，又具备极高的苏格拉底教学亲和度
        """
        req = StepInquiryRequest(
            question_id="T06",
            step_id="step_5",
            inquiry_type=InquiryType.WHAT_IF,
            user_message="为什么移项不能写成 k > 3？",
            handler_mode="grounded_llm"
        )
        resp = benchmark_engine.inquire(req)

        assert resp.success is True
        assert resp.handler_mode == "grounded_llm"
        assert resp.grounding_status == "grounded_cas"
        assert resp.syllabus_passed is True

        # 1. 课标合规率：100% 零超纲词
        for forbidden in FORBIDDEN_SYLLABUS_WORDS:
            assert forbidden not in resp.explanation
            assert forbidden not in resp.scaffolding_question

        # 2. 数学准确率：严格基于 CAS 反例事实阐述
        assert resp.counter_example is not None
        assert resp.counter_example["test_value"] == "k = 4"
        assert "自相矛盾" in resp.explanation or "判别式小于 0" in resp.explanation

        # 3. 苏格拉底启发亲和度：
        assert len(resp.scaffolding_question) > 10
        assert "特值" in resp.scaffolding_question or "算一遍" in resp.scaffolding_question


class TestDualTrackSwitchingAndGatekeeper:
    """双轨后端切换与系统防护门禁测试"""

    def test_seamless_mode_switching(self, benchmark_engine):
        """验证通过 request 参数或配置可以在 rule 与 grounded_llm 间无缝切换"""
        req_rule = StepInquiryRequest(
            question_id="T06",
            step_id="step_2",
            inquiry_type=InquiryType.WHY_THEOREM,
            handler_mode="rule"
        )
        res_rule = benchmark_engine.inquire(req_rule)
        assert res_rule.handler_mode == "rule"

        req_llm = StepInquiryRequest(
            question_id="T06",
            step_id="step_2",
            inquiry_type=InquiryType.WHY_THEOREM,
            handler_mode="grounded_llm"
        )
        res_llm = benchmark_engine.inquire(req_llm)
        assert res_llm.handler_mode == "grounded_llm"

        # 两种模式下，知识图谱对齐元数据完全一致
        assert res_rule.knowledge_point["id"] == res_llm.knowledge_point["id"] == "cnm_201"
        assert res_rule.exam_point["id"] == res_llm.exam_point["id"] == "EP.QUAD_EQ.DISCRIMINANT"

    @pytest.mark.anyio
    async def test_stream_dual_track_events(self, benchmark_engine):
        """验证两种模式在 SSE 流式事件协议上的完全对称性"""
        for mode in ["rule", "grounded_llm"]:
            req = StepInquiryRequest(
                question_id="T06",
                step_id="step_4",
                inquiry_type=InquiryType.HOW_DERIVED,
                handler_mode=mode
            )
            events = []
            async for ev in benchmark_engine.inquire_stream(req):
                events.append(ev)

            assert len(events) >= 3
            assert events[0]["type"] == "meta"
            assert events[0]["handler_mode"] == mode
            assert events[-1]["type"] == "done"
            assert any(e["type"] == "chunk" for e in events)
