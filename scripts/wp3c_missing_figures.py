# -*- coding: utf-8 -*-
"""
wp3c_missing_figures.py — 题库质量提升方案 WP3c：补缺图

对象：活跃池中带 needs_figure（题干写“如图”却没有任何配图）的条目。三类来源分别处理：

1. 十年真题 PDF（extractor=ten_year_pdf）
   旧抽取器导出了 1180 张图却只挂上 276 张，矢量绘图（数轴、几何图）则完全没有导出。
   本脚本在教师版专题 PDF 中定位原题，取“题号行 → 【分析】/【解答】/下一题”之间的**题干区域**
   （可跨页），收集其中的位图与矢量图元，聚类成图块，并把落在图块旁的字母/数字标注（A、B、O、-1…）
   与“图1/图2”图注并入，用 pdfium 按区域渲染成 PNG（figures/10yr_exam/fig/…）。
   排除：正文下划线、分式线（贴着文字行的短细横线）、整页宽的分隔线。

2. 母题 docx 的小问（extractor=mother_topic_*）
   源文件把主图放在某个小问或导语里，切分后其余小问看不到图：从同题族兄弟条目继承主图
   （优先导语中的图，其次兄弟小问中的第一张图）。

3. 北京中考（extractor=beijing_zhongkao）——**不补图，而是处置**
   187 道“北京中考真题典例·2008…2024”实为 4 个题干 × 17 个年份的复制品：题干、答案、解析逐字相同，
   只改了年份标签，不是真题，也不存在原图。处置：每组保留最早年份一条降为 draft（来源不实，待用真题
   重建），其余 176 条退役。由通用规则检出：去掉 4 位年份与【…】标签后题干相同、却声称来自 ≥3 个不同年份。

产出（由 migrate_slices_v3.py 重放）：
  data/slice_patches/wp3c_missing_figures.json
  data/slice_decisions/wp3c_missing_figures.json

目标集合取自“本脚本产出生效之前”的状态（migrate_slices_v3.build_state(exclude=自身文件)），
补丁以 requires_prompt_sha16_before 绑定应用前题干，重复运行结果字节级一致。

用法（cn-math-taxonomy 目录下）：
  python scripts/wp3c_missing_figures.py --check
  python scripts/wp3c_missing_figures.py --write
"""
import argparse
import hashlib
import io
import json
import os
import re
import sys
from collections import Counter, defaultdict

import migrate_slices_v3 as mig
import wp3b_tenyear_pdf_formulas as w3b

ROOT = mig.ROOT
DATA = mig.DATA
PATCH_REL = "data/slice_patches/wp3c_missing_figures.json"
DEC_REL = "data/slice_decisions/wp3c_missing_figures.json"
PATCH_PATH = os.path.join(ROOT, *PATCH_REL.split("/"))
DEC_PATH = os.path.join(ROOT, *DEC_REL.split("/"))
GFX_CACHE_DIR = os.path.join(w3b.WORKSPACE_ROOT, "backups", "cache", "wp3c_gfx")
FIG_REL = "figures/10yr_exam/fig"
SCALE = 3.0
ACTIVE = ("usable", "verified")

IMG_MD = re.compile(r"!\[[^\]]*\]\(([^)]*)\)")
END_LINE = re.compile(r"^(【分析】|【解答】|【详解】|【解析】|【答案】|【点评】|\d{1,2}[．.]\s*[（(]|[一二三四五六七八九十]+[．.、])")
FOOTER = re.compile(r"^第\d+页[（(]共\d+页[)）]$")
CAPTION = re.compile(r"^图\s*[1-9①-⑨]")
CJK = re.compile(r"[\u4e00-\u9fff]")
YEAR = re.compile(r"(19|20)\d{2}")
TAG = re.compile(r"【[^】]*】")
INLINE_FORMULA_IMAGES = []  # 题干区域中被识别为行内公式的小图（不作为配图），仅统计


def sha16(s):
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:16]


def nospace(s):
    return re.sub(r"\s+", "", s or "")


