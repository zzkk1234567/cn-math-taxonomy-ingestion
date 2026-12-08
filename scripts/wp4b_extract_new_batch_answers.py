# -*- coding: utf-8 -*-
"""
wp4b_extract_new_batch_answers.py
WP4b：声明式新批次答案结构化抽取补丁生成器（严格遵守事件重放纪律，绝不直接修改 v3 或旧库）。

职责：
1. 读取 migrate_slices_v3.build_state（排除自身补丁文件），仅扫描尚未 gradable 的活跃条目
   （重点覆盖 WP1b / WP1b2 / WP1b3 / WP1c / WP1d / WP1e / WP1f 等新入库批次）；
2. 对三类高置信度条目生成声明式抽取补丁：
   - 已有完整 options 且已有合法 answer_final 但被写死 gradable=False 的选择题；
   - 题干含完整 A/B/C/D 选项且解析/answer_raw 中有唯一无冲突单选答案的选择题；
   - 非多空开放推导题中，answer_raw 或解析【答案】/故答案为为合法纯实数常量（经 SymPy 校验）的数值题；
3. 原子写出 data/slice_answer_extraction/wp4b_new_batch_answers.json（绑定 requires_prompt_sha16_before），
   由 migrate_slices_v3.py 统一重放，永不触碰 wp_verify_recovery.json 中既有 343 条目的前置哈希。

用法（在 cn-math-taxonomy 目录下）：
  python scripts/wp4b_extract_new_batch_answers.py --check
  python scripts/wp4b_extract_new_batch_answers.py --write
"""

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter

import sympy as sp

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import migrate_slices_v3 as mig

ROOT = mig.ROOT
OUT_REL = "data/slice_answer_extraction/wp4b_new_batch_answers.json"
OUT_PATH = os.path.join(ROOT, *OUT_REL.split("/"))

OPT_PATTERN = re.compile(
    r"(?:^|[\s\n\r（(])A[．.、\s]\s*(?P<A>.+?)"
    r"[\s\n\r]+B[．.、\s]\s*(?P<B>.+?)"
    r"[\s\n\r]+C[．.、\s]\s*(?P<C>.+?)"
    r"[\s\n\r]+D[．.、\s]\s*(?P<D>.+?)(?=(?:\n\s*!\[|\n\s*【|\Z))",
    re.S,
)
RE_GUXUAN = re.compile(r"故选[:：]?\s*([A-D])(?![A-Za-z])")
RE_DAAN_CHOICE = re.compile(r"(?:【\s*答案\s*】|答案为[:：]?|正确答案(?:是|为)?[:：]?|答案[:：])\s*([A-D])(?![A-Za-z])")
RE_PURE_NUM = re.compile(r"^[+-]?(?:\d+(?:\.\d+)?|\d+/\d+)$")
RE_NUMERIC_DAAN = re.compile(
    r"(?:故答案为[:：]?|【\s*答案\s*】|答案为[:：]?)\s*\$?\s*([+-]?(?:\d+(?:\.\d+)?|\d+/\d+))\s*\$?\s*(?:[。．，,\n\r\s]|$)"
)
MULTI_PART_RE = re.compile(r"[（(]\s*2\s*[）)]|证明|说明理由")


