# -*- coding: utf-8 -*-
"""
wp6_relabel_models.py — 题库质量提升方案 WP6（第一阶段）：解题模型标签重标注

问题（2026-11-21 实测）：旧标签是“按专题编号查表”生成的，1081 道题被挂在与本专题无关的
“一次函数动点最值”下；北京十年真题的代数综合被挂成“手拉手”，统计、概率、实数运算被挂成“将军饮马”；
另有 124 道题挂着 models.json 里根本不存在的模型（model_junior_standard_archetype 等）。

本阶段只处理 model_id（技能 skills 留给第二阶段）：
  1. 模型合并（只在标签层，models.json 不动，下游引擎照常读取）：
       model_three_perpendicular → model_three_equal_angles（三垂直即“一线三直角”的特例）
       model_midpoint_rotation  → model_midpoint_four（“倍长中线”同时出现在两者定义中，后者是全集）
     写入 data/mappings/model_canonical.json，由 migrate_slices_v3.py 在标签层统一归并；
  2. 专题层：TOPIC_RULES 为每个专题写一条**可审阅**的规则（见 reports/slice_quality/wp6_topic_rules.md）：
       fixed    专题本身就是某个模型（如“半角模型”“共顶点模型的破解问题”），或本专题不属于任何模型（null）；
                可带 when 条件（如“反比例综合题”只有涉及面积/k 的几何意义时才算反比例面积模型）
       evidence 混合专题（选择压轴、几何综合、新定义等）：逐题找模型证据，只有**唯一**证据明确的才标，否则用默认值（多为 null）
     model_id 允许为 null：代数、统计、概率、实际应用等题本来就不属于这 19 个几何/函数模型；
  3. 逐题证据：模型名称（“手拉手”“倍长中线”“k的几何意义”…）或结构组合（旋转+全等+等边三角形、
     反比例+面积、抛物线+是否存在+三角形/四边形 …）；多个模型都有证据且分不出主次的，记为 ambiguous、用默认值并列入复核；
  4. 人工精选来源（WP1b 新题、朱雨辰定制切片、代数微任务）不改，只做别名归并。

产出（由 migrate_slices_v3.py 重放）：
  data/mappings/model_canonical.json
  data/slice_labels/wp6_relabel_models.json        （每条绑定 requires_model_before）
  reports/slice_quality/wp6_topic_rules.md          （专题规则表 + 前后分布，供人工审阅）
  reports/slice_quality/wp6_review_sample.md        （随机 100 条抽检单，验收指标：准确率 ≥85%）

用法（cn-math-taxonomy 目录下）：
  python scripts/wp6_relabel_models.py --check
  python scripts/wp6_relabel_models.py --write
"""
import argparse
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

import migrate_slices_v3 as mig
import wp3b_tenyear_pdf_formulas as w3b

ROOT = mig.ROOT
DATA = mig.DATA
OUT_REL = "data/slice_labels/wp6_relabel_models.json"
OUT_PATH = os.path.join(ROOT, *OUT_REL.split("/"))
CANON_PATH = mig.CANONICAL_PATH
RULES_MD = os.path.join(ROOT, "reports", "slice_quality", "wp6_topic_rules.md")
SAMPLE_MD = os.path.join(ROOT, "reports", "slice_quality", "wp6_review_sample.md")
CURATED_EXTRACTORS = {"renjiao_tixing_docx", "model_collection_docx", "targeted_step", "micro_algebra"}
SKIP_EXTRACTORS = {"beijing_zhongkao"}  # WP3c 判定来源不实的复制题（draft，待用真题重建），不重标

CANONICAL = {
    "model_three_perpendicular": "model_three_equal_angles",
    "model_midpoint_rotation": "model_midpoint_four",
}

Q = "model_quadratic_geometric_synthesis"
INV = "model_inverse_variation_area"
AREA = r"面积|S\s*_?\{?\s*△|S矩形|S四边形|S_\{|\|k\||k的几何意义"
PARA = r"抛物线|二次函数"

