# -*- coding: utf-8 -*-
"""
wp3b_tenyear_pdf_formulas.py — 题库质量提升方案 WP3（B 部分）：十年真题 PDF 公式与上标修复

背景（2026-11-20 实测）：十年真题 1231 道来自《2026十年中考三年模拟汇编》教师版合并 PDF。
  * PDF 中 Cambria Math 公式的斜体字母**没有 Unicode 映射**（文字层为空），旧抽取结果显示为“�”；
  * 分式、根式在文字层是上下两行，旧抽取结果变成 “\\n�\\n�−4” 这样的碎片；
  * 上标与正文同一字体时只是字号变小、基线抬高，旧抽取结果把 3.6×10⁵ 拼成 “3.6×105”。
  文字层无法还原，因此本脚本：
  1. 由题号中的页码定位到 18 个专题合并 PDF（按《合并清单.txt》顺序拼接，总 761 页），并用题干开头汉字核对；
  2. 以字符**基线**（matrix[5]）而非 pdfminer 的 top/bottom 判断位置（Cambria Math 字体度量异常，
     pdfminer 给出的上下边界偏差 10pt 以上）；
  3. 把字符流切成“公式簇”：连续的 Cambria Math 字符，以及正文中的上下标字符；
       - 含无映射字形或上下叠放（分式等）的簇 → 从 PDF 截成图片 ![公式](figures/10yr_exam/formula/...)
       - 只含上下标且字形全可识别的簇 → 改写为 ^{…} / _{…}
       - 普通单行公式 → 不动
  4. 在旧题干/旧解答中按顺序查找每个簇在旧抽取结果中的“残留”（如 “��−4”“105”），
     **要求簇前或簇后两个字符与旧文本一致**才替换，避免错位；找不到就跳过。
  5. 只替换残留片段，旧文本其余部分（含配图引用）原样保留。

补丁绑定旧题干 SHA-256，写入 data/slice_patches/wp3b_tenyear_pdf_formulas.json，由 migrate_slices_v3.py 重放。

用法（cn-math-taxonomy 目录下）：
  python scripts/wp3b_tenyear_pdf_formulas.py --check
  python scripts/wp3b_tenyear_pdf_formulas.py --write
"""
import argparse
import hashlib
import io
import json
import os
import re
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE_ROOT = os.path.dirname(ROOT)
DATA = os.path.join(ROOT, "data")
V3_PATH = os.path.join(DATA, "sliced_questions_v3.json")
LEGACY_PATH = os.path.join(DATA, "sliced_mother_questions.json")
PATCH_PATH = os.path.join(DATA, "slice_patches", "wp3b_tenyear_pdf_formulas.json")
PDF_DIR = os.path.join(WORKSPACE_ROOT, "2026十年中考三年模拟汇编")
CACHE_DIR = os.path.join(WORKSPACE_ROOT, "backups", "cache", "wp3b_chars")  # 字符缓存（按源文件 SHA-256 命名）
FIG_REL = "figures/10yr_exam/formula"
SCALE = 4.0           # 截图倍率（≈288 dpi）
PAD_X, PAD_Y = 0.4, 0.8
MATH_FONT = "CambriaMath"
UNKNOWN = "\ufffd"
ID_RE = re.compile(r"^sliced_10yr_p(\d+)_q(\d+)_(?:sub\d+|single)$")
CJK = re.compile(r"[\u4e00-\u9fff]")
AD_10YR = re.compile(r"\s*(提分微信|微信|加微信|QQ群?)[:：]?\s*\d{5,}\s*")


