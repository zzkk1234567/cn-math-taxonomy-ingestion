"""Property 16：q1 与 diagnostic_question 的对应。

*对任意*（原题文字、草稿答案、q1 题干、answer、accept、选项、fixed_from_source）组合：
题干以原题文字开头是通过的必要条件（B2 / R6.2）；题干比原题文字长则 fixed_from_source 必须非空（B3 / R6.3）；
当草稿答案不是单个数时，q1 必须是 choice、多值 numeric 或带非空 accept 的 short（B4 / R6.4，
ing_lib 约定 C1 另接受带 accept 的单值 numeric）；
same_result 成立当且仅当草稿答案规范化后等于 answer 或某个 accept（numeric），或等于正确选项的文字（choice）。

测试对象：scripts/ing_lib.py 第三部分的 same_result / numeric_form / answers_match / is_single_number /
correct_choice_text，以及 batch_rules 中 B2 / B3 / B4 对 q1 的检查。
batch_rules 一律用单节点小批次（node_count=1、total_questions=4，其余批次常量传 None），
并只看消息以 "B2 " / "B3 " / "B4 " 开头的问题（其余规则的问题与本属性无关）。

Validates: Requirements 6.2, 6.3, 6.4
"""
import os
import random
import re
import sys
import tempfile
import unittest
from fractions import Fraction

sys.dont_write_bytecode = True
# 不在仓库内生成 .hypothesis/ 缓存目录
os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY",
                      os.path.join(tempfile.gettempdir(), "ing_hypothesis"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                os.pardir, os.pardir, "scripts"))

from hypothesis import assume, given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402
import ing_nodes  # noqa: E402

UNITS = ["°", "度", "cm", "m", "GB", "元", "秒", "kg", "s", "g", "厘米", "米", "平方厘米", "cm²", "m²"]
SEPS = [",", "，", "或", "和", "、", "或者", ";", "；"]
UNORDERED_SEPS = ("或", "和", "、")        # same_result 里这三种连接符意味着“不计顺序”


# ---- 生成器 ------------------------------------------------------------------------------

@st.composite
def number_text(draw):
    """(文本, Fraction)：整数、小数、分数 a/b，可带负号。文本满足 validate 的 NUM_RE。"""
    kind = draw(st.sampled_from(["int", "dec", "frac"]))
    if kind == "int":
        txt = str(draw(st.integers(0, 200)))
    elif kind == "dec":
        txt = "%d.%s" % (draw(st.integers(0, 50)), draw(st.text("0123456789", min_size=1, max_size=2)))
    else:
        txt = "%d/%d" % (draw(st.integers(0, 30)), draw(st.integers(1, 12)))
    if draw(st.booleans()):
        txt = "-" + txt
    return txt, Fraction(txt)


@st.composite
def decorate(draw, s):
    """对任意文本加“书写差异”：随机空白（含全角空格、制表符）、半角 ASCII 换全角、减号换成 − / –。"""
    s = s.replace("-", draw(st.sampled_from(["-", "-", "−", "–"])))
    mode = draw(st.sampled_from(["none", "all", "some"]))
    flags = draw(st.lists(st.booleans(), min_size=len(s), max_size=len(s))) if mode == "some" else []
    out = []
    for i, ch in enumerate(s):
        fw = mode == "all" or (mode == "some" and flags[i])
        if fw and 0x21 <= ord(ch) <= 0x7e:
            ch = chr(ord(ch) + 0xFEE0)
        out.append(ch)
    ws = draw(st.lists(st.sampled_from(["", "", "", " ", "　", "\t"]),
                       min_size=len(out) + 1, max_size=len(out) + 1))
    return "".join(w + c for w, c in zip(ws, out)) + ws[-1]


@st.composite
def rendered_values(draw, vals, with_units=True, allow_parens=True):
    """vals=[(文本, Fraction), …] -> (带书写差异的答案文字, 是否用了“或/和/、”连接)。"""
    parts = []
    for txt, _ in vals:
        unit = draw(st.sampled_from(UNITS)) if with_units and draw(st.booleans()) else ""
        parts.append(txt + unit)
    seps = [draw(st.sampled_from(SEPS)) for _ in parts[1:]]
    raw = parts[0]
    for sep, p in zip(seps, parts[1:]):
        raw += sep + p
    if allow_parens and draw(st.booleans()):
        raw = draw(st.sampled_from([("(", ")"), ("（", "）")]))[0] + raw
        raw += ")" if raw[0] == "(" else "）"
    flag = any(s in UNORDERED_SEPS or s == "或者" for s in seps)
    return draw(decorate(raw)), flag


def canonical(vals):
    """题库里 numeric answer 的写法：全角逗号分隔。"""
    return "，".join(t for t, _ in vals)


