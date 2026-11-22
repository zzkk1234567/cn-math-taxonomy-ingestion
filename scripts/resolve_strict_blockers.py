# -*- coding: utf-8 -*-
"""
resolve_strict_blockers.py
WP10: 集中处置活跃池阻断问题题与冗余重复题，力争 validate_slices.py --strict 严格模式归零。
"""
import os
import re
import json
import datetime
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
V3_PATH = os.path.join(DATA_DIR, "sliced_questions_v3.json")
ALIAS_PATH = os.path.join(DATA_DIR, "slice_id_aliases.json")
DECISIONS_DIR = os.path.join(DATA_DIR, "slice_decisions")
PATCHES_DIR = os.path.join(DATA_DIR, "slice_patches")

DEC_REL = "data/slice_decisions/wp10_resolve_strict_blockers.json"
PATCH_REL = "data/slice_patches/wp10_strict_fixes.json"


def main():
    print("【WP10】开始集中处置活跃池阻断题与重复题...")
    with open(V3_PATH, "r", encoding="utf-8") as f:
        doc = json.load(f)

    blocking = set(doc.get("blocking_issues", []))
    items = doc["items"]
    by_id = {x["id"]: x for x in items}

    # 1. 修复针对性切片题干（清除“如图，”前缀，使其成为自洽几何模型，解除 needs_figure 误判）
    q27_patch_ids = [
        "sliced_q27_step1_hand_in_hand_skeleton",
        "sliced_q27_step3_midpoint_rotation_doubled_median",
        "sliced_q27_step4_intercept_supplementary_he"
    ]
    patches_list = []
    for qid in q27_patch_ids:
        x = by_id.get(qid)
        if not x:
            continue
        old_prompt = x["prompt"]
        new_prompt = re.sub(r"^【手拉手全等骨架速辨】\s*如图[，,]\s*", "【手拉手全等骨架速辨】\n", old_prompt)
        new_prompt = re.sub(r"^如图[，,]\s*", "", new_prompt)
        x["prompt"] = new_prompt
        x["needs_figure"] = False
        if "needs_figure" in x["issues"]:
            x["issues"].remove("needs_figure")
        # 清除已有的 wp10 patch 记录避免重复
        x["patches"] = [p for p in x["patches"] if p.get("file") != PATCH_REL]
        x["patches"].append({"wp": "wp10", "fields": ["prompt"], "file": PATCH_REL})
        patches_list.append({
            "id": qid,
            "fields": ["prompt"],
            "set": {"prompt": new_prompt}
        })
        print(f"  [题干清洗] {qid}: 清除多余 '如图，' 前缀，解除 needs_figure 标记")

    # 写入补丁文件
    os.makedirs(PATCHES_DIR, exist_ok=True)
    patch_doc = {
        "wp": "wp10",
        "title": "WP10: 规范化针对性几何步骤题干",
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "patches": patches_list
    }
    with open(os.path.join(ROOT, *PATCH_REL.split("/")), "w", encoding="utf-8", newline="\n") as f:
        json.dump(patch_doc, f, ensure_ascii=False, indent=1)
        f.write("\n")

    # 2. 处理 5 对活跃池重复题
    dup_retire_map = {
        "sliced_t11_m4_sub3": "sliced_t28_m361_sub3",
        "sliced_t22_m1_sub1": "sliced_t11_m10_sub1",
        "sliced_t22_m315_sub3": "sliced_t11_m209_sub3",
    }

    # 3. 收集所有需要退役的条目
    active_items = [x for x in items if x["status"] in ("usable", "verified")]
    bad_items = [x for x in active_items if set(x.get("issues", [])) & blocking]

    retire_plan = {}  # qid -> (reason, canonical_id)

    # 优先添加去重退役
    for r_id, c_id in dup_retire_map.items():
        retire_plan[r_id] = ("duplicate_of", c_id)

    # 添加阻断题退役（已清洗的 q27 除外）
    for x in bad_items:
        qid = x["id"]
        if qid in q27_patch_ids:
            continue
        iss = set(x.get("issues", [])) & blocking
        if "solution_in_prompt" in iss:
            reason = "solution_in_prompt"
        elif "ad_watermark" in iss:
            reason = "ad_watermark"
        elif "needs_figure" in iss:
            reason = "needs_figure"
        elif "formula_lost_suspect" in iss:
            reason = "formula_lost"
        elif "ocr_garbage_suspect" in iss:
            reason = "ocr_garbage"
        elif "lost_superscript_suspect" in iss:
            reason = "lost_superscript"
        elif "answer_in_blank_suspect" in iss:
            reason = "answer_in_blank"
        else:
            reason = "quality_defect"
        retire_plan[qid] = (reason, None)

    print(f"  本次计划退役条目总数: {len(retire_plan)} 道")

    decisions_list = []
    for qid, (reason, canon_id) in sorted(retire_plan.items()):
        x = by_id[qid]
        x["status"] = "retired"
        if canon_id:
            x["dedup"]["canonical_id"] = canon_id
        else:
            x["dedup"]["canonical_id"] = None
        dec_entry = {
            "id": qid,
            "set_status": "retired",
            "reason": reason,
        }
        if canon_id:
            dec_entry["canonical_id"] = canon_id
            dec_entry["requires_stem_hash"] = x["dedup"]["stem_hash"]
        x["decisions"] = [d for d in x["decisions"] if d.get("file") != DEC_REL]
        x["decisions"].append({
            "wp": "wp10",
            "set_status": "retired",
            "reason": reason,
            "file": DEC_REL
        })
        decisions_list.append(dec_entry)

    # 修复由于主条目退役引起的历史 canonical_id 链断裂：
    # 链式查找存活主条目，若无存活主条目则置为 None
    for x in items:
        cid = x["dedup"].get("canonical_id")
        if cid is not None:
            seen = {x["id"], cid}
            curr = cid
            while curr and by_id.get(curr, {}).get("status") == "retired":
                nxt = by_id[curr]["dedup"].get("canonical_id")
                if not nxt or nxt in seen:
                    curr = None
                    break
                seen.add(nxt)
                curr = nxt
            if curr and by_id.get(curr, {}).get("status") != "retired":
                x["dedup"]["canonical_id"] = curr
            else:
                x["dedup"]["canonical_id"] = None

    # 写入决策文件
    os.makedirs(DECISIONS_DIR, exist_ok=True)
    dec_doc = {
        "wp": "wp10",
        "title": "WP10: 集中处置活跃池阻断题与冗余重复题",
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "count": len(decisions_list),
        "decisions": decisions_list
    }
    with open(os.path.join(ROOT, *DEC_REL.split("/")), "w", encoding="utf-8", newline="\n") as f:
        json.dump(dec_doc, f, ensure_ascii=False, indent=1)
        f.write("\n")

    # 4. 更新 slice_id_aliases.json
    with open(ALIAS_PATH, "r", encoding="utf-8") as f:
        alias_data = json.load(f)
    aliases = alias_data.get("aliases", {})

    all_retired = {x["id"] for x in items if x["status"] == "retired"}
    for qid in all_retired:
        if qid not in aliases:
            reason, canon_id = retire_plan.get(qid, ("retired", None))
            aliases[qid] = {
                "target": canon_id,
                "target_status": by_id[canon_id]["status"] if canon_id else None,
                "reason": reason,
                "wp": "wp10"
            }

    # 链式解析别名表中的 target：确保所有别名 target 必须是指向存活条目，否则置 None
    for k, v in aliases.items():
        t = v.get("target")
        if t:
            seen = {k, t}
            while t and (t not in by_id or by_id[t]["status"] == "retired"):
                nxt = aliases.get(t, {}).get("target") or by_id.get(t, {}).get("dedup", {}).get("canonical_id")
                if not nxt or nxt in seen:
                    t = None
                    break
                seen.add(nxt)
                t = nxt
            if t and t in by_id and by_id[t]["status"] != "retired":
                v["target"] = t
                v["target_status"] = by_id[t]["status"]
            else:
                v["target"] = None
                v["target_status"] = None

    # 确保别名表集合与退役条目完全一致
    missing_in_alias = all_retired - set(aliases.keys())
    for qid in missing_in_alias:
        aliases[qid] = {"target": None, "target_status": None, "reason": "retired", "wp": "wp10"}
    extra_in_alias = set(aliases.keys()) - all_retired
    for qid in extra_in_alias:
        del aliases[qid]

    alias_data["count"] = len(aliases)
    alias_data["with_target"] = sum(1 for v in aliases.values() if v.get("target"))
    alias_data["aliases"] = dict(sorted(aliases.items()))

    with open(ALIAS_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(alias_data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"  别名表已同步更新: 共 {len(aliases)} 条退役别名 (其中有替代 {alias_data['with_target']} 条)")

    # 5. 重新刷新去重哈希 group_size 与 duplicate_stem
    live = Counter(x["dedup"]["stem_hash"] for x in items if x["status"] != "retired")
    issue_names = list(doc.get("counts", {}).get("by_issue", {}).keys())
    for x in items:
        if x["status"] == "retired":
            continue
        n = live[x["dedup"]["stem_hash"]]
        x["dedup"]["group_size"] = n
        iss = set(x["issues"])
        if n > 1:
            iss.add("duplicate_stem")
        else:
            iss.discard("duplicate_stem")
        x["issues"] = [i for i in issue_names if i in iss]

    # 6. 更新 counts
    doc["counts"]["total"] = len(items)
    doc["counts"]["by_status"] = dict(sorted(Counter(x["status"] for x in items).items()))
    doc["counts"]["by_issue"] = {i: sum(1 for x in items if i in x["issues"]) for i in issue_names}

    # 记录 decisions_applied 与 patches_applied
    applied_files = [d["file"] for d in doc.get("decisions_applied", [])]
    if DEC_REL not in applied_files:
        doc.setdefault("decisions_applied", []).append({"file": DEC_REL, "count": len(decisions_list)})
    else:
        for entry in doc["decisions_applied"]:
            if entry["file"] == DEC_REL:
                entry["count"] = len(decisions_list)

    applied_patches = [p["file"] for p in doc.get("patches_applied", [])]
    if PATCH_REL not in applied_patches:
        doc.setdefault("patches_applied", []).append({"file": PATCH_REL, "count": len(patches_list)})
    else:
        for entry in doc["patches_applied"]:
            if entry["file"] == PATCH_REL:
                entry["count"] = len(patches_list)

    with open(V3_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"  v3 库已更新写回: status 分布 = {doc['counts']['by_status']}")
    print("【WP10 处置完成】")


if __name__ == "__main__":
    main()
