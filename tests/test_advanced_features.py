# -*- coding: utf-8 -*-
"""
test_advanced_features.py
高阶四大优化专项自动化测试套件：
1. 代数解法比较微任务库契约与校验测试
2. 考前全真模拟触发器与时间策略卡测试
3. G6 AI使用硬门禁(ai_assisted/H3阻断mastered)拦截规则测试
4. 家长与学生心智防线指引卡嵌入与导出验证测试
"""

import os
import sys
import json
import pytest
from typing import Dict, Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DATA_DIR = os.path.join(ROOT, "data")
V3_PATH = os.path.join(DATA_DIR, "sliced_questions_v3.json")
LEGACY_PATH = os.path.join(DATA_DIR, "sliced_mother_questions.json")
SLICED_PATH = V3_PATH if os.path.exists(V3_PATH) else LEGACY_PATH

from engine.diagnostic_engine import HybridDiagnosticEngine, Session
from engine.export_adaptive_packs import AdaptivePackExporter
from engine.api_server import app, AI_GUARDRAIL_CONTRACT, SubmitAnswerRequest


@pytest.fixture(scope="module")
def engine():
    return HybridDiagnosticEngine.from_data_dir(DATA_DIR, legacy_ancestor_inference=False)


@pytest.fixture(scope="module")
def exporter(tmp_path_factory):
    out_dir = str(tmp_path_factory.mktemp("adaptive_export_test"))
    return AdaptivePackExporter(output_dir=out_dir)


