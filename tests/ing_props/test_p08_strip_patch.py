"""Property 8：剥离与补丁往返。

被测：ing_lib.apply_patch / revert_patch / strip_own / make_standards。
约定（读自 ing_lib.py / ing_nodes.py）：
  * patch = {"pre": {...补丁前字段...}, "post": {...目标字段, "std_note": ...}}；
    post["standards"] 是 (id, confidence) 或 (id, confidence, note) 元组列表，std_note 落到每条没有自带 note 的映射；
  * strip_own 返回 SimpleNamespace(topics_full, topics, moved, dependencies, questions, removed, reverted)。

Validates: Requirements 5.4, 8.6
"""
import copy
import os
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
# 不在仓库内生成 .hypothesis/ 缓存目录
os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY",
                      os.path.join(tempfile.gettempdir(), "ing_hypothesis"))
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402
import ing_nodes  # noqa: E402

OWN = sorted(ing_lib.OWN_IDS)
TARGETS = ["cnm_130", "cnm_192"]
PATCH_FIELDS = ["grade", "semester", "chapter", "standards"]
TOPIC_KEYS = ["id", "name", "domain", "type", "description", "grade", "semester", "chapter", "standards"]

# ---- 策略 --------------------------------------------------------------------------------------

TEXT = st.text(alphabet="abcxyz0123中文数学", min_size=1, max_size=6)
CONF = st.sampled_from(["exact", "inferred"])
STD_ID = st.integers(1, 70).map(lambda n: "cms-2022:4.GG.%d" % n)
STD_DICT = st.fixed_dictionaries({"id": STD_ID, "confidence": CONF}, optional={"note": TEXT})
STD_TUPLE = st.one_of(
    st.tuples(STD_ID, CONF),
    st.tuples(STD_ID, CONF, st.one_of(st.just(""), TEXT)),
)
GRADE = st.integers(7, 9)
SEMESTER = st.sampled_from(["上", "下"])
STD_NOTE = st.one_of(st.none(), st.just(""), TEXT)

POST_VALUE = {
    "grade": GRADE,
    "semester": SEMESTER,
    "chapter": TEXT,
    "standards": st.lists(STD_TUPLE, min_size=0, max_size=3),
}
PRE_VALUE = {
    "grade": GRADE,
    "semester": SEMESTER,
    "chapter": TEXT,
    "standards": st.lists(STD_DICT, min_size=0, max_size=3),
}


@st.composite
def topics(draw, tid=None):
    """随机 topic：字段齐全，键的顺序随机，另带无关字段。"""
    vals = {
        "id": tid if tid is not None else draw(TEXT.map(lambda s: "cnm_x" + s)),
        "name": draw(TEXT),
        "domain": draw(TEXT),
        "type": draw(TEXT),
        "description": draw(TEXT),
        "grade": draw(GRADE),
        "semester": draw(SEMESTER),
        "chapter": draw(TEXT),
        "standards": draw(st.lists(STD_DICT, min_size=0, max_size=3)),
    }
    order = draw(st.permutations(TOPIC_KEYS))
    return {k: vals[k] for k in order}


@st.composite
def post_fields(draw, min_size=0):
    """post：grade/semester/chapter/standards 的随机子集 + 可选 std_note。"""
    keys = draw(st.lists(st.sampled_from(PATCH_FIELDS), unique=True, min_size=min_size, max_size=4))
    post = {k: draw(POST_VALUE[k]) for k in keys}
    note = draw(STD_NOTE)
    if note is not None and (draw(st.booleans()) or "standards" in post):
        post["std_note"] = note
    return post


@st.composite
def free_patches(draw):
    """pre 与 x 无关的补丁：pre 取与 post 同键的任意值。"""
    post = draw(post_fields())
    pre = {k: draw(PRE_VALUE[k]) for k in post if k != "std_note"}
    return {"pre": pre, "post": post}