# 专题规则：键为“来源:专题”。mode ∈ fixed / evidence；default 为默认模型（可为 None）；
# when 为按顺序检查的 (正则, 模型)，命中第一条即作为默认值；allow 限制 evidence 可改成的模型。
TOPIC_RULES = {
    # ---- 母题 29 专题（合并版 docx 与 ZKSX 单册）----
    "mt:规律探究": {"mode": "fixed", "default": None},
    "mt:函数图像的分析与判断": {"mode": "fixed", "default": None},
    "mt:阴影部分面积的计算": {"mode": "evidence", "default": None},
    "mt:几何图形的折叠与动点问题": {"mode": "evidence", "default": None},
    "mt:化简与求值": {"mode": "fixed", "default": None},
    "mt:特殊四边形及圆的相关证明与计算": {"mode": "evidence", "default": None},
    "mt:锐角三角函数的实际应用": {"mode": "fixed", "default": None},
    "mt:反比例函数综合题": {"mode": "fixed", "default": None, "when": [(r"反比例|双曲线|y\s*[＝=]\s*\$?\\frac\{k", INV)]},
    "mt:一次函数的实际应用": {"mode": "fixed", "default": None},
    "mt:类比、拓展探究题": {"mode": "evidence", "default": None},
    "mt:二次函数压轴题": {"mode": "fixed", "default": None, "when": [(PARA, Q)]},
    "mt:整体思想应用": {"mode": "fixed", "default": None},
    "mt:二次函数基本性质探究": {"mode": "fixed", "default": None},
    "mt:一元二次方程的整数根问题": {"mode": "fixed", "default": None},
    "mt:二次函数与方程不等式的关系": {"mode": "fixed", "default": None},
    "mt:二次函数与最短路径问题": {"mode": "evidence", "default": "model_linear_function_extremum",
                           "allow": {"model_hu_bu_gui", "model_apollonius_circle", "model_fermat_point",
                                     "model_hidden_apollonius_circle", "model_melon_bean"}},
    "mt:正多边形中的隐形旋转问题": {"mode": "evidence", "default": "model_hand_in_hand"},
    "mt:共顶点模型的破解问题": {"mode": "fixed", "default": "model_hand_in_hand"},
    "mt:对角互补模型": {"mode": "fixed", "default": "model_opposite_supplementary"},
    "mt:等腰三角形存在性问题": {"mode": "fixed", "default": None, "when": [(PARA, Q)]},
    "mt:直角三角形存在性问题": {"mode": "fixed", "default": None, "when": [(PARA, Q)]},
    "mt:平行四边形的存在性问题": {"mode": "fixed", "default": None, "when": [(PARA, Q)]},
    "mt:特殊平行四边形的存在性问题": {"mode": "fixed", "default": None, "when": [(PARA, Q)]},
    "mt:相似三角形存在性问题": {"mode": "fixed", "default": None, "when": [(PARA, Q)]},
    "mt:函数与线段问题": {"mode": "fixed", "default": None, "when": [(PARA, Q)]},
    "mt:二次函数与角问题": {"mode": "evidence", "default": None, "when": [(PARA, Q)],
                       "allow": {"model_three_equal_angles"}},
    "mt:函数与圆问题": {"mode": "evidence", "default": None},
    "mt:函数与面积问题": {"mode": "fixed", "default": None, "when": [(r"反比例|双曲线", INV), (PARA, Q)]},
    "mt:半角模型": {"mode": "fixed", "default": "model_half_angle"},
    # ---- 北京十年中考 + 三年模拟（按教师版合并 PDF 的 18 个专题）----
    "10yr:01选择考点": {"mode": "evidence", "default": None},
    "10yr:02填空考点": {"mode": "evidence", "default": None},
    "10yr:02实数运算": {"mode": "fixed", "default": None},
    "10yr:03化简求值": {"mode": "fixed", "default": None},
    "10yr:04方程不等式的解法": {"mode": "fixed", "default": None},
    "10yr:05根的判别式": {"mode": "fixed", "default": None},
    "10yr:06小代综": {"mode": "fixed", "default": None, "when": [(r"反比例|双曲线", INV)]},
    "10yr:07应用题": {"mode": "fixed", "default": None},
    "10yr:08函数实践与探究": {"mode": "fixed", "default": None},
    "10yr:09尺规作图": {"mode": "fixed", "default": None},
    "10yr:11四边形": {"mode": "evidence", "default": None},
    "10yr:12圆综合": {"mode": "evidence", "default": None},
    "10yr:13统计": {"mode": "fixed", "default": None},
    "10yr:14选择压轴题": {"mode": "evidence", "default": None},
    "10yr:15填空压轴题": {"mode": "evidence", "default": None},
    "10yr:16代数综合": {"mode": "fixed", "default": None},
    "10yr:17几何综合": {"mode": "evidence", "default": None},
    "10yr:18新定义": {"mode": "evidence", "default": None},
    # ---- 《初中母题大全》OCR：章节名多为 OCR 乱码，逐题判证据 ----
    "hb:*": {"mode": "evidence", "default": None},
}
TOPIC_NOTES = {
    "mt:二次函数与最短路径问题": "将军饮马为主；PA+kPB、费马点等以证据为准",
    "mt:二次函数与角问题": "抛物线背景归二次函数几何综合；解答明确用一线三等角/K字的归一线三等角",
    "mt:反比例函数综合题": "该模型的类别即“反比例函数与几何综合”，整个专题归入（按整道题判断，不按单个小问）",
    "10yr:06小代综": "北京第 22 题：涉及反比例函数的归反比例模型，纯一次函数的为 null",
    "mt:函数与面积问题": "反比例背景归反比例面积，抛物线背景归二次函数几何综合",
    "10yr:16代数综合": "北京第 26 题，二次函数参数与增减性，不属于 19 个几何/函数模型",
    "10yr:18新定义": "北京第 28 题，新定义多与圆、旋转有关，逐题判证据",
}