# -------------------------------------------------------------
# 1. 行动项 1：代数解法比较微任务库测试
# -------------------------------------------------------------
def test_algebra_micro_tasks_contract():
    """验证 10 道代数微任务切片全部满足契约规范"""
    assert os.path.exists(SLICED_PATH)
    with open(SLICED_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    items = data.get("items", [])
    assert len(items) >= 690

    algebra_items = [it for it in items if it.get("id", "").startswith("sliced_micro_algebra_")]
    assert len(algebra_items) == 10, f"应存在10道代数微任务，实际找到 {len(algebra_items)} 道"

    valid_var_types = {"conceptual", "procedural", "inverse", "integrated"}
    valid_difficulties = {"basic", "standard", "advanced"}
    required_hints = {"H0", "H1", "H2", "H3", "H4"}

    found_var_types = set()
    for item in algebra_items:
        qid = item["id"]
        # 限时 60 秒
        time_limit = item.get("time_limit_sec") or (item.get("legacy") or {}).get("time_limit_sec")
        assert time_limit == 60, f"{qid} time_limit_sec 必须为 60"
        # 变式类型与难度
        assert item.get("variation_type") in valid_var_types, f"{qid} 变式类型非法"
        found_var_types.add(item.get("variation_type"))
        assert item.get("difficulty") in valid_difficulties, f"{qid} 难度非法"
        # 微技能列表非空
        skills = item.get("skills") or (item.get("labels") or {}).get("skills")
        assert isinstance(skills, list) and len(skills) > 0, f"{qid} 缺少 skills"
        # 阶梯提示 H0-H4 完整
        hints = item.get("hints", {})
        assert set(hints.keys()) == required_hints, f"{qid} 必须具备完整 H0-H4 阶梯微提示"
        for hk in required_hints:
            assert len(hints[hk]) > 5, f"{qid} 的 {hk} 提示内容过短"
        # 题干需考查限时解法选择/表征互化
        assert "限时 60 秒" in item["prompt"], f"{qid} 题干必须明确标注限时60秒快速辨析"

    # 变式类型覆盖多样性
    assert len(found_var_types) >= 3, "代数微任务应覆盖多种变式类型(conceptual/procedural/inverse/integrated)"


# -------------------------------------------------------------
# 2. 行动项 2：全真模拟触发器与时间策略卡测试
# -------------------------------------------------------------
def test_mock_trigger_logic(exporter):
    """测试考前全真模拟触发器的双触发条件"""
    # 场景 1：弱项销项率达到 70% 触发
    res1 = exporter.check_mock_trigger(dashboard_data={"resolved_rate": 0.72}, days_to_exam=30)
    assert res1["is_mock"] is True
    assert "弱项销项率达标" in res1["trigger_reason"]

    # 场景 2：考前倒计时 <= 10 天触发
    res2 = exporter.check_mock_trigger(dashboard_data={"resolved_rate": 0.40}, days_to_exam=7)
    assert res2["is_mock"] is True
    assert "进入考前冲刺窗口期" in res2["trigger_reason"]

    # 场景 3：未达到门槛时不触发
    res3 = exporter.check_mock_trigger(dashboard_data={"resolved_rate": 0.55}, days_to_exam=25)
    assert res3["is_mock"] is False


def test_mock_header_cards_embedding(exporter):
    """测试激活全真模拟时，学生练习卷与导学案显著嵌入时间策略卡与A类计算核查清单"""
    sample_items = exporter.select_sample_items(5)

    # 1. 模拟模式生成
    student_mock_md = exporter.generate_student_markdown(sample_items, mock_mode=True)
    teacher_mock_md = exporter.generate_teacher_markdown(sample_items, mock_mode=True)

    # 检验时间分配卡核心字段
    assert "中考数学全真模拟实战时间分配与熔断策略卡" in student_mock_md
    assert "3分钟卡题熔断" in student_mock_md
    assert "≤ 40 分钟" in student_mock_md
    assert "中考数学全真模拟实战时间分配与熔断策略卡" in teacher_mock_md

    # 检验考前 5 分钟 A 类计算高发区清单
    assert "考前 5 分钟 A 类计算高发区专项核查清单" in student_mock_md
    assert "去括号与负号分配法则" in student_mock_md
    assert "分式方程去分母防漏乘常数项" in student_mock_md
    assert "二次项系数非零" in student_mock_md
    assert "根的判别式与求根公式负负得正" in student_mock_md

    assert "考前 5 分钟 A 类计算高发区专项核查清单" in teacher_mock_md

    # 2. 非模拟模式保持常规五段式卷头
    student_normal_md = exporter.generate_student_markdown(sample_items, mock_mode=False)
    assert "中考数学全真模拟实战时间分配与熔断策略卡" not in student_normal_md


# -------------------------------------------------------------
# 3. 行动项 3：代码级落实 G6 AI 使用门禁规则测试
# -------------------------------------------------------------
def test_g6_ai_assisted_blocks_mastered(engine):
    """若在 AI 辅助下 (ai_assisted=True) 答对，系统强制阻断 mastered，标记为 assisted"""
    sess = engine.create_session(targets=["cnm_221"], limit=5)

    # 首次答对，但开启 AI 辅助
    extra = {
        "qid": "test_q_g6_1",
        "confidence": 3,
        "ai_assisted": True,
        "hint_level": "H1"
    }
    updated_sess = engine.apply_answer(sess, topic_id="cnm_221", result="correct", extra=extra)

    status_obj = updated_sess.status.get("cnm_221", {})
    # 强制阻断进入 mastered 状态
    assert status_obj.get("s") != "mastered", "G6门禁失效：AI辅助答对不可进入 mastered"
    assert status_obj.get("s") == "assisted"
    assert status_obj.get("g6_blocked") is True

    # 微技能贝叶斯后验概率不得超过 0.65 (tentative 门槛)
    for sk in ["cnm_221"]:
        prob = updated_sess.skills_posterior.get(sk, 0.0)
        assert prob <= 0.65, f"微技能 {sk} 后验概率 {prob} 超过 0.65 门槛"


def test_g6_high_hint_blocks_mastered(engine):
    """若使用了 H3 或 H4 阶梯提示答对，即便未传 ai_assisted，系统强制阻断进入 mastered"""
    sess = engine.create_session(targets=["cnm_224"], limit=5)

    # 索取 H3 关键突破提示
    extra = {
        "qid": "test_q_g6_2",
        "confidence": 3,
        "ai_assisted": False,
        "hint_level": "H3"
    }
    updated_sess = engine.apply_answer(sess, topic_id="cnm_224", result="correct", extra=extra)

    status_obj = updated_sess.status.get("cnm_224", {})
    assert status_obj.get("s") != "mastered", "G6门禁失效：H3提示答对不可进入 mastered"
    assert status_obj.get("s") == "assisted"
    assert status_obj.get("g6_blocked") is True


def test_g6_independent_answer_grants_mastered(engine):
    """独立无高阶提示答对时，正常解锁 mastered 状态"""
    sess = engine.create_session(targets=["cnm_225"], limit=5)

    # 仅使用 H0 审题或 H1 条件挖掘，独立完成
    extra = {
        "qid": "test_q_g6_3",
        "confidence": 3,
        "ai_assisted": False,
        "hint_level": "H1"
    }
    updated_sess = engine.apply_answer(sess, topic_id="cnm_225", result="correct", extra=extra)

    status_obj = updated_sess.status.get("cnm_225", {})
    assert status_obj.get("s") == "mastered", "独立作答通过应正常获得 mastered 状态"


def test_g6_contract_and_remediation_guard(engine):
    """验证 G6 契约定义与 assisted 状态不可作为专项退出判据"""
    assert "G6-2026" in AI_GUARDRAIL_CONTRACT["version"]
    assert any("严禁直接输出最终解法与答案" in r for r in AI_GUARDRAIL_CONTRACT["rules"])
    assert any("仅允许输出 H1" in r for r in AI_GUARDRAIL_CONTRACT["rules"])

    sess = engine.create_session(targets=["cnm_221"], limit=5)
    # 模拟先做错一道题进入 weak
    sess = engine.apply_answer(sess, topic_id="cnm_221", result="wrong", extra={"qid": "q_err_1"})
    assert any(x.get("result") in ("wrong", "skip") for x in sess.attempts["cnm_221"])

    # 随后在 AI 辅助下答对
    sess = engine.apply_answer(sess, topic_id="cnm_221", result="correct", extra={"qid": "q_ai_corr", "ai_assisted": True})
    # 状态为 assisted，绝不可作为专项退出判据
    assert sess.status["cnm_221"]["s"] == "assisted"
    # 在三轨排程中，st(pid) != "mastered"，该节点仍然属于待巩固/待独立重测对象
    assert sess.status["cnm_221"]["s"] != "mastered"


# -------------------------------------------------------------
# 4. 行动项 4：家长与学生心智防线指引卡嵌入测试
# -------------------------------------------------------------
def test_mindset_protection_cards_in_dashboard(exporter):
    """测试学情追踪看板包含家长三不守则与学生考前心智保护线"""
    sample_items = exporter.select_sample_items(5)
    dash_md = exporter.generate_dashboard_markdown(sample_items)
    dash_html = exporter.convert_markdown_to_html(dash_md, "学情追踪看板测试")

    # 验证独立专栏标题
    assert "《考前冲刺减负与心理防护守则》" in dash_md
    assert "家长与学生心智防线指引卡" in dash_md

    # 验证家长“三不守则”
    assert "家长“三不守则”" in dash_md
    assert "不在旁监视讲题" in dash_md
    assert "不在错题时批评“粗心/笨”" in dash_md
    assert "答题期间手机远离书桌" in dash_md

    # 验证学生“考前 2-3 天心智保护线”
    assert "学生“考前 2-3 天心智保护线”" in dash_md
    assert "严禁考前突击做新难题怪题" in dash_md
    assert "每次仅做 5 分钟检索热身" in dash_md
    assert "保证每日 8 小时充足睡眠" in dash_md

    # 验证 HTML 版本同样完整呈现
    assert "《考前冲刺减负与心理防护守则》" in dash_html
    assert "三不守则" in dash_html
    assert "心智保护线" in dash_html
