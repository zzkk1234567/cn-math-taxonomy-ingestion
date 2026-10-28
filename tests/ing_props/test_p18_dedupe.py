"""Property 18：题干规范化去重。

被测：ing_lib.norm_prompt / ing_lib.digit_skeleton（design 7.6、约定 C4），
以及 ing_lib.question_rules / batch_rules 里的 B12（R6.13）：
  - 规范化题干（NFKC 后去掉全部空白与标点，含下划线）与已有数学题相同 → 报“与已有数学题 <id> 相同”；
  - 与本批前面某题相同 → 报“与本批题 <id> 相同”；
  - 同一 topicId 内，数字（整数或小数）换成 # 后相同的题 → 报“节点内 <id、id…> 的题干只有数字不同”。
已有题中 id 与本批题相同的、topicId 不以 cnm_ 开头的会被忽略。

参考判定在本文件里独立重写（逐字符 isalnum / 逐字符扫描 Nd 数字），不调用 ing_lib 的内部辅助。

已知的、不属于本属性范围的边角（design 7.6 的写法本身如此）：
  - 去掉标点后相邻字符可能重新组合（韩文字母 jamo、字母 + 组合附加符），此时 norm_prompt 不严格幂等、
    “插入标点后不变”也不成立；数学题干里不会出现，所以下面的生成器只用汉字 / 拉丁字母 / 数字 / 常见标点。

Validates: Requirements 6.13
"""
import copy
import json
import os
import re
import sys
import tempfile
import unicodedata
import unittest
from collections import Counter

sys.dont_write_bytecode = True
# 不在仓库内生成 .hypothesis/ 缓存目录
os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY",
                      os.path.join(tempfile.gettempdir(), "ing_hypothesis"))
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import assume, given, settings, strategies as st  # noqa: E402

import ing_lib  # noqa: E402

CODE = "R6.13"

# ---- 字符表 -----------------------------------------------------------------------

CJK = "已知求证明如图三角形线段长度面积周长函数方程解集抛物线圆半径直径甲乙丙丁一二三四五六七八九十"
LATIN = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
CORE_CHARS = CJK + LATIN                         # 字母 / 汉字：NFKC 稳定，且全是 \w
DIGITS_ASCII = "0123456789"
DIGITS_FULL = "０１２３４５６７８９"
FULL_LETTERS = "ＡＢＣｘｙｚ"
# 空白 / 标点 / 符号 / 下划线 / 全角标点（norm_prompt 应当全部去掉）
NOISE = [" ", "  ", "\t", "\n", "\u3000", ",", "，", "。", ".", "、", "；", ";", "：", ":", "？", "?",
         "！", "!", "（", "）", "(", ")", "_", "＿", "—", "-", "“", "”", "…", "《", "》", "·",
         "$", "\\", "{", "}", "^", "+", "=", "<", ">"]
NOISE_CHARS = "".join(sorted(set("".join(NOISE))))

# 题干模板的片段：不含数字、不含小数点，NFKC 稳定性无需担心
SEG_CHARS = CORE_CHARS + "，（）；：、 +-=×"


# ---- 独立的参考实现（不调用 ing_lib）----------------------------------------------------

def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def ref_norm(s):
    """NFKC 之后只保留字母数字字符（isalnum），即去掉全部空白、标点、符号、下划线。非字符串为 ""。"""
    if not isinstance(s, str):
        return ""
    return "".join(c for c in nfkc(s) if c.isalnum())


def _is_digit(c):
    return unicodedata.category(c) == "Nd"


def ref_skel(s):
    """NFKC 之后，把每个“十进制数字串[.数字串]”换成 #（逐字符扫描）。非字符串为 ""。"""
    if not isinstance(s, str):
        return ""
    t = nfkc(s)
    out, i, n = [], 0, len(t)
    while i < n:
        if _is_digit(t[i]):
            j = i
            while j < n and _is_digit(t[j]):
                j += 1
            if j + 1 < n and t[j] == "." and _is_digit(t[j + 1]):
                j += 1
                while j < n and _is_digit(t[j]):
                    j += 1
            out.append("#")
            i = j
        else:
            out.append(t[i])
            i += 1
    return "".join(out)


