# -*- coding: utf-8 -*-
"""
slice_second_pass.py
切片题库「独立无答案盲解复核」标准流水线（对标 scripts/second_pass.py）。

流程：
  1. prepare [--chunk 30] [--text-only] [--prefix s1]
     从 sliced_questions_v3.json 中筛选 status=="usable"、gradable=True 且尚未达到真实 verified 的题目，
     严格剥离 answer_final / answer_raw / solution / verify / hints，遮蔽题干末尾可能残留的填空答案，
     分块输出至 data/_slice_second_pass/blind_<prefix>_NN.json。
  2. 独立解题者（仅读取 blind_<prefix>_NN.json，严禁查看原库答案与解析）将独立答案与推导写入
     data/_slice_second_pass/ans_<prefix>_NN.json。
  3. compare [--prefix s1] [--emit-patch]
     将独立盲解答案与库内 answer_final 做严格比对（choice 字母比对，numeric SymPy 数值等价比对）：
       - 一致项统计并（带 --emit-patch 时）生成声明式核验补丁 data/slice_verify/wp_verify_02_blind.json；
       - 不一致项如实输出至 data/_slice_second_pass/mismatches_<prefix>.json 供人工裁决。
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import sys

import sympy as sp

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import migrate_slices_v3 as mig
import wp8b_cas_verify_slices as cas

ROOT = mig.ROOT
DATA = mig.DATA
V3_PATH = os.path.join(DATA, "sliced_questions_v3.json")
OUT_DIR = os.path.join(DATA, "_slice_second_pass")
BLIND_PATCH_REL = "data/slice_verify/wp_verify_02_blind.json"
BLIND_PATCH_PATH = os.path.join(ROOT, *BLIND_PATCH_REL.split("/"))

TRUE_VERIFIED_METHODS = frozenset({"cas_verified", "blind_verified", "second_pass", "sympy", "manual"})
TRAILING_LEAK_RE = re.compile(
    r"(的值为|的值是|为|是|＝|=)\s*[+-]?(?:\d+(?:\.\d+)?|\d+/\d+)\s*[．.。]\s*$"
)


def mask_prompt(prompt: str) -> str:
    return TRAILING_LEAK_RE.sub(r"\1 ____．", prompt or "")


def content_sha16(x: dict) -> str:
    basis = (x.get("prompt") or "") + "\x00" + (x.get("solution") or "") + "\x00" + (x.get("answer_final") or "")
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:16]


def load_v3_items():
    items, _ = mig.build_state()
    return items


def cmd_prepare(chunk: int, text_only: bool, prefix: str, id_prefix: str = "") -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    items = load_v3_items()
    candidates = []
    for x in sorted(items, key=lambda y: y["id"]):
        if id_prefix and not x["id"].startswith(id_prefix):
            continue
        if x["status"] != "usable":
            continue
        if not x.get("gradable") or not x.get("answer_final"):
            continue
        if (x.get("verify") or {}).get("method") in TRUE_VERIFIED_METHODS:
            continue
        if text_only and (x.get("figures") or "![" in (x.get("prompt") or "")):
            continue
        entry = {
            "id": x["id"],
            "answer_type": x["answer_type"],
            "prompt": mask_prompt(x.get("prompt") or ""),
        }
        if x["answer_type"] == "choice" and x.get("options"):
            entry["options"] = x["options"]
        if not text_only and x.get("figures"):
            entry["figures"] = x["figures"]
        candidates.append(entry)

    n_chunks = 0
    for i in range(0, len(candidates), chunk):
        n_chunks += 1
        fname = f"blind_{prefix}_{n_chunks:02d}.json" if prefix else f"blind_{n_chunks:02d}.json"
        fpath = os.path.join(OUT_DIR, fname)
        with open(fpath, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(candidates[i : i + chunk], fh, ensure_ascii=False, indent=1)
            fh.write("\n")

    print(f"[slice_second_pass] 已写出 {n_chunks} 块盲测题包，共 {len(candidates)} 题 → {OUT_DIR}")
    return 0


def cmd_compare(prefix: str, emit_patch: bool, out_path: str = "") -> int:
    items = load_v3_items()
    by_id = {x["id"]: x for x in items}
    pat = re.compile(rf"^ans_{re.escape(prefix)}_\d+\.json$" if prefix else r"^ans_\d+\.json$")

    answers = {}
    if os.path.isdir(OUT_DIR):
        for name in sorted(os.listdir(OUT_DIR)):
            if pat.match(name):
                with open(os.path.join(OUT_DIR, name), "r", encoding="utf-8") as fh:
                    answers.update(json.load(fh))

    if not answers:
        print(f"[slice_second_pass] 未找到任何盲解答案文件（前缀={prefix!r}）")
        return 1

    now_iso = datetime.datetime.now().isoformat(timespec="seconds")
    agreed = []
    mismatches = []
    skipped = 0

    for qid in sorted(answers):
        x = by_id.get(qid)
        if not x or x["status"] not in ("usable", "verified") or not x.get("answer_final"):
            skipped += 1
            continue
        raw_ans = answers[qid]
        if isinstance(raw_ans, dict):
            mine = str(raw_ans.get("answer", "")).strip()
            deriv = str(raw_ans.get("derivation", "")).strip()
        else:
            mine = str(raw_ans).strip()
            deriv = ""
        if not mine:
            skipped += 1
            continue

        expected = str(x["answer_final"]).strip()
        ok = cas.answers_equal(mine, expected, x["answer_type"])
        if ok:
            note = f"独立无答案盲解复核一致（答案 {mine}）"
            if deriv:
                note += f" | 推导: {deriv[:120]}"
            agreed.append(
                {
                    "id": qid,
                    "requires_content_sha16_before": content_sha16(x),
                    "set": {
                        "verify": {
                            "method": "blind_verified",
                            "result": "agree",
                            "at": now_iso,
                            "note": note,
                        }
                    },
                }
            )
        else:
            mismatches.append(
                {
                    "id": qid,
                    "answer_type": x["answer_type"],
                    "db_answer": expected,
                    "blind_answer": mine,
                    "derivation": deriv,
                    "prompt_head": (x.get("prompt") or "")[:140],
                }
            )

    m_fname = f"mismatches_{prefix}.json" if prefix else "mismatches.json"
    m_path = os.path.join(OUT_DIR, m_fname)
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(m_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(mismatches, fh, ensure_ascii=False, indent=1)
        fh.write("\n")

    print(
        f"[slice_second_pass] 比对完成：一致 {len(agreed)} 题 | 矛盾 {len(mismatches)} 题（→ {m_path}）| 跳过 {skipped} 题"
    )

    if emit_patch:
        target_patch = out_path or BLIND_PATCH_PATH
        os.makedirs(os.path.dirname(target_patch), exist_ok=True)
        doc = {
            "wp": "WP8c",
            "title": "切片题库独立无答案盲解核验补丁 (second_pass 协议)",
            "generated_by": "scripts/slice_second_pass.py compare --emit-patch",
            "generated_at": now_iso,
            "summary": {
                "blind_verified_count": len(agreed),
                "mismatches_count": len(mismatches),
            },
            "verifications": agreed,
        }
        tmp = target_patch + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        os.replace(tmp, target_patch)
        print(f"[写入] {target_patch}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="切片题库独立无答案盲解复核工具")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_prep = sub.add_parser("prepare", help="生成剥离答案与解析的盲测分块文件")
    p_prep.add_argument("--chunk", type=int, default=30)
    p_prep.add_argument("--text-only", action="store_true")
    p_prep.add_argument("--prefix", default="s1")
    p_prep.add_argument("--id-prefix", default="", help="可选：仅筛选指定 id 前缀的切片")

    p_cmp = sub.add_parser("compare", help="对比独立盲解答案与库内答案，输出 mismatches 与核验补丁")
    p_cmp.add_argument("--prefix", default="s1")
    p_cmp.add_argument("--emit-patch", action="store_true")
    p_cmp.add_argument("--out", default="", help="可选：指定核验补丁输出路径（避免覆盖已有补丁）")

    args = ap.parse_args(argv)
    if args.cmd == "prepare":
        return cmd_prepare(args.chunk, args.text_only, args.prefix, id_prefix=args.id_prefix)
    return cmd_compare(args.prefix, args.emit_patch, out_path=args.out)


if __name__ == "__main__":
    sys.exit(main())
