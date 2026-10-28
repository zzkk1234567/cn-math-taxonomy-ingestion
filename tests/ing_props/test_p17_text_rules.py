"""Property 17：题干与图形的文本规则（ing_lib.check_prompt_phrases / figure_extra_problems / check_question_figures）。

*对任意*题干文本：包含禁用语（上题|前一题|第N题|本知识点|课标|是否要求|同上|该题|如图|见图|上图|下图|图中）
就被检出（R6.10，message 列出命中的词），不包含就不报；非 q1 题另查“不得以 同一/上题/该函数/这个函数/同上 开头”。
*对任意* SVG 字符串：缺 viewBox、缺 currentColor、不以 <svg 开头、含 href / src / url( / <image / <script /
foreignObject（大小写混写也算）、xmlns 不是双引号形式、出现 http(s):// 地址（xmlns 那一处除外），任一情形都被检出（R6.11）。

Validates: Requirements 6.10, 6.11
"""
import copy
import json
import os
import re
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
# 不在仓库内生成 .hypothesis/ 缓存目录
os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY",
                      os.path.join(tempfile.gettempdir(), "ing_hypothesis"))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, os.pardir, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402
import ing_nodes  # noqa: E402

QUESTIONS_JSON = os.path.join(HERE, os.pardir, os.pardir, "data", "questions.json")

# ==========================================================================
# 题干（R6.10）
# ==========================================================================

# 干净字母表：不含 上 下 图 题 课 同 该 如 见 本 第 是 前 这 等字，所以任意拼接都不可能凑出禁用语或禁用开头
CLEAN_ALPHABET = ("求解方程的根为实数三角形边长面积圆半径点坐标函数值最小大于等已知若则一二三四五六七八九十"
                  "ABCDEFOPQxyzabc0123456789=+-−×÷()（）[]，。？、 .:√π∠△⊙°²")
CLEAN = st.text(alphabet=CLEAN_ALPHABET, min_size=1, max_size=20).filter(lambda s: s.strip() != "")

WS = st.sampled_from(["", " ", "\u3000", "\t"])
ARABIC = st.integers(0, 999).map(str)
FULLWIDTH = st.integers(0, 999).map(lambda n: "".join(chr(0xFF10 + int(c)) for c in str(n)))
CHINESE = st.text(alphabet="一二三四五六七八九十百", min_size=1, max_size=3)


@st.composite
def nth_question_phrase(draw):
    """第N题：N 为阿拉伯 / 全角 / 中文数字，第、N、题之间可有空白。"""
    n = draw(st.one_of(ARABIC, FULLWIDTH, CHINESE))
    return "第" + draw(WS) + n + draw(WS) + "题"


FIXED_PHRASES = ["上题", "前一题", "本知识点", "课标", "是否要求", "同上", "该题", "如图", "见图", "上图", "下图", "图中"]
PHRASE = st.one_of(st.sampled_from(FIXED_PHRASES), nth_question_phrase())

# 看起来像、但不是禁用语 / 禁用开头的写法
NEAR_MISS = ["第3节", "第一章", "上面", "下面", "课程", "本题", "同样", "如下", "见解", "图形", "中点", "是否",
             "要求", "知识点", "前面的一题", "题目", "这是", "第 x 项"]

Q1_IDS = st.integers(0, 999).map(lambda n: "cnm_%03d_q1" % n)
NON_Q1_IDS = st.one_of(
    st.tuples(st.integers(0, 999), st.integers(2, 4)).map(lambda t: "cnm_%03d_q%d" % t),
    st.integers(10, 19).map(lambda n: "cnm_p023_q%d" % n),     # _q11 之类不以 _q1 结尾
    st.just("cnm_316_q1x"))
START_WORDS = ["同一", "上题", "该函数", "这个函数", "同上"]
START_WORDS_ALSO_FORBIDDEN = {"上题", "同上"}                   # 这两个同时命中禁用语正则


def make_q(qid, prompt):
    return {"id": qid, "topicId": "cnm_316", "type": "short", "prompt": prompt, "answer": "1"}


def forbidden_problems(probs):
    return [p for p in probs if "禁用语" in p.message]


def start_problems(probs):
    return [p for p in probs if "不得以" in p.message]