def ref_b12(questions, existing):
    """B12 的参考结果：Counter{(kind, 题 id 或节点 id, 对方 id 或 id 元组): 次数}。"""
    batch_ids = {q.get("id") for q in questions}
    ex = {}
    for e in existing:
        if not isinstance(e, dict) or e.get("id") in batch_ids:
            continue
        if not str(e.get("topicId", "")).startswith("cnm_"):
            continue
        n = ref_norm(e.get("prompt"))
        if n:
            ex.setdefault(n, e.get("id"))
    out, seen = Counter(), {}
    for q in questions:
        n = ref_norm(q.get("prompt"))
        if n:
            if n in ex:
                out[("existing", q["id"], ex[n])] += 1
            elif n in seen:
                out[("batch", q["id"], seen[n])] += 1
            seen.setdefault(n, q["id"])
    groups = {}
    for q in questions:
        if isinstance(q.get("topicId"), str) and isinstance(q.get("prompt"), str):
            groups.setdefault((q["topicId"], ref_skel(q["prompt"])), []).append(q["id"])
    for (tid, _), ids in groups.items():
        if len(ids) > 1:
            out[("skeleton", tid, tuple(ids))] += 1
    return out


# ---- 构造数据 -------------------------------------------------------------------------

def mk_topic(tid):
    return {"id": tid, "name": "测试节点" + tid, "domain": "数与代数", "grade": 7, "semester": "上"}


def mk_q(qid, tid, prompt):
    return {"id": qid, "topicId": tid, "difficulty": "basic", "type": "numeric",
            "prompt": prompt, "answer": "1", "explanation": "解：略。"}


def topics_for(tids):
    return {t: mk_topic(t) for t in tids}


RE_EXISTING = re.compile(r"^B12 规范化题干与已有数学题 (.+) 相同$")
RE_BATCH = re.compile(r"^B12 规范化题干与本批题 (.+) 相同$")
RE_SKELETON = re.compile(r"^B12 节点内 (.+?) 的题干只有数字不同")


def parse_r613(probs):
    """只取 code == R6.13 的 Problem，转成与 ref_b12 同形的 Counter；格式不认识就报错。"""
    out = Counter()
    for p in probs:
        if p.code != CODE:
            continue
        m = RE_EXISTING.match(p.message)
        if m:
            out[("existing", p.where, m.group(1))] += 1
            continue
        m = RE_BATCH.match(p.message)
        if m:
            out[("batch", p.where, m.group(1))] += 1
            continue
        m = RE_SKELETON.match(p.message)
        if m:
            out[("skeleton", p.where, tuple(m.group(1).split("、")))] += 1
            continue
        raise AssertionError("无法归类的 R6.13：%r" % (p,))
    return out


def run_rules(questions, topics_by_id, existing=()):
    """调 question_rules，校验返回类型，返回全部 Problem。"""
    probs = ing_lib.question_rules(questions, topics_by_id, existing)
    assert isinstance(probs, list)
    for p in probs:
        assert isinstance(p, ing_lib.Problem)
    return probs


def only(kind, counter):
    return Counter({k: v for k, v in counter.items() if k[0] == kind})


# ---- Hypothesis 策略 ------------------------------------------------------------------

def to_full(c):
    """半角 ASCII 可见字符 -> 全角；空格 -> 全角空格；其余不变。"""
    o = ord(c)
    if 0x21 <= o <= 0x7E:
        return chr(o + 0xFEE0)
    if c == " ":
        return "\u3000"
    return c


@st.composite
def noisy(draw, s, fullwidth=True):
    """在 s 的随机位置插入若干空白 / 标点 / 全角标点；fullwidth 时先随机把一部分半角字符换成全角。
    只插入、不删除，所以字母数字（NFKC 后）的序列不变。"""
    if fullwidth:
        mask = draw(st.lists(st.booleans(), min_size=len(s), max_size=len(s)))
        s = "".join(to_full(c) if m else c for c, m in zip(s, mask))
    ins = draw(st.lists(st.tuples(st.integers(0, len(s)), st.sampled_from(NOISE)), max_size=8))
    for pos, tok in sorted(ins, key=lambda t: -t[0]):
        s = s[:pos] + tok + s[pos:]
    return s


