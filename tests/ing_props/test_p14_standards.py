"""Property 14：课标条目校验。

被测：ing_lib.check_standards(topics, std_items, only_ids=None, min_count=1) 与 ing_lib.std_items_from_file。
合规的知识点：standards 是数组、长度 1–3、每项是 dict、id 是非空字符串且在课标表内、confidence ∈ {exact, inferred}、
同一知识点内 id 互不相同。违规按类别判定（独立参考实现，不调用 validate / ing_lib）：
  missing 缺 standards 字段（或为 None）；not_list 不是数组；count 条数不在 1–3；non_dict 元素不是对象；
  no_id 缺 id / id 不是非空字符串；dup 同点内 id 重复；unknown_id id 不在表内；bad_conf confidence 非法或缺失。
validate.check_topic_standards 对缺 id 或非对象的元素会跳过后续检查，所以 bad_conf 只对带有效 id 的元素计。

Validates: Requirements 5.1, 5.2
"""
import copy
import json
import os
import sys
import tempfile
import unittest
from collections import defaultdict

sys.dont_write_bytecode = True
# 不在仓库内生成 .hypothesis/ 缓存目录
os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY",
                      os.path.join(tempfile.gettempdir(), "ing_hypothesis"))
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402
import validate  # noqa: E402

MISSING = object()           # 标记：topic 里不写 standards 键
VALID_CONF = ("exact", "inferred")


# ---- 独立参考实现 -----------------------------------------------------------------

def ref_violations(topic, table):
    """返回该知识点违反的类别集合；空集 = 合规。"""
    v = set()
    if "standards" not in topic or topic["standards"] is None:
        v.add("missing")
    sts = topic.get("standards")
    if "standards" in topic and not isinstance(sts, list):
        v.add("not_list")
    if not isinstance(sts, list):
        return v
    if len(sts) < 1 or len(sts) > 3:
        v.add("count")
    seen = []
    for s in sts:
        if not isinstance(s, dict):
            v.add("non_dict")
            continue
        sid = s.get("id")
        if not (isinstance(sid, str) and sid.strip() != ""):
            v.add("no_id")
            continue
        if sid in seen:
            v.add("dup")
        seen.append(sid)
        if sid not in table:
            v.add("unknown_id")
        if s.get("confidence") not in VALID_CONF:
            v.add("bad_conf")
    return v


def detect(problems):
    """把某个知识点的 Problem 列表按消息归类；认不出的归为 "?"，让相等断言失败。"""
    cats = set()
    for p in problems:
        m = p.message
        if p.code == "R5.1":
            cats.add("missing" if "缺少 standards 字段" in m else "count")
        elif p.code != "R5.8":
            cats.add("?")
        elif "必须是数组" in m:
            cats.add("not_list")
        elif "不是对象" in m:
            cats.add("non_dict")
        elif "缺少 id" in m:
            cats.add("no_id")
        elif "重复引用课标条目" in m:
            cats.add("dup")
        elif "不存在于" in m:
            cats.add("unknown_id")
        elif "confidence 只能是" in m:
            cats.add("bad_conf")
        elif "超过" in m:
            cats.add("count")
        else:
            cats.add("?")
    return cats


# ---- 生成器 -----------------------------------------------------------------------

OUTSIDE = ["cms-2022:4.GG.%02d" % n for n in range(31, 41)] + ["cms-2022:9.XX.01"]
CONF_OK = st.sampled_from(VALID_CONF)
CONF_BAD = st.sampled_from(["certain", "", "EXACT", None, 3, True])
NOTE = st.text(alphabet="甲乙丙丁近似对应", min_size=1, max_size=6)


def sid_of(table):
    return st.sampled_from(table)


def valid_element(table):
    return st.fixed_dictionaries({"id": sid_of(table), "confidence": CONF_OK}, optional={"note": NOTE})


def any_element(table):
    unknown = st.fixed_dictionaries({"id": st.sampled_from(OUTSIDE), "confidence": st.one_of(CONF_OK, CONF_BAD)})
    bad_conf = st.one_of(st.fixed_dictionaries({"id": sid_of(table), "confidence": CONF_BAD}),
                         st.fixed_dictionaries({"id": sid_of(table)}))                 # 缺 confidence 键
    no_id = st.one_of(st.fixed_dictionaries({"confidence": CONF_OK}),
                      st.fixed_dictionaries({"id": st.sampled_from(["", "  ", 5, None]), "confidence": CONF_OK}))
    non_dict = st.sampled_from(["cms-2022:4.GG.01", None, 7, [], ["a"]])
    ok = valid_element(table)
    return st.one_of(ok, ok, ok, unknown, bad_conf, no_id, non_dict)


def compliant_standards(table):
    """1–3 条、id 互不相同、都在表内、confidence 合法。"""
    return st.lists(st.sampled_from(table), min_size=1, max_size=3, unique=True).flatmap(
        lambda ids: st.tuples(*[st.fixed_dictionaries({"id": st.just(i), "confidence": CONF_OK},
                                                      optional={"note": NOTE}) for i in ids]).map(list))


