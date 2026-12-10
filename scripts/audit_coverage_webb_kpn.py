# -*- coding: utf-8 -*-
"""
audit_coverage_webb_kpn.py
P0 题库覆盖度与知识网络拓扑体检脚本（纯标准库，100% 离线确定性可复现）：
  1. Webb Range（覆盖广度）：按全初中 369 知识点、年级学期、学科领域、章节统计
     Range(>=1) 与 SolidRange(>=5)，按 Webb 阈值分档（>=0.67 良好 / 0.50-0.66 可接受 / <0.50 不足）；
  2. Balance（分布均衡度）：计算章节内题量基尼系数（Gini）、中位数/最大值、零题数与稀疏节点（1-4 题）数；
  3. KPN（知识点共现网络拓扑）：构建 369 节点无向加权共现网络，统计边数、平均度、密度、
     最大连通分量、零题盲区节点、有题但零共现孤立节点、Top-15 枢纽节点与 Top-15 高频共现对。

产出：
  - reports/slice_quality/coverage_webb_kpn_report.md
  - reports/slice_quality/coverage_webb_kpn_summary.json

用法（在 cn-math-taxonomy 目录或任意目录执行）：
  python scripts/audit_coverage_webb_kpn.py --write
  python scripts/audit_coverage_webb_kpn.py --check
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict, deque
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
REPORTS_DIR = ROOT / "reports" / "slice_quality"

TOPICS_PATH = DATA_DIR / "topics.json"
V3_PATH = DATA_DIR / "sliced_questions_v3.json"
REPORT_MD = REPORTS_DIR / "coverage_webb_kpn_report.md"
SUMMARY_JSON = REPORTS_DIR / "coverage_webb_kpn_summary.json"

JUNIOR_ID_RE = re.compile(r"^cnm_\d{3}$")
ACTIVE_STATUSES = ("usable", "verified")

TERM_ORDER = ["七上", "七下", "八上", "八下", "九上", "九下", "其他"]
GRADE_CN = {7: "七", 8: "八", 9: "九"}


def webb_tier(ratio: float) -> Tuple[str, str]:
    if ratio >= 0.67:
        return "good", "良好 (≥67%)"
    if ratio >= 0.50:
        return "acceptable", "可接受 (50–66%)"
    return "insufficient", "覆盖不足 (<50%)"


def calc_gini(values: List[int]) -> float:
    """标准基尼系数：0 表示绝对均衡，越接近 1 表示越集中失衡。"""
    n = len(values)
    if n == 0:
        return 0.0
    total = sum(values)
    if total == 0:
        return 0.0
    sorted_vals = sorted(values)
    weighted_sum = sum((i + 1) * v for i, v in enumerate(sorted_vals))
    return round((2.0 * weighted_sum) / (n * total) - (n + 1.0) / n, 4)


def normalize_chapter_key(topic: Dict[str, Any]) -> str:
    """将小节级 chapter 归并为章级键（如 '九上 第二十九章 圆 29.2' -> '九上 第二十九章 圆'）。"""
    raw = (topic.get("chapter") or "").strip()
    if not raw:
        g = GRADE_CN.get(topic.get("grade"), str(topic.get("grade", "")))
        sem = topic.get("semester") or ""
        return f"{g}{sem} 未分章".strip()
    # 去掉末尾小节号（如 1.2.1、3.1/3.2、29.2）或“综合”尾标
    cleaned = re.sub(r"\s+\d+(?:\.\d+)*(?:/\d+(?:\.\d+)*)*\s*$", "", raw)
    cleaned = re.sub(r"\s+综合\s*$", "", cleaned)
    return cleaned.strip()


def term_label(topic: Dict[str, Any]) -> str:
    g = GRADE_CN.get(topic.get("grade"))
    sem = topic.get("semester")
    if g and sem in ("上", "下"):
        return f"{g}{sem}"
    raw = (topic.get("chapter") or "").strip()
    for t in TERM_ORDER[:-1]:
        if raw.startswith(t):
            return t
    return "其他"


def compute_connected_components(nodes: List[str], adj: Dict[str, Dict[str, int]]) -> List[List[str]]:
    visited = set()
    comps: List[List[str]] = []
    for n in nodes:
        if n in visited:
            continue
        q = deque([n])
        visited.add(n)
        comp = []
        while q:
            u = q.popleft()
            comp.append(u)
            for v in adj.get(u, {}):
                if v not in visited:
                    visited.add(v)
                    q.append(v)
        comps.append(sorted(comp))
    comps.sort(key=lambda c: (-len(c), c[0]))
    return comps


def analyze_coverage() -> Dict[str, Any]:
    topics_all = json.loads(TOPICS_PATH.read_text(encoding="utf-8"))
    v3_raw = json.loads(V3_PATH.read_text(encoding="utf-8"))
    all_items = v3_raw.get("items", v3_raw) if isinstance(v3_raw, dict) else v3_raw

    junior_topics = [t for t in topics_all if JUNIOR_ID_RE.match(t.get("id", ""))]
    junior_topics.sort(key=lambda t: t["id"])
    topic_by_id = {t["id"]: t for t in junior_topics}
    junior_ids = set(topic_by_id.keys())

    active_items = [q for q in all_items if q.get("status") in ACTIVE_STATUSES]

    # 统计每个初中知识点在活跃池中的题数，并构建共现边
    skill_counts: Counter = Counter()
    adj: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    edge_weights: Counter = Counter()
    active_with_junior_skill = 0

    for q in active_items:
        sks = sorted({s for s in ((q.get("labels") or {}).get("skills") or []) if s in junior_ids})
        if not sks:
            continue
        active_with_junior_skill += 1
        for s in sks:
            skill_counts[s] += 1
        for u, v in itertools.combinations(sks, 2):
            adj[u][v] += 1
            adj[v][u] += 1
            edge_weights[(u, v)] += 1

    # 1. 全局 Webb Range & Balance
    total_n = len(junior_topics)
    counts_all = [skill_counts[t["id"]] for t in junior_topics]
    covered_ge1 = sum(1 for c in counts_all if c >= 1)
    covered_ge5 = sum(1 for c in counts_all if c >= 5)
    zero_count = sum(1 for c in counts_all if c == 0)
    sparse_count = sum(1 for c in counts_all if 1 <= c <= 4)

    range_ratio = round(covered_ge1 / total_n, 4) if total_n else 0.0
    solid_ratio = round(covered_ge5 / total_n, 4) if total_n else 0.0
    tier_code, tier_label = webb_tier(range_ratio)
    overall_gini = calc_gini(counts_all)

    def summarize_group(group_topics: List[Dict[str, Any]]) -> Dict[str, Any]:
        n = len(group_topics)
        cs = [skill_counts[t["id"]] for t in group_topics]
        c1 = sum(1 for c in cs if c >= 1)
        c5 = sum(1 for c in cs if c >= 5)
        z0 = sum(1 for c in cs if c == 0)
        sp14 = sum(1 for c in cs if 1 <= c <= 4)
        r1 = round(c1 / n, 4) if n else 0.0
        r5 = round(c5 / n, 4) if n else 0.0
        tc, tl = webb_tier(r1)
        g = calc_gini(cs)
        return {
            "total_topics": n,
            "covered_ge1": c1,
            "covered_ge5": c5,
            "zero_topics": z0,
            "sparse_1_4": sp14,
            "range_ge1": r1,
            "solid_range_ge5": r5,
            "webb_tier": tc,
            "webb_tier_label": tl,
            "gini": g,
            "total_skill_hits": sum(cs),
            "median_count": round(float(statistics.median(cs)), 2) if cs else 0.0,
            "max_count": max(cs) if cs else 0,
            "imbalance_alert": (r1 < 0.50) or (g >= 0.55),
        }

    # 按年级学期
    by_term_map: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for t in junior_topics:
        by_term_map[term_label(t)].append(t)
    by_term = [
        {"term": tm, **summarize_group(by_term_map[tm])}
        for tm in TERM_ORDER
        if tm in by_term_map
    ]

    # 按学科领域
    by_domain_map: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for t in junior_topics:
        by_domain_map[t.get("domain") or "未分类"].append(t)
    by_domain = [
        {"domain": dm, **summarize_group(ts)}
        for dm, ts in sorted(by_domain_map.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    ]

    # 按章
    by_chapter_map: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for t in junior_topics:
        by_chapter_map[normalize_chapter_key(t)].append(t)

    def chapter_sort_key(ch: str) -> Tuple[int, str]:
        for idx, tm in enumerate(TERM_ORDER[:-1]):
            if ch.startswith(tm):
                return (idx, ch)
        return (99, ch)

    by_chapter = [
        {"chapter": ch, **summarize_group(by_chapter_map[ch])}
        for ch in sorted(by_chapter_map.keys(), key=chapter_sort_key)
    ]

    # 2. 零题盲区清单 & 稀疏清单
    zero_list = [
        {
            "id": t["id"],
            "name": t["name"],
            "term": term_label(t),
            "chapter": normalize_chapter_key(t),
            "domain": t.get("domain", ""),
            "syllabus_status": (t.get("syllabus_status") or {}).get("status", "required"),
        }
        for t in junior_topics
        if skill_counts[t["id"]] == 0
    ]

    sparse_list = [
        {
            "id": t["id"],
            "name": t["name"],
            "term": term_label(t),
            "chapter": normalize_chapter_key(t),
            "count": skill_counts[t["id"]],
        }
        for t in junior_topics
        if 1 <= skill_counts[t["id"]] <= 4
    ]
    sparse_list.sort(key=lambda x: (x["count"], x["id"]))

    # 3. KPN 知识点共现网络指标
    covered_nodes = [t["id"] for t in junior_topics if skill_counts[t["id"]] > 0]
    degree_map = {tid: len(adj.get(tid, {})) for tid in junior_ids}
    weighted_deg_map = {tid: sum(adj.get(tid, {}).values()) for tid in junior_ids}

    connected_nodes = [tid for tid in covered_nodes if degree_map[tid] > 0]
    covered_isolated_nodes = [
        {
            "id": tid,
            "name": topic_by_id[tid]["name"],
            "chapter": normalize_chapter_key(topic_by_id[tid]),
            "count": skill_counts[tid],
        }
        for tid in covered_nodes
        if degree_map[tid] == 0
    ]

    num_edges = len(edge_weights)
    total_edge_weight = sum(edge_weights.values())
    avg_degree_all = round((2.0 * num_edges) / total_n, 3) if total_n else 0.0
    avg_degree_covered = round((2.0 * num_edges) / len(covered_nodes), 3) if covered_nodes else 0.0
    max_possible_edges = total_n * (total_n - 1) / 2.0
    density_all = round(num_edges / max_possible_edges, 5) if max_possible_edges else 0.0

    comps = compute_connected_components(covered_nodes, adj)
    largest_cc_size = len(comps[0]) if comps else 0
    largest_cc_ratio_covered = round(largest_cc_size / len(covered_nodes), 4) if covered_nodes else 0.0

    top_hubs = [
        {
            "id": tid,
            "name": topic_by_id[tid]["name"],
            "chapter": normalize_chapter_key(topic_by_id[tid]),
            "question_count": skill_counts[tid],
            "degree": degree_map[tid],
            "weighted_degree": weighted_deg_map[tid],
        }
        for tid in sorted(
            covered_nodes,
            key=lambda x: (-degree_map[x], -weighted_deg_map[x], x),
        )[:15]
    ]

    top_pairs = [
        {
            "u": u,
            "u_name": topic_by_id[u]["name"],
            "v": v,
            "v_name": topic_by_id[v]["name"],
            "cooccurrence": w,
        }
        for (u, v), w in edge_weights.most_common(15)
    ]

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "corpus": {
            "v3_total_items": len(all_items),
            "active_items": len(active_items),
            "active_with_junior_skill": active_with_junior_skill,
            "junior_topics_total": total_n,
        },
        "overall_webb_balance": {
            "covered_ge1": covered_ge1,
            "covered_ge5": covered_ge5,
            "zero_topics": zero_count,
            "sparse_1_4": sparse_count,
            "range_ge1": range_ratio,
            "solid_range_ge5": solid_ratio,
            "webb_tier": tier_code,
            "webb_tier_label": tier_label,
            "gini": overall_gini,
        },
        "by_term": by_term,
        "by_domain": by_domain,
        "by_chapter": by_chapter,
        "kpn": {
            "nodes_total": total_n,
            "nodes_covered": len(covered_nodes),
            "nodes_with_edges": len(connected_nodes),
            "zero_topic_nodes": zero_count,
            "covered_but_isolated_nodes": len(covered_isolated_nodes),
            "edges": num_edges,
            "total_edge_weight": total_edge_weight,
            "avg_degree_all_369": avg_degree_all,
            "avg_degree_covered": avg_degree_covered,
            "density_all_369": density_all,
            "connected_components_on_covered": len(comps),
            "largest_cc_size": largest_cc_size,
            "largest_cc_ratio_on_covered": largest_cc_ratio_covered,
            "top_hubs": top_hubs,
            "top_cooccurring_pairs": top_pairs,
            "covered_isolated_list": covered_isolated_nodes,
        },
        "zero_topics_list": zero_list,
        "sparse_topics_list": sparse_list,
    }


def render_markdown(summary: Dict[str, Any]) -> str:
    c = summary["corpus"]
    ov = summary["overall_webb_balance"]
    kpn = summary["kpn"]
    lines: List[str] = []

    lines.append("# 初中数学题库覆盖度与知识点网络体检报告（Webb Range + Balance + KPN）")
    lines.append("")
    lines.append(f"> **生成时间**：{summary['generated_at']}  ")
    lines.append(f"> **统计口径**：[sliced_questions_v3.json](../../data/sliced_questions_v3.json) 活跃池（`usable` + `verified` 共 **{c['active_items']}** 题，其中命中初中 369 知识点 **{c['active_with_junior_skill']}** 题）对标 [topics.json](../../data/topics.json) 初中正式知识点（`cnm_001`–`cnm_369`，共 **{c['junior_topics_total']}** 个）。  ")
    lines.append("> **Webb 判断阈值**：`Range ≥ 67%` 良好 ｜ `50%–66%` 可接受 ｜ `< 50%` 覆盖不足；`Gini ≥ 0.55` 提示章内分布明显失衡。")
    lines.append("")

    lines.append("## 一、全局核心指标总览")
    lines.append("")
    lines.append("| 指标维度 | 实测数值 | 分档 / 诊断判读 |")
    lines.append("|:---|:---|:---|")
    lines.append(f"| **Webb Range（≥1 题覆盖）** | **{ov['covered_ge1']} / {c['junior_topics_total']}（{ov['range_ge1']*100:.1f}%）** | {ov['webb_tier_label']} |")
    lines.append(f"| **扎实覆盖 Solid Range（≥5 题）** | **{ov['covered_ge5']} / {c['junior_topics_total']}（{ov['solid_range_ge5']*100:.1f}%）** | {'已过半数' if ov['solid_range_ge5'] >= 0.5 else '低于 50% 警戒线，需定向补题'} |")
    lines.append(f"| **零题盲区 / 稀疏（1–4 题）** | 零题 **{ov['zero_topics']}** 个 / 稀疏 **{ov['sparse_1_4']}** 个 | 零题占比 {ov['zero_topics']/c['junior_topics_total']*100:.1f}% |")
    lines.append(f"| **全库分布基尼系数（Gini）** | **{ov['gini']:.4f}** | {'高度不均衡（资源集中于高频/九上核心章节）' if ov['gini'] >= 0.55 else '分布较均衡'} |")
    lines.append(f"| **KPN 知识点共现网络** | 节点 **{kpn['nodes_with_edges']}** 有边 / 边 **{kpn['edges']}** 条 / 平均度 **{kpn['avg_degree_covered']:.2f}** | 最大连通分量占已覆盖节点 **{kpn['largest_cc_ratio_on_covered']*100:.1f}%**；有题但零共现孤立节点 **{kpn['covered_but_isolated_nodes']}** 个 |")
    lines.append("")

    lines.append("## 二、按年级学期 Webb Range 与 Balance 报表")
    lines.append("")
    lines.append("| 年级学期 | 知识点总数 | ≥1 题覆盖 | Webb Range | 分档 | ≥5 题扎实 | 零题数 | 稀疏(1–4) | 基尼系数 | 中位数/最大 |")
    lines.append("|:---:|:---:|:---:|:---:|:---|:---:|:---:|:---:|:---:|:---:|")
    for row in summary["by_term"]:
        lines.append(
            f"| **{row['term']}** | {row['total_topics']} | {row['covered_ge1']} | {row['range_ge1']*100:.1f}% "
            f"| {row['webb_tier_label']} | {row['solid_range_ge5']*100:.1f}% ({row['covered_ge5']}) "
            f"| {row['zero_topics']} | {row['sparse_1_4']} | {row['gini']:.3f} | {row['median_count']:g} / {row['max_count']} |"
        )
    lines.append("")

    lines.append("## 三、按学科领域 Webb Range 与 Balance 报表")
    lines.append("")
    lines.append("| 学科领域 | 知识点总数 | ≥1 题覆盖 | Webb Range | 分档 | ≥5 题扎实 | 零题数 | 基尼系数 |")
    lines.append("|:---|:---:|:---:|:---:|:---|:---:|:---:|:---:|")
    for row in summary["by_domain"]:
        lines.append(
            f"| **{row['domain']}** | {row['total_topics']} | {row['covered_ge1']} | {row['range_ge1']*100:.1f}% "
            f"| {row['webb_tier_label']} | {row['solid_range_ge5']*100:.1f}% ({row['covered_ge5']}) "
            f"| {row['zero_topics']} | {row['gini']:.3f} |"
        )
    lines.append("")

    lines.append("## 四、按教材章节 Webb Range 与 Balance 明细（含失衡预警）")
    lines.append("")
    lines.append("| 章节 | 知识点数 | ≥1 题 | Webb Range | 分档 | ≥5 题 | 零题 | 稀疏 | Gini | 中位/最大 | 预警 |")
    lines.append("|:---|:---:|:---:|:---:|:---|:---:|:---:|:---:|:---:|:---:|:---:|")
    for row in summary["by_chapter"]:
        alert = "⚠️" if row["imbalance_alert"] else "✓"
        lines.append(
            f"| {row['chapter']} | {row['total_topics']} | {row['covered_ge1']} | {row['range_ge1']*100:.1f}% "
            f"| {row['webb_tier_label']} | {row['covered_ge5']} | {row['zero_topics']} | {row['sparse_1_4']} "
            f"| {row['gini']:.3f} | {row['median_count']:g}/{row['max_count']} | {alert} |"
        )
    lines.append("")

    lines.append("## 五、KPN（知识点共现网络）拓扑体检")
    lines.append("")
    lines.append("### 5.1 核心枢纽知识点（Top 15 · 按共现度排序）")
    lines.append("")
    lines.append("| 排名 | 知识点 ID | 名称 | 所属章节 | 活跃题数 | 共现度数 | 加权度 |")
    lines.append("|:---:|:---:|:---|:---|:---:|:---:|:---:|")
    for idx, h in enumerate(kpn["top_hubs"], 1):
        lines.append(
            f"| {idx} | `{h['id']}` | {h['name']} | {h['chapter']} | {h['question_count']} | {h['degree']} | {h['weighted_degree']} |"
        )
    lines.append("")

    lines.append("### 5.2 高频知识点共现对（Top 15）")
    lines.append("")
    lines.append("| 排名 | 知识点 A | 知识点 B | 共现题数 |")
    lines.append("|:---:|:---|:---|:---:|")
    for idx, p in enumerate(kpn["top_cooccurring_pairs"], 1):
        lines.append(f"| {idx} | `{p['u']}` {p['u_name']} | `{p['v']}` {p['v_name']} | {p['cooccurrence']} |")
    lines.append("")

    lines.append(f"### 5.3 有题但零共现孤立节点（共 {kpn['covered_but_isolated_nodes']} 个 · 缺跨点综合联动题）")
    lines.append("")
    if kpn["covered_isolated_list"]:
        lines.append("| 知识点 ID | 名称 | 所属章节 | 活跃题数 |")
        lines.append("|:---:|:---|:---|:---:|")
        for iso in kpn["covered_isolated_list"]:
            lines.append(f"| `{iso['id']}` | {iso['name']} | {iso['chapter']} | {iso['count']} |")
    else:
        lines.append("无有题但零共现的孤立节点。")
    lines.append("")

    lines.append(f"## 六、零题盲区全量清单（共 {len(summary['zero_topics_list'])} 个初中知识点）")
    lines.append("")
    lines.append("| # | 知识点 ID | 名称 | 年级学期 | 所属章节 | 课标要求 |")
    lines.append("|:---:|:---:|:---|:---:|:---|:---:|")
    for idx, z in enumerate(summary["zero_topics_list"], 1):
        lines.append(
            f"| {idx} | `{z['id']}` | {z['name']} | {z['term']} | {z['chapter']} | `{z['syllabus_status']}` |"
        )
    lines.append("")

    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Webb Range + Balance + KPN 覆盖率与拓扑体检")
    ap.add_argument("--check", action="store_true", help="只打印摘要，不写文件")
    ap.add_argument("--write", action="store_true", help="写出 Markdown 报告与 JSON 汇总")
    args = ap.parse_args(argv)
    if not args.check and not args.write:
        args.write = True

    summary = analyze_coverage()
    ov = summary["overall_webb_balance"]
    kpn = summary["kpn"]
    print(
        f"[WEBB-KPN] 初中 369 知识点：Range(>=1)={ov['covered_ge1']}/369 ({ov['range_ge1']*100:.1f}%, {ov['webb_tier']}), "
        f"Solid(>=5)={ov['covered_ge5']}/369 ({ov['solid_range_ge5']*100:.1f}%), "
        f"zero={ov['zero_topics']}, sparse={ov['sparse_1_4']}, gini={ov['gini']:.4f}; "
        f"KPN edges={kpn['edges']}, covered_isolated={kpn['covered_but_isolated_nodes']}"
    )

    if args.write:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        md_text = render_markdown(summary)
        REPORT_MD.write_text(md_text, encoding="utf-8", newline="\n")
        SUMMARY_JSON.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"[写入] {REPORT_MD}")
        print(f"[写入] {SUMMARY_JSON}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
