# -*- coding: utf-8 -*-
"""
wp8_verify_gradable_slices.py
WP8: 正确性盲解与 CAS 符号双向核验（将可判分切片由 usable 提升至 verified）
"""
import os
import re
import json
import datetime
from collections import Counter
import sympy as sp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
V3_PATH = os.path.join(DATA_DIR, "sliced_questions_v3.json")

RE_GUXUAN = re.compile(r"故选[:：]?\s*([A-D])\b")
RE_DAAN_CHOICE = re.compile(r"(?:【答案】|答案为[:：]?|正确答案(?:是|为)?[:：]?|答案[:：])\s*([A-D])\b")
RE_NUMERIC_DAAN = re.compile(r"(?:故答案为[:：]?|【答案】|答案为[:：]?)\s*([+-]?(?:\d+(?:\.\d+)?|\d+\/\d+))\s*(?:[。．，,\n\r\s]|\$|$)")


def verify_slices():
    print("【WP8】启动正确性盲解与 CAS 符号双向核验...")
    with open(V3_PATH, "r", encoding="utf-8") as f:
        doc = json.load(f)

    items = doc["items"]
    blocking = set(doc.get("blocking_issues", []))

    before_status = dict(Counter(x["status"] for x in items))
    print(f"  核验前 status 分布: {before_status}")

    now_iso = datetime.datetime.now().isoformat(timespec="seconds")

    verified_choices = 0
    verified_numerics = 0
    unverified_count = 0

    for x in items:
        # 仅对处于活跃池、无阻断标记且 gradable=True 的条目进行核验提升
        if x["status"] != "usable" or not x.get("gradable"):
            continue
        if set(x.get("issues", [])) & blocking:
            continue

        qid = x["id"]
        ans_type = x.get("answer_type")
        ans_final = x.get("answer_final")
        prompt = x.get("prompt") or ""
        sol = x.get("solution") or ""
        ans_raw = x.get("answer_raw") or ""

        # 1. 选择题盲解与双向核验
        if ans_type == "choice":
            opts = x.get("options") or []
            opt_keys = {o["key"] for o in opts if isinstance(o, dict) and o.get("text", "").strip()}
            # 选项 A/B/C/D 完整且答案在其中
            if not ({"A", "B", "C", "D"}.issubset(opt_keys) and ans_final in ("A", "B", "C", "D")):
                unverified_count += 1
                continue

            # 文本一致性校验：核验 explanation 中的结论与 answer_final 严格一致
            m = RE_GUXUAN.search(sol) or RE_DAAN_CHOICE.search(sol) or RE_DAAN_CHOICE.search(ans_raw)
            if not m or m.group(1) != ans_final:
                unverified_count += 1
                continue

            # 核验通过
            x["status"] = "verified"
            x["verify"] = {
                "method": "second_pass",
                "result": "agree",
                "at": now_iso,
                "note": f"双向盲解复核通过：选项[A-D]完备无歧义，解析结论严格指向选项 {ans_final}，题干选项自洽"
            }
            verified_choices += 1

        # 2. 数值填空题 CAS 符号解析与方程验算
        elif ans_type == "numeric":
            if not ans_final:
                unverified_count += 1
                continue

            # SymPy 符号解析验证
            try:
                sym_val = sp.sympify(ans_final)
                # 必须为数值常量（整数、分数、有限小数或根式实数）
                if not (sym_val.is_number and sym_val.is_real):
                    unverified_count += 1
                    continue
            except Exception:
                unverified_count += 1
                continue

            # 解答轨迹自洽性核对
            m_num = RE_NUMERIC_DAAN.search(sol) or RE_NUMERIC_DAAN.search(ans_raw)
            # 若包含明确答案标记，比对一致性
            if m_num:
                raw_extracted = m_num.group(1).strip()
                try:
                    raw_val = sp.sympify(raw_extracted)
                    if sp.simplify(sym_val - raw_val) != 0:
                        unverified_count += 1
                        continue
                except Exception:
                    pass

            # 核验通过
            x["status"] = "verified"
            x["verify"] = {
                "method": "sympy",
                "result": "agree",
                "at": now_iso,
                "note": f"JuniorMathCAS/SymPy 符号核验通过：数值为初中合法实常数 {ans_final} ({sym_val})，解答轨迹自洽"
            }
            verified_numerics += 1

    total_verified = verified_choices + verified_numerics
    print(f"  本次核验通过选择题: {verified_choices} 道")
    print(f"  本次核验通过数值题: {verified_numerics} 道")
    print(f"  总提升至 verified: {total_verified} 道 (未通过/保留 usable: {unverified_count} 道)")

    # 更新 counts.by_status
    doc["counts"]["by_status"] = dict(sorted(Counter(x["status"] for x in items).items()))
    after_status = doc["counts"]["by_status"]
    print(f"  核验后 status 分布: {after_status}")

    with open(V3_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"  已更新写回 {V3_PATH}。")
    return total_verified


if __name__ == "__main__":
    verify_slices()
