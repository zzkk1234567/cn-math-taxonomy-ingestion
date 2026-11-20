# -*- coding: utf-8 -*-
"""
test_server_routes.py
端到端接口健康核验与页面静态资源可达性测试：
1. /api/health 健康返回 200 与 status=ok
2. /diagnose/adaptive.html 静态页面返回 200 OK 且包含配图容器与 H0-H4 阶梯微提示
3. /figures/ 与 /data/figures/ 静态路由可达性测试，验证配图返回 200 OK
"""
import os
import sys
import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine.api_server import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_api_health_endpoint(client):
    """测试 /api/health 健康检查返回 200"""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") in ("ok", "healthy")
    assert "engine" in data


def test_diagnose_adaptive_html_accessible(client):
    """测试 /diagnose/adaptive.html 页面可达，且包含配图与交互微提示容器"""
    response = client.get("/diagnose/adaptive.html")
    assert response.status_code == 200
    text = response.text
    # 验证配图容器存在
    assert "q-figure-container" in text
    assert "q-main-img" in text
    assert "btn-toggle-sol-fig" in text
    # 验证防剧透 H0-H4 提示按钮存在
    assert 'onclick="toggleHint(\'H0\')"' in text
    assert 'onclick="toggleHint(\'H4\')"' in text
    assert "按需解锁 · 未点击防剧透" in text


def test_figures_static_mount(client):
    """测试配图静态路由 /figures 与 /data/figures 正确挂载"""
    # 查找任意一张已有配图用于测试
    figures_dir = os.path.join(ROOT, "data", "figures")
    sample_file = None
    for root, dirs, files in os.walk(figures_dir):
        for f in files:
            if f.endswith((".png", ".jpg", ".svg")):
                rel_path = os.path.relpath(os.path.join(root, f), figures_dir).replace("\\", "/")
                sample_file = rel_path
                break
        if sample_file:
            break

    if sample_file:
        # 测试 /figures/{sample_file}
        r1 = client.get(f"/figures/{sample_file}")
        assert r1.status_code == 200
        assert len(r1.content) > 0

        # 测试 /data/figures/{sample_file}
        r2 = client.get(f"/data/figures/{sample_file}")
        assert r2.status_code == 200
        assert len(r2.content) > 0


def test_sensitive_data_not_exposed_statically(client):
    """测试敏感数据库与底层题库真值不可通过静态路由直接下载 (P1 安全加固)"""
    sensitive_paths = [
        "/data/sessions.db",
        "/data/questions.json",
        "/data/topics.json",
        "/data/dependencies.json"
    ]
    for path in sensitive_paths:
        res = client.get(path)
        assert res.status_code == 404, f"安全漏洞：底层敏感文件 {path} 可被静态匿名下载！"

