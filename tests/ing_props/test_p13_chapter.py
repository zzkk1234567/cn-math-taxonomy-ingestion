"""Property 13：章节串解析与往返。

被测：ing_lib.parse_chapter / ing_lib.chapter_key / ing_lib.CHAPTER_RE，
并与 diagnose/engine.js 的 parseChapter 逐串对照（通过 node 子进程，一批串只起一次 node）。

与 engine.js 对照的范围说明：
  engine.js 的 parseChapter 除初中分支外还有小学（“一年级上册 第1单元 …”）和高中（“高一 数学建模 …”、
  “选择性必修第一册 …”）分支，Python 的 parse_chapter 只实现初中分支。因此对照只用初中格式的串：
  合法串的册取 七上…九下，不合法串由合法串变形而来，随机杂串的字母表不含“年级册必修选高”等字，
  不会误入其他分支；真实数据部分只取 cnm_NNN（三位数）节点。
  engine.js 解析失败时返回 {volume:'', chapterNo:'', chapterName:原串, section:''}；成功时 volume 必非空，
  所以“volume 为空”就是解析失败。
  已知的有意回避：JS 的 \\s 含 U+FEFF 而不含 U+001C–U+001F / U+0085，Python 正好相反，
  所以随机串的字符一律排除这几个字符（初中数据里也不会出现）。

Validates: Requirements 3.4
"""
import json
import os
import shutil
import subprocess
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

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402

NODE = shutil.which("node")
ENGINE = os.path.join(ROOT, "diagnose", "engine.js").replace("\\", "/")

VOLUMES = ["七上", "七下", "八上", "八下", "九上", "九下"]


# ---- 与 engine.js 对照 -------------------------------------------------------------

_JS = r"""
const E = require(%(engine)s);
const input = %(input)s;
const out = input.map(s => {
  const r = E.parseChapter(s);
  return [r.volume, r.chapterNo, r.chapterName, r.section];
});
process.stdout.write(JSON.stringify(out).replace(/[\u0080-\uffff]/g,
  c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0')));
"""


