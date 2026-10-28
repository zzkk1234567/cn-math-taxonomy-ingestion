"""Property 10：除白名单外的数据逐对象相等，账目恒等（Requirement 1.4、3.9、4.3、8.8、13.1–13.4）。

基线 = 随机小世界；候选 = 基线 + 白名单内的新增（新节点随机插入数组、新边与新题追加在末尾）。
(a) 白名单内的增加：diff_worlds 无问题，新增数量与账目一致；
(b) 白名单外的改动（删除已有 topic、改已有 topic 的字段、多出一个 topic）：diff_worlds 报告问题。
"""
import os
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402


@st.composite
def interleave(draw, base, extra):
    """把 extra 逐个插入 base 的随机位置，base 内部的相对顺序不变。"""
    out = list(base)
    for item in extra:
        out.insert(draw(st.integers(0, len(out))), item)
    return out


@st.composite
def worlds(draw):
    n = draw(st.integers(1, 6))
    ids = ["cnm_%03d" % i for i in range(1, n + 1)]
    base_topics = [{"id": t, "name": "名" + t, "grade": 8, "semester": "上",
                    "chapter": "八上 第一章 测试 1.1", "standards": []} for t in ids]
    all_pairs = [(a, b) for a in ids for b in ids if a != b]
    pairs = draw(st.lists(st.sampled_from(all_pairs), unique=True, max_size=8)) if all_pairs else []
    base_deps = [{"topicId": a, "prerequisiteId": b, "strength": draw(st.sampled_from(["hard", "soft"])),
                  "reason": "理由" + a + b} for a, b in pairs]
    base_qs = [{"id": t + "_q1", "topicId": t, "prompt": "题"} for t in ids]
    base = {"topics": base_topics, "dependencies": base_deps, "questions": base_qs}

    m = draw(st.integers(0, 3))
    new_ids = ["cnm_9%02d" % i for i in range(1, m + 1)]
    new_topics = [{"id": t, "name": "新" + t, "grade": 8, "semester": "下",
                   "chapter": "八下 第二章 新章 1.1", "standards": []} for t in new_ids]
    topics_c = draw(interleave(base_topics, new_topics))

    pool = [(a, b) for a in ids + new_ids for b in ids + new_ids
            if a != b and (a, b) not in set(pairs) and (a in new_ids or b in new_ids)]
    e = draw(st.integers(0, min(3, len(pool))))
    chosen = draw(st.lists(st.sampled_from(pool), unique=True, min_size=e, max_size=e)) if pool else []
    new_deps = [{"topicId": a, "prerequisiteId": b, "strength": "hard", "reason": "新理由" + a + b}
                for a, b in chosen]

    q = draw(st.integers(0, 3))
    qtopics = draw(st.lists(st.sampled_from(ids + new_ids), min_size=q, max_size=q)) if q else []
    new_qs = [{"id": "%s_x%d" % (t, i), "topicId": t, "prompt": "新题"} for i, t in enumerate(qtopics)]

    cand = {"topics": topics_c, "dependencies": base["dependencies"] + new_deps,
            "questions": base_qs + new_qs}
    return base, cand, m, len(new_deps), len(new_qs)


class TestP10Diff(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 10: 除白名单外的数据逐对象相等，账目恒等
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_whitelisted_additions_pass(self, w):
        base, cand, m, e, q = w
        allowed = ing_lib.make_allowed(n_topics=m, n_edges=e, n_questions=q, modified={}, may_move=())
        r = ing_lib.diff_worlds(base, cand, allowed)
        self.assertTrue(r.ok, [str(p) for p in r.problems])
        self.assertEqual(len(r.added["topics"]), m)
        self.assertEqual(len(r.added["dependencies"]), e)
        self.assertEqual(len(r.added["questions"]), q)
        self.assertEqual(r.removed, {"topics": [], "dependencies": [], "questions": []})
        self.assertEqual(r.modified, {"topics": {}, "dependencies": {}, "questions": {}})
        # 账目：候选的总数 = 基线 + 新增
        self.assertEqual(len(cand["topics"]), len(base["topics"]) + m)
        self.assertEqual(len(cand["dependencies"]), len(base["dependencies"]) + e)
        self.assertEqual(len(cand["questions"]), len(base["questions"]) + q)

    # Feature: draft-nodes-ingestion, Property 10: 除白名单外的数据逐对象相等，账目恒等
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds(), kind=st.sampled_from(["delete", "rename", "extra"]))
    def test_out_of_whitelist_changes_are_reported(self, w, kind):
        base, cand, m, e, q = w
        allowed = ing_lib.make_allowed(n_topics=m, n_edges=e, n_questions=q, modified={}, may_move=())
        bad = {k: list(v) for k, v in cand.items()}
        if kind == "delete":
            bad["topics"] = bad["topics"][1:]
        elif kind == "rename":
            idx = next(i for i, t in enumerate(bad["topics"]) if t["id"] in {x["id"] for x in base["topics"]})
            bad["topics"][idx] = dict(bad["topics"][idx], name="被改名")
        else:
            bad["topics"] = bad["topics"] + [{"id": "cnm_999", "name": "多出", "grade": 8, "semester": "上",
                                              "chapter": "八上 第一章 测试 1.1", "standards": []}]
        r = ing_lib.diff_worlds(base, bad, allowed)
        self.assertFalse(r.ok, kind)
        self.assertTrue(r.problems, kind)


if __name__ == "__main__":
    unittest.main()