def any_standards(table):
    comp = compliant_standards(table)
    rnd = st.lists(any_element(table), min_size=0, max_size=5)
    odd = st.one_of(st.just(MISSING), st.none(), st.sampled_from(["abc", {}, 5]))
    return st.one_of(comp, comp, rnd, rnd, rnd, odd)


def make_topics(stds):
    topics = []
    for i, s in enumerate(stds):
        t = {"id": "cnm_%03d" % (i + 1), "name": "知识点%d" % (i + 1)}
        if s is not MISSING:
            t["standards"] = s
        topics.append(t)
    return topics


def make_items(table):
    return {sid: {"id": sid, "domain": "图形与几何"} for sid in table}


@st.composite
def tables(draw):
    nums = draw(st.sets(st.integers(1, 30), min_size=1, max_size=15))
    return sorted("cms-2022:4.GG.%02d" % n for n in nums)


@st.composite
def worlds(draw, compliant_only=False):
    table = draw(tables())
    gen = compliant_standards(table) if compliant_only else any_standards(table)
    stds = draw(st.lists(gen, min_size=0, max_size=8))
    return table, make_topics(stds)


def group(problems):
    by = defaultdict(list)
    for p in problems:
        by[p.where].append(p)
    return by


class TestP14Standards(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 14: 课标条目校验
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_problems_match_reference_per_topic(self, w):
        """按知识点分类与参考一致：合规的不出现，违规的每一类都有 Problem 指向它，不漏报不冤报。"""
        table, topics = w
        probs = ing_lib.check_standards(topics, make_items(table))
        for p in probs:
            self.assertIsInstance(p, ing_lib.Problem)
        by = group(probs)
        self.assertLessEqual(set(by), {t["id"] for t in topics})
        for t in topics:
            want = ref_violations(t, set(table))
            got = by.get(t["id"], [])
            self.assertEqual(detect(got), want, (t, got))
            if not want:
                self.assertEqual(got, [])

    # Feature: draft-nodes-ingestion, Property 14: 课标条目校验
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds(compliant_only=True))
    def test_all_compliant_returns_empty(self, w):
        """全部合规（条数 1–3、id 在表内且不重复、confidence 合法）时返回空列表。"""
        table, topics = w
        for t in topics:
            self.assertEqual(ref_violations(t, set(table)), set())
        self.assertEqual(ing_lib.check_standards(topics, make_items(table)), [])

    # Feature: draft-nodes-ingestion, Property 14: 课标条目校验
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds(), data=st.data())
    def test_only_ids_limits_scope(self, w, data):
        """only_ids 限定范围：范围外的违规不被报告；范围内逐点与参考一致；不在 topics 里的 id 单独报告。"""
        table, topics = w
        tids = [t["id"] for t in topics]
        sel = data.draw(st.sets(st.sampled_from(tids), max_size=len(tids))) if tids else set()
        ghosts = data.draw(st.sets(st.sampled_from(["cnm_900", "cnm_901"]), max_size=2))
        only = sorted(sel | ghosts)
        probs = ing_lib.check_standards(topics, make_items(table), only_ids=only)
        by = group(probs)
        want_where = {t["id"] for t in topics
                      if t["id"] in sel and ref_violations(t, set(table))} | ghosts
        self.assertEqual(set(by), want_where)
        for t in topics:
            if t["id"] in sel:
                self.assertEqual(detect(by.get(t["id"], [])), ref_violations(t, set(table)))
            else:
                self.assertNotIn(t["id"], by)             # 范围外的违规不报告
        for g in ghosts:
            self.assertEqual([p.code for p in by[g]], ["R5.8"])
            self.assertIn("不在 topics", by[g][0].message)

    # Feature: draft-nodes-ingestion, Property 14: 课标条目校验
    @settings(max_examples=100, deadline=None, database=None)
    @given(table=tables(), n=st.integers(0, 3), m=st.integers(0, 3), data=st.data())
    def test_min_count_threshold(self, table, n, m, data):
        """min_count 可调：n 条合法映射在 n >= m 时通过，否则恰有一条 R5.1 指向该点。"""
        n = min(n, len(table))
        ids = data.draw(st.lists(st.sampled_from(table), min_size=n, max_size=n, unique=True))
        stds = [{"id": i, "confidence": "inferred"} for i in ids]
        topics = make_topics([stds])
        probs = ing_lib.check_standards(topics, make_items(table), min_count=m)
        if n >= m:
            self.assertEqual(probs, [])
        else:
            self.assertEqual([(p.code, p.where) for p in probs], [("R5.1", "cnm_001")])

    # Feature: draft-nodes-ingestion, Property 14: 课标条目校验
    @settings(max_examples=100, deadline=None, database=None)
    @given(table=tables(), items=st.lists(st.one_of(
        st.fixed_dictionaries({"id": st.text(alphabet="abcxyz:.0123456789", min_size=1, max_size=8)},
                              optional={"domain": st.text(max_size=3)}),
        st.fixed_dictionaries({"domain": st.text(max_size=3)}),
        st.sampled_from([None, 3, "x", []])), max_size=8))
    def test_std_items_from_file_shape(self, table, items):
        """{"items":[…]} -> {id: item}（只收带 id 的对象，后出现的同 id 覆盖前面的）；已是 {id: item} 的字典原样返回。"""
        obj = {"source": "测试", "items": items}
        got = ing_lib.std_items_from_file(obj)
        want = {}
        for it in items:
            if isinstance(it, dict) and "id" in it:
                want[it["id"]] = it
        self.assertEqual(got, want)
        for k, v in got.items():
            self.assertEqual(v["id"], k)
        plain = make_items(table)
        self.assertIs(ing_lib.std_items_from_file(plain), plain)
        # 文件形状可直接交给 check_standards，结果与先转成 {id: item} 相同
        topics = make_topics([[{"id": table[0], "confidence": "exact"}], [{"id": "cms-2022:9.XX.01", "confidence": "exact"}]])
        file_shape = {"items": [{"id": s} for s in table]}
        self.assertEqual(ing_lib.check_standards(topics, file_shape),
                         ing_lib.check_standards(topics, ing_lib.std_items_from_file(file_shape)))

    # Feature: draft-nodes-ingestion, Property 14: 课标条目校验
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds(), data=st.data())
    def test_no_mutation_and_validate_errors_unchanged(self, w, data):
        """调用不修改入参；调用前后 validate.errors 内容与对象身份都不变（即使里面已有别的错误）。"""
        table, topics = w
        items = make_items(table)
        only = data.draw(st.one_of(st.none(), st.lists(st.sampled_from([t["id"] for t in topics] + ["cnm_900"]), max_size=5)))
        before = (copy.deepcopy(topics), copy.deepcopy(items), copy.deepcopy(only))
        self.assertIs(ing_lib._validate(), validate)
        errors_obj = validate.errors
        saved = list(errors_obj)
        try:
            errors_obj[:] = saved + ["预置错误A", "预置错误B"]
            snapshot = list(validate.errors)
            ing_lib.check_standards(topics, items, only_ids=only)
            self.assertIs(validate.errors, errors_obj)
            self.assertEqual(list(validate.errors), snapshot)
        finally:
            errors_obj[:] = saved
        self.assertEqual((topics, items, only), before)

    # ---- 真实数据示例 ----------------------------------------------------------------

    @staticmethod
    def _load(name):
        with open(os.path.join(ROOT, "data", name), "r", encoding="utf-8") as f:
            return json.load(f)

    def test_real_new_nodes_and_patches_are_compliant(self):
        """16 个新节点（经 make_standards 转成写入形式）与 cnm_192 / cnm_130 补丁后的 standards 全部合规。"""
        import ing_nodes

        std = ing_lib.std_items_from_file(self._load("cn-curriculum-standards.json"))
        id_map = ing_lib.assign_ids(ing_nodes.NODES)
        self.assertEqual(len(id_map), 16)
        new_topics = []
        for n in ing_nodes.NODES:
            self.assertTrue(1 <= len(n["standards"]) <= 3, n["draft_id"])
            new_topics.append({"id": id_map[n["draft_id"]], "name": n["name"],
                               "standards": ing_lib.make_standards(n["standards"], n["std_note"])})
        self.assertEqual(ing_lib.check_standards(new_topics, std), [])

        real = {t["id"]: t for t in self._load("topics.json")}
        patched = [ing_lib.apply_patch(real[tid], p) for tid, p in ing_nodes.PATCHES.items()]
        self.assertEqual(sorted(t["id"] for t in patched), ["cnm_130", "cnm_192"])
        self.assertEqual({t["id"]: len(t["standards"]) for t in patched}, {"cnm_130": 2, "cnm_192": 3})
        self.assertEqual(ing_lib.check_standards(patched, std), [])

        # 并入真实 topics 后，用 only_ids 限定到这 18 个节点，同样合规
        ids = {t["id"] for t in patched} | {t["id"] for t in new_topics}
        merged = [next((p for p in patched if p["id"] == t["id"]), t) for t in real.values()]
        merged = [t for t in merged if t["id"] not in {n["id"] for n in new_topics}] + new_topics
        self.assertEqual(len(ids), 18)
        self.assertEqual(ing_lib.check_standards(merged, std, only_ids=ids), [])

    def test_real_cnm130_cnm192_current_state(self):
        """未入库的真实 topics.json 里 cnm_130、cnm_192 的 standards 为空，各报一条 R5.1（已知现状）。
        若已入库（standards 非空），则这两个节点应当合规。"""
        std = ing_lib.std_items_from_file(self._load("cn-curriculum-standards.json"))
        topics = self._load("topics.json")
        only = {"cnm_130", "cnm_192"}
        by_id = {t["id"]: t for t in topics}
        probs = ing_lib.check_standards(topics, std, only_ids=only)
        if all(by_id[i].get("standards") == [] for i in only):
            self.assertEqual(sorted((p.code, p.where) for p in probs),
                             [("R5.1", "cnm_130"), ("R5.1", "cnm_192")])
            for p in probs:
                self.assertIn("至少需要 1 条", p.message)
        else:
            self.assertEqual(probs, [])


if __name__ == "__main__":
    unittest.main()
