"""Property 20：复核范围、比较与日志更新（Requirement 7.6、7.7、7.8）。

(a) 复核范围恰为 id 匹配且（无 verify 或 advanced）的 numeric / choice / short 题；
(b) numeric 的等价判断：顺序、分数与小数写法、无序多值；不等价判不一致；
(c) 第 F 轮日志更新：执行一次或两次结果相同；已有轮次与顶层键不变；“F：”开头的轮次恰有一条。
"""
import os
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402
import copy
import re
from fractions import Fraction

import ing_review  # noqa: E402
import second_pass  # noqa: E402

TYPES = ["numeric", "choice", "short", "self"]
DIFFS = ["basic", "standard", "advanced"]


@st.composite
def questions(draw):
    qid = "cnm_%03d_q%d" % (draw(st.integers(300, 330)), draw(st.integers(1, 4)))
    q = {"id": qid, "type": draw(st.sampled_from(TYPES)), "difficulty": draw(st.sampled_from(DIFFS)),
         "answer": "1"}
    if draw(st.booleans()):
        q["verify"] = "1"
    return q


class TestP20SecondPass(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 20: 复核范围、比较与日志更新
    @settings(max_examples=100, deadline=None, database=None)
    @given(q=questions(), pattern=st.sampled_from(["^cnm_3", "_q1$", "cnm_0", "cnm_31[0-9]"]))
    def test_scope_is_id_match_and_risky(self, q, pattern):
        keep = second_pass.only_filter(pattern)
        risky = q["type"] in ("numeric", "choice", "short") and (not q.get("verify") or q["difficulty"] == "advanced")
        self.assertEqual(second_pass.is_risky(q), risky)
        self.assertEqual(bool(keep(q)), bool(re.search(pattern, q["id"])) and risky)

    # Feature: draft-nodes-ingestion, Property 20: 复核范围、比较与日志更新
    @settings(max_examples=100, deadline=None, database=None)
    @given(p=st.integers(-30, 30), d=st.integers(1, 12), other=st.integers(-30, 30))
    def test_numeric_equivalence(self, p, d, other):
        val = Fraction(p, d)
        q = {"answer": "%d/%d" % (p, d)}
        self.assertTrue(second_pass.same_numeric(q, "%d/%d" % (val.numerator, val.denominator)))
        self.assertTrue(second_pass.same_numeric(q, str(Fraction(p * 2, d * 2))))
        if Fraction(other, 1) != val:
            self.assertFalse(second_pass.same_numeric(q, str(other)))

    # Feature: draft-nodes-ingestion, Property 20: 复核范围、比较与日志更新
    @settings(max_examples=100, deadline=None, database=None)
    @given(a=st.integers(1, 50), b=st.integers(51, 99))
    def test_unordered_multi_answer(self, a, b):
        q_ord = {"answer": "%d，%d" % (a, b)}
        q_un = {"answer": "%d，%d" % (a, b), "unordered": True}
        self.assertTrue(second_pass.same_numeric(q_un, "%d，%d" % (b, a)))
        self.assertFalse(second_pass.same_numeric(q_ord, "%d，%d" % (b, a)))

    # Feature: draft-nodes-ingestion, Property 20: 复核范围、比较与日志更新
    @settings(max_examples=100, deadline=None, database=None)
    @given(n_passes=st.integers(0, 4), old_f=st.booleans(), checked=st.integers(0, 30))
    def test_round_update_is_idempotent_and_additive(self, n_passes, old_f, checked):
        passes = [{"name": "%s：轮次" % c, "questions": 1} for c in "ABCDE"[:n_passes]]
        log = {"method": "m", "caveats": "c", "passes": passes, "checked": 9, "second_pass_mismatch": []}
        if old_f:
            passes.append({"name": "F：旧的一轮", "questions": 2})
        rnd = {"name": "F：中考方法型节点题独立复核", "questions": 24, "disagreements": 0}
        log_before = copy.deepcopy(log)
        once = ing_review.apply_round(log, rnd, checked, [])
        twice = ing_review.apply_round(once, rnd, checked, [])
        self.assertEqual(once, twice)
        ing_review.assert_additive(log, once)
        f_rounds = [p for p in once["passes"] if str(p.get("name", "")).startswith("F：")]
        self.assertEqual(len(f_rounds), 1)
        self.assertEqual(f_rounds[0], rnd)
        self.assertEqual(once["method_nodes_checked"], checked)
        self.assertEqual(once["method_nodes_adjudicated"], [])
        self.assertEqual(log, log_before)                              # 入参不被修改


if __name__ == "__main__":
    unittest.main()
