# -*- coding: utf-8 -*-
"""
wp2_reextract_from_source.py — 题库质量提升方案 WP2：回源重抽（题干 + 分问解答 + 配图）

背景（2026-11-20 实测）：
  * 原切片器用 python-docx 的 paragraph.text 取文本：OMML 公式（源文件共 1904 个）、上下标、
    行内公式图片全部丢失，造成 “若x☆1”“先化简，再求值：，其中…” 这类空壳题干；
  * ZKSX 系列 29 个 docx 的图片从未导出，646 道题没有任何配图；
  * 解答整段拼接进最后一个小问的 prompt（学生作答时直接可见），其余小问答案为占位句。

本脚本对旧库中 content_quality=placeholder、且未被其他工作包退役的条目：
  1. 按 source_file 找到源 docx，逐段**保真渲染**：OMML → $LaTeX$，上下标 → ^{ } / _{ }，
     行内图片 → ![公式|题目配图](figures/...)，剔除推广水印段落；
  2. 以题号段落为界切出原题，分为 题干（导语 + （1）（2）（3）小问）与 解答；
  3. 解答按 （k） 标记切成分问段落，与 v3 中的小问条目逐一对齐；
  4. 对齐全部通过的，生成补丁（prompt / solution / figures）写入
     data/slice_patches/wp2_reextract_from_source.json，由 migrate_slices_v3.py 重放；
     任何一项校验不过的，列入 manual_review，不打补丁。

安全约束：补丁绑定旧库 prompt 的 SHA-256；旧库内容变化后补丁拒绝应用（迁移失败）。
本脚本不修改题库数据；--write 时只新增图片文件（已存在且内容不同则报错，不覆盖）。

用法（cn-math-taxonomy 目录下）：
  python scripts/wp2_reextract_from_source.py --check     # 只统计
  python scripts/wp2_reextract_from_source.py --write     # 导出图片 + 写补丁 + 写抽检单
"""
import argparse
import hashlib
import io
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE_ROOT = os.path.dirname(ROOT)
DATA = os.path.join(ROOT, "data")
V3_PATH = os.path.join(DATA, "sliced_questions_v3.json")
LEGACY_PATH = os.path.join(DATA, "sliced_mother_questions.json")
PATCH_PATH = os.path.join(DATA, "slice_patches", "wp2_reextract_from_source.json")
MERGE_DECISION_PATH = os.path.join(DATA, "slice_decisions", "wp2_missliced_merge.json")
IMG_BACKUP_DIR = os.path.join(WORKSPACE_ROOT, "backups", "figures_vector_raw")
REVIEW_PATH = os.path.join(ROOT, "reports", "slice_quality", "wp2_review_sample.md")
SOURCE_DIRS = [
    os.path.join(WORKSPACE_ROOT, "文档合并工作", "converted"),
    os.path.join(WORKSPACE_ROOT, "初中母题（人教版+通用版）"),
]
MERGED_PREFIX = "初中数学母题（通用版）解析版合并"
FORMULA_IMG_MAX_H = 48  # 高度不超过此像素的行内图视为公式图

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "v": "urn:schemas-microsoft-com:vml",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
}
W, M, A, R, V, MC = ("{%s}" % NS[k] for k in ("w", "m", "a", "r", "v", "mc"))

AD_LINE = re.compile(r"关注公众号|截图扫码|QQ群|打印前可删除|加微信|微信[:：号]|微信\s*\d{5,}|zxcz\d+|学霸点睛")
# 旧库中被拍平成一行的推广块（用于比对前清洗旧题干）
AD_INLINE = re.compile(r"\d?\s*关注公众号.*?打印前可删除此页|更多(免费)?资源请关注微信公众号[^\s，。]*|"
                       r"提分微信\s*\d+|更多学习资料加微信[:：]?\s*\w+", re.S)
Q_START = re.compile(r"^\s*(\d{1,3})\s*[．.、](?!\d)")
MOTHER_TAG = re.compile(r"^\s*【母题题文】\s*")  # 母题例题：“【母题题文】题干 … 【答案】… 【试题解析】…”
SECTION = re.compile(r"^\s*(考向|【母题来源】|【母题题文】|专题\s*\d|题型|类型|模型\s*\d|母题)")
SOL_START = re.compile(r"^\s*(解[:：]|【答案】|【解析】|【详解】|【分析】|【解答】|【试题解析】|证明[:：]|【点睛】)")
SUB_SOL_START = re.compile(r"^\s*[（(]\s*1\s*[）)]\s*(解[:：]|证明[:：]|【解答】|【详解】)")
SUB_LINE = re.compile(r"^\s*[（(]\s*1\s*[）)]")
SUB_MARK = re.compile(r"(?:(?<=^)|(?<=[\n；;．。？?：:\s]))[（(]\s*(\d)\s*[）)]")
IMG_MD = re.compile(r"!\[[^\]]*\]\([^)]*\)")
LABEL = re.compile(r"【第\((\d+)\)问[^】]*】")
CJK = re.compile(r"[\u4e00-\u9fff]")
BLANK_TOKEN = re.compile(r"⟦(.*?)⟧", re.S)
BLANK_FILL = "\u3000\u3000\u3000\u3000"
# 题干中嵌有“例：…解：…”/“任务一…”等阅读材料或作答任务时，“解：”不一定是解答起点
TASK_CUE = re.compile(r"(^|\n)\s*(任务[一二三四五]|问题\s*[1-9一二三]|【[^】]*(问题|探究|应用|发现|拓展|新知|延伸|迁移)[^】]*】)")
ASK_CUE = re.compile(r"求|证明|试|判断|是否|多少|？|\?|写出|填空|选择|计算|化简|解方程|画出|作出|说明|[（(]\s*[）)]|\u3000\u3000")
METHOD_NOTE = re.compile(r"一般思路|解题思路|结论[:：]|方法[:：]|转换法|模型[:：]|步骤[:：]")