cores = st.text(alphabet=CORE_CHARS, min_size=3, max_size=12)
unique_cores = st.lists(cores, unique=True, min_size=2, max_size=7)

# 普通文本：汉字、字母、半角 / 全角数字，加上会被去掉的标点
plain_alnum = st.text(alphabet=CORE_CHARS + DIGITS_ASCII + DIGITS_FULL + FULL_LETTERS, max_size=30)
plain_with_noise = st.text(alphabet=CORE_CHARS + DIGITS_ASCII + DIGITS_FULL + FULL_LETTERS + NOISE_CHARS,
                           max_size=30)

non_strings = st.one_of(st.none(), st.booleans(), st.integers(), st.floats(), st.binary(max_size=8),
                        st.lists(st.text(max_size=5), max_size=3),
                        st.dictionaries(st.text(max_size=3), st.integers(), max_size=2))


@st.composite
def number_texts(draw):
    """整数或小数的文本；一半概率写成全角数字 / 全角小数点。"""
    if draw(st.booleans()):
        s = str(draw(st.integers(0, 99999)))
    else:
        s = "%d.%d" % (draw(st.integers(0, 999)), draw(st.integers(0, 9999)))
    if draw(st.booleans()):
        s = "".join(to_full(c) for c in s)
    return s


@st.composite
def templates(draw, min_slots=1, max_slots=4):
    """题干模板：k+1 个文字片段，数字槽之间的片段非空（保证相邻数字不会连成一个数）。"""
    k = draw(st.integers(min_slots, max_slots))
    seg = st.text(alphabet=SEG_CHARS, min_size=1, max_size=6)
    first = draw(st.text(alphabet=SEG_CHARS, max_size=6))
    last = draw(st.text(alphabet=SEG_CHARS, max_size=6))
    mid = [draw(seg) for _ in range(k - 1)]
    return [first] + mid + [last]


def make_prompt(segs, nums):
    out = segs[0]
    for n, s in zip(nums, segs[1:]):
        out += n + s
    return out


def expected_skeleton(segs):
    return "#".join(nfkc(s) for s in segs)


@st.composite
def fills(draw, segs, n):
    k = len(segs) - 1
    return [draw(st.lists(number_texts(), min_size=k, max_size=k)) for _ in range(n)]


# 综合模型用的小题干池：同模板 + 同数字 = 规范化相同；同模板 + 不同数字 = 只有数字不同
TEMPLATES = [
    ["已知 ", " 与 ", " 的和，求积"],
    ["求边长为", "的正方形面积"],
    ["解方程：x+", "=", ""],
    ["证明三角形全等"],
]
SMALL_NUMS = ["1", "2", "3", "12", "3.5"]
WEIRD = [None, 123, "", "  ", "，。"]


@st.composite
def pool_prompts(draw):
    segs = draw(st.sampled_from(TEMPLATES))
    nums = [draw(st.sampled_from(SMALL_NUMS)) for _ in range(len(segs) - 1)]
    p = make_prompt(segs, nums)
    return draw(noisy(p)) if draw(st.booleans()) else p


BATCH_TIDS = ["cnm_901", "cnm_902", "cnm_903"]
EXISTING_TOPICS = ["cnm_100", "cnm_100", "cnm_101", "cnm_101", "hs_001", "ms_002", "", None]


