# -*- coding: utf-8 -*-
"""
slice_repository.py
切片题库 v3 唯一读取与字段规范化适配器 (SSOT Repository)。

职责：
1. 统一解析 sliced_questions_v3.json（不存在时按需回退 sliced_mother_questions.json）；
2. 统一过滤 retired / draft / placeholder 及阻断性 issues；
3. 保留 v3 原始嵌套结构（labels / provenance / verify / dedup），同时向顶层拍平下游兼容字段
   （content / explanation / answer / type / skills / model_id / topic_number 等），
   消除诊断引擎、导出器、API 与向量检索库的契约断层。
"""

import json
import os
from typing import Any, Dict, List, Optional


V3_FILENAME = "sliced_questions_v3.json"
LEGACY_FILENAME = "sliced_mother_questions.json"
EXCLUDED_STATUSES = frozenset({"retired", "draft"})
CLOSED_BOOK_BLOCKING_ISSUES = frozenset({
    "annotated_stem_figure",
    "solution_in_prompt",
    "answer_in_blank_suspect",
})
TRUE_VERIFY_METHODS = frozenset({"second_pass", "blind_verified", "sympy", "cas_verified", "manual"})


def resolve_slice_data_path(data_dir: str, fallback_legacy: bool = True) -> Optional[str]:
    """返回实际应读取的切片题库路径；都不存在时返回 None。"""
    v3_path = os.path.join(data_dir, V3_FILENAME)
    if os.path.exists(v3_path):
        return v3_path
    if fallback_legacy:
        legacy_path = os.path.join(data_dir, LEGACY_FILENAME)
        if os.path.exists(legacy_path):
            return legacy_path
    return None


def normalize_slice_item(item: Dict[str, Any]) -> Dict[str, Any]:
    """
    浅拷贝单条切片记录：保留原始嵌套对象，同时向顶层拍平下游兼容字段。
    适用于 v3 结构与旧版 v2.x 结构的无损兼容。
    """
    out = dict(item)
    labels = item.get("labels") if isinstance(item.get("labels"), dict) else {}
    prov = item.get("provenance") if isinstance(item.get("provenance"), dict) else {}
    verify = item.get("verify") if isinstance(item.get("verify"), dict) else {}

    out["content"] = item.get("prompt") or item.get("content") or ""
    out["explanation"] = item.get("solution") or item.get("explanation") or ""
    out["answer"] = (
        item.get("answer_final")
        or item.get("answer_raw")
        or item.get("answer")
        or ""
    )
    out["type"] = item.get("answer_type") or item.get("type") or "unknown"

    skills = labels.get("skills") if "skills" in labels else item.get("skills")
    out["skills"] = list(skills) if isinstance(skills, list) else []

    if "model_id" in labels:
        out["model_id"] = labels.get("model_id")
    else:
        out["model_id"] = item.get("model_id")

    for k in (
        "topic_number",
        "topic_name",
        "sub_index",
        "sub_title",
        "source_file",
        "extractor",
    ):
        if k in prov and prov.get(k) is not None:
            out[k] = prov.get(k)
        elif k not in out:
            out[k] = item.get(k)

    out["gradable"] = bool(item.get("gradable", False))
    out["verify_method"] = verify.get("method") if verify else None

    status = item.get("status") or "usable"
    item_issues = set(item.get("issues") or [])
    out["allow_practice"] = (
        status not in EXCLUDED_STATUSES
        and item.get("content_quality") != "placeholder"
    )
    out["answer_verified"] = (
        status == "verified"
        and out["verify_method"] in TRUE_VERIFY_METHODS
    )
    out["allow_closed_book"] = (
        out["allow_practice"]
        and not bool(item_issues & CLOSED_BOOK_BLOCKING_ISSUES)
    )

    if isinstance(item.get("options"), list) and "choices" not in out:
        out["choices"] = item["options"]

    return out


def load_active_slices(
    data_dir: str,
    *,
    only_gradable: bool = False,
    only_closed_book: bool = False,
    only_verified: bool = False,
    exclude_blocking: bool = True,
    fallback_legacy: bool = True,
) -> List[Dict[str, Any]]:
    """
    从指定数据目录加载干净活跃切片列表（已规范化顶层兼容字段）。

    参数：
    - only_gradable: True 时仅返回 gradable=True 且 answer_final 非空的可自动判分题
    - only_closed_book: True 时仅返回 allow_closed_book=True（无题干剧透/批注）的题
    - only_verified: True 时仅返回 answer_verified=True（真实盲解/CAS/人工核验）的题
    - exclude_blocking: True 时排除带有 blocking_issues 标记的条目
    - fallback_legacy: v3 不存在时是否降级读取旧版 sliced_mother_questions.json
    """
    path = resolve_slice_data_path(data_dir, fallback_legacy=fallback_legacy)
    if not path:
        return []

    with open(path, "r", encoding="utf-8") as f:
        doc = json.load(f)

    blocking = set(doc.get("blocking_issues") or [])
    raw_items = doc.get("items") or []
    result: List[Dict[str, Any]] = []

    for it in raw_items:
        if not isinstance(it, dict):
            continue
        if it.get("status") in EXCLUDED_STATUSES:
            continue
        if it.get("content_quality") == "placeholder":
            continue
        if exclude_blocking and blocking:
            item_issues = set(it.get("issues") or [])
            if item_issues & blocking:
                continue
        if only_gradable:
            if not it.get("gradable") or not it.get("answer_final"):
                continue
        norm = normalize_slice_item(it)
        if only_closed_book and not norm["allow_closed_book"]:
            continue
        if only_verified and not norm["answer_verified"]:
            continue
        result.append(norm)

    return result