def tuple_of(vals):
    return tuple(v for _, v in vals)


def oracle(dq_vals, dq_unordered_sep, cand_vals, q_unordered):
    """参考判定：数值元组相同；unordered（题目标记或 dq 用了“或/和/、”）时忽略顺序。"""
    a, b = tuple_of(dq_vals), tuple_of(cand_vals)
    if len(a) != len(b):
        return False
    if q_unordered or dq_unordered_sep:
        return sorted(a) == sorted(b)
    return a == b


value_lists = st.lists(number_text(), min_size=1, max_size=3)


def q_choice(texts, correct_index, **extra):
    keys = "ABCD"
    q = {"type": "choice",
         "choices": [{"key": keys[i], "text": t} for i, t in enumerate(texts)],
         "answer": keys[correct_index]}
    q.update(extra)
    return q


# ---- same_result：numeric / short -----------------------------------------------------------

class TestSameResultNumeric(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(ans=value_lists, extra=st.lists(value_lists, max_size=2), data=st.data(),
           typ=st.sampled_from(["numeric", "short"]), q_unordered=st.booleans())
    def test_numeric_matches_oracle(self, ans, extra, data, typ, q_unordered):
        """dq 与 answer / accept 中任一项表示同一数值元组（unordered 时不计顺序）时 True，否则 False。"""
        mode = data.draw(st.sampled_from(["same", "perm", "other"]))
        if mode == "same":
            dq_vals = list(ans)
        elif mode == "perm":
            dq_vals = data.draw(st.permutations(ans))
        else:
            dq_vals = data.draw(value_lists)
        dq_text, dq_flag = data.draw(rendered_values(dq_vals))
        accept = [data.draw(rendered_values(e))[0] for e in extra]
        q = {"type": typ, "answer": canonical(ans)}
        if accept or data.draw(st.booleans()):
            q["accept"] = accept
        if q_unordered or data.draw(st.booleans()):
            q["unordered"] = q_unordered
        cands = [ans] + extra
        expected = any(oracle(dq_vals, dq_flag, c, q_unordered) for c in cands)
        self.assertEqual(ing_lib.same_result(q, dq_text), expected, (q, dq_text))

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(vals=value_lists, data=st.data())
    def test_same_value_with_formatting_noise_is_true(self, vals, data):
        """同一数值元组的任意书写差异（单位、括号、空白、全角、连接符）返回 True；
        多值时顺序不同：只在 unordered 或用了“或/和/、”连接时 True，否则（顺序确实不同）False。"""
        perm = data.draw(st.permutations(vals))
        dq_text, flag = data.draw(rendered_values(perm))
        q = {"type": "numeric", "answer": canonical(vals)}
        straight = ing_lib.same_result(q, data.draw(rendered_values(vals))[0])
        self.assertTrue(straight)
        got = ing_lib.same_result(q, dq_text)
        self.assertEqual(got, flag or tuple_of(perm) == tuple_of(vals))
        q["unordered"] = True
        self.assertTrue(ing_lib.same_result(q, dq_text))

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(vals=st.lists(number_text(), min_size=1, max_size=3), delta=st.integers(1, 5), data=st.data())
    def test_different_value_is_false(self, vals, delta, data):
        """把任意一个数改成另一个数，返回 False（无论 unordered）。"""
        i = data.draw(st.integers(0, len(vals) - 1))
        changed = list(vals)
        new = vals[i][1] + delta
        changed[i] = (str(new) if new.denominator == 1 else "%d/%d" % (new.numerator, new.denominator), new)
        assume(sorted(tuple_of(changed)) != sorted(tuple_of(vals)))     # 无序比较下也确实不同
        dq_text, _ = data.draw(rendered_values(changed))
        for unordered in (False, True):
            q = {"type": "numeric", "answer": canonical(vals), "unordered": unordered}
            self.assertFalse(ing_lib.same_result(q, dq_text), (q, dq_text))
        q["accept"] = []
        self.assertFalse(ing_lib.same_result(q, dq_text))

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(n=st.integers(0, 99), data=st.data())
    def test_text_accept_matches_after_normalisation(self, n, data):
        """accept 里的非数值文字（"超过 14 GB"）：NFKC、去空白后相同才算同一结果；数不同则 False。"""
        txt = "超过 %d GB" % n
        q = {"type": "numeric", "answer": str(n), "accept": [txt]}
        self.assertTrue(ing_lib.same_result(q, data.draw(decorate(txt))))
        self.assertTrue(ing_lib.same_result(q, data.draw(rendered_values([(str(n), Fraction(n))]))[0]))
        other = "超过 %d GB" % (n + 1)
        self.assertFalse(ing_lib.same_result(q, data.draw(decorate(other))))

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(vals=st.lists(number_text(), min_size=2, max_size=3, unique_by=lambda t: t[1]), data=st.data())
    def test_ordered_multivalue_requires_order_unless_marked(self, vals, data):
        """多值且互不相同：逗号连接的 dq 顺序不同 -> False；题目 unordered 为 true 或 dq 用“或/和/、”连接 -> True。"""
        perm = data.draw(st.permutations(vals))
        assume(tuple_of(perm) != tuple_of(vals))
        q = {"type": "numeric", "answer": canonical(vals)}
        comma = data.draw(st.sampled_from([",", "，"])).join(t for t, _ in perm)
        self.assertFalse(ing_lib.same_result(q, comma))
        self.assertTrue(ing_lib.same_result(dict(q, unordered=True), comma))
        word = data.draw(st.sampled_from(UNORDERED_SEPS)).join(t for t, _ in perm)
        self.assertTrue(ing_lib.same_result(q, word))


# ---- same_result：choice ----------------------------------------------------------------------

@st.composite
def choice_world(draw):
    """(选项文字列表, 正确下标, 下标 -> 数值或 None)：数值型选项（Fraction 互不相同）或文字型选项（互不相同）。"""
    n = draw(st.integers(3, 4))
    if draw(st.booleans()):
        ints = draw(st.lists(st.integers(-20, 60), min_size=n, max_size=n, unique=True))
        texts = [str(v) for v in ints]
    else:
        ids = draw(st.lists(st.integers(0, 30), min_size=n, max_size=n, unique=True))
        texts = ["以 AB 为直径，半径 %d" % v for v in ids]
    return texts, draw(st.integers(0, n - 1))


class TestSameResultChoice(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=choice_world(), data=st.data())
    def test_choice_matches_correct_option_only(self, w, data):
        """dq 等于正确选项的文字（任意书写差异）-> True；等于任何一个错误选项 -> False；accept 对 choice 无效。"""
        texts, right = w
        q = q_choice(texts, right)
        self.assertEqual(ing_lib.correct_choice_text(q), texts[right])
        numeric_options = all(re.fullmatch(r"-?\d+", t) for t in texts)

        def noisy(t):
            if numeric_options:
                vals = [(t, Fraction(t))]
                return data.draw(rendered_values(vals))[0]
            return data.draw(decorate(t))

        self.assertTrue(ing_lib.same_result(q, noisy(texts[right])))
        for i, t in enumerate(texts):
            if i != right:
                self.assertFalse(ing_lib.same_result(q, noisy(t)), (q, t))
                q_acc = dict(q, accept=[t])          # choice 不看 accept
                self.assertFalse(ing_lib.same_result(q_acc, t))

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=choice_world(), bad_key=st.sampled_from(["E", "", None, "a", 1]))
    def test_choice_with_broken_structure_is_false(self, w, bad_key):
        """answer 不是任何选项的 key、choices 缺失 / 不是列表 / 选项不是对象：False，不抛异常。"""
        texts, right = w
        q = q_choice(texts, right)
        q["answer"] = bad_key
        self.assertIsNone(ing_lib.correct_choice_text(q))
        self.assertFalse(ing_lib.same_result(q, texts[right]))
        for broken in (None, "ABC", 5, [None, 3, "x"], {"A": "x"}):
            self.assertFalse(ing_lib.same_result({"type": "choice", "answer": "A", "choices": broken}, texts[right]))
        self.assertFalse(ing_lib.same_result({"type": "choice", "answer": "A"}, texts[right]))