# ---------------------------------------------------------------------------
# 页面：文字行 + 图元（带缓存）
# ---------------------------------------------------------------------------
class Pages:
    def __init__(self):
        self.src = w3b.Sources()
        self.gfx = {}
        self.dirty = set()
        self.loaded = set()

    def _gpath(self, f):
        return os.path.join(GFX_CACHE_DIR, "%s.json" % self.src.sha[f][:16])

    def _load(self, f):
        if f in self.loaded:
            return
        self.loaded.add(f)
        p = self._gpath(f)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                for k, v in json.load(fh)["pages"].items():
                    self.gfx[(f, int(k))] = v

    def save(self):
        os.makedirs(GFX_CACHE_DIR, exist_ok=True)
        for f in sorted(self.dirty):
            pages = {str(i): v for (ff, i), v in sorted(self.gfx.items()) if ff == f}
            p = self._gpath(f)
            with open(p + ".tmp", "w", encoding="utf-8") as fh:
                json.dump({"source": f, "sha256": self.src.sha[f], "pages": pages}, fh, ensure_ascii=False)
            os.replace(p + ".tmp", p)
        for f in sorted(self.src.dirty):
            self.src.save_cache(f)

    def graphics(self, f, i):
        self._load(f)
        key = (f, i)
        if key not in self.gfx:
            if f not in self.src.pl:
                self.src.pl[f] = self.src._plumber.open(io.BytesIO(self.src._bytes(f)))
            pg = self.src.pl[f].pages[i]
            out = []
            for kind, objs in (("img", pg.images), ("line", pg.lines), ("rect", pg.rects), ("curve", pg.curves)):
                for o in objs:
                    out.append([kind, round(float(o["x0"]), 1), round(float(o["top"]), 1),
                                round(float(o["x1"]), 1), round(float(o["bottom"]), 1)])
            self.gfx[key] = out
            self.dirty.add(f)
        return self.gfx[key]

    def lines(self, f, i):
        """文字行：[(top, bottom, x0, x1, text, has_math)]，按基线聚合（上下标并入所属行）。"""
        chars, H, W = self.src.chars(f, i)
        main = sorted((c for c in chars if c["t"].strip() or not c["t"]), key=lambda c: (c["bl"], c["x0"]))
        rows = []
        for c in main:
            if c["size"] >= 8.5 and not (w3b.MATH_FONT in c["font"]):
                for r in rows:
                    if abs(r["bl"] - c["bl"]) <= 2.5:
                        r["cs"].append(c)
                        break
                else:
                    rows.append({"bl": c["bl"], "size": c["size"], "cs": [c]})
        for c in main:
            if c["size"] >= 8.5 and w3b.MATH_FONT not in c["font"]:
                continue
            best = min(rows, key=lambda r: abs(r["bl"] - c["bl"]), default=None)
            if best is not None and abs(best["bl"] - c["bl"]) <= 1.2 * best["size"]:
                best["cs"].append(c)
            else:
                rows.append({"bl": c["bl"], "size": c["size"], "cs": [c]})
        out = []
        for r in sorted(rows, key=lambda r: r["bl"]):
            cs = sorted(r["cs"], key=lambda c: c["x0"])
            out.append({"top": r["bl"] - 0.9 * r["size"], "bot": r["bl"] + 0.25 * r["size"], "bl": r["bl"],
                        "x0": min(c["x0"] for c in cs), "x1": max(c["x1"] for c in cs),
                        "text": "".join(c["t"] or "\ufffd" for c in cs),
                        "math": any(w3b.MATH_FONT in c["font"] for c in cs), "cs": cs})
        return out, H, W


# ---------------------------------------------------------------------------
# 题干区域与图块
# ---------------------------------------------------------------------------
def stem_regions(pages, f, page_guess, head):
    """返回 [(page, top, bottom)]：题号行到结束行之间。找不到起点返回 None。"""
    n = pages.src.npages[f]
    for p0 in (page_guess, page_guess - 1, page_guess + 1):
        if not (0 <= p0 < n):
            continue
        ls, H, W = pages.lines(f, p0)
        start = next((k for k, l in enumerate(ls) if nospace(l["text"]).startswith(head)), None)
        if start is None:
            continue
        regions, p, k0, top = [], p0, start, ls[start]["top"]
        for _ in range(3):
            ls, H, W = pages.lines(f, p)
            end = None
            for k in range(k0 + 1 if p == p0 else 0, len(ls)):
                t = nospace(ls[k]["text"])
                if FOOTER.match(t):
                    end = ("page", ls[k]["top"])
                    break
                if END_LINE.match(t):
                    end = ("stop", ls[k]["top"])
                    break
            bottom = end[1] if end else H - 50
            regions.append((p, top, bottom))
            if end and end[0] == "stop":
                return regions
            p += 1
            if p >= n:
                return regions
            k0, top = 0, 40.0
        return regions
    return None


