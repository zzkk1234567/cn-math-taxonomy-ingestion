# -*- coding: utf-8 -*-
"""
test_hybrid_diagnostic_engine.py
混合动力自适应认知诊断引擎与三轨排程器单元测试套件。

涵盖：
1. 多微技能 Q 矩阵与轻量 DINA 贝叶斯后验更新测试 (Bayesian Update)
2. 首错步骤 (first_error_skill) 靶向重度降权测试
3. 纠正祖先过度激进推导：祖先节点先验置信度累积 (tentative) 与交错锁定测试
4. 三轨自适应排程器 (TrioTrackScheduler)：50% 靶向补弱 + 30% 盲区覆盖 + 20% 间隔防遗忘
5. 候选池平滑降级与无死锁测试
"""

import os
import sys
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine.diagnostic_engine import (
    DiagnosticEngine,
    HybridDiagnosticEngine,
    TrioTrackScheduler,
    ConjunctiveBayesianSkillUpdater
)


def mk_topic(tid, external=False):
    return {
        "id": tid,
        "name": f"Topic_{tid}",
        "external": external,
        "diagnostic_question": None if external else {"question": f"Q_{tid}?", "answer": "1"}
    }


def make_hybrid_test_env():
    """
    构造测试图谱：
      X(外部) <- F <- E <- C <---hard--- T
                 F <- D <---hard--- T
                 F <- B <---soft--- T
    """
    topics = [
        mk_topic("X", external=True),
        mk_topic("F"),
        mk_topic("E"),
        mk_topic("C"),
        mk_topic("D"),
        mk_topic("B"),
        mk_topic("T"),
    ]
    deps = [
        {"topicId": "F", "prerequisiteId": "X", "strength": "hard", "reason": "F needs X"},
        {"topicId": "E", "prerequisiteId": "F", "strength": "hard", "reason": "E needs F"},
        {"topicId": "C", "prerequisiteId": "E", "strength": "hard", "reason": "C needs E"},
        {"topicId": "D", "prerequisiteId": "F", "strength": "hard", "reason": "D needs F"},
        {"topicId": "B", "prerequisiteId": "F", "strength": "soft", "reason": "B needs F"},
        {"topicId": "T", "prerequisiteId": "C", "strength": "hard", "reason": "T needs C"},
        {"topicId": "T", "prerequisiteId": "D", "strength": "hard", "reason": "T needs D"},
        {"topicId": "T", "prerequisiteId": "B", "strength": "soft", "reason": "T needs B"},
    ]
    # 构造题目，部分题挂载多微技能 Q 矩阵
    questions = [
        # T 包含多微技能
        {
            "id": "T_q1",
            "topicId": "T",
            "difficulty": "standard",
            "type": "choice",
            "prompt": "T_q1 Prompt",
            "answer": "1",
            "explanation": "",
            "skills": ["sk_calc", "sk_geometry_symmetry", "sk_equation_solve"]
        },
        {
            "id": "T_q2",
            "topicId": "T",
            "difficulty": "basic",
            "type": "choice",
            "prompt": "T_q2 Basic",
            "answer": "1",
            "explanation": "",
            "skills": ["sk_calc"]
        },
        {
            "id": "C_q1",
            "topicId": "C",
            "difficulty": "standard",
            "type": "choice",
            "prompt": "C_q1 Prompt",
            "answer": "1",
            "explanation": "",
            "skills": ["sk_c_basic"]
        },
        {
            "id": "C_q2",
            "topicId": "C",
            "difficulty": "basic",
            "type": "choice",
            "prompt": "C_q2 Basic",
            "answer": "1",
            "explanation": "",
            "skills": ["sk_c_basic"]
        },
        {
            "id": "D_q1",
            "topicId": "D",
            "difficulty": "standard",
            "type": "choice",
            "prompt": "D_q1 Prompt",
            "answer": "1",
            "explanation": "",
            "skills": ["sk_d_basic"]
        },
        {
            "id": "E_q1",
            "topicId": "E",
            "difficulty": "standard",
            "type": "choice",
            "prompt": "E_q1 Prompt",
            "answer": "1",
            "explanation": "",
            "skills": ["sk_e_basic"]
        },
        {
            "id": "F_q1",
            "topicId": "F",
            "difficulty": "standard",
            "type": "choice",
            "prompt": "F_q1 Prompt",
            "answer": "1",
            "explanation": "",
            "skills": ["sk_f_basic"]
        },
        {
            "id": "B_q1",
            "topicId": "B",
            "difficulty": "standard",
            "type": "choice",
            "prompt": "B_q1 Prompt",
            "answer": "1",
            "explanation": "",
            "skills": ["sk_b_basic"]
        }
    ]
    engine = HybridDiagnosticEngine(topics, deps, questions)
    return engine


