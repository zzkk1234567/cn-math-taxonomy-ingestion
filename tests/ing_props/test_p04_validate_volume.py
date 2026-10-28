"""Property 4：validate.py 初中数学册次规则的变形性质。

Validates: Requirements 2.7
"""
import os
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
# 不在仓库内生成 .hypothesis/ 缓存目录
os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY",
                      os.path.join(tempfile.gettempdir(), "ing_hypothesis"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                os.pardir, os.pardir, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import validate  # noqa: E402

VOLUME_MARK = "初中数学先修册次更晚"
SEMESTERS = ["上", "下"]

junior_vol = st.tuples(st.integers(7, 9), st.sampled_from(SEMESTERS))
non_junior_vol = st.tuples(
    st.one_of(st.integers(1, 6), st.integers(10, 12)), st.sampled_from(SEMESTERS))
other_prefix = st.sampled_from(["cne_", "cnc_", "cnp_"])


def rank(vol):
    return vol[0] * 2 + (1 if vol[1] == "下" else 0)


def topic(tid, vol):
    return {"id": tid, "grade": vol[0], "semester": vol[1]}


def edge(a, b):
    return {"topicId": a, "prerequisiteId": b, "strength": "hard", "reason": "测试理由"}


def run_check(topics, edges):
    """隔离 validate 的全局错误列表，返回本次调用产生的错误。"""
    validate.errors[:] = []
    validate.warnings[:] = []
    try:
        validate.check_deps(edges, {t["id"]: t for t in topics})
        return list(validate.errors)
    finally:
        validate.errors[:] = []
        validate.warnings[:] = []


def volume_errors(errs):
    return [e for e in errs if VOLUME_MARK in e]


class TestP04ValidateVolume(unittest.TestCase):
    def setUp(self):
        validate.errors[:] = []

    def tearDown(self):
        validate.errors[:] = []

    # Feature: draft-nodes-ingestion, Property 4: validate.py 初中数学册次规则的变形性质
    @settings(max_examples=100, deadline=None, database=None)
    @given(va=junior_vol, vb=junior_vol)
    def test_single_edge_error_iff_prereq_later(self, va, vb):
        """先修册次晚于本点：恰好 1 条错误且文本含 id、grade、semester；否则无错误。"""
        a, b = "cnm_a", "cnm_b"
        errs = run_check([topic(a, va), topic(b, vb)], [edge(a, b)])
        if rank(vb) > rank(va):
            self.assertEqual(len(errs), 1, errs)
            msg = errs[0]
            self.assertIn(VOLUME_MARK, msg)
            for s in (a, b, "%d%s" % va, "%d%s" % vb):
                self.assertIn(s, msg)
        else:
            self.assertEqual(errs, [])

    # Feature: draft-nodes-ingestion, Property 4: validate.py 初中数学册次规则的变形性质
    @settings(max_examples=100, deadline=None, database=None)
    @given(va=junior_vol, vb=junior_vol)
    def test_swap_ends_flips_inequality(self, va, vb):
        """交换两端：不等号翻转；册次相同则两个方向都不报错。"""
        a, b = "cnm_a", "cnm_b"
        topics = [topic(a, va), topic(b, vb)]
        fwd = len(volume_errors(run_check(topics, [edge(a, b)])))
        rev = len(volume_errors(run_check(topics, [edge(b, a)])))
        self.assertEqual(fwd, 1 if rank(vb) > rank(va) else 0)
        self.assertEqual(rev, 1 if rank(va) > rank(vb) else 0)
        if rank(va) == rank(vb):
            self.assertEqual((fwd, rev), (0, 0))
        else:
            self.assertEqual(fwd + rev, 1)

    # Feature: draft-nodes-ingestion, Property 4: validate.py 初中数学册次规则的变形性质
    @settings(max_examples=100, deadline=None, database=None)
    @given(va=junior_vol, vb=junior_vol, data=st.data())
    def test_shift_preserves_outcome(self, va, vb, data):
        """两端整体平移若干年级（仍在 7–9 内）：是否报错不变。"""
        lo = 7 - min(va[0], vb[0])
        hi = 9 - max(va[0], vb[0])
        delta = data.draw(st.integers(lo, hi))
        sa = (va[0] + delta, va[1])
        sb = (vb[0] + delta, vb[1])
        a, b = "cnm_a", "cnm_b"
        before = run_check([topic(a, va), topic(b, vb)], [edge(a, b)])
        after = run_check([topic(a, sa), topic(b, sb)], [edge(a, b)])
        self.assertEqual(len(before), len(after))
        self.assertEqual(len(after), 1 if rank(sb) > rank(sa) else 0)

    # Feature: draft-nodes-ingestion, Property 4: validate.py 初中数学册次规则的变形性质
    @settings(max_examples=100, deadline=None, database=None)
    @given(vols=st.lists(junior_vol, min_size=2, max_size=6), data=st.data())
    def test_error_count_equals_violating_edges(self, vols, data):
        """多条边混合：错误条数 = 违规边数；每条错误都含对应边的信息。"""
        ids = ["cnm_%d" % i for i in range(len(vols))]
        topics = [topic(i, v) for i, v in zip(ids, vols)]
        pairs = [(i, j) for i in range(len(ids)) for j in range(len(ids)) if i != j]
        chosen = data.draw(st.lists(st.sampled_from(pairs), unique=True, max_size=len(pairs)))
        edges = [edge(ids[i], ids[j]) for i, j in chosen]
        bad = [(i, j) for i, j in chosen if rank(vols[j]) > rank(vols[i])]
        errs = run_check(topics, edges)
        self.assertEqual(len(errs), len(bad), errs)
        self.assertEqual(len(volume_errors(errs)), len(bad))
        for i, j in bad:
            tag = "%s(%d%s) 依赖 %s(%d%s)" % (ids[i], vols[i][0], vols[i][1],
                                            ids[j], vols[j][0], vols[j][1])
            self.assertTrue(any(tag in e for e in errs), (tag, errs))

    # Feature: draft-nodes-ingestion, Property 4: validate.py 初中数学册次规则的变形性质
    @settings(max_examples=100, deadline=None, database=None)
    @given(va=st.one_of(junior_vol, non_junior_vol), vb=st.one_of(junior_vol, non_junior_vol),
           data=st.data())
    def test_non_junior_math_never_triggers(self, va, vb, data):
        """只要有一端不是初中数学（小学/高中数学），册次规则不触发。"""
        if 7 <= va[0] <= 9 and 7 <= vb[0] <= 9:
            va = data.draw(non_junior_vol)
        a, b = "cnm_a", "cnm_b"
        errs = run_check([topic(a, va), topic(b, vb)], [edge(a, b)])
        self.assertEqual(volume_errors(errs), [])
        self.assertEqual(errs, [])

    # Feature: draft-nodes-ingestion, Property 4: validate.py 初中数学册次规则的变形性质
    @settings(max_examples=100, deadline=None, database=None)
    @given(va=junior_vol, vb=junior_vol, prefix=other_prefix, math_is_prereq=st.booleans())
    def test_other_subject_end_never_triggers(self, va, vb, prefix, math_is_prereq):
        """一端是英语/语文/物理 id：不触发数学册次规则（可有跨学科错误，但无册次错误）。"""
        a, b = "cnm_a", prefix + "b"
        if math_is_prereq:
            a, b = b, a
        topics = [topic(a, va), topic(b, vb)]
        errs = run_check(topics, [edge(a, b)])
        self.assertEqual(volume_errors(errs), [])


if __name__ == "__main__":
    unittest.main()