# ---- 逐题证据 -------------------------------------------------------------
NAMED = {
    "model_linear_function_extremum": r"将军饮马",
    "model_inverse_variation_area": r"k\s*的几何意义",
    "model_hidden_apollonius_circle": r"隐圆|隐形圆|辅助圆|定弦定角|定点定长",
    "model_hand_in_hand": r"手拉手|共顶点",
    "model_half_angle": r"半角",
    "model_three_equal_angles": r"一线三等角|一线三直角|三垂直|K\s*字|K\s*型|“K”",
    "model_opposite_supplementary": r"对角互补",
    "model_midpoint_four": r"倍长中线|倍长类中线|斜边(上的)?中线|三线合一",
    "model_figure8_dart": r"(8|“8”|八)字(模型|形|型)|飞镖",
    "model_angle_bisector": r"角平分线(三大)?模型",
    "model_intercept_extend": r"截长补短|截长|补短",
    "model_hu_bu_gui": r"胡不归",
    "model_apollonius_circle": r"阿氏圆|阿波罗尼斯",
    "model_fermat_point": r"费马点",
    "model_melon_bean": r"瓜豆|主动点|从动点",
    "model_arrow_heart": r"一箭穿心",
}
# 组合证据：全部命中才算。以 "P:" 开头的只在题干中查找。
COMBOS = {
    "model_hand_in_hand": [r"旋转", r"≌|全等", r"等边三角形|等腰直角三角形|正方形"],
    INV: [r"反比例|双曲线", r"图象|图像|双曲线", AREA],
    # 中位线常被当作中间步骤使用，单独出现不算；题干同时给出两个中点（“两边中点 → 联想中位线”）才算
    "model_midpoint_four": [r"中位线", r"P:分别(是|为)[^。]{0,16}的?中点|中点[\s\S]{0,120}中点"],
    # 一线三直角（K 字）的证明特征：两条垂线 + 同角的余角相等 + 全等或相似
    "model_three_equal_angles": [r"⊥[\s\S]*⊥", r"同角的余角|余角相等", r"≌|∽"],
    Q: [PARA, r"是否存在|存在点|存在一点", r"三角形|四边形"],
    "model_hidden_apollonius_circle": [r"在以[A-Z]+为(圆心|直径)的(圆|⊙)|轨迹是(圆|一段弧|圆弧)|四点共圆|共圆",
                                       r"最小值|最大值|最值|路径长"],
    "model_linear_function_extremum": [r"对称点", r"最小值|最短", r"两点之间[，,]?线段最短|三点共线"],
    "model_fermat_point": [r"[A-Z]A\s*[+＋]\s*[A-Z]B\s*[+＋]\s*[A-Z]C", r"60°|60\^\{\\circ\}"],
}
GUARDS = {"model_figure8_dart": lambda t: "∽" not in t and "∠" in t}
IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")