class TestP17Prompt(unittest.TestCase):

    def assert_problem_list(self, probs, qid):
        self.assertIsInstance(probs, list)
        for p in probs:
            self.assertIsInstance(p, ing_lib.Problem)
            self.assertEqual(p.code, "R6.10")
            self.assertEqual(p.where, qid)

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(qid=st.one_of(Q1_IDS, NON_Q1_IDS),
           phrases=st.lists(PHRASE, min_size=1, max_size=5),
           data=st.data())
    def test_injected_forbidden_phrases_detected(self, qid, phrases, data):
        """干净片段之间注入任意禁用语：返回恰一条 R6.10 禁用语 Problem，message 列出每个注入的词。"""
        # 每个禁用语两侧都有干净片段隔开，不会拼出新的词
        parts = [data.draw(CLEAN)]
        for ph in phrases:
            parts.append(ph)
            parts.append(data.draw(CLEAN))
        prompt = "".join(parts)
        q = make_q(qid, prompt)
        before = copy.deepcopy(q)
        probs = ing_lib.check_prompt_phrases(q)
        self.assertEqual(q, before)                                  # 不修改入参
        self.assert_problem_list(probs, qid)
        hit = forbidden_problems(probs)
        self.assertEqual(len(hit), 1, probs)
        for ph in phrases:
            self.assertIn(ph, hit[0].message)
        # 题干以干净片段开头，所以不会有“不得以…开头”
        self.assertEqual(start_problems(probs), [])

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(qid=st.one_of(Q1_IDS, NON_Q1_IDS),
           pieces=st.lists(CLEAN, min_size=0, max_size=6),
           near=st.lists(st.sampled_from(NEAR_MISS), max_size=6),
           data=st.data())
    def test_clean_prompt_has_no_problems(self, qid, pieces, near, data):
        """不含禁用语也不以禁用词开头的题干（含“看起来像”的近似写法）返回 []。"""
        items = list(pieces) + list(near)
        order = data.draw(st.permutations(items)) if items else []
        prompt = "，".join(order) or "求 x 的值。"                    # 用全角逗号隔开，避免拼出新词
        probs = ing_lib.check_prompt_phrases(make_q(qid, prompt))
        self.assertEqual(probs, [], prompt)

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(qid=NON_Q1_IDS, word=st.sampled_from(START_WORDS), lead=WS, tail=st.text(alphabet=CLEAN_ALPHABET, max_size=15))
    def test_non_q1_forbidden_start_reported(self, qid, word, lead, tail):
        """非 q1 题以 同一/上题/该函数/这个函数/同上 开头（前面可有空白）⇒ 恰报一条“不得以…开头”。"""
        probs = ing_lib.check_prompt_phrases(make_q(qid, lead + word + tail))
        self.assert_problem_list(probs, qid)
        sp = start_problems(probs)
        self.assertEqual(len(sp), 1, probs)
        self.assertIn("不得以“%s”开头" % word, sp[0].message)
        # 上题 / 同上 同时命中禁用语；其余开头词不命中
        self.assertEqual(len(forbidden_problems(probs)), 1 if word in START_WORDS_ALSO_FORBIDDEN else 0, probs)

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(qid=Q1_IDS, word=st.sampled_from(START_WORDS), lead=WS, tail=st.text(alphabet=CLEAN_ALPHABET, max_size=15))
    def test_q1_not_reported_for_start_word(self, qid, word, lead, tail):
        """q1 题不因开头词报；只有当开头词本身是禁用语（上题 / 同上）时才有禁用语问题。"""
        probs = ing_lib.check_prompt_phrases(make_q(qid, lead + word + tail))
        self.assertEqual(start_problems(probs), [])
        self.assertEqual(len(probs), 1 if word in START_WORDS_ALSO_FORBIDDEN else 0, probs)

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(qid=NON_Q1_IDS, word=st.sampled_from(START_WORDS), prefix=CLEAN, tail=st.text(alphabet=CLEAN_ALPHABET, max_size=15))
    def test_start_word_in_middle_not_a_start(self, qid, word, prefix, tail):
        """开头词出现在题干中间（前面有非空白字符）不算“开头”。"""
        probs = ing_lib.check_prompt_phrases(make_q(qid, prefix + "，" + word + tail))
        self.assertEqual(start_problems(probs), [])

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(bad=st.one_of(st.none(), st.integers(), st.floats(allow_nan=False), st.booleans(),
                         st.lists(st.sampled_from(FIXED_PHRASES), max_size=3),
                         st.dictionaries(st.text(max_size=3), st.text(max_size=3), max_size=2)),
           qid=st.one_of(Q1_IDS, NON_Q1_IDS), has_field=st.booleans())
    def test_missing_or_non_string_prompt(self, bad, qid, has_field):
        """prompt 缺失或不是字符串：不抛异常，返回 []（字段缺失由 validate 报告）。"""
        q = {"id": qid, "type": "short"}
        if has_field:
            q["prompt"] = bad
        before = copy.deepcopy(q)
        self.assertEqual(ing_lib.check_prompt_phrases(q), [])
        self.assertEqual(q, before)

    def test_examples(self):
        """具体例子：禁用语的写法、无 id 的题。"""
        probs = ing_lib.check_prompt_phrases(make_q("cnm_316_q1", "如图，求 x。"))
        self.assertEqual([(p.code, p.where) for p in probs], [("R6.10", "cnm_316_q1")])
        self.assertIn("如图", probs[0].message)
        probs = ing_lib.check_prompt_phrases(make_q("cnm_316_q2", "第１２题的结论与第三十题相同，同上"))
        self.assertEqual(len(probs), 1)                              # 只有禁用语；“第”不是开头词，“同上”在末尾
        self.assertEqual(len(forbidden_problems(probs)), 1)
        for w in ("第１２题", "第三十题", "同上"):
            self.assertIn(w, forbidden_problems(probs)[0].message)
        # 无 id：where 为 "?"，并按非 q1 题处理
        probs = ing_lib.check_prompt_phrases({"prompt": "同一个三角形中，求周长。"})
        self.assertEqual([(p.code, p.where) for p in probs], [("R6.10", "?")])
        self.assertIn("不得以“同一”开头", probs[0].message)
        # 禁用语常量
        self.assertEqual(ing_lib.FORBIDDEN_PROMPT_START, ("同一", "上题", "该函数", "这个函数", "同上"))

    def test_real_diagnostic_questions_are_self_contained(self):
        """ing_nodes.NODES 的 16 个 diagnostic_question 作为 q1 / 非 q1 题干都没有禁用语、也没有禁用开头。"""
        self.assertEqual(len(ing_nodes.NODES), 16)
        for i, node in enumerate(ing_nodes.NODES):
            text = node["diagnostic_question"]["question"]
            for suffix in ("q1", "q2"):
                qid = "cnm_%d_%s" % (316 + i, suffix)
                self.assertEqual(ing_lib.check_prompt_phrases(make_q(qid, text)), [], (qid, text))


