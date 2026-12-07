# -*- coding: utf-8 -*-
"""
enrich_topics_metadata.py
元数据扩展：为初中数学正式知识点（cnm_NNN，369个）新增两个字段：
  - exam_frequency: 题库现有真题语料中的经验出现频率（不是官方考纲统计）
  - syllabus_status: 依据《义务教育数学课程标准（2022年版据2025年修订复核）》标注的
    "*"选学标记，衍生出的大纲地位（required / elective / partial_elective）

只追加/覆写这两个字段，不改动 topics.json 中任何其他字段、任何其他学科
（语文/英语/物理）或其他数学分段（小学 cnm_p*、高中 cnm_h*）的知识点。
可重复运行（幂等）：每次都从源头重新计算，不依赖上一次运行结果。

用法（在 cn-math-taxonomy 目录下）：
  python scripts/enrich_topics_metadata.py --check   # 只打印统计，不写文件
  python scripts/enrich_topics_metadata.py --write   # 写回 data/topics.json
"""
import argparse
import json
import os
import re
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
TOPICS_PATH = os.path.join(DATA, "topics.json")
STANDARDS_PATH = os.path.join(DATA, "cn-curriculum-standards.json")
V3_PATH = os.path.join(DATA, "sliced_questions_v3.json")

JUNIOR_ID_RE = re.compile(r"^cnm_\d{3}$")
EXAM_EXTRACTORS = ("ten_year_pdf", "beijing_zhongkao_real", "beijing_midterm_real")
ACTIVE_STATUSES = ("usable", "verified")

EXAM_FREQUENCY_BASIS = (
    "基于题库活跃池（usable+verified）中来源于真题类提取器（十年真题PDF/北京中考真题/北京期中真题）"
    "的题目，按题目的 labels.skills 归属统计该知识点出现在多少个不同的真实考试场次（按年份+地区+批次"
    "规范化去重，如\"2023北京中考\"\"2022海淀区二模\"）。这只是题库现有真题收录范围内的经验频率，"
    "不是官方考纲的真实统计，也不代表该知识点在中考中的实际重要程度——题库对\"圆\"等章节的真题收录"
    "本身并不系统（见 circle_chapter_coverage_check.md），所以 0 不代表零考查，只代表题库现在没收到。"
)

SYLLABUS_STATUS_BASIS = (
    "依据《义务教育数学课程标准（2022年版，已按2025年修订公开转写文本复核，见 "
    "docs/moe2025-alignment.md）》第四学段【内容要求】原文的\"*\"选学标记：required=该知识点引用的全部"
    "课标条款均为必学内容；elective=引用的课标条款整条标为选学（如三元一次方程组、尺规作图作切线、"
    "切线长定理的证明）；partial_elective=课标条款本身是必学内容，但其中一个分句（通常是某个结论的"
    "\"证明\"要求）被标为选学，知识点本身仍需要掌握，只是不要求掌握该证明过程。"
)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def canonicalize_exam(mother_source):
    """把 provenance.mother_source 的各种书写形式规范化成 (年份, 考试key)；无法识别返回 None。"""
    if not mother_source:
        return None
    m = re.match(r"^(\d{4}-\d{4})北京名校期中真题·(.+)$", mother_source)
    if m:
        yr, region = m.groups()
        return (yr, "%s期中真题·%s" % (yr, region))
    m = re.match(r"^(\d{4})年北京市中考数学真题", mother_source)
    if m:
        yr = m.group(1)
        return (yr, "%s北京中考" % yr)
    m = re.match(r"^(\d{4})•北京$", mother_source)
    if m:
        yr = m.group(1)
        return (yr, "%s北京中考" % yr)
    m = re.match(r"^(\d{4})•北京(一模|二模)$", mother_source)
    if m:
        yr, mt = m.groups()
        return (yr, "%s北京%s" % (yr, mt))
    m = re.match(r"^(\d{4})•(.+?)(一模|二模)$", mother_source)
    if m:
        yr, region, mt = m.groups()
        return (yr, "%s%s%s" % (yr, region, mt))
    return None