@st.composite
def b12_worlds(draw):
    """(questions, topics_by_id, existing)：本批 0–7 题（含坏 prompt），已有题 0–6 道（含坏项、同 id、非数学题）。"""
    qs = []
    for i in range(draw(st.integers(0, 7))):
        tid = draw(st.sampled_from(BATCH_TIDS))
        q = mk_q("%s_q%d" % (tid, i), tid, None)
        kind = draw(st.integers(0, 9))
        if kind == 0:
            q["prompt"] = draw(st.sampled_from(WEIRD))
        elif kind == 1:
            del q["prompt"]
        else:
            q["prompt"] = draw(pool_prompts())
        qs.append(q)
    existing = []
    for j in range(draw(st.integers(0, 6))):
        if draw(st.integers(0, 9)) == 0:
            existing.append(draw(st.sampled_from([None, "文本", 5])))
            continue
        eid = draw(st.sampled_from([q["id"] for q in qs])) if qs and draw(st.booleans()) else "cnm_100_q%d" % j
        prompt = draw(st.sampled_from(WEIRD)) if draw(st.integers(0, 7)) == 0 else draw(pool_prompts())
        existing.append({"id": eid, "topicId": draw(st.sampled_from(EXISTING_TOPICS)), "prompt": prompt})
    return qs, topics_for(BATCH_TIDS), existing


# ==========================================================================================
# 函数性质：norm_prompt
# ==========================================================================================