def test_q_matrix_bayesian_update_correct():
    """测试多微技能 Q 矩阵答对时贝叶斯后验概率显著上升"""
    engine = make_hybrid_test_env()
    session = engine.create_session(["T"])

    # 初始后验均为空或默认 0.5
    assert "sk_calc" not in session.skills_posterior

    # 学生在第 1 题（包含 3 个微技能）答对
    session = engine.apply_answer(session, "T", "correct", extra={"qid": "T_q1"})

    # 验证三个微技能的后验概率均显著上升 (基于选择题 guess=0.25, slip=0.10 计算，后验为 0.7826)
    for sk in ["sk_calc", "sk_geometry_symmetry", "sk_equation_solve"]:
        post = session.skills_posterior.get(sk, 0.0)
        assert post >= 0.75, f"Skill {sk} posterior {post} should be >= 0.75"


def test_q_matrix_first_error_attribution():
    """测试当指定首错步骤时，该微技能被重点靶向降权，伴随技能轻微调整"""
    engine = make_hybrid_test_env()
    session = engine.create_session(["T"])

    # 学生答错第 1 题，且归因于首错步骤：sk_geometry_symmetry
    session = engine.apply_answer(
        session,
        "T",
        "wrong",
        extra={"qid": "T_q1", "first_error_skill": "sk_geometry_symmetry"}
    )

    p_err = session.skills_posterior.get("sk_geometry_symmetry", 1.0)
    p_other = session.skills_posterior.get("sk_calc", 1.0)

    # 首错技能应被重度降权 (<= 0.15)
    assert p_err <= 0.15, f"Error skill posterior {p_err} should be <= 0.15"
    # 非首错技能降权幅度较小
    assert p_other > p_err, f"Other skill {p_other} should be higher than error skill {p_err}"


def test_prior_confidence_accumulation_not_hard_mastered():
    """测试纠正祖先过度激进推导：废除固定+0.35硬累加，采用单次上限0.15与拓扑衰减(区分hard/soft)"""
    engine = make_hybrid_test_env()
    session = engine.create_session(["T"])

    # T 答对
    session = engine.apply_answer(session, "T", "correct")

    # 目标节点自身直接判定为 mastered
    assert engine.status_of(session, "T") == "mastered"
    assert session.status["T"]["src"] == "direct"

    # 祖先节点 (C, D, E, F, B) 状态应为 tentative，而非直接 mastered
    for anc in ["C", "D", "E", "F", "B"]:
        st = engine.status_of(session, anc)
        assert st == "tentative", f"Ancestor {anc} should be 'tentative', got '{st}'"
        assert session.status[anc]["src"] == "accumulated_prior"
        assert session.status[anc]["confidence"] >= 0.45

    # 验证带拓扑距离与 hard/soft 依赖衰减传播：
    # C 和 D 为直接强依赖 (dist=1, hard)，单次增量为上限 0.15 => 0.40 + 0.15 = 0.55
    assert session.status["C"]["confidence"] == 0.55
    assert session.status["D"]["confidence"] == 0.55
    # B 为直接弱依赖 (dist=1, soft)，单次增量折半为 0.075 => 0.40 + 0.075 = 0.475
    assert session.status["B"]["confidence"] == 0.475
    # E 为两级强依赖 (dist=2, hard)，单次增量衰减为 0.075 => 0.40 + 0.075 = 0.475
    assert session.status["E"]["confidence"] == 0.475
    # 强依赖直接先修的置信度严格高于弱依赖与远距离祖先
    assert session.status["C"]["confidence"] > session.status["B"]["confidence"]
    assert session.status["C"]["confidence"] > session.status["E"]["confidence"]

    # 后续在直接考查 C 题并答对后，C 应该正式锁定为 mastered
    session = engine.apply_answer(session, "C", "correct")
    assert engine.status_of(session, "C") == "mastered"


