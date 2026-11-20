# -*- coding: utf-8 -*-
"""
wp1_retire_non_questions.py — 题库质量提升方案 WP1：清除不是题的条目

读取 data/sliced_questions_v3.json 中的问题标记，逐条复核证据后，生成
  data/slice_decisions/wp1_retire_non_questions.json   （处置决策，由 migrate_slices_v3.py 重放）
  reports/slice_quality/wp1b_geometry_backlog.md       （几何模型真题重建待办，WP1b 使用）

两类退役对象与证据要求：
  heading_only   题干去掉配图后只剩“考向N …”标题（<40 字），答案为占位句，且配图全部是
                 “题呈现”栏目横幅（与参考横幅做感知哈希比对）或没有配图。
                 任何一张配图不是横幅 → 不退役，列入人工复核。
  template_stem  几何模型泛化模板题：extractor=geometry_template、无源文件、无配图，且题干主体
                 与 ≥10 个“题族”完全相同（即模板被批量复制，只换了页码）。

本脚本只产生决策文件，不改动任何题库数据。决策生效：重跑 scripts/migrate_slices_v3.py。

用法（cn-math-taxonomy 目录下）：
  python scripts/wp1_retire_non_questions.py            # 生成决策与待办
  python scripts/wp1_retire_non_questions.py --check    # 只打印统计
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
OUT_PATH = os.path.join(DATA, "slice_decisions", "wp1_retire_non_questions.json")
BACKLOG_PATH = os.path.join(ROOT, "reports", "slice_quality", "wp1b_geometry_backlog.md")
REGISTRY_PATH = os.path.join(os.path.dirname(ROOT), "question_registry.json")
SOURCE_PDF = "初中几何模型资料杂集/初中几何模型资料合集（合并版）.pdf"

# “题呈现”栏目横幅（docx 中的装饰图），两种尺寸
BANNER_REFS = ["figures/mother_topics/rId4.png", "figures/mother_topics/rId1843.png"]
AHASH_W, AHASH_H, AHASH_MAX_DIST = 32, 12, 8
TEMPLATE_MIN_FAMILIES = 10

IMG_MD = re.compile(r"!\[[^\]]*\]\([^)]*\)")
PAGE_HDR = re.compile(r"【几何模型实战精选·第(\d+)页·([^】]+)】")
SUBQ = re.compile(r"【第\(\d+\)问")
HEADING = re.compile(r"^(考向|题型|类型|模型|专题|方法|考点)\s*[\d一二三四五六七八九十]*\s*(.*)$", re.S)
PLACEHOLDER_ANS = ("详见试题全解", "通过基础判定公理", "对应线段比或勾股方程", "分类讨论得出存在性点")


def ahash(path):
    from PIL import Image
    im = Image.open(path).convert("L").resize((AHASH_W, AHASH_H))
    px = list(im.getdata())
    m = sum(px) / len(px)
    return [1 if p > m else 0 for p in px]


def hamming(a, b):
    return sum(1 for x, y in zip(a, b) if x != y)


def template_body(prompt):
    """模板题主体：去掉页码头，截到第一个“【第(N)问”之前（各小问的设问不同，主体相同）。"""
    body = PAGE_HDR.sub("", prompt or "")
    return SUBQ.split(body, maxsplit=1)[0].strip()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只打印统计，不写文件")
    args = ap.parse_args(argv)

    with open(V3_PATH, encoding="utf-8") as f:
        doc = json.load(f)
    items = doc["items"]
    idx = {x["id"]: i for i, x in enumerate(items)}

    decisions, manual = [], []

    # ---- heading_only ------------------------------------------------------
    refs = [ahash(os.path.join(DATA, r)) for r in BANNER_REFS]
    headings = [x for x in items if "heading_only" in x["issues"]]
    for x in headings:
        text = IMG_MD.sub("", x["prompt"]).strip()
        m = HEADING.match(text)
        fig_ev = []
        ok = bool(m) and len(text) < 40
        ok = ok and (x["answer_raw"] or "").startswith(PLACEHOLDER_ANS)
        for fp in x["figures"]:
            dist = min(hamming(ahash(os.path.join(DATA, fp)), r) for r in refs)
            fig_ev.append({"figure": fp, "banner_ahash_distance": dist})
            if dist > AHASH_MAX_DIST:
                ok = False
        if not ok:
            manual.append({"id": x["id"], "issue": "heading_only", "prompt": text[:60], "figures": fig_ev})
            continue
        # 该标题统领的后续条目（同专题、直到下一个标题），WP6 重标注时作为“考向”上下文
        ctx = []
        topic = x["provenance"]["topic_number"]
        for y in items[idx[x["id"]] + 1:]:
            if "heading_only" in y["issues"] or y["provenance"]["topic_number"] != topic:
                break
            ctx.append(y["id"])
        decisions.append({
            "id": x["id"],
            "set_status": "retired",
            "reason": "heading_only",
            "requires_issue": "heading_only",
            "evidence": {
                "heading_text": text,
                "figures": fig_ev,
                "answer_raw": (x["answer_raw"] or "")[:20],
                "context_for": ctx,
            },
        })

    # ---- template_stem -----------------------------------------------------
    tmpl = [x for x in items if "template_stem" in x["issues"]]
    fam = defaultdict(list)
    for x in tmpl:
        fam[re.sub(r"_sub\d+$", "", x["id"])].append(x)
    body_fams = Counter(template_body(v[0]["prompt"]) for v in fam.values())
    backlog = defaultdict(lambda: {"families": 0, "pages": [], "model_id": None})
    for x in tmpl:
        body = template_body(x["prompt"])
        hdr = PAGE_HDR.search(x["prompt"])
        share = body_fams[body]
        ok = (x["provenance"]["extractor"] == "geometry_template"
              and x["provenance"]["source_file"] is None
              and not x["figures"]
              and share >= TEMPLATE_MIN_FAMILIES)
        if not ok:
            manual.append({"id": x["id"], "issue": "template_stem", "families_sharing_stem": share,
                           "figures": len(x["figures"])})
            continue
        page = int(hdr.group(1)) if hdr else None
        coll = hdr.group(2) if hdr else None
        decisions.append({
            "id": x["id"],
            "set_status": "retired",
            "reason": "template_stem",
            "requires_issue": "template_stem",
            "evidence": {
                "stem_body_sha16": hashlib.sha256(body.encode("utf-8")).hexdigest()[:16],
                "families_sharing_stem": share,
                "source_pdf_page": page,
                "collection": coll,
            },
        })
        if x["id"].endswith("_sub1") and coll:
            b = backlog[coll]
            b["families"] += 1
            b["model_id"] = x["labels"]["model_id"]
            if page:
                b["pages"].append(page)

    cnt = Counter(d["reason"] for d in decisions)
    print("[WP1] 退役决策 %d 条：%s；转人工复核 %d 条" % (len(decisions), dict(cnt), len(manual)))
    for mrec in manual[:10]:
        print("   人工复核：%s" % mrec)
    if args.check:
        return 0

    # 保持决策日期稳定：决策内容不变则沿用原日期，便于 diff
    decided_at = datetime.date.today().isoformat()
    if os.path.exists(OUT_PATH):
        with open(OUT_PATH, encoding="utf-8") as f:
            old = json.load(f)
        if old.get("decisions") == decisions:
            decided_at = old.get("decided_at", decided_at)
    out = {
        "wp": "WP1",
        "title": "清除不是题的条目（标题误切、几何模型泛化模板题）",
        "decided_at": decided_at,
        "generated_by": "scripts/wp1_retire_non_questions.py",
        "rules": {
            "heading_only": "题干去配图后为“考向N …”标题且 <40 字；答案为占位句；配图全部为“题呈现”横幅"
                            "（感知哈希距离 ≤%d，参考图 %s）或无配图" % (AHASH_MAX_DIST, BANNER_REFS),
            "template_stem": "extractor=geometry_template、无源文件、无配图，题干主体被 ≥%d 个题族共用"
                             % TEMPLATE_MIN_FAMILIES,
        },
        "summary": dict(cnt),
        "manual_review": manual,
        "decisions": decisions,
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, OUT_PATH)
    print("[写入] %s" % OUT_PATH)
    write_backlog(doc, backlog)
    return 0


def write_backlog(doc, backlog):
    items = doc["items"]
    blocking = set(doc.get("blocking_issues", []))
    zy_models = Counter()
    if os.path.exists(REGISTRY_PATH):
        with open(REGISTRY_PATH, encoding="utf-8") as f:
            reg = json.load(f)
        for ex in reg.get("exams", {}).values():
            zy_models.update(ex.get("question_models", {}).values())

    def clean_active(mid):
        return sum(1 for x in items if x["labels"]["model_id"] == mid
                   and x["status"] in ("usable", "verified") and not set(x["issues"]) & blocking)

    rows = []
    for coll, b in backlog.items():
        mid = b["model_id"]
        ca = clean_active(mid)
        zy = zy_models.get(mid, 0)
        if ca < 20:
            pri = "P0" if zy else "P1"
        else:
            pri = "P1" if zy and ca < 50 else "P2"
        rows.append((pri, -zy, ca, coll, mid, b["families"], min(b["pages"]), max(b["pages"]), zy))
    rows.sort()

    L = ["# WP1b 几何模型真题重建待办", ""]
    L.append("WP1 退役了 810 道几何模型泛化模板题：270 个“题族”只有 10 种题干，是 10 个模板按页码批量复制出来的，"
             "没有确定条件，也不存在唯一答案。但模板标注的页码**是真实的**："
             "`%s`（2687 页）的对应页段确实是该模型的讲解与“相关例题”。WP1b 从这些页段重建真实例题，作为**新题**入库。" % SOURCE_PDF)
    L.append("")
    L.append("优先级：当前“干净活跃”题 < 20 道 → P0（若与朱雨辰错题模型相关）/ P1；与错题模型相关且 < 50 道 → P1；其余 P2。")
    L.append("")
    L.append("| 优先级 | 模型集合 | model_id | 退役题族 | 源 PDF 页段 | 当前干净活跃题 | 朱雨辰错题涉及 |")
    L.append("|---|---|---|---|---|---|---|")
    for pri, _, ca, coll, mid, nfam, p0, p1, zy in rows:
        L.append("| %s | %s | `%s` | %d | 第 %d–%d 页 | %d | %s |" % (pri, coll, mid, nfam, p0, p1, ca,
                                                                 ("%d 题" % zy) if zy else "—"))
    L.append("")
    L.append("## 重建要求")
    L.append("")
    L.append("1. 每道新题必须来自上述页段中的真实例题，记录 `provenance.source_file` 与 `page`，题干条件完整、配图从 PDF 页面裁切。")
    L.append("2. **源 PDF 每页带有推广水印**（“更多学习资料加微信: …”），抽取时必须剔除，入库前用 GATE-13 文本规则拦截。")
    L.append("3. 新题以 `draft` 入库，补齐 `answer_final` 并通过 SymPy 或盲解核验后才转 `usable`/`verified`。")
    L.append("4. 不复用已退役模板的 id，避免与 FSRS 历史记录混淆。")
    L.append("")
    os.makedirs(os.path.dirname(BACKLOG_PATH), exist_ok=True)
    with open(BACKLOG_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    print("[写入] %s" % BACKLOG_PATH)


if __name__ == "__main__":
    sys.exit(main())
