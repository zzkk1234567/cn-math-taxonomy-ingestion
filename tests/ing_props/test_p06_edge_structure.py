"""Property 6：ing_lib.check_edge_structure 的边集结构检查完备。

*对任意*基线边集和新边集，check_edge_structure 报告的悬空端点集合、重复的 (topicId, prerequisiteId)
集合、strength 非法的边集合、没有任何先修的新节点集合，分别等于注入的对应集合；
数量不符（不是 47 条、hard 不是 39、soft 不是 8）时报告实际数量；
reason 为空、汉字数不足（min_reason_cjk）同样一次报全；合并后所有端点都落在 topic id 集合内。

Validates: Requirements 1.5, 1.8, 4.5, 4.6, 4.8, 4.10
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
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_edges  # noqa: E402
import ing_lib  # noqa: E402
import ing_nodes  # noqa: E402

DANGLING = ["cnm_900", "cnm_901"]                 # 永远不在 topics 里的 id
MISSING = object()                                 # 哨兵：边里没有 reason 键
GOOD_REASON = "先修知识是理解本点的基础"             # 12 个汉字
CJK_CHARS = "测试理由文字先修边角线圆"
BAD_STRENGTHS = ["", "medium", "HARD", "Soft", None]


# ---- 独立的参考实现（不调用 ing_lib）----------------------------------------------

def ref_cjk(s):
    return sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")


def ref_problems(topics, base_edges, new_edges, new_node_ids, expected, min_cjk):
    """参考：Counter{违规描述元组: 次数}。违规描述与 classify() 的输出格式一致。"""
    ids = {t["id"] for t in topics}
    out = Counter()

    if expected is not None:
        n_all, n_hard, n_soft = expected
        hard = sum(1 for e in new_edges if e.get("strength") == "hard")
        soft = sum(1 for e in new_edges if e.get("strength") == "soft")
        for name, exp, act in (("total", n_all, len(new_edges)), ("hard", n_hard, hard), ("soft", n_soft, soft)):
            if exp != act:
                out[("count", name, exp, act)] += 1

    base_keys = {(e["topicId"], e["prerequisiteId"]) for e in base_edges}
    per_key = Counter((e["topicId"], e["prerequisiteId"]) for e in new_edges)
    for (a, b), k in per_key.items():
        dups = k if (a, b) in base_keys else k - 1       # 与基线重复：全部算；否则第二条起算
        if dups:
            out[("dup", "%s ← %s" % (a, b))] += dups

    for e in new_edges:
        a, b = e["topicId"], e["prerequisiteId"]
        where = "%s ← %s" % (a, b)
        missing = tuple(x for x in (a, b) if x not in ids)
        if missing:
            out[("dangling", where, missing)] += 1
        if e.get("strength") not in ("hard", "soft"):
            out[("strength", where)] += 1
        reason = e.get("reason")
        r = reason.strip() if isinstance(reason, str) else ""
        if r == "":
            out[("reason_empty", where)] += 1
        elif min_cjk and ref_cjk(r) < min_cjk:
            out[("reason_short", where, min_cjk)] += 1

    has_pre = {e["topicId"] for e in base_edges} | {e["topicId"] for e in new_edges}
    for nid in new_node_ids:
        if nid not in has_pre:
            out[("noprereq", nid)] += 1
    return out


COUNT_RE = re.compile(r"^(新增边|hard 边|soft 边)数应为 (\d+)，实际 (\d+)$")
COUNT_NAMES = {"新增边": "total", "hard 边": "hard", "soft 边": "soft"}


def classify(p):
    """把 Problem 归类为与参考相同格式的描述元组（code + 具体边或节点）。"""
    m = p.message
    if p.code == "R4.5":
        return ("dangling", p.where, tuple(re.findall(r"'([^']*)'", m.split("：", 1)[1])))
    if p.code == "R4.6":
        return ("dup", p.where)
    if p.code == "R4.8":
        if "strength 必须是 hard 或 soft" in m:
            return ("strength", p.where)
        if m == "新节点没有任何先修边":
            return ("noprereq", p.where)
    if p.code == "R4.10":
        c = COUNT_RE.match(m)
        if c:
            return ("count", COUNT_NAMES[c.group(1)], int(c.group(2)), int(c.group(3)))
        if m == "reason 为空":
            return ("reason_empty", p.where)
        s = re.match(r"^reason 汉字不足 (\d+) 个", m)
        if s:
            return ("reason_short", p.where, int(s.group(1)))
    raise AssertionError("无法归类的 Problem：%r" % (p,))


# ---- 生成器 -----------------------------------------------------------------------

def topic(tid, name=None):
    return {"id": tid, "name": name or ("n_" + tid), "grade": 8, "semester": "上"}


def edge(a, b, strength="hard", reason=GOOD_REASON):
    e = {"topicId": a, "prerequisiteId": b, "strength": strength}
    if reason is not MISSING:
        e["reason"] = reason
    return e


reasons = st.one_of(
    st.just(GOOD_REASON), st.just(""), st.just("   "), st.just(MISSING), st.none(), st.just(123),
    st.text(alphabet=CJK_CHARS + "abc 1\t", max_size=14),
    st.text(alphabet=CJK_CHARS, min_size=1, max_size=12),
)
strengths = st.one_of(st.just("hard"), st.just("hard"), st.just("soft"), st.sampled_from(BAD_STRENGTHS))


@st.composite
def worlds(draw):
    """随机 topics（含若干新节点）+ 基线边 + 新边。小点池，使重复、悬空、缺先修都容易出现。"""
    n = draw(st.integers(0, 6))
    nums = draw(st.lists(st.integers(0, 99), min_size=n, max_size=n, unique=True))
    ids = ["cnm_%03d" % k for k in nums]
    topics = [topic(i) for i in ids]
    pool = ids + DANGLING

    node_pool = pool if draw(st.booleans()) else (ids or DANGLING)
    new_nodes = draw(st.lists(st.sampled_from(node_pool), unique=True, max_size=len(node_pool)))

    base_pairs = draw(st.lists(st.tuples(st.sampled_from(pool), st.sampled_from(pool)), max_size=8))
    base = [edge(a, b, draw(st.sampled_from(["hard", "soft"]))) for a, b in base_pairs]

    pair_st = st.tuples(st.sampled_from(pool), st.sampled_from(pool))
    if base_pairs:
        pair_st = st.one_of(pair_st, st.sampled_from(base_pairs))     # 更容易与基线重复
    new_pairs = draw(st.lists(pair_st, max_size=14))
    if new_pairs and draw(st.booleans()):
        new_pairs = new_pairs + draw(st.lists(st.sampled_from(new_pairs), max_size=4))   # 新边之间重复
    new = [edge(a, b, draw(strengths), draw(reasons)) for a, b in new_pairs]
    return topics, base, new, new_nodes


expected_st = st.one_of(
    st.none(),
    st.just("default"),
    st.just("match"),
    st.tuples(st.integers(0, 14), st.integers(0, 14), st.integers(0, 14)),
)


def resolve_expected(choice, new_edges):
    """把策略值换成 (传给被测函数的 kwargs, 参考用的 expected)。"""
    if choice == "default":
        return {}, ing_lib.EXPECTED_EDGE_COUNTS
    if choice == "match":
        exp = (len(new_edges),
               sum(1 for e in new_edges if e.get("strength") == "hard"),
               sum(1 for e in new_edges if e.get("strength") == "soft"))
        return {"expected_counts": exp}, exp
    return {"expected_counts": choice}, choice


class TestP06EdgeStructure(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 6: 边集结构检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds(), ec=expected_st, min_cjk=st.integers(0, 8))
    def test_problems_match_reference(self, w, ec, min_cjk):
        """Problem 按类别（code + 具体边或节点）与参考一致：不漏报、不冤报、一次报全；数量偏离含实际值。"""
        topics, base, new, new_nodes = w
        kwargs, expected = resolve_expected(ec, new)
        probs = ing_lib.check_edge_structure(topics, base, new, new_nodes,
                                             min_reason_cjk=min_cjk, **kwargs)
        self.assertIsInstance(probs, list)
        for p in probs:
            self.assertIsInstance(p, ing_lib.Problem)
        self.assertEqual(Counter(classify(p) for p in probs),
                         ref_problems(topics, base, new, new_nodes, expected, min_cjk), probs)
        # 合并后所有端点都落在 topic id 集合内：没有 R4.5 时新边端点全在 topics 里
        if not any(p.code == "R4.5" for p in probs):
            ids = {t["id"] for t in topics}
            for e in new:
                self.assertIn(e["topicId"], ids)
                self.assertIn(e["prerequisiteId"], ids)

    # Feature: draft-nodes-ingestion, Property 6: 边集结构检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds(), ec=expected_st, min_cjk=st.integers(0, 8))
    def test_does_not_mutate_inputs_and_is_deterministic(self, w, ec, min_cjk):
        """检查函数不抛异常、不修改入参（深拷贝比较），重复调用结果相同。"""
        topics, base, new, new_nodes = w
        kwargs, _ = resolve_expected(ec, new)
        snapshot = copy.deepcopy((topics, base, new, new_nodes))
        first = ing_lib.check_edge_structure(topics, base, new, new_nodes, min_reason_cjk=min_cjk, **kwargs)
        self.assertEqual((topics, base, new, new_nodes), snapshot)
        second = ing_lib.check_edge_structure(topics, base, new, new_nodes, min_reason_cjk=min_cjk, **kwargs)
        self.assertEqual(first, second)

    # Feature: draft-nodes-ingestion, Property 6: 边集结构检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds(), min_cjk=st.integers(0, 8))
    def test_expected_counts_none_skips_count_check(self, w, min_cjk):
        """expected_counts=None 时不做数量检查；等价于“期望值恰好等于实际值”。"""
        topics, base, new, new_nodes = w
        none_probs = ing_lib.check_edge_structure(topics, base, new, new_nodes,
                                                  expected_counts=None, min_reason_cjk=min_cjk)
        kwargs, _ = resolve_expected("match", new)
        match_probs = ing_lib.check_edge_structure(topics, base, new, new_nodes,
                                                   min_reason_cjk=min_cjk, **kwargs)
        self.assertEqual(none_probs, match_probs)
        self.assertFalse(any(classify(p)[0] == "count" for p in none_probs))

    # Feature: draft-nodes-ingestion, Property 6: 边集结构检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(n_hard=st.integers(0, 60), n_soft=st.integers(0, 14), n_bad=st.integers(0, 3))
    def test_default_counts_report_actual_values(self, n_hard, n_soft, n_bad):
        """默认 (47, 39, 8)：总数 / hard / soft 偏离时各报一条 R4.10 并含实际值；strength 非法的边不计入 hard / soft。"""
        ids = ["cnm_%03d" % k for k in range(12)]
        pairs = [(a, b) for a in ids for b in ids]                       # 144 个互异的端点对
        strengths_ = ["hard"] * n_hard + ["soft"] * n_soft + ["medium"] * n_bad
        new = [edge(a, b, s) for (a, b), s in zip(pairs, strengths_)]
        probs = ing_lib.check_edge_structure([topic(i) for i in ids], [], new, [])
        counts = {(classify(p)[1:]) for p in probs if p.code == "R4.10" and classify(p)[0] == "count"}
        total = n_hard + n_soft + n_bad
        expect = set()
        if total != 47:
            expect.add(("total", 47, total))
        if n_hard != 39:
            expect.add(("hard", 39, n_hard))
        if n_soft != 8:
            expect.add(("soft", 8, n_soft))
        self.assertEqual(counts, expect)
        # 原文里的“实际 N”确实出现在消息中
        for p in probs:
            if classify(p)[0] == "count":
                self.assertIn("实际 %d" % classify(p)[3], p.message)
        self.assertEqual(sum(1 for p in probs if p.code == "R4.8"), n_bad)

    # Feature: draft-nodes-ingestion, Property 6: 边集结构检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(k=st.integers(0, 12), m=st.integers(0, 12), pad=st.sampled_from(["", " ", "ab", " ab 1 "]))
    def test_min_reason_cjk_boundary(self, k, m, pad):
        """汉字数 k < m 才报“汉字不足”；k >= m 或 m == 0 不报；纯空白理由无论 m 为何都报“为空”。"""
        reason = pad + "字" * k + pad
        stripped_empty = reason.strip() == ""
        probs = ing_lib.check_edge_structure([topic("cnm_001"), topic("cnm_002")], [],
                                             [edge("cnm_001", "cnm_002", "hard", reason)], [],
                                             expected_counts=None, min_reason_cjk=m)
        kinds = [classify(p)[0] for p in probs]
        if stripped_empty:
            self.assertEqual(kinds, ["reason_empty"])
        elif m and k < m:
            self.assertEqual(kinds, ["reason_short"])
        else:
            self.assertEqual(kinds, [])

    # Feature: draft-nodes-ingestion, Property 6: 边集结构检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(data=st.data(), min_cjk=st.integers(0, 9))
    def test_compliant_exact_counts_returns_empty(self, data, min_cjk):
        """无违规且数量吻合 (47, 39, 8) 时返回空列表。"""
        ids = ["cnm_%03d" % k for k in range(12)]
        pairs = [(a, b) for a in ids for b in ids]
        new_pairs = data.draw(st.lists(st.sampled_from(pairs), min_size=47, max_size=47, unique=True))
        soft_at = data.draw(st.sets(st.integers(0, 46), min_size=8, max_size=8))
        reasons_ = data.draw(st.lists(st.text(alphabet=CJK_CHARS, min_size=max(min_cjk, 1), max_size=14),
                                      min_size=47, max_size=47))
        new = [edge(a, b, "soft" if i in soft_at else "hard", reasons_[i])
               for i, (a, b) in enumerate(new_pairs)]
        rest = [p for p in pairs if p not in set(new_pairs)]
        base = [edge(a, b, "hard") for a, b in
                data.draw(st.lists(st.sampled_from(rest), unique=True, max_size=10))] if rest else []
        heads = sorted({a for a, _ in new_pairs})
        new_nodes = data.draw(st.lists(st.sampled_from(heads), unique=True, max_size=len(heads)))
        topics = [topic(i) for i in ids]
        self.assertEqual(ing_lib.check_edge_structure(topics, base, new, new_nodes, min_reason_cjk=min_cjk), [])
        self.assertEqual(ing_lib.check_edge_structure(topics, base, new, new_nodes, expected_counts=None), [])

    # Feature: draft-nodes-ingestion, Property 6: 边集结构检查完备
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_node_with_prereq_only_in_base_is_not_reported(self, w):
        """新节点的先修边出现在基线边里同样算有先修（合并后判断）。"""
        topics, base, new, _ = w
        ids = [t["id"] for t in topics]
        if not ids:
            return
        base_heads = sorted({e["topicId"] for e in base})
        probs = ing_lib.check_edge_structure(topics, base, new, base_heads, expected_counts=None)
        self.assertEqual([p for p in probs if p.code == "R4.8" and p.message == "新节点没有任何先修边"], [])


class TestP06RealData(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """真实数据：strip_own + plan_layout + assign_ids 得到 Id_Map，替换 EDGES 的 draft_ 端点。"""
        world = ing_lib.load_world(ROOT)
        data = {name: raw.obj for name, raw in world.items()}
        patches = ing_nodes.PATCHES
        base = ing_lib.strip_own(data, ing_lib.pre_state_from_patches(patches),
                                 ing_lib.moved_ids_from_patches(patches))
        moved = [ing_lib.apply_patch(t, patches[t["id"]]) for t in base.moved]
        nodes = copy.deepcopy(ing_nodes.NODES)
        layout = ing_lib.plan_layout(base.topics, nodes, moved)
        cls.id_map = ing_lib.assign_ids(layout)
        cls.topics = []
        for t in layout:
            if "draft_id" in t:
                t = dict(t, id=cls.id_map[t["draft_id"]])
            cls.topics.append(t)
        cls.base_edges = base.dependencies
        cls.new_ids = list(cls.id_map.values())
        cls.new_edges = [{"topicId": cls.id_map.get(c, c), "prerequisiteId": cls.id_map.get(p, p),
                          "strength": s, "reason": r} for (c, p, s, r) in ing_edges.EDGES]

    def test_real_edges_pass(self):
        """真实 EDGES 替换 draft_ 端点后，对真实 topics 布局检查返回空列表。"""
        self.assertEqual(len(self.new_ids), 16)
        self.assertEqual(len(self.new_edges), 47)
        probs = ing_lib.check_edge_structure(self.topics, self.base_edges, self.new_edges, self.new_ids,
                                             expected_counts=(47, 39, 8), min_reason_cjk=9)
        self.assertEqual(probs, [])
        self.assertTrue(all(not str(e["topicId"]).startswith("draft_") and
                            not str(e["prerequisiteId"]).startswith("draft_") for e in self.new_edges))

    def test_real_edges_with_injected_faults_are_reported(self):
        """在真实边集上注入故障：少一条、未替换的 draft_ 端点、与基线重复，均被准确报出。"""
        edges = copy.deepcopy(self.new_edges)
        dropped = edges.pop()
        probs = ing_lib.check_edge_structure(self.topics, self.base_edges, edges, self.new_ids,
                                             expected_counts=(47, 39, 8), min_reason_cjk=9)
        kinds = Counter(classify(p)[:2] for p in probs if classify(p)[0] == "count")
        self.assertIn(("count", "total"), kinds)
        self.assertIn("实际 46", [p for p in probs if classify(p)[:2] == ("count", "total")][0].message)

        bad = copy.deepcopy(self.new_edges)
        bad[0]["prerequisiteId"] = "draft_G1a"                       # 未替换的 draft_ 端点
        probs = ing_lib.check_edge_structure(self.topics, self.base_edges, bad, self.new_ids,
                                             expected_counts=(47, 39, 8), min_reason_cjk=9)
        self.assertEqual([classify(p) for p in probs],
                         [("dangling", "%s ← draft_G1a" % bad[0]["topicId"], ("draft_G1a",))])

        base0 = self.base_edges[0]
        dup = copy.deepcopy(self.new_edges)
        dup[0]["topicId"], dup[0]["prerequisiteId"] = base0["topicId"], base0["prerequisiteId"]
        probs = ing_lib.check_edge_structure(self.topics, self.base_edges, dup, self.new_ids,
                                             expected_counts=None, min_reason_cjk=9)
        self.assertIn(("dup", "%s ← %s" % (base0["topicId"], base0["prerequisiteId"])),
                      [classify(p) for p in probs])
        self.assertIsNotNone(dropped)


if __name__ == "__main__":
    unittest.main()
