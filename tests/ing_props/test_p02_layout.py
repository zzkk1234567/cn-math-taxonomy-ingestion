"""Property 2：布局保持原有顺序、章连续、新节点紧随章末。

测试 scripts/ing_lib.py 的 plan_layout（及与之配合的 assign_ids / strip_own / apply_patch）。

Validates: Requirements 3.5, 3.6, 3.7, 3.9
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
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402
import ing_nodes  # noqa: E402

VOLS = ["七上", "七下", "八上", "八下", "九上", "九下"]
SECTIONS = ["", "综合", "综合与实践", "拓展"]
# 无法按“册 第N章 章名 [节]”解析的章节串（以及非字符串）
BAD_CHAPTERS = ["", "八上", "八上 第一章", "八上 一章 名", "八上  第一章 名",
                "八上 第一章 名 综合 多余", " 八上 第一章 名", None, 123]


def chapter_str(vol, no, name, section=""):
    return " ".join([vol, "第%d章" % no, name] + ([section] if section else []))


# ---- 生成器 -----------------------------------------------------------------

@st.composite
def worlds(draw, with_moved=True):
    """基线 topics + 新节点 + 被迁移节点。

    基线：[小学 cnm_pNNN…] + [初中 cnm_NNN，按册升序、章内连续] + [高中 cnm_hNNN…]。
    小学 / 高中节点故意带上和初中章相同的章节串，检验它们不参与布局。
    """
    n_ch = draw(st.integers(1, 8))
    vols = sorted(draw(st.lists(st.sampled_from(VOLS), min_size=n_ch, max_size=n_ch)),
                  key=VOLS.index)
    counter = 0
    junior, keys = [], []
    for c, vol in enumerate(vols):
        name = "章名%d" % c
        keys.append((vol, "第%d章" % (c + 1), name))
        for _ in range(draw(st.integers(1, 4))):
            counter += 1
            junior.append({"id": "cnm_%03d" % counter,
                           "chapter": chapter_str(vol, c + 1, name, draw(st.sampled_from(SECTIONS)))})

    def foreign(prefix, n):
        out = []
        for i in range(n):
            k = draw(st.sampled_from(keys))
            ch = draw(st.sampled_from([" ".join(k), "一年级上册 第一单元 乙%d" % i, "必修一 第一章 丙%d" % i]))
            out.append({"id": "%s%03d" % (prefix, i + 1), "chapter": ch})
        return out

    prefix = foreign("cnm_p", draw(st.integers(0, 3)))
    suffix = foreign("cnm_h", draw(st.integers(0, 3)))
    base = prefix + junior + suffix

    def pick_chapter():
        c = draw(st.integers(0, n_ch - 1))
        return chapter_str(vols[c], c + 1, "章名%d" % c, "综合")

    nodes = [{"draft_id": "draft_%d" % i, "chapter": pick_chapter()}
             for i in range(draw(st.integers(0, 8)))]
    moved = []
    if with_moved:
        for i in range(draw(st.integers(0, 3))):
            counter += 1
            moved.append({"id": "cnm_%03d" % (400 + i), "chapter": pick_chapter()})
    return {"base": base, "nodes": nodes, "moved": moved, "keys": keys,
            "n_prefix": len(prefix), "n_suffix": len(suffix)}


def label(t):
    return t.get("draft_id") or t["id"]


def junior_key(t):
    """初中节点（cnm_NNN 或带 draft_id 的新节点）所属章键；其它节点返回 None。"""
    if "draft_id" in t or ing_lib.JUNIOR_RE.match(t["id"]):
        return ing_lib.chapter_key(t["chapter"])
    return None


def run(w):
    return ing_lib.plan_layout(w["base"], w["nodes"], w["moved"])


class TestP02Layout(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 2: 布局保持原有顺序、章连续、新节点紧随章末
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_base_order_kept_and_foreign_nodes_fixed(self, w):
        """去掉新节点与迁移节点后等于基线；小学 / 高中节点的位置不变（R3.5、3.9）。"""
        out = run(w)
        added = {id(x) for x in w["nodes"] + w["moved"]}
        self.assertEqual([t for t in out if id(t) not in added], w["base"])
        self.assertEqual(len(out), len(w["base"]) + len(w["nodes"]) + len(w["moved"]))
        # 小学在最前、高中在最后，绝对位置不变
        n_p, n_h = w["n_prefix"], w["n_suffix"]
        self.assertEqual(out[:n_p], w["base"][:n_p])
        if n_h:
            self.assertEqual(out[-n_h:], w["base"][-n_h:])
        for i, t in enumerate(out[:n_p]):
            self.assertIs(t, w["base"][i])

    # Feature: draft-nodes-ingestion, Property 2: 布局保持原有顺序、章连续、新节点紧随章末
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_new_nodes_follow_chapter_end_in_order(self, w):
        """每章：章末基线节点之后紧跟该章新节点（传入顺序），再跟该章迁移节点（R3.7）。"""
        out = run(w)
        pos = {id(t): i for i, t in enumerate(out)}
        for key in w["keys"]:
            members = [t for t in w["base"] if junior_key(t) == key]
            last = members[-1]
            want = [t for t in w["nodes"] if ing_lib.chapter_key(t["chapter"]) == key] \
                 + [t for t in w["moved"] if ing_lib.chapter_key(t["chapter"]) == key]
            i = pos[id(last)]
            got = out[i + 1:i + 1 + len(want)]
            self.assertEqual([label(t) for t in got], [label(t) for t in want], key)
            for a, b in zip(got, want):
                self.assertIs(a, b)
            # 章末基线节点之前不会混入新节点
            before = out[:i + 1]
            self.assertFalse([t for t in before if id(t) in {id(x) for x in want}])

    # Feature: draft-nodes-ingestion, Property 2: 布局保持原有顺序、章连续、新节点紧随章末
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_chapters_stay_contiguous(self, w):
        """布局后每个章（册、章号、章名）在数组中仍然连续，章的先后次序不变（R3.5）。"""
        out = run(w)
        seen_order, last_key, closed = [], None, set()
        for t in out:
            k = junior_key(t)
            if k is None:
                if last_key is not None:
                    closed.add(last_key)
                    last_key = None
                continue
            if k != last_key:
                self.assertNotIn(k, closed, "章被拆开：%r" % (k,))
                if last_key is not None:
                    closed.add(last_key)
                seen_order.append(k)
                last_key = k
        self.assertEqual(seen_order, w["keys"])

    # Feature: draft-nodes-ingestion, Property 2: 布局保持原有顺序、章连续、新节点紧随章末
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_inputs_not_mutated_and_result_is_new_list(self, w):
        """入参不被修改（深拷贝比较）；返回新数组，元素对象与入参共享。"""
        snap = copy.deepcopy(w)
        out = run(w)
        self.assertEqual(w, snap)
        self.assertIsNot(out, w["base"])
        originals = {id(t) for t in w["base"] + w["nodes"] + w["moved"]}
        self.assertTrue(all(id(t) in originals for t in out))

    # Feature: draft-nodes-ingestion, Property 2: 布局保持原有顺序、章连续、新节点紧随章末
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds())
    def test_idempotent_and_identity_without_new_nodes(self, w):
        """同一输入两次结果相同；剥掉新增再重排得到同一结果；无新节点时恒等于基线。"""
        out1, out2 = run(w), run(w)
        self.assertEqual(out1, out2)
        added = {id(x) for x in w["nodes"] + w["moved"]}
        again = ing_lib.plan_layout([t for t in out1 if id(t) not in added], w["nodes"], w["moved"])
        self.assertEqual(again, out1)
        self.assertEqual(ing_lib.plan_layout(w["base"], [], []), w["base"])
        self.assertEqual(ing_lib.plan_layout(w["base"], [], ()), w["base"])

    # Feature: draft-nodes-ingestion, Property 2: 布局保持原有顺序、章连续、新节点紧随章末
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds(), data=st.data())
    def test_missing_chapter_rejected_listing_all_missing(self, w, data):
        """章键不存在：抛 Problem(R3.6)，message 列出全部缺失的章；入参不变（R3.6）。"""
        bad = []
        for i in range(data.draw(st.integers(1, 3))):
            vol, no, name = data.draw(st.sampled_from(w["keys"]))
            part = data.draw(st.integers(0, 2))
            if part == 0:
                vol += "X"
            elif part == 1:
                no = no[:-1] + "X章"
            else:
                name += "X"
            key = (vol, no, name)
            self.assertNotIn(key, w["keys"])
            bad.append({"draft_id": "bad_%d" % i, "chapter": " ".join(key + ("综合",))})
        nodes = list(w["nodes"])
        moved = list(w["moved"])
        for b in bad:   # 缺失章的节点随机混进 nodes 或 moved，位置也随机
            if data.draw(st.booleans()):
                nodes.insert(data.draw(st.integers(0, len(nodes))), b)
            else:
                moved.insert(data.draw(st.integers(0, len(moved))), dict(b, id="cnm_9%02d" % len(moved)))
        snap = copy.deepcopy((w["base"], nodes, moved))
        with self.assertRaises(ing_lib.Problem) as cm:
            ing_lib.plan_layout(w["base"], nodes, moved)
        e = cm.exception
        self.assertEqual(e.code, "R3.6")
        for b in bad:
            self.assertIn(b["chapter"].rsplit(" ", 1)[0], e.message)
            self.assertIn(b["draft_id"], e.message)
        self.assertEqual((w["base"], nodes, moved), snap)

    # Feature: draft-nodes-ingestion, Property 2: 布局保持原有顺序、章连续、新节点紧随章末
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=worlds(), bad_chapter=st.sampled_from(BAD_CHAPTERS), in_moved=st.booleans(),
           pos=st.integers(0, 10))
    def test_unparseable_chapter_rejected(self, w, bad_chapter, in_moved, pos):
        """章节串无法解析：抛 Problem(R3.4)；入参不变（R3.4，经 R3.6 的布局入口）。"""
        self.assertIsNone(ing_lib.parse_chapter(bad_chapter))
        nodes, moved = list(w["nodes"]), list(w["moved"])
        if in_moved:
            moved.insert(min(pos, len(moved)), {"id": "cnm_990", "chapter": bad_chapter})
        else:
            nodes.insert(min(pos, len(nodes)), {"draft_id": "draft_bad", "chapter": bad_chapter})
        snap = copy.deepcopy((w["base"], nodes, moved))
        with self.assertRaises(ing_lib.Problem) as cm:
            ing_lib.plan_layout(w["base"], nodes, moved)
        self.assertEqual(cm.exception.code, "R3.4")
        self.assertEqual((w["base"], nodes, moved), snap)

    def test_chapter_key_raises_r34(self):
        for s in BAD_CHAPTERS:
            with self.assertRaises(ing_lib.Problem) as cm:
                ing_lib.chapter_key(s)
            self.assertEqual(cm.exception.code, "R3.4")


# ---- 真实数据示例 -----------------------------------------------------------

# design.md 3.2 表：新节点 -> 它前面紧邻的节点（均为入库前 topics.json 里的位置）
EXPECTED_PREDECESSOR = {
    "cnm_316": "cnm_141", "cnm_317": "cnm_316",
    "cnm_318": "cnm_178",
    "cnm_319": "cnm_191", "cnm_320": "cnm_319",
    "cnm_321": "cnm_199",
    "cnm_322": "cnm_210",
    "cnm_323": "cnm_226", "cnm_324": "cnm_323",
    "cnm_325": "cnm_258", "cnm_326": "cnm_325",
    "cnm_327": "cnm_267", "cnm_328": "cnm_327",
    "cnm_329": "cnm_275", "cnm_330": "cnm_329",
    "cnm_192": "cnm_330",
    "cnm_331": "cnm_290",
}
CHAPTERS_TOUCHED = [
    ("八上", "第十五章", "轴对称"),
    ("八下", "第二十章", "勾股定理"), ("八下", "第二十一章", "四边形"),
    ("八下", "第二十二章", "函数"), ("八下", "第二十三章", "一次函数"),
    ("九上", "第二十五章", "一元二次方程"), ("九上", "第二十九章", "圆"),
    ("九上", "第三十章", "直线与圆的位置关系"),
    ("九下", "第三十一章", "相似"), ("九下", "第三十二章", "锐角三角函数"),
]


class TestP02RealData(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        world = ing_lib.load_world(ROOT)
        patches = ing_nodes.PATCHES
        base = ing_lib.strip_own(
            {"topics": world["topics"].obj, "dependencies": world["dependencies"].obj,
             "questions": world["questions"].obj},
            ing_lib.pre_state_from_patches(patches), ing_lib.moved_ids_from_patches(patches))
        cls.base = base
        cls.nodes = copy.deepcopy(ing_nodes.NODES)
        cls.moved = [ing_lib.apply_patch(t, patches[t["id"]]) for t in base.moved]
        cls.layout = ing_lib.plan_layout(base.topics, cls.nodes, cls.moved)
        cls.id_map = ing_lib.assign_ids(cls.layout)
        cls.ids = [cls.id_map[t["draft_id"]] if "draft_id" in t else t["id"]
                   for t in cls.layout]

    # Feature: draft-nodes-ingestion, Property 2: 布局保持原有顺序、章连续、新节点紧随章末
    def test_new_nodes_positions_match_design_table(self):
        self.assertEqual(len(self.nodes), 16)
        self.assertEqual([t["id"] for t in self.moved], ["cnm_192"])
        self.assertEqual(len(self.layout), len(self.base.topics) + 17)
        self.assertEqual(sorted(self.id_map.values()), ["cnm_%d" % n for n in range(316, 332)])
        for new, pred in EXPECTED_PREDECESSOR.items():
            i = self.ids.index(new)
            self.assertEqual(self.ids[i - 1], pred, new)
        # cnm_192 是第三十一章最后一个；cnm_331 在第三十二章末且后面紧跟第三十三章首个节点
        self.assertEqual(self.layout[self.ids.index("cnm_192")]["chapter"], "九下 第三十一章 相似 综合")
        self.assertEqual(self.layout[self.ids.index("cnm_331")]["chapter"].split(" ")[:3],
                         ["九下", "第三十二章", "锐角三角函数"])

    # Feature: draft-nodes-ingestion, Property 2: 布局保持原有顺序、章连续、新节点紧随章末
    def test_base_order_and_all_junior_chapters_contiguous(self):
        new_ids = set(self.id_map.values()) | {"cnm_192"}
        self.assertEqual([i for i in self.ids if i not in new_ids],
                         [t["id"] for t in self.base.topics])
        runs, prev = [], object()
        for tid, t in zip(self.ids, self.layout):
            k = ing_lib.chapter_key(t["chapter"]) if ing_lib.JUNIOR_RE.match(tid) else None
            if k != prev:
                runs.append(k)
                prev = k
        junior_runs = [k for k in runs if k is not None]
        self.assertEqual(len(junior_runs), len(set(junior_runs)), "有章被拆成多段")
        for key in CHAPTERS_TOUCHED:
            self.assertIn(key, junior_runs)
            self.assertEqual(junior_runs.count(key), 1)

    # Feature: draft-nodes-ingestion, Property 2: 布局保持原有顺序、章连续、新节点紧随章末
    def test_high_school_nodes_after_h001_keep_order(self):
        before = [t["id"] for t in self.base.topics]
        h = before.index("cnm_h001")
        self.assertEqual(self.ids[self.ids.index("cnm_h001"):], before[h:])
        p = [i for i in before if i.startswith("cnm_p")]
        self.assertEqual([i for i in self.ids if i.startswith("cnm_p")], p)
        self.assertEqual(self.ids[:len(p)], before[:len(p)])


if __name__ == "__main__":
    unittest.main()
