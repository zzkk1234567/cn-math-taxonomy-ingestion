"""Property 19：verify 规范与算式展示（ing_lib 第三部分）。

*对任意*表达式字符串：整棵语法树只有一个数字常量（含负号）或只有一个字符串常量（或只由数字字面量构成的列表 / 元组）
时被判为“字面量”而拒绝；含名字 answer 的表达式被拒绝；*对任意* (shown 表达式, 答案, explanation)：
当且仅当表达式求值等于答案、且对应文字含数字并是 explanation 的子串时，几何题的算式检查通过。

被测：verify_literal_kind、verify_references_answer、compare_with_answer、check_verify、extract_shown、check_shown。
求值只走 verify_questions.safe_eval（本文件只 import 它的函数，不运行 main，不写 data/verification_report.json）。

Validates: Requirements 7.4, 7.5
"""
import ast
import copy
import json
import os
import random
import sys
import tempfile
import unittest
from fractions import Fraction

sys.dont_write_bytecode = True
# 不在仓库内生成 .hypothesis/ 缓存目录
os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY",
                      os.path.join(tempfile.gettempdir(), "ing_hypothesis"))
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import assume, given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402
from ing_lib import Problem  # noqa: E402

CJK_TEXT = st.text(alphabet="甲乙丙丁戊己庚辛壬癸的是在有和", min_size=1, max_size=8)


# ---- 独立的参考实现（只用 ast，不调用 ing_lib）-------------------------------------------

def _ref_is_num(node):
    """数字字面量：int / float 常量（非 bool），可带任意层一元正负号。"""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return _ref_is_num(node.operand)
    return isinstance(node, ast.Constant) and type(node.value) in (int, float)


def ref_literal_kind(expr):
    if not isinstance(expr, str):
        return None
    try:
        body = ast.parse(expr.strip(), mode="eval").body
    except (SyntaxError, ValueError):
        return None
    if _ref_is_num(body):
        return "number"
    if isinstance(body, ast.Constant) and isinstance(body.value, str):
        return "string"
    if isinstance(body, (ast.List, ast.Tuple)) and len(body.elts) > 0 and all(_ref_is_num(e) for e in body.elts):
        return "numbers"
    return None


def ref_references_answer(expr):
    if not isinstance(expr, str):
        return False
    try:
        tree = ast.parse(expr.strip(), mode="eval")
    except (SyntaxError, ValueError):
        return False
    return "answer" in {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}


def unary_on_string(expr):
    """整个表达式是“一元正负号直接套在字符串常量上”（如 -'a'）。ing_lib 把它归为 "string"，
    严格按 ast 的参考归为 None；两种归法都会拒绝该 verify，本测试不对这个边界下结论。"""
    try:
        top = ast.parse(expr.strip(), mode="eval").body
    except (SyntaxError, ValueError):
        return False
    inner = top
    while isinstance(inner, ast.UnaryOp):
        inner = inner.operand
    return isinstance(top, ast.UnaryOp) and isinstance(inner, ast.Constant) and isinstance(inner.value, str)


def call(tc, fn, *args):
    """调用被测函数：不抛异常、不修改入参（深拷贝比较）。"""
    snap = copy.deepcopy(args)
    out = fn(*args)
    tc.assertEqual(args, snap, "入参被修改")
    return out


def call_problems(tc, fn, *args):
    out = call(tc, fn, *args)
    tc.assertIsInstance(out, list)
    for p in out:
        tc.assertIsInstance(p, Problem)
    return out


def codes(probs):
    return [p.code for p in probs]


# ---- 题目构造 --------------------------------------------------------------------------

def fmt(x):
    """Fraction -> numeric 题 answer 里的一个数（整数 "3"、分数 "-3/4"）。"""
    return str(Fraction(x))


def numeric_q(answer, verify=None, qid="cnm_900_q1", **extra):
    q = {"id": qid, "topicId": "cnm_900", "difficulty": "basic", "type": "numeric",
         "prompt": "测试题干", "answer": answer, "explanation": "测试解析"}
    if verify is not None:
        q["verify"] = verify
    q.update(extra)
    return q


