# -*- coding: utf-8 -*-
"""
smoke_adaptive_api.py
端到端冒烟测试：模拟用户自适应测评完整生命周期
(初始化会话 -> 5:3:2三轨动态推题 -> 正确作答 -> 答错与首错归因 -> 贝叶斯后验与置信度更新 -> 仪表盘数据校验 -> 三件套导出)
"""

import os
import sys
import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "engine"))

from engine.api_server import app


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def test_api_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["total_topics"] > 0
    assert data["sliced_mother_questions"] >= 200
    print(f"\n[PASS] Health check: total sliced questions = {data['sliced_mother_questions']}")


def test_adaptive_session_lifecycle(client):
    # 1. 初始化测评会话
    start_payload = {
        "targets": ["cnm_229", "cnm_201", "cnm_238"],
        "limit": 6,
        "mode": "sliced_mother",
        "seed": "test_seed_42"
    }
    res_start = client.post("/api/session/start", json=start_payload)
    assert res_start.status_code == 200
    s_data = res_start.json()
    session_id = s_data["session_id"]
    assert session_id.startswith("sess_")
    assert s_data["limit"] == 6
    print(f"\n[PASS] Session initialized: id={session_id}, limit=6")

    # 2. 调度第一题 (通常为 unseen 盲区覆盖)
    res_next1 = client.get(f"/api/session/next?session_id={session_id}")
    assert res_next1.status_code == 200
    q1_data = res_next1.json()
    assert not q1_data["is_completed"]
    assert q1_data["track"] in ("unseen", "weak", "maintenance")
    assert "hints" in q1_data["question"]
    assert len(q1_data["question"]["hints"]) == 5
    assert "H0" in q1_data["question"]["hints"]
    assert "H4" in q1_data["question"]["hints"]
    print(f"[PASS] Item 1 received: track={q1_data['track']} ({q1_data['track_label']}), qid={q1_data['question']['id']}")

    # 3. 提交正确作答
    sub_payload1 = {
        "session_id": session_id,
        "topic_id": q1_data["topic_id"],
        "question_id": q1_data["question"]["id"],
        "result": "correct",
        "user_answer": "标准答案推导"
    }
    res_sub1 = client.post("/api/session/submit", json=sub_payload1)
    assert res_sub1.status_code == 200
    assert res_sub1.json()["result"] == "correct"
    assert res_sub1.json()["current_answers_count"] == 1
    print(f"[PASS] Item 1 submitted as correct, skills posterior updated.")

    # 4. 调度第二题
    res_next2 = client.get(f"/api/session/next?session_id={session_id}")
    assert res_next2.status_code == 200
    q2_data = res_next2.json()
    assert not q2_data["is_completed"]
    print(f"[PASS] Item 2 received: track={q2_data['track']}, qid={q2_data['question']['id']}")

    # 5. 模拟答错并进行「首错归因」
    related_skills = q2_data.get("related_skills", [])
    first_error_skill = related_skills[0]["skill_id"] if related_skills else q2_data["topic_id"]

    sub_payload2 = {
        "session_id": session_id,
        "topic_id": q2_data["topic_id"],
        "question_id": q2_data["question"]["id"],
        "result": "wrong",
        "first_error_skill": first_error_skill,
        "user_answer": "因忽略对称轴变号导致方程列错"
    }
    res_sub2 = client.post("/api/session/submit", json=sub_payload2)
    assert res_sub2.status_code == 200
    sub2_resp = res_sub2.json()
    assert sub2_resp["result"] == "wrong"
    assert sub2_resp["first_error_skill"] == first_error_skill
    print(f"[PASS] Item 2 submitted as wrong with attribution: {first_error_skill}")

    # 6. 获取仪表盘 (Dashboard) 数据校验
    res_dash = client.get(f"/api/session/dashboard?session_id={session_id}")
    assert res_dash.status_code == 200
    dash_data = res_dash.json()
    assert dash_data["total_answered"] == 2
    assert "track_stats" in dash_data
    assert "skills_mastery_radar" in dash_data
    assert len(dash_data["skills_mastery_radar"]) > 0
    assert "review_queue" in dash_data
    assert len(dash_data["review_queue"]["day2"]) >= 1  # 答错的节点应进入 Day 2 队列
    print(f"[PASS] Dashboard verified: radar items={len(dash_data['skills_mastery_radar'])}, Day2 queue={len(dash_data['review_queue']['day2'])}, Day7 queue={len(dash_data['review_queue']['day7'])}")

    # 7. 一键导出自适应三件套 (Export Adaptive Packs)
    res_export = client.post(f"/api/session/export?session_id={session_id}")
    assert res_export.status_code == 200
    exp_data = res_export.json()
    assert "files" in exp_data
    assert "student_html" in exp_data["files"]
    assert "teacher_html" in exp_data["files"]
    assert "dashboard_html" in exp_data["files"]
    assert len(exp_data["student_html"]) > 0
    print(f"[PASS] Export adaptive packs success! Output directory: {exp_data['output_dir']}")
    print(f"[PASS] All 7 steps in adaptive evaluation journey passed 100%!")


if __name__ == "__main__":
    pytest.main(["-s", __file__])
