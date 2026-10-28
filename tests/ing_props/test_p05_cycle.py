"""Property 5：环检测既不漏也不冤。

被测：ing_lib.check_cycle(topics, edges) 与 ing_lib.format_cycle（内部调用 validate.find_cycle）。
方向约定：边 {"topicId": a, "prerequisiteId": b} 表示 a 依赖 b；find_cycle 沿“本点 → 先修”走，
所以报告里相邻两点 (x, y) 对应一条 topicId=x、prerequisiteId=y 的边。
参考实现用 Kahn 拓扑排序，不复用 validate.find_cycle。

Validates: Requirements 4.4
"""
import copy
import json
import os
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
# 不在仓库内生成 .hypothesis/ 缓存目录
os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY",
                      os.path.join(tempfile.gettempdir(), "ing_hypothesis"))
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import assume, given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402

PREFIX = "依赖图存在环："
SEP = " → "
CODE = "R4.4"


# ---- 独立参考实现 -----------------------------------------------------------------

def reference_has_cycle(topics, edges):
    """Kahn 拓扑排序：只看两端都在 topics 里的边；自环算环。"""
    ids = {t["id"] for t in topics}
    out = {i: [] for i in ids}
    indeg = {i: 0 for i in ids}
    for e in edges:
        a, b = e["topicId"], e["prerequisiteId"]
        if a in ids and b in ids:
            out[b].append(a)          # 先修 b 先于本点 a
            indeg[a] += 1
    queue = [i for i in ids if indeg[i] == 0]
    done = 0
    while queue:
        n = queue.pop()
        done += 1
        for m in out[n]:
            indeg[m] -= 1
            if indeg[m] == 0:
                queue.append(m)
    return done < len(ids)


def reachable_prereqs(edges, start):
    """沿“本点 → 先修”能到达的全部节点（不含 start 本身，除非图里有环回到它）。"""
    adj = {}
    for e in edges:
        adj.setdefault(e["topicId"], set()).add(e["prerequisiteId"])
    seen, stack = set(), list(adj.get(start, ()))
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        stack.extend(adj.get(n, ()))
    return seen


def expected_names(topics):
    """与 format_cycle 的约定一致：每个 id 取第一个非空名称。"""
    names = {}
    for t in topics:
        if t.get("name"):
            names.setdefault(t["id"], t["name"])
    return names


def parse_report(message, names):
    """从 Problem.message 里取出节点序列，并同时断言每一项的显示格式（有名称 id(名称)，缺名称只写 id）。"""
    assert message.startswith(PREFIX), message
    items = message[len(PREFIX):].split(SEP)
    seq = []
    for item in items:
        if "(" in item:
            tid, rest = item.split("(", 1)
            assert rest.endswith(")"), item
            assert names.get(tid) == rest[:-1], (item, names.get(tid))
        else:
            tid = item
            assert tid not in names, ("有名称却只写了 id", item)
        seq.append(tid)
    return seq


# ---- 生成器 -----------------------------------------------------------------------

name_text = st.text(alphabet="甲乙丙丁戊己庚辛壬癸角线圆", min_size=1, max_size=4)
# 名称：缺失（不写 name 键）、None、空串、正常名称
name_choice = st.one_of(st.just(None), st.just(""), name_text, name_text)


def make_topics(n, names):
    topics = []
    for i in range(n):
        t = {"id": "n%d" % i}
        nm = names[i]
        if nm is not None:
            t["name"] = nm
        topics.append(t)
    return topics


def make_edge(a, b, strength="hard"):
    return {"topicId": a, "prerequisiteId": b, "strength": strength, "reason": "测试理由"}


@st.composite
def random_graphs(draw):
    """随机有向图：含自环、悬空端点、重复边、多个连通分量（节点多、边稀疏时自然出现）。"""
    n = draw(st.integers(0, 10))
    names = draw(st.lists(name_choice, min_size=n, max_size=n))
    topics = make_topics(n, names)
    pool = ["n%d" % i for i in range(n)] + ["x0", "x1"]      # x* 是悬空端点
    edges = []
    if pool:
        pairs = draw(st.lists(st.tuples(st.sampled_from(pool), st.sampled_from(pool)),
                              max_size=14))
        for a, b in pairs:
            edges.append(make_edge(a, b, draw(st.sampled_from(["hard", "soft"]))))
        if edges and draw(st.booleans()):                   # 重复边
            edges.append(copy.deepcopy(draw(st.sampled_from(edges))))
    return topics, edges