def sha16(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


def is_valid_real_number(val: str) -> bool:
    if not val or len(val) > 15 or not RE_PURE_NUM.match(val):
        return False
    try:
        sym = sp.sympify(val)
        return bool(sym.is_number and sym.is_real)
    except Exception:
        return False


def extract_for_item(item: dict):
    """返回 (set_dict, reason) 或 (None, None)。"""
    prompt = item.get("prompt") or ""
    sol = item.get("solution") or ""
    ans_raw = (item.get("answer_raw") or "").strip()

    # 规则 1：已有完整 options 与合法 answer_final 的选择题（直接升级 gradable=True）
    opts = item.get("options")
    af = (item.get("answer_final") or "").strip()
    if isinstance(opts, list) and len(opts) >= 2:
        keys = {o.get("key") for o in opts if isinstance(o, dict) and (o.get("text") or "").strip()}
        if af and af in keys:
            return (
                {
                    "answer_type": "choice",
                    "options": opts,
                    "answer_final": af,
                    "gradable": True,
                },
                "choice_already_parsed",
            )
        # 已有选项但缺 answer_final：从解析/answer_raw 抽取
        m_sol = RE_GUXUAN.search(sol) or RE_DAAN_CHOICE.search(sol)
        m_raw = RE_DAAN_CHOICE.search(ans_raw) or (re.match(r"^([A-D])$", ans_raw) if ans_raw else None)
        cand_sol = m_sol.group(1) if m_sol else None
        cand_raw = m_raw.group(1) if m_raw else None
        if cand_sol and cand_raw and cand_sol != cand_raw:
            return None, None
        cand = cand_sol or cand_raw
        if cand and cand in keys:
            return (
                {
                    "answer_type": "choice",
                    "options": opts,
                    "answer_final": cand,
                    "gradable": True,
                },
                "choice_answer_recovered",
            )
        return None, None

    # 规则 2：题干中含未解析的 A/B/C/D 选项
    m_opt = OPT_PATTERN.search(mig.clean_text(prompt))
    if m_opt:
        parsed_opts = [
            {"key": k, "text": m_opt.group(k).strip()}
            for k in ("A", "B", "C", "D")
        ]
        if all(o["text"] for o in parsed_opts):
            m_sol = RE_GUXUAN.search(sol) or RE_DAAN_CHOICE.search(sol)
            m_raw = RE_DAAN_CHOICE.search(ans_raw) or (re.match(r"^([A-D])$", ans_raw) if ans_raw else None)
            cand_sol = m_sol.group(1) if m_sol else None
            cand_raw = m_raw.group(1) if m_raw else None
            if cand_sol and cand_raw and cand_sol != cand_raw:
                return None, None
            cand = cand_sol or cand_raw
            if cand in ("A", "B", "C", "D"):
                return (
                    {
                        "answer_type": "choice",
                        "options": parsed_opts,
                        "answer_final": cand,
                        "gradable": True,
                    },
                    "choice_parsed_from_prompt",
                )
        return None, None

    # 规则 3：单问数值填空/简答题（排除多问/证明题，避免误抓中间数字）
    if item.get("answer_type") in ("proof", "open"):
        return None, None
    clean_p = mig.clean_text(prompt)
    if MULTI_PART_RE.search(clean_p):
        return None, None

    cand_num = None
    raw_clean = ans_raw.strip().strip("$").strip()
    if is_valid_real_number(raw_clean):
        cand_num = raw_clean
    else:
        m_num = RE_NUMERIC_DAAN.search(ans_raw) or RE_NUMERIC_DAAN.search(sol)
        if m_num and is_valid_real_number(m_num.group(1).strip()):
            cand_num = m_num.group(1).strip()

    if cand_num:
        return (
            {
                "answer_type": "numeric",
                "options": None,
                "answer_final": cand_num,
                "gradable": True,
            },
            "numeric_exact",
        )

    return None, None


def main(argv=None):
    ap = argparse.ArgumentParser(description="WP4b: 声明式新批次可判分答案抽取补丁生成器")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="仅统计不写盘")
    g.add_argument("--write", action="store_true", help="写出 data/slice_answer_extraction/wp4b_new_batch_answers.json")
    args = ap.parse_args(argv)

    items, _ = mig.build_state(exclude=(OUT_REL,))
    answers = []
    reasons = Counter()

    for x in sorted(items, key=lambda y: y["id"]):
        if x["status"] not in ("usable", "verified"):
            continue
        if x.get("gradable"):
            continue
        # 严禁触碰已有 verify 记录的条目，确保既有核验前提哈希不受影响
        if (x.get("verify") or {}).get("method") is not None:
            continue
        extracted, reason = extract_for_item(x)
        if not extracted:
            continue
        answers.append(
            {
                "id": x["id"],
                "requires_prompt_sha16_before": sha16(x.get("prompt") or ""),
                "reason": reason,
                "set": extracted,
            }
        )
        reasons[reason] += 1

    print("[WP4b] 新增可自动判分补丁: %d 条 %s" % (len(answers), dict(reasons)))
    if not args.write:
        return 0

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    doc = {
        "wp": "WP4b",
        "title": "新批次（WP1b/1c/1d/1e/1f 等）选择题与纯数值填空题声明式答案结构化抽取补丁",
        "generated_by": "scripts/wp4b_extract_new_batch_answers.py",
        "summary": {
            "total": len(answers),
            "by_reason": dict(reasons),
        },
        "answers": answers,
    }
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, OUT_PATH)
    print("[写入] %s" % OUT_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
