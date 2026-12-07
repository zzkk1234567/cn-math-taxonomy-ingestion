# -*- coding: utf-8 -*-
"""
test_slice_repository_contract.py
v3 切片题库统一适配器 (slice_repository) 与下游消费者契约回归测试。
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine.diagnostic_engine import DiagnosticEngine
from engine.export_adaptive_packs import AdaptivePackExporter
from engine.slice_repository import load_active_slices, normalize_slice_item

DATA_DIR = os.path.join(ROOT, "data")
V3_PATH = os.path.join(DATA_DIR, "sliced_questions_v3.json")


def _load_v3_doc():
    with open(V3_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def test_load_active_slices_filters_and_flattens_fields():
    doc = _load_v3_doc()
    blocking = set(doc.get("blocking_issues") or [])
    expected = [
        it
        for it in doc["items"]
        if it.get("status") not in ("retired", "draft")
        and it.get("content_quality") != "placeholder"
        and not (set(it.get("issues") or []) & blocking)
    ]

    loaded = load_active_slices(DATA_DIR, only_gradable=False, exclude_blocking=True)
    assert len(loaded) == len(expected)
    assert len(loaded) > 0

    by_id_raw = {it["id"]: it for it in expected}
    for it in loaded:
        raw = by_id_raw[it["id"]]
        assert it["status"] in ("usable", "verified")
        assert it["skills"] == list((raw.get("labels") or {}).get("skills") or [])
        assert it["model_id"] == (raw.get("labels") or {}).get("model_id")
        assert it["topic_number"] == (raw.get("provenance") or {}).get("topic_number")
        assert it["content"] == (raw.get("prompt") or "")


def test_load_active_slices_only_gradable():
    gradable = load_active_slices(DATA_DIR, only_gradable=True, exclude_blocking=True)
    assert len(gradable) > 0
    for it in gradable:
        assert it["gradable"] is True
        assert isinstance(it.get("answer_final"), str) and it["answer_final"].strip()


def test_diagnostic_engine_mounts_gradable_slices_by_default():
    eng_default = DiagnosticEngine.from_data_dir(DATA_DIR)
    mounted_default = {
        q["id"]: q
        for qs in eng_default.bank.values()
        for q in qs
        if q.get("id", "").startswith(("sliced_", "mother_hb_"))
    }
    assert len(mounted_default) > 0, "DiagnosticEngine 默认模式必须挂载可自动判分切片题，不得为 0"
    for qid, q in mounted_default.items():
        assert q.get("gradable") is True, f"默认在线测评池中出现非机判切片: {qid}"
        assert q.get("answer_final"), f"默认在线测评池中切片缺少 answer_final: {qid}"

    assert hasattr(eng_default, "all_active_slices")
    assert len(eng_default.all_active_slices) > len(mounted_default)


def test_diagnostic_engine_can_mount_all_active_slices():
    eng_default = DiagnosticEngine.from_data_dir(DATA_DIR, slice_only_gradable=True)
    eng_all = DiagnosticEngine.from_data_dir(DATA_DIR, slice_only_gradable=False)

    ids_default = {
        q["id"]
        for qs in eng_default.bank.values()
        for q in qs
        if q.get("id", "").startswith(("sliced_", "mother_hb_"))
    }
    ids_all = {
        q["id"]
        for qs in eng_all.bank.values()
        for q in qs
        if q.get("id", "").startswith(("sliced_", "mother_hb_"))
    }
    assert len(ids_all) > len(ids_default)


def test_export_adaptive_packs_receives_flattened_metadata(tmp_path):
    exporter = AdaptivePackExporter(output_dir=str(tmp_path))
    items = exporter.sliced_data.get("items", [])
    assert len(items) > 0
    with_skills = [it for it in items if it.get("skills")]
    with_topic_num = [it for it in items if it.get("topic_number")]
    assert len(with_skills) > len(items) * 0.9
    assert len(with_topic_num) > 0
