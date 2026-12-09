# -*- coding: utf-8 -*-
"""
test_audit_remediation.py
外部只读审计所发现全部 P0/P1 缺陷的防回归自动化测试套件：
1. export_adaptive_packs.export_from_exam_analyzer 注解在 Python <= 3.13 立即求值下不报 NameError (Union)；
2. model_id=None 切片导出学生版/教师版/看板不崩溃，且 HTML 正确渲染 <img> 标签并指向真实存在的切图文件；
3. validate_slices.py --strict 必须使用真 jsonschema 引擎且返回 0 错；
4. 第 12 讲带手写批注 6 题已隔离出默认闭卷诊断池（allow_closed_book=False / status=draft）；
5. GET /api/session/next 默认闭卷态不泄露 answer/explanation/H4，POST /api/session/submit 后才返回答案与解析。
"""
import json
import os
import re
import subprocess
import sys
import typing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_export_from_exam_analyzer_type_hints_resolve_union():
    """等价验证 Python 3.12 导入期注解立即求值：Union 必须真实导入，不可仅靠 Python 3.14 PEP 649 掩盖。"""
    from engine.export_adaptive_packs import export_from_exam_analyzer

    hints = typing.get_type_hints(export_from_exam_analyzer)
    assert "exam_points_path" in hints


def test_export_adaptive_packs_handles_null_model_and_renders_html_images(tmp_path):
    """model_id=None 不崩溃，且导出的学生版与教师版 HTML 均将切图渲染为有效 <img> 标签。"""
    from engine.export_adaptive_packs import AdaptivePackExporter
    from engine.slice_repository import load_active_slices

    active = load_active_slices(str(DATA_DIR))
    null_model_with_fig = [
        it for it in active
        if it.get("model_id") is None and it.get("figures") and it.get("solution_figures")
    ]
    assert null_model_with_fig, "活跃池中应存在 model_id=None 且含切图的真实题目"
    sample_items = null_model_with_fig[:3]

    out_dir = tmp_path / "pack_out"
    exporter = AdaptivePackExporter(output_dir=str(out_dir), profile="beijing_100")
    res = exporter.export_all(items=sample_items, mock_mode=False)

    for key in ("student_practice_html", "teacher_guide_html"):
        html_path = Path(res[key])
        assert html_path.exists()
        html = html_path.read_text(encoding="utf-8")
        assert "![原题高清切片](" not in html, f"{key} 存在未渲染的 Markdown 题干图片语法"
        assert "![详解高清切片](" not in html, f"{key} 存在未渲染的 Markdown 详解图片语法"
        srcs = re.findall(r'<img[^>]+src="([^"]+)"', html)
        assert srcs, f"{key} 未生成任何 <img> 标签"
        for src in srcs:
            if not src.startswith(("http://", "https://", "data:", "file://")):
                resolved = (html_path.parent / src).resolve()
                assert resolved.exists(), f"{key} 中 <img> 路径不存在: {src} -> {resolved}"


def test_validate_slices_strict_uses_real_jsonschema_engine():
    """强制验证 validate_slices.py --strict 使用真 jsonschema 引擎且返回 0。"""
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "validate_slices.py"), "--strict"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.returncode == 0, f"validate_slices --strict 失败:\n{proc.stdout}\n{proc.stderr}"
    assert "[校验引擎] jsonschema" in proc.stdout, f"未走真 jsonschema 引擎:\n{proc.stdout}"
    assert "[结构] 错误 0 条" in proc.stdout


def test_lecture12_annotated_stems_isolated_from_closed_book_pool():
    """第 12 讲 6 题（尤其 s007）必须已隔离出闭卷诊断池，但保留于 v3 题库作教师参考。"""
    from engine.slice_repository import load_active_slices

    v3 = json.loads((DATA_DIR / "sliced_questions_v3.json").read_text(encoding="utf-8"))["items"]
    lec12 = [x for x in v3 if "668157c0_" in x["id"]]
    assert len(lec12) == 6
    for x in lec12:
        assert x["status"] == "draft", f"{x['id']} 应为 draft（教师参考），当前 {x['status']}"
        assert "annotated_stem_figure" in x["issues"]

    s007 = next(x for x in lec12 if x["id"].endswith("_s007"))
    assert s007["answer_final"] == "D"
    assert "解答题（每题" not in (s007.get("solution") or "")

    s006 = next(x for x in lec12 if x["id"].endswith("_s006"))
    assert "考点检测二" not in (s006.get("solution") or "")
    assert len(s006.get("solution_figures") or []) == 2

    closed_book_pool = load_active_slices(str(DATA_DIR), only_gradable=True, only_closed_book=True)
    assert not any("668157c0_" in it["id"] for it in closed_book_pool)


def test_api_session_next_closed_book_hides_answer_and_submit_reveals():
    """默认闭卷取题响应不得泄露 answer/explanation/H4 真实解答，提交作答后才返回。"""
    from engine.api_server import app

    client = TestClient(app)
    r_start = client.post("/api/session/start", json={"targets": ["cnm_229", "cnm_201"], "limit": 6, "mode": "sliced_mother"})
    assert r_start.status_code == 200
    sid = r_start.json()["session_id"]

    r_next = client.get(f"/api/session/next?session_id={sid}")
    assert r_next.status_code == 200
    body = r_next.json()
    assert body.get("closed_book") is True
    q = body["question"]
    assert "answer" not in q, "闭卷模式 /api/session/next 不得泄露 answer"
    assert "explanation" not in q, "闭卷模式 /api/session/next 不得泄露 explanation"
    assert "已隐藏终极解答" in (q.get("hints") or {}).get("H4", "")

    r_sub = client.post(
        "/api/session/submit",
        json={
            "session_id": sid,
            "topic_id": body["topic_id"],
            "question_id": q["id"],
            "result": "correct",
            "user_answer": "test",
            "confidence": 2,
            "duration_sec": 12.0,
        },
    )
    assert r_sub.status_code == 200
    sub_body = r_sub.json()
    assert "correct_answer" in sub_body
    assert "explanation" in sub_body