class TestP18NormPrompt(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(s=plain_with_noise)
    def test_norm_prompt_idempotent(self, s):
        """norm(norm(x)) == norm(x)。"""
        once = ing_lib.norm_prompt(s)
        self.assertEqual(ing_lib.norm_prompt(once), once)

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(s=st.text(max_size=40))
    def test_norm_prompt_matches_reference_on_any_text(self, s):
        """任意文本：与独立参考实现一致，且结果里只剩字母数字。"""
        out = ing_lib.norm_prompt(s)
        self.assertIsInstance(out, str)
        self.assertEqual(out, ref_norm(s))
        self.assertTrue(all(c.isalnum() for c in out))

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(s=plain_alnum, data=st.data())
    def test_norm_prompt_invariant_under_inserted_noise(self, s, data):
        """在随机位置插入空格、逗号、句号、全角标点、下划线等后，规范化结果不变（含全角 / 半角变体）。"""
        variant = data.draw(noisy(s))
        self.assertEqual(ing_lib.norm_prompt(variant), ing_lib.norm_prompt(s))

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(s=plain_with_noise, data=st.data())
    def test_norm_prompt_invariant_under_width_variants(self, s, data):
        """把半角字符随机换成全角（含空格 -> 全角空格）后，规范化结果不变。"""
        mask = data.draw(st.lists(st.booleans(), min_size=len(s), max_size=len(s)))
        variant = "".join(to_full(c) if m else c for c, m in zip(s, mask))
        self.assertEqual(ing_lib.norm_prompt(variant), ing_lib.norm_prompt(s))

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(s=plain_alnum)
    def test_norm_prompt_keeps_alnum_in_nfkc_form(self, s):
        """只含汉字 / 字母 / 数字的字符串：保持其 NFKC 形式（全角字母数字变半角）。"""
        self.assertEqual(ing_lib.norm_prompt(s), unicodedata.normalize("NFKC", s))

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(v=non_strings)
    def test_norm_prompt_non_string_is_empty(self, v):
        """非字符串返回 ""，不抛异常。"""
        self.assertEqual(ing_lib.norm_prompt(v), "")

    def test_norm_prompt_examples(self):
        self.assertEqual(ing_lib.norm_prompt("已知 ABC 是等边三角形，边长为 2。"), "已知ABC是等边三角形边长为2")
        self.assertEqual(ing_lib.norm_prompt("已知ＡＢＣ是等边三角形;边长为２"), "已知ABC是等边三角形边长为2")
        self.assertEqual(ing_lib.norm_prompt("a_b＿c d\u3000e"), "abcde")
        self.assertEqual(ing_lib.norm_prompt(""), "")
        self.assertEqual(ing_lib.norm_prompt(" ，。_ "), "")


# ==========================================================================================
# 函数性质：digit_skeleton
# ==========================================================================================

class TestP18DigitSkeleton(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(s=st.text(max_size=40))
    def test_skeleton_idempotent(self, s):
        """skeleton(skeleton(x)) == skeleton(x)。"""
        once = ing_lib.digit_skeleton(s)
        self.assertEqual(ing_lib.digit_skeleton(once), once)

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(s=st.one_of(st.text(max_size=40),
                       st.text(alphabet=CORE_CHARS + DIGITS_ASCII + DIGITS_FULL + ".．，, ", max_size=30)))
    def test_skeleton_matches_reference_and_has_no_digits(self, s):
        """与独立参考实现一致；结果里不残留任何十进制数字（全角数字经 NFKC 后同样被替换）。"""
        out = ing_lib.digit_skeleton(s)
        self.assertEqual(out, ref_skel(s))
        self.assertFalse(any(_is_digit(c) for c in out), out)
        self.assertNotRegex(out, "[0-9]")

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(tm=templates(), data=st.data())
    def test_skeleton_unchanged_when_numbers_replaced(self, tm, data):
        """把题干里的整数 / 小数（含全角写法）换成别的整数 / 小数，骨架不变，且等于“片段 + #”的拼接。"""
        a, b = data.draw(fills(tm, 2))
        pa, pb = make_prompt(tm, a), make_prompt(tm, b)
        self.assertEqual(ing_lib.digit_skeleton(pa), ing_lib.digit_skeleton(pb))
        self.assertEqual(ing_lib.digit_skeleton(pa), expected_skeleton(tm))

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(v=non_strings)
    def test_skeleton_non_string_is_empty(self, v):
        """非字符串返回 ""，不抛异常。"""
        self.assertEqual(ing_lib.digit_skeleton(v), "")

    def test_skeleton_examples(self):
        # NFKC 会把全角逗号变成半角逗号，骨架里保留的是 NFKC 之后的文字
        self.assertEqual(ing_lib.digit_skeleton("边长为3.5，面积12"), "边长为#,面积#")
        self.assertEqual(ing_lib.digit_skeleton("边长为３．５，面积１２"), "边长为#,面积#")
        self.assertEqual(ing_lib.digit_skeleton("1/2 + 0.25"), "#/# + #")
        self.assertEqual(ing_lib.digit_skeleton("无数字"), "无数字")
        self.assertEqual(ing_lib.digit_skeleton(""), "")


# ==========================================================================================
# B12：跨题去重（question_rules）
# ==========================================================================================

class TestP18CrossQuestionDedupe(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(cs=unique_cores, data=st.data())
    def test_duplicate_of_existing_is_reported_with_existing_id(self, cs, data):
        """新题与已有数学题仅空白 / 标点 / 全角差异 → R6.13 并指出已有题 id；规范化后不同 → 不报。"""
        split = data.draw(st.integers(1, len(cs) - 1))
        existing_cores, fresh_cores = cs[:split], cs[split:]
        existing = [{"id": "cnm_100_q%d" % j, "topicId": "cnm_100", "prompt": data.draw(noisy(c))}
                    for j, c in enumerate(existing_cores)]
        dup_flags = [data.draw(st.booleans()) for _ in existing_cores]
        batch_cores = [(c, j) for j, (c, f) in enumerate(zip(existing_cores, dup_flags)) if f]
        batch_cores += [(c, None) for c in fresh_cores]
        qs, tids, expect = [], [], Counter()
        for i, (c, j) in enumerate(batch_cores):
            tid = "cnm_%d" % (900 + i)             # 每题一个节点，排除“节点内只有数字不同”的干扰
            qid = tid + "_q1"
            tids.append(tid)
            qs.append(mk_q(qid, tid, data.draw(noisy(c))))
            if j is not None:
                expect[("existing", qid, existing[j]["id"])] += 1
        got = parse_r613(run_rules(qs, topics_for(tids), existing))
        self.assertEqual(got, expect)
        # 报告里的 id 确实是规范化题干相同的那道已有题
        for (kind, qid, other) in got:
            ex = next(e for e in existing if e["id"] == other)
            q = next(q for q in qs if q["id"] == qid)
            self.assertEqual(ref_norm(ex["prompt"]), ref_norm(q["prompt"]))

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(core=cores, data=st.data())
    def test_ignored_existing_questions(self, core, data):
        """与本批同 id 的“已有题”、topicId 不以 cnm_ 开头的已有题、非 dict 项被忽略；
        第一道有效的已有题被指出（放在它们后面作对照）。"""
        tid, qid = "cnm_901", "cnm_901_q1"
        q = mk_q(qid, tid, data.draw(noisy(core)))
        ignored = [
            {"id": qid, "topicId": "cnm_901", "prompt": data.draw(noisy(core))},        # 与本批同 id
            {"id": "hs_9_q1", "topicId": data.draw(st.sampled_from(["hs_001", "ms_002", "", "cnm", None, 7])),
             "prompt": data.draw(noisy(core))},                                          # 非数学题
            {"id": "x_q1", "prompt": data.draw(noisy(core))},                           # 没有 topicId
            None, "文本", 5,                                                              # 非 dict
        ]
        topics = topics_for([tid])
        self.assertEqual(parse_r613(run_rules([q], topics, ignored)), Counter())
        valid = [{"id": "cnm_100_q1", "topicId": "cnm_100", "prompt": data.draw(noisy(core))},
                 {"id": "cnm_100_q2", "topicId": "cnm_100", "prompt": data.draw(noisy(core))}]
        got = parse_r613(run_rules([q], topics, ignored + valid))
        self.assertEqual(got, Counter({("existing", qid, "cnm_100_q1"): 1}))

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(cs=st.lists(cores, unique=True, min_size=1, max_size=3), data=st.data())
    def test_duplicate_inside_batch_across_nodes(self, cs, data):
        """本批不同节点的两题规范化相同 → 后出现的题报“与本批题 <先出现的题> 相同”。"""
        reps = [data.draw(st.integers(1, 3)) for _ in cs]
        order = data.draw(st.permutations([i for i, r in enumerate(reps) for _ in range(r)]))
        qs, tids, first, expect = [], [], {}, Counter()
        for pos, ci in enumerate(order):
            tid = "cnm_%d" % (900 + pos)
            qid = tid + "_q1"
            tids.append(tid)
            qs.append(mk_q(qid, tid, data.draw(noisy(cs[ci]))))
            if ci in first:
                expect[("batch", qid, first[ci])] += 1
            else:
                first[ci] = qid
        got = parse_r613(run_rules(qs, topics_for(tids)))
        self.assertEqual(got, expect)

    def test_examples_variants_flagged_and_different_not(self):
        existing = [{"id": "cnm_100_q1", "topicId": "cnm_100", "prompt": "已知 ABC 是等边三角形，边长为 2。求面积。"}]
        topics = topics_for(["cnm_901", "cnm_902"])
        qs = [mk_q("cnm_901_q1", "cnm_901", "已知ＡＢＣ是等边三角形;边长为２ 求面积"),
              mk_q("cnm_902_q1", "cnm_902", "已知 ABC 是等边三角形，边长为 3。求面积。")]
        got = parse_r613(run_rules(qs, topics, existing))
        # 第二题只差一个数字：规范化后不同，且在另一个节点里，所以不报
        self.assertEqual(got, Counter({("existing", "cnm_901_q1", "cnm_100_q1"): 1}))


# ==========================================================================================
# B12：节点内“只有数字不同”
# ==========================================================================================

class TestP18DigitOnlyDifference(unittest.TestCase):

    def _group(self, tm, n, data):
        """同一节点内 n 道题，只有数字不同：恰报一条，指出这 n 个 id。"""
        tid = "cnm_901"
        ids = ["%s_q%d" % (tid, i + 1) for i in range(n)]
        prompts = [make_prompt(tm, f) for f in data.draw(fills(tm, n))]
        qs = [mk_q(i, tid, p) for i, p in zip(ids, prompts)]
        self.assertEqual(len({ref_skel(p) for p in prompts}), 1)
        got = only("skeleton", parse_r613(run_rules(qs, topics_for([tid]))))
        self.assertEqual(got, Counter({("skeleton", tid, tuple(ids)): 1}))
        # 消息里明确出现每个题 id
        probs = [p for p in run_rules(qs, topics_for([tid])) if p.code == CODE and RE_SKELETON.match(p.message)]
        self.assertEqual(len(probs), 1)
        for i in ids:
            self.assertIn(i, probs[0].message)

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(tm=templates(), data=st.data())
    def test_pair_with_only_digit_difference(self, tm, data):
        self._group(tm, 2, data)

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(tm=templates(), n=st.integers(3, 6), data=st.data())
    def test_three_or_more_same_skeleton_all_ids_reported(self, tm, n, data):
        self._group(tm, n, data)

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(tm=templates(), data=st.data())
    def test_skeleton_checked_per_node_only(self, tm, data):
        """骨架相同的题分布在不同节点：每个节点只有 1 题就不报；某节点内有 2 题才报该节点，且不把别的节点的题算进去。"""
        tids = ["cnm_901", "cnm_902", "cnm_903"]
        # 每个节点各一题，骨架全相同 -> 不报
        singles = [mk_q(t + "_q1", t, make_prompt(tm, f)) for t, f in zip(tids, data.draw(fills(tm, 3)))]
        self.assertEqual(only("skeleton", parse_r613(run_rules(singles, topics_for(tids)))), Counter())
        # 再给第 1、3 个节点各加一题 -> 只报这两个节点，各自只含自己的题
        extra = [mk_q(tids[0] + "_q2", tids[0], make_prompt(tm, data.draw(fills(tm, 1))[0])),
                 mk_q(tids[2] + "_q2", tids[2], make_prompt(tm, data.draw(fills(tm, 1))[0]))]
        got = only("skeleton", parse_r613(run_rules(singles + extra, topics_for(tids))))
        self.assertEqual(got, Counter({("skeleton", "cnm_901", ("cnm_901_q1", "cnm_901_q2")): 1,
                                       ("skeleton", "cnm_903", ("cnm_903_q1", "cnm_903_q2")): 1}))

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(cs=st.lists(cores, unique=True, min_size=2, max_size=6), num=number_texts())
    def test_different_skeletons_in_same_node_not_reported(self, cs, num):
        """同节点内骨架不同的题（题干文字不同）：什么 R6.13 都不报。"""
        tid = "cnm_901"
        qs = [mk_q("%s_q%d" % (tid, i + 1), tid, c + "，" + num) for i, c in enumerate(cs)]
        self.assertEqual(len({ref_skel(q["prompt"]) for q in qs}), len(qs))
        self.assertEqual(parse_r613(run_rules(qs, topics_for([tid]))), Counter())

    def test_example_numbers_only(self):
        tid = "cnm_901"
        qs = [mk_q(tid + "_q1", tid, "边长为3的正方形，面积是多少？"),
              mk_q(tid + "_q2", tid, "边长为４．５的正方形，面积是多少？"),
              mk_q(tid + "_q3", tid, "边长为3的正三角形，面积是多少？")]
        got = parse_r613(run_rules(qs, topics_for([tid])))
        self.assertEqual(got, Counter({("skeleton", tid, (tid + "_q1", tid + "_q2")): 1}))


# ==========================================================================================
# B12：综合模型、batch_rules、不修改入参
# ==========================================================================================

class TestP18GeneralModel(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=b12_worlds())
    def test_question_rules_matches_reference_model(self, w):
        """随机的本批题 + 已有题（含同 id、非数学题、坏 prompt）：R6.13 的集合与参考模型一致。"""
        qs, topics, existing = w
        self.assertEqual(parse_r613(run_rules(qs, topics, existing)), ref_b12(qs, existing))

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=b12_worlds())
    def test_batch_rules_reports_same_r613(self, w):
        """batch_rules 内部调用 question_rules：关掉批次计数后，R6.13 部分与参考模型一致。"""
        qs, topics, existing = w
        probs = ing_lib.batch_rules(qs, topics, existing, node_count=None, total_questions=None,
                                    max_advanced=None, min_numeric_choice=None)
        self.assertIsInstance(probs, list)
        for p in probs:
            self.assertIsInstance(p, ing_lib.Problem)
        self.assertEqual(parse_r613(probs), ref_b12(qs, existing))

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(w=b12_worlds())
    def test_rules_do_not_mutate_inputs(self, w):
        """不抛异常、不修改入参（深拷贝比较）。"""
        qs, topics, existing = w
        snapshot = copy.deepcopy((qs, topics, existing))
        run_rules(qs, topics, existing)
        ing_lib.batch_rules(qs, topics, existing, node_count=None, total_questions=None,
                            max_advanced=None, min_numeric_choice=None)
        self.assertEqual((qs, topics, existing), snapshot)


# ==========================================================================================
# 真实数据：data/questions.json 里的数学题
# ==========================================================================================

QUESTIONS_PATH = os.path.join(ROOT, "data", "questions.json")
_REAL = {}


def real_math():
    """(数学题列表, {规范化题干: 第一道题 id})，只读一次。"""
    if not _REAL:
        with open(QUESTIONS_PATH, encoding="utf-8") as f:
            allq = json.load(f)
        math = [q for q in allq if str(q.get("topicId", "")).startswith("cnm_")]
        first = {}
        for q in math:
            n = ref_norm(q.get("prompt"))
            if n:
                first.setdefault(n, q["id"])
        _REAL["math"], _REAL["first"] = math, first
    return _REAL["math"], _REAL["first"]


@unittest.skipUnless(os.path.exists(QUESTIONS_PATH), "缺少 data/questions.json")
class TestP18RealData(unittest.TestCase):

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(data=st.data())
    def test_real_prompts_with_extra_noise_flagged(self, data):
        """取库里若干道数学题，题干加多余空白 / 标点 / 全角变体当作新题：报 R6.13 并指向原题（同题干的第一道）。"""
        math, first = real_math()
        picks = data.draw(st.lists(st.integers(0, len(math) - 1), min_size=1, max_size=4, unique=True))
        qs, tids, expect = [], [], Counter()
        for i, idx in enumerate(picks):
            orig = math[idx]
            n = ref_norm(orig["prompt"])
            assume(n != "")
            dec = data.draw(noisy(orig["prompt"]))
            assume(ref_norm(dec) == n)           # 个别带组合附加符的题干，插入后会改变规范化结果，排除
            tid = "cnm_x%d" % i
            tids.append(tid)
            qs.append(mk_q(tid + "_q1", tid, dec))
            expect[("existing", tid + "_q1", first[n])] += 1
        got = parse_r613(run_rules(qs, topics_for(tids), math))
        self.assertEqual(got, expect)
        for (_, _, oid) in got:
            self.assertTrue(any(q["id"] == oid for q in math))

    # Feature: draft-nodes-ingestion, Property 18: 题干规范化去重
    @settings(max_examples=100, deadline=None, database=None)
    @given(core=st.text(alphabet=CORE_CHARS, min_size=12, max_size=24), data=st.data())
    def test_real_fresh_prompt_not_flagged(self, core, data):
        """库里没有的全新题干：不报 R6.13。"""
        math, first = real_math()
        assume(ref_norm(core) not in first)
        q = mk_q("cnm_x0_q1", "cnm_x0", "请计算：" + data.draw(noisy(core)))
        self.assertEqual(parse_r613(run_rules([q], topics_for(["cnm_x0"]), math)), Counter())

    def test_real_known_prompt_flagged_and_fresh_not(self):
        math, first = real_math()
        orig = math[0]
        q = mk_q("cnm_x0_q1", "cnm_x0", "  " + orig["prompt"] + " 。 ")
        got = parse_r613(run_rules([q], topics_for(["cnm_x0"]), math))
        self.assertEqual(got, Counter({("existing", "cnm_x0_q1", first[ref_norm(orig["prompt"])]): 1}))
        fresh = mk_q("cnm_x0_q1", "cnm_x0", "这是一道库里绝对没有的题：甲乙丙丁戊己庚辛壬癸的和是多少？")
        self.assertEqual(parse_r613(run_rules([fresh], topics_for(["cnm_x0"]), math)), Counter())


if __name__ == "__main__":
    unittest.main()