@st.composite
def random_dags(draw, min_edges=0):
    """按随机拓扑序生成 DAG；仍带悬空端点与重复边。返回 (topics, edges)。"""
    n = draw(st.integers(2, 10))
    names = draw(st.lists(name_choice, min_size=n, max_size=n))
    topics = make_topics(n, names)
    order = draw(st.permutations(["n%d" % i for i in range(n)]))
    rank = {t: r for r, t in enumerate(order)}
    pairs = draw(st.lists(st.tuples(st.sampled_from(order), st.sampled_from(order)),
                          min_size=min_edges, max_size=16))
    edges = []
    for a, b in pairs:
        if rank[a] == rank[b]:
            continue
        hi, lo = (a, b) if rank[a] > rank[b] else (b, a)    # 靠后的依赖靠前的
        edges.append(make_edge(hi, lo, draw(st.sampled_from(["hard", "soft"]))))
    assume(len(edges) >= min_edges)
    if draw(st.booleans()):
        edges.append(make_edge(draw(st.sampled_from(order)), "x0"))      # 悬空先修
    if draw(st.booleans()):
        edges.append(make_edge("x1", draw(st.sampled_from(order))))      # 悬空本点
    if edges and draw(st.booleans()):
        edges.append(copy.deepcopy(draw(st.sampled_from(edges))))        # 重复边
    return topics, edges


def check_report(testcase, topics, edges, probs):
    """断言 probs 是一个合法的环报告（1 条 R4.4，序列首尾相同、边真实存在、除首尾外无重复）。"""
    testcase.assertEqual(len(probs), 1, probs)
    p = probs[0]
    testcase.assertIsInstance(p, ing_lib.Problem)
    testcase.assertEqual(p.code, CODE)
    seq = parse_report(p.message, expected_names(topics))
    testcase.assertGreaterEqual(len(seq), 2)
    testcase.assertEqual(seq[0], seq[-1])
    testcase.assertEqual(len(set(seq[:-1])), len(seq) - 1, seq)      # 除首尾外无重复
    testcase.assertEqual(p.where, seq[0])
    have = {(e["topicId"], e["prerequisiteId"]) for e in edges}
    ids = {t["id"] for t in topics}
    for x, y in zip(seq, seq[1:]):
        testcase.assertIn((x, y), have, (x, y, seq))                 # 本点 → 先修
        testcase.assertIn(x, ids)
        testcase.assertIn(y, ids)
    return seq