# ============================================================================
# OMML → LaTeX
# ============================================================================
ACC = {"\u20d7": "\\vec", "\u2192": "\\vec", "\u0302": "\\hat", "^": "\\hat",
       "\u0304": "\\bar", "\u00af": "\\bar", "\u0303": "\\tilde", "\u0307": "\\dot"}
NARY = {"\u2211": "\\sum", "\u220f": "\\prod", "\u222b": "\\int", "\u222c": "\\iint", "\u222e": "\\oint"}
DELIM = {"{": "\\{", "}": "\\}", "|": "|", "\u2016": "\\|", "\u3008": "\\langle", "\u3009": "\\rangle",
         "[": "[", "]": "]", "(": "(", ")": ")", "": "."}
TEXT_MAP = {"\u2212": "-", "\u00d7": "\\times ", "\u00f7": "\\div ", "\u00b7": "\\cdot ", "\u2264": "\\le ",
            "\u2265": "\\ge ", "\u2260": "\\ne ", "\u00b1": "\\pm ", "\u221e": "\\infty ", "\u03c0": "\\pi ",
            "\u2220": "\\angle ", "\u25b3": "\\triangle ", "\u2234": "\\therefore ", "\u2235": "\\because ",
            "\u00b0": "^{\\circ}", "\u221a": "\\surd ", "\u2248": "\\approx ", "\u22a5": "\\perp ",
            "\u2225": "\\parallel ", "\u2245": "\\cong ", "\u223d": "\\sim ", "\u03b1": "\\alpha ",
            "\u03b2": "\\beta ", "\u03b8": "\\theta "}


def _val(el, path):
    x = el.find(path)
    return None if x is None else x.get(M + "val")


def _kids(el, tag):
    x = el.find(M + tag)
    return omml(x) if x is not None else ""


def omml(el):
    """把 m:* 子树转为 LaTeX（不含外层 $）。未知元素递归其子节点，保证不丢文字。"""
    if el is None:
        return ""
    tag = el.tag
    if tag == M + "r":
        t = "".join(x.text or "" for x in el.iter(M + "t"))
        return "".join(TEXT_MAP.get(ch, ch) for ch in t)
    if tag == M + "f":
        if _val(el, M + "fPr/" + M + "type") == "lin":
            return "%s/%s" % (_kids(el, "num"), _kids(el, "den"))
        return "\\frac{%s}{%s}" % (_kids(el, "num"), _kids(el, "den"))
    if tag == M + "sSup":
        return "{%s}^{%s}" % (_kids(el, "e"), _kids(el, "sup"))
    if tag == M + "sSub":
        return "{%s}_{%s}" % (_kids(el, "e"), _kids(el, "sub"))
    if tag == M + "sSubSup":
        return "{%s}_{%s}^{%s}" % (_kids(el, "e"), _kids(el, "sub"), _kids(el, "sup"))
    if tag == M + "sPre":
        return "{}_{%s}^{%s}{%s}" % (_kids(el, "sub"), _kids(el, "sup"), _kids(el, "e"))
    if tag == M + "rad":
        deg = _kids(el, "deg")
        hide = _val(el, M + "radPr/" + M + "degHide") in ("1", "on", "true")
        return ("\\sqrt{%s}" % _kids(el, "e")) if (hide or not deg.strip()) else ("\\sqrt[%s]{%s}" % (deg, _kids(el, "e")))
    if tag == M + "d":
        pr = el.find(M + "dPr")
        beg = _val(pr, M + "begChr") if pr is not None else None
        end = _val(pr, M + "endChr") if pr is not None else None
        sep = _val(pr, M + "sepChr") if pr is not None else None
        beg = "(" if beg is None else beg
        end = ")" if end is None else end
        sep = "," if sep is None else sep
        inner = sep.join(omml(e) for e in el.findall(M + "e"))
        if beg == "{" and end == "":  # 方程组
            return "\\begin{cases}%s\\end{cases}" % inner.replace("\\begin{array}{l}", "").replace("\\end{array}", "")
        return "\\left%s %s\\right%s" % (DELIM.get(beg, beg), inner, DELIM.get(end, end))
    if tag == M + "nary":
        pr = el.find(M + "naryPr")
        ch = _val(pr, M + "chr") if pr is not None else None
        op = NARY.get(ch or "\u222b", ch or "\\int")
        return "%s_{%s}^{%s}{%s}" % (op, _kids(el, "sub"), _kids(el, "sup"), _kids(el, "e"))
    if tag == M + "func":
        return "\\%s{%s}" % (_kids(el, "fName").strip("\\ ") or "operatorname", _kids(el, "e")) \
            if _kids(el, "fName").strip() in ("sin", "cos", "tan", "cot", "log", "ln", "lg") \
            else "%s{%s}" % (_kids(el, "fName"), _kids(el, "e"))
    if tag == M + "acc":
        ch = _val(el, M + "accPr/" + M + "chr") or "\u0302"
        return "%s{%s}" % (ACC.get(ch, "\\overset{%s}" % ch), _kids(el, "e"))
    if tag == M + "bar":
        pos = _val(el, M + "barPr/" + M + "pos") or "bot"
        return ("\\overline{%s}" if pos == "top" else "\\underline{%s}") % _kids(el, "e")
    if tag == M + "groupChr":
        ch = _val(el, M + "groupChrPr/" + M + "chr") or "\u23df"
        pos = _val(el, M + "groupChrPr/" + M + "pos") or "bot"
        return ("\\overset{%s}{%s}" if pos == "top" else "\\underset{%s}{%s}") % (ch, _kids(el, "e"))
    if tag == M + "limLow":
        return "\\underset{%s}{%s}" % (_kids(el, "lim"), _kids(el, "e"))
    if tag == M + "limUpp":
        return "\\overset{%s}{%s}" % (_kids(el, "lim"), _kids(el, "e"))
    if tag == M + "eqArr":
        return "\\begin{array}{l}%s\\end{array}" % "\\\\".join(omml(e) for e in el.findall(M + "e"))
    if tag == M + "m":
        rows = ["&".join(omml(e) for e in mr.findall(M + "e")) for mr in el.findall(M + "mr")]
        return "\\begin{matrix}%s\\end{matrix}" % "\\\\".join(rows)
    if tag.endswith("Pr") or tag in (M + "ctrlPr",):
        return ""
    return "".join(omml(c) for c in el)