def sha16(s):
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------
# 源 PDF：18 个专题合并 PDF 按文件名排序即《合并清单》顺序
# ---------------------------------------------------------------------------
class Sources:
    def __init__(self):
        import pdfplumber
        import pypdfium2 as pdfium
        self._plumber, self._pdfium = pdfplumber, pdfium
        self.files = sorted(f for f in os.listdir(PDF_DIR) if f.endswith("（教师版合并）.pdf"))
        self.raw, self.pl, self.pd, self.npages = {}, {}, {}, {}
        self.offsets = []  # (start_page_1based, file)
        start = 1
        for f in self.files:
            n = len(pdfium.PdfDocument(self._bytes(f)))
            self.npages[f] = n
            self.offsets.append((start, f))
            start += n
        self.total = start - 1
        self.page_cache = {}
        self.sha = {f: hashlib.sha256(self._bytes(f)).hexdigest() for f in self.files}
        self.file_cache = {}
        self.dirty = set()

    def _bytes(self, f):
        if f not in self.raw:
            with open(os.path.join(PDF_DIR, f), "rb") as fh:
                self.raw[f] = fh.read()
        return self.raw[f]

    def locate(self, merged_page):
        for start, f in reversed(self.offsets):
            if merged_page >= start:
                return f, merged_page - start  # 0-based 本地页
        return None, None

    def _cache_path(self, f):
        return os.path.join(CACHE_DIR, "%s.json" % self.sha[f][:16])

    def _load_cache(self, f):
        if f not in self.file_cache:
            self.file_cache[f] = {}
            p = self._cache_path(f)
            if os.path.exists(p):
                with open(p, encoding="utf-8") as fh:
                    d = json.load(fh)
                self.file_cache[f] = {int(k): v for k, v in d["pages"].items()}
        return self.file_cache[f]

    def save_cache(self, f):
        os.makedirs(CACHE_DIR, exist_ok=True)
        p = self._cache_path(f)
        with open(p + ".tmp", "w", encoding="utf-8") as fh:
            json.dump({"source": f, "sha256": self.sha[f],
                       "pages": {str(k): v for k, v in sorted(self._load_cache(f).items())}}, fh, ensure_ascii=False)
        os.replace(p + ".tmp", p)

    def chars(self, f, i):
        key = (f, i)
        if key not in self.page_cache:
            fc = self._load_cache(f)
            if i in fc:
                out, H, W = fc[i]["chars"], fc[i]["H"], fc[i]["W"]
            else:
                if f not in self.pl:
                    self.pl[f] = self._plumber.open(io.BytesIO(self._bytes(f)))
                pg = self.pl[f].pages[i]
                H, W = float(pg.height), float(pg.width)
                out = []
                for c in pg.chars:
                    m = c.get("matrix") or (1, 0, 0, 1, c["x0"], H - c["bottom"])
                    font = c["fontname"]
                    out.append({"t": c["text"] or "", "font": MATH_FONT if MATH_FONT in font else font.split("+")[-1],
                                "size": round(float(c["size"]), 2), "x0": round(float(c["x0"]), 2),
                                "x1": round(float(c["x1"]), 2), "bl": round(H - float(m[5]), 2)})
                fc[i] = {"chars": out, "H": H, "W": W}
                self.dirty.add(f)
            self.page_cache[key] = (out, H, W)
        return self.page_cache[key]

    def render(self, f, i, box):
        if f not in self.pd:
            self.pd[f] = self._pdfium.PdfDocument(self._bytes(f))
        page = self.pd[f][i]
        W, H = page.get_size()
        x0, top, x1, bot = box
        img = page.render(scale=SCALE, crop=(max(0, x0), max(0, H - bot), max(0, W - x1), max(0, top))).to_pil()
        buf = io.BytesIO()
        img.save(buf, "PNG")
        return buf.getvalue()


# ---------------------------------------------------------------------------
# 公式簇
# ---------------------------------------------------------------------------
def ch_text(c):
    return c["t"] if c["t"] else UNKNOWN


def is_math(c):
    return MATH_FONT in c["font"]