def choice_q(texts, right, verify=None, qid="cnm_900_q2"):
    keys = "ABCDEFGH"
    q = {"id": qid, "topicId": "cnm_900", "difficulty": "basic", "type": "choice",
         "prompt": "测试题干", "answer": keys[right], "explanation": "测试解析",
         "choices": [{"key": keys[i], "text": t} for i, t in enumerate(texts)]}
    if verify is not None:
        q["verify"] = verify
    return q


# ---- 表达式策略 ------------------------------------------------------------------------

UNSIGNED_INT = st.integers(0, 10 ** 6).map(str)
UNSIGNED_DEC = st.builds(lambda a, b: "%d.%d" % (a, b), st.integers(0, 999), st.integers(0, 999))
UNSIGNED_NUM = st.one_of(UNSIGNED_INT, UNSIGNED_DEC)
NUM_WRAP = st.sampled_from(["{}", " {} ", "({})", "+{}", "-{}", "- -{}", "-({})", " -  {}"])
NUMBER_LITERAL = st.builds(lambda w, t: w.format(t), NUM_WRAP, UNSIGNED_NUM)

STRING_LITERAL = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=20).map(repr)


@st.composite
def number_sequences(draw):
    """只含数字字面量的列表 / 元组（至少 1 个元素）。"""
    toks = draw(st.lists(NUMBER_LITERAL, min_size=1, max_size=5))
    shape = draw(st.sampled_from(["list", "tuple", "bare"]))
    body = ", ".join(toks)
    if shape == "list":
        return "[%s]" % body
    if len(toks) == 1:
        body += ","
    return "(%s)" % body if shape == "tuple" else body


@st.composite
def non_literal_exprs(draw):
    """含运算 / 函数调用 / 名字等的表达式，都不是字面量。"""
    a, b = draw(UNSIGNED_INT), draw(UNSIGNED_INT)
    tpl = draw(st.sampled_from([
        "{a}+{b}", "{a}*{b}", "({a})-({b})", "{a}/{b}", "{a}**2", "-({a}+{b})", "Fraction({a},{b})",
        "sqrt({a})", "abs({a})", "isqrt({a})", "[{a}, {b}*2]", "({a}, sqrt({b}))", "[{a}, 180-2*{b}]",
        "[Fraction({a},{b}), {a}]", "x", "pi", "answer", "{a}+answer", "-{a}+0", "'ab'*{a}", "'ab'+'cd'",
        "'x=%s' % {a}", "{a} if {b} else 0", "[{a}][0]", "'abc'[0]", "max({a}, {b})"]))
    return tpl.format(a=a, b=b)


FIXED_NON_LITERALS = ["True", "False", "None", "[]", "()", "[[1, 2]]", "[1, 'a']", "['a', 'b']", "[True, 2]",
                      "3+4", "Fraction(1,2)", "sqrt(9)", "x", "pi", "1 if 1 else 2", "-x", "(1, (2, 3))", "{1: 2}",
                      "[1, 2][0]", "1e3j"]
SYNTAX_ERRORS = ["", "   ", "3+", "((", "1 2", "a b", "3 +* 4", "[1, 2", "'abc", "def", "x = 1", "1; 2", "\x00"]


# ---- verify_literal_kind / verify_references_answer ------------------------------------------