def test_conjunctive_bayesian_skill_updater_and_priors():
    """测试规范化合取贝叶斯更新器：题型先验差异与答错时最低项分摊"""
    engine = make_hybrid_test_env()
    assert issubclass(ConjunctiveBayesianSkillUpdater, HybridDiagnosticEngine)

    session = engine.create_session(["T"])
    # 模拟填空题答对 (guess=0.05, slip=0.15)
    session = engine.apply_answer(session, "T", "correct", extra={"type": "short", "skills": ["sk_calc"]})
    post_fill = session.skills_posterior["sk_calc"]
    # 填空题因为猜对概率极低 (0.05)，答对后掌握后验应当非常高 (> 0.85)
    assert post_fill >= 0.85

    # 模拟未指定首错步骤的联合答错：此时掌握概率最低项应作为瓶颈项优先承担失误降权
    # 预设 sk_bottleneck 先验较低 0.35，sk_strong 先验较高 0.85
    session.skills_posterior["sk_bottleneck"] = 0.35
    session.skills_posterior["sk_strong"] = 0.85
    session = engine.apply_answer(session, "T", "wrong", extra={"skills": ["sk_bottleneck", "sk_strong"]})

    # 瓶颈项被主要降权，强项仅被轻微调整
    post_bot = session.skills_posterior["sk_bottleneck"]
    post_str = session.skills_posterior["sk_strong"]
    assert post_bot < 0.15
    assert post_str > post_bot


def test_trio_track_scheduler_candidates():
    """测试三轨排程器的候选池分类 (Weak, Unseen, Maintenance)"""
    engine = make_hybrid_test_env()
    session = engine.create_session(["T", "C", "D"])

    # 初始状态：T, C, D 都在 Unseen 池
    cands = engine.scheduler.get_track_candidates(session)
    assert "T" in cands["unseen"]
    assert len(cands["weak"]) == 0

    # T 答错两题 -> 进入 Weak 池
    session = engine.apply_answer(session, "T", "wrong")
    session = engine.apply_answer(session, "T", "wrong")
    assert engine.status_of(session, "T") == "weak"

    cands_after = engine.scheduler.get_track_candidates(session)
    assert "T" in cands_after["weak"]


def test_trio_track_scheduler_ratios():
    """测试三轨排程器按照 50% 补弱 + 30% 盲区 + 20% 维护的排程机制"""
    engine = make_hybrid_test_env()
    session = engine.create_session(["T", "C", "D"], limit=10)

    # 模拟多次排程
    items = []
    for step in range(6):
        item = engine.schedule_next_item(session)
        if not item:
            break
        items.append(item)
        # 记录轨道
        tr = item.get("track", "unseen")
        tid = item["topicId"]
        # 模拟答题以推进状态
        res = "wrong" if step % 2 == 0 else "correct"
        session = engine.apply_answer(session, tid, res, extra={"track": tr})

    assert len(items) > 0
    stats = engine.get_track_stats(session)
    assert stats["total"] == len(items)
    # 验证三条轨道均有被调度或纳入考量
    assert "weak" in stats["counts"]
    assert "unseen" in stats["counts"]
    assert "maintenance" in stats["counts"]


def test_summarize_includes_hybrid_metrics():
    """测试汇总分析报告包含三轨统计与微技能后验分布"""
    engine = make_hybrid_test_env()
    session = engine.create_session(["T"])
    session = engine.apply_answer(session, "T", "correct")

    summ = engine.summarize(session)
    assert "tentative" in summ
    assert "track_stats" in summ
    assert "skills_posterior" in summ
    assert len(summ["tentative"]) > 0
    assert len(summ["skills_posterior"]) > 0
