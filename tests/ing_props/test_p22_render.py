"""Property 22：渲染与报告忠实反映输入（Requirement 1.3、10.5、11.8、12.9）。

Id_Map 表：每个 draft id 恰一行，行数 = 映射项数；
冗余边表：空时输出“无”，非空时每条边的两端都出现；
“预期 vs 实际”表：只列不相等的项（数量与标签一致），全部相等时输出“无差异”。
"""
import os
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402


def _data_rows(text):
    """Markdown 表的数据行（跳过表头与分隔行）。"""
    lines = [l for l in text.split("\n") if l.startswith("|")]
    return lines[2:]


class TestP22Render(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 22: 渲染与报告忠实反映输入
    @settings(max_examples=100, deadline=None, database=None)
    @given(n=st.integers(1, 16), names=st.lists(st.text(alphabet="abc中文", min_size=1, max_size=5),
                                                 min_size=0, max_size=16))
    def test_id_map_has_one_row_per_draft(self, n, names):
        id_map = {"draft_G%02d" % i: "cnm_%d" % (316 + i) for i in range(n)}
        nm = {v: names[i % len(names)] if names else "名" for i, v in enumerate(id_map.values())}
        out = ing_lib.render_id_map(id_map, nm)
        rows = _data_rows(out)
        self.assertEqual(len(rows), len(id_map))
        for d in id_map:
            self.assertEqual(sum(1 for r in rows if d in r), 1, d)
        self.assertEqual(ing_lib.render_id_map({}), ing_lib.EMPTY_TEXT)

    # Feature: draft-nodes-ingestion, Property 22: 渲染与报告忠实反映输入
    @settings(max_examples=100, deadline=None, database=None)
    @given(pairs=st.lists(st.tuples(st.integers(1, 400), st.integers(1, 400)), min_size=0, max_size=6))
    def test_redundancy_table_lists_every_edge_or_says_none(self, pairs):
        edges = [("cnm_%03d" % a, "cnm_%03d" % b) for a, b in pairs]
        out = ing_lib.render_redundancy_table(edges)
        if not edges:
            self.assertIn(ing_lib.EMPTY_TEXT, out)
            return
        rows = _data_rows(out)
        self.assertEqual(len(rows), len(edges))
        for a, b in edges:
            self.assertTrue(any(a in r and b in r for r in rows), (a, b))

    # Feature: draft-nodes-ingestion, Property 22: 渲染与报告忠实反映输入
    @settings(max_examples=100, deadline=None, database=None)
    @given(flags=st.lists(st.booleans(), min_size=0, max_size=8))
    def test_expected_actual_lists_only_unequal_items(self, flags):
        items = [("项目%d" % i, 16, 16 if ok else 17) for i, ok in enumerate(flags)]
        out = ing_lib.render_expected_actual(items)
        unequal = [label for (label, exp, act) in items if exp != act]
        if not unequal:
            self.assertEqual(out, "无差异")
            return
        rows = _data_rows(out)
        self.assertEqual(len(rows), len(unequal))
        for label in unequal:
            self.assertEqual(sum(1 for r in rows if label in r), 1, label)
        for label, exp, act in items:
            if exp == act:
                self.assertFalse(any(("| %s |" % label) in r for r in rows), label)


if __name__ == "__main__":
    unittest.main()