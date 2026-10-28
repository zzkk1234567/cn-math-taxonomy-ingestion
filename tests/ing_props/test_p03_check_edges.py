"""Property 3：ing_lib.check_edges / check_nodes 的位置检查与册次检查完备。

*对任意*边集、任意布局和任意节点册次，check_edges 报告的违规集合恰好等于
{边 : 先修数组下标 >= 本点下标} 与 {边 : volume_rank(先修) > volume_rank(本点)} 的并；
所有违规一次报完，每条包含先修 id、本点 id、两端 grade 与 semester；
check_nodes 对 grade 不在 {7,8,9}、semester 不在 {上,下}、rank 小于某个先修的节点逐个报告。

Validates: Requirements 2.1, 2.2, 2.5, 2.6, 3.8
"""
import copy
import os
import re
import sys
import tempfile
import unittest
from collections import Counter

sys.dont_write_bytecode = True
# 不在仓库内生成 .hypothesis/ 缓存目录
os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY",
                      os.path.join(tempfile.gettempdir(), "ing_hypothesis"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                os.pardir, os.pardir, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402

SEMESTERS = ["上", "下"]
GRADES = st.integers(7, 9)
VOL = st.tuples(GRADES, st.sampled_from(SEMESTERS))
DANGLING = ["cnm_900", "cnm_901", "cnm_902"]      # 永远不在 topics 里的 id
STRENGTHS = st.sampled_from(["hard", "soft"])


# ---- 独立的参考实现（不调用 ing_lib / validate）--------------------------------

def ref_rank(t):
    """册次序号；grade 不是（非 bool 的）整数时为 None。"""
    g = t.get("grade")
    if isinstance(g, bool) or not isinstance(g, int):
        return None
    return g * 2 + (1 if t.get("semester") == "下" else 0)


def end_token(t):
    """消息里应出现的“某一端”描述：id(grade=…, semester=…"""
    return "%s(grade=%r, semester=%r" % (t["id"], t.get("grade"), t.get("semester"))


def ref_edge_violations(topics, edges):
    """参考：Counter{(code, 本点, 先修): 次数}。端点不在 topics 里的边跳过。"""
    pos, byid = {}, {}
    for i, t in enumerate(topics):
        pos.setdefault(t["id"], i)
        byid.setdefault(t["id"], t)
    out = Counter()
    for e in edges:
        a, b = e["topicId"], e["prerequisiteId"]
        if a not in byid or b not in byid:
            continue
        if pos[b] >= pos[a]:
            out[("R3.8", a, b)] += 1
        ra, rb = ref_rank(byid[a]), ref_rank(byid[b])
        if ra is None or rb is None or rb > ra:
            out[("R2.2", a, b)] += 1
    return out


def topic(tid, g, s):
    return {"id": tid, "name": "n_" + tid, "grade": g, "semester": s}


def edge(a, b, strength="hard"):
    return {"topicId": a, "prerequisiteId": b, "strength": strength, "reason": "测试用的理由文字"}


@st.composite
def worlds(draw, grade_st=GRADES, max_topics=8):
    """随机 topics 数组（id 唯一、顺序随机）+ 随机边集（可含自环、重复边、悬空端点）。"""
    n = draw(st.integers(0, max_topics))
    nums = draw(st.lists(st.integers(0, 899), min_size=n, max_size=n, unique=True))
    ids = ["cnm_%03d" % k for k in nums]
    topics = [topic(i, draw(grade_st), draw(st.sampled_from(SEMESTERS))) for i in ids]
    pool = ids + DANGLING
    pairs = draw(st.lists(st.tuples(st.sampled_from(pool), st.sampled_from(pool), STRENGTHS),
                          max_size=20))
    return topics, [edge(a, b, s) for a, b, s in pairs]


def assert_edge_problems(tc, topics, edges, probs):
    byid = {t["id"]: t for t in topics}
    tc.assertIsInstance(probs, list)
    for p in probs:
        tc.assertIsInstance(p, ing_lib.Problem)
    expect = ref_edge_violations(topics, edges)
    actual = Counter()
    by_key = {}
    for p in probs:
        a, b = [x.strip() for x in p.where.split("←")]
        actual[(p.code, a, b)] += 1
        by_key.setdefault((p.code, a, b), []).append(p)
    # 违规集合完全一致，每条违规恰一个 Problem（重复边各算一条）
    tc.assertEqual(actual, expect, probs)
    # 每条消息含先修 id、本点 id、两端 grade 与 semester
    for (code, a, b), plist in by_key.items():
        for p in plist:
            for t in (byid[a], byid[b]):
                tc.assertIn(end_token(t), p.message)
            tc.assertIn(a, p.message)
            tc.assertIn(b, p.message)


class TestP03CheckEdges(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 3: 位置检查与册次检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_check_edges_matches_reference(self, w):
        """违规集合 = 位置违规 ∪ 册次违规，不漏报、不冤报、一次报全；消息含两端信息。"""
        topics, edges = w
        probs = ing_lib.check_edges(topics, edges)
        assert_edge_problems(self, topics, edges, probs)

    # Feature: draft-nodes-ingestion, Property 3: 位置检查与册次检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds(grade_st=st.one_of(st.integers(1, 12),
                                       st.sampled_from([None, True, "8", 8.0]))))
    def test_check_edges_any_grade_values(self, w):
        """grade 超出 7–9 或不是整数时仍与参考一致（不是整数的册次按 R2.2 报告，不抛异常）。"""
        topics, edges = w
        probs = ing_lib.check_edges(topics, edges)
        assert_edge_problems(self, topics, edges, probs)

    # Feature: draft-nodes-ingestion, Property 3: 位置检查与册次检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(vols=st.lists(VOL, max_size=8), data=st.data())
    def test_compliant_world_has_no_problems(self, vols, data):
        """按册次升序排列、边只指向更靠前的点：无违规返回空列表；整体同册也合规。"""
        vols = sorted(vols, key=lambda v: v[0] * 2 + (v[1] == "下"))
        if data.draw(st.booleans()) and vols:
            vols = [vols[0]] * len(vols)                   # 全部同册
        topics = [topic("cnm_%03d" % i, g, s) for i, (g, s) in enumerate(vols)]
        pairs = [(i, j) for i in range(len(topics)) for j in range(i)]
        chosen = data.draw(st.lists(st.sampled_from(pairs), max_size=15)) if pairs else []
        edges = [edge(topics[i]["id"], topics[j]["id"]) for i, j in chosen]
        self.assertEqual(ing_lib.check_edges(topics, edges), [])
        ids = [t["id"] for t in topics]
        self.assertEqual(ing_lib.check_nodes(topics, edges, ids), [])

    # Feature: draft-nodes-ingestion, Property 3: 位置检查与册次检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_edges_checker_does_not_mutate_inputs(self, w):
        """check_edges 不修改入参（深拷贝比较）。"""
        topics, edges = w
        t0, e0 = copy.deepcopy(topics), copy.deepcopy(edges)
        ing_lib.check_edges(topics, edges)
        self.assertEqual(topics, t0)
        self.assertEqual(edges, e0)

    # Feature: draft-nodes-ingestion, Property 3: 位置检查与册次检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds(), data=st.data())
    def test_dangling_edges_are_skipped(self, w, data):
        """端点不在 topics 里的边被跳过：不崩溃、不产生 Problem，也不影响其余边的结果。"""
        topics, edges = w
        ids = [t["id"] for t in topics]
        pairs = data.draw(st.lists(
            st.one_of(st.tuples(st.sampled_from(DANGLING), st.sampled_from(DANGLING + ids)),
                      st.tuples(st.sampled_from(ids or DANGLING), st.sampled_from(DANGLING))),
            min_size=1, max_size=6))
        dangling = [edge(a, b) for a, b in pairs]
        self.assertEqual(ing_lib.check_edges(topics, dangling), [])
        base = ing_lib.check_edges(topics, edges)
        mixed = ing_lib.check_edges(topics, dangling + edges + dangling)
        self.assertEqual(Counter(map(repr, mixed)), Counter(map(repr, base)))