def text_of(x):
    return IMG.sub(" ", (x["prompt"] or "") + "\n" + (x["solution"] or ""))


def prompt_of(x):
    return IMG.sub(" ", x["prompt"] or "")


def evidence(t, p=""):
    ev = {}
    for mid, rx in NAMED.items():
        n = len(re.findall(rx, t))
        if n and GUARDS.get(mid, lambda _: True)(t):
            ev[mid] = {"named": n, "combo": False}
    for mid, parts in COMBOS.items():
        if all(re.search(rx[2:], p) if rx.startswith("P:") else re.search(rx, t) for rx in parts):
            ev.setdefault(mid, {"named": 0, "combo": False})["combo"] = True
    return ev


def decide(ev, allow=None):
    """返回 (模型或 None, 判定说明)。"""
    cand = {m: v for m, v in ev.items() if allow is None or m in allow}
    if not cand:
        return None, "no_evidence"
    if len(cand) == 1:
        return next(iter(cand)), "unique"
    named = sorted(((v["named"], m) for m, v in cand.items() if v["named"]), reverse=True)
    if len(named) == 1:
        return named[0][1], "only_named"
    if len(named) >= 2 and named[0][0] >= 2 * named[1][0]:
        return named[0][1], "dominant_named"
    return None, "ambiguous"


# ---- 专题键 ---------------------------------------------------------------
def topic_key(x, src):
    e = x["provenance"]["extractor"]
    if e == "ten_year_pdf":
        p = int(re.match(r"sliced_10yr_p(\d+)", x["id"]).group(1))
        f, _ = src.locate(p)
        return "10yr:" + re.search(r"—(\d+.+?)（", f).group(1)
    if e == "mother_handbook_ocr":
        return "hb:*"
    if e.startswith("mother_topic"):
        return "mt:" + (x["provenance"]["topic_name"] or "?")
    return "curated:" + e