# ==========================================================================
# figure（R6.11）
# ==========================================================================

XMLNS_DQ = 'xmlns="http://www.w3.org/2000/svg"'
LABELS = st.text(alphabet="ABDEFMNOPQXYxy0123456789", min_size=1, max_size=3)   # 不含 s r c，拼不出 src
COORD = st.integers(0, 400)


@st.composite
def svg_element(draw):
    kind = draw(st.sampled_from(["line", "circle", "path", "text", "rect"]))
    a, b, c, d = (draw(COORD) for _ in range(4))
    if kind == "line":
        return '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="currentColor" stroke-width="1.5"/>' % (a, b, c, d)
    if kind == "circle":
        return '<circle cx="%d" cy="%d" r="%d" fill="none" stroke="currentColor"/>' % (a, b, c % 80 + 1)
    if kind == "path":
        return '<path d="M%d,%d L%d,%d" fill="none" stroke="currentColor"/>' % (a, b, c, d)
    if kind == "rect":
        return '<rect x="%d" y="%d" width="%d" height="%d" fill="currentColor" fill-opacity="0.1"/>' % (a, b, c, d)
    return '<text x="%d" y="%d" fill="currentColor" font-size="12">%s</text>' % (a, b, draw(LABELS))


@st.composite
def compliant_svgs(draw):
    """合规 SVG：以 <svg 开头（前面可有空白）、双引号 xmlns、viewBox、至少一处 currentColor，无任何禁用子串。"""
    w, h = draw(st.integers(20, 400)), draw(st.integers(20, 400))
    first = '<line x1="0" y1="0" x2="%d" y2="%d" stroke="currentColor"/>' % (w, h)
    body = [first] + draw(st.lists(svg_element(), max_size=6))
    sep = draw(st.sampled_from(["", "\n", " "]))
    lead, trail = draw(WS), draw(st.sampled_from(["", "\n", " "]))
    return '%s<svg %s viewBox="0 0 %d %d">%s%s</svg>%s' % (lead, XMLNS_DQ, w, h, sep.join(body), sep, trail)