# ---- check_nodes ---------------------------------------------------------------

def ref_node_problems(topics, edges, node_ids, expected):
    """参考：Counter{(节点 id, 种类, 先修 id 或 None): 次数}。"""
    byid = {}
    for t in topics:
        byid.setdefault(t["id"], t)
    pre = {}
    for e in edges:
        pre.setdefault(e["topicId"], []).append(e["prerequisiteId"])
    out = Counter()
    for nid in node_ids:
        t = byid.get(nid)
        if t is None:
            out[(nid, "missing", None)] += 1
            continue
        g, s = t.get("grade"), t.get("semester")
        grade_ok = type(g) is int and g in (7, 8, 9)
        sem_ok = s in SEMESTERS
        if not grade_ok:
            out[(nid, "grade", None)] += 1
        if not sem_ok:
            out[(nid, "semester", None)] += 1
        if expected and nid in expected and (g, s) != tuple(expected[nid]):
            out[(nid, "expected", None)] += 1
        if not (grade_ok and sem_ok):
            continue
        r = ref_rank(t)
        for p in pre.get(nid, ()):
            tp = byid.get(p)
            if tp is None:
                continue
            rp = ref_rank(tp)
            if rp is None:
                out[(nid, "prereq_nonint", p)] += 1
            elif rp > r:
                out[(nid, "conflict", p)] += 1
    return out


PREREQ_RE = re.compile(r"先修 (cnm_\d{3})\(")