def engine_parse(strings):
    """把一批串送进 engine.js 的 parseChapter，返回 [[volume, chapterNo, chapterName, section], ...]。

    脚本经 stdin 传入（node -），数据内嵌为 ASCII-only 的 JSON（\\uXXXX 转义），输出同样转义成 ASCII，
    所以不受 Windows 代码页影响。
    """
    script = _JS % {"engine": json.dumps(ENGINE), "input": json.dumps(list(strings))}
    proc = subprocess.run([NODE, "-"], input=script.encode("ascii"), stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError("node 失败：" + proc.stderr.decode("utf-8", "replace"))
    out = json.loads(proc.stdout.decode("ascii"))
    assert len(out) == len(strings)
    return out


def py_view(s):
    """Python 结果转成与 engine.js 失败约定对应的形式：失败 -> ["", "", s, ""]。"""
    parts = ing_lib.parse_chapter(s)
    return list(parts) if parts is not None else ["", "", s, ""]


# ---- 生成器 -----------------------------------------------------------------------

CN_NUM = "零一二三四五六七八九十百"
# 章名/节：不含空白的非空串。字母表混合中文、标点、字母数字；不含 第/章（用于必须不合法的变形）
SAFE_CJK = "".join(c for c in "有理数整式的加减一元二次方程不等式组函数图象与性质三角形全等相似圆四边形综合统计概率投影视图实际问题"
                   if c not in "第章")
PUNCT = "（）()、，,：:·-+*/.<>=°%"
safe_text = st.text(alphabet=SAFE_CJK + PUNCT + "abcXYZ0123456789", min_size=1, max_size=8)
# 允许含 第/章 的任意非空白串（排除 JS/Python 空白定义不一致的字符，见模块说明）
any_nonspace = st.text(
    alphabet=st.characters(blacklist_categories=("Cs", "Cc", "Z"), blacklist_characters="\ufeff\u0085"),
    min_size=1, max_size=6)
name_text = st.one_of(safe_text, any_nonspace)

volume = st.sampled_from(VOLUMES)
number = st.one_of(st.text(alphabet=CN_NUM, min_size=1, max_size=4),
                   st.integers(1, 99).map(str))
chapter_no = number.map(lambda n: "第%s章" % n)
section = st.one_of(st.just(""), name_text)


def join(vol, no, name, sec):
    return "%s %s %s" % (vol, no, name) + (" " + sec if sec else "")


valid_tuple = st.tuples(volume, chapter_no, name_text, section)
valid_string = valid_tuple.map(lambda t: join(*t))

BLANKS = [" ", "\t", "\n", "\r", "\u3000", "  "]


@st.composite
def invalid_string(draw):
    """必有一处违反“册 第N章 章名[ 节]”格式的串（名称与节不含 第/章，保证变形后不会碰巧合法）。"""
    vol, no, name, sec = draw(volume), "第%s章" % draw(number), draw(safe_text), draw(section)
    bare_no = draw(number)
    sec = sec if all(c not in "第章" for c in sec) else ""
    kind = draw(st.sampled_from([
        "missing_name", "volume_only", "empty", "chapter_only", "missing_volume",
        "extra_fragment", "lead_ws", "trail_ws", "bad_sep", "no_di", "no_zhang", "bare_di_zhang", "only_blank"]))
    if kind == "missing_name":
        return "%s %s" % (vol, no)
    if kind == "volume_only":
        return vol
    if kind == "empty":
        return ""
    if kind == "chapter_only":
        return no
    if kind == "missing_volume":
        return join(no, name, sec, "") if sec else "%s %s" % (no, name)
    if kind == "extra_fragment":
        return join(vol, no, name, sec or draw(safe_text)) + " " + draw(safe_text)
    if kind == "lead_ws":
        return draw(st.sampled_from(BLANKS)) + join(vol, no, name, sec)
    if kind == "trail_ws":
        return join(vol, no, name, sec) + draw(st.sampled_from(BLANKS))
    if kind == "bad_sep":
        # 把某一个分隔空格换成别的空白（双空格、制表符、全角空格……）
        tokens = [vol, no, name] + ([sec] if sec else [])
        seps = [" "] * (len(tokens) - 1)
        seps[draw(st.integers(0, len(seps) - 1))] = draw(st.sampled_from(["  ", "\t", "\u3000", " \t", "\n"]))
        return tokens[0] + "".join(s + t for s, t in zip(seps, tokens[1:]))
    if kind == "no_di":                       # 章号不以“第”开头
        return join(vol, bare_no + "章", name, sec)
    if kind == "no_zhang":                    # 章号不以“章”结尾
        return join(vol, "第" + bare_no, name, sec)
    if kind == "bare_di_zhang":               # “第章”：第与章之间没有内容
        return join(vol, "第章", name, sec)
    return draw(st.sampled_from(BLANKS))      # only_blank


# 杂串：字母表不含 年级册必修选高 等，不会误入 engine.js 的小学 / 高中分支
junk = st.text(alphabet=SAFE_CJK + PUNCT + " \t第章七八九上下", min_size=0, max_size=14)

non_strings = st.sampled_from([None, 0, 123, 1.5, True, False, b"", b"\xe4\xb8\x83\xe4\xb8\x8a \xe7\xac\xac\xe4\xb8\x80\xe7\xab\xa0 x",
                               [], ["七上 第一章 有理数"], {}, ("七上", "第一章", "有理数")])


class TestP13Chapter(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 13: 章节串解析与往返
    @settings(max_examples=100, deadline=None, database=None)
    @given(t=valid_tuple)
    def test_roundtrip(self, t):
        """拼成“册 章号 章名[ 节]”后 parse_chapter 往返得到原四元组（节缺省为 ""），chapter_key 取前三项。"""
        vol, no, name, sec = t
        s = join(vol, no, name, sec)
        got = ing_lib.parse_chapter(s)
        self.assertEqual(got, (vol, no, name, sec))
        self.assertTrue(got[0] and got[1] and got[2])
        self.assertIsInstance(got, tuple)
        self.assertEqual(ing_lib.chapter_key(s), (vol, no, name))
        self.assertEqual(ing_lib.CHAPTER_RE.fullmatch(s).groups(), (vol, no, name, sec or None))

    # Feature: draft-nodes-ingestion, Property 13: 章节串解析与往返
    @settings(max_examples=100, deadline=None, database=None)
    @given(s=invalid_string())
    def test_invalid_string_rejected(self, s):
        """缺字段、多余片段、首尾空白、非单空格分隔、章号缺“第”/“章”的串：parse_chapter 为 None，chapter_key 抛 R3.4。"""
        self.assertIsNone(ing_lib.parse_chapter(s), repr(s))
        with self.assertRaises(ing_lib.Problem) as cm:
            ing_lib.chapter_key(s)
        self.assertEqual(cm.exception.code, "R3.4")
        self.assertEqual(cm.exception.where, s)

    # Feature: draft-nodes-ingestion, Property 13: 章节串解析与往返
    @settings(max_examples=100, deadline=None, database=None)
    @given(v=non_strings)
    def test_non_string_rejected(self, v):
        """非字符串（None、数字、bytes、容器）：parse_chapter 为 None，chapter_key 抛 R3.4。"""
        self.assertIsNone(ing_lib.parse_chapter(v))
        with self.assertRaises(ing_lib.Problem) as cm:
            ing_lib.chapter_key(v)
        self.assertEqual(cm.exception.code, "R3.4")

    # Feature: draft-nodes-ingestion, Property 13: 章节串解析与往返
    @settings(max_examples=100, deadline=None, database=None)
    @given(strings=st.lists(st.one_of(valid_string, invalid_string(), junk), min_size=1, max_size=30))
    def test_matches_engine_js_on_random_strings(self, strings):
        """合法 / 不合法 / 杂串混合批量送入 engine.js 的 parseChapter，与 Python 结果一致（或同为解析失败）。"""
        if NODE is None:
            self.skipTest("node 不可用")
        got = engine_parse(strings)
        for s, js in zip(strings, got):
            self.assertEqual(py_view(s), js, repr(s))

    # ---- 真实数据 ----------------------------------------------------------------

    @staticmethod
    def _topics():
        with open(os.path.join(ROOT, "data", "topics.json"), "r", encoding="utf-8") as f:
            return json.load(f)

    def _junior_chapters(self):
        topics = [t for t in self._topics() if ing_lib.JUNIOR_RE.match(t["id"])]
        self.assertTrue(topics, "topics.json 里没有初中数学节点")
        return [t["chapter"] for t in topics]

    def test_real_junior_chapters_match_engine_js(self):
        """topics.json 里全部初中数学节点（cnm_NNN）的章节串都可解析，且与 engine.js 一致。"""
        if NODE is None:
            self.skipTest("node 不可用")
        chapters = self._junior_chapters()
        for c in chapters:
            parts = ing_lib.parse_chapter(c)
            self.assertIsNotNone(parts, repr(c))
            self.assertTrue(parts[0] and parts[1] and parts[2], repr(c))
            self.assertEqual(ing_lib.chapter_key(c), parts[:3])
        uniq = sorted(set(chapters))
        js = engine_parse(uniq)
        for c, r in zip(uniq, js):
            self.assertEqual(list(ing_lib.parse_chapter(c)), r, repr(c))

    def test_new_node_and_patch_chapters_parse_and_exist(self):
        """ing_nodes.NODES 的新节点章与 PATCHES["cnm_192"] 的目标章都可解析，且（册, 章号, 章名）已存在于 topics.json。"""
        import ing_nodes

        self.assertEqual(len(ing_nodes.NODES), ing_lib.NEW_NODE_COUNT)
        existing = {ing_lib.chapter_key(c) for c in self._junior_chapters()}
        new_chapters = [n["chapter"] for n in ing_nodes.NODES]
        new_chapters.append(ing_nodes.PATCHES["cnm_192"]["post"]["chapter"])
        for c in new_chapters:
            parts = ing_lib.parse_chapter(c)
            self.assertIsNotNone(parts, repr(c))
            self.assertIn(parts[:3], existing, repr(c))
        if NODE is not None:
            for c, r in zip(new_chapters, engine_parse(new_chapters)):
                self.assertEqual(list(ing_lib.parse_chapter(c)), r, repr(c))


if __name__ == "__main__":
    unittest.main()