def clusters(chars):
    """返回 [(start, end, kind, payload)]，按字符流顺序。kind: image / script。"""
    out = []
    n = len(chars)
    i = 0
    prev_main = None  # 最近一个正文字符（用作基线参照）
    last_end = 0
    while i < n:
        c = chars[i]
        if is_math(c):
            # 公式区：连续的 Cambria Math 字符，并吸收公式内部换了字体的上下标（如 S 下标“四边形”）
            # 参照基线：同一行的正文字符（前一个，或往后找第一个正常字号的正文字符）
            zref = None
            if prev_main is not None and abs(prev_main["bl"] - c["bl"]) <= 0.6 * prev_main["size"]:
                zref = prev_main
            if zref is None:
                for z in chars[i + 1:i + 16]:
                    if not is_math(z) and z["t"].strip() and z["size"] >= 0.9 * c["size"] \
                            and abs(z["bl"] - c["bl"]) <= 1.0 * c["size"]:
                        zref = z
                        break
            if zref is None:
                zref = {"bl": c["bl"], "size": c["size"]}
            j = i
            while j < n:
                cj = chars[j]
                if j > i and (cj["bl"] - zref["bl"] > 0.95 * zref["size"] or zref["bl"] - cj["bl"] > 1.3 * zref["size"]):
                    break  # 换行：公式簇不跨行（否则截图会把两行之间的其他文字一起截进来）
                if is_math(cj):
                    j += 1
                    continue
                rel = (zref["bl"] - cj["bl"]) / zref["size"]
                inner = cj["t"].strip() and cj["size"] < 0.85 * zref["size"] and abs(rel) > 0.12
                if inner and j + 1 < n and any(is_math(z) for z in chars[j + 1:j + 12]):
                    j += 1
                    continue
                break
            seg = chars[i:j]
            kind, payload = classify(seg, zref)
            if kind:
                out.append((i, j, kind, payload))
            last_end = j
            i = j
            continue
        # 正文中的上下标：字号变小且基线明显偏移，挂在前一个正文字符后
        if prev_main is not None and i >= last_end and c["t"].strip() and not is_math(prev_main) \
                and c["size"] < 0.85 * prev_main["size"]:
            rel = (prev_main["bl"] - c["bl"]) / prev_main["size"]
            if rel > 0.25 or rel < -0.12:
                sup = rel > 0
                j = i
                while j < n and chars[j]["t"].strip() and not is_math(chars[j]) \
                        and chars[j]["size"] < 0.85 * prev_main["size"] \
                        and ((prev_main["bl"] - chars[j]["bl"]) / prev_main["size"] > 0.25) == sup:
                    j += 1
                base_i = i - 1
                while base_i >= 0 and not chars[base_i]["t"].strip():
                    base_i -= 1
                if base_i >= last_end and j > i:
                    txt = "".join(ch_text(x) for x in chars[i:j])
                    out.append((base_i + 1, j, "script", ("^{%s}" if sup else "_{%s}") % txt))
                    last_end = j
                    i = j
                    continue
        if c["t"].strip() and not is_math(c):
            prev_main = c
        i += 1
    return out


def classify(seg, ref):
    size0 = ref["size"]
    unknown = any(not s["t"] for s in seg)
    parts, stacked = [], False
    for s in seg:
        rel = (ref["bl"] - s["bl"]) / size0
        small = s["size"] < 0.9 * size0
        if abs(rel) <= 0.12:
            parts.append(("n", ch_text(s)))
        elif rel > 0.25 and small:
            parts.append(("^", ch_text(s)))
        elif rel < -0.12 and small:
            parts.append(("_", ch_text(s)))
        else:
            stacked = True
            parts.append(("?", ch_text(s)))
    if unknown or stacked:
        return "image", None
    if all(k == "n" for k, _ in parts):
        return None, None
    txt, cur = [], None
    for k, t in parts:
        if k != cur:
            if cur in ("^", "_"):
                txt.append("}")
            if k in ("^", "_"):
                txt.append(k + "{")
            cur = k
        txt.append(t)
    if cur in ("^", "_"):
        txt.append("}")
    return "script", "".join(txt)


def box_of(seg):
    x0 = min(s["x0"] for s in seg) - PAD_X
    x1 = max(s["x1"] for s in seg) + PAD_X
    top = min(s["bl"] - 0.85 * s["size"] for s in seg) - PAD_Y
    bot = max(s["bl"] + 0.30 * s["size"] for s in seg) + PAD_Y
    return (round(x0, 1), round(top, 1), round(x1, 1), round(bot, 1))


# ---------------------------------------------------------------------------
# 旧文本中的残留匹配
# ---------------------------------------------------------------------------
def norm_map(s):
    idx = [k for k, ch in enumerate(s) if not ch.isspace()]
    return "".join(s[k] for k in idx), idx