class TestP05Cycle(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 5: 环检测既不漏也不冤
    @settings(max_examples=100, deadline=None, database=None)
    @given(g=random_graphs())
    def test_cycle_iff_reference_and_report_valid(self, g):
        """有环 ⇔ 返回非空（与 Kahn 参考一致）；有环时报告可被验证，无环时为空列表。"""
        topics, edges = g
        probs = ing_lib.check_cycle(topics, edges)
        if reference_has_cycle(topics, edges):
            check_report(self, topics, edges, probs)
        else:
            self.assertEqual(probs, [])

    # Feature: draft-nodes-ingestion, Property 5: 环检测既不漏也不冤
    @settings(max_examples=100, deadline=None, database=None)
    @given(g=random_dags())
    def test_random_dag_has_no_cycle(self, g):
        """随机拓扑序生成的 DAG（含悬空端点、重复边）不报环。"""
        topics, edges = g
        self.assertFalse(reference_has_cycle(topics, edges))
        self.assertEqual(ing_lib.check_cycle(topics, edges), [])

    # Feature: draft-nodes-ingestion, Property 5: 环检测既不漏也不冤
    @settings(max_examples=100, deadline=None, database=None)
    @given(g=random_dags(), data=st.data())
    def test_self_loop_detected_as_x_to_x(self, g, data):
        """DAG 上加一条自环 X→X：恰好报告 X → X。"""
        topics, edges = g
        x = data.draw(st.sampled_from([t["id"] for t in topics]))
        edges = edges + [make_edge(x, x)]
        probs = ing_lib.check_cycle(topics, edges)
        seq = check_report(self, topics, edges, probs)
        self.assertEqual(seq, [x, x])

    # Feature: draft-nodes-ingestion, Property 5: 环检测既不漏也不冤
    @settings(max_examples=100, deadline=None, database=None)
    @given(g=random_dags(min_edges=1), data=st.data())
    def test_back_edge_to_ancestor_creates_cycle(self, g, data):
        """DAG 上从某节点 u 的祖先 v 指回 u（v 依赖 u）必定产生环，且环上的边都真实存在。"""
        topics, edges = g
        cands = [t["id"] for t in topics if reachable_prereqs(edges, t["id"]) & {s["id"] for s in topics}]
        assume(cands)
        u = data.draw(st.sampled_from(cands))
        ancestors = sorted(reachable_prereqs(edges, u) & {t["id"] for t in topics})
        v = data.draw(st.sampled_from(ancestors))
        bad = edges + [make_edge(v, u)]
        self.assertTrue(reference_has_cycle(topics, bad))
        probs = ing_lib.check_cycle(topics, bad)
        check_report(self, topics, bad, probs)

    # Feature: draft-nodes-ingestion, Property 5: 环检测既不漏也不冤
    @settings(max_examples=100, deadline=None, database=None)
    @given(a=random_dags(), b=random_dags(), cyclic_in_b=st.booleans())
    def test_multiple_components(self, a, b, cyclic_in_b):
        """两个互不相连的分量：环只在第二个分量里时也能找到；两个都无环则为空。"""
        ta, ea = a
        tb, eb = b
        ren = {t["id"]: "m" + t["id"] for t in tb}
        tb = [dict(t, id=ren[t["id"]]) for t in tb]
        eb = [dict(e, topicId=ren.get(e["topicId"], e["topicId"]),
                   prerequisiteId=ren.get(e["prerequisiteId"], e["prerequisiteId"])) for e in eb]
        if cyclic_in_b:
            x = tb[0]["id"]
            eb = eb + [make_edge(x, x)]
        topics, edges = ta + tb, ea + eb
        probs = ing_lib.check_cycle(topics, edges)
        if cyclic_in_b:
            seq = check_report(self, topics, edges, probs)
            self.assertTrue(all(s.startswith("m") for s in seq), seq)   # 环只可能在第二个分量里
        else:
            self.assertEqual(probs, [])

    # Feature: draft-nodes-ingestion, Property 5: 环检测既不漏也不冤
    @settings(max_examples=100, deadline=None, database=None)
    @given(g=random_graphs())
    def test_does_not_mutate_inputs(self, g):
        """检查不修改 topics 与 edges。"""
        topics, edges = g
        before_t, before_e = copy.deepcopy(topics), copy.deepcopy(edges)
        ing_lib.check_cycle(topics, edges)
        self.assertEqual(topics, before_t)
        self.assertEqual(edges, before_e)

    # Feature: draft-nodes-ingestion, Property 5: 环检测既不漏也不冤
    @settings(max_examples=100, deadline=None, database=None)
    @given(topics=st.lists(st.fixed_dictionaries({"id": st.sampled_from(["a", "b", "c"])},
                                                 optional={"name": name_choice}), max_size=6),
           cycle=st.lists(st.sampled_from(["a", "b", "c", "z"]), min_size=1, max_size=5))
    def test_format_cycle_names_or_bare_id(self, topics, cycle):
        """format_cycle：有名称写 id(名称)，缺名称（无键 / None / 空串）或不在 topics 里只写 id。"""
        names = expected_names(topics)
        got = ing_lib.format_cycle(cycle, topics)
        want = SEP.join("%s(%s)" % (c, names[c]) if c in names else c for c in cycle)
        self.assertEqual(got, want)
        self.assertEqual(ing_lib.format_cycle(cycle), SEP.join(cycle))

    # ---- 真实数据示例 ----------------------------------------------------------------

    @staticmethod
    def _load(name):
        with open(os.path.join(ROOT, "data", name), "r", encoding="utf-8") as f:
            return json.load(f)

    def test_real_data_has_no_cycle(self):
        """未入库的真实 topics.json + dependencies.json 无环。"""
        topics, deps = self._load("topics.json"), self._load("dependencies.json")
        self.assertFalse(reference_has_cycle(topics, deps))
        self.assertEqual(ing_lib.check_cycle(topics, deps), [])

    def test_real_data_plus_ing_edges_has_no_cycle(self):
        """把 ing_edges.EDGES 的 draft_ 端点用临时 Id_Map 替换后并入，仍无环。"""
        import ing_edges
        import ing_nodes

        id_map = ing_lib.assign_ids(ing_nodes.NODES)
        self.assertEqual(len(id_map), 16)
        topics, deps = self._load("topics.json"), self._load("dependencies.json")
        have = {t["id"] for t in topics}
        topics = topics + [{"id": id_map[n["draft_id"]], "name": n["name"]}
                           for n in ing_nodes.NODES
                           if "draft_id" in n and id_map[n["draft_id"]] not in have]
        new_edges = [make_edge(id_map.get(a, a), id_map.get(b, b), s)
                     for a, b, s, _r in ing_edges.EDGES]
        self.assertEqual(len(new_edges), 47)
        self.assertFalse(any("draft_" in e["topicId"] + e["prerequisiteId"] for e in new_edges))
        edges = deps + new_edges
        self.assertFalse(reference_has_cycle(topics, edges))
        self.assertEqual(ing_lib.check_cycle(topics, edges), [])


if __name__ == "__main__":
    unittest.main()
