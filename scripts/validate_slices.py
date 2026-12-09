# -*- coding: utf-8 -*-
"""
validate_slices.py — 切片题库 v3 逐条校验与质量基线报表（题库质量提升方案 WP0）

与旧 validate.py 中的切片检查不同，这里逐条按 schemas/slice.schema.json 校验，
并输出真实的质量分布，而不是“100% 合规”的计数结论。

用法（在 cn-math-taxonomy 目录下）：
  python scripts/validate_slices.py                # 结构校验 + 与旧库对账
  python scripts/validate_slices.py --report       # 另生成 reports/slice_quality/<日期>.json / .md
  python scripts/validate_slices.py --strict       # 活跃池出现阻断性问题即失败（WP10 GATE-13 启用）

退出码：0 通过；1 结构或一致性错误；2 --strict 下活跃池不达标
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
V3_PATH = os.path.join(DATA, "sliced_questions_v3.json")
LEGACY_PATH = os.path.join(DATA, "sliced_mother_questions.json")
SCHEMA_PATH = os.path.join(ROOT, "schemas", "slice.schema.json")
REPORT_DIR = os.path.join(ROOT, "reports", "slice_quality")

ACTIVE = ("usable", "verified")
GUXUAN = re.compile(r"故选[:：]?\s*[A-D]")
ANS_LETTER = re.compile(r"【答案】\s*[A-D]\b")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


_VEC_CACHE = {}


def _is_vector(path):
    """WMF（含可放置头 D7CDC69A）或 EMF（偏移 40 处为 ' EMF'）。"""
    if path not in _VEC_CACHE:
        try:
            with open(path, "rb") as f:
                h = f.read(44)
            _VEC_CACHE[path] = h[:4] == b"\xd7\xcd\xc6\x9a" or h[:2] in (b"\x01\x00", b"\x02\x00") and h[2:4] == b"\x09\x00" \
                or (len(h) >= 44 and h[40:44] == b" EMF")
        except OSError:
            _VEC_CACHE[path] = False
    return _VEC_CACHE[path]


# ---- 结构校验 -------------------------------------------------------------
def _schema_errors(items, schema):
    """优先用 jsonschema；环境未安装时退化为 required / enum / 类型的最小检查。"""
    errs = []
    try:
        import jsonschema  # noqa: F401
        from jsonschema import Draft7Validator
        v = Draft7Validator(schema)
        for x in items:
            for e in v.iter_errors(x):
                path = "/".join(str(p) for p in e.absolute_path) or "(root)"
                errs.append("%s: %s → %s" % (x.get("id", "?"), path, e.message[:160]))
        return errs, "jsonschema"
    except ImportError:
        pass
    props = schema["properties"]
    req = schema["required"]
    enums = {k: set(map(lambda z: json.dumps(z), p["enum"])) for k, p in props.items() if "enum" in p}
    issue_enum = set(props["issues"]["items"]["enum"])
    allowed = set(props)
    nested_specs = {}
    for nk in ("labels", "provenance", "verify", "hints"):
        ns = props.get(nk) or {}
        if ns.get("type") == "object" and isinstance(ns.get("properties"), dict):
            nested_specs[nk] = (
                set(ns.get("required") or []),
                set(ns["properties"].keys()),
                bool(ns.get("additionalProperties", True)),
                {
                    pk: set(map(lambda z: json.dumps(z), ps["enum"]))
                    for pk, ps in ns["properties"].items()
                    if "enum" in ps
                },
            )
    for x in items:
        qid = x.get("id", "?")
        for k in req:
            if k not in x:
                errs.append("%s: 缺少字段 %s" % (qid, k))
        for k in x:
            if k not in allowed:
                errs.append("%s: 多余字段 %s" % (qid, k))
        for k, vals in enums.items():
            if k in x and json.dumps(x[k]) not in vals:
                errs.append("%s: %s=%r 不在枚举内" % (qid, k, x[k]))
        for nk, (nreq, nallowed, nadd, nenums) in nested_specs.items():
            obj = x.get(nk)
            if not isinstance(obj, dict):
                continue
            for rk in nreq:
                if rk not in obj:
                    errs.append("%s: %s 缺少字段 %s" % (qid, nk, rk))
            if not nadd:
                for ok in obj:
                    if ok not in nallowed:
                        errs.append("%s: %s 多余字段 %s" % (qid, nk, ok))
            for ek, evals in nenums.items():
                if ek in obj and json.dumps(obj[ek]) not in evals:
                    errs.append("%s: %s/%s=%r 不在枚举内" % (qid, nk, ek, obj[ek]))
        for i in x.get("issues", []):
            if i not in issue_enum:
                errs.append("%s: 未知 issue %s" % (qid, i))
        if not isinstance(x.get("prompt"), str) or not x.get("prompt"):
            errs.append("%s: prompt 为空" % qid)
        if x.get("gradable") and not x.get("answer_final"):
            errs.append("%s: gradable=true 但 answer_final 为空" % qid)
    return errs, "builtin-fallback"


def _semantic_errors(doc, legacy_doc, legacy_sha):
    errs, warns = [], []
    items = doc.get("items", [])
    ids = [x.get("id") for x in items]
    dup_ids = [k for k, v in Counter(ids).items() if v > 1]
    if dup_ids:
        errs.append("id 重复：%s" % dup_ids[:10])
    idset = set(ids)
    by_id = {x["id"]: x for x in items}

    # counts 与实际一致
    c = doc.get("counts", {})
    if c.get("total") != len(items):
        errs.append("counts.total=%s 与实际 %d 不符" % (c.get("total"), len(items)))
    real_status = dict(sorted(Counter(x["status"] for x in items).items()))
    if c.get("by_status") != real_status:
        errs.append("counts.by_status 与实际不符：%s vs %s" % (c.get("by_status"), real_status))

    blocking = set(doc.get("blocking_issues", []))
    for x in items:
        qid, st, iss = x["id"], x["status"], set(x["issues"])
        if "placeholder_answer" in iss and st in ACTIVE:
            errs.append("%s: 占位答案却处于 %s" % (qid, st))
        if st == "verified" and (iss & blocking):
            errs.append("%s: verified 条目仍带阻断问题 %s" % (qid, sorted(iss & blocking)))
        if st == "verified" and (x.get("verify") or {}).get("method") == "extract_checked":
            errs.append("%s: extract_checked 仅代表格式自检，不得标记为 status=verified" % qid)
        if x.get("gradable") and x.get("answer_type") == "choice":
            keys = {o["key"] for o in (x.get("options") or [])}
            if x.get("answer_final") not in keys:
                errs.append("%s: 选择题答案 %r 不在选项 %s 中" % (qid, x.get("answer_final"), sorted(keys)))
        cid = x["dedup"].get("canonical_id")
        if cid is not None and (cid == qid or cid not in idset):
            errs.append("%s: dedup.canonical_id=%s 无效" % (qid, cid))
        elif cid is not None and by_id[cid]["status"] == "retired":
            errs.append("%s: 主条目 %s 已退役（别名链断裂）" % (qid, cid))
        elif cid is not None and by_id[cid]["dedup"]["stem_hash"] != x["dedup"]["stem_hash"]:
            errs.append("%s: 主条目 %s 题干哈希不同" % (qid, cid))
        inline = re.findall(r"!\[[^\]]*\]\((figures/[^)]+)\)", (x.get("prompt") or "") + (x.get("solution") or ""))
        for f in set(x.get("figures", []) + x.get("solution_figures", []) + inline):
            if not os.path.exists(os.path.join(DATA, f)):
                errs.append("%s: 配图缺失 %s" % (qid, f))
        for f in set(inline):
            if _is_vector(os.path.join(DATA, f)):
                errs.append("%s: %s 是 WMF/EMF 矢量文件（扩展名不符，浏览器无法显示）" % (qid, f))
        if x.get("needs_figure") != ("needs_figure" in iss):
            errs.append("%s: needs_figure 字段与 issues 标记不一致" % qid)
        decs = x.get("decisions") or []
        if st == "retired" and not decs:
            errs.append("%s: retired 但没有任何处置决策记录（只能通过 data/slice_decisions/ 退役）" % qid)
        if decs and decs[-1]["set_status"] != st:
            errs.append("%s: status=%s 与最后一条决策 %s→%s 不一致"
                        % (qid, st, decs[-1]["file"], decs[-1]["set_status"]))

    # 模型标签：必须是 models.json 中的规范 id 或 null（别名只能出现在 model_canonical.json 中）
    try:
        with open(os.path.join(DATA, "models.json"), encoding="utf-8") as f:
            model_ids = {m["id"] for m in json.load(f)["models"]}
        cp = os.path.join(DATA, "mappings", "model_canonical.json")
        aliases = _load(cp).get("aliases", {}) if os.path.exists(cp) else {}
        badm = Counter(x["labels"]["model_id"] for x in items if x["status"] != "retired"
                       and x["labels"]["model_id"] is not None
                       and (x["labels"]["model_id"] not in model_ids or x["labels"]["model_id"] in aliases))
        for mid, n in badm.items():
            errs.append("模型标签 %s 不是规范 id（%d 条）" % (mid, n))
    except (OSError, KeyError, ValueError) as e:
        warns.append("无法读取 models.json 校验模型标签：%s" % e)

    # 分值字段一致性：exam_score 与 exam_score_source 必须同时为空或同时非空；有值时须为正整数
    for x in items:
        prov = x.get("provenance") or {}
        es, ess = prov.get("exam_score"), prov.get("exam_score_source")
        if (es is None) != (ess is None):
            errs.append("%s: exam_score 与 exam_score_source 不一致（%r / %r）" % (x["id"], es, ess))
        elif es is not None and (not isinstance(es, int) or isinstance(es, bool) or es <= 0):
            errs.append("%s: exam_score=%r 不是正整数" % (x["id"], es))

    # 技能标签：必须全部是 topics.json 中存在的知识点
    try:
        tp = _load(os.path.join(DATA, "topics.json"))
        tl = tp if isinstance(tp, list) else next(vv for vv in tp.values() if isinstance(vv, list))
        tids = {t["id"] for t in tl}
        bads = Counter(k for x in items if x["status"] != "retired" for k in x["labels"]["skills"] if k not in tids)
        for k, n in bads.items():
            errs.append("技能 %s 不在 topics.json 中（%d 条）" % (k, n))
    except (OSError, KeyError, ValueError, StopIteration) as e:
        warns.append("无法读取 topics.json 校验技能：%s" % e)

    # 别名表：覆盖全部退役条目；有替代的必须指向未退役条目
    alias_path = os.path.join(DATA, "slice_id_aliases.json")
    if os.path.exists(alias_path):
        al = _load(alias_path).get("aliases", {})
        retired = {x["id"] for x in items if x["status"] == "retired"}
        if set(al) != retired:
            errs.append("别名表与退役条目不一致：缺 %d 条，多 %d 条" % (len(retired - set(al)), len(set(al) - retired)))
        for k, v in al.items():
            t = v.get("target")
            if t is not None and (t not in by_id or by_id[t]["status"] == "retired"):
                errs.append("别名 %s → %s 指向不存在或已退役的条目" % (k, t))
    elif any(x["status"] == "retired" for x in items):
        warns.append("未找到 data/slice_id_aliases.json，请运行 migrate_slices_v3.py")

    # 与旧库对账
    if legacy_doc is not None:
        old = legacy_doc.get("items", [])
        extra = items[len(old):]
        bad_extra = [x["id"] for x in extra if not (x.get("legacy") or {}).get("added_by")]
        if bad_extra:
            errs.append("旧库之外的条目必须来自 data/slice_additions（legacy.added_by）：%s" % bad_extra[:5])
        if [o["id"] for o in old] != ids[:len(old)]:
            old_ids = set(o["id"] for o in old)
            errs.append("与旧库 id 集合/顺序不一致：仅旧库 %d 条，仅 v3 %d 条"
                        % (len(old_ids - idset), len(idset - old_ids) - len(extra)))
        else:
            for o, x in zip(old, items):
                patched = {f for p in x.get("patches", []) for f in p["fields"]}
                if "prompt" not in patched and (o.get("prompt") or o.get("content") or "") != x["prompt"]:
                    errs.append("%s: prompt 与旧库不一致" % x["id"])
                if o.get("answer") != x["answer_raw"]:
                    errs.append("%s: answer_raw 与旧库不一致（补丁不得修改 answer_raw）" % x["id"])
                if "solution" not in patched and o.get("explanation") != x["solution"]:
                    errs.append("%s: 解析原文与旧库不一致" % x["id"])
        src_sha = doc.get("source", {}).get("sha256")
        if src_sha and legacy_sha and src_sha != legacy_sha:
            warns.append("v3 由旧库 sha=%s… 生成，旧库现为 %s…，已过期，请重跑 migrate_slices_v3.py"
                         % (src_sha[:12], legacy_sha[:12]))
    return errs, warns


# ---- 质量统计 -------------------------------------------------------------
def build_stats(doc):
    items = doc["items"]
    blocking = set(doc.get("blocking_issues", []))
    active = [x for x in items if x["status"] in ACTIVE]
    issue_names = list(doc.get("counts", {}).get("by_issue", {}).keys())

    def blocked(x):
        return bool(set(x["issues"]) & blocking)

    groups = defaultdict(list)
    for x in items:
        groups[x["dedup"]["stem_hash"]].append(x)
    dup_groups = [g for g in groups.values() if len(g) > 1]
    active_groups = defaultdict(int)
    for x in active:
        if x["dedup"]["canonical_id"] is None:
            active_groups[x["dedup"]["stem_hash"]] += 1
    active_redundant = sum(n - 1 for n in active_groups.values() if n > 1)

    by_ext = defaultdict(Counter)
    for x in items:
        by_ext[x["provenance"]["extractor"]][x["status"]] += 1
        if x["status"] in ACTIVE and not blocked(x):
            by_ext[x["provenance"]["extractor"]]["clean_active"] += 1

    def txt(x):
        return (x.get("answer_raw") or "") + (x.get("solution") or "")

    s = {
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "source_sha256": doc.get("source", {}).get("sha256"),
        "schema_version": doc.get("schema_version"),
        "total": len(items),
        "by_status": dict(Counter(x["status"] for x in items)),
        "retired_by_reason": dict(Counter(x["decisions"][-1]["reason"] for x in items
                                          if x["status"] == "retired" and x.get("decisions"))),
        "active": len(active),
        "clean_active": sum(1 for x in active if not blocked(x)),
        "by_issue_all": {i: sum(1 for x in items if i in x["issues"]) for i in issue_names},
        "by_issue_active": {i: sum(1 for x in active if i in x["issues"]) for i in issue_names},
        "by_extractor": {k: dict(v) for k, v in sorted(by_ext.items(), key=lambda kv: -sum(
            n for s_, n in kv[1].items() if s_ != "clean_active"))},
        "answer_type": dict(Counter(x["answer_type"] for x in items)),
        "answer_final_filled": sum(1 for x in items if x.get("answer_final")),
        "gradable": sum(1 for x in items if x.get("gradable")),
        "extract_checked": sum(1 for x in items if (x.get("verify") or {}).get("method") == "extract_checked"),
        "verified": sum(1 for x in items if x["status"] == "verified"),
        "exam_score_filled": sum(1 for x in items if (x.get("provenance") or {}).get("exam_score") is not None),
        "label_source": dict(Counter(x["labels"]["label_source"] for x in items)),
        "model_id_null": sum(1 for x in items if x["labels"]["model_id"] is None),
        "model_id_top": Counter(x["labels"]["model_id"] for x in items).most_common(10),
        "dup_groups": len(dup_groups),
        "dup_items": sum(len(g) for g in dup_groups),
        "active_redundant_dups": active_redundant,
        "opportunity": {
            "options_unparsed": sum(1 for x in items if "options_unparsed" in x["issues"]),
            "guxuan_letter_extractable": sum(1 for x in items if GUXUAN.search(txt(x))),
            "answer_tag_letter": sum(1 for x in items if ANS_LETTER.search(x.get("answer_raw") or "")),
        },
        "kpi": {},
    }
    unresolved_ph = sum(1 for x in items
                        if "placeholder_answer" in x["issues"] and x["status"] != "retired")
    sup_garb_active = sum(1 for x in active if {"lost_superscript_suspect", "ocr_garbage_suspect"} & set(x["issues"]))
    s["kpi"] = {
        "未处置的占位题（非 retired）": [unresolved_ph, "0", "0"],
        "结构校验错误": [None, "0", "0"],  # 由 validate_file 回填
        "有 answer_final 的题": [s["answer_final_filled"], "≥1500", "≥2500"],
        "可自动判分（gradable）": [s["gradable"], "≥500", "≥900"],
        "活跃池上标/乱码嫌疑": [sup_garb_active, "0", "0"],
        "活跃池“如图”缺图": [s["by_issue_active"].get("needs_figure", 0), "0（排除出练习池）", "补图 ≥50%"],
        "活跃池冗余重复题": [active_redundant, "0", "0"],
        "格式自检（extract_checked）": [s["extract_checked"], "—", "—"],
        "verified 条目（真实盲解/CAS/人工）": [s["verified"], "可判分题的 ≥30%", "可判分题的 ≥80%"],
        "model_id 抽检准确率（100 条）": ["未抽检", "≥85%", "≥90%"],
    }
    return s


def write_report(stats, errors, warns, tag):
    os.makedirs(REPORT_DIR, exist_ok=True)
    jpath = os.path.join(REPORT_DIR, "%s.json" % tag)
    mpath = os.path.join(REPORT_DIR, "%s.md" % tag)
    out = dict(stats, schema_errors=len(errors), warnings=warns)
    with open(jpath, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    s = stats
    L = []
    L.append("# 切片题库质量报表 %s" % tag)
    L.append("")
    L.append("- 生成时间：%s；schema v%s；源文件 sha256 `%s…`" % (s["generated_at"], s["schema_version"], (s["source_sha256"] or "")[:16]))
    L.append("- 结构校验错误：**%d**；警告：%d" % (len(errors), len(warns)))
    L.append("- 总条目 %d；活跃池（usable+verified）%d；其中**无阻断问题的“干净”条目 %d**"
             % (s["total"], s["active"], s["clean_active"]))
    L.append("")
    L.append("## 一、验收指标")
    L.append("")
    L.append("| 指标 | 当前 | 阶段一目标 | 阶段二目标 |")
    L.append("|---|---|---|---|")
    for k, (cur, a, b) in s["kpi"].items():
        L.append("| %s | %s | %s | %s |" % (k, cur, a, b))
    L.append("")
    L.append("## 二、状态分布")
    L.append("")
    L.append("| 状态 | 条数 |")
    L.append("|---|---|")
    for st in ("retired", "draft", "usable", "verified"):
        L.append("| %s | %d |" % (st, s["by_status"].get(st, 0)))
    if s.get("retired_by_reason"):
        L.append("")
        L.append("退役原因：" + "；".join("%s %d 条" % (k, v) for k, v in sorted(s["retired_by_reason"].items())))
    L.append("")
    L.append("## 三、问题标记分布")
    L.append("")
    L.append("| 问题 | 全库 | 活跃池 |")
    L.append("|---|---|---|")
    for k, v in s["by_issue_all"].items():
        L.append("| %s | %d | %d |" % (k, v, s["by_issue_active"].get(k, 0)))
    L.append("")
    L.append("## 四、按来源抽取器")
    L.append("")
    L.append("| 抽取器 | draft | usable | verified | retired | 干净活跃 |")
    L.append("|---|---|---|---|---|---|")
    for k, v in s["by_extractor"].items():
        L.append("| %s | %d | %d | %d | %d | %d |" % (k, v.get("draft", 0), v.get("usable", 0),
                                                 v.get("verified", 0), v.get("retired", 0), v.get("clean_active", 0)))
    L.append("")
    L.append("## 五、标注与判分")
    L.append("")
    L.append("- 题型：%s" % s["answer_type"])
    L.append("- 标签来源：%s；model_id 为空：%d" % (s["label_source"], s["model_id_null"]))
    L.append("- model_id 前 10：")
    for m, n in s["model_id_top"]:
        L.append("  - `%s`：%d" % (m, n))
    L.append("- 题干重复：%d 组 / %d 条；活跃池冗余 %d 条" % (s["dup_groups"], s["dup_items"], s["active_redundant_dups"]))
    L.append("")
    L.append("## 六、WP4 可提取潜力")
    L.append("")
    o = s["opportunity"]
    L.append("- 题干含 A~D 但未结构化：%d" % o["options_unparsed"])
    L.append("- 解析含“故选X”：%d；答案以“【答案】X”开头：%d" % (o["guxuan_letter_extractable"], o["answer_tag_letter"]))
    if warns:
        L.append("")
        L.append("## 警告")
        L.append("")
        for w in warns:
            L.append("- %s" % w)
    if errors:
        L.append("")
        L.append("## 结构错误（前 50 条）")
        L.append("")
        for e in errors[:50]:
            L.append("- %s" % e)
    with open(mpath, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    return jpath, mpath


# ---- 入口 -----------------------------------------------------------------
def validate_file(v3_path=V3_PATH, legacy_path=LEGACY_PATH, strict=False):
    """供 validate.py / 门禁调用。返回 dict(errors, warnings, strict_failures, stats, engine)。"""
    doc = _load(v3_path)
    schema = _load(SCHEMA_PATH)
    legacy_doc = _load(legacy_path) if legacy_path and os.path.exists(legacy_path) else None
    legacy_sha = _sha256(legacy_path) if legacy_doc is not None else None
    errors, engine = _schema_errors(doc.get("items", []), schema)
    sem_err, warns = _semantic_errors(doc, legacy_doc, legacy_sha)
    errors += sem_err
    stats = build_stats(doc)
    stats["kpi"]["结构校验错误"][0] = len(errors)
    strict_failures = []
    if strict:
        blocking = set(doc.get("blocking_issues", []))
        bad = [x["id"] for x in doc["items"] if x["status"] in ACTIVE and set(x["issues"]) & blocking]
        if bad:
            strict_failures.append("活跃池含 %d 条阻断问题条目（例：%s）" % (len(bad), bad[:5]))
        if stats["active_redundant_dups"]:
            strict_failures.append("活跃池含 %d 条未去重的冗余题" % stats["active_redundant_dups"])
    return {"errors": errors, "warnings": warns, "strict_failures": strict_failures,
            "stats": stats, "engine": engine}


def main(argv=None):
    ap = argparse.ArgumentParser(description="切片题库 v3 逐条校验与质量报表")
    ap.add_argument("--report", action="store_true", help="生成 reports/slice_quality/<tag>.json/.md")
    ap.add_argument("--tag", default=datetime.date.today().isoformat(), help="报表文件名（默认今天日期）")
    ap.add_argument("--strict", action="store_true", help="活跃池出现阻断问题即失败（GATE-13）")
    args = ap.parse_args(argv)

    if not os.path.exists(V3_PATH):
        print("[错误] 未找到 %s，请先运行 scripts/migrate_slices_v3.py" % V3_PATH)
        return 1
    r = validate_file(strict=args.strict)
    s = r["stats"]
    print("[校验引擎] %s" % r["engine"])
    print("[结构] 错误 %d 条" % len(r["errors"]))
    for e in r["errors"][:20]:
        print("   - %s" % e)
    for w in r["warnings"]:
        print("[警告] %s" % w)
    print("[状态] %s；活跃池 %d，干净 %d" % (s["by_status"], s["active"], s["clean_active"]))
    if args.report:
        j, m = write_report(s, r["errors"], r["warnings"], args.tag)
        print("[报表] %s\n       %s" % (j, m))
    if r["errors"]:
        return 1
    if r["strict_failures"]:
        for f in r["strict_failures"]:
            print("[GATE-13 未达标] %s" % f)
        return 2
    print("[通过]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