def expected_items(std_pairs, std_note):
    out = []
    for p in std_pairs:
        item = {"id": p[0], "confidence": p[1]}
        own = p[2] if len(p) > 2 else None
        note = own or std_note
        if note:
            item["note"] = note
        out.append(item)
    return out


# ---- 随机世界 ----------------------------------------------------------------------------------

def interleave(draw, base, extra):
    """把 extra 逐个插入 base 的随机位置，base 内部的相对顺序不变。"""
    out = list(base)
    for item in extra:
        out.insert(draw(st.integers(0, len(out))), item)
    return out


@st.composite
def worlds(draw):
    """返回 (U, I, pre_state, patches, moved_ids)：
    U = 从未入库的世界；I = U + 本脚本写入物（cnm_316–331 的节点 / 边 / 题）+ 已打补丁的 cnm_192 / cnm_130。
    """
    plain_nums = draw(st.lists(st.integers(1, 315).filter(lambda n: n not in (130, 192)),
                               unique=True, min_size=0, max_size=10))
    targets = draw(st.lists(st.sampled_from(TARGETS), unique=True, min_size=0, max_size=2))
    ids = draw(st.permutations(["cnm_%03d" % n for n in plain_nums] + targets))

    patches, pre_state = {}, {}
    u_topics, i_topics = [], []
    for tid in ids:
        t = draw(topics(tid))
        if tid in targets:
            post = draw(post_fields(min_size=1))
            pre = {k: draw(PRE_VALUE[k]) for k in post if k != "std_note"}
            for k, v in pre.items():             # U 中的目标节点处于补丁前状态
                t[k] = v
            patches[tid] = {"pre": pre, "post": post}
            pre_state[tid] = pre
            u_topics.append(t)
            i_topics.append(ing_lib.apply_patch(t, patches[tid]))
        else:
            u_topics.append(t)
            i_topics.append(t)

    own_present = draw(st.lists(st.sampled_from(OWN), unique=True, min_size=0, max_size=6))
    own_topics = [draw(topics(o)) for o in own_present]
    i_topics = interleave(draw, i_topics, own_topics)

    plain_ids = list(ids)
    pool_all = plain_ids + OWN
    edge_n = [0]

    def edge(a, b):
        edge_n[0] += 1
        return {"topicId": a, "prerequisiteId": b, "strength": draw(st.sampled_from(["hard", "soft"])),
                "reason": "理由%d" % edge_n[0]}

    u_edges = []
    if plain_ids:
        for _ in range(draw(st.integers(0, 8))):
            u_edges.append(edge(draw(st.sampled_from(plain_ids)), draw(st.sampled_from(plain_ids))))
    own_edges = []
    for _ in range(draw(st.integers(0, 6))):
        o = draw(st.sampled_from(OWN))
        other = draw(st.sampled_from(pool_all))
        own_edges.append(edge(o, other) if draw(st.booleans()) else edge(other, o))
    i_edges = interleave(draw, u_edges, own_edges)

    q_n = [0]

    def question(tid):
        q_n[0] += 1
        return {"id": "%s_q%d" % (tid, q_n[0]), "topicId": tid, "difficulty": draw(st.sampled_from(["basic", "standard"])),
                "prompt": draw(TEXT)}

    u_qs = []
    if plain_ids:
        for _ in range(draw(st.integers(0, 8))):
            u_qs.append(question(draw(st.sampled_from(plain_ids))))
    own_qs = [question(draw(st.sampled_from(OWN))) for _ in range(draw(st.integers(0, 6)))]
    i_qs = interleave(draw, u_qs, own_qs)

    moved_ids = draw(st.lists(st.sampled_from(targets), unique=True, max_size=2)) if targets else []
    U = {"topics": u_topics, "dependencies": u_edges, "questions": u_qs}
    I = {"topics": i_topics, "dependencies": i_edges, "questions": i_qs}
    return U, I, pre_state, patches, moved_ids