def is_text_decoration(g, ls, W):
    kind, x0, t, x1, b = g
    w, h = x1 - x0, b - t
    if kind == "img":
        return w < 6 or h < 4
    if w > 0.8 * W and h < 2:
        return True  # 整页分隔线
    if h < 1.6 and w < 80:
        for l in ls:
            if l["top"] - 4 <= t <= l["bot"] + 3 and x1 > l["x0"] - 2 and x0 < l["x1"] + 2:
                return True  # 下划线 / 分式线
    if w < 1.6 and h < 14:
        for l in ls:
            if l["math"] and l["top"] - 3 <= t and b <= l["bot"] + 3 and l["x0"] - 2 <= x0 <= l["x1"] + 2:
                return True  # 根号竖笔、绝对值竖线
    return False


def figure_blocks(pages, f, region):
    p, top, bot = region
    ls, H, W = pages.lines(f, p)
    gs = [g for g in pages.graphics(f, p)
          if top - 2 <= (g[2] + g[4]) / 2 <= bot + 2 and not is_text_decoration(g, ls, W)]
    boxes = [[g[1], g[2], g[3], g[4], 1, g[0] == "img"] for g in gs]
    merged = True
    while merged:
        merged = False
        out = []
        for bx in boxes:
            for o in out:
                if bx[0] <= o[2] + 6 and bx[2] >= o[0] - 6 and bx[1] <= o[3] + 6 and bx[3] >= o[1] - 6:
                    o[0], o[1], o[2], o[3] = min(o[0], bx[0]), min(o[1], bx[1]), max(o[2], bx[2]), max(o[3], bx[3])
                    o[4] += bx[4]
                    o[5] = o[5] or bx[5]
                    merged = True
                    break
            else:
                out.append(list(bx))
        boxes = out
    keep, inline = [], []
    for x0, t, x1, b, n, has_img in boxes:
        w, h = x1 - x0, b - t
        if not ((has_img and w >= 15 and h >= 8) or (w >= 25 and h >= 18) or (n >= 5 and w >= 25)):
            continue
        # 行内公式图：矮（<22pt）且与含汉字的文字行同处一行 → 不是配图（另计，供后续公式修复）
        row_cjk = sum(len(CJK.findall(l["text"])) for l in ls if l["top"] < b and l["bot"] > t)
        if h < 22 and row_cjk >= 2:
            inline.append([round(x0, 1), round(t, 1), round(x1, 1), round(b, 1)])
            continue
        keep.append([x0, t, x1, b])
    INLINE_FORMULA_IMAGES.extend((f, p + 1, tuple(bx)) for bx in inline)
    # 并入标注：非汉字的短文字（字母、数字、符号）中心落在图块外扩 9pt 内；以及图块正下方的“图1”图注
    chars = [c for l in ls for c in l["cs"]]
    for bx in keep:
        for _ in range(2):
            ex = [bx[0] - 9, bx[1] - 9, bx[2] + 9, bx[3] + 9]
            for c in chars:
                if CJK.match(c["t"] or ""):
                    continue
                cx, cy = (c["x0"] + c["x1"]) / 2, c["bl"] - 0.35 * c["size"]
                if ex[0] <= cx <= ex[2] and ex[1] <= cy <= ex[3]:
                    bx[0], bx[2] = min(bx[0], c["x0"]), max(bx[2], c["x1"])
                    bx[1], bx[3] = min(bx[1], c["bl"] - 0.85 * c["size"]), max(bx[3], c["bl"] + 0.25 * c["size"])
        for l in ls:
            t = nospace(l["text"])
            if CAPTION.match(t) and len(t) <= 6 and 0 <= l["top"] - bx[3] <= 16 \
                    and l["x1"] > bx[0] - 10 and l["x0"] < bx[2] + 10:
                bx[0], bx[2] = min(bx[0], l["x0"]), max(bx[2], l["x1"])
                bx[3] = max(bx[3], l["bot"])
    keep.sort(key=lambda bx: (round(bx[1] / 20), bx[0]))
    return [(p, [round(v, 1) for v in bx]) for bx in keep]


