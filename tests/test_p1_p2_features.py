# -*- coding: utf-8 -*-
"""
test_p1_p2_features.py
专项自动化测试套件：全面覆盖 P1-2 隐私与擦除 API、P1-3 SymPy 代数步骤等价与首错归因、P2-1 RCT 预注册统计分析套件。
"""

import os
import sys
import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
ENGINE_DIR = os.path.join(PROJECT_ROOT, "engine")
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)
RESEARCH_DIR = os.path.join(PROJECT_ROOT, "research")
if RESEARCH_DIR not in sys.path:
    sys.path.insert(0, RESEARCH_DIR)

from engine.api_server import app, SESSIONS, DB_MANAGER
from engine.step_first_error_detector import StepFirstErrorDetector, AlgebraicEquivalenceChecker
from research.rct_simulation_and_analysis import RCTConfig, RCTSimulator, RCTAnalyzer, run_full_rct_simulation

client = TestClient(app)


# ==============================================================================
# 1. P1-2 监护人隐私知情同意与会话物理擦除 API 测试
# ==============================================================================
def test_privacy_consent_success_and_query():
    """测试监护人知情同意正常登记与查询审计"""
    session_id = "sess_privacy_test_001"
    payload = {
        "client_id": "client_test_guardian_01",
        "session_id": session_id,
        "guardian_name": "王同学监护人",
        "agreed_terms_version": "2026.1",
        "is_guardian_confirmed": True,
        "timestamp": "2026-11-10T12:00:00"
    }

    # 1. 提交知情同意
    res = client.post("/api/privacy/consent", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert data["data"]["is_guardian_confirmed"] is True

    # 2. 查询该客户端授权状态
    q_res = client.get(f"/api/privacy/consent?client_id=client_test_guardian_01")
    assert q_res.status_code == 200
    q_data = q_res.json()
    assert q_data["has_consent"] is True
    assert q_data["latest_consent"]["guardian_name"] == "王同学监护人"


def test_privacy_consent_rejected_when_not_confirmed():
    """测试未勾选监护人确认项时依法拦截 (400 Bad Request)"""
    payload = {
        "client_id": "client_test_guardian_02",
        "is_guardian_confirmed": False
    }
    res = client.post("/api/privacy/consent", json=payload)
    assert res.status_code == 400
    assert "不满十四周岁" in res.json()["detail"]


def test_session_physical_erase_flow():
    """测试一键物理擦除会话数据：彻底清理内存与 SQLite 数据库"""
    # 1. 创建真实自适应会话
    start_res = client.post("/api/session/start", json={
        "targets": ["cnm_229", "cnm_235"],
        "limit": 10,
        "mode": "target"
    })
    assert start_res.status_code == 200
    sess_id = start_res.json()["session_id"]

    # 确认会话已在内存和 DB 中建立
    assert sess_id in SESSIONS
    details_res = client.get(f"/api/session/{sess_id}")
    assert details_res.status_code == 200

    # 2. 模拟作答一条以产生流水
    client.post("/api/session/submit", json={
        "session_id": sess_id,
        "topic_id": "cnm_229",
        "question_id": "mock_q_01",
        "result": "correct"
    })

    # 3. 执行一键物理擦除
    erase_res = client.post("/api/privacy/erase", json={
        "session_id": sess_id,
        "erase_exported_files": True
    })
    assert erase_res.status_code == 200
    e_data = erase_res.json()
    assert e_data["status"] == "success"
    assert e_data["deleted_from_database"] is True

    # 4. 验证内存中已被 pop
    assert sess_id not in SESSIONS

    # 5. 再次查询详情，验证 SQLite 中已物理删除 (返回 404)
    check_res = client.get(f"/api/session/{sess_id}")
    assert check_res.status_code == 404

    # 6. 测试 DELETE /api/session/{session_id} 接口
    # 再次创建一个会话并用 DELETE 擦除
    s2 = client.post("/api/session/start", json={"limit": 5}).json()["session_id"]
    del_res = client.delete(f"/api/session/{s2}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "success"
    assert client.get(f"/api/session/{s2}").status_code == 404


# ==============================================================================
# 2. P1-3 SymPy 代数步骤等价与首错归因测试
# ==============================================================================
def test_algebraic_fraction_clear_denominator_leak():
    """测试分式方程去分母漏乘常数项精准归因 (cnm_130)"""
    checker = AlgebraicEquivalenceChecker()
    # 典型漏乘：x/(x-1) - 2 = 1/(x-1) => x - 2 = 1 (漏乘常数 2)
    res = checker.check_steps(r"\frac{x}{x-1} - 2 = \frac{1}{x-1}", "x - 2 = 1")
    assert res.is_equivalent is False
    assert res.error_type == "ALGEBRAIC_CLEAR_DENOMINATOR_LEAK"
    assert res.skill_id == "cnm_130"
    assert "最简公分母" in res.deviation_reason


def test_algebraic_transposition_sign_error():
    """测试一元一次方程移项未变号精准归因 (cnm_089)"""
    checker = AlgebraicEquivalenceChecker()
    # 典型移项未变号：3x - 5 = x + 1 => 3x + x = 1 + 5 (将 x 移至左边未变负号)
    res = checker.check_steps("3x - 5 = x + 1", "3x + x = 1 + 5")
    assert res.is_equivalent is False
    assert res.error_type == "ALGEBRAIC_TRANSPOSITION_SIGN_ERROR"
    assert res.skill_id == "cnm_089"
    assert "移项未变号" in res.deviation_reason


def test_algebraic_parenthesis_sign_error():
    """测试整式去括号负号分配错误精准归因 (cnm_088)"""
    checker = AlgebraicEquivalenceChecker()
    # 典型去括号漏变号：2 - (x - 3) => 2 - x - 3 (应为 2 - x + 3)
    res = checker.check_steps("2 - (x - 3)", "2 - x - 3")
    assert res.is_equivalent is False
    assert res.error_type == "ALGEBRAIC_PARENTHESIS_SIGN_ERROR"
    assert res.skill_id == "cnm_088"
    assert "去括号" in res.deviation_reason


def test_algebraic_equivalent_transformations():
    """测试正确代数变形的等价性确认 (is_equivalent=True)"""
    checker = AlgebraicEquivalenceChecker()
    # 1. 正确去分母
    r1 = checker.check_steps(r"\frac{x}{x-1} - 2 = \frac{1}{x-1}", "x - 2*(x - 1) = 1")
    assert r1.is_equivalent is True

    # 2. 正确移项
    r2 = checker.check_steps("3x - 5 = x + 1", "3x - x = 1 + 5")
    assert r2.is_equivalent is True

    # 3. 因式分解与展开恒等
    r3 = checker.check_steps("(x - 2)*(x + 2)", "x^2 - 4")
    assert r3.is_equivalent is True


def test_step_first_error_detector_algebraic_pipeline():
    """测试 StepFirstErrorDetector 整合代数与几何检测管线"""
    detector = StepFirstErrorDetector()

    # 代数多步输入：包含漏乘错误
    steps = [
        r"\frac{x}{x-1} - 2 = \frac{1}{x-1}",
        "x - 2 = 1",
        "x = 3"
    ]
    res = detector.detect_error(steps, [])
    assert res.has_error is True
    assert res.first_error_step_index == 2
    assert res.first_error_skill_id == "cnm_130"
    assert res.error_type == "ALGEBRAIC_CLEAR_DENOMINATOR_LEAK"


# ==============================================================================
# 3. P2-1 RCT 仿真模拟与统计分析套件测试
# ==============================================================================
def test_rct_simulator_generation():
    """测试 RCT 平行班仿真、基线能力分布与分层随机化配对"""
    cfg = RCTConfig(n_classes=2, students_per_class=30, random_seed=123)
    sim = RCTSimulator(cfg)
    cohort = sim.simulate_cohort()

    assert len(cohort) == 60
    treat = [s for s in cohort if s.group == "treatment"]
    ctrl = [s for s in cohort if s.group == "control"]
    assert len(treat) == 30
    assert len(ctrl) == 30

    # 验证基线平衡性
    analyzer = RCTAnalyzer(cohort)
    balance = analyzer.check_baseline_balance()
    assert abs(balance["standardized_mean_difference_smd"]) < 0.10
    assert balance["p_value"] > 0.05
    assert balance["is_baseline_balanced"] is True


def test_rct_analyzer_hedges_g_and_ancova():
    """测试 RCT 统计分析器：Hedges' g 效应量与 ANCOVA 协方差分析"""
    cfg = RCTConfig(n_classes=4, students_per_class=35, expected_hedges_g=0.20, random_seed=42)
    sim = RCTSimulator(cfg)
    cohort = sim.simulate_cohort()

    analyzer = RCTAnalyzer(cohort)
    hedges = analyzer.compute_hedges_g()
    ancova = analyzer.perform_ancova()
    retention = analyzer.perform_retention_analysis()

    # 1. 验证 Hedges' g 计算与置信区间
    assert "hedges_g" in hedges
    assert len(hedges["ci_95"]) == 2
    assert hedges["ci_95"][0] < hedges["hedges_g"] < hedges["ci_95"][1]

    # 2. 验证 ANCOVA 模型输出
    assert ancova["model"] == "ANCOVA: Y_post ~ Treatment + Y_pre"
    assert ancova["ancova_f_statistic"] > 0
    assert 0.0 <= ancova["ancova_p_value"] <= 1.0
    assert 0.0 <= ancova["partial_eta_squared"] <= 1.0
    assert ancova["coefficients"]["baseline_covariate_beta2"] > 0.5  # 前后测高度正相关

    # 3. 验证 4 周延迟后测抗遗忘率检验显著性
    assert retention["retention_advantage_pct"] > 5.0
    assert retention["p_value"] < 0.01
    assert retention["is_significant"] is True


def test_rct_full_simulation_pipeline():
    """测试一键运行完整 RCT 仿真并生成产物报告"""
    tmp_out = os.path.join(RESEARCH_DIR, "test_output")
    res = run_full_rct_simulation(output_dir=tmp_out)
    assert res is not None
    assert "ascii_dashboard" in res
    assert os.path.exists(os.path.join(tmp_out, "rct_simulation_results.json"))
    assert os.path.exists(os.path.join(tmp_out, "rct_simulation_report.md"))


# ==============================================================================
# 4. AST 语法树增强与几何推导错误归因专项测试 (行动项 4)
# ==============================================================================
def test_algebraic_factorization_cross_product_error():
    """测试一元二次方程十字相乘展开失误精准归因 (cnm_092)"""
    checker = AlgebraicEquivalenceChecker()
    # 典型错误：x^2 - 5x + 6 = 0 因式分解误写为 (x - 1)(x - 6) = 0 或 (x - 2)(x - 2) = 0
    res = checker.check_steps("x^2 - 5x + 6 = 0", "(x - 1)*(x - 6) = 0")
    assert res.is_equivalent is False
    assert res.error_type == "FACTORIZATION_CROSS_PRODUCT_ERROR"
    assert res.skill_id == "cnm_092"
    assert "十字相乘" in res.deviation_reason or "因式分解" in res.deviation_reason

    # 多步推导流水线检测
    detector = StepFirstErrorDetector()
    steps = [
        "x^2 - 5x + 6 = 0",
        "(x - 2)(x - 2) = 0",
        "x_1 = 2, x_2 = 2"
    ]
    det_res = detector.detect_error(steps, [])
    assert det_res.has_error is True
    assert det_res.first_error_step_index == 2
    assert det_res.error_type == "FACTORIZATION_CROSS_PRODUCT_ERROR"
    assert det_res.first_error_skill_id == "cnm_092"


def test_algebraic_completing_square_rhs_leak():
    """测试一元二次方程配方法等号右边漏加常数平方 (cnm_229)"""
    checker = AlgebraicEquivalenceChecker()
    # 1. 右边完全未加平方：x^2 + 6x = 7 => (x + 3)^2 = 7
    r1 = checker.check_steps("x^2 + 6x = 7", "(x + 3)^2 = 7")
    assert r1.is_equivalent is False
    assert r1.error_type == "COMPLETING_SQUARE_RHS_LEAK"
    assert r1.skill_id == "cnm_229"
    assert "漏加该常数项平方" in r1.deviation_reason

    # 2. 右边漏平方仅加了一半：x^2 + 6x = 7 => (x + 3)^2 = 10 (加了3未平方)
    r2 = checker.check_steps("x^2 + 6x = 7", "(x + 3)^2 = 10")
    assert r2.is_equivalent is False
    assert r2.error_type == "COMPLETING_SQUARE_RHS_LEAK"
    assert r2.skill_id == "cnm_229"
    assert "破坏了等式两边的恒等平衡" in r2.deviation_reason


def test_algebraic_completing_square_sign_error():
    """测试一元二次方程配方法符号写反 (cnm_229)"""
    checker = AlgebraicEquivalenceChecker()
    # 一次项为负但配方误写为加号：x^2 - 4x = 5 => (x + 2)^2 = 9
    res = checker.check_steps("x^2 - 4x = 5", "(x + 2)^2 = 9")
    assert res.is_equivalent is False
    assert res.error_type == "COMPLETING_SQUARE_SIGN_ERROR"
    assert res.skill_id == "cnm_229"
    assert "符号错误" in res.deviation_reason


def test_algebraic_quadratic_equivalent_transformations():
    """测试一元二次方程规范配方法与因式分解等价变形"""
    checker = AlgebraicEquivalenceChecker()
    # 规范配方：x^2 + 6x = 7 => (x + 3)^2 = 16
    r1 = checker.check_steps("x^2 + 6x = 7", "(x + 3)^2 = 16")
    assert r1.is_equivalent is True

    # 规范因式分解：x^2 - 5x + 6 = 0 => (x - 2)*(x - 3) = 0
    r2 = checker.check_steps("x^2 - 5x + 6 = 0", "(x - 2)*(x - 3) = 0")
    assert r2.is_equivalent is True


def test_geometry_parallel_interior_angles_error():
    """测试几何推导中同旁内角互补误写为相等的精准定位 (cnm_058)"""
    detector = StepFirstErrorDetector()
    steps = [
        "因为 AB // CD",
        "所以 ∠1 = ∠2 (同旁内角相等)",
        "又因为 ∠2 = 50°",
        "所以 ∠1 = 50°"
    ]
    res = detector.detect_error(steps, [])
    assert res.has_error is True
    assert res.first_error_step_index == 2
    assert res.error_type == "PARALLEL_INTERIOR_ANGLES_MISCONCEPTION"
    assert res.first_error_skill_id == "cnm_058"
    assert "互补" in res.deviation_reason


def test_geometry_similar_triangles_ratio_inversion():
    """测试几何推导中相似三角形对应边成比例颠倒/错位定位 (cnm_318)"""
    detector = StepFirstErrorDetector()
    steps = [
        "因为 △ABC ∽ △DEF",
        "所以 AB / DE = EF / BC",
        "因此 AB · BC = DE · EF"
    ]
    res = detector.detect_error(steps, [])
    assert res.has_error is True
    assert res.first_error_step_index == 2
    assert res.error_type == "SIMILAR_TRIANGLES_RATIO_MISMATCH"
    assert res.first_error_skill_id == "cnm_318"
    assert "颠倒" in res.deviation_reason or "错位" in res.deviation_reason


# ==============================================================================
# 5. 试卷分析器接口联通与自适应三件套导出测试 (行动项 3)
# ==============================================================================
def test_api_exam_analyzer_export_pack_integration(tmp_path):
    """测试 POST /api/exam-analyzer/export-pack 端点联通性（JSON载荷与文件上传双通道）"""
    sample_points = {
        "analysis_id": "test_exam_mock_001",
        "source_paper": "初二数学期末测试卷 (Mock)",
        "weak_points": [
            {
                "point_id": "EP_10",
                "taxonomy_skill_id": "cnm_229",
                "point_name": "一元二次方程配方法",
                "importance_score": 0.95,
                "error_rate": 0.65,
                "error_types": ["COMPLETING_SQUARE_RHS_LEAK"]
            },
            {
                "point_id": "EP_15",
                "taxonomy_skill_id": "cnm_058",
                "point_name": "平行线性质与同旁内角",
                "importance_score": 0.88,
                "error_rate": 0.50,
                "error_types": ["PARALLEL_INTERIOR_ANGLES_MISCONCEPTION"]
            }
        ]
    }

    # 1. 测试直接以 JSON 载荷方式请求
    out_dir_1 = str(tmp_path / "pack_json")
    res1 = client.post("/api/exam-analyzer/export-pack", json={
        "exam_points": sample_points,
        "output_dir": out_dir_1,
        "profile": "beijing_100"
    })
    assert res1.status_code == 200
    d1 = res1.json()
    assert d1["status"] == "success"
    assert len(d1["selected_questions"]) >= 2
    assert "student_practice_md" in d1["files"]
    assert "teacher_guide_md" in d1["files"]
    assert "student_dashboard_md" in d1["files"]
    assert os.path.exists(os.path.join(out_dir_1, "01_student_practice.md"))

    # 2. 测试以 multipart 文件上传方式请求
    import json
    json_bytes = json.dumps(sample_points, ensure_ascii=False).encode("utf-8")
    out_dir_2 = str(tmp_path / "pack_file")
    res2 = client.post(
        "/api/exam-analyzer/export-pack",
        files={"file": ("exam_points.json", json_bytes, "application/json")},
        data={"output_dir": out_dir_2, "profile": "beijing_100", "time_budget_minutes": "35"}
    )
    assert res2.status_code == 200
    d2 = res2.json()
    assert d2["status"] == "success"
    assert len(d2["selected_questions"]) >= 2
    assert "student_practice_md" in d2["files"]
    assert "teacher_guide_md" in d2["files"]
    assert "student_dashboard_md" in d2["files"]
    assert os.path.exists(os.path.join(out_dir_2, "01_student_practice.md"))

    # 3. 验证返回的增强字段：download_links 与直出 HTML 内容
    assert d2.get("time_budget_minutes") == 35
    assert "download_links" in d2
    assert "student_html" in d2["download_links"]
    assert "teacher_html" in d2["download_links"]
    assert "dashboard_html" in d2["download_links"]
    assert len(d2.get("student_html", "")) > 100
    assert len(d2.get("teacher_html", "")) > 100
    assert len(d2.get("dashboard_html", "")) > 100


def test_export_pack_download_and_security(tmp_path):
    """测试三件套产物安全下载端点与 Windows 路径遍历防御"""
    import json
    # 先生成一个临时产物
    sample_points = {
        "total_exam_points": 2,
        "chapters": [
            {
                "chapter_id": "11",
                "chapter_name": "全等三角形",
                "exam_points": [
                    {
                        "id": "ep_11_1",
                        "name": "SAS全等与倍长中线",
                        "chapter": "全等三角形",
                        "frequency": 2,
                        "keywords": {"knowledge": ["倍长中线", "SAS"], "technique": ["截长补短"]}
                    }
                ]
            }
        ]
    }
    out_dir = str(tmp_path / "pack_dl_test")
    res_gen = client.post("/api/exam-analyzer/export-pack", json={
        "exam_points": sample_points,
        "output_dir": out_dir,
        "profile": "beijing_100"
    })
    assert res_gen.status_code == 200
    pack_data = res_gen.json()
    dl_links = pack_data["download_links"]

    # 1. 正常下载测试：验证学生版 HTML
    dl_url = dl_links["student_html"]
    dl_res = client.get(dl_url)
    assert dl_res.status_code == 200
    assert "attachment" in dl_res.headers.get("content-disposition", "")
    assert "01_student_practice.html" in dl_res.headers.get("content-disposition", "")
    assert "中考数学" in dl_res.text

    # 验证学生版 Markdown 下载
    dl_md_url = dl_links["student_md"]
    dl_md_res = client.get(dl_md_url)
    assert dl_md_res.status_code == 200
    assert "01_student_practice.md" in dl_md_res.headers.get("content-disposition", "")
    assert len(dl_md_res.text) > 50

    # 2. 安全防护测试：路径遍历越权攻击拦截 (预期 403 Forbidden)
    malicious_paths = [
        "../../engine/api_server.py",
        "..\\..\\engine\\api_server.py",
        "../../../../Windows/System32/drivers/etc/hosts",
        "/etc/passwd",
        "C:\\Windows\\System32\\calc.exe"
    ]
    for bad_path in malicious_paths:
        sec_res = client.get(f"/api/export-pack/download?file={bad_path}")
        assert sec_res.status_code == 403
        assert "越权访问受限" in sec_res.json()["detail"]

    # 3. 边界测试：不存在的文件 (预期 404 Not Found)
    safe_non_exist = "output/non_existing_file_9999.html"
    res_404 = client.get(f"/api/export-pack/download?file={safe_non_exist}")
    assert res_404.status_code == 404
    assert "不存在" in res_404.json()["detail"]

    # 4. 边界测试：空参数 (预期 400 Bad Request)
    res_400 = client.get("/api/export-pack/download?file=")
    assert res_400.status_code == 400


def test_export_pack_default_dir_download():
    """测试在默认 output 目录下的生成与一键下载端点闭环"""
    sample_points = {
        "exam_points": [
            {"id": "p1", "name": "轴对称变换与角平分线", "chapter": "轴对称", "frequency": 1}
        ]
    }
    res = client.post("/api/exam-analyzer/export-pack", json={"exam_points": sample_points})
    assert res.status_code == 200
    data = res.json()
    assert "download_links" in data
    dl_url = data["download_links"]["student_html"]
    dl_res = client.get(dl_url)
    assert dl_res.status_code == 200
    assert "attachment" in dl_res.headers.get("content-disposition", "")
    assert "01_student_practice.html" in dl_res.headers.get("content-disposition", "")
    assert len(dl_res.text) > 100


def test_real_exam_points_json_e2e_flow():
    """测试真实试卷分析输出 exam_points.json 的端到端流转与直出三件套"""
    real_sample_path = os.path.join(
        os.path.dirname(PROJECT_ROOT),
        "八上数学期末", "数学试卷", "math-exam-analyzer", "output", "e2e_demo", "exam_points.json"
    )
    if os.path.exists(real_sample_path):
        with open(real_sample_path, "rb") as f:
            file_bytes = f.read()
        res = client.post(
            "/api/exam-analyzer/export-pack",
            files={"file": ("exam_points.json", file_bytes, "application/json")},
            data={"profile": "beijing_100", "time_budget_minutes": "35"}
        )
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "success"
        assert data["exam_points_count"] >= 4
        assert len(data["selected_questions"]) == 5
        assert data["time_budget_minutes"] == 35
        # 验证三件套所有文件的直接下载端点闭环
        for key in ["student_html", "teacher_html", "dashboard_html", "student_md", "teacher_md", "dashboard_md"]:
            assert key in data["download_links"]
            dl_res = client.get(data["download_links"][key])
            assert dl_res.status_code == 200
            assert "attachment" in dl_res.headers.get("content-disposition", "")