def classify(p):
    m = p.message
    if "不在 topics 中" in m:
        return (p.where, "missing", None)
    if "的 grade 不是整数" in m:
        return (p.where, "prereq_nonint", PREREQ_RE.search(m).group(1))
    if "节点册次低于先修" in m:
        return (p.where, "conflict", PREREQ_RE.search(m).group(1))
    if "grade 必须是" in m:
        return (p.where, "grade", None)
    if "semester 必须" in m:
        return (p.where, "semester", None)
    if "册次应为" in m:
        return (p.where, "expected", None)
    raise AssertionError("无法归类的 Problem：%r" % (p,))


node_grade = st.one_of(GRADES, GRADES, st.integers(1, 12), st.sampled_from([None, True, 8.0, "8"]))
node_sem = st.one_of(st.sampled_from(SEMESTERS), st.sampled_from(SEMESTERS),
                     st.sampled_from(["全", "", None]))


@st.composite
def node_worlds(draw):
    n = draw(st.integers(0, 7))
    nums = draw(st.lists(st.integers(0, 899), min_size=n, max_size=n, unique=True))
    ids = ["cnm_%03d" % k for k in nums]
    topics = [topic(i, draw(node_grade), draw(node_sem)) for i in ids]
    pool = ids + DANGLING
    pairs = draw(st.lists(st.tuples(st.sampled_from(pool), st.sampled_from(pool)), max_size=20))
    edges = [edge(a, b) for a, b in pairs]
    node_ids = draw(st.lists(st.sampled_from(pool), unique=True, max_size=len(pool)))
    expected = None
    if draw(st.booleans()):
        expected = {}
        for nid in draw(st.lists(st.sampled_from(pool), unique=True, max_size=len(pool))):
            real = next((t for t in topics if t["id"] == nid), None)
            if real is not None and draw(st.booleans()):
                expected[nid] = (real["grade"], real["semester"])      # 与实际一致，不应报
            else:
                expected[nid] = draw(VOL)
    return topics, edges, node_ids, expected


class TestP03CheckNodes(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 3: 位置检查与册次检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=node_worlds())
    def test_check_nodes_matches_reference(self, w):
        """grade 非法、semester 非法、节点册次低于某先修、与 expected_volumes 不符：逐个报出且不冤报。"""
        topics, edges, node_ids, expected = w
        probs = ing_lib.check_nodes(topics, edges, node_ids, expected)
        self.assertIsInstance(probs, list)
        for p in probs:
            self.assertIsInstance(p, ing_lib.Problem)
            self.assertEqual(p.code, "R2.6")
        self.assertEqual(Counter(classify(p) for p in probs),
                         ref_node_problems(topics, edges, node_ids, expected), probs)

    # Feature: draft-nodes-ingestion, Property 3: 位置检查与册次检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=node_worlds())
    def test_check_nodes_conflict_message_has_both_ends(self, w):
        """节点册次低于先修的报告：含节点与先修各自的 id、grade、semester。"""
        topics, edges, node_ids, expected = w
        byid = {}
        for t in topics:
            byid.setdefault(t["id"], t)
        for p in ing_lib.check_nodes(topics, edges, node_ids, expected):
            kind, pid = classify(p)[1:]
            if kind == "conflict":
                self.assertIn(end_token(byid[p.where]), p.message)
                self.assertIn(end_token(byid[pid]), p.message)
            elif kind in ("grade", "semester", "expected"):
                # 节点 id 在 Problem.where，消息里带该节点自己的 grade 与 semester
                t = byid[p.where]
                self.assertIn("grade=%r, semester=%r" % (t["grade"], t["semester"]), p.message)

    # Feature: draft-nodes-ingestion, Property 3: 位置检查与册次检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=node_worlds())
    def test_expected_volumes_only_reports_mismatch(self, w):
        """expected_volumes 指定时，与之不符才报；不指定或相符不报“册次应为”。"""
        topics, edges, node_ids, expected = w
        none_kinds = [classify(p)[1] for p in ing_lib.check_nodes(topics, edges, node_ids)]
        self.assertNotIn("expected", none_kinds)
        byid = {}
        for t in topics:
            byid.setdefault(t["id"], t)
        matching = {n: (byid[n]["grade"], byid[n]["semester"]) for n in node_ids if n in byid}
        same_kinds = [classify(p)[1] for p in ing_lib.check_nodes(topics, edges, node_ids, matching)]
        self.assertNotIn("expected", same_kinds)
        self.assertEqual(Counter(none_kinds), Counter(same_kinds))

    # Feature: draft-nodes-ingestion, Property 3: 位置检查与册次检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=node_worlds())
    def test_check_nodes_does_not_mutate_inputs(self, w):
        """check_nodes 不抛异常也不修改入参（深拷贝比较）。"""
        topics, edges, node_ids, expected = w
        snapshot = copy.deepcopy((topics, edges, node_ids, expected))
        ing_lib.check_nodes(topics, edges, node_ids, expected)
        self.assertEqual((topics, edges, node_ids, expected), snapshot)


if __name__ == "__main__":
    unittest.main()