def insert_figures(prompt, md_lines):
    block = "\n" + "\n".join(md_lines)
    m = re.search(r"\n\n【第\(\d+\)问", prompt)
    if m:
        return prompt[:m.start()] + block + prompt[m.start():]
    m = re.search(r"\nA[．.]", prompt)
    if m:
        return prompt[:m.start()] + block + prompt[m.start():]
    return prompt.rstrip() + block


# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)

    items, old_items = mig.build_state(upto="wp3c_missing_figures")  # 只看上游工作包生效后的状态
    by_id = {x["id"]: x for x in items}
    legacy = {o["id"]: o for o in old_items}
    active = [x for x in items if x["status"] in ACTIVE]
    patches, decisions, manual = [], [], []
    stat = Counter()

    # ---- 3. 来源不实的“真题典例”复制品 --------------------------------------
    groups = defaultdict(list)
    for x in active:
        key = sha16(nospace(YEAR.sub("", TAG.sub("", x["prompt"] or ""))) + "\x00" + nospace(x["solution"] or ""))
        groups[key].append(x)
    fabricated = set()
    for key, xs in groups.items():
        years = {m.group(0) for x in xs for m in YEAR.finditer(
            (x["provenance"]["mother_source"] or "") + (x["provenance"]["source_name"] or "") + (x["prompt"] or "")[:30])}
        if len(xs) >= 3 and len(years) >= 3:
            xs = sorted(xs, key=lambda y: y["id"])
            for k, x in enumerate(xs):
                fabricated.add(x["id"])
                decisions.append({
                    "id": x["id"], "set_status": "draft" if k == 0 else "retired",
                    "reason": "fabricated_provenance" if k == 0 else "fabricated_duplicate",
                    "requires_legacy_prompt_sha16": sha16(legacy[x["id"]].get("prompt")),
                    "evidence": {"group_size": len(xs), "claimed_years": sorted(years),
                                 "canonical": xs[0]["id"]}})
    stat["fabricated_groups"] = sum(1 for d in decisions if d["reason"] == "fabricated_provenance")

    targets = [x for x in active if "needs_figure" in x["issues"] and x["id"] not in fabricated]

    # ---- 2. 母题 docx：兄弟条目继承主图 --------------------------------------
    fam = defaultdict(list)
    for x in items:
        m = re.match(r"(.+)_sub\d+$", x["id"])
        if m:
            fam[m.group(1)].append(x)
    for x in [t for t in targets if t["provenance"]["extractor"].startswith("mother_topic")]:
        k = re.sub(r"_sub\d+$", "", x["id"])
        sibs = sorted((y for y in fam.get(k, []) if y["id"] != x["id"]), key=lambda y: y["id"])
        lead_figs = [f for y in sibs for f in re.findall(r"!\[题目配图\]\(([^)]+)\)",
                                                       (y["prompt"] or "").split("\n\n【第(")[0])]
        any_figs = [f for y in sibs for f in re.findall(r"!\[题目配图\]\(([^)]+)\)", y["prompt"] or "")]
        figs = lead_figs[:1] or any_figs[:1]
        if not figs:
            manual.append({"id": x["id"], "reason": "no_sibling_figure"})
            continue
        new = insert_figures(x["prompt"], ["![题目配图](%s)" % figs[0]])
        patches.append({"id": x["id"], "requires_legacy_prompt_sha16": sha16(legacy[x["id"]].get("prompt")),
                        "requires_prompt_sha16_before": sha16(x["prompt"]),
                        "set": {"prompt": new, "figures": sorted(set(x["figures"]) | {figs[0]})},
                        "evidence": {"rule": "sibling_inherit", "from": figs[0], "lead": bool(lead_figs)}})
        stat["sibling"] += 1

    # ---- 1. 十年真题 PDF：按题干区域裁图 -------------------------------------
    pages = Pages()
    renders = {}
    for x in [t for t in targets if t["provenance"]["extractor"] == "ten_year_pdf"]:
        m = w3b.ID_RE.match(x["id"])
        f, lp = pages.src.locate(int(m.group(1)))
        head = nospace(IMG_MD.sub("", legacy[x["id"]].get("prompt") or ""))[:9]
        regions = stem_regions(pages, f, lp, head) if f else None
        if not regions:
            manual.append({"id": x["id"], "reason": "stem_not_located", "file": f, "page": (lp or 0) + 1})
            continue
        blocks = [b for r in regions for b in figure_blocks(pages, f, r)]
        if not blocks:
            manual.append({"id": x["id"], "reason": "no_figure_in_stem_region",
                           "regions": [[p + 1, round(t), round(b)] for p, t, b in regions]})
            continue
        mds, rels = [], []
        for p, bx in blocks:
            rel = "%s/%s_p%03d_%d_%d.png" % (FIG_REL, f.split("—")[1][:2], p + 1, int(bx[0]), int(bx[1]))
            renders[rel] = (f, p, bx)
            rels.append(rel)
            mds.append("![真题配图](%s)" % rel)
        new = insert_figures(x["prompt"], mds)
        patches.append({"id": x["id"], "requires_legacy_prompt_sha16": sha16(legacy[x["id"]].get("prompt")),
                        "requires_prompt_sha16_before": sha16(x["prompt"]),
                        "set": {"prompt": new, "figures": sorted(set(x["figures"]) | set(rels))},
                        "evidence": {"rule": "pdf_region_crop", "source_pdf": f,
                                     "regions": [[p + 1, round(t, 1), round(b, 1)] for p, t, b in regions],
                                     "blocks": [[p + 1] + bx for p, bx in blocks]}})
        stat["pdf"] += 1

    for x in [t for t in targets if t["provenance"]["extractor"] not in ("ten_year_pdf",)
              and not t["provenance"]["extractor"].startswith("mother_topic")]:
        manual.append({"id": x["id"], "reason": "no_source_figure", "extractor": x["provenance"]["extractor"]})

    cnt = Counter(m["reason"] for m in manual)
    print("[WP3c] 缺图目标 %d 条：PDF 裁图 %d、兄弟继承 %d；转人工 %d %s；截图 %d 张" % (
        len(targets), stat["pdf"], stat["sibling"], len(manual), dict(cnt), len(renders)))
    print("[WP3c] 题干区域中识别出行内公式小图 %d 处（未作配图；旧题干中对应公式缺失，留待后续修复）"
          % len(set(INLINE_FORMULA_IMAGES)))
    print("[WP3c] 来源不实复制组 %d 个：降为 draft %d 条、退役 %d 条" % (
        stat["fabricated_groups"], sum(1 for d in decisions if d["set_status"] == "draft"),
        sum(1 for d in decisions if d["set_status"] == "retired")))
    if not args.write:
        return {"patches": patches, "decisions": decisions, "manual": manual, "renders": renders, "pages": pages}

    new_img = same = 0
    for rel, (f, p, bx) in sorted(renders.items()):
        dst = os.path.join(DATA, *rel.split("/"))
        if os.path.exists(dst):
            same += 1
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        pad = 3.0
        with open(dst, "wb") as fh:
            fh.write(render(pages.src, f, p, (bx[0] - pad, bx[1] - pad, bx[2] + pad, bx[3] + pad)))
        new_img += 1
    pages.save()
    print("[图片] 新截 %d 张，已存在 %d 张" % (new_img, same))
    _write(PATCH_PATH, {"wp": "WP3c", "title": "补缺图：十年真题 PDF 题干区域裁图；母题小问继承兄弟主图",
                        "generated_by": "scripts/wp3c_missing_figures.py",
                        "sources": {f: pages.src.sha[f] for f in pages.src.files},
                        "summary": {"targets": len(targets), "patched": len(patches), "manual_review": len(manual),
                                    "manual_by_reason": dict(cnt), "images": len(renders)},
                        "manual_review": manual, "patches": patches})
    _write(DEC_PATH, {"wp": "WP3c", "title": "来源不实的“真题典例”复制品：每组保留一条降为 draft，其余退役",
                      "generated_by": "scripts/wp3c_missing_figures.py",
                      "summary": dict(Counter(d["reason"] for d in decisions)), "decisions": decisions})
    return 0


def render(src, f, p, box):
    if f not in src.pd:
        src.pd[f] = src._pdfium.PdfDocument(src._bytes(f))
    page = src.pd[f][p]
    W, H = page.get_size()
    x0, top, x1, bot = box
    img = page.render(scale=SCALE, crop=(max(0, x0), max(0, H - bot), max(0, W - x1), max(0, top))).to_pil()
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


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
