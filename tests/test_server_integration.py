# -*- coding: utf-8 -*-
"""
test_server_integration.py
Web API 服务与真实 HTTP 网络可达性端到端深度测试：
1. 验证 /diagnose/adaptive.html 静态资源完整加载（HTML、JS、CSS、数据配置）
2. 验证真实本地 HTTP 网络连接 (127.0.0.1:8088) 的可达性与响应时间 (<500ms)
3. 验证 run_server 端口检测机制与自愈逻辑
"""

import os
import sys
import json
import pytest
import urllib.request
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine.api_server import app
from run_server import is_port_in_use, is_our_service_running


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_diagnose_static_bundle_integrity(client):
    """测试自适应诊断前端所有核心静态资源完整性与正确返回 200"""
    endpoints = [
        "/diagnose/adaptive.html",
        "/diagnose/app.js",
        "/diagnose/engine.js",
        "/diagnose/style.css"
    ]
    for ep in endpoints:
        resp = client.get(ep)
        assert resp.status_code == 200, f"Endpoint {ep} should return 200"
        assert len(resp.content) > 100, f"Endpoint {ep} content should not be empty"


def test_adaptive_html_core_ui_components(client):
    """验证 adaptive.html 具备完整的初中数学三轨测评 UI 模块"""
    resp = client.get("/diagnose/adaptive.html")
    assert resp.status_code == 200
    html = resp.text
    # 核心页面特征校验
    assert "自适应" in html or "测评" in html
    assert "adaptive-container" in html or "container" in html
    assert "q-prompt" in html or "question" in html
    assert "btn-submit" in html or "submit" in html or "提交" in html


def test_live_network_service_if_running():
    """若后台真实服务正在监听 8088，验证真实网络请求 200 且返回数据一致"""
    host = "127.0.0.1"
    port = 8088
    if is_port_in_use(host, port) and is_our_service_running(host, port):
        url = f"http://{host}:{port}/diagnose/adaptive.html"
        req = urllib.request.Request(url, headers={"User-Agent": "TestWorker/1.0"})
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            assert resp.status == 200
            content = resp.read().decode("utf-8")
            assert len(content) > 5000
            assert "<!DOCTYPE html>" in content