def context(chars, a, b, k=2):
    pre, post = [], []
    p = a - 1
    while p >= 0 and len(pre) < k:
        if chars[p]["t"].strip() or not chars[p]["t"]:
            pre.insert(0, ch_text(chars[p]))
        p -= 1
    q = b
    while q < len(chars) and len(post) < k:
        if chars[q]["t"].strip() or not chars[q]["t"]:
            post.append(ch_text(chars[q]))
        q += 1
    return "".join(pre), "".join(post)


def apply_clusters(text, chars, cls, emit_image, window=1500):
    """在 text 中按顺序替换各簇的残留。返回 (new_text, n_replaced)。"""
    norm, idx = norm_map(text)
    ptr, reps = 0, []
    for (a, b, kind, payload) in cls:
        residue = "".join(ch_text(x) for x in chars[a:b] if x["t"].strip() or not x["t"])
        if not residue:
            continue
        pre, post = context(chars, a, b)
        hit = None
        pos = norm.find(residue, ptr)
        while pos != -1 and pos - ptr <= window:
            ok_pre = len(pre) == 2 and norm[max(0, pos - 2):pos] == pre
            ok_post = len(post) == 2 and norm[pos + len(residue):pos + len(residue) + 2] == post
            if ok_pre or ok_post:
                hit = pos
                break
            pos = norm.find(residue, pos + 1)
        if hit is None:
            continue
        rep = emit_image(a, b) if kind == "image" else payload  # 正文上标簇的残留只含上标字符本身
        s0, s1 = idx[hit], idx[hit + len(residue) - 1] + 1
        reps.append((s0, s1, rep))
        ptr = hit + len(residue)
    for s0, s1, rep in sorted(reps, reverse=True):
        text = text[:s0] + rep + text[s1:]
    return text, len(reps)


# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    g.add_argument("--warm-cache", metavar="A:B", help="只预取第 A..B-1 个源文件全部页面的字符缓存后退出（大文件分批用）")
    args = ap.parse_args(argv)

    if args.warm_cache:
        a, b = (int(z) for z in args.warm_cache.split(":"))
        src = Sources()
        for f in src.files[a:b]:
            for i in range(src.npages[f]):
                src.chars(f, i)
            if f in src.dirty:
                src.save_cache(f)
            print("[缓存] %s：%d 页" % (f, src.npages[f]))
        return 0

    import migrate_slices_v3 as mig
    items, old_items = mig.build_state(upto="wp3b_tenyear_pdf_formulas")  # 只看上游工作包生效后的状态
    legacy = {x["id"]: x for x in old_items}
    own = "data/slice_patches/" + os.path.basename(PATCH_PATH)
    targets = [x for x in items if x["provenance"]["extractor"] == "ten_year_pdf"
               and legacy[x["id"]].get("content_quality") == "usable"
               and not any(p["file"] != own for p in x.get("patches", []))
               and not any(d["set_status"] == "retired" for d in x.get("decisions", []))]

    src = Sources()
    images = {}  # rel -> (f, page, box)
    patches, manual = [], []
    stat = Counter()

    for x in targets:
        m = ID_RE.match(x["id"])
        if not m:
            manual.append({"id": x["id"], "reason": "id_unparsed"})
            continue
        mp = int(m.group(1))
        f, lp = src.locate(mp)
        o = legacy[x["id"]]
        old_prompt, old_sol = o.get("prompt") or "", o.get("explanation") or o.get("answer") or ""
        head = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", old_prompt.split("【第(")[0])
        key = "".join(CJK.findall(head))[:10]
        found = None
        for cand in (lp, lp - 1, lp + 1):
            if f and 0 <= cand < src.npages[f]:
                chs, H, W = src.chars(f, cand)
                if len(key) >= 4 and key in "".join(CJK.findall("".join(c["t"] for c in chs))):
                    found = cand
                    break
        if found is None:
            manual.append({"id": x["id"], "reason": "not_located", "file": f, "page": lp + 1 if lp is not None else None})
            continue
        # 区域：本页 + 后两页（题目与解答常跨页，压轴题解答可达三页）
        chars = list(src.chars(f, found)[0])
        page_of = [found] * len(chars)
        for extra in (1, 2):
            if found + extra < src.npages[f]:
                nxt = src.chars(f, found + extra)[0]
                chars += nxt
                page_of += [found + extra] * len(nxt)
        # 从题干开头附近开始
        cjk_pos = [k for k, c in enumerate(chars) if CJK.match(c["t"] or "")]
        stream = "".join(chars[k]["t"] for k in cjk_pos)
        at = stream.find(key)
        start = cjk_pos[at] if at >= 0 else 0
        sub = chars[start:]
        sub_pages = page_of[start:]
        cls = clusters(sub)

        def emit_image(a, b):
            seg = [c for c in sub[a:b]]
            pg = sub_pages[a]
            seg = [c for c, p in zip(sub[a:b], sub_pages[a:b]) if p == pg]
            box = box_of(seg)
            fid = "%s_p%03d_%d_%d" % (f[:len("2026十年中考三年模拟汇编—")+2][-2:], pg + 1, int(box[0]), int(box[1]))
            rel = "%s/%s.png" % (FIG_REL, fid)
            images[rel] = (f, pg, box)
            return "![公式](%s)" % rel

        new_prompt, n1 = apply_clusters(old_prompt, sub, cls, emit_image)
        new_sol, n2 = apply_clusters(old_sol, sub, cls, emit_image)
        new_prompt2 = AD_10YR.sub("\n", new_prompt)
        new_sol2 = AD_10YR.sub("\n", new_sol)
        ads = (new_prompt2 != new_prompt) or (new_sol2 != new_sol)
        stat["clusters"] += len(cls)
        stat["replaced"] += n1 + n2
        if n1 + n2 == 0 and not ads:
            stat["no_change"] += 1
            continue
        st = {}
        if new_prompt2 != old_prompt:
            st["prompt"] = new_prompt2
        if new_sol2 != old_sol:
            st["solution"] = new_sol2
        if not st:
            continue
        patches.append({"id": x["id"], "requires_legacy_prompt_sha16": sha16(old_prompt), "set": st,
                        "evidence": {"source_pdf": f, "page": found + 1, "merged_page": mp,
                                     "clusters": len(cls), "replaced_prompt": n1, "replaced_solution": n2,
                                     "ad_removed": ads,
                                     "unknown_left_prompt": st.get("prompt", old_prompt).count(UNKNOWN),
                                     "unknown_left_solution": st.get("solution", old_sol).count(UNKNOWN)}})

    left = sum(1 for p in patches if p["evidence"]["unknown_left_prompt"])
    if args.write:
        for f in sorted(src.dirty):
            src.save_cache(f)
    print("[WP3-B] 目标 %d 条；补丁 %d 条；无需修改 %d 条；未定位 %d 条；公式簇 %d，已替换 %d；补丁后题干仍含“�” %d 条；截图 %d 张"
          % (len(targets), len(patches), stat["no_change"], len(manual), stat["clusters"], stat["replaced"],
             left, len(images)))
    if not args.write:
        return {"patches": patches, "manual": manual, "images": images, "src": src}

    new = same = 0
    for rel, (f, pg, box) in sorted(images.items()):
        dst = os.path.join(DATA, *rel.split("/"))
        if os.path.exists(dst):
            same += 1
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as fh:
            fh.write(src.render(f, pg, box))
        new += 1
    print("[图片] 新截 %d 张，已存在 %d 张" % (new, same))
    out = {
        "wp": "WP3",
        "title": "十年真题 PDF：无映射公式截图、上下标还原、推广水印剔除",
        "generated_by": "scripts/wp3b_tenyear_pdf_formulas.py",
        "sources": {f: src.sha[f] for f in src.files},
        "summary": {"targets": len(targets), "patched": len(patches), "manual_review": len(manual),
                    "clusters": stat["clusters"], "replaced": stat["replaced"], "images": len(images)},
        "manual_review": manual,
        "patches": patches,
    }
    os.makedirs(os.path.dirname(PATCH_PATH), exist_ok=True)
    tmp = PATCH_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, PATCH_PATH)
    print("[写入] %s" % PATCH_PATH)
    return 0


if __name__ == "__main__":
    r = main()
    sys.exit(r if isinstance(r, int) else 0)
