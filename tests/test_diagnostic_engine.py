# -*- coding: utf-8 -*-
"""
test_diagnostic_engine.py
单元测试套件：验证 Python 版 NetworkX 认知诊断引擎。
涵盖：
1. 拓扑排序与祖先子图
2. Hard 优先于 Soft 的先修排序
3. 自适应单题推断与双题确认（Double-Wrong Confirmation）
4. 深度优先回溯根因（DFS Root-cause Tracing）
5. 题量上限限制
6. 旋转模型真实微技能（cnm_332~cnm_338）诊断回溯
"""

import os
import sys
import pytest

# 添加 engine 路径
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine.diagnostic_engine import DiagnosticEngine


def mk_topic(tid, external=False):
    return {
        "id": tid,
        "name": f"Topic_{tid}",
        "external": external,
        "diagnostic_question": None if external else {"question": f"Q_{tid}?", "answer": "1"}
    }


def make_small_graph():
    """
    构造测试小图：
      X(外部) <- F <- E <- C <---hard--- T
                 F <- D <---hard--- T
                 F <- B <---soft--- T
      Z 与 T 无关
    """
    topics = [
        mk_topic("X", external=True),
        mk_topic("F"),
        mk_topic("E"),
        mk_topic("C"),
        mk_topic("D"),
        mk_topic("B"),
        mk_topic("T"),
        mk_topic("Z"),
    ]
    deps = [
        {"topicId": "F", "prerequisiteId": "X", "strength": "hard", "reason": "F needs X"},
        {"topicId": "E", "prerequisiteId": "F", "strength": "hard", "reason": "E needs F"},
        {"topicId": "C", "prerequisiteId": "E", "strength": "hard", "reason": "C needs E"},
        {"topicId": "D", "prerequisiteId": "F", "strength": "hard", "reason": "D needs F"},
        {"topicId": "B", "prerequisiteId": "F", "strength": "hard", "reason": "B needs F"},
        {"topicId": "T", "prerequisiteId": "B", "strength": "soft", "reason": "T soft needs B"},
        {"topicId": "T", "prerequisiteId": "D", "strength": "hard", "reason": "T hard needs D"},
        {"topicId": "T", "prerequisiteId": "C", "strength": "hard", "reason": "T hard needs C"},
    ]
    # 给每个知识点准备 2 道题用于测试双题确认机制
    questions = []
    for t in ["F", "E", "C", "D", "B", "T", "Z"]:
        questions.append({
            "id": f"{t}_q1",
            "topicId": t,
            "difficulty": "standard",
            "type": "choice",
            "prompt": f"Q_{t}?",
            "answer": "1",
            "explanation": ""
        })
        questions.append({
            "id": f"{t}_q2",
            "topicId": t,
            "difficulty": "basic",
            "type": "choice",
            "prompt": f"Q_{t}_basic?",
            "answer": "1",
            "explanation": ""
        })
    return DiagnosticEngine(topics, deps, questions)


def test_ancestors_and_subgraph():
    engine = make_small_graph()
    anc_t = sorted(list(engine.ancestors("T")))
    assert anc_t == ["B", "C", "D", "E", "F", "X"]
    assert sorted(list(engine.ancestors("E"))) == ["F", "X"]
    assert sorted(list(engine.ancestors("X"))) == []

    sub = engine.subgraph(["T"])
    assert sorted(sub["nodes"]) == ["B", "C", "D", "E", "F", "T", "X"]
    # 拓扑序中 X 必须在 F 之前，F 必须在 E 之前，E 在 C 之前，C 在 T 之前
    nodes = sub["nodes"]
    assert nodes.index("X") < nodes.index("F")
    assert nodes.index("F") < nodes.index("E")
    assert nodes.index("E") < nodes.index("C")
    assert nodes.index("C") < nodes.index("T")


def test_prereq_hard_before_soft():
    engine = make_small_graph()
    # T 的先修中，C 和 D 是 hard，B 是 soft
    prereqs_t = [f"{p['id']}:{p['strength']}" for p in engine.prereqs["T"]]
    assert prereqs_t == ["C:hard", "D:hard", "B:soft"]


def test_first_question_is_target():
    engine = make_small_graph()
    session = engine.create_session(["T"])
    assert engine.next_question(session) == "T"