def mix_case(draw, token):
    """随机大小写混写（至少改变一个字母，除非 token 没有字母）。"""
    flips = draw(st.lists(st.booleans(), min_size=len(token), max_size=len(token)))
    out = "".join(ch.upper() if f else ch.lower() for ch, f in zip(token, flips))
    return out


BAD_TOKENS = ["href", "src", "url(", "<image", "<script", "foreignobject"]
# 违规种类 → 在 message 里应当出现的标记
KIND_MARK = {
    "no_viewbox": "viewBox",
    "no_currentcolor": "currentColor",
    "bad_prefix": "<svg 开头",
    "http": "http(s)://",
    "href": "'href'", "src": "'src'", "url(": "'url('", "<image": "'<image'",
    "<script": "'<script'", "foreignobject": "'foreignobject'",
}
KINDS = list(KIND_MARK)


def inject(draw, svg, kinds):
    """按 kinds 往合规 svg 里各注入一种违规（彼此独立，每种恰好引出一条说明）。"""
    inserts = []
    for k in kinds:
        if k in ("href", "src"):
            inserts.append('<g %s="1"/>' % mix_case(draw, k))
        elif k == "url(":
            inserts.append('<g fill="%s#a)"/>' % mix_case(draw, "url("))
        elif k == "<image":
            inserts.append("%s/>" % mix_case(draw, "<image"))
        elif k == "<script":
            inserts.append("%s></script>" % mix_case(draw, "<script"))     # 结尾的 </script 不含 "<script"
        elif k == "foreignobject":
            inserts.append("%s/>" % mix_case(draw, "<foreignobject"))
        elif k == "http":
            inserts.append('<text x="1" y="2">%s://e.cn/a</text>' % draw(st.sampled_from(["http", "https", "HTTP", "Https"])))
    if inserts:
        i = svg.rfind("</svg>")
        svg = svg[:i] + "".join(inserts) + svg[i:]
    if "no_viewbox" in kinds:
        svg = re.sub(r' viewBox="[^"]*"', "", svg, count=1)
    if "no_currentcolor" in kinds:
        svg = svg.replace("currentColor", "black")
    if "bad_prefix" in kinds:
        svg = draw(st.sampled_from(["<!-- c -->", "<?xml version=\"1.0\"?>", "x", "<div>"])) + svg.lstrip()
    return svg


@st.composite
def violating_svgs(draw):
    kinds = draw(st.lists(st.sampled_from(KINDS), min_size=1, max_size=4, unique=True))
    return inject(draw, draw(compliant_svgs()), kinds), kinds


# ---- 独立的参考实现（按需求文字写，不调用 ing_lib）------------------------------------

def message_key(msg):
    """把 figure_extra_problems 的一条说明归到一个违规种类；认不出来则 AssertionError。"""
    if "必须以 <svg 开头" in msg:
        return "bad_prefix"
    if "缺少 viewBox" in msg:
        return "no_viewbox"
    if "必须使用 currentColor" in msg:
        return "no_currentcolor"
    for t in BAD_TOKENS:
        if "不允许的 %r" % t in msg:
            return t
    if "xmlns 必须是双引号形式" in msg:
        return "xmlns"
    if "http(s)://" in msg:
        return "http"
    raise AssertionError("认不出的说明：%r" % msg)


def ref_keys(svg):
    """参考：svg 应当触发的违规种类（排序列表）。非字符串或全空白不报。"""
    if not isinstance(svg, str) or not svg.strip():
        return []
    keys = []
    if not svg.lstrip().startswith("<svg"):
        keys.append("bad_prefix")
    if "viewBox" not in svg:
        keys.append("no_viewbox")
    if "currentColor" not in svg:
        keys.append("no_currentcolor")
    low = svg.lower()
    keys += [t for t in BAD_TOKENS if t in low]
    if "xmlns" in svg and XMLNS_DQ not in svg:
        keys.append("xmlns")
    if re.search(r"https?://", svg.replace(XMLNS_DQ, ""), re.I):
        keys.append("http")
    return sorted(keys)


