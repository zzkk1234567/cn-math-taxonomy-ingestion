"""Property 21：文本替换只改目标、可重复（Requirement 8.5、8.12、9.1）。

对符合模板的 sw.js、build_primary.py 与草稿文件文本：
(a) 替换后与原文的差异恰好是预期的行，其余字节不变；
(b) 再应用一次结果不变；
(c) 目标不符（值既不是旧值也不是新值、数量不对）时拒绝并抛 Problem。
"""
import os
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402

FILLER = st.text(alphabet="abc xyz中文 =;{}(),.-_0123456789315", min_size=0, max_size=30)
NODE_IDS = ["draft_%s" % s for s in ("G6b", "G3a", "G3b", "192a", "192b", "G5b", "192d", "G1a")]


def _split_lines(t):
    return t.split("\n")


class TestP21TextPatch(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 21: 文本替换只改目标、可重复
    @settings(max_examples=100, deadline=None, database=None)
    @given(before=st.lists(FILLER, max_size=4), after=st.lists(FILLER, max_size=4),
           quote=st.sampled_from(["'", '"']), keyword=st.sampled_from(["var", "let", "const"]))
    def test_sw_version_changes_one_line_only(self, before, after, quote, keyword):
        line = "%s VERSION = %sv3%s;" % (keyword, quote, quote)
        text = "\n".join(before + [line] + after)
        out = ing_lib.replace_sw_version(text)
        a, b = _split_lines(text), _split_lines(out)
        self.assertEqual(len(a), len(b))
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        self.assertEqual(diff, [len(before)])
        self.assertEqual(b[len(before)], "%s VERSION = %sv4%s;" % (keyword, quote, quote))
        self.assertEqual(ing_lib.replace_sw_version(out), out)            # 再应用一次不变
        with self.assertRaises(ing_lib.Problem):
            ing_lib.replace_sw_version("\n".join(before + ["var VERSION = 'v9';"] + after))

    # Feature: draft-nodes-ingestion, Property 21: 文本替换只改目标、可重复
    @settings(max_examples=100, deadline=None, database=None)
    @given(before=st.lists(FILLER, max_size=4), between=st.lists(FILLER, max_size=3),
           after=st.lists(FILLER, max_size=4), v=st.sampled_from([315, 315, 400]))
    def test_build_primary_count_changes_two_sites_only(self, before, between, after, v):
        if_line = "if len(junior_topics) != %d:" % v
        msg_line = '    raise SystemExit("初中正式知识点应是 %d，实际 %%d" %% len(junior_topics))' % v
        text = "\n".join(before + ["    " + if_line] + between + [msg_line] + after)
        if v != 315:
            with self.assertRaises(ing_lib.Problem):
                ing_lib.replace_build_primary_count(text)
            return
        out = ing_lib.replace_build_primary_count(text)
        a, b = _split_lines(text), _split_lines(out)
        self.assertEqual(len(a), len(b))
        changed = [i for i in range(len(a)) if a[i] != b[i]]
        self.assertEqual(changed, [len(before), len(before) + 1 + len(between)])
        self.assertIn("!= 331:", out)
        self.assertIn("应是 331", out)
        self.assertEqual(ing_lib.replace_build_primary_count(out), out)

    # Feature: draft-nodes-ingestion, Property 21: 文本替换只改目标、可重复
    @settings(max_examples=100, deadline=None, database=None)
    @given(names=st.lists(st.sampled_from(NODE_IDS), unique=True, min_size=1, max_size=8),
           label=st.text(alphabet="abc中文", min_size=1, max_size=6))
    def test_draft_meta_is_idempotent_and_keeps_other_bytes(self, names, label):
        import json
        id_map = {d: "cnm_%d" % (316 + i) for i, d in enumerate(names)}
        text = ('{\n  "meta": {\n    "status": "draft",\n    "name": "%s"\n  },\n  "nodes": []\n}\n' % label)
        out = ing_lib.replace_draft_meta(text, id_map)
        obj = json.loads(out)
        self.assertEqual(obj["meta"]["status"], "ingested")
        self.assertEqual(obj["meta"]["idMap"], id_map)
        self.assertEqual(obj["meta"]["name"], label)
        self.assertEqual(obj["nodes"], [])
        self.assertEqual(ing_lib.replace_draft_meta(out, id_map), out)     # 再应用一次不变

    # Feature: draft-nodes-ingestion, Property 21: 文本替换只改目标、可重复
    @settings(max_examples=100, deadline=None, database=None)
    @given(before=st.lists(FILLER, max_size=3), after=st.lists(FILLER, max_size=3),
           content=st.lists(FILLER, min_size=1, max_size=3))
    def test_auto_block_keeps_bytes_outside_markers(self, before, after, content):
        begin, end = ing_lib.AUTO_BEGIN % "gaps", ing_lib.AUTO_END % "gaps"
        head = "\n".join(before) + ("\n" if before else "")
        tail = "\n" + "\n".join(after) if after else ""
        text = head + begin + "\n旧内容\n" + end + tail
        body = "\n".join(content)
        out = ing_lib.replace_auto_block(text, "gaps", body)
        self.assertTrue(out.startswith(head + begin))
        self.assertTrue(out.endswith(end + tail))
        self.assertEqual(ing_lib.replace_auto_block(out, "gaps", body), out)


if __name__ == "__main__":
    unittest.main()