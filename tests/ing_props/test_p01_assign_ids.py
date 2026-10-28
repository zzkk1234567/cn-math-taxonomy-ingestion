"""Property 1：id 分配连续且随数组位置递增。

Validates: Requirements 1.1, 1.2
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
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402
import ing_nodes  # noqa: E402

FIRST = ing_lib.FIRST_NEW_ID
PLAIN = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789_", min_size=1, max_size=8)
ARRAY_FLAGS = st.lists(st.booleans(), min_size=0, max_size=40)   # True = 带 draft_id 的新节点


def build_array(flags, draft_ids):
    """flags 决定每个位置是新节点（带 draft_id、无 id）还是已有节点（有 id、无 draft_id）。"""
    it = iter(draft_ids)
    out, k = [], 0
    for is_new in flags:
        if is_new:
            out.append({"draft_id": next(it), "name": "新节点"})
        else:
            out.append({"id": "cnm_%03d" % (k % 315 + 1), "name": "已有节点%d" % k})
            k += 1
    return out


@st.composite
def arrays(draw, max_new=16):
    """随机交错的 topics 数组：已有节点与新节点任意交错，新节点个数 0..max_new。"""
    flags = draw(ARRAY_FLAGS)
    flags = [f for f in flags]
    # 把新节点个数限制在 max_new 以内（多出的 True 改成已有节点）
    seen = 0
    for i, f in enumerate(flags):
        if f:
            seen += 1
            if seen > max_new:
                flags[i] = False
    n_new = sum(flags)
    names = draw(st.lists(PLAIN, min_size=n_new, max_size=n_new, unique=True))
    return build_array(flags, ["draft_" + s for s in names])


def expected_pairs(layout, first):
    """按数组出现顺序，带 draft_id 的节点依次得到 first, first+1, …"""
    drafts = [t["draft_id"] for t in layout if "draft_id" in t]
    return [(d, ing_lib.new_id(first + i)) for i, d in enumerate(drafts)]


def check_assignment(tc, layout, id_map, first):
    drafts = [t["draft_id"] for t in layout if "draft_id" in t]
    existing_ids = [t["id"] for t in layout if "draft_id" not in t]
    # 键恰为全部 draft_id，且按数组出现顺序排列
    tc.assertEqual(list(id_map.keys()), drafts)
    tc.assertEqual(set(id_map), set(drafts))
    # 值恰为 first 起的连续编号：无空号、无重复
    tc.assertEqual(list(id_map.values()), [ing_lib.new_id(first + i) for i in range(len(drafts))])
    tc.assertEqual(len(set(id_map.values())), len(drafts))
    nums = [int(v.split("_")[1]) for v in id_map.values()]
    tc.assertEqual(sorted(nums), list(range(first, first + len(drafts))))
    # 随数组位置严格递增
    for a, b in zip(nums, nums[1:]):
        tc.assertLess(a, b)
    # 已有 id 的节点（无 draft_id）不被编号：Id_Map 的键数等于带 draft_id 的节点数，且不含已有 id
    tc.assertEqual(len(id_map), len(layout) - len(existing_ids))
    tc.assertTrue(set(id_map).isdisjoint(existing_ids))


class TestP01AssignIds(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 1: id 分配连续且随数组位置递增
    @settings(max_examples=100, deadline=None, database=None)
    @given(layout=arrays())
    def test_ids_consecutive_and_increasing_by_position(self, layout):
        """Id_Map 键恰为全部 draft_id，值恰为 cnm_316 起的连续编号并随位置递增；已有 id 的节点不被编号。"""
        before = copy.deepcopy(layout)
        id_map = ing_lib.assign_ids(layout)
        check_assignment(self, layout, id_map, FIRST)
        # 已有 id 的节点（无 draft_id）不出现在 Id_Map 里，入参未被修改
        existing = {t["id"] for t in layout if "draft_id" not in t}
        self.assertTrue(all(k not in existing for k in id_map))
        self.assertEqual(layout, before)
        # 按数组位置：位置靠后的新节点编号更大
        pos = {t["draft_id"]: i for i, t in enumerate(layout) if "draft_id" in t}
        for a in pos:
            for b in pos:
                if pos[a] < pos[b]:
                    self.assertLess(id_map[a], id_map[b])

    # Feature: draft-nodes-ingestion, Property 1: id 分配连续且随数组位置递增
    @settings(max_examples=100, deadline=None, database=None)
    @given(layout=arrays())
    def test_deterministic_on_repeat(self, layout):
        """对同一输入重复调用，Id_Map 逐项（含顺序）相同。"""
        a = ing_lib.assign_ids(layout)
        b = ing_lib.assign_ids(copy.deepcopy(layout))
        self.assertEqual(list(a.items()), list(b.items()))
        self.assertEqual(list(a.items()), expected_pairs(layout, FIRST))

    # Feature: draft-nodes-ingestion, Property 1: id 分配连续且随数组位置递增
    @settings(max_examples=100, deadline=None, database=None)
    @given(layout=arrays(), first=st.integers(0, 2000), shift=st.integers(0, 500))
    def test_first_shifts_everything(self, layout, first, shift):
        """first 改变起点时，整体平移，相对关系不变。"""
        a = ing_lib.assign_ids(layout, first=first)
        b = ing_lib.assign_ids(layout, first=first + shift)
        check_assignment(self, layout, a, first)
        check_assignment(self, layout, b, first + shift)
        self.assertEqual(list(a), list(b))
        for k in a:
            self.assertEqual(int(b[k].split("_")[1]) - int(a[k].split("_")[1]), shift)

    # Feature: draft-nodes-ingestion, Property 1: id 分配连续且随数组位置递增
    @settings(max_examples=100, deadline=None, database=None)
    @given(layout=arrays(max_new=16), data=st.data())
    def test_duplicate_draft_id_raises(self, layout, data):
        """draft_id 重复时抛 Problem（code R1.8），where 为重复的 draft_id。"""
        drafts = [t["draft_id"] for t in layout if "draft_id" in t]
        if not drafts:
            layout = layout + [{"draft_id": "draft_x", "name": "新节点"}]
            drafts = ["draft_x"]
        dup = data.draw(st.sampled_from(drafts))
        pos = data.draw(st.integers(0, len(layout)))
        bad = layout[:pos] + [{"draft_id": dup, "name": "重复"}] + layout[pos:]
        with self.assertRaises(ing_lib.Problem) as cm:
            ing_lib.assign_ids(bad)
        self.assertEqual(cm.exception.code, "R1.8")
        self.assertEqual(cm.exception.where, dup)

    # Feature: draft-nodes-ingestion, Property 1: id 分配连续且随数组位置递增
    @settings(max_examples=100, deadline=None, database=None)
    @given(data=st.data())
    def test_after_plan_layout(self, data):
        """基线 + plan_layout 插入任意个新节点之后再分配 id：仍然连续、递增、确定。"""
        n_chapters = data.draw(st.integers(1, 5))
        sizes = data.draw(st.lists(st.integers(1, 4), min_size=n_chapters, max_size=n_chapters))
        base, k = [], 0
        for c, size in enumerate(sizes):
            for _ in range(size):
                k += 1
                base.append({"id": "cnm_%03d" % k, "chapter": "七上 第%d章 章名%d" % (c + 1, c + 1)})
        n_new = data.draw(st.integers(0, 16))
        names = data.draw(st.lists(PLAIN, min_size=n_new, max_size=n_new, unique=True))
        nodes = []
        for s in names:
            c = data.draw(st.integers(1, n_chapters))
            nodes.append({"draft_id": "draft_" + s, "chapter": "七上 第%d章 章名%d 综合" % (c, c)})
        layout = ing_lib.plan_layout(base, nodes)
        self.assertEqual(len(layout), len(base) + n_new)
        id_map = ing_lib.assign_ids(layout)
        check_assignment(self, layout, id_map, FIRST)
        self.assertEqual(list(ing_lib.assign_ids(layout).items()), list(id_map.items()))
        self.assertEqual(set(id_map), {n["draft_id"] for n in nodes})


class TestP01RealData(unittest.TestCase):
    def test_empty_and_sixteen_edges(self):
        """边界：0 个与 16 个新节点。"""
        self.assertEqual(ing_lib.assign_ids([]), {})
        self.assertEqual(ing_lib.assign_ids([{"id": "cnm_001"}]), {})
        layout = [{"draft_id": "d%d" % i} for i in range(16)]
        self.assertEqual(list(ing_lib.assign_ids(layout).values()),
                         ["cnm_%03d" % n for n in range(316, 332)])

    def test_real_nodes_get_cnm_316_to_331(self):
        """真实 NODES + 真实 topics.json 经 strip_own / apply_patch / plan_layout / assign_ids → cnm_316…cnm_331。"""
        world = ing_lib.load_world(ROOT)
        data = {name: raw.obj for name, raw in world.items()}
        patches = ing_nodes.PATCHES
        base = ing_lib.strip_own(data, ing_lib.pre_state_from_patches(patches),
                                 ing_lib.moved_ids_from_patches(patches))
        moved = [ing_lib.apply_patch(t, patches[t["id"]]) for t in base.moved]
        self.assertEqual([t["id"] for t in moved], ["cnm_192"])
        nodes = copy.deepcopy(ing_nodes.NODES)
        self.assertEqual(len(nodes), 16)

        layout = ing_lib.plan_layout(base.topics, nodes, moved)
        id_map = ing_lib.assign_ids(layout)

        drafts = [n["draft_id"] for n in nodes]
        self.assertEqual(set(id_map), set(drafts))
        self.assertEqual(sorted(id_map.values()), ["cnm_%03d" % n for n in range(316, 332)])
        # 值按数组位置递增；cnm_192 带有自己的 id，不被编号
        self.assertEqual(list(id_map.values()), ["cnm_%03d" % n for n in range(316, 332)])
        self.assertNotIn("cnm_192", id_map)
        self.assertNotIn("cnm_192", id_map.values())
        # 与 design 3.2 节方案表一致的几个锚点
        self.assertEqual(id_map["draft_G6b"], "cnm_316")
        self.assertEqual(id_map["draft_192c"], "cnm_329")
        self.assertEqual(id_map["draft_G5a"], "cnm_331")
        # 重复运行结果相同
        layout2 = ing_lib.plan_layout(base.topics, copy.deepcopy(ing_nodes.NODES), moved)
        self.assertEqual(list(ing_lib.assign_ids(layout2).items()), list(id_map.items()))


if __name__ == "__main__":
    unittest.main()