# ============================================================================
# docx 保真渲染
# ============================================================================
class DocRenderer:
    def __init__(self, path, fig_dir_rel, fig_dir_abs):
        import docx  # python-docx
        self.path = path
        self.doc = docx.Document(path)
        self.fig_rel = fig_dir_rel
        self.fig_abs = fig_dir_abs
        self.rels = self.doc.part.related_parts
        self.img_cache = {}
        self.used_images = {}  # rel path -> (rid, blob, content_type)
        self.heights = {}

    def _image(self, rid):
        if not rid or rid not in self.rels:
            return ""
        if rid in self.img_cache:
            return self.img_cache[rid]
        part = self.rels[rid]
        ct = part.content_type
        blob = part.blob
        ext = {"image/png": ".png", "image/jpeg": ".jpeg", "image/gif": ".gif", "image/bmp": ".bmp"}.get(ct, ".png")
        rel = "%s/%s%s" % (self.fig_rel, rid, ext)
        h = None
        try:
            from PIL import Image
            if ct in ("image/x-wmf", "image/x-emf"):
                try:
                    import wmf_converter
                    conv = wmf_converter.convert_wmf_to_png(blob)
                    if conv.get("png_bytes"):
                        im = Image.open(io.BytesIO(conv["png_bytes"]))
                        h = im.size[1]
                except Exception:
                    pass
            if h is None:
                im = Image.open(io.BytesIO(blob))
                if ct in ("image/x-wmf", "image/x-emf"):
                    try:
                        im.load(dpi=192)
                    except TypeError:
                        im.load()
                h = im.size[1]
        except Exception:
            pass
        self.heights[rel] = h
        md = "![IMG](%s)" % rel
        self.img_cache[rid] = md
        self.used_images[rel] = (rid, blob, ct)
        return md

    def _alt_content(self, el):
        ch = el.find(MC + "Choice")
        fb = el.find(MC + "Fallback")
        if ch is not None and (ch.find(".//" + A + "blip") is not None or ch.find(".//" + W + "t") is not None):
            return self._inline(ch)
        return self._inline(fb) if fb is not None else ""

    def _run(self, r):
        rpr = r.find(W + "rPr")
        va = None
        if rpr is not None:
            x = rpr.find(W + "vertAlign")
            va = x.get(W + "val") if x is not None else None
        out = []
        for c in r:
            t = c.tag
            if t == W + "t":
                out.append(c.text or "")
            elif t in (W + "tab",):
                out.append(" ")
            elif t in (W + "br", W + "cr"):
                out.append("\n")
            elif t == W + "noBreakHyphen":
                out.append("-")
            elif t == W + "sym":
                code = c.get(W + "char") or ""
                try:
                    out.append(chr(int(code, 16)) if int(code, 16) >= 0x20 and int(code, 16) < 0xF000 else "")
                except ValueError:
                    pass
            elif t == W + "drawing":
                for b in c.iter(A + "blip"):
                    out.append(self._image(b.get(R + "embed")))
            elif t in (W + "pict", W + "object"):
                for b in c.iter(V + "imagedata"):
                    out.append(self._image(b.get(R + "id")))
            elif t == MC + "AlternateContent":
                out.append(self._alt_content(c))
        return "".join(out), va

    def _inline(self, el):
        parts = []
        sup_buf, sub_buf, ul_buf = [], [], []

        def flush():
            if sup_buf:
                (ul_buf if ul_open[0] else parts).append("^{%s}" % "".join(sup_buf))
                sup_buf.clear()
            if sub_buf:
                (ul_buf if ul_open[0] else parts).append("_{%s}" % "".join(sub_buf))
                sub_buf.clear()

        ul_open = [False]

        def close_ul():
            """解析版 docx 的填空答案以“下划线 + 全角空格衬垫”写在空里；只有带衬垫的才视为填空答案。"""
            flush()
            if ul_open[0]:
                s = "".join(ul_buf)
                core = s.strip(" \u3000")
                padded = s[:1] in (" ", "\u3000") or s[-1:] in (" ", "\u3000")
                parts.append("⟦%s⟧" % core if (core and padded) else s)
                ul_buf.clear()
                ul_open[0] = False

        for c in el:
            t = c.tag
            if t == W + "r":
                txt, va = self._run(c)
                u = c.find(W + "rPr/" + W + "u")
                is_ul = u is not None and u.get(W + "val") not in (None, "none")
                if is_ul and not ul_open[0]:
                    flush()
                    ul_open[0] = True
                elif not is_ul and ul_open[0]:
                    close_ul()
                sink = ul_buf if ul_open[0] else parts
                if va == "superscript" and txt.strip():
                    if sub_buf:
                        flush()
                    sup_buf.append(txt)
                elif va == "subscript" and txt.strip():
                    if sup_buf:
                        flush()
                    sub_buf.append(txt)
                else:
                    flush()
                    sink.append(txt)
            elif t == M + "oMath":
                flush()
                (ul_buf if ul_open[0] else parts).append("$%s$" % omml(c).strip())
            elif t == M + "oMathPara":
                close_ul()
                parts.append(" ".join("$%s$" % omml(x).strip() for x in c.iter(M + "oMath")))
            elif t in (W + "hyperlink", W + "smartTag", W + "ins", W + "fldSimple", W + "customXml", W + "dir", W + "bdo"):
                close_ul()
                parts.append(self._inline(c))
            elif t == W + "sdt":
                close_ul()
                sc = c.find(W + "sdtContent")
                if sc is not None:
                    parts.append(self._inline(sc))
            elif t == MC + "AlternateContent":
                close_ul()
                parts.append(self._alt_content(c))
        close_ul()
        return "".join(parts)

    @staticmethod
    def _plain(p):
        """与原切片器一致的纯文本：只取 w:t（不含公式与图片），用于定位原题。"""
        return "".join(x.text or "" for x in p.iter(W + "t") if x.getparent().getparent().tag != M + "r")

    def _label_images(self, rendered):
        """同段有文字的行内图 → 公式（高度不超过 FORMULA_IMG_MAX_H*2.5 时）；独占一段的图 → 题目配图。"""
        only_img = not IMG_MD.sub("", rendered).strip()

        def rep(m):
            rel = m.group(1)
            h = self.heights.get(rel)
            inline = (not only_img) and (h is None or h <= FORMULA_IMG_MAX_H * 2.5)
            return "![%s](%s)" % ("公式" if inline else "题目配图", rel)
        return re.sub(r"!\[IMG\]\(([^)]+)\)", rep, rendered)

    def lines(self):
        """按文档顺序产出 (rendered, plain)；表格按行渲染为“单元格 | 单元格”。"""
        out = []
        for el in self.doc.element.body:
            if el.tag == W + "p":
                out.append((self._label_images(self._inline(el).strip()), self._plain(el).strip()))
            elif el.tag == W + "tbl":
                for tr in el.iter(W + "tr"):
                    cells_r, cells_p = [], []
                    for tc in tr.iter(W + "tc"):
                        cells_r.append(" ".join(self._label_images(self._inline(p).strip())
                                                for p in tc.iter(W + "p")).strip())
                        cells_p.append(" ".join(self._plain(p).strip() for p in tc.iter(W + "p")).strip())
                    row = " | ".join(cells_r)
                    out.append((row.replace("![题目配图]", "![公式]") if IMG_MD.sub("", row).strip(" |") else row,
                                " | ".join(cells_p)))
        return out