def actual_keys(msgs):
    return sorted(message_key(m) for m in msgs)


class TestP17Figure(unittest.TestCase):

    def test_constants(self):
        self.assertEqual(ing_lib.FIGURE_XMLNS, XMLNS_DQ)
        self.assertEqual(tuple(ing_lib.FIGURE_BAD_SUBSTRINGS), tuple(BAD_TOKENS))

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(svg=compliant_svgs())
    def test_compliant_svg_has_no_problems(self, svg):
        """合规 SVG（xmlns 双引号、viewBox、currentColor、随机 line/circle/path/text/rect）返回 []。"""
        res = ing_lib.figure_extra_problems(svg)
        self.assertIsInstance(res, list)
        self.assertEqual(res, [], svg)

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(data=st.data(), kind=st.sampled_from(KINDS))
    def test_single_violation_reported(self, data, kind):
        """合规 SVG 中注入单一违规（大小写混写也算）：恰报一条，message 指出该问题。"""
        svg = inject(data.draw, data.draw(compliant_svgs()), [kind])
        res = ing_lib.figure_extra_problems(svg)
        self.assertEqual(len(res), 1, (kind, svg, res))
        self.assertIsInstance(res[0], str)
        self.assertIn(KIND_MARK[kind], res[0])

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(v=violating_svgs())
    def test_multiple_violations_all_reported(self, v):
        """同时注入多种违规：一次全部报出，每种一条。"""
        svg, kinds = v
        res = ing_lib.figure_extra_problems(svg)
        self.assertEqual(len(res), len(kinds), (kinds, res))
        for k in kinds:
            self.assertEqual(sum(1 for m in res if KIND_MARK[k] in m), 1, (k, res))
        self.assertEqual(actual_keys(res), sorted(kinds))

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(svg=compliant_svgs())
    def test_single_quoted_xmlns_reported(self, svg):
        """xmlns 改成单引号形式：报“xmlns 必须是双引号形式”；去不掉的 http:// 地址同时被报（只剩这两条）。"""
        bad = svg.replace(XMLNS_DQ, "xmlns='http://www.w3.org/2000/svg'")
        res = ing_lib.figure_extra_problems(bad)
        self.assertEqual(actual_keys(res), ["http", "xmlns"], res)
        self.assertTrue(any("xmlns" in m and "双引号" in m for m in res))

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(parts=st.lists(st.sampled_from([
        XMLNS_DQ, "xmlns='http://www.w3.org/2000/svg'", "xmlns:xlink=\"a\"", 'viewBox="0 0 1 1"', "currentColor", "CURRENTCOLOR",
        "<svg ", "  <svg ", "<SVG ", "</svg>", "href", "HREF", "xlink:Href", "src", "SRC", "url(#a)", "URL(", "<image", "<IMAGE",
        "<script", "<Script", "foreignObject", "FOREIGNOBJECT", "http://a.b", "HTTPS://a.b", "ftp://a", "https:/", "x", " ", "\n",
        "<line/>"]), max_size=10))
    def test_matches_reference_on_arbitrary_fragments(self, parts):
        """任意拼接的片段：触发的违规种类与按需求文字写的参考实现一致（含大小写、空白、xmlns 变体）。"""
        svg = "".join(parts)
        res = ing_lib.figure_extra_problems(svg)
        self.assertIsInstance(res, list)
        self.assertEqual(actual_keys(res), ref_keys(svg), svg)

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(v=st.one_of(st.none(), st.integers(), st.floats(allow_nan=False), st.booleans(),
                       st.lists(st.sampled_from(["<script", "href"]), max_size=3),
                       st.dictionaries(st.text(max_size=3), st.text(max_size=3), max_size=2),
                       st.text(alphabet=" \t\r\n\u3000", max_size=6)))
    def test_non_string_or_blank_returns_empty(self, v):
        """非字符串或全空白：不抛异常，返回 []（validate 已报“图是空的”）。"""
        self.assertEqual(ing_lib.figure_extra_problems(v), [])

    def test_examples(self):
        ok = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><path d="M0,0L9,9" stroke="currentColor"/></svg>'
        self.assertEqual(ing_lib.figure_extra_problems(ok), [])
        self.assertEqual(ing_lib.figure_extra_problems(""), [])
        res = ing_lib.figure_extra_problems(ok.replace("<svg", "<svg onload='x'", 1).replace("</svg>", "<IMAGE/></svg>"))
        self.assertEqual(actual_keys(res), ["<image"])
        # 没有 xmlns 属性时 xmlns 不单独报（只有出现了 xmlns 却不是双引号形式才报）
        no_ns = ok.replace(" " + XMLNS_DQ, "")
        self.assertEqual(ing_lib.figure_extra_problems(no_ns), [])


