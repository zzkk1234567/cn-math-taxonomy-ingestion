# -*- coding: utf-8 -*-
"""
test_phase3_intelligence.py
Phase 3 · P2 深度智能化演进专项回归测试套件 (GATE-18)：
  1. 真实 SymPy CAS 纯题干独立求解验算（不读取 solution，验证 wp_verify_01_cas.json 与 v3 晋升）；
  2. 独立无答案盲解协议（验证 prepare 严格剥离答案/解析，验证 wp_verify_02_blind.json 晋升）；
  3. 零 generic_hints 与 G6 防剧透/零超纲门禁（活跃池 generic_hints == 0）；
  4. 25 题 StepDAG 覆盖（保留 13 错题 + 12 大高频压轴母题，拓扑无环 + 知识点合法 + 四大追问意图）。
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SCRIPTS = os.path.join(ROOT, "scripts")
for p in (ROOT, os.path.join(ROOT, "engine"), SCRIPTS):
    if p not in sys.path:
        sys.path.insert(0, p)

import slice_second_pass as ssp
import wp8b_cas_verify_slices as cas
import wp9_build_targeted_hints as wp9
from engine.step_dag import InquiryType, StepInquiryRequest
from engine.step_inquiry_engine import StepInquiryEngine


def _load_v3():
    with open(os.path.join(DATA, "sliced_questions_v3.json"), "r", encoding="utf-8") as fh:
        return json.load(fh)


def test_cas_independent_solver_and_v3_promotion():
    # 1. 纯题干独立求解端到端断言（绝不传入 solution）
    pred_num, _ = cas.solve_prompt_independently(
        "已知 x^{2}-x=3，则代数式 (x+1)(x-1)+x(x-2) 的值为 5 ．",
        options=None,
        answer_type="numeric",
    )
    assert pred_num == "5"

    pred_disc, _ = cas.solve_prompt_independently(
        "若关于x的一元二次方程 (a+1)x^{2}+(a+1)x+1=0 有两个相等的实数根，则实数a的值为 ____．",
        options=None,
        answer_type="numeric",
    )
    assert pred_disc == "3"

    pred_ch, _ = cas.solve_prompt_independently(
        "已知 x^{2}-3x-12=0，则代数式 -3x^{2}+9x+5 的值是（ ）",
        options=[
            {"key": "A", "text": "31"},
            {"key": "B", "text": "-31"},
            {"key": "C", "text": "41"},
            {"key": "D", "text": "-41"},
        ],
        answer_type="choice",
    )
    assert pred_ch == "B"

    # 2. 验证 wp_verify_01_cas.json 补丁在 v3 中真实晋升为 verified + cas_verified
    cas_patch_path = os.path.join(DATA, "slice_verify", "wp_verify_01_cas.json")
    assert os.path.exists(cas_patch_path)
    with open(cas_patch_path, "r", encoding="utf-8") as fh:
        cas_doc = json.load(fh)
    vers = cas_doc.get("verifications", [])
    assert len(vers) >= 15, f"CAS 独立验算通过数不足 15: {len(vers)}"

    v3_by_id = {x["id"]: x for x in _load_v3()["items"]}
    for v in vers:
        item = v3_by_id[v["id"]]
        assert item["status"] == "verified", f"{v['id']} 未晋升 verified"
        assert (item.get("verify") or {}).get("method") in ("cas_verified", "manual")


def test_slice_second_pass_strips_spoilers_and_promotes_blind_verified(tmp_path, monkeypatch):
    # 1. 在临时目录调用 prepare 验证盲测包严格剥离敏感答案与解析字段（不依赖本地缓存目录）
    monkeypatch.setattr(ssp, "OUT_DIR", str(tmp_path))
    assert ssp.cmd_prepare(chunk=10, text_only=True, prefix="ci") == 0
    blind_file = tmp_path / "blind_ci_01.json"
    assert blind_file.exists()
    with open(blind_file, "r", encoding="utf-8") as fh:
        blind_items = json.load(fh)
    assert len(blind_items) > 0
    forbidden_keys = {"answer_final", "answer_raw", "solution", "verify", "hints"}
    for b in blind_items:
        assert not (set(b.keys()) & forbidden_keys), f"盲测包泄露字段: {set(b.keys()) & forbidden_keys}"

    # 额外校验题干尾随泄漏答案遮蔽逻辑
    masked = ssp.mask_prompt("已知方程的值为 5 ．")
    assert "5" not in masked and "____．" in masked

    # 2. 验证 wp_verify_02_blind.json 中一致条目在 v3 全部晋升 verified
    blind_patch_path = os.path.join(DATA, "slice_verify", "wp_verify_02_blind.json")
    assert os.path.exists(blind_patch_path)
    with open(blind_patch_path, "r", encoding="utf-8") as fh:
        bdoc = json.load(fh)
    vers = bdoc.get("verifications", [])
    assert len(vers) >= 20

    v3_by_id = {x["id"]: x for x in _load_v3()["items"]}
    for v in vers:
        item = v3_by_id[v["id"]]
        assert item["status"] == "verified"
        assert (item.get("verify") or {}).get("method") in ("blind_verified", "cas_verified", "manual")


def test_zero_active_generic_hints_and_g6_compliance():
    v3 = _load_v3()
    active = [x for x in v3["items"] if x["status"] in ("usable", "verified")]
    generic = [x["id"] for x in active if "generic_hints" in (x.get("issues") or [])]
    assert len(generic) == 0, f"活跃池仍残留 {len(generic)} 道 generic_hints: {generic[:5]}"

    hints_patch_path = os.path.join(DATA, "slice_hints", "wp9_targeted_hints.json")
    assert os.path.exists(hints_patch_path)
    with open(hints_patch_path, "r", encoding="utf-8") as fh:
        hdoc = json.load(fh)
    assert len(hdoc.get("hints", [])) >= 895

    for e in hdoc["hints"]:
        joined = "\n".join(e["set"]["hints"].values())
        assert not re.search(r"故选|【答案】|正确答案为", joined), f"{e['id']} 提示存在剧透"
        assert "MOD_" not in joined and "model_" not in joined
        for fw in wp9.FORBIDDEN_WORDS:
            assert fw not in joined, f"{e['id']} 含超纲词 {fw}"


def test_step_dags_25_coverage_topology_and_four_intents():
    eng = StepInquiryEngine(dags_path=os.path.join(DATA, "step_dags.json"))
    assert len(eng.dags) == 25, f"预期 25 道 StepDAG，实际 {len(eng.dags)}"

    with open(os.path.join(DATA, "topics.json"), "r", encoding="utf-8") as fh:
        topic_ids = {t["id"] for t in json.load(fh) if isinstance(t, dict) and "id" in t}

    new_12 = [
        "sliced_bjzk_2017_q26", "sliced_bjzk_2017_q24", "sliced_bjzk_2017_q23",
        "sliced_bjzk_2017_q22", "sliced_bjmid_dc_5fz_q27", "mother_hb_p068",
        "sliced_mc_gd_e1_1", "sliced_t19_ex2_sub3", "sliced_t29_ex3_sub3",
        "sliced_t09_ex18_sub3", "mother_hb_p062", "sliced_mc_hbg_e1_1",
    ]
    for qid in new_12:
        dag = eng.get_dag(qid)
        assert dag is not None, f"缺少压轴母题 StepDAG: {qid}"
        ok, err = dag.validate_topology()
        assert ok is True, f"{qid} 拓扑校验失败: {err}"
        assert len(dag.steps) >= 5
        assert "MOD_" not in dag.model_name and "model_" not in dag.model_name
        for st in dag.steps:
            assert st.knowledge_point_id in topic_ids, f"{qid}.{st.step_id} 无效知识点 {st.knowledge_point_id}"

    # 抽检新增压轴母题响应全部四大追问意图
    for qid in ("sliced_bjzk_2017_q24", "sliced_bjzk_2017_q23", "sliced_mc_hbg_e1_1"):
        for intent in (InquiryType.HOW_DERIVED, InquiryType.WHY_THEOREM, InquiryType.HOW_THINK, InquiryType.WHAT_IF):
            resp = eng.inquire(StepInquiryRequest(question_id=qid, step_id="step_2", inquiry_type=intent))
            assert resp.success is True, f"{qid} 意图 {intent} 失败"
            assert resp.explanation and len(resp.explanation) > 10