# ---- same_result：退化输入 -----------------------------------------------------------------------

class TestSameResultDegenerate(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(bad_q=st.one_of(st.none(), st.integers(), st.text(max_size=5), st.lists(st.integers(), max_size=3),
                           st.just(()), st.floats(allow_nan=False)),
           dq=st.one_of(st.none(), st.text(max_size=8), st.integers()))
    def test_non_dict_question_is_false(self, bad_q, dq):
        self.assertIs(ing_lib.same_result(bad_q, dq), False)

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(vals=value_lists, dq=st.one_of(st.none(), st.just(""), st.text(" \t\n　", max_size=4),
                                          st.integers(), st.lists(st.integers(), max_size=2)),
           typ=st.sampled_from(["numeric", "short", "choice"]))
    def test_missing_or_empty_dq_answer_is_false(self, vals, dq, typ):
        q = q_choice(["1", "2", "3"], 0) if typ == "choice" else {"type": typ, "answer": canonical(vals)}
        self.assertIs(ing_lib.same_result(q, dq), False)

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(vals=value_lists, typ=st.one_of(st.none(), st.integers(), st.sampled_from(
        ["judge", "fill", "proof", "NUMERIC", "", "multi"])), data=st.data())
    def test_other_types_are_false(self, vals, typ, data):
        """题型不是 numeric / short / choice（含缺失）：即使答案一致也返回 False。"""
        q = {"answer": canonical(vals), "accept": [canonical(vals)]}
        if typ is not None:
            q["type"] = typ
        self.assertIs(ing_lib.same_result(q, canonical(vals)), False)

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(vals=value_lists, junk=st.lists(st.one_of(st.none(), st.integers(), st.just(""), st.lists(st.integers(), max_size=1)),
                                           max_size=3),
           typ=st.sampled_from(["numeric", "short"]), accept_shape=st.sampled_from(["list", "str", "none", "dict"]))
    def test_garbage_answer_and_accept_do_not_raise(self, vals, junk, typ, accept_shape):
        """answer 缺失 / 不是字符串，accept 不是列表或含非字符串元素：不抛异常，结果为 False（dq 无法匹配时）。"""
        dq = canonical(vals)
        accept = {"list": junk, "str": "abc", "none": None, "dict": {"a": 1}}[accept_shape]
        for answer in (None, 5, "", ["x"]):
            q = {"type": typ, "answer": answer, "accept": accept}
            self.assertIs(ing_lib.same_result(q, dq), False)
        q = {"type": typ, "accept": junk + [dq]}
        self.assertIs(ing_lib.same_result(q, dq), True)     # 有效的 accept 项仍然生效


# ---- numeric_form / is_single_number ------------------------------------------------------------

class TestSingleNumber(unittest.TestCase):

    def test_documented_examples(self):
        """约定 C2：'21.5 m' 是单个数；'超过 14 GB'、'(3,3)'、'80° 或 20°'、'2π' 不是。"""
        self.assertEqual(ing_lib.numeric_form("21.5 m"), (Fraction(43, 2),))
        self.assertTrue(ing_lib.is_single_number("21.5 m"))
        self.assertIsNone(ing_lib.numeric_form("超过 14 GB"))
        self.assertFalse(ing_lib.is_single_number("超过 14 GB"))
        self.assertEqual(ing_lib.numeric_form("(3,3)"), (Fraction(3), Fraction(3)))
        self.assertFalse(ing_lib.is_single_number("(3,3)"))
        self.assertEqual(ing_lib.numeric_form("80° 或 20°"), (Fraction(80), Fraction(20)))
        self.assertFalse(ing_lib.is_single_number("80° 或 20°"))
        self.assertIsNone(ing_lib.numeric_form("2π"))
        self.assertFalse(ing_lib.is_single_number("2π"))
        for s in ("60", "-3", "3/4", "0.5", "25", "(4)"):
            self.assertTrue(ing_lib.is_single_number(s), s)
        for s in (None, "", "  ", 5, "存在，P(3/2,0)", "S=6t，0≤t≤4", "以 AB 为直径，半径 2"):
            self.assertFalse(ing_lib.is_single_number(s), s)

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(v=number_text(), unit=st.sampled_from([""] + UNITS), data=st.data())
    def test_one_number_with_unit_is_single(self, v, unit, data):
        """一个数加任意单位后缀、括号、空白、全角字符：numeric_form 是一元组，is_single_number 为 True。"""
        text, _ = data.draw(rendered_values([(v[0] + unit, v[1])], with_units=False))
        self.assertEqual(ing_lib.numeric_form(text), (v[1],), text)
        self.assertTrue(ing_lib.is_single_number(text), text)

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(vals=st.lists(number_text(), min_size=2, max_size=4), data=st.data())
    def test_two_or_more_numbers_are_not_single(self, vals, data):
        """两个及以上的数（任意连接符 / 单位 / 括号）：numeric_form 恰为这些数，is_single_number 为 False。"""
        text, _ = data.draw(rendered_values(vals))
        self.assertEqual(ing_lib.numeric_form(text), tuple_of(vals), text)
        self.assertFalse(ing_lib.is_single_number(text), text)

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(v=number_text(), unit=st.sampled_from([""] + UNITS), data=st.data(),
           affix=st.sampled_from([("超过", ""), ("约", ""), ("共", ""), ("至少", ""), ("x=", ""), ("P", ""),
                                  ("", "π"), ("", "√2"), ("", "%"), ("", "x")]))
    def test_text_around_number_is_not_single(self, v, unit, data, affix):
        """数前后夹杂文字 / 符号（"超过 14 GB"、"2π"）：不是单个数，numeric_form 为 None。"""
        text = data.draw(decorate(affix[0] + v[0] + unit + affix[1]))
        self.assertIsNone(ing_lib.numeric_form(text), text)
        self.assertFalse(ing_lib.is_single_number(text), text)

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(a=st.one_of(st.none(), st.integers(), st.text(max_size=12)),
           b=st.one_of(st.none(), st.integers(), st.text(max_size=12)), unordered=st.booleans())
    def test_answers_match_is_total_and_symmetric(self, a, b, unordered):
        """answers_match / numeric_form 对任意输入不抛异常，结果为 bool 且对 a、b 对称。"""
        r1 = ing_lib.answers_match(a, b, unordered)
        self.assertIsInstance(r1, bool)
        self.assertEqual(r1, ing_lib.answers_match(b, a, unordered))
        if not isinstance(a, str):
            self.assertIsNone(ing_lib.numeric_form(a))


# ---- batch_rules：B2 / B3 / B4 -------------------------------------------------------------------

TID = "cnm_316"


def filler(tid, i):
    return {"id": "%s_q%d" % (tid, i), "topicId": tid, "difficulty": "basic" if i == 2 else "standard",
            "type": "numeric", "prompt": "计算 %d+%d 的值。" % (i, i), "answer": str(2 * i),
            "explanation": "解：%d+%d=%d。" % (i, i, 2 * i)}


def q1_base(tid, typ, prompt, answer, **extra):
    q = {"id": tid + "_q1", "topicId": tid, "difficulty": "standard", "type": typ, "prompt": prompt,
         "answer": answer, "explanation": "解：由题意代入计算，1+1=2。"}
    q.update(extra)
    return q


def run_b(q1, dq_question, dq_answer, tid=TID):
    """单节点小批次上跑 batch_rules，只返回 B2 / B3 / B4 的问题。"""
    topic = {"id": tid, "name": "测试节点", "domain": "数与代数",
             "diagnostic_question": {"question": dq_question, "answer": dq_answer}}
    qs = [q1] + [filler(tid, i) for i in (2, 3, 4)]
    probs = ing_lib.batch_rules(qs, {tid: topic}, node_count=1, total_questions=4,
                                max_advanced=None, min_numeric_choice=None)
    return [p for p in probs if re.match(r"^B[234] ", p.message)]


def has(probs, code, tag=None):
    return any(p.code == code and (tag is None or tag in p.message) for p in probs)


QUESTION_TEXT = st.text(alphabet="△ABCDEFPQ中求的长度是多少角形边？，。0123456789xy=+-", min_size=4, max_size=30)


class TestBatchRulesQ1(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(question=QUESTION_TEXT, n=st.integers(0, 99), data=st.data())
    def test_prompt_must_start_with_question(self, question, n, data):
        """B2：prompt 不以 diagnostic_question.question 开头 -> R6.2；以它开头 -> 没有这条问题。"""
        starts = data.draw(st.booleans())
        if starts:
            prompt = question + data.draw(st.sampled_from(["", " ", "附加", "\n"]))
        else:
            prompt = data.draw(st.sampled_from([question[:-1], question[:-1] + "！", "题：" + question, question[1:]]))
            assume(not prompt.startswith(question))
        fixed = {"fixed_from_source": "追加了格式说明"}
        probs = run_b(q1_base(TID, "numeric", prompt, str(n), **fixed), question, str(n))
        self.assertEqual(has(probs, "R6.2", "必须以"), not starts, probs)
        if not starts:
            self.assertFalse(has(probs, "R6.3"), probs)       # 前缀不对时不再算追加说明

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(question=QUESTION_TEXT, n=st.integers(0, 99), appended=st.text("，。只填度数（单位 GB）逗号隔开顺序不限", max_size=12),
           fixed=st.sampled_from([None, "MISSING", "", "   ", "原题未给出答案格式，追加说明", "x"]))
    def test_appended_text_requires_fixed_from_source(self, question, n, appended, fixed):
        """B3：prompt 比原题长（去空白后仍有内容）-> fixed_from_source 必须非空；补上后问题消失。"""
        extra = {} if fixed == "MISSING" else {"fixed_from_source": fixed}
        prompt = question + appended
        probs = run_b(q1_base(TID, "numeric", prompt, str(n), **extra), question, str(n))
        need = appended.strip() != "" and not (isinstance(fixed, str) and fixed.strip() != "" and fixed != "MISSING")
        self.assertEqual(has(probs, "R6.3"), need, probs)
        if need:
            fixed_probs = run_b(q1_base(TID, "numeric", prompt, str(n), fixed_from_source="追加了判分所需的格式说明"),
                                question, str(n))
            self.assertFalse(has(fixed_probs, "R6.3"), fixed_probs)

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(kind=st.sampled_from(["multi", "text"]), data=st.data())
    def test_non_single_dq_answer_needs_compliant_form(self, kind, data):
        """B4：dq 答案不是单个数 -> q1 必须是 choice / 多值 numeric / 带 accept 的 short（或带 accept 的 numeric）；
        不合规 -> R6.4；改成合规形式 -> R6.4 与 B2 / B3 问题全部消失。"""
        question = "测试题：求下列各项的值。"
        flag = False
        if kind == "multi":
            vals = data.draw(st.lists(number_text(), min_size=2, max_size=3))
            dq, flag = data.draw(rendered_values(vals))
            multi_answer = canonical(vals)
        else:
            n = data.draw(st.integers(0, 99))
            dq = data.draw(decorate(data.draw(st.sampled_from(
                ["超过 %d GB" % n, "%dπ" % n, "存在，P(%d/2,0)" % n, "S=%dt，0≤t≤4" % n]))))
            multi_answer = None
        self.assertFalse(ing_lib.is_single_number(dq), dq)
        P = question + " "

        def q1(typ, answer, **extra):
            return q1_base(TID, typ, P + "只按要求作答。", answer, fixed_from_source="追加了判分所需的格式说明", **extra)

        # 不合规：单值 numeric 无 accept / accept 为空；short 无 accept / accept 为空
        for bad in (q1("numeric", "7"), q1("numeric", "7", accept=[]), q1("numeric", "7", accept=[""]),
                    q1("short", "x"), q1("short", "x", accept=[]), q1("short", "x", accept=["", "  "])):
            self.assertTrue(has(run_b(bad, P, dq), "R6.4"), (bad, dq))
        # 合规
        good = [q1("short", "x", accept=[dq]), q1("numeric", "7", accept=[dq]),
                q1("choice", "B", choices=[{"key": "A", "text": "1"}, {"key": "B", "text": dq},
                                           {"key": "C", "text": "2"}])]
        if multi_answer is not None:
            extra = {"unordered": True} if flag else {}
            good.append(q1("numeric", multi_answer, **extra))
        for g in good:
            self.assertEqual(run_b(g, P, dq), [], (g, dq))

    # Feature: draft-nodes-ingestion, Property 16: q1 与 diagnostic_question 的对应
    @settings(max_examples=100, deadline=None, database=None)
    @given(v=number_text(), unit=st.sampled_from([""] + UNITS), data=st.data())
    def test_single_number_dq_has_no_form_requirement(self, v, unit, data):
        """dq 答案是单个数（可带单位）：单值 numeric、不带 accept 即合规；数不同 -> B2（R6.2）。"""
        dq, _ = data.draw(rendered_values([(v[0] + unit, v[1])], with_units=False))
        self.assertTrue(ing_lib.is_single_number(dq))
        question = "测试题：求这个量。"
        self.assertEqual(run_b(q1_base(TID, "numeric", question, v[0]), question, dq), [])
        wrong = str(v[1] + 1)
        probs = run_b(q1_base(TID, "numeric", question, wrong), question, dq)
        self.assertTrue(has(probs, "R6.2", "不是同一结果"), probs)
        self.assertFalse(has(probs, "R6.4"), probs)


# ---- 真实数据：design 7.2 的 16 个 q1 方案 ---------------------------------------------------------

def _choices(*texts):
    return [{"key": "ABCD"[i], "text": t} for i, t in enumerate(texts)]


# draft_id -> (dq 答案, 追加说明或 None, q1 其余字段, 一个错误的 dq 答案)
Q1_SCHEMES = {
    "draft_G6b": ("60", None, {"type": "numeric", "answer": "60"}, "45"),
    "draft_G3a": ("80° 或 20°", "只填度数，两个答案用逗号隔开，顺序不限。",
                  {"type": "numeric", "answer": "80，20", "accept": ["80° 或 20°"], "unordered": True},
                  "80° 或 30°"),
    "draft_G3b": ("存在，P(3/2,0)", "下列判断哪一个正确？",
                  {"type": "choice", "answer": "B", "choices": _choices(
                      "不存在", "存在，P(3/2,0)", "存在，P(2,0)", "存在，P(3,0)")}, "存在，P(2,0)"),
    "draft_192a": ("25", None, {"type": "numeric", "answer": "25"}, "50"),
    "draft_192b": ("3", None, {"type": "numeric", "answer": "3"}, "4"),
    "draft_G5b": ("超过 14 GB", "只填临界用量（单位 GB）：用量超过这个值时 B 更省钱。",
                  {"type": "numeric", "answer": "14", "accept": ["超过 14 GB"]}, "超过 15 GB"),
    "draft_192d": ("S=6t，0≤t≤4", "下列哪一个正确？",
                   {"type": "choice", "answer": "A", "choices": _choices(
                       "S=6t，0≤t≤4", "S=12t，0≤t≤4", "S=6t，0≤t≤8", "S=3t，0≤t≤4")}, "S=12t，0≤t≤4"),
    "draft_G1a": ("4", None, {"type": "numeric", "answer": "4"}, "5"),
    "draft_G1b": ("(3,3)", "依次填横坐标、纵坐标，用逗号隔开。",
                  {"type": "numeric", "answer": "3，3", "accept": ["(3,3)"]}, "(3,4)"),
    "draft_G7a": ("(4,3)", "依次填横坐标、纵坐标，用逗号隔开。",
                  {"type": "numeric", "answer": "4，3", "accept": ["(4,3)"]}, "(3,4)"),
    "draft_G7b": ("2π", "下列哪一个正确？",
                  {"type": "choice", "answer": "A", "choices": _choices("2π", "4π", "8π", "π")}, "4π"),
    "draft_G13a": ("以 AB 为直径，半径 2", "下列哪一个正确？",
                   {"type": "choice", "answer": "A", "choices": _choices(
                       "以 AB 为直径，半径 2", "以 AB 为直径，半径 4", "以 AB 为半径作圆，半径 4",
                       "以 AB 的中点为圆心，半径 4")}, "以 AB 为直径，半径 4"),
    "draft_G13b": ("4", None, {"type": "numeric", "answer": "4"}, "10"),
    "draft_192c": ("3", None, {"type": "numeric", "answer": "3"}, "4"),
    "draft_G6a": ("1", "把这个比写成比值（如 2、1/2）。", {"type": "numeric", "answer": "1"}, "2"),
    "draft_G5a": ("21.5 m", None, {"type": "numeric", "answer": "21.5", "accept": ["21.5 m"]}, "20 m"),
}


class TestQ1SchemesOnRealNodes(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.nodes = {n["draft_id"]: n for n in ing_nodes.NODES}
        cls.order = [n["draft_id"] for n in ing_nodes.NODES]

    def q1(self, draft_id, with_fixed=True):
        dq_answer, suffix, fields, _ = Q1_SCHEMES[draft_id]
        question = self.nodes[draft_id]["diagnostic_question"]["question"]
        tid = "cnm_%03d" % (316 + self.order.index(draft_id))
        prompt = question + ((" " + suffix) if suffix else "")
        extra = {"fixed_from_source": "原题缺少判分所需的答案格式说明，追加说明。"} if (suffix and with_fixed) else {}
        return tid, q1_base(tid, fields["type"], prompt, fields["answer"],
                            **{k: v for k, v in fields.items() if k not in ("type", "answer")}, **extra)

    def test_scheme_table_covers_all_16_nodes(self):
        self.assertEqual(len(ing_nodes.NODES), 16)
        self.assertEqual(sorted(Q1_SCHEMES), sorted(self.order))
        appended = [d for d, s in Q1_SCHEMES.items() if s[1]]
        self.assertEqual(len(appended), 9)          # design 7.2：追加说明的 9 道题
        for d, (dq_answer, _, _, _) in Q1_SCHEMES.items():      # 表里的草稿答案就是数据模块里的 diagnostic_question.answer
            self.assertEqual(self.nodes[d]["diagnostic_question"]["answer"], dq_answer, d)

    def test_same_result_true_on_all_16_schemes(self):
        for d in self.order:
            _, q = self.q1(d)
            dq_answer = self.nodes[d]["diagnostic_question"]["answer"]
            self.assertTrue(ing_lib.same_result(q, dq_answer), (d, dq_answer, q))

    def test_same_result_false_on_wrong_answers(self):
        for d in self.order:
            _, q = self.q1(d)
            wrong = Q1_SCHEMES[d][3]
            self.assertNotEqual(wrong, Q1_SCHEMES[d][0])
            self.assertFalse(ing_lib.same_result(q, wrong), (d, wrong))

    def test_writing_variants_of_the_right_answer(self):
        """表里几个节点的合理书写差异也判对（引擎侧 parseAnswer 同样接受），顺序相关的坐标题交换后判错。"""
        q = lambda d: self.q1(d)[1]  # noqa: E731
        for s in ("20° 或 80°", "20，80", "80,20", "80度和20度", "80°、20°", "８０°　或　２０°", "20或80"):
            self.assertTrue(ing_lib.same_result(q("draft_G3a"), s), s)
        for s in ("(3,3)", "（3，3）", "3,3", "3 ， 3"):
            self.assertTrue(ing_lib.same_result(q("draft_G1b"), s), s)
        for s in ("(4,3)", "4，3", "（４，３）", " 4 , 3 "):
            self.assertTrue(ing_lib.same_result(q("draft_G7a"), s), s)
        for s in ("(3,4)", "3，4", "(3, 4)"):
            self.assertFalse(ing_lib.same_result(q("draft_G7a"), s), s)
        for s in ("21.5", "21.5m", "21.5 m", "２１．５ｍ", "（21.5 m）", "43/2"):
            self.assertTrue(ing_lib.same_result(q("draft_G5a"), s), s)
        for s in ("超过 14 GB", "超过14GB", "超过　14　ＧＢ", "14", "14 GB"):
            self.assertTrue(ing_lib.same_result(q("draft_G5b"), s), s)
        for s in ("14.5", "超过 14.5 GB", "超过 13 GB"):
            self.assertFalse(ing_lib.same_result(q("draft_G5b"), s), s)
        for s in ("存在，P(3/2,0)", "存在,P(3/2,0)", "存在， P(3/2, 0)"):
            self.assertTrue(ing_lib.same_result(q("draft_G3b"), s), s)
        self.assertTrue(ing_lib.same_result(q("draft_G7b"), "２π"))

    def test_batch_rules_accept_all_16_schemes(self):
        for d in self.order:
            tid, q = self.q1(d)
            dq = self.nodes[d]["diagnostic_question"]
            self.assertEqual(run_b(q, dq["question"], dq["answer"], tid), [], d)

    def test_batch_rules_prefix_and_fixed_from_source(self):
        for d in self.order:
            tid, q = self.q1(d)
            dq = self.nodes[d]["diagnostic_question"]
            # B2：去掉题干第一个字，不再以原题开头
            broken = dict(q, prompt=q["prompt"][1:])
            self.assertTrue(has(run_b(broken, dq["question"], dq["answer"], tid), "R6.2", "必须以"), d)
            # B3：追加了说明的 9 道题，去掉 fixed_from_source -> R6.3；补上后消失
            _, no_fixed = self.q1(d, with_fixed=False)
            probs = run_b(no_fixed, dq["question"], dq["answer"], tid)
            self.assertEqual(has(probs, "R6.3"), bool(Q1_SCHEMES[d][1]), (d, probs))
            if Q1_SCHEMES[d][1]:
                self.assertEqual(run_b(dict(no_fixed, fixed_from_source="追加了答案格式说明"),
                                       dq["question"], dq["answer"], tid), [], d)

    def test_batch_rules_non_single_answers_need_compliant_form(self):
        """dq 答案不是单个数的节点（317、318、321、322、324、325、326、327）：改成单值 numeric 且无 accept 报 R6.4，
        改回 design 7.2 的形式消失。"""
        non_single = [d for d in self.order if not ing_lib.is_single_number(Q1_SCHEMES[d][0])]
        self.assertEqual(len(non_single), 8)
        for d in non_single:
            tid, good = self.q1(d)
            dq = self.nodes[d]["diagnostic_question"]
            bad = dict(good, type="numeric", answer="1")
            for k in ("choices", "accept", "unordered"):
                bad.pop(k, None)
            self.assertTrue(has(run_b(bad, dq["question"], dq["answer"], tid), "R6.4"), d)
            self.assertFalse(has(run_b(good, dq["question"], dq["answer"], tid), "R6.4"), d)
        # 单个数的节点：单值 numeric 无 accept 即可
        for d in self.order:
            if d not in non_single:
                tid, q = self.q1(d)
                self.assertFalse(has(run_b(q, self.nodes[d]["diagnostic_question"]["question"],
                                           self.nodes[d]["diagnostic_question"]["answer"], tid), "R6.4"), d)

    def test_design_examples_by_form(self):
        """design 7.2 点名的四个形式：80° 或 20° -> 多值 numeric（带 accept、unordered）；存在，P(3/2,0) -> choice；
        14 GB -> numeric 14 带 accept；(3,3) -> numeric 3，3 带 accept。"""
        shapes = {"draft_G3a": ("numeric", "80，20", True), "draft_G3b": ("choice", None, False),
                  "draft_G5b": ("numeric", "14", False), "draft_G1b": ("numeric", "3，3", False)}
        for d, (typ, ans, unordered) in shapes.items():
            _, q = self.q1(d)
            self.assertEqual(q["type"], typ)
            if ans:
                self.assertEqual(q["answer"], ans)
            self.assertEqual(q.get("unordered") is True, unordered)
            if typ == "numeric":
                self.assertTrue(q["accept"])
            self.assertFalse(ing_lib.is_single_number(self.nodes[d]["diagnostic_question"]["answer"]))


if __name__ == "__main__":
    random.seed(0)
    unittest.main()