# ============================================================================
# 原题切分与对齐
# ============================================================================
def cjk_key(s, n=None):
    s = IMG_MD.sub("", s or "")
    s = re.sub(r"\$[^$]*\$", "", s)
    k = "".join(CJK.findall(s))
    return k[:n] if n else k


def find_marks(text, n_expected=None):
    """在文本中按 1,2,3… 递增顺序找小问标记，返回 [(k, start, end)]。"""
    found, want, pos = [], 1, 0
    for m in SUB_MARK.finditer(text):
        if m.start() < pos:
            continue
        k = int(m.group(1))
        if k == want:
            found.append((k, m.start(), m.end()))
            want += 1
            pos = m.end()
            if n_expected and want > n_expected:
                break
    return found


def split_by_marks(text, marks):
    head = text[:marks[0][1]].strip() if marks else text.strip()
    segs = []
    for i, (k, s, e) in enumerate(marks):
        end = marks[i + 1][1] if i + 1 < len(marks) else len(text)
        segs.append(text[e:end].strip())
    return head, segs


def question_blocks(lines):
    """以题号行为起点、下一题号行/栏目标题为终点，返回 [(start_idx, end_idx)]。"""
    starts = [i for i, (_, p) in enumerate(lines) if Q_START.match(p) or MOTHER_TAG.match(p)]
    blocks = []
    for j, s in enumerate(starts):
        e = starts[j + 1] if j + 1 < len(starts) else len(lines)
        for t in range(s + 1, e):
            if SECTION.match(lines[t][1]):
                e = t
                break
        blocks.append((s, e))
    return blocks


