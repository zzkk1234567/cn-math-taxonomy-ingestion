# -*- coding: utf-8 -*-
"""
build_topic_exam_meta.py
P2 知识点正交元数据表构建脚本（纯标准库，向后兼容，不修改 topics.json 结构）。

设计原则（见 docs/ADR-001-two-tier-taxonomy-and-rcc5-alignment.md）：
  - 主库 sliced_questions_v3.json 保持「19 宏观模型 + 369 微观课标技能（KC）」两级稳态；
  - “是否高频必考、分值权重如何、大纲要求档位、题库覆盖健康度”作为知识点的正交元数据属性
    独立沉淀至 data/topic_exam_meta.json，而非新增第三级强制“考点”主分类字段。

产出：
  - data/topic_exam_meta.json

用法：
  python scripts/build_topic_exam_meta.py --write
  python scripts/build_topic_exam_meta.py --check
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"

TOPICS_PATH = DATA_DIR / "topics.json"
V3_PATH = DATA_DIR / "sliced_questions_v3.json"
OUT_PATH = DATA_DIR / "topic_exam_meta.json"

JUNIOR_ID_RE = re.compile(r"^cnm_\d{3}$")
ACTIVE_STATUSES = ("usable", "verified")
BEIJING_EXAM_EXTRACTORS = {
    "ten_year_pdf",
    "beijing_zhongkao_real",
    "beijing_midterm_real",
    "unified_exam_ingestor",
}


def is_beijing_real_exam_item(q: Dict[str, Any]) -> bool:
    """判断活跃切片是否属于北京中考/模拟/名校期中期末真实考卷（不含普通教辅练习）。"""
    qid = q.get("id") or ""
    prov = q.get("provenance") or {}
    ext = prov.get("extractor") or ""
    ms = str(prov.get("mother_source") or "")
    sf = str(prov.get("source_file") or "")
    if ext in ("ten_year_pdf", "beijing_zhongkao_real", "beijing_midterm_real"):
        return True
    if any(tok in qid for tok in ("_wp1g_", "_wp1i_", "_bjzk_", "_bjmid_", "_10yr_")):
        return True
    if ext == "unified_exam_ingestor" and ("beijing" in sf.lower() or "北京" in ms or "北京" in sf):
        return True
    return False


def exam_source_key(q: Dict[str, Any]) -> str:
    prov = q.get("provenance") or {}
    return str(
        prov.get("mother_source")
        or prov.get("source_file")
        or prov.get("source_name")
        or (q.get("id") or "").rsplit("_", 1)[0]
    )


def build_meta() -> Dict[str, Any]:
    topics_all = json.loads(TOPICS_PATH.read_text(encoding="utf-8"))
    v3_raw = json.loads(V3_PATH.read_text(encoding="utf-8"))
    items_all = v3_raw.get("items", v3_raw) if isinstance(v3_raw, dict) else v3_raw

    junior_topics = [t for t in topics_all if JUNIOR_ID_RE.match(t.get("id", ""))]
    junior_topics.sort(key=lambda t: t["id"])
    junior_ids = {t["id"] for t in junior_topics}

    active_items = [q for q in items_all if q.get("status") in ACTIVE_STATUSES]

    active_count: Counter = Counter()
    bj_real_count: Counter = Counter()
    bj_real_sources: Dict[str, set] = defaultdict(set)
    scores_by_skill: Dict[str, List[float]] = defaultdict(list)

    for q in active_items:
        sks = {s for s in ((q.get("labels") or {}).get("skills") or []) if s in junior_ids}
        if not sks:
            continue
        is_bj = is_beijing_real_exam_item(q)
        skey = exam_source_key(q) if is_bj else ""
        prov = q.get("provenance") or {}
        raw_score = prov.get("exam_score")
        score_val = None
        if isinstance(raw_score, (int, float)) and raw_score > 0:
            score_val = float(raw_score)

        for s in sks:
            active_count[s] += 1
            if is_bj:
                bj_real_count[s] += 1
                bj_real_sources[s].add(skey)
            if score_val is not None:
                scores_by_skill[s].append(score_val)

    meta_items: Dict[str, Dict[str, Any]] = {}
    freq_tiers = Counter()
    weight_tiers = Counter()
    cov_tiers = Counter()
    syl_tiers = Counter()

    for t in junior_topics:
        tid = t["id"]
        ef = t.get("exam_frequency") or {}
        zk_cnt = int(ef.get("count") or 0)
        zk_exams = list(ef.get("exams") or [])

        bj_cnt = int(bj_real_count[tid])
        bj_src_cnt = len(bj_real_sources[tid])
        act_cnt = int(active_count[tid])

        if bj_cnt >= 10 or zk_cnt >= 3:
            f_tier = "high"
        elif bj_cnt >= 3 or zk_cnt >= 1:
            f_tier = "medium"
        elif bj_cnt >= 1:
            f_tier = "low"
        else:
            f_tier = "unobserved"

        sc_list = scores_by_skill[tid]
        avg_sc = round(sum(sc_list) / len(sc_list), 2) if sc_list else None
        max_sc = round(max(sc_list), 2) if sc_list else None

        if (max_sc is not None and max_sc >= 6.0) or (f_tier == "high" and act_cnt >= 15):
            w_tier = "high"
        elif (max_sc is not None and max_sc >= 3.0) or f_tier in ("high", "medium"):
            w_tier = "medium"
        elif act_cnt >= 1:
            w_tier = "low"
        else:
            w_tier = "unobserved"

        if act_cnt == 0:
            c_tier = "zero"
        elif act_cnt < 5:
            c_tier = "sparse"
        else:
            c_tier = "solid"

        syl_status = (t.get("syllabus_status") or {}).get("status", "required")
        stds = [s.get("id") for s in (t.get("standards") or []) if isinstance(s, dict) and s.get("id")]

        freq_tiers[f_tier] += 1
        weight_tiers[w_tier] += 1
        cov_tiers[c_tier] += 1
        syl_tiers[syl_status] += 1

        meta_items[tid] = {
            "topic_id": tid,
            "name": t["name"],
            "domain": t.get("domain", ""),
            "grade": t.get("grade"),
            "semester": t.get("semester", ""),
            "chapter": t.get("chapter", ""),
            "cognitive_type": t.get("type", ""),
            "syllabus_tier": {
                "status": syl_status,
                "standards": stds,
            },
            "beijing_exam_frequency": {
                "zhongkao_sessions": zk_cnt,
                "zhongkao_exams": zk_exams,
                "beijing_real_exam_items": bj_cnt,
                "beijing_real_sources": bj_src_cnt,
                "freq_tier": f_tier,
            },
            "score_weight_proxy": {
                "scored_items": len(sc_list),
                "avg_score": avg_sc,
                "max_score": max_sc,
                "weight_tier": w_tier,
            },
            "coverage_health": {
                "active_count": act_cnt,
                "tier": c_tier,
            },
        }

    return {
        "schema_version": "1.0.0",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "generated_by": "scripts/build_topic_exam_meta.py",
        "design_principle": (
            "主库 sliced_questions_v3.json 坚持 19 宏观解题模型 + 369 微观课标技能（KC）两级稳态；"
            "考频、分值权重代理、课标大纲档位与覆盖健康度作为正交元数据沉淀于本文件，不新增第三级强制考点分类。"
        ),
        "basis": (
            "本表全部考频与分值统计基于当前题库活跃池（usable+verified）收录范围的经验统计，"
            "unobserved/0 仅表示当前题库暂未收录对应真题，不代表官方考纲零考查。"
        ),
        "summary": {
            "total_junior_topics": len(meta_items),
            "active_corpus_items": len(active_items),
            "freq_tiers": dict(sorted(freq_tiers.items())),
            "weight_tiers": dict(sorted(weight_tiers.items())),
            "coverage_tiers": dict(sorted(cov_tiers.items())),
            "syllabus_tiers": dict(sorted(syl_tiers.items())),
        },
        "items": meta_items,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="构建 369 个初中知识点正交元数据表 topic_exam_meta.json")
    ap.add_argument("--check", action="store_true", help="只校验并打印统计，不写文件")
    ap.add_argument("--write", action="store_true", help="写入 data/topic_exam_meta.json")
    args = ap.parse_args(argv)
    if not args.check and not args.write:
        args.write = True

    doc = build_meta()
    sm = doc["summary"]
    print(
        f"[TOPIC-META] 初中知识点={sm['total_junior_topics']} | "
        f"freq={sm['freq_tiers']} | weight={sm['weight_tiers']} | cov={sm['coverage_tiers']}"
    )
    if args.write:
        OUT_PATH.write_text(
            json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"[写入] {OUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
