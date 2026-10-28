"""Property 23：先修子图规模与独立搜索一致。

被测（ing_lib 第一部分）：
  prereq_map(edges, strengths=None) -> {topicId: [prerequisiteId, …]}   保持边首次出现的顺序、去重；
                                                                         strengths 给定时只收这些强度，默认 hard + soft
  ancestors(prereqs, tid)           -> set    tid 递归可达的先修（去重）；缺键视为无先修
  subgraph_size(prereqs, tid)       -> int    len(ancestors(...))
约定（按被测实现的真实行为断言）：
  * 结果永不包含 tid 自身——自环、以及经环绕回 tid 的情形都会被 discard；
    因此在有环图里，p ∈ ancestors(t) 时 ancestors(p) 里可能含 t，传递性写成 ancestors(p) - {t} ⊆ ancestors(t)。
  * 悬空端点（只作为先修出现、自己没有任何先修记录的 id）照常计入。
  * 图里没有出现的节点规模为 0。
独立参考实现（不复用被测代码）：自己建“后继 -> 先修集合”字典，再用逐层（BFS 前沿）展开求闭包。

Validates: Requirements 9.8
"""
import copy
import os
import random
import sys
import tempfile
import threading
import unittest

sys.dont_write_bytecode = True
# 不在仓库内生成 .hypothesis/ 缓存目录
os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY",
                      os.path.join(tempfile.gettempdir(), "ing_hypothesis"))
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402

TIMEOUT = 10   # 秒；有环图上若被测函数死循环，测试在这里失败而不是挂住

# 设计文档 9.4 的预期表（回归锚点）
DESIGN_EXPECTED = {
    "cnm_316": 180, "cnm_317": 171, "cnm_318": 176, "cnm_319": 144, "cnm_320": 195, "cnm_321": 169,
    "cnm_322": 242, "cnm_323": 135, "cnm_324": 225, "cnm_325": 157, "cnm_326": 162, "cnm_327": 181,
    "cnm_328": 182, "cnm_329": 223, "cnm_330": 199, "cnm_331": 239, "cnm_192": 278,
}


# ---- 独立参考实现 -----------------------------------------------------------------

def ref_pred(edges, strengths=None):
    """edges -> {id: set(先修 id)}（按强度过滤；不关心顺序）。"""
    out = {}
    for e in edges:
        if strengths is not None and e.get("strength") not in strengths:
            continue
        out.setdefault(e["topicId"], set()).add(e["prerequisiteId"])
    return out


def ref_closure(pred, tid):
    """逐层展开：frontier = tid 的直接先修；每层并入尚未见过的先修的先修，直到不再增长。
    闭包 = 经 ≥1 条边可达的节点集合，最后去掉 tid 自身。"""
    reached = set()
    frontier = set(pred.get(tid, ()))
    while frontier:
        reached |= frontier
        nxt = set()
        for x in frontier:
            nxt |= pred.get(x, set())
        frontier = nxt - reached
    reached.discard(tid)
    return reached


def run_with_timeout(fn, *args):
    """在守护线程里调用 fn；超时视为死循环。返回 fn 的结果，异常原样抛出。"""
    box = {}

    def target():
        try:
            box["ok"] = fn(*args)
        except BaseException as exc:   # noqa: BLE001
            box["err"] = exc

    th = threading.Thread(target=target, daemon=True)
    th.start()
    th.join(TIMEOUT)
    if th.is_alive():
        raise AssertionError("%s 在 %d 秒内没有返回（疑似死循环）" % (getattr(fn, "__name__", fn), TIMEOUT))
    if "err" in box:
        raise box["err"]
    return box["ok"]


# ---- 生成器 -----------------------------------------------------------------------

STRENGTH = st.sampled_from(["hard", "hard", "soft"])


def make_edges(triples):
    return [{"topicId": a, "prerequisiteId": b, "strength": s, "reason": "r%d" % i}
            for i, (a, b, s) in enumerate(triples)]