def short(m):
    return (m or "null").replace("model_", "")


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)

    model_ids, _ = mig.model_registry()
    for a, b in CANONICAL.items():
        if a not in model_ids or b not in model_ids:
            raise SystemExit("[规则失败] 别名 %s → %s 不在 models.json 中" % (a, b))
    for k, r in TOPIC_RULES.items():
        for m in [r.get("default")] + [w[1] for w in r.get("when", [])] + list(r.get("allow", [])):
            if m is not None and (m not in model_ids or m in CANONICAL):
                raise SystemExit("[规则失败] %s 使用了非规范模型 %s" % (k, m))

    items, _ = mig.build_state(upto="wp6_relabel_models")  # 上游状态（不含本脚本产出）
    src = w3b.Sources()
    # 专题条件（when）按整道题判断：同一道题的各小问共用题设，只要任一小问的题干/解答满足条件，全题都归入
    fam_text = defaultdict(list)
    for x in items:
        if x["status"] != "retired":
            fam_text[re.sub(r"_sub\d+$", "", x["id"])].append(text_of(x))
    labels, unknown_topics = [], Counter()
    table = defaultdict(lambda: {"n": 0, "before": Counter(), "after": Counter(), "how": Counter()})
    for x in items:
        if x["status"] == "retired":
            continue
        e = x["provenance"]["extractor"]
        if e in CURATED_EXTRACTORS or e in SKIP_EXTRACTORS:
            continue
        key = topic_key(x, src)
        rule = TOPIC_RULES.get(key)
        if rule is None:
            unknown_topics[key] += 1
            rule = {"mode": "evidence", "default": None}
        t = text_of(x)
        tf = "\n".join(fam_text[re.sub(r"_sub\d+$", "", x["id"])])
        dflt, how = rule.get("default"), "topic_default"
        for rx, m in rule.get("when", []):
            if re.search(rx, tf):
                dflt, how = m, "topic_when"
                break
        new, src_kind, ev_note, ev = dflt, "topic_rule", None, {}
        if rule["mode"] == "evidence":
            ev = evidence(t, prompt_of(x))
            m, why = decide(ev, rule.get("allow"))
            ev_note = why
            if m is not None:
                new, src_kind, how = m, "evidence_rule", "evidence_" + why
            elif why == "ambiguous":
                how = "ambiguous_" + how
        old = x["labels"]["model_id"]
        row = table[key]
        row["n"] += 1
        row["before"][short(old)] += 1
        labels.append({
            "id": x["id"], "requires_model_before": old,
            "set": {"model_id": new, "label_source": src_kind},
            "evidence": {"topic_key": key, "rule": rule["mode"], "how": how,
                         "hits": {short(m): ("N%d" % v["named"] if v["named"] else "") + ("C" if v["combo"] else "")
                                  for m, v in sorted(ev.items())} or None},
        })
    # 同一道题的小问共用题设：evidence 专题中，若兄弟小问的证据唯一指向某个模型，
    # 而本小问自身没有任何证据（落到默认 null），则继承该模型
    fam = defaultdict(list)
    for r in labels:
        m = re.match(r"(.+)_sub\d+$", r["id"])
        if m:
            fam[(m.group(1), r["evidence"]["topic_key"])].append(r)
    for (_, key), rs in fam.items():
        if TOPIC_RULES.get(key, {}).get("mode") != "evidence":
            continue
        found = {r["set"]["model_id"] for r in rs if r["set"]["label_source"] == "evidence_rule"}
        if len(found) != 1:
            continue
        mid = next(iter(found))
        allow = TOPIC_RULES[key].get("allow")
        if allow is not None and mid not in allow:
            continue
        for r in rs:
            if r["set"]["model_id"] is None and r["evidence"]["how"] == "topic_default" and not r["evidence"]["hits"]:
                r["set"] = {"model_id": mid, "label_source": "evidence_rule"}
                r["evidence"]["how"] = "family_propagated"
    for r in labels:
        key = r["evidence"]["topic_key"]
        row = table[key]
        row["after"][short(r["set"]["model_id"])] += 1
        row["how"][r["evidence"]["how"]] += 1
    labels.sort(key=lambda r: r["id"])

    before = Counter(short(r["requires_model_before"]) for r in labels)
    after = Counter(short(r["set"]["model_id"]) for r in labels)
    changed = sum(1 for r in labels if r["requires_model_before"] != r["set"]["model_id"])
    amb = [r for r in labels if r["evidence"]["how"].startswith("ambiguous")]
    print("[WP6] 重标注 %d 条（改变模型 %d 条）；证据判定 %d 条；歧义 %d 条；规则表未覆盖的专题 %s" % (
        len(labels), changed, sum(1 for r in labels if r["set"]["label_source"] == "evidence_rule"), len(amb),
        dict(unknown_topics) or "无"))
    print("[WP6] 前：%s" % dict(before.most_common()))
    print("[WP6] 后：%s" % dict(after.most_common()))
    if not args.write:
        return {"labels": labels, "table": table, "items": items}

    os.makedirs(os.path.dirname(CANON_PATH), exist_ok=True)
    _write(CANON_PATH, {"description": "解题模型别名（只在切片标签层生效；models.json 不改动，下游引擎照常读取）。"
                                       "由 scripts/wp6_relabel_models.py 生成。",
                        "aliases": CANONICAL,
                        "reasons": {"model_three_perpendicular": "三垂直即“一线三直角”，是一线三等角模型的特例",
                                    "model_midpoint_rotation": "“倍长中线”同时出现在两者定义中；中点四大模型是全集"}})
    _write(OUT_PATH, {"wp": "WP6", "title": "解题模型标签重标注（专题规则 + 逐题证据）",
                      "generated_by": "scripts/wp6_relabel_models.py",
                      "summary": {"labels": len(labels), "changed": changed, "ambiguous": len(amb),
                                  "before": dict(before), "after": dict(after)},
                      "labels": labels})
    write_rules_md(table)
    write_sample(labels, {x["id"]: x for x in items})
    return 0


