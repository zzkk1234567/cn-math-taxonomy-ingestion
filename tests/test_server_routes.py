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
import json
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
    # 验证双通道笔迹擦除交互面板与视图切换按钮
    assert "ink-tools-panel" in text
    assert "switchInkView('original')" in text
    assert "switchInkView('clean_red')" in text
    assert "switchInkView('clean_black')" in text
    assert "switchInkView('blank')" in text
    assert "downloadCurrentInkView()" in text
    assert "ink-drop-zone" in text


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


def test_ink_status_endpoint(client):
    """测试 /api/ink/status 端点返回就绪状态与支持模式"""
    res = client.get("/api/ink/status")
    assert res.status_code == 200
    data = res.json()
    assert data["ready"] is True
    assert "supported_modes" in data
    assert set(["red", "black", "dual"]).issubset(set(data["supported_modes"]))


def test_ink_separate_api_modes(client):
    """测试 /api/ink/separate 针对红笔、黑笔手写及双通道模式分离"""
    import io
    import base64
    import numpy as np
    from PIL import Image

    # 构造合成测试图像: 白底 (255, 255, 255)，50x50
    # 包含:
    # 1. 印刷黑线: y=25, x=5..45, 灰度 (20, 20, 20)
    # 2. 红色批改: y=10..15, x=10..15, 纯红 (230, 20, 20)
    # 3. 黑笔手写: y=35..40, x=30..35, 深灰 (70, 70, 70)
    arr = np.full((50, 50, 3), 255, dtype=np.uint8)
    arr[25, 5:45] = [20, 20, 20]     # 印刷横线
    arr[10:16, 10:16] = [230, 20, 20] # 红色勾叉
    arr[35:41, 30:36] = [70, 70, 70]  # 学生手写作答

    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    b64_str = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")

    # 1. 测试 red 模式
    r_red = client.post("/api/ink/separate", json={"image_base64": b64_str, "mode": "red"})
    assert r_red.status_code == 200
    d_red = r_red.json()
    assert d_red["success"] is True
    assert d_red["mode"] == "red"
    assert d_red["clean_image"].startswith("data:image/png;base64,")
    assert d_red["red_image"].startswith("data:image/png;base64,")
    assert d_red["stats"]["red_pixels"] > 0

    # 2. 测试 black 模式
    r_black = client.post("/api/ink/separate", json={"image_base64": b64_str, "mode": "black"})
    assert r_black.status_code == 200
    d_black = r_black.json()
    assert d_black["success"] is True
    assert d_black["mode"] == "black"
    assert d_black["clean_image"].startswith("data:image/png;base64,")
    assert d_black["black_image"].startswith("data:image/png;base64,")
    assert d_black["stats"]["handwriting_pixels"] > 0

    # 3. 测试 dual 双通道纯净空白重练模式
    r_dual = client.post("/api/ink/separate", json={"image_base64": b64_str, "mode": "dual"})
    assert r_dual.status_code == 200
    d_dual = r_dual.json()
    assert d_dual["success"] is True
    assert d_dual["mode"] == "dual"
    assert d_dual["clean_image"].startswith("data:image/png;base64,")
    assert d_dual["red_image"].startswith("data:image/png;base64,")
    assert d_dual["black_image"].startswith("data:image/png;base64,")
    assert d_dual["stats"]["red_pixels"] > 0
    assert d_dual["stats"]["handwriting_pixels"] > 0
    assert "processing_time_ms" in d_dual


def test_ink_separate_api_validation(client):
    """测试 /api/ink/separate 异常输入参数校验与拦截"""
    # 1. 既无 image_base64 也无 image_path
    res1 = client.post("/api/ink/separate", json={"mode": "dual"})
    assert res1.status_code == 400

    # 2. 不支持的分离模式
    res2 = client.post("/api/ink/separate", json={"image_base64": "invalid_base64", "mode": "magic"})
    assert res2.status_code == 400
    assert "不支持的分离模式" in res2.json()["detail"]

    # 3. 损坏的 base64 字符串
    res3 = client.post("/api/ink/separate", json={"image_base64": "not_an_image", "mode": "red"})
    assert res3.status_code == 400

    # 4. 不存在的图片路径
    res4 = client.post("/api/ink/separate", json={"image_path": "/figures/non_existent_img.png", "mode": "dual"})
    assert res4.status_code == 404