@st.composite
def dag_edges(draw):
    """随机拓扑序上的 DAG：含 hard/soft 混合、重复边、悬空端点（x0 只作先修出现）。"""
    n = draw(st.integers(1, 8))
    order = draw(st.permutations(["n%d" % i for i in range(n)]))
    rank = {t: r for r, t in enumerate(order)}
    raw = draw(st.lists(st.tuples(st.sampled_from(order), st.sampled_from(order), STRENGTH), max_size=20))
    triples = []
    for a, b, s in raw:
        if rank[a] == rank[b]:
            continue
        hi, lo = (a, b) if rank[a] > rank[b] else (b, a)   # 靠后的依赖靠前的
        triples.append((hi, lo, s))
    if draw(st.booleans()):
        triples.append((draw(st.sampled_from(order)), "x0", draw(STRENGTH)))   # 悬空先修
    return make_edges(triples)


@st.composite
def digraph_edges(draw):
    """任意有向图：含自环、环、重复边、悬空端点。"""
    n = draw(st.integers(1, 7))
    pool = ["n%d" % i for i in range(n)] + ["x0"]
    raw = draw(st.lists(st.tuples(st.sampled_from(pool), st.sampled_from(pool), STRENGTH), max_size=20))
    return make_edges(raw)


def all_ids(edges):
    ids = {e["topicId"] for e in edges} | {e["prerequisiteId"] for e in edges}
    return sorted(ids | {"not_in_graph"})


