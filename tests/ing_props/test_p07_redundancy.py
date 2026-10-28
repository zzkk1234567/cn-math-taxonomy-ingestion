"""Property 7：冗余 hard 边检测与暴力参考一致。

被测：ing_lib.redundancy_report(base_edges, new_edges) -> (A, B)。
  A  基线里的 hard 边：加入新边后存在由 ≥2 条 hard 边组成的替代路径，而加入前不存在
     （实现里另有一条约定：与某条新边 (topicId, prerequisiteId) 相同的基线边不计入 A，
      重复边由 check_edge_structure 报 R4.6）。
  B  新边（hard）：加入后存在这样的替代路径。
独立参考实现（不复用被测代码）：
  * 无环图：对每条 hard 边 (u, v) 去掉所有 (u, v) 副本，从 u 做 DFS 看能否到达 v。
  * 含环 / 自环的图：布尔矩阵传递闭包（Floyd–Warshall）。存在 u 的 hard 后继 a ≠ v，且 a 经 ≥1 条
    hard 边到达 v（按“走法”计，自环也是一步）。
边的身份：每条边的 reason 都是唯一标签，结果用 `is` 判断“返回的是边对象本身”。

Validates: Requirements 4.7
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


# ---- 独立参考实现 -----------------------------------------------------------------

def _is_hard(e):
    return e.get("strength") == "hard"


def _pair(e):
    return (e["topicId"], e["prerequisiteId"])


def ref_alt_dag(edges, u, v):
    """无环图：去掉 (u, v) 这条边（所有副本）后，u 能否沿 hard 边走到 v。"""
    pairs = {_pair(e) for e in edges if _is_hard(e)}
    pairs.discard((u, v))
    seen, stack = {u}, [u]
    while stack:
        x = stack.pop()
        for a, b in pairs:
            if a == x and b not in seen:
                if b == v:
                    return True
                seen.add(b)
                stack.append(b)
    return False


def ref_alt_walk_factory(edges):
    """含环图：返回 alt(u, v)。传递闭包 TC[a][b] = a 经 ≥1 条 hard 边到 b（走法，可经环）。"""
    pairs = {_pair(e) for e in edges if _is_hard(e)}
    nodes = sorted({x for p in pairs for x in p})
    ix = {n: i for i, n in enumerate(nodes)}
    n = len(nodes)
    tc = [[False] * n for _ in range(n)]
    for a, b in pairs:
        tc[ix[a]][ix[b]] = True
    for k in range(n):
        for i in range(n):
            if tc[i][k]:
                for j in range(n):
                    if tc[k][j]:
                        tc[i][j] = True
    succ = {}
    for a, b in pairs:
        succ.setdefault(a, set()).add(b)

    def alt(u, v):
        if v not in ix:
            return False
        return any(a != v and tc[ix[a]][ix[v]] for a in succ.get(u, ()))
    return alt


def reference(base, new, cyclic):
    """返回 (A 标签列表, B 标签列表)；标签即边的 reason。A 按基线顺序、B 按新边顺序。"""
    after = list(base) + list(new)
    new_keys = {_pair(e) for e in new}
    if cyclic:
        alt_after = ref_alt_walk_factory(after)
        alt_before = ref_alt_walk_factory(base)
    else:
        def alt_after(u, v):
            return ref_alt_dag(after, u, v)

        def alt_before(u, v):
            return ref_alt_dag(base, u, v)
    a = [e["reason"] for e in base
         if _is_hard(e) and _pair(e) not in new_keys
         and alt_after(*_pair(e)) and not alt_before(*_pair(e))]
    b = [e["reason"] for e in new if _is_hard(e) and alt_after(*_pair(e))]
    return a, b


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
        raise AssertionError("redundancy_report 在 %d 秒内没有返回（疑似死循环）" % TIMEOUT)
    if "err" in box:
        raise box["err"]
    return box["ok"]


# ---- 生成器 -----------------------------------------------------------------------

STRENGTH = st.sampled_from(["hard", "hard", "soft"])   # hard 占多数，才容易出现替代路径


def tag_edges(pairs, prefix):
    """[(a, b, strength)] -> 带唯一 reason 的边对象列表。"""
    return [{"topicId": a, "prerequisiteId": b, "strength": s, "reason": "%s%d" % (prefix, i)}
            for i, (a, b, s) in enumerate(pairs)]


@st.composite
def dag_inputs(draw):
    """随机拓扑序上的 DAG：基线边集 + 新边集（同一拓扑序，因此合并后仍无环）。
    含 soft 边、重复边（基线内、新边内、新边与基线之间）；不含自环。"""
    n = draw(st.integers(2, 7))
    order = draw(st.permutations(["n%d" % i for i in range(n)]))
    rank = {t: r for r, t in enumerate(order)}

    def pair_list(max_size):
        raw = draw(st.lists(st.tuples(st.sampled_from(order), st.sampled_from(order), STRENGTH),
                            max_size=max_size))
        out = []
        for a, b, s in raw:
            if rank[a] == rank[b]:
                continue
            hi, lo = (a, b) if rank[a] > rank[b] else (b, a)   # 靠后的依赖靠前的
            out.append((hi, lo, s))
        return out

    base = tag_edges(pair_list(12), "b")
    new = tag_edges(pair_list(8), "w")
    return base, new


@st.composite
def digraph_inputs(draw):
    """任意有向图：含自环、环、重复边、悬空端点；规模很小。"""
    n = draw(st.integers(1, 6))
    pool = ["n%d" % i for i in range(n)] + ["x0"]

    def pair_list(max_size):
        return draw(st.lists(st.tuples(st.sampled_from(pool), st.sampled_from(pool), STRENGTH),
                             max_size=max_size))

    return tag_edges(pair_list(10), "b"), tag_edges(pair_list(6), "w")


def tags(edges):
    return [e["reason"] for e in edges]


def check_identity(tc, result_edges, source):
    """返回的是边对象本身（`is`），且结果是 source 的子序列（保持顺序）。"""
    it = iter(source)
    for r in result_edges:
        for s in it:
            if r is s:
                break
        else:
            tc.fail("结果中的边不是入参里的同一个对象，或顺序被打乱：%r" % (r,))


class TestP07Redundancy(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 7: 冗余 hard 边检测与暴力参考一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(g=dag_inputs())
    def test_matches_bruteforce_on_dag(self, g):
        """随机 DAG：A、B 与“逐条去边做可达性搜索”的暴力实现一致；返回的是边对象本身。"""
        base, new = g
        a, b = ing_lib.redundancy_report(base, new)
        want_a, want_b = reference(base, new, cyclic=False)
        self.assertEqual(tags(a), want_a)
        self.assertEqual(tags(b), want_b)
        check_identity(self, a, base)
        check_identity(self, b, new)
        self.assertTrue(all(e["strength"] == "hard" for e in a + b))

    # Feature: draft-nodes-ingestion, Property 7: 冗余 hard 边检测与暴力参考一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(g=digraph_inputs())
    def test_matches_reference_with_cycles_and_selfloops(self, g):
        """含环 / 自环 / 悬空端点的图：与传递闭包参考一致，且不死循环。"""
        base, new = g
        a, b = run_with_timeout(ing_lib.redundancy_report, base, new)
        want_a, want_b = reference(base, new, cyclic=True)
        self.assertEqual(tags(a), want_a)
        self.assertEqual(tags(b), want_b)
        check_identity(self, a, base)
        check_identity(self, b, new)

    # Feature: draft-nodes-ingestion, Property 7: 冗余 hard 边检测与暴力参考一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(g=dag_inputs())
    def test_soft_edges_never_count(self, g):
        """soft 边既不进 A/B，也不构成替代路径；删掉基线里的 soft 边结果不变，全 soft 输入得到空表。"""
        base, new = g
        a, b = ing_lib.redundancy_report(base, new)
        self.assertTrue(all(e["strength"] == "hard" for e in a + b))

        hard_base = [e for e in base if e["strength"] == "hard"]
        a2, b2 = ing_lib.redundancy_report(hard_base, new)
        self.assertEqual(tags(a2), tags(a))
        self.assertEqual(tags(b2), tags(b))

        # 删掉新边里的 soft：B 不变（soft 新边不可能成为替代路径的一环）；
        # A 只可能变多（soft 新边曾因“同键新边”约定把同键基线边挡在 A 之外）
        hard_new = [e for e in new if e["strength"] == "hard"]
        a3, b3 = ing_lib.redundancy_report(base, hard_new)
        self.assertEqual(tags(b3), tags(b))
        self.assertTrue(set(tags(a)) <= set(tags(a3)))

        # 全部改成 soft：两表皆空
        soft_b = [dict(e, strength="soft") for e in base]
        soft_n = [dict(e, strength="soft") for e in new]
        self.assertEqual(ing_lib.redundancy_report(soft_b, soft_n), ([], []))

    # Feature: draft-nodes-ingestion, Property 7: 冗余 hard 边检测与暴力参考一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(g=dag_inputs())
    def test_empty_new_edges_gives_empty_tables(self, g):
        """加入空新边集：A、B 均为空。"""
        base, _new = g
        self.assertEqual(ing_lib.redundancy_report(base, []), ([], []))

    # Feature: draft-nodes-ingestion, Property 7: 冗余 hard 边检测与暴力参考一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(g=dag_inputs(), seed=st.integers(0, 10 ** 6))
    def test_independent_of_new_edge_order(self, g, seed):
        """打乱新边顺序：A 完全相同（按基线顺序），B 是同一批边（按各自新边顺序排列）。"""
        base, new = g
        a, b = ing_lib.redundancy_report(base, new)
        shuffled = list(new)
        random.Random(seed).shuffle(shuffled)
        a2, b2 = ing_lib.redundancy_report(base, shuffled)
        self.assertEqual([id(e) for e in a2], [id(e) for e in a])
        self.assertEqual({id(e) for e in b2}, {id(e) for e in b})
        check_identity(self, b2, shuffled)

    # Feature: draft-nodes-ingestion, Property 7: 冗余 hard 边检测与暴力参考一致
    @settings(max_examples=100, deadline=None, database=None)
    @given(g=digraph_inputs())
    def test_does_not_mutate_inputs(self, g):
        """不修改入参（列表与其中的边对象）。"""
        base, new = g
        before_b, before_n = copy.deepcopy(base), copy.deepcopy(new)
        run_with_timeout(ing_lib.redundancy_report, base, new)
        self.assertEqual(base, before_b)
        self.assertEqual(new, before_n)

    # ---- 具体例子 --------------------------------------------------------------------

    def test_basic_examples(self):
        """手工小图：新边使基线边变冗余（A）、新边自身冗余（B）、soft 不算路径、基线已冗余的不进 A。"""
        def e(a, b, s="hard", r=""):
            return {"topicId": a, "prerequisiteId": b, "strength": s, "reason": r}

        # 基线 c→a；新边 c→b、b→a：c→a 因 c→b→a 变冗余（A）；新边都不冗余
        base = [e("c", "a", r="x")]
        new = [e("c", "b"), e("b", "a")]
        a, b = ing_lib.redundancy_report(base, new)
        self.assertEqual(len(a), 1)
        self.assertIs(a[0], base[0])
        self.assertEqual(b, [])

        # 新边 c→a 本身有替代路径 c→b→a（基线里已有 c→b、b→a）：B
        base = [e("c", "b"), e("b", "a")]
        new = [e("c", "a")]
        a, b = ing_lib.redundancy_report(base, new)
        self.assertEqual(a, [])
        self.assertEqual(len(b), 1)
        self.assertIs(b[0], new[0])

        # soft 构成的替代路径不算
        base = [e("c", "a"), e("c", "b", "soft")]
        new = [e("b", "a")]
        self.assertEqual(ing_lib.redundancy_report(base, new), ([], []))

        # 基线里本来就冗余的边（加入前已有替代路径）不进 A
        base = [e("c", "a"), e("c", "b"), e("b", "a")]
        new = [e("d", "c")]
        self.assertEqual(ing_lib.redundancy_report(base, new), ([], []))

        # 两条 hard 边首尾相接才算“≥2 条”：只有直接那一条不构成替代路径
        base = [e("c", "a")]
        self.assertEqual(ing_lib.redundancy_report(base, [e("c", "a")]), ([], []))

    def test_cycle_does_not_hang(self):
        """含环的稠密小图（互相依赖的节点环）不死循环，并给出有限结果。"""
        def e(a, b, r):
            return {"topicId": a, "prerequisiteId": b, "strength": "hard", "reason": r}

        nodes = ["n%d" % i for i in range(8)]
        base = [e(a, b, "b%d_%d" % (i, j)) for i, a in enumerate(nodes) for j, b in enumerate(nodes)]
        new = [e("n0", "n1", "w0"), e("n3", "n3", "w1")]
        a, b = run_with_timeout(ing_lib.redundancy_report, base, new)
        want_a, want_b = reference(base, new, cyclic=True)
        self.assertEqual(tags(a), want_a)
        self.assertEqual(tags(b), want_b)

    # ---- 真实数据示例 ----------------------------------------------------------------

    def test_real_data_tables(self):
        """真实 dependencies.json（剥离本脚本写入物后）+ ing_edges.EDGES（draft_ 端点换成 Id_Map）：
        A 表恰 2 条，B 表恰 7 条。"""
        import ing_edges
        import ing_nodes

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

        base_edges = base.dependencies
        before_b, before_n = copy.deepcopy(base_edges), copy.deepcopy(new_edges)
        a, b = ing_lib.redundancy_report(base_edges, new_edges)
        self.assertEqual(base_edges, before_b)
        self.assertEqual(new_edges, before_n)

        pairs_a = [_pair(e) for e in a]
        pairs_b = [_pair(e) for e in b]
        self.assertEqual(len(pairs_a), 2, pairs_a)
        self.assertEqual(set(pairs_a), {("cnm_192", "cnm_176"), ("cnm_192", "cnm_191")})
        self.assertEqual(len(pairs_b), 7, pairs_b)
        self.assertEqual(set(pairs_b), {
            ("cnm_316", "cnm_125"), ("cnm_317", "cnm_115"), ("cnm_321", "cnm_197"),
            ("cnm_325", "cnm_174"), ("cnm_327", "cnm_253"),
            ("cnm_192", "cnm_319"), ("cnm_192", "cnm_320"),
        })
        check_identity(self, a, base_edges)
        check_identity(self, b, new_edges)
        self.assertTrue(all(e["strength"] == "hard" for e in a + b))


if __name__ == "__main__":
    unittest.main()