class TestP19Literal(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(expr=NUMBER_LITERAL)
    def test_number_literals(self, expr):
        """整数 / 小数 / 负数 / 带括号或空白的单个数字字面量 -> "number"。"""
        self.assertEqual(call(self, ing_lib.verify_literal_kind, expr), "number")
        self.assertEqual(ref_literal_kind(expr), "number")

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(expr=STRING_LITERAL)
    def test_string_constants(self, expr):
        """单个字符串常量 -> "string"。"""
        self.assertEqual(call(self, ing_lib.verify_literal_kind, expr), "string")

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(expr=number_sequences())
    def test_number_sequences(self, expr):
        """纯数字字面量的列表 / 元组（约定 C5）-> "numbers"。"""
        self.assertEqual(call(self, ing_lib.verify_literal_kind, expr), "numbers")

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(expr=non_literal_exprs())
    def test_expressions_are_not_literals(self, expr):
        """含运算、函数调用、名字的表达式 -> None；结果与独立参考一致。"""
        self.assertIsNone(call(self, ing_lib.verify_literal_kind, expr))
        self.assertIsNone(ref_literal_kind(expr))

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    def test_fixed_non_literals_and_syntax_errors(self):
        """bool / None / 空容器 / 混合容器 / 语法错误 / 非字符串入参 -> None，不抛异常。"""
        for expr in FIXED_NON_LITERALS + SYNTAX_ERRORS + [None, 5, 3.5, ["1"], b"1"]:
            with self.subTest(expr=expr):
                self.assertIsNone(call(self, ing_lib.verify_literal_kind, expr))
        # 设计文档里 q1 的例子：含运算的列表不是纯字面量
        self.assertIsNone(ing_lib.verify_literal_kind("[80, 180-2*80]"))
        self.assertEqual(ing_lib.verify_literal_kind("[80, 20]"), "numbers")

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(expr=st.one_of(
        st.text(alphabet="0123456789+-*/()[], .'\"answerxFctionsqrt", max_size=25),
        st.text(max_size=15)))
    def test_arbitrary_text_matches_reference(self, expr):
        """任意字符串：不抛异常，两个判定函数都与独立的 ast 参考一致。"""
        assume(not unary_on_string(expr))
        self.assertEqual(call(self, ing_lib.verify_literal_kind, expr), ref_literal_kind(expr))
        self.assertEqual(call(self, ing_lib.verify_references_answer, expr), ref_references_answer(expr))


@st.composite
def exprs_with_answer_flag(draw, depth=3):
    """递归生成表达式，同时按结构记录“名字 answer 是否出现”。"""
    leaves = [("answer", True), ("answer2", False), ("x", False), ("7", False), ("2.5", False),
              ('"answer"', False), ("'answer'", False), ('"answer+1"', False)]
    if depth == 0 or draw(st.integers(0, 3)) == 0:
        return draw(st.sampled_from(leaves))
    kind = draw(st.sampled_from(["bin", "call", "list", "tuple", "neg", "ifexp", "index", "mod"]))
    l_s, l_f = draw(exprs_with_answer_flag(depth - 1))
    if kind == "neg":
        return "-(%s + 0)" % l_s, l_f      # 加 "+ 0"：避免“一元号直接套在字符串常量上”这种边界（见 unary_on_string）
    if kind == "call":
        fn = draw(st.sampled_from(["abs", "sqrt", "foo", "Fraction"]))
        return "%s(%s)" % (fn, l_s), l_f
    r_s, r_f = draw(exprs_with_answer_flag(depth - 1))
    if kind == "bin":
        return "(%s %s %s)" % (l_s, draw(st.sampled_from(["+", "-", "*", "/"])), r_s), l_f or r_f
    if kind == "list":
        return "[%s, %s]" % (l_s, r_s), l_f or r_f
    if kind == "tuple":
        return "(%s, %s)" % (l_s, r_s), l_f or r_f
    if kind == "index":
        return "[%s, %s][0]" % (l_s, r_s), l_f or r_f
    if kind == "mod":
        return "(%s %% %s)" % (l_s, r_s), l_f or r_f
    c_s, c_f = draw(exprs_with_answer_flag(depth - 1))
    return "(%s if %s else %s)" % (l_s, c_s, r_s), l_f or r_f or c_f


class TestP19ReferencesAnswer(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(pair=exprs_with_answer_flag())
    def test_name_answer_at_any_depth(self, pair):
        """名字 answer 出现在任意嵌套位置 -> True；只有字符串 "answer" 或名字 answer2 -> False。"""
        expr, flag = pair
        self.assertIs(call(self, ing_lib.verify_references_answer, expr), flag)
        self.assertIs(ref_references_answer(expr), flag)

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    def test_fixed_cases(self):
        """固定例子，以及语法错误 / 非字符串入参 -> False。"""
        for expr, want in [("answer", True), ("answer*2", True), ("[1, answer]", True), ("sqrt(abs(answer))", True),
                           ("1 if answer else 2", True), ("'answer'", False), ("answer2", False), ("answers+1", False),
                           ("3+4", False), ("Fraction(1,2)", False), ("'answer' + 'x'", False)]:
            with self.subTest(expr=expr):
                self.assertIs(call(self, ing_lib.verify_references_answer, expr), want)
        for expr in SYNTAX_ERRORS + [None, 5, ["answer"]]:
            with self.subTest(expr=expr):
                self.assertIs(call(self, ing_lib.verify_references_answer, expr), False)


# ---- check_verify -----------------------------------------------------------------------

@st.composite
def consistent_numeric(draw):
    """(verify, answer 串, 期望结果列表)：verify 是非字面量算式，answer 由 Fraction 精确算出。"""
    a = draw(st.integers(-500, 500))
    b = draw(st.integers(-500, 500))
    c = draw(st.integers(1, 50))
    form = draw(st.sampled_from(["prod", "frac", "pair", "isqrt", "sum"]))
    if form == "prod":
        verify, vals = "(%d)*(%d)" % (a, b), [Fraction(a * b)]
    elif form == "frac":
        verify, vals = "Fraction(%d,%d)+%d" % (a, c, b), [Fraction(a, c) + b]
    elif form == "pair":
        verify, vals = "[%d*%d, %d+%d]" % (a, b, a, b), [Fraction(a * b), Fraction(a + b)]
    elif form == "isqrt":
        verify, vals = "isqrt((%d)**2)" % a, [Fraction(abs(a))]
    else:
        verify, vals = "sum([%d, %d, %d])" % (a, b, c), [Fraction(a + b + c)]
    return verify, "，".join(fmt(v) for v in vals), vals


class TestP19CheckVerify(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(case=consistent_numeric())
    def test_numeric_consistent_non_literal_passes(self, case):
        """numeric：verify 为非字面量算式且结果与 answer（Fraction 精确算出）一致 -> []。"""
        verify, answer, _ = case
        self.assertEqual(call_problems(self, ing_lib.check_verify, numeric_q(answer, verify)), [])

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(a=st.integers(1, 200), b=st.integers(2, 200), unordered=st.booleans())
    def test_numeric_unordered_pair(self, a, b, unordered):
        """多个答案：unordered 为 True 时顺序不限，否则按顺序比较。"""
        verify = "[%d*%d, %d+%d]" % (a, b, a, b)
        rev = "，".join([str(a + b), str(a * b)])
        q = numeric_q(rev, verify, unordered=True) if unordered else numeric_q(rev, verify)
        probs = call_problems(self, ing_lib.check_verify, q)
        if unordered or a * b == a + b:
            self.assertEqual(probs, [])
        else:
            self.assertEqual(codes(probs), ["R7.1"])

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(n=st.integers(-1000, 1000), kind=st.sampled_from(["number", "string", "numbers"]))
    def test_numeric_literal_verify_reports_r75(self, n, kind):
        """numeric：verify 是数字字面量 / 字符串常量 / 纯数字列表 -> 恰一条 R7.5（即使与 answer 一致）。"""
        if kind == "number":
            verify, answer = str(n), str(n)
        elif kind == "string":
            verify, answer = repr(str(n)), str(n)
        else:
            verify, answer = "[%d, %d]" % (n, n), "%d，%d" % (n, n)
        self.assertEqual(ing_lib.verify_literal_kind(verify), kind)
        probs = call_problems(self, ing_lib.check_verify, numeric_q(answer, verify))
        self.assertEqual(codes(probs), ["R7.5"], probs)
        self.assertEqual(probs[0].where, "cnm_900_q1")

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(verify=NUMBER_LITERAL | number_sequences() | STRING_LITERAL)
    def test_any_literal_shape_reports_r75(self, verify):
        """各种写法的字面量（带括号 / 空白 / 正负号 / 元组）都报 R7.5，且不报 R7.1。"""
        for q in (numeric_q("1", verify), choice_q(["1", "2", "3", "4"], 0, verify)):
            probs = call_problems(self, ing_lib.check_verify, q)
            self.assertEqual(codes(probs), ["R7.5"], (verify, probs))

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(pair=exprs_with_answer_flag())
    def test_answer_reference_reports_r75(self, pair):
        """引用名字 answer 的 verify（任意嵌套位置）-> 每种违规（引用 answer / 字面量）各一条 R7.5，不再求值，所以没有 R7.1。"""
        expr, flag = pair
        probs = call_problems(self, ing_lib.check_verify, numeric_q("1", expr))
        expect_n = int(flag) + int(ref_literal_kind(expr) is not None)
        if expect_n:
            self.assertEqual(codes(probs), ["R7.5"] * expect_n, (expr, probs))
        else:
            # 不引用 answer、也不是字面量：只可能是 R7.1（求值失败 / 结果与 answer 不一致）或通过，不会有 R7.5
            self.assertNotIn("R7.5", codes(probs))

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(a=st.integers(1, 99), kind=st.sampled_from(["syntax", "name", "func", "div0", "frac0", "attr"]))
    def test_unevaluable_verify_reports_r71(self, a, kind):
        """语法错、未知名字 / 函数、除零、不允许的语法 -> 恰一条 R7.1。"""
        verify = {"syntax": "%d+" % a, "name": "xyz+%d" % a, "func": "foo(%d)" % a, "div0": "%d/0" % a,
                  "frac0": "Fraction(%d,0)" % a, "attr": "(%d).real+1" % a}[kind]
        for q in (numeric_q(str(a), verify), choice_q([str(a), str(a + 1), str(a + 2), str(a + 3)], 0, verify)):
            probs = call_problems(self, ing_lib.check_verify, q)
            self.assertEqual(codes(probs), ["R7.1"], (verify, probs))
            self.assertEqual(probs[0].where, q["id"])

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(a=st.integers(-300, 300), b=st.integers(-300, 300), delta=st.integers(1, 50), sign=st.sampled_from([1, -1]))
    def test_numeric_mismatch_reports_r71(self, a, b, delta, sign):
        """结果与 answer 不一致 / 答案个数不同 -> 恰一条 R7.1。"""
        verify = "(%d)*(%d)" % (a, b)
        self.assertEqual(codes(call_problems(self, ing_lib.check_verify, numeric_q(str(a * b + sign * delta), verify))),
                         ["R7.1"])
        self.assertEqual(codes(call_problems(self, ing_lib.check_verify, numeric_q("%d，%d" % (a * b, a * b), verify))),
                         ["R7.1"])

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(a=st.integers(1, 100), b=st.integers(1, 100), right=st.integers(0, 3))
    def test_choice_numeric_option(self, a, b, right):
        """choice：正确选项是数，按数值比较（"6.0" 与 6 相等）；verify 结果不同 -> R7.1。"""
        value = a * b
        texts = [str(value + 10 + i) for i in range(4)]
        texts[right] = str(value)
        verify = "%d*%d" % (a, b)
        self.assertEqual(call_problems(self, ing_lib.check_verify, choice_q(texts, right, verify)), [])
        texts[right] = "%d.0" % value
        self.assertEqual(call_problems(self, ing_lib.check_verify, choice_q(texts, right, verify)), [])
        wrong = "%d*%d+1" % (a, b)
        self.assertEqual(codes(call_problems(self, ing_lib.check_verify, choice_q(texts, right, wrong))), ["R7.1"])

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(unit=CJK_TEXT, n=st.integers(1, 6), right=st.integers(0, 3))
    def test_choice_text_option(self, unit, n, right):
        """choice：正确选项是文字，verify 求值（字符串运算，不是单个常量）的 str 与它相同 -> []；不同 -> R7.1。"""
        correct = unit * n
        texts = ["错" + "ABCD"[i] for i in range(4)]
        texts[right] = correct
        verify = "%r*%d" % (unit, n)
        self.assertIsNone(ing_lib.verify_literal_kind(verify))
        self.assertEqual(call_problems(self, ing_lib.check_verify, choice_q(texts, right, verify)), [])
        verify_bad = "%r*%d" % (unit, n + 1)
        self.assertEqual(codes(call_problems(self, ing_lib.check_verify, choice_q(texts, right, verify_bad))), ["R7.1"])

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(typ=st.sampled_from(["short", "self", "fill", "judge", ""]),
           verify=st.one_of(NUMBER_LITERAL, non_literal_exprs(), st.sampled_from(SYNTAX_ERRORS[3:7])))
    def test_non_numeric_choice_type_with_verify(self, typ, verify):
        """type 不是 numeric / choice 却带非空 verify -> 恰一条 R7.1。"""
        q = numeric_q("1", verify)
        q["type"] = typ
        self.assertEqual(codes(call_problems(self, ing_lib.check_verify, q)), ["R7.1"])

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(verify=st.sampled_from(["", "  ", "\t\n", None, 5, 3.5, [], ["1+1"], {}, True]),
           typ=st.sampled_from(["numeric", "choice", "short", "self"]))
    def test_missing_or_empty_verify_passes(self, verify, typ):
        """无 verify 字段 -> []；verify 为空串 / 空白 / 非字符串 -> []（由 validate 报告）。"""
        base = numeric_q("1")
        base["type"] = typ
        self.assertEqual(call_problems(self, ing_lib.check_verify, base), [])
        with_v = dict(base, verify=verify)
        self.assertEqual(call_problems(self, ing_lib.check_verify, with_v), [])

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    def test_compare_with_answer(self):
        """compare_with_answer：一致 (True, …)、不一致 (False, …)、结构不合法 (None, …)。"""
        self.assertTrue(call(self, ing_lib.compare_with_answer, numeric_q("1/2"), Fraction(1, 2))[0])
        self.assertTrue(call(self, ing_lib.compare_with_answer, numeric_q("0.5"), 0.5)[0])
        self.assertIs(call(self, ing_lib.compare_with_answer, numeric_q("0.5"), 0.6)[0], False)
        self.assertIs(call(self, ing_lib.compare_with_answer, numeric_q("abc"), 1)[0], None)
        bad = choice_q(["1", "2"], 0)
        bad["answer"] = "Z"
        self.assertIs(call(self, ing_lib.compare_with_answer, bad, 1)[0], None)
        short = numeric_q("1")
        short["type"] = "short"
        self.assertIs(call(self, ing_lib.compare_with_answer, short, 1)[0], None)
        self.assertTrue(call(self, ing_lib.compare_with_answer, choice_q(["1", "2", "3", "4"], 1), 2)[0])
        self.assertIs(call(self, ing_lib.compare_with_answer, choice_q(["1", "2", "3", "4"], 1), 3)[0], False)


# ---- extract_shown / check_shown --------------------------------------------------------------

SHOWN_ITEM = st.one_of(
    st.tuples(st.text(max_size=6), st.text(max_size=6)),
    st.lists(st.text(max_size=6), min_size=2, max_size=2),
    st.text(min_size=2, max_size=2),            # 字符串不是 list / tuple，原样保留
)


@st.composite
def question_lists(draw):
    n = draw(st.integers(0, 6))
    out = []
    for i in range(n):
        q = {"id": "cnm_900_q%d" % (i + 1), "type": "numeric", "answer": str(i),
             "explanation": draw(st.text(max_size=5))}
        if draw(st.booleans()):
            q["verify"] = "%d+0" % i
        if draw(st.integers(0, 2)) > 0:
            pos = draw(st.integers(0, len(q)))
            items = list(q.items())
            items.insert(pos, ("shown", draw(st.one_of(st.lists(SHOWN_ITEM, max_size=3), st.none()))))
            q = dict(items)
        out.append(q)
    return out


class TestP19Shown(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(qs=question_lists())
    def test_extract_shown(self, qs):
        """返回 (去掉 shown 的新列表, {题 id: [tuple…]})；不改入参；没有 shown 的题原样保留。"""
        snap = copy.deepcopy(qs)
        clean, shown = ing_lib.extract_shown(qs)
        self.assertEqual(qs, snap, "入参被修改")
        self.assertEqual(len(clean), len(qs))
        self.assertEqual(set(shown), {q["id"] for q in qs if "shown" in q})
        for q, c in zip(qs, clean):
            self.assertNotIn("shown", c)
            if "shown" not in q:
                self.assertEqual(c, q)
                continue
            self.assertEqual(list(c.items()), [(k, v) for k, v in q.items() if k != "shown"])   # 其余字段与顺序不变
            want = [tuple(x) if isinstance(x, (list, tuple)) else x for x in (q["shown"] or [])]
            self.assertEqual(shown[q["id"]], want)
            for x, w in zip(q["shown"] or [], shown[q["id"]]):
                if isinstance(x, (list, tuple)):
                    self.assertIsInstance(w, tuple)

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    def test_extract_shown_example(self):
        qs = [numeric_q("25", "5*5", shown=[["5*5", "5×5=25"], ("25", "=25")]), numeric_q("1", qid="cnm_900_q2")]
        clean, shown = ing_lib.extract_shown(qs)
        self.assertEqual(shown, {"cnm_900_q1": [("5*5", "5×5=25"), ("25", "=25")]})
        self.assertEqual(clean, [numeric_q("25", "5*5"), numeric_q("1", qid="cnm_900_q2")])
        self.assertEqual(ing_lib.extract_shown([]), ([], {}))

    # ---- check_shown ----

    @staticmethod
    def shown_question(typ, a, b):
        """explanation = “先算” + 好文字 + “，所以得到结果。”；answer = a*b。"""
        good = "%d×%d=%d" % (a, b, a * b)
        q = numeric_q(str(a * b), explanation="先算" + good + "，所以得到结果。")
        q["type"] = typ
        return q, good

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(a=st.integers(-300, 300), b=st.integers(-300, 300), typ=st.sampled_from(["numeric", "short"]),
           as_list=st.booleans(), extra=st.integers(0, 2))
    def test_good_items_pass(self, a, b, typ, as_list, extra):
        """表达式求值 == answer，文字含数字且是 explanation 的子串 -> []（numeric 用数值比较，short 用 str 相同）。"""
        q, good = self.shown_question(typ, a, b)
        item = ["(%d)*(%d)" % (a, b), good]
        items = [list(item) if as_list else tuple(item)] * (1 + extra)
        self.assertEqual(call_problems(self, ing_lib.check_shown, q, items), [])
        self.assertEqual(call_problems(self, ing_lib.check_shown, q, items, True), [])

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(a=st.integers(1, 50), b=st.integers(1, 50),
           parts=st.lists(st.tuples(st.sampled_from(["ok", "mismatch", "fail"]),
                                    st.sampled_from(["good", "nodigit", "notsub", "both"])),
                          max_size=5),
           required=st.booleans())
    def test_check_shown_counts_each_defect(self, a, b, parts, required):
        """每条缺陷恰报一条 R7.4：文字无数字、文字不是子串、表达式失败 / 结果不一致；required 且为空报 1 条。"""
        q, good = self.shown_question("numeric", a, b)
        exprs = {"ok": "%d*%d" % (a, b), "mismatch": str(a * b + 1), "fail": "foo(%d)" % a}
        texts = {"good": good, "nodigit": "先算", "notsub": "%d+%d=%d" % (a, b, a + b), "both": "xyz"}
        items = [(exprs[e], texts[t]) for e, t in parts]
        probs = call_problems(self, ing_lib.check_shown, q, items, required)
        expect = sum((t in ("nodigit", "both")) + (t in ("notsub", "both")) + (e != "ok") for e, t in parts)
        if required and not items:
            expect = 1
        self.assertEqual(len(probs), expect, probs)
        self.assertTrue(all(p.code == "R7.4" and p.where == q["id"] for p in probs), probs)
        if not expect:
            self.assertEqual(probs, [])

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(a=st.integers(1, 50), b=st.integers(1, 50),
           bad=st.sampled_from([("x",), ("a", "b", "c"), ("", "5×5=25"), ("5*5", ""), ("5*5", "   "), (" ", "5×5=25"),
                                (25, "5×5=25"), ("5*5", 25), None, "ab", 7, ["5*5"], {"a": 1}]))
    def test_malformed_items(self, a, b, bad):
        """条目不是两个非空字符串 -> 恰一条 R7.4（不抛异常）。"""
        q, _ = self.shown_question("numeric", a, b)
        probs = call_problems(self, ing_lib.check_shown, q, [bad])
        self.assertEqual(codes(probs), ["R7.4"], probs)

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(a=st.integers(1, 50), b=st.integers(1, 50), items=st.sampled_from([[], None, ()]))
    def test_required_and_empty(self, a, b, items):
        """required=True 且 items 为空 -> 1 条 R7.4；required=False（默认）且为空 -> []。"""
        q, _ = self.shown_question("numeric", a, b)
        self.assertEqual(call_problems(self, ing_lib.check_shown, q, items), [])
        self.assertEqual(call_problems(self, ing_lib.check_shown, q, items, False), [])
        self.assertEqual(codes(call_problems(self, ing_lib.check_shown, q, items, True)), ["R7.4"])

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    @settings(max_examples=100, deadline=None, database=None)
    @given(a=st.integers(1, 50), b=st.integers(1, 50),
           expl=st.one_of(st.none(), st.integers(), st.lists(st.text(max_size=3), max_size=2), st.just("")))
    def test_missing_or_non_string_explanation(self, a, b, expl):
        """explanation 缺失 / 不是字符串 / 为空：文字不可能是其子串 -> 报 R7.4，不抛异常。"""
        q, good = self.shown_question("numeric", a, b)
        q["explanation"] = expl
        probs = call_problems(self, ing_lib.check_shown, q, [("%d*%d" % (a, b), good)])
        self.assertEqual(codes(probs), ["R7.4"], probs)

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    def test_choice_question_shown(self):
        """choice 题的 shown 与 compare_choice 比较：正确选项的数值。"""
        q = choice_q(["20", "30", "40", "50"], 1)
        q["explanation"] = "30 = 5×6"
        self.assertEqual(call_problems(self, ing_lib.check_shown, q, [("5*6", "5×6")]), [])
        self.assertEqual(codes(call_problems(self, ing_lib.check_shown, q, [("5*7", "5×6")])), ["R7.4"])


# ---- 真实数据与设计文档示例 -----------------------------------------------------------------------

class TestP19RealData(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    def test_existing_numeric_questions_with_verify(self):
        """data/questions.json 中带 verify 的 numeric 题抽 200 道（固定种子）：全部通过，
        除非命中“verify 是字面量 / 引用 answer”这类更严的规范，此时报 R7.5 且与 ing_lib 的判定一致。"""
        with open(os.path.join(ROOT, "data", "questions.json"), encoding="utf-8") as f:
            qs = json.load(f)
        pool = [q for q in qs if q.get("type") == "numeric" and isinstance(q.get("verify"), str) and q["verify"].strip()]
        self.assertGreater(len(pool), 200)
        sample = random.Random(20240601).sample(pool, 200)
        for q in sample:
            probs = call_problems(self, ing_lib.check_verify, q)
            strict = ing_lib.verify_literal_kind(q["verify"]) is not None or ing_lib.verify_references_answer(q["verify"])
            if strict:
                self.assertTrue(probs and all(p.code == "R7.5" for p in probs), (q["id"], probs))
            else:
                self.assertEqual(probs, [], (q["id"], q["verify"]))

    # Feature: draft-nodes-ingestion, Property 19: verify 规范与算式展示
    def test_design_examples_pass(self):
        """design 7.4 / q1 的 verify 写法：构造最小 numeric / choice 题，check_verify 通过。"""
        v1 = '"S=%st，0≤t≤%s" % (Fraction(1,2)*6*2, Fraction(8,2))'
        v2 = '"存在，P(%s,0)" % Fraction(4**2-2**2, 2*4)'
        v3 = "[80, 180-2*80]"
        v4 = "solve2(2,-1,3,1,-1,0)"
        v5 = "[isqrt(5**2-3**2), 3]"
        for v in (v1, v2, v3, v4, v5):
            self.assertIsNone(ing_lib.verify_literal_kind(v), v)       # 含运算 / 调用，不是纯字面量
            self.assertFalse(ing_lib.verify_references_answer(v), v)
        cases = [
            choice_q(["S=3t，0≤t≤4", "S=6t，0≤t≤4", "S=6t，0≤t≤8", "S=12t，0≤t≤4"], 1, v1),
            choice_q(["不存在", "存在，P(3,0)", "存在，P(3/2,0)", "存在，P(2,0)"], 2, v2),
            numeric_q("80，20", v3),
            numeric_q("3，3", v4),
            numeric_q("4，3", v5),
        ]
        for q in cases:
            with self.subTest(verify=q["verify"]):
                self.assertEqual(call_problems(self, ing_lib.check_verify, q), [])
        # 把同样的 verify 换成不一致的答案，则报 R7.1
        self.assertEqual(codes(ing_lib.check_verify(numeric_q("80，100", v3))), ["R7.1"])
        self.assertEqual(codes(ing_lib.check_verify(numeric_q("3，4", v4))), ["R7.1"])
        # 最简的纯字面量写法才是被拒绝的
        self.assertEqual(codes(ing_lib.check_verify(numeric_q("80，20", "[80, 20]"))), ["R7.5"])


if __name__ == "__main__":
    unittest.main()