class TestP23SubgraphSize(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 23: 先修子图规模与独立搜索一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(edges=dag_edges())
    def test_matches_independent_bfs_on_dag(self, edges):
        """随机 DAG：subgraph_size == len(ancestors) == 独立逐层展开的闭包大小；闭包内容也一致；
        不含自身；默认（hard+soft）与 strengths={'hard'} 各自与参考一致。"""
        for strengths in (None, {"hard"}, {"soft"}):
            pm = ing_lib.prereq_map(edges, strengths)
            pred = ref_pred(edges, strengths)
            for t in all_ids(edges):
                want = ref_closure(pred, t)
                got = ing_lib.ancestors(pm, t)
                self.assertEqual(got, want, (strengths, t))
                self.assertEqual(ing_lib.subgraph_size(pm, t), len(want), (strengths, t))
                self.assertEqual(ing_lib.subgraph_size(pm, t), len(got))
                self.assertNotIn(t, got)

    # Feature: draft-nodes-ingestion, Property 23: 先修子图规模与独立搜索一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(edges=digraph_edges())
    def test_matches_independent_bfs_with_cycles(self, edges):
        """含环 / 自环 / 重复边 / 悬空端点：与参考一致，且不死循环。
        被测实现 discard 自身：自环、经环回到自身都不把 tid 计入规模。"""
        for strengths in (None, {"hard"}):
            pm = ing_lib.prereq_map(edges, strengths)
            pred = ref_pred(edges, strengths)
            for t in all_ids(edges):
                want = ref_closure(pred, t)
                got = run_with_timeout(ing_lib.ancestors, pm, t)
                self.assertEqual(got, want, (strengths, t))
                self.assertEqual(run_with_timeout(ing_lib.subgraph_size, pm, t), len(want))
                self.assertNotIn(t, got)

    # Feature: draft-nodes-ingestion, Property 23: 先修子图规模与独立搜索一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(edges=digraph_edges())
    def test_hard_only_is_subset_of_default(self, edges):
        """只沿 hard 边走得到的先修集合 ⊆ 默认（hard + soft）；全 soft 图在 {'hard'} 下规模恒为 0。"""
        pm_all = ing_lib.prereq_map(edges)
        pm_hard = ing_lib.prereq_map(edges, {"hard"})
        for t in all_ids(edges):
            self.assertTrue(ing_lib.ancestors(pm_hard, t) <= ing_lib.ancestors(pm_all, t))
        soft = [dict(e, strength="soft") for e in edges]
        pm_none = ing_lib.prereq_map(soft, {"hard"})
        self.assertEqual(dict(pm_none), {})
        self.assertTrue(all(ing_lib.subgraph_size(pm_none, t) == 0 for t in all_ids(edges)))

    # Feature: draft-nodes-ingestion, Property 23: 先修子图规模与独立搜索一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(edges=digraph_edges(), extra=digraph_edges())
    def test_adding_edges_never_shrinks(self, edges, extra):
        """单调性：往边集里追加任意边，任何节点的子图规模都不会变小（集合也只增不减，自身除外）。"""
        before = ing_lib.prereq_map(edges)
        after = ing_lib.prereq_map(list(edges) + list(extra))
        for t in all_ids(list(edges) + list(extra)):
            self.assertLessEqual(ing_lib.subgraph_size(before, t), ing_lib.subgraph_size(after, t))
            self.assertTrue(ing_lib.ancestors(before, t) <= ing_lib.ancestors(after, t))

    # Feature: draft-nodes-ingestion, Property 23: 先修子图规模与独立搜索一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(edges=dag_edges())
    def test_leaf_and_absent_nodes_are_zero(self, edges):
        """没有先修的节点（叶子）与图里根本没出现的节点，规模为 0；有先修的节点规模 ≥ 直接先修数（去掉自身）。"""
        pm = ing_lib.prereq_map(edges)
        self.assertEqual(ing_lib.subgraph_size(pm, "not_in_graph"), 0)
        self.assertEqual(ing_lib.ancestors(pm, "not_in_graph"), set())
        self.assertEqual(ing_lib.subgraph_size({}, "anything"), 0)
        has_pre = {e["topicId"] for e in edges}
        for t in all_ids(edges):
            if t not in has_pre:
                self.assertEqual(ing_lib.subgraph_size(pm, t), 0, t)
            else:
                self.assertGreaterEqual(ing_lib.subgraph_size(pm, t), 1, t)   # DAG 无自环：直接先修都在闭包里
                self.assertTrue(set(pm[t]) <= ing_lib.ancestors(pm, t))

    # Feature: draft-nodes-ingestion, Property 23: 先修子图规模与独立搜索一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(edges=dag_edges())
    def test_transitivity_on_dag(self, edges):
        """传递性：p ∈ ancestors(t) ⇒ ancestors(p) ⊆ ancestors(t)，且 p 的规模严格小于 t 的（DAG）。"""
        pm = ing_lib.prereq_map(edges)
        for t in all_ids(edges):
            anc_t = ing_lib.ancestors(pm, t)
            for p in anc_t:
                anc_p = ing_lib.ancestors(pm, p)
                self.assertTrue(anc_p <= anc_t, (t, p))
                self.assertLess(len(anc_p), len(anc_t), (t, p))

    # Feature: draft-nodes-ingestion, Property 23: 先修子图规模与独立搜索一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(edges=digraph_edges())
    def test_transitivity_with_cycles(self, edges):
        """有环图的传递性：p ∈ ancestors(t) ⇒ ancestors(p) - {t} ⊆ ancestors(t)
        （t 会被 discard，所以经环绕回 t 的那部分要扣掉）。"""
        pm = ing_lib.prereq_map(edges)
        for t in all_ids(edges):
            anc_t = ing_lib.ancestors(pm, t)
            for p in anc_t:
                self.assertTrue(ing_lib.ancestors(pm, p) - {t} <= anc_t, (t, p))

    # Feature: draft-nodes-ingestion, Property 23: 先修子图规模与独立搜索一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(edges=digraph_edges(), sel=st.sampled_from([None, {"hard"}, {"soft"}, {"hard", "soft"}]))
    def test_prereq_map_order_dedupe_filter(self, edges, sel):
        """prereq_map：键按 topicId 首次出现的顺序，值按先修首次出现的顺序，去重；
        被 strengths 过滤掉的边不出现；不修改入参。"""
        snapshot = copy.deepcopy(edges)
        pm = ing_lib.prereq_map(edges, sel)
        self.assertEqual(edges, snapshot)

        want = {}                                   # 独立实现：普通 dict + 列表，保持插入顺序
        for e in edges:
            if sel is not None and e["strength"] not in sel:
                continue
            lst = want.setdefault(e["topicId"], [])
            if e["prerequisiteId"] not in lst:
                lst.append(e["prerequisiteId"])
        self.assertEqual(list(pm.keys()), list(want.keys()))
        for k, v in want.items():
            self.assertEqual(list(pm[k]), v, k)
            self.assertEqual(len(set(pm[k])), len(pm[k]))
        # 过滤：值里的每个先修都对应至少一条被选中的边
        picked = {(e["topicId"], e["prerequisiteId"]) for e in edges
                  if sel is None or e["strength"] in sel}
        self.assertEqual({(k, p) for k, v in pm.items() for p in v}, picked)

    # Feature: draft-nodes-ingestion, Property 23: 先修子图规模与独立搜索一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(edges=digraph_edges())
    def test_queries_do_not_mutate(self, edges):
        """ancestors / subgraph_size 不修改传入的先修表（键与值都不变，也不因查询缺键而新增键）。"""
        pm = ing_lib.prereq_map(edges)
        plain = {k: list(v) for k, v in pm.items()}
        for t in all_ids(edges):
            run_with_timeout(ing_lib.ancestors, pm, t)
            run_with_timeout(ing_lib.subgraph_size, pm, t)
        self.assertEqual({k: list(v) for k, v in pm.items()}, plain)
        # 普通 dict 入参同样不被改
        d2 = {k: list(v) for k, v in plain.items()}
        for t in all_ids(edges):
            ing_lib.subgraph_size(d2, t)
        self.assertEqual(d2, plain)

    # ---- 具体例子 --------------------------------------------------------------------

    def test_basic_examples(self):
        def e(a, b, s="hard"):
            return {"topicId": a, "prerequisiteId": b, "strength": s, "reason": ""}

        # 链 d→c→b→a 加一条捷径 d→a、重复边 d→c：d 的闭包是 {a,b,c}
        edges = [e("d", "c"), e("c", "b"), e("b", "a"), e("d", "a"), e("d", "c")]
        pm = ing_lib.prereq_map(edges)
        self.assertEqual(dict(pm), {"d": ["c", "a"], "c": ["b"], "b": ["a"]})
        self.assertEqual(ing_lib.ancestors(pm, "d"), {"a", "b", "c"})
        self.assertEqual(ing_lib.subgraph_size(pm, "d"), 3)
        self.assertEqual(ing_lib.subgraph_size(pm, "a"), 0)

        # soft 边：默认走，{'hard'} 不走
        edges = [e("c", "b", "soft"), e("b", "a")]
        self.assertEqual(ing_lib.subgraph_size(ing_lib.prereq_map(edges), "c"), 2)
        self.assertEqual(ing_lib.subgraph_size(ing_lib.prereq_map(edges, {"hard"}), "c"), 0)
        self.assertEqual(ing_lib.subgraph_size(ing_lib.prereq_map(edges, {"hard"}), "b"), 1)

        # 自环：不计自身
        pm = ing_lib.prereq_map([e("a", "a")])
        self.assertEqual(ing_lib.subgraph_size(pm, "a"), 0)
        # 环 a→b→a，且 a 另有先修 z：a 的闭包 {b, z}（不含 a），b 的闭包 {a, z}
        pm = ing_lib.prereq_map([e("a", "b"), e("b", "a"), e("a", "z")])
        self.assertEqual(ing_lib.ancestors(pm, "a"), {"b", "z"})
        self.assertEqual(ing_lib.ancestors(pm, "b"), {"a", "z"})
        # 悬空先修照常计入
        pm = ing_lib.prereq_map([e("a", "ghost")])
        self.assertEqual(ing_lib.subgraph_size(pm, "a"), 1)
        # 缺键视为无先修
        self.assertEqual(ing_lib.subgraph_size({"a": ["b"]}, "b"), 0)

    def test_cycle_does_not_hang(self):
        """稠密互相依赖的环（含自环）不死循环，规模 = 其余节点数。"""
        nodes = ["n%d" % i for i in range(30)]
        edges = [{"topicId": a, "prerequisiteId": b, "strength": "hard", "reason": ""}
                 for a in nodes for b in nodes]
        pm = ing_lib.prereq_map(edges)
        for t in nodes:
            self.assertEqual(run_with_timeout(ing_lib.subgraph_size, pm, t), len(nodes) - 1)

    # ---- 真实数据示例 ----------------------------------------------------------------

    @staticmethod
    def _load_json(rel):
        import json
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            return json.load(f)

    def test_real_dependencies_sample_matches_bfs(self):
        """真实 data/dependencies.json（只读）：固定种子抽 60 个数学节点，subgraph_size 与独立 BFS 一致；
        默认与 {'hard'} 两种口径都核对。"""
        topics = self._load_json("data/topics.json")
        edges = self._load_json("data/dependencies.json")
        ids = sorted(t["id"] for t in topics)
        sample = random.Random(20240601).sample(ids, 60)
        self.assertEqual(len(set(sample)), 60)
        for strengths in (None, {"hard"}):
            pm = ing_lib.prereq_map(edges, strengths)
            pred = ref_pred(edges, strengths)
            for t in sample:
                want = len(ref_closure(pred, t))
                self.assertEqual(ing_lib.subgraph_size(pm, t), want, (strengths, t))
        # 抽样里不能全是 0，否则没有检验力
        pm = ing_lib.prereq_map(edges)
        self.assertTrue(any(ing_lib.subgraph_size(pm, t) > 50 for t in sample))

    def test_real_data_new_nodes_match_design_table(self):
        """真实基线（剥离本脚本写入物）+ ing_edges.EDGES（draft_ 换成 Id_Map）：
        cnm_316…cnm_331 与 cnm_192 的子图规模等于设计预期表，且与独立 BFS 一致。"""
        import ing_build
        import ing_edges
        import ing_nodes

        # 与 ing_build.EXPECTED_SUBGRAPH 交叉核对（两处常量必须一致）
        self.assertEqual(ing_build.EXPECTED_SUBGRAPH, DESIGN_EXPECTED)

        world = ing_lib.load_world(ROOT)
        data = {name: raw.obj for name, raw in world.items()}
        patches = ing_nodes.PATCHES
        base = ing_lib.strip_own(data, ing_lib.pre_state_from_patches(patches),
                                 ing_lib.moved_ids_from_patches(patches))
        moved = [ing_lib.apply_patch(t, patches[t["id"]]) for t in base.moved]
        layout = ing_lib.plan_layout(base.topics, copy.deepcopy(ing_nodes.NODES), moved)
        id_map = ing_lib.assign_ids(layout)
        self.assertEqual(len(id_map), 16)

        new_edges = [{"topicId": id_map.get(c, c), "prerequisiteId": id_map.get(p, p),
                      "strength": s, "reason": r} for c, p, s, r in ing_edges.EDGES]
        self.assertEqual(len(new_edges), 47)
        self.assertFalse(any("draft_" in e["topicId"] + e["prerequisiteId"] for e in new_edges))

        edges = list(base.dependencies) + new_edges
        pm = ing_lib.prereq_map(edges)
        pred = ref_pred(edges)
        got, bfs = {}, {}
        for tid in DESIGN_EXPECTED:
            got[tid] = ing_lib.subgraph_size(pm, tid)
            bfs[tid] = len(ref_closure(pred, tid))
        self.assertEqual(got, bfs)                 # 被测实现 == 独立 BFS（以独立 BFS 为准）
        self.assertEqual(bfs, DESIGN_EXPECTED)     # 独立 BFS == 设计预期表


if __name__ == "__main__":
    unittest.main()