def write_rules_md(table):
    L = ["# WP6 专题规则表（待人工审阅）", "",
         "每行是一个专题的标注规则。**fixed**：整个专题用同一个模型（when 条件命中时）或不属于任何模型（null）；"
         "**evidence**：逐题看解答中有没有明确的模型证据，唯一明确才标，否则用默认值。",
         "请重点审阅“默认模型”一列：认为不对的，直接在该行写出正确模型。", "",
         "| 专题 | 题数 | 规则 | 默认模型 / 条件 | 改前分布 | 改后分布 | 说明 |", "|---|---|---|---|---|---|---|"]
    for key in sorted(table, key=lambda k: (k.split(":")[0], -table[k]["n"])):
        r = TOPIC_RULES.get(key, {"mode": "evidence", "default": None})
        d = short(r.get("default"))
        if r.get("when"):
            d = "；".join("含「%s」→ %s" % (rx[:24], short(m)) for rx, m in r["when"]) + "；否则 " + d
        row = table[key]
        fmt = lambda c: "、".join("%s %d" % (k, v) for k, v in c.most_common(4))
        L.append("| %s | %d | %s | %s | %s | %s | %s |" % (key, row["n"], r["mode"], d, fmt(row["before"]),
                                                       fmt(row["after"]), TOPIC_NOTES.get(key, "")))
    L += ["", "## 模型合并（标签层）", "",
          "- `model_three_perpendicular` → `model_three_equal_angles`：三垂直即“一线三直角”，是一线三等角的特例。",
          "- `model_midpoint_rotation` → `model_midpoint_four`：“倍长中线”同时出现在两者定义中，中点四大模型是全集。",
          "", "`models.json` 不改动，下游引擎照常读取；切换下游时再决定是否在 models.json 中删除别名模型。"]
    os.makedirs(os.path.dirname(RULES_MD), exist_ok=True)
    with open(RULES_MD, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("[写入] %s" % RULES_MD)


def write_sample(labels, by_id, n=100):
    rnd = random.Random(20261121)
    # 抽检只看最终活跃池：WP6 在 WP7 去重之前运行，被去重退役的条目从当前 v3 中排除（只影响报表，不影响标签数据）
    retired = set()
    if os.path.exists(mig.V3_PATH):
        with open(mig.V3_PATH, encoding="utf-8") as fh:
            retired = {x["id"] for x in json.load(fh)["items"] if x["status"] in ("retired", "draft")}
    pool = sorted((r for r in labels if r["id"] not in retired), key=lambda r: r["id"])
    S = rnd.sample(pool, min(n, len(pool)))
    fix = lambda t: re.sub(r"\]\((figures/[^)]+)\)", r"](../../data/\1)", t or "")
    L = ["# WP6 模型标签抽检单（随机 %d 条，种子 20261121）" % len(S), "",
         "验收指标：新标签准确率 ≥85%%。判断标准：该题的**关键解题思路**是否就是所标模型；"
         "标为 null 的，看它是否确实不属于 19 个模型中的任何一个。结论栏填 ✅ / ❌（❌ 请写正确模型）。", "",
         "| # | id | 专题 | 旧标签 | **新标签** | 依据 | 结论 |", "|---|---|---|---|---|---|---|"]
    for k, r in enumerate(S, 1):
        L.append("| %d | `%s` | %s | %s | **%s** | %s | |" % (
            k, r["id"], r["evidence"]["topic_key"], short(r["requires_model_before"]), short(r["set"]["model_id"]),
            r["evidence"]["how"] + (" " + json.dumps(r["evidence"]["hits"], ensure_ascii=False) if r["evidence"]["hits"] else "")))
    L += ["", "## 题目原文", ""]
    for k, r in enumerate(S, 1):
        x = by_id[r["id"]]
        L += ["### %d. `%s` → **%s**" % (k, r["id"], short(r["set"]["model_id"])), "",
              "> " + fix(x["prompt"])[:600].replace("\n", "\n> "), "",
              "<details><summary>解答</summary>", "", fix(x["solution"])[:1200], "", "</details>", ""]
    with open(SAMPLE_MD, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("[写入] %s" % SAMPLE_MD)


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, path)
    print("[写入] %s" % path)


if __name__ == "__main__":
    r = main()
    sys.exit(r if isinstance(r, int) else 0)