def parse_block(lines, s, e):
    # 推广语常被直接拼在正文段落末尾（如“…请说明理由．更多免费资源请关注微信公众号：…”）：
    # 先按片段剔除，剔除后仍含推广特征的才整段丢弃（纯推广段落）
    body = []
    for k, (r, p) in enumerate(lines[s:e]):
        if k == 0:
            r, p = MOTHER_TAG.sub("", r), MOTHER_TAG.sub("", p)
        r2, p2 = AD_INLINE.sub("", r).rstrip(), AD_INLINE.sub("", p).rstrip()
        if AD_LINE.search(p2):
            continue
        if r2 or p2:
            body.append((r2, p2))
    sol_i, seen_sub1 = None, False
    for i, (_, p) in enumerate(body):
        if i == 0:
            continue
        if SOL_START.match(p) or SUB_SOL_START.match(p) or (seen_sub1 and SUB_LINE.match(p)):
            sol_i = i  # 解答起点：显式标记，或“（1）解/证明”，或小问编号第二次从（1）开始
            break
        if SUB_LINE.match(p):
            seen_sub1 = True
    stem = body if sol_i is None else body[:sol_i]
    sol = [] if sol_i is None else body[sol_i:]
    stem_r = "\n".join(r for r, _ in stem)
    blanks = [b for b in BLANK_TOKEN.findall(stem_r)]
    stem_r = BLANK_TOKEN.sub(BLANK_FILL, stem_r)          # 题干：填空答案挖空
    sol_r = BLANK_TOKEN.sub(r"\1", "\n".join(r for r, _ in sol))  # 解答：保留答案文字
    return stem_r, sol_r, blanks


def worked_example_in_stem(stem, sol):
    """题干含阅读材料/作答任务时，首个“解：”可能是材料里的例解而非本题解答 → 不自动切分。"""
    return bool(TASK_CUE.search(sol)) or bool(TASK_CUE.search(stem) and re.search(r"(^|\n)\s*例", stem))


def strip_ads(s):
    return AD_INLINE.sub("", s or "")


# ============================================================================
def sha16(s):
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:16]


def locate_sources(names):
    found = {}
    for top in SOURCE_DIRS:
        for dp, dn, fn in os.walk(top):
            for f in fn:
                if f in names and f not in found:
                    found[f] = os.path.join(dp, f)
    return found


def fig_dir_for(source_file, topic_number):
    if source_file.startswith(MERGED_PREFIX):
        return "figures/mother_topics"
    return "figures/zksx/%s" % (topic_number or "xx")