def snapshot(r):
    """strip_own 结果里与“基线”有关的部分（不含 removed / reverted 计数）。"""
    return (r.topics_full, r.topics, r.moved, r.dependencies, r.questions)


def as_data(r):
    return {"topics": r.topics_full, "dependencies": r.dependencies, "questions": r.questions}


# ---- 补丁往返 ----------------------------------------------------------------------------------

class TestP08Patch(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 8: 剥离与补丁往返
    @settings(max_examples=100, deadline=None, database=None)
    @given(x=topics(), post=post_fields(), whole=st.booleans())
    def test_roundtrip_when_pre_matches(self, x, post, whole):
        """pre 与 x 在补丁字段上一致时，revert(apply(x)) 逐字段等于 x（含键的顺序）。"""
        pre = {k: copy.deepcopy(x[k]) for k in post if k != "std_note"}
        patch = {"pre": pre, "post": post}
        x0 = copy.deepcopy(x)
        applied = ing_lib.apply_patch(x, patch if whole else post)
        back = ing_lib.revert_patch(applied, patch if whole else pre)
        self.assertEqual(back, x0)
        self.assertEqual(list(back.keys()), list(x0.keys()))
        self.assertEqual(x, x0)                          # 入参不被修改

    # Feature: draft-nodes-ingestion, Property 8: 剥离与补丁往返
    @settings(max_examples=100, deadline=None, database=None)
    @given(x=topics(), patch=free_patches())
    def test_revert_restores_pre_and_keeps_others(self, x, patch):
        """revert(apply(x), pre)：补丁字段 = pre 的值，其它字段 = x 的值，键的顺序不变。"""
        pre, post = patch["pre"], patch["post"]
        x0, patch0 = copy.deepcopy(x), copy.deepcopy(patch)
        back = ing_lib.revert_patch(ing_lib.apply_patch(x, patch), pre)
        for k in x0:
            if k in pre:
                want = ing_lib.make_standards(pre[k]) if k == "standards" else pre[k]
                self.assertEqual(back[k], want, k)
            else:
                self.assertEqual(back[k], x0[k], k)
        self.assertEqual(list(back.keys()), list(x0.keys()))
        self.assertEqual((x, patch), (x0, patch0))       # 入参与补丁都不被修改

    # Feature: draft-nodes-ingestion, Property 8: 剥离与补丁往返
    @settings(max_examples=100, deadline=None, database=None)
    @given(x=topics(), patch=free_patches(), whole=st.booleans())
    def test_apply_only_changes_listed_fields(self, x, patch, whole):
        """apply_patch 只改 post 里列出的字段、不改入参、已有键位置不变；standards 每条含 id/confidence，std_note 非空时有 note。"""
        post = patch["post"]
        x0, patch0 = copy.deepcopy(x), copy.deepcopy(patch)
        out = ing_lib.apply_patch(x, patch if whole else post)
        self.assertEqual((x, patch), (x0, patch0))
        self.assertIsNot(out, x)
        self.assertEqual(list(out.keys()), list(x0.keys()))          # 已有键位置不变，且没有新增键（含 std_note）
        self.assertNotIn("std_note", out)
        for k in x0:
            if k in post and k != "std_note":
                if k == "standards":
                    self.assertEqual(out[k], expected_items(post[k], post.get("std_note")))
                else:
                    self.assertEqual(out[k], post[k])
            else:
                self.assertEqual(out[k], x0[k], k)
        if "standards" in post:
            note = post.get("std_note")
            for item, p in zip(out["standards"], post["standards"]):
                self.assertEqual(item["id"], p[0])
                self.assertEqual(item["confidence"], p[1])
                own = p[2] if len(p) > 2 else None
                if note or own:
                    self.assertTrue(item.get("note"))
                    self.assertEqual(item["note"], own or note)
                else:
                    self.assertNotIn("note", item)
        # 再打一次补丁结果不变
        self.assertEqual(ing_lib.apply_patch(out, patch if whole else post), out)

    # Feature: draft-nodes-ingestion, Property 8: 剥离与补丁往返
    @settings(max_examples=100, deadline=None, database=None)
    @given(x=topics(), post=post_fields(min_size=1))
    def test_apply_does_not_alias_patch(self, x, post):
        """apply 的结果不与补丁共享可变对象：改结果不影响补丁。"""
        post0 = copy.deepcopy(post)
        out = ing_lib.apply_patch(x, post)
        for v in out.values():
            if isinstance(v, list):
                v.append("污染")
        self.assertEqual(post, post0)


# ---- strip_own ---------------------------------------------------------------------------------

class TestP08Strip(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 8: 剥离与补丁往返
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_strip_removes_own_reverts_patches_keeps_rest(self, w):
        """不含本脚本写入物；补丁节点还原为 pre；moved 被取出；其余逐个相等且相对顺序不变；removed 计数正确；入参不变。"""
        U, I, pre_state, patches, moved_ids = w
        I0, U0 = copy.deepcopy(I), copy.deepcopy(U)
        r = ing_lib.strip_own(I, pre_state, moved_ids)
        self.assertEqual(I, I0)                                       # 入参不被修改
        self.assertEqual(pre_state, {k: v["pre"] for k, v in patches.items()})

        # 1. 不含 OWN_IDS 的节点 / 边（任一端点）/ 题
        for lst in (r.topics_full, r.topics, r.moved):
            self.assertTrue(all(t["id"] not in ing_lib.OWN_IDS for t in lst))
        self.assertTrue(all(e["topicId"] not in ing_lib.OWN_IDS and e["prerequisiteId"] not in ing_lib.OWN_IDS
                            for e in r.dependencies))
        self.assertTrue(all(q["topicId"] not in ing_lib.OWN_IDS for q in r.questions))

        # 2. 其余元素逐个相等、相对顺序不变（即 I 中非本脚本写入的元素按原序）
        keep_t = [t for t in I["topics"] if t["id"] not in ing_lib.OWN_IDS]
        self.assertEqual([t["id"] for t in r.topics_full], [t["id"] for t in keep_t])
        for got, src in zip(r.topics_full, keep_t):
            if src["id"] in pre_state:
                # 补丁节点被还原为 pre：补丁字段 = pre，其它字段 = 入库后的值
                for k, v in src.items():
                    if k in pre_state[src["id"]]:
                        want = ing_lib.make_standards(pre_state[src["id"]][k]) if k == "standards" else pre_state[src["id"]][k]
                        self.assertEqual(got[k], want)
                    else:
                        self.assertEqual(got[k], v)
                self.assertEqual(list(got.keys()), list(src.keys()))
            else:
                self.assertEqual(got, src)
        self.assertEqual(r.dependencies, [e for e in I["dependencies"]
                                          if e["topicId"] not in ing_lib.OWN_IDS and e["prerequisiteId"] not in ing_lib.OWN_IDS])
        self.assertEqual(r.questions, [q for q in I["questions"] if q["topicId"] not in ing_lib.OWN_IDS])

        # 3. 还原后恰好等于从未入库的世界
        self.assertEqual(r.topics_full, U["topics"])
        self.assertEqual(r.dependencies, U["dependencies"])
        self.assertEqual(r.questions, U["questions"])

        # 4. moved 节点被取出：topics 无它，topics_full 有它
        moved_set = set(moved_ids)
        self.assertEqual([t["id"] for t in r.moved], [t["id"] for t in U["topics"] if t["id"] in moved_set])
        self.assertTrue(all(t["id"] not in moved_set for t in r.topics))
        self.assertEqual(r.topics, [t for t in U["topics"] if t["id"] not in moved_set])
        full_ids = [t["id"] for t in r.topics_full]
        for m in moved_set:
            self.assertEqual(full_ids.count(m), 1)
        for t in r.moved:                                             # 取出的节点已是补丁前字段
            self.assertIn(t, r.topics_full)

        # 5. removed 计数 = 被删除个数；reverted = 补丁字段确实变化的节点
        self.assertEqual(r.removed, {
            "topics": sum(1 for t in I0["topics"] if t["id"] in ing_lib.OWN_IDS),
            "dependencies": sum(1 for e in I0["dependencies"]
                                if e["topicId"] in ing_lib.OWN_IDS or e["prerequisiteId"] in ing_lib.OWN_IDS),
            "questions": sum(1 for q in I0["questions"] if q["topicId"] in ing_lib.OWN_IDS),
        })
        self.assertEqual(r.reverted, [t["id"] for t, u in zip(keep_t, U0["topics"]) if t != u])
        self.assertEqual(len(I["topics"]) - r.removed["topics"], len(r.topics_full))
        self.assertEqual(len(r.topics) + len(r.moved), len(r.topics_full))

    # Feature: draft-nodes-ingestion, Property 8: 剥离与补丁往返
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_independent_of_whether_ingested(self, w):
        """未入库的世界与“同一世界 + 本脚本写入物”剥离后得到完全相同的基线；未入库时 strip_own 是恒等变换。"""
        U, I, pre_state, _patches, moved_ids = w
        rI = ing_lib.strip_own(I, pre_state, moved_ids)
        rU = ing_lib.strip_own(U, pre_state, moved_ids)
        self.assertEqual(snapshot(rI), snapshot(rU))
        # 未入库：恒等、删除 0 条、没有还原
        self.assertEqual(rU.removed, {"topics": 0, "dependencies": 0, "questions": 0})
        self.assertEqual(rU.reverted, [])
        self.assertEqual(rU.topics_full, U["topics"])
        self.assertEqual(rU.dependencies, U["dependencies"])
        self.assertEqual(rU.questions, U["questions"])

    # Feature: draft-nodes-ingestion, Property 8: 剥离与补丁往返
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_idempotent(self, w):
        """对 strip_own 的结果再 strip_own 一次得到相同结果，且这次什么也没删、没还原。"""
        _U, I, pre_state, _patches, moved_ids = w
        r1 = ing_lib.strip_own(I, pre_state, moved_ids)
        r2 = ing_lib.strip_own(as_data(r1), pre_state, moved_ids)
        self.assertEqual(snapshot(r2), snapshot(r1))
        self.assertEqual(r2.removed, {"topics": 0, "dependencies": 0, "questions": 0})
        self.assertEqual(r2.reverted, [])
        # 显式传入默认 own_ids 与缺省一致
        r3 = ing_lib.strip_own(I, pre_state, moved_ids, own_ids=sorted(ing_lib.OWN_IDS))
        self.assertEqual(snapshot(r3), snapshot(r1))
        self.assertEqual((r3.removed, r3.reverted), (r1.removed, r1.reverted))

    # Feature: draft-nodes-ingestion, Property 8: 剥离与补丁往返
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds(), bad_pre=st.lists(st.integers(400, 410), unique=True, max_size=3),
           bad_moved=st.lists(st.integers(400, 410), unique=True, max_size=3))
    def test_missing_targets_raise_problem(self, w, bad_pre, bad_moved):
        """pre_state / moved_ids 指向不存在的节点时抛 Problem（code R8.6，where 列出全部缺失 id）。"""
        _U, I, pre_state, patches, moved_ids = w
        pre2 = dict(pre_state)
        for n in bad_pre:
            pre2["cnm_%d" % n] = {"grade": 7}
        moved2 = list(moved_ids) + ["cnm_%d" % n for n in bad_moved]
        absent = sorted({"cnm_%d" % n for n in bad_pre} | {"cnm_%d" % n for n in bad_moved})
        I0 = copy.deepcopy(I)
        if absent:
            with self.assertRaises(ing_lib.Problem) as cm:
                ing_lib.strip_own(I, pre2, moved2)
            self.assertEqual(cm.exception.code, "R8.6")
            self.assertEqual(cm.exception.where, ", ".join(absent))
        else:
            ing_lib.strip_own(I, pre2, moved2)               # 没有缺失目标时不抛
        self.assertEqual(I, I0)


# ---- 真实数据示例 ------------------------------------------------------------------------------

class TestP08RealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        world = ing_lib.load_world(ROOT)
        cls.data = {name: raw.obj for name, raw in world.items()}
        cls.patches = ing_nodes.PATCHES
        cls.pre_state = ing_lib.pre_state_from_patches(cls.patches)
        cls.moved_ids = ing_lib.moved_ids_from_patches(cls.patches)
        cls.ingested = any(t["id"] in ing_lib.OWN_IDS for t in cls.data["topics"])

    def test_strip_is_identity_on_real_uningested_data(self):
        """真实 data（未入库）上 strip_own 是恒等：removed 全 0、reverted 为空，三类对象逐个相等。"""
        if self.ingested:
            self.skipTest("data/ 已入库：恒等性只对入库前数据成立（幂等性见 test_idempotent_on_real_data）")
        before = copy.deepcopy(self.data)
        r = ing_lib.strip_own(self.data, self.pre_state, self.moved_ids)
        self.assertEqual(r.removed, {"topics": 0, "dependencies": 0, "questions": 0})
        self.assertEqual(r.reverted, [])
        self.assertEqual(r.topics_full, self.data["topics"])
        self.assertEqual(r.dependencies, self.data["dependencies"])
        self.assertEqual(r.questions, self.data["questions"])
        self.assertEqual([t["id"] for t in r.moved], ["cnm_192"])
        self.assertEqual(len(r.topics), len(self.data["topics"]) - 1)
        self.assertEqual(self.data, before)

    def test_idempotent_on_real_data(self):
        """真实数据（无论是否入库）上 strip_own 幂等。"""
        r1 = ing_lib.strip_own(self.data, self.pre_state, self.moved_ids)
        r2 = ing_lib.strip_own(as_data(r1), self.pre_state, self.moved_ids)
        self.assertEqual(snapshot(r2), snapshot(r1))
        self.assertEqual(r2.removed, {"topics": 0, "dependencies": 0, "questions": 0})
        self.assertEqual(r2.reverted, [])
        self.assertTrue(all(t["id"] not in ing_lib.OWN_IDS for t in r1.topics_full))

    def test_real_patches_apply_then_revert(self):
        """用 ing_nodes.PATCHES 对真实 cnm_192 / cnm_130 apply 再 revert 回到原对象。"""
        by_id = {t["id"]: t for t in self.data["topics"]}
        self.assertEqual(sorted(self.patches), ["cnm_130", "cnm_192"])
        for tid, patch in self.patches.items():
            t = by_id[tid]
            orig = copy.deepcopy(t)
            # 入库前：t 就是 pre 状态；入库后：先还原一次得到 pre 状态
            base = ing_lib.revert_patch(t, patch["pre"])
            if not self.ingested:
                self.assertEqual(base, orig, tid)
            patched = ing_lib.apply_patch(base, patch)
            self.assertEqual(t, orig)                                  # 入参不变
            for k, v in patch["post"].items():
                if k == "std_note":
                    continue
                if k == "standards":
                    self.assertEqual([s["id"] for s in patched[k]], [p[0] for p in v])
                    self.assertTrue(all(s["confidence"] == "inferred" and s.get("note") for s in patched[k]))
                else:
                    self.assertEqual(patched[k], v)
            self.assertNotEqual(patched, base)
            back = ing_lib.revert_patch(patched, patch["pre"])
            self.assertEqual(back, base, tid)
            self.assertEqual(list(back.keys()), list(base.keys()))
            for k in base:                                             # 补丁之外的字段全程不变
                if k not in patch["pre"]:
                    self.assertEqual(patched[k], base[k], k)


if __name__ == "__main__":
    unittest.main()