# ==========================================================================
# check_question_figures
# ==========================================================================

def ref_question_figure_problems(q):
    """参考：用 figure_extra_problems 逐个图拼出期望的 Problem 列表（题干 figure 在前，选项按顺序）。"""
    qid = q["id"] if isinstance(q.get("id"), str) and q["id"].strip() else "?"
    out = []
    if "figure" in q:
        out += [ing_lib.Problem("R6.11", qid, "B11 " + m) for m in ing_lib.figure_extra_problems(q["figure"])]
    if isinstance(q.get("choices"), list):
        for c in q["choices"]:
            if isinstance(c, dict) and "figure" in c:
                out += [ing_lib.Problem("R6.11", "%s 选项 %s" % (qid, c.get("key")), "B11 " + m)
                        for m in ing_lib.figure_extra_problems(c["figure"])]
    return out


@st.composite
def question_with_figures(draw):
    fig = st.one_of(compliant_svgs(), violating_svgs().map(lambda t: t[0]),
                    st.sampled_from([None, "", "  ", 5, []]))
    q = {"type": "choice", "prompt": "求值", "answer": "A"}
    qid = draw(st.sampled_from(["cnm_316_q1", "cnm_p023_q3", "cnm_h106_q12", None, ""]))
    if qid is not None:
        q["id"] = qid
    if draw(st.booleans()):
        q["figure"] = draw(fig)
    shape = draw(st.sampled_from(["absent", "not_list", "list", "list"]))
    if shape == "not_list":
        q["choices"] = draw(st.sampled_from(["A", None, {"key": "A"}, 3]))
    elif shape == "list":
        items = []
        for _ in range(draw(st.integers(0, 4))):
            if draw(st.integers(0, 9)) == 0:
                items.append(draw(st.sampled_from(["A. x", None, 7])))     # 非 dict 的选项被忽略
                continue
            c = {"text": "x"}
            if draw(st.booleans()):
                c["key"] = draw(st.sampled_from(["A", "B", "C", "D"]))
            if draw(st.booleans()):
                c["figure"] = draw(fig)
            items.append(c)
        q["choices"] = items
    return q