def test_ink_separate_api_real_figure_path(client):
    """测试 /api/ink/separate 支持使用服务器本地 /figures/ 相对路径直接执行分离"""
    figures_dir = os.path.join(ROOT, "data", "figures")
    sample_rel = None
    for root, dirs, files in os.walk(figures_dir):
        for f in files:
            if f.endswith((".png", ".jpg")):
                sample_rel = os.path.relpath(os.path.join(root, f), figures_dir).replace("\\", "/")
                break
        if sample_rel:
            break

    if sample_rel:
        res = client.post("/api/ink/separate", json={"image_path": f"/figures/{sample_rel}", "mode": "dual"})
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["clean_image"].startswith("data:image/png;base64,")
        assert "image_size" in data["stats"]


def test_socratic_drawer_geometric_guidance_ui_contract(client):
    """
    测试苏格拉底追问抽屉（Socratic Drawer）前端接入几何辅助线推荐卡片与高亮徽章的 UI 契约：
    1. 页面包含高亮彩色徽章样式 (socratic-model-badge, badge-three-perpendiculars, badge-double-median)；
    2. 页面包含几何辅助线动态指南卡片四大结构化模块 (geom-action-box, geom-motive-box, geom-steps-box, geom-tip-banner)；
    3. 页面包含核心组件函数 (renderSocraticModelBadge, renderGeometricGuidanceCard, getGeometricModelMeta)；
    4. 追问接口在标准与流式（SSE）下返回的几何模型载荷与前端契约字段完全匹配。
    """
    resp = client.get("/diagnose/adaptive.html")
    assert resp.status_code == 200
    html = resp.text

    # 1. 验证徽章样式与卡片结构 class
    assert "socratic-model-badge" in html
    assert "badge-three-perpendiculars" in html
    assert "badge-double-median" in html
    assert "geom-guidance-card" in html
    assert "geom-action-box" in html
    assert "geom-motive-box" in html
    assert "geom-steps-box" in html
    assert "geom-tip-banner" in html

    # 2. 验证前端 JS 契约组件函数
    assert "renderSocraticModelBadge" in html
    assert "renderGeometricGuidanceCard" in html
    assert "getGeometricModelMeta" in html
    assert "text/event-stream" in html

    # 3. 验证端到端接口返回契约（T27 一线三垂直与倍长中线）
    # 3a. 标准 JSON
    res_t27_perp = client.post("/api/tutor/step-inquire", json={
        "question_id": "T27",
        "step_id": "step_1",
        "inquiry_type": "HOW_DERIVED"
    })
    assert res_t27_perp.status_code == 200
    data_perp = res_t27_perp.json()
    assert data_perp["success"] is True
    rec_perp = data_perp.get("geometric_model_recommendation")
    assert rec_perp is not None
    assert rec_perp["model_type"] == "three_perpendiculars"
    assert "auxiliary_line_action" in rec_perp
    assert "transformation_motive" in rec_perp
    assert "construction_steps" in rec_perp
    assert "pedagogical_tip" in rec_perp

    # 3b. SSE 流式首包验证
    res_stream = client.post("/api/tutor/step-inquire?stream=true", json={
        "question_id": "T27",
        "step_id": "step_4",
        "inquiry_type": "HOW_DERIVED"
    })
    assert res_stream.status_code == 200
    assert "text/event-stream" in res_stream.headers.get("content-type", "")

    # 解析 SSE 首包的 meta 事件
    lines = res_stream.text.split("\n")
    meta_event = None
    for line in lines:
        if line.startswith("data:"):
            payload = json.loads(line[5:].strip())
            if payload.get("type") == "meta":
                meta_event = payload
                break

    assert meta_event is not None
    rec_med = meta_event.get("geometric_model_recommendation")
    assert rec_med is not None
    assert rec_med["model_type"] == "double_length_median"
    assert "倍长中线" in rec_med["model_name"]
    assert "auxiliary_line_action" in rec_med
    assert "transformation_motive" in rec_med