def reextract(items, legacy, targets, mode="placeholder"):
    """回源保真重抽的核心流程（WP2 处理占位题，WP3 处理已可用题）。

    mode="placeholder"：方法总结/残片退役；错切题族合并后，其余小问以 requires_issue=placeholder_answer 退役。
    mode="usable"     ：不做“无解答即退役”；错切题族合并时以旧题干 SHA-256 作为退役前提。
    返回 dict(patches, manual, merges, renderers, src_sha, paths)。
    """
    target_ids = {x["id"] for x in targets}

    def precondition(y):
        if mode == "placeholder":
            return {"requires_issue": "placeholder_answer"}
        return {"requires_legacy_prompt_sha16": sha16(legacy[y["id"]].get("prompt"))}


    fams = defaultdict(list)
    for x in items:
        m = re.match(r"(.+)_sub\d+$", x["id"])
        if m:
            fams[m.group(1)].append(x)
    for v in fams.values():
        v.sort(key=lambda y: y["provenance"]["sub_index"] or 0)

    names = {x["provenance"]["source_file"] for x in targets if x["provenance"]["source_file"]}
    paths = locate_sources(names)
    renderers, blocks_by_file, src_sha = {}, {}, {}

    patches, manual = [], []
    merges = []
    done_fams = set()

    def reject(ids, reason, **ev):
        for i in ids:
            manual.append(dict({"id": i, "reason": reason}, **ev))

    for x in targets:
        src = x["provenance"]["source_file"]
        fam_key = re.sub(r"_sub\d+$", "", x["id"])
        is_sub = fam_key != x["id"]
        if is_sub and fam_key in done_fams:
            continue
        group = fams[fam_key] if is_sub else [x]
        ids = [y["id"] for y in group if y["id"] in target_ids]
        if is_sub:
            done_fams.add(fam_key)
        if not src or src not in paths:
            reject(ids, "source_not_found", source_file=src)
            continue
        if src not in renderers:
            rd = DocRenderer(paths[src], fig_dir_for(src, x["provenance"]["topic_number"]), None)
            renderers[src] = rd
            ls = rd.lines()
            blocks_by_file[src] = (ls, question_blocks(ls))
            with open(paths[src], "rb") as fh:
                src_sha[src] = hashlib.sha256(fh.read()).hexdigest()
        rd = renderers[src]
        ls, blocks = blocks_by_file[src]

        # 1) 定位原题：用（第一个小问的）旧题干去掉标签与水印后的汉字序列，前缀命中原题开头若干行
        head_item = group[0] if is_sub else x
        old_head = strip_ads(LABEL.sub("", legacy[head_item["id"]].get("prompt") or ""))
        key = cjk_key(old_head, 24)
        if len(key) < 8:
            reject(ids, "key_too_short", key=key)
            continue

        def block_key(s, e):
            return cjk_key("".join(MOTHER_TAG.sub("", AD_INLINE.sub("", p)) for _, p in ls[s:e]
                                   if not AD_LINE.search(AD_INLINE.sub("", p))), 40)
        # 旧题干公式丢失后汉字序列可能不足 24 字，按前缀比对
        hits = [(s, e) for s, e in blocks if block_key(s, e)[:len(key)] == key]
        if not hits:
            # 旧题干在源文件任何题号段落中都找不到开头：多为原切片器把解答片段/图注误切成了题
            in_body = any(key[:12] in cjk_key(p) for _, p in ls)
            reject(ids, "fragment_not_question" if in_body and not Q_START.match(old_head) else "not_found_in_source",
                   key=key)
            continue
        # 同一 docx 内重复出现的题：内容相同则任取其一，不同则转人工
        uniq = {}
        for s, e in hits:
            st, so, _b = parse_block(ls, s, e)
            uniq.setdefault(sha16(st + "\x00" + so), (s, e))
        if len(uniq) > 1:
            reject(ids, "ambiguous_in_source", key=key, candidates=len(uniq))
            continue
        s, e = next(iter(uniq.values()))
        stem, sol, blanks = parse_block(ls, s, e)
        ev = {"source_file": src, "paragraphs": [s, e], "key": key}
        if mode == "usable":
            ev["_full_solution"] = sol  # 供 WP3 内容一致性保护使用，写盘前移除
        if blanks:
            ev["blank_answers"] = blanks  # 题干填空中的答案，留给 WP4 作 answer_final 候选
        if not sol.strip():
            if mode == "placeholder" and (not ASK_CUE.search(IMG_MD.sub("", stem)) or METHOD_NOTE.search(stem)):
                # 没有设问、没有解答：方法总结/模型结论被误切成了题
                for i in ids:
                    merges.append({"id": i, "set_status": "retired", "reason": "not_question_note_or_fragment",
                                   "requires_issue": "placeholder_answer",
                                   "evidence": {"source_file": src, "paragraphs": [s, e],
                                                "stem_head": IMG_MD.sub("", stem)[:60]}})
            else:
                reject(ids, "no_solution_in_source", para=[s, e])
            continue
        if worked_example_in_stem(stem, sol):
            reject(ids, "worked_example_in_stem", **ev)
            continue

        if not is_sub:
            new_prompt = stem
            patches.append({"id": x["id"], "requires_legacy_prompt_sha16": sha16(legacy[x["id"]].get("prompt")),
                            "set": {"prompt": new_prompt, "solution": sol,
                                    "figures": sorted(set(re.findall(r"!\[题目配图\]\(([^)]+)\)", new_prompt)))},
                            "evidence": ev})
            continue

        # 2) 小问对齐
        n = len(group)
        smarks = find_marks(stem, n)
        all_marks = find_marks(stem)
        lead, subs = split_by_marks(stem, smarks) if len(smarks) == n else ("", [])
        sub_ok = len(all_marks) == n and all(
            len(cjk_key(strip_ads(legacy[y["id"]].get("prompt") or "")[
                (LABEL.search(strip_ads(legacy[y["id"]].get("prompt") or "")) or re.match("", "")).end():], 8)) < 4
            or cjk_key(strip_ads(legacy[y["id"]].get("prompt") or "")[
                (LABEL.search(strip_ads(legacy[y["id"]].get("prompt") or "")) or re.match("", "")).end():], 8)
            in cjk_key(t) for y, t in zip(group, subs))
        qmarks = find_marks(sol, n)
        if not sub_ok or len(qmarks) != n:
            # 原切片器的小问切分与原题不符（把“如图（1）”“②”“任务一”当成小问），或解答没有分问标记。
            # 只有整族都是占位条目时，才把原题完整合并回 sub1、其余小问退役；否则转人工。
            why = ("stem_marks_%d_vs_%d" % (len(all_marks), n)) if len(all_marks) != n else \
                  ("sub_text_mismatch" if not sub_ok else "solution_marks_%d_vs_%d" % (len(qmarks), n))
            if len(ids) == n:
                first_id = group[0]["id"]
                patches.append({"id": first_id,
                                "requires_legacy_prompt_sha16": sha16(legacy[first_id].get("prompt")),
                                "set": {"prompt": stem, "solution": sol,
                                        "figures": sorted(set(re.findall(r"!\[题目配图\]\(([^)]+)\)", stem)))},
                                "evidence": dict(ev, merged_family=[y["id"] for y in group], why=why,
                                                 sliced_as=n, source_sub_marks=len(all_marks))})
                for y in group[1:]:
                    merges.append(dict({"id": y["id"], "set_status": "retired",
                                   "reason": "missliced_merged_into_sub1",
                                   "evidence": {"merged_into": first_id, "source_file": src,
                                                "paragraphs": [s, e], "sliced_as": n, "why": why,
                                                "source_sub_marks": len(all_marks)}}, **precondition(y)))
            else:
                reject(ids, "missliced_family_partial", why=why, **ev)
            continue
        pre, sol_segs = split_by_marks(sol, qmarks)
        main_figs = re.findall(r"!\[题目配图\]\(([^)]+)\)", stem)
        if any(not seg.strip() for seg in sol_segs):
            reject(ids, "empty_solution_segment", **ev)
            continue
        pre = re.sub(r"^\s*(解[:：])\s*$", "", pre).strip()
        for k, (y, sub_txt, seg) in enumerate(zip(group, subs, sol_segs), start=1):
            if y["id"] not in ids:
                continue  # 同族中已是 usable 的小问不动
            old = legacy[y["id"]].get("prompt") or ""
            lm = LABEL.search(old)
            label = lm.group(0) if lm else "【第(%d)问】" % k
            new_prompt = "%s\n\n%s%s" % (lead, label, sub_txt)
            # 源文件常把主图放在全部小问之后，切分后只落在最后一问：导语写“如图”而本问无图时，附上原题第一张主图
            if "![题目配图]" not in new_prompt and "如图" in lead and main_figs:
                new_prompt = "%s\n%s\n\n%s%s" % (lead, "![题目配图](%s)" % main_figs[0], label, sub_txt)
            # 源文件写作“（2）解：…”“（1）证明：…”时不再重复加“解：”
            solution = ("（%d）%s" if re.match(r"\s*(解|证明)[:：]", seg) else "解：（%d）%s") % (k, seg)
            if pre and k == 1:
                solution = pre + "\n" + solution
            patches.append({"id": y["id"], "requires_legacy_prompt_sha16": sha16(old),
                            "set": {"prompt": new_prompt, "solution": solution,
                                    "figures": sorted(set(re.findall(r"!\[题目配图\]\(([^)]+)\)", new_prompt)))},
                            "evidence": dict(ev, sub_index=k, n_subs=n)})

    return {"patches": patches, "manual": manual, "merges": merges,
            "renderers": renderers, "src_sha": src_sha, "paths": paths}


