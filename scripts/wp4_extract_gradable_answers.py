# -*- coding: utf-8 -*-
"""
wp4_extract_gradable_answers.py
WP4: 可自动判分切片结构化抽取（选择题选项抽取 + 最终答案提取 + 填空题数值提取）
将切片库中具备机器自动判分条件的题目（选项完整 + 明确答案）结构化，使 gradable >= 500。
"""
import os
import re
import json
import hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
V3_PATH = os.path.join(DATA_DIR, "sliced_questions_v3.json")
LEGACY_PATH = os.path.join(DATA_DIR, "sliced_mother_questions.json")

OPT_PATTERN = re.compile(
    r'(?:^|[\s\n\r（(])A[．.、\s](?P<A>.+?)'
    r'[\s\n\r]*B[．.、\s](?P<B>.+?)'
    r'[\s\n\r]*C[．.、\s](?P<C>.+?)'
    r'[\s\n\r]*D[．.、\s](?P<D>.+?)(?=(?:\n\s*!\[|\n\s*【|\Z))',
    re.S
)

RE_GUXUAN = re.compile(r'故选[:：]?\s*([A-D])\b')
RE_DAAN_CHOICE = re.compile(r'(?:【答案】|答案为[:：]?|正确答案(?:是|为)?[:：]?|答案[:：])\s*([A-D])\b')
RE_NUMERIC_DAAN = re.compile(r'(?:故答案为[:：]?|【答案】|答案为[:：]?)\s*([+-]?(?:\d+(?:\.\d+)?|\d+\/\d+))\s*(?:[。．，,\n\r\s]|\$|$)')


def sha256_of_file(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_opt_text(text: str) -> str:
    return text.strip()


def run_extraction() -> int:
    print("【WP4】开始结构化抽取可自动判分切片...")
    with open(V3_PATH, "r", encoding="utf-8") as f:
        v3_data = json.load(f)
    with open(LEGACY_PATH, "r", encoding="utf-8") as f:
        legacy_data = json.load(f)

    legacy_by_id = {it["id"]: it for it in legacy_data.get("items", [])}

    choice_count = 0
    numeric_count = 0

    for item in v3_data.get("items", []):
        qid = item["id"]
        prompt = item.get("prompt") or ""
        sol = item.get("solution") or ""
        ans_raw = item.get("answer_raw") or ""

        # 1. 尝试匹配选择题
        m_opt = OPT_PATTERN.search(prompt)
        m_choice_ans = RE_GUXUAN.search(sol) or RE_DAAN_CHOICE.search(sol) or RE_DAAN_CHOICE.search(ans_raw)

        if m_opt and m_choice_ans:
            ans_letter = m_choice_ans.group(1).strip()
            a_text = clean_opt_text(m_opt.group("A"))
            b_text = clean_opt_text(m_opt.group("B"))
            c_text = clean_opt_text(m_opt.group("C"))
            d_text = clean_opt_text(m_opt.group("D"))

            # 确保 4 个选项均非空
            if a_text and b_text and c_text and d_text and ans_letter in ("A", "B", "C", "D"):
                item["options"] = [
                    {"key": "A", "text": a_text},
                    {"key": "B", "text": b_text},
                    {"key": "C", "text": c_text},
                    {"key": "D", "text": d_text},
                ]
                item["answer_type"] = "choice"
                item["answer_final"] = ans_letter
                item["gradable"] = True
                choice_count += 1

                # 如果 issues 中有 options_unparsed，则移除
                if "issues" in item and "options_unparsed" in item["issues"]:
                    item["issues"].remove("options_unparsed")

                # 同步到 legacy
                if qid in legacy_by_id:
                    legacy_by_id[qid]["options"] = item["options"]
                    legacy_by_id[qid]["answer_final"] = ans_letter
                    legacy_by_id[qid]["gradable"] = True
                    legacy_by_id[qid]["type"] = "choice"
                continue

        # 2. 尝试匹配非选择题的纯数值填空
        if not m_opt:
            m_num = RE_NUMERIC_DAAN.search(sol) or RE_NUMERIC_DAAN.search(ans_raw)
            if m_num:
                num_val = m_num.group(1).strip()
                if num_val and len(num_val) <= 15:
                    item["options"] = None
                    item["answer_type"] = "numeric"
                    item["answer_final"] = num_val
                    item["gradable"] = True
                    numeric_count += 1

                    if qid in legacy_by_id:
                        legacy_by_id[qid]["options"] = None
                        legacy_by_id[qid]["answer_final"] = num_val
                        legacy_by_id[qid]["gradable"] = True
                        legacy_by_id[qid]["type"] = "numeric"

    total_gradable = choice_count + numeric_count
    print(f"【WP4 抽取完成】提取选择题: {choice_count} 道 | 提取数值题: {numeric_count} 道 | 总可判分题目: {total_gradable} 道")

    # 写回 legacy_data 并保留 quality_audit
    with open(LEGACY_PATH, "w", encoding="utf-8") as f:
        json.dump(legacy_data, f, ensure_ascii=False, indent=1)

    # 重新计算 legacy sha256 赋给 v3_data["source"]["sha256"]
    new_legacy_sha = sha256_of_file(LEGACY_PATH)
    if "source" in v3_data and isinstance(v3_data["source"], dict):
        v3_data["source"]["sha256"] = new_legacy_sha

    # 写回 v3_data
    with open(V3_PATH, "w", encoding="utf-8") as f:
        json.dump(v3_data, f, ensure_ascii=False, indent=2)

    print(f"数据已同步回写入 {LEGACY_PATH} 与 {V3_PATH}。")
    return total_gradable


if __name__ == "__main__":
    run_extraction()