class TestP17QuestionFigures(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(q=question_with_figures())
    def test_stem_and_choice_figures_checked_separately(self, q):
        """题干 figure 与每个选项的 figure 分别检查；选项的 where 形如 “<qid> 选项 <key>”；返回 list[Problem]，不改入参。"""
        before = copy.deepcopy(q)
        res = ing_lib.check_question_figures(q)
        self.assertEqual(q, before)
        self.assertIsInstance(res, list)
        for p in res:
            self.assertIsInstance(p, ing_lib.Problem)
            self.assertEqual(p.code, "R6.11")
            self.assertTrue(p.message.startswith("B11 "), p.message)
        self.assertEqual(res, ref_question_figure_problems(q))
        qid = q["id"] if q.get("id") else "?"
        for p in res:
            self.assertTrue(p.where == qid or re.fullmatch(re.escape(qid) + r" 选项 (A|B|C|D|None)", p.where), p.where)

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(stem=compliant_svgs(), choice=compliant_svgs(), kind=st.sampled_from(KINDS), data=st.data(),
           key=st.sampled_from(["A", "B", "C", "D"]), where_bad=st.sampled_from(["stem", "choice"]))
    def test_violation_is_attributed_to_the_right_figure(self, stem, choice, kind, data, key, where_bad):
        """只让题干图（或某个选项图）违规：问题的 where 指向它，另一处不受影响。"""
        bad_stem = inject(data.draw, stem, [kind]) if where_bad == "stem" else stem
        bad_choice = inject(data.draw, choice, [kind]) if where_bad == "choice" else choice
        other = "A" if key != "A" else "B"
        q = {"id": "cnm_316_q1", "figure": bad_stem,
             "choices": [{"key": other, "text": "x", "figure": stem},       # stem 是合规的原图
                         {"key": key, "text": "y", "figure": bad_choice}]}
        res = ing_lib.check_question_figures(q)
        if where_bad == "stem":
            self.assertEqual([p.where for p in res], ["cnm_316_q1"])
        else:
            self.assertEqual([p.where for p in res], ["cnm_316_q1 选项 %s" % key])
        self.assertEqual(len(res), 1)
        self.assertIn(KIND_MARK[kind], res[0].message)

    # Feature: draft-nodes-ingestion, Property 17: 题干与图形的文本规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(n=st.integers(0, 4), qid=st.one_of(Q1_IDS, NON_Q1_IDS))
    def test_no_figure_field_returns_empty(self, n, qid):
        """q 与选项都没有 figure 字段：返回 []（即使题干文字里有 href 之类也不管）。"""
        q = {"id": qid, "prompt": "href src <script", "choices": [{"key": "ABCD"[i], "text": "<image"} for i in range(n)]}
        self.assertEqual(ing_lib.check_question_figures(q), [])
        self.assertEqual(ing_lib.check_question_figures({}), [])


# ==========================================================================
# 真实数据示例（data/questions.json 里已有带 figure 的题）
# ==========================================================================

class TestP17RealFigures(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with open(QUESTIONS_JSON, encoding="utf-8") as f:
            data = json.load(f)
        qs = data if isinstance(data, list) else data.get("questions", [])
        cls.with_fig = [q for q in qs if "figure" in q or any(
            isinstance(c, dict) and "figure" in c for c in (q.get("choices") or []))]
        cls.with_choice_fig = [q for q in cls.with_fig if any(
            isinstance(c, dict) and "figure" in c for c in (q.get("choices") or []))]

    def test_existing_figures(self):
        """既有题的图：满足本批全部要求的返回 []；

        本批比既有题更严的地方：整串不得含 url(（既有题里有 79 张图用了 marker / 渐变引用，如 fill="url(#a)"）、
        xmlns 只认双引号形式、必须含 currentColor。凡是不满足的，按“该条件下应当报告”断言，不是一概要求通过。
        """
        self.assertGreaterEqual(len(self.with_fig), 20)
        self.assertGreaterEqual(len(self.with_choice_fig), 1)          # 含 choices 带 figure 的题
        n_figs = n_pass = n_urlfn = 0
        for q in self.with_fig:
            before = copy.deepcopy(q)
            figs = [q["figure"]] if "figure" in q else []
            figs += [c["figure"] for c in q.get("choices") or [] if isinstance(c, dict) and "figure" in c]
            for f in figs:
                n_figs += 1
                res = ing_lib.figure_extra_problems(f)
                expect = ref_keys(f)
                self.assertEqual(actual_keys(res), expect, (q["id"], res))
                if "xmlns" in f and XMLNS_DQ in f and "currentColor" in f and "url(" not in f.lower() and expect == []:
                    self.assertEqual(res, [], q["id"])
                    n_pass += 1
                if "url(" in f.lower():
                    n_urlfn += 1
                    self.assertTrue(any("不允许的 'url('" in m for m in res), q["id"])    # 更严的要求：应当报告
                if "currentColor" not in f:
                    self.assertTrue(any("currentColor" in m for m in res), q["id"])
                if "xmlns='" in f:
                    self.assertTrue(any("双引号" in m for m in res), q["id"])
            # check_question_figures 与逐图结果一致、不改入参
            probs = ing_lib.check_question_figures(q)
            self.assertEqual(q, before)
            self.assertEqual(probs, ref_question_figure_problems(q))
        self.assertGreater(n_pass, 0)                                    # 确有合规的既有图
        self.assertGreaterEqual(n_figs, 20)
        for q in self.with_choice_fig:                                   # 选项图的 where 形如 “<qid> 选项 <key>”
            for p in ing_lib.check_question_figures(q):
                self.assertTrue(p.where == q["id"] or p.where.startswith(q["id"] + " 选项 "), p.where)


if __name__ == "__main__":
    unittest.main()