def export_images(need, used):
    """导出补丁引用的图片；返回 (新增, 一致, 矢量修复)。"""
    # 3) 导出图片：只新增，不覆盖。唯一例外：既有文件与源 WMF/EMF 原始字节完全相同（矢量文件被
    #    误存为 .png，浏览器无法显示）→ 先备份原文件，再替换为栅格化 PNG。
    new_img = same_img = fixed_vec = 0
    # 除补丁引用的图片外，源文件中所有已存在于题库目录、但被误存为 .png 的矢量图也一并修复
    vec_all = {rel for rel, (_, _, ct) in used.items()
               if ct in ("image/x-wmf", "image/x-emf") and os.path.exists(os.path.join(DATA, *rel.split("/")))}
    for rel in sorted(need | vec_all):
        rid, blob, ct = used[rel]
        raw = blob
        dst = os.path.join(DATA, *rel.split("/"))
        if ct in ("image/x-wmf", "image/x-emf"):
            converted = None
            try:
                import wmf_converter
                conv = wmf_converter.convert_wmf_to_png(blob)
                converted = conv.get("png_bytes")
            except Exception:
                converted = None
            if converted:
                blob = converted
            else:
                from PIL import Image
                im = Image.open(io.BytesIO(blob))
                try:
                    im.load(dpi=192)
                except TypeError:
                    im.load()
                buf = io.BytesIO()
                im.save(buf, "PNG")
                blob = buf.getvalue()
        if os.path.exists(dst):
            with open(dst, "rb") as fh:
                cur = fh.read()
            if cur == blob:
                same_img += 1
                continue
            if ct in ("image/x-wmf", "image/x-emf") and cur == raw:
                os.makedirs(IMG_BACKUP_DIR, exist_ok=True)
                with open(os.path.join(IMG_BACKUP_DIR, rel.replace("/", "__")), "wb") as fh:
                    fh.write(raw)
                with open(dst, "wb") as fh:
                    fh.write(blob)
                fixed_vec += 1
                continue
            raise SystemExit("[图片冲突] %s 已存在且内容不同，拒绝覆盖" % dst)
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as fh:
            fh.write(blob)
        new_img += 1
    print("[图片] 新增 %d 张；已存在且一致 %d 张；矢量误存修复 %d 张（原文件已备份）" % (new_img, same_img, fixed_vec))
    return new_img, same_img, fixed_vec


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    ap.add_argument("--sample", type=int, default=30)
    args = ap.parse_args(argv)

    # 只看上游工作包生效后的状态（不含本脚本自身产出、不含 WP3 及之后的补丁/决策），
    # 否则下游（如 WP7 去重）退役的条目会反过来改变本脚本的目标集合
    import migrate_slices_v3 as mig
    own = {"data/slice_decisions/" + os.path.basename(MERGE_DECISION_PATH)}
    items, old_items = mig.build_state(exclude=own | {"data/slice_patches/" + os.path.basename(PATCH_PATH)},
                                       upto="wp2_reextract_from_source")
    legacy = {x["id"]: x for x in old_items}

    def retired_elsewhere(x):
        return any(d["set_status"] == "retired" and d["file"] not in own for d in x.get("decisions", []))
    targets = [x for x in items if legacy.get(x["id"], {}).get("content_quality") == "placeholder"
               and not retired_elsewhere(x)]
    target_ids = {x["id"] for x in targets}
    r = reextract(items, legacy, targets, mode="placeholder")
    patches, manual, merges = r["patches"], r["manual"], r["merges"]
    renderers, src_sha, paths = r["renderers"], r["src_sha"], r["paths"]
    names = {x["provenance"]["source_file"] for x in targets if x["provenance"]["source_file"]}

    # 自检：补丁中引用的所有图片都必须来自已渲染的源文件
    used = {}
    for rd in renderers.values():
        used.update(rd.used_images)
    need = {f for p in patches for f in re.findall(r"\]\((figures/[^)]+)\)", p["set"]["prompt"] + p["set"]["solution"])}
    missing_src = sorted(need - set(used))
    if missing_src:
        raise SystemExit("[自检失败] 补丁引用了未知图片：%s" % missing_src[:5])

    cnt = Counter(m["reason"] for m in manual)
    print("[WP2] 目标 %d 条；补丁 %d 条（其中整题合并 %d）；合并后退役 %d 条；转人工 %d 条 %s" % (
        len(targets), len(patches), sum(1 for p in patches if "merged_family" in p["evidence"]),
        len(merges), len(manual), dict(cnt)))
    print("[WP2] 源文件 %d/%d 已定位；补丁引用图片 %d 张" % (len(paths), len(names), len(need)))
    if not args.write:
        return {"patches": patches, "manual": manual, "merges": merges, "need": need, "used": used}

    export_images(need, used)

    out = {
        "wp": "WP2",
        "title": "回源重抽：题干保真渲染（OMML/上下标/行内图）+ 分问解答 + 配图",
        "generated_by": "scripts/wp2_reextract_from_source.py",
        "sources": {k: src_sha[k] for k in sorted(src_sha)},
        "summary": {"targets": len(targets), "patched": len(patches), "manual_review": len(manual),
                    "merged_retired": len(merges), "manual_by_reason": dict(cnt),
                    "images_referenced": len(need)},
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
    dec = {
        "wp": "WP2",
        "title": "错切题族合并（原题完整合并回 sub1 后其余小问退役）；方法总结误切为题的条目退役",
        "generated_by": "scripts/wp2_reextract_from_source.py",
        "summary": dict(Counter(m["reason"] for m in merges)),
        "decisions": merges,
    }
    tmp = MERGE_DECISION_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(dec, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, MERGE_DECISION_PATH)
    print("[写入] %s" % MERGE_DECISION_PATH)
    write_review(patches, legacy, args.sample)
    return 0


def write_review(patches, legacy, n):
    rnd = random.Random(20261120)
    sample = rnd.sample(patches, min(n, len(patches)))
    L = ["# WP2 人工抽检单（%d / %d 条，随机种子 20261120）" % (len(sample), len(patches)), "",
         "逐条核对：①题干与源 docx 一致、公式未丢；②解答对应的是**本小问**；③配图正确。"
         "在“结论”栏填 ✅ / ❌（❌ 请写原因）。全部 ✅ 才算 WP2 验收通过。", ""]
    for i, p in enumerate(sample, 1):
        ev = p["evidence"]
        L.append("## %d. `%s`" % (i, p["id"]))
        L.append("")
        L.append("- 源：%s，段落 %s%s" % (ev["source_file"], ev["paragraphs"],
                                        ("，第 %d/%d 问" % (ev["sub_index"], ev["n_subs"])) if "sub_index" in ev else ""))
        L.append("- 结论：")
        L.append("")
        L.append("**旧题干**")
        L.append("")
        L.append("> " + (legacy[p["id"]].get("prompt") or "").replace("\n", "\n> "))
        L.append("")
        L.append("**新题干**")
        L.append("")
        L.append("> " + p["set"]["prompt"].replace("\n", "\n> "))
        L.append("")
        L.append("**新解答**")
        L.append("")
        L.append("> " + p["set"]["solution"].replace("\n", "\n> "))
        L.append("")
    os.makedirs(os.path.dirname(REVIEW_PATH), exist_ok=True)
    with open(REVIEW_PATH, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("[写入] %s" % REVIEW_PATH)


if __name__ == "__main__":
    r = main()
    sys.exit(r if isinstance(r, int) else 0)