def compute_exam_frequency(v3_doc):
    """返回 {skill_id: {"count": int, "exams": sorted[str]}}；只统计活跃池的真题类条目。"""
    skill_exam_sets = defaultdict(set)
    n_exam_items = 0
    n_unparsed = 0
    for x in v3_doc["items"]:
        if x["status"] not in ACTIVE_STATUSES:
            continue
        prov = x.get("provenance") or {}
        if prov.get("extractor") not in EXAM_EXTRACTORS:
            continue
        canon = canonicalize_exam(prov.get("mother_source"))
        if canon is None:
            n_unparsed += 1
            continue
        n_exam_items += 1
        _, exam_key = canon
        for sk in (x.get("labels") or {}).get("skills") or []:
            skill_exam_sets[sk].add(exam_key)
    result = {sk: {"count": len(exams), "exams": sorted(exams)} for sk, exams in skill_exam_sets.items()}
    return result, n_exam_items, n_unparsed


def classify_standard_item(it):
    """单条课标条目的选学状态：elective（整条）/ partial_elective（文本含*，某分句选学）/ required。"""
    if it.get("elective") is True:
        return "elective"
    if "*" in (it.get("text") or ""):
        return "partial_elective"
    return "required"


def compute_syllabus_status(topic, std_status_by_id):
    """综合该知识点引用的全部课标条款，取状态里最"弱"的一个（elective > partial_elective > required）。"""
    statuses = set()
    refs = []
    for s in topic.get("standards") or []:
        sid = s.get("id")
        st = std_status_by_id.get(sid, "required")
        statuses.add(st)
        if st != "required":
            refs.append(sid)
    if "elective" in statuses:
        return "elective", refs
    if "partial_elective" in statuses:
        return "partial_elective", refs
    return "required", []


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    if not args.check and not args.write:
        args.check = True

    topics = load(TOPICS_PATH)
    cstd = load(STANDARDS_PATH)
    v3 = load(V3_PATH)

    junior_topics = [t for t in topics if JUNIOR_ID_RE.match(t.get("id", ""))]
    print("初中正式知识点: %d 条" % len(junior_topics))

    # --- exam_frequency ---
    freq_by_skill, n_exam_items, n_unparsed = compute_exam_frequency(v3)
    print("参与统计的活跃池真题题目: %d 条（无法解析考试场次已排除 %d 条）" % (n_exam_items, n_unparsed))
    all_exams = set()
    for v in freq_by_skill.values():
        all_exams.update(v["exams"])
    print("不同考试场次总数: %d" % len(all_exams))

    # --- syllabus_status ---
    stage4_items = {it["id"]: it for it in cstd["items"] if str(it.get("id", "")).startswith("cms-2022:4.")}
    std_status_by_id = {sid: classify_standard_item(it) for sid, it in stage4_items.items()}
    print("第四学段课标条目: %d 条，其中 elective %d / partial_elective %d" % (
        len(stage4_items),
        sum(1 for v in std_status_by_id.values() if v == "elective"),
        sum(1 for v in std_status_by_id.values() if v == "partial_elective"),
    ))

    freq_counter = Counter()
    status_counter = Counter()
    exceptions = []
    for t in junior_topics:
        tid = t["id"]
        fr = freq_by_skill.get(tid)
        count = fr["count"] if fr else 0
        exams = fr["exams"] if fr else []
        freq_counter[count > 0] += 1

        status, refs = compute_syllabus_status(t, std_status_by_id)
        status_counter[status] += 1
        if status != "required":
            exceptions.append((tid, t["name"], status, refs))

        if args.write:
            t["exam_frequency"] = {
                "count": count,
                "exams": exams,
                "basis": EXAM_FREQUENCY_BASIS,
            }
            t["syllabus_status"] = {
                "status": status,
                "basis": SYLLABUS_STATUS_BASIS,
            }
            if refs:
                t["syllabus_status"]["standard_refs"] = refs

    print("\nexam_frequency: 有真题收录 %d 个知识点，暂无收录 %d 个" % (
        freq_counter.get(True, 0), freq_counter.get(False, 0)))
    print("syllabus_status 分布: %s" % dict(status_counter))
    print("\n非 required 的知识点（%d 个）：" % len(exceptions))
    for tid, name, status, refs in exceptions:
        print("  %s %s -> %s (%s)" % (tid, name, status, ", ".join(refs)))

    if args.write:
        dump(TOPICS_PATH, topics)
        print("\n已写回 %s" % TOPICS_PATH)
    else:
        print("\n[--check] 未写入任何文件")


def dump(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


if __name__ == "__main__":
    main()