def test_correct_mastery_and_ancestor_inference():
    engine = make_small_graph()
    s = engine.create_session(["T"])
    s = engine.apply_answer(s, "T", "correct")
    assert engine.next_question(s) is None

    # T 及其所有祖先均被视为掌握
    for node in ["T", "B", "C", "D", "E", "F", "X"]:
        assert engine.status_of(s, node) == "mastered"
    assert s.status["T"]["src"] == "direct"
    assert s.status["F"]["src"] == "inferred"
    assert engine.status_of(s, "Z") == "unknown"

    summary = engine.summarize(s)
    assert summary["weak"] == []
    assert summary["roots"] == []
    assert summary["asked"] == 1


def test_double_wrong_and_dfs_backtrack():
    engine = make_small_graph()
    s = engine.create_session(["T"])

    # T 第1题错 -> 未下结论，继续出 T 的第2题
    s = engine.apply_answer(s, "T", "wrong")
    assert engine.next_question(s) == "T"
    assert engine.status_of(s, "T") == "unknown"

    # T 第2题也错 -> 双错确认薄弱，开始深度优先回溯先修，首选 C (hard)
    s = engine.apply_answer(s, "T", "wrong")
    assert engine.status_of(s, "T") == "weak"
    assert engine.next_question(s) == "C"

    # C 第1题对 -> C 及其祖先 (E, F, X) 全部推断为掌握
    s = engine.apply_answer(s, "C", "correct")
    assert engine.status_of(s, "C") == "mastered"
    assert engine.status_of(s, "E") == "mastered"
    assert engine.status_of(s, "F") == "mastered"

    # 栈中下一题是 D (hard)，而不是已掌握的 E
    assert engine.next_question(s) == "D"


def test_first_wrong_second_correct_shaky():
    engine = make_small_graph()
    s = engine.create_session(["T"])
    s = engine.apply_answer(s, "T", "wrong")
    s = engine.apply_answer(s, "T", "correct")  # 第2题作答正确 -> 不稳 shaky
    assert engine.status_of(s, "T") == "shaky"
    # 不稳不会向先修回溯
    assert engine.next_question(s) is None
    summary = engine.summarize(s)
    assert summary["shaky"] == ["T"]
    assert summary["weak"] == []


def test_limit_constraint():
    engine = make_small_graph()
    s = engine.create_session(["T"], limit=2)
    s = engine.apply_answer(s, "T", "wrong")
    s = engine.apply_answer(s, "T", "wrong")
    # 达到 limit=2，即使有先修待测也不再出题
    assert engine.next_question(s) is None
    summary = engine.summarize(s)
    assert summary["asked"] == 2
    assert summary["finished"] is True


def test_real_taxonomy_rotation_model_diagnosis():
    """针对真实入库的几何旋转模型与微技能进行端到端诊断测试"""
    data_dir = os.path.join(ROOT, "data")
    engine = DiagnosticEngine.from_data_dir(data_dir)

    # 测试目标：cnm_334（手拉手全等三角形判定与对应元素分析）
    assert "cnm_334" in engine.by_id
    sub = engine.subgraph(["cnm_334"])
    assert "cnm_333" in sub["nodes"]  # 识别共顶点等腰直角全等
    assert "cnm_332" in sub["nodes"]  # 识别共顶点等腰特征
    assert "cnm_123" in sub["nodes"]  # SAS 全等判定

    s = engine.create_session(["cnm_334"])
    # 考 cnm_334
    assert engine.next_question(s) == "cnm_334"
    s = engine.apply_answer(s, "cnm_334", "wrong")
    s = engine.apply_answer(s, "cnm_334", "wrong")

    # 双错确认后回溯至前置先修 cnm_333
    next_q = engine.next_question(s)
    assert next_q == "cnm_333"

    # 若 cnm_333 也双错
    s = engine.apply_answer(s, "cnm_333", "wrong")
    s = engine.apply_answer(s, "cnm_333", "wrong")
    # 回溯至 cnm_332
    assert engine.next_question(s) in ["cnm_332", "cnm_123"]

    # 若底层 cnm_332 正确，而 cnm_123 正确
    s = engine.apply_answer(s, "cnm_332", "correct")
    if engine.next_question(s) == "cnm_123":
        s = engine.apply_answer(s, "cnm_123", "correct")

    # 提取根因
    summary = engine.summarize(s)
    root_ids = [r["id"] for r in summary["roots"]]
    assert "cnm_333" in root_ids or "cnm_334" in root_ids
    print("真实微技能根因追溯结果:", summary["roots"])


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
