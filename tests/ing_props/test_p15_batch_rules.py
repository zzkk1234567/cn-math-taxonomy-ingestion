"""Property 15：题库批次规则。

被测：ing_lib.batch_rules 的 B1、B5–B9（对应 Problem.code R6.1、R6.5、R6.6、R6.7、R6.8、R6.9）。
做法：用 Hypothesis 生成合规的小批次（2–4 个节点，每节点 4 题），断言合规批次返回 []；
再逐条注入单一违规，断言对应规则（且仅这一类规则相关的 code）被报告，where 指向违规的题 id / 节点 id / "批次"；
同时注入多类违规时都被报告。参考判定（ref_codes）是测试里独立写的计数 / 集合逻辑，不调用 ing_lib 的任何内部辅助。

Validates: Requirements 6.1, 6.5, 6.6, 6.7, 6.8, 6.9
"""
import copy
import json
import os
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

# 本测试关心的六个 code；测试里造出的批次除这些之外不会触发别的规则
SIX = frozenset({"R6.1", "R6.5", "R6.6", "R6.7", "R6.8", "R6.9"})
# 独立写一份字段白名单（R6.9），不引用 ing_lib.QUESTION_ALLOWED_FIELDS
ALLOWED = frozenset({"id", "topicId", "difficulty", "type", "prompt", "answer", "explanation",
                     "choices", "figure", "hideChoiceText", "accept", "verify", "unordered",
                     "fixed_from_source"})
DIFFS = ["basic", "standard", "advanced"]
BATCH = "批次"
ALIEN = "cnm_990"          # 永远不属于本批的节点 id

TOKEN_CHARS = "甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥"


def token(i):
    """两个汉字的唯一记号（i < len² = 484）：题干 / 选项里不含数字，保证各题互不相同且不触发禁用语。"""
    n = len(TOKEN_CHARS)
    return TOKEN_CHARS[(i // n) % n] + TOKEN_CHARS[i % n]


# ---- 独立的参考判定 -----------------------------------------------------------------

def ref_codes(qs, nodes, p):
    """参考：对 B1、B5–B9 应报告的 code 集合。只用简单的计数 / 集合逻辑；参数为 None 时跳过对应批次计数。"""
    codes = set()
    nodeset = set(nodes)
    per = {t: [] for t in nodes}
    for q in qs:
        if q.get("topicId") in nodeset:
            per[q["topicId"]].append(q)
        else:
            codes.add("R6.1")                                   # 题不属于本批节点
    if p["node_count"] is not None and len(nodes) != p["node_count"]:
        codes.add("R6.1")
    if p["total_questions"] is not None and len(qs) != p["total_questions"]:
        codes.add("R6.1")
    for t in nodes:
        want = sorted("%s_q%d" % (t, i) for i in range(1, p["per_node"] + 1))
        if sorted(q["id"] for q in per[t]) != want:            # 题数、缺 _qN、id 格式、重复 id 都落在这里
            codes.add("R6.1")
        if per[t]:
            ds = [q["difficulty"] for q in per[t]]
            non_q1_basic = [q for q in per[t] if q["id"] != t + "_q1" and q["difficulty"] == "basic"]
            if "basic" not in ds or "standard" not in ds or not non_q1_basic:
                codes.add("R6.5")
    n_adv = sum(1 for q in qs if q["difficulty"] == "advanced")
    if p["max_advanced"] is not None and n_adv > p["max_advanced"]:
        codes.add("R6.6")
    n_nc = sum(1 for q in qs if q["type"] in ("numeric", "choice"))
    if p["min_numeric_choice"] is not None and n_nc < p["min_numeric_choice"]:
        codes.add("R6.7")
    if any(q["type"] not in ("numeric", "choice", "short") for q in qs):
        codes.add("R6.7")                                       # self 等题型
    for q in qs:
        if set(q) - ALLOWED:
            codes.add("R6.9")
        ex = q.get("explanation")
        if not (isinstance(ex, str) and ex.strip()):
            codes.add("R6.9")
        if q["type"] == "choice":
            ch = q["choices"]
            keys = [c["key"] for c in ch]
            texts = ["".join(c["text"].split()) for c in ch]
            if not 3 <= len(ch) <= 4 or keys != list("ABCD")[:len(ch)] \
                    or len(set(texts)) != len(texts) or q["answer"] not in keys:
                codes.add("R6.8")
    return codes


# ---- 生成器：合规的小批次 -------------------------------------------------------------

def draw_diffs(draw, need_adv):
    """4 个难度，保证含 basic 与 standard 且 q1 之外有 basic；need_adv 时保证含 advanced。"""
    ds = [draw(st.sampled_from(DIFFS)) for _ in range(4)]
    if need_adv:
        ds[3] = "advanced"
        ds[2] = "basic"
    if "basic" not in ds[1:]:
        ds[draw(st.integers(1, 3))] = "basic"
    if "standard" not in ds:
        ds[0] = "standard"
    return ds


single_answers = st.one_of(
    st.integers(-50, 50).map(str),
    st.tuples(st.integers(-9, 9), st.integers(1, 9)).map(lambda t: "%d/%d" % t),
    st.tuples(st.integers(0, 20), st.integers(1, 9)).map(lambda t: "%d.%d" % t),
)


@st.composite
def batches(draw, force_choice=False, need_adv=False):
    """合规批次：{"qs": [...], "topics": {tid: topic}, "nodes": [tid, ...]}。"""
    n = draw(st.integers(2, 4))
    topics, qs, nodes = {}, [], []
    for k in range(n):
        tid = "cnm_9%02d" % k
        nodes.append(tid)
        ds = draw_diffs(draw, need_adv and k == 0)
        types = [draw(st.sampled_from(["numeric", "choice"]))]
        types += [draw(st.sampled_from(["numeric", "choice", "short"])) for _ in range(3)]
        if force_choice and k == 0:
            types[2] = "choice"
        dq_question = "诊断" + token(100 + k) + "求值"
        dq_answer = None
        for j in range(4):
            idx = k * 4 + j
            q = {"id": "%s_q%d" % (tid, j + 1), "topicId": tid, "difficulty": ds[j], "type": types[j],
                 "prompt": "求" + token(idx) + "的值", "answer": None, "explanation": "解：" + token(300 + idx)}
            if types[j] == "numeric":
                if draw(st.integers(0, 4)) == 0:                         # 多值答案（全角逗号）
                    q["answer"] = "%s，%s" % (draw(single_answers), draw(single_answers))
                else:
                    q["answer"] = draw(single_answers)
                    if draw(st.booleans()):                              # 带 verify：由题干数值另算
                        a, b = draw(st.integers(0, 30)), draw(st.integers(0, 30))
                        q["answer"] = str(a + b)
                        q["verify"] = "%d+%d" % (a, b)
            elif types[j] == "choice":
                m = draw(st.integers(3, 4))
                right = draw(st.integers(0, m - 1))
                q["choices"] = [{"key": "ABCD"[o], "text": token(200 + idx * 4 + o) + "项"} for o in range(m)]
                q["answer"] = "ABCD"[right]
            else:
                q["answer"] = "略答" + token(idx)
            if j == 0:
                dq_answer = q["answer"] if q["type"] == "numeric" else q["choices"][right]["text"]
                q["prompt"] = dq_question
                if draw(st.booleans()):                                  # q1 在原题之后追加说明，需 fixed_from_source
                    q["prompt"] += "请作答。"
                    q["fixed_from_source"] = "追加了作答说明"
            qs.append(q)
        topics[tid] = {"id": tid, "name": "测试节点" + token(k), "domain": "数与代数",
                       "diagnostic_question": {"question": dq_question, "answer": dq_answer}}
    return {"qs": qs, "topics": topics, "nodes": nodes}


def params_of(b):
    """按这个合规批次本身的计数给出批次常量（边界值：恰好等于）。"""
    qs = b["qs"]
    return {"node_count": len(b["nodes"]), "per_node": 4, "total_questions": len(qs),
            "max_advanced": sum(1 for q in qs if q["difficulty"] == "advanced"),
            "min_numeric_choice": sum(1 for q in qs if q["type"] in ("numeric", "choice"))}


def call(b, qs=None, p=None):
    return ing_lib.batch_rules(b["qs"] if qs is None else qs, b["topics"], **(p or params_of(b)))


# ---- 违规注入：每个函数就地修改 qs（或参数字典），返回应出现的 (code, where, 消息前缀) 列表 -----------

def non_q1(qs, typ=None):
    return [q for q in qs if not q["id"].endswith("_q1") and (typ is None or q["type"] == typ)]


def inject_b1(qs, data, nodes):
    q = data.draw(st.sampled_from(qs))
    kind = data.draw(st.sampled_from(["drop", "extra", "dup", "rename", "bad_id", "alien"]))
    tid = q["topicId"]
    if kind in ("extra", "dup"):
        q = data.draw(st.sampled_from(non_q1(qs)))
        tid = q["topicId"]
        c = copy.deepcopy(q)
        c["prompt"] += "补"                                   # 题干仍各不相同
        if kind == "extra":
            c["id"] = tid + "_q5"
        qs.append(c)
    elif kind == "drop":
        qs.remove(q)
    elif kind == "rename":
        q["id"] = tid + "_q9"
    elif kind == "bad_id":
        q["id"] = "bad_id_" + tid
    else:
        q["topicId"] = ALIEN
        return [("R6.1", q["id"], "B1")]
    return [("R6.1", tid, "B1")]


def inject_b1_params(data, p, nodes, qs):
    kind = data.draw(st.sampled_from(["node_count", "total", "per_node"]))
    if kind == "node_count":
        p["node_count"] = len(nodes) + data.draw(st.sampled_from([-1, 1, 2]))
        return [("R6.1", BATCH, "B1")]
    if kind == "total":
        p["total_questions"] = len(qs) + data.draw(st.sampled_from([-1, 1, 3]))
        return [("R6.1", BATCH, "B1")]
    p["per_node"] = data.draw(st.sampled_from([3, 5]))
    return [("R6.1", t, "B1") for t in nodes]


def inject_b5(qs, data, nodes):
    tid = data.draw(st.sampled_from(nodes))
    mine = sorted((q for q in qs if q["topicId"] == tid), key=lambda q: q["id"])
    kind = data.draw(st.sampled_from(["no_basic", "no_standard", "basic_only_q1"]))
    for q in mine:
        if kind == "no_basic":
            q["difficulty"] = data.draw(st.sampled_from(["standard", "advanced"]))
        elif kind == "no_standard":
            q["difficulty"] = data.draw(st.sampled_from(["basic", "advanced"]))
        else:
            q["difficulty"] = "basic" if q["id"].endswith("_q1") else data.draw(st.sampled_from(["standard", "advanced"]))
    return [("R6.5", tid, "B5")]


def inject_b6_params(p, qs):
    """advanced 上限设为实际数 - 1（实际数为 0 时无法违规，返回 []）。"""
    n_adv = sum(1 for q in qs if q["difficulty"] == "advanced")
    if n_adv == 0:
        return []
    p["max_advanced"] = n_adv - 1
    return [("R6.6", BATCH, "B6")]


def inject_b7_params(p, qs):
    p["min_numeric_choice"] = sum(1 for q in qs if q["type"] in ("numeric", "choice")) + 1
    return [("R6.7", BATCH, "B7")]


def inject_b7_self(qs, data):
    q = data.draw(st.sampled_from(non_q1(qs)))
    q["type"] = "self"
    q.pop("choices", None)
    q.pop("verify", None)
    return [("R6.7", q["id"], "B7")]


def inject_b8(qs, data):
    cands = non_q1(qs, "choice")
    if not cands:
        return []
    q = data.draw(st.sampled_from(cands))
    ch = q["choices"]
    kind = data.draw(st.sampled_from(["two", "five", "swap", "skip_b", "dup", "dup_space", "dup_trailing", "bad_answer"]))
    i, j = data.draw(st.sampled_from([(a, b) for a in range(len(ch)) for b in range(len(ch)) if a != b]))
    if kind == "two":
        q["choices"] = ch[:2]
    elif kind == "five":
        q["choices"] = ch + [{"key": k, "text": "多余选项" + k} for k in "ABCDE"[len(ch):5]]
    elif kind == "swap":
        ch[0]["key"], ch[1]["key"] = ch[1]["key"], ch[0]["key"]
    elif kind == "skip_b":
        q["choices"] = [c for c in ch if c["key"] != "B"]
    elif kind == "dup":
        ch[j]["text"] = ch[i]["text"]
    elif kind == "dup_space":
        ch[j]["text"] = ch[i]["text"][:1] + " " + ch[i]["text"][1:]
    elif kind == "dup_trailing":
        ch[j]["text"] = ch[i]["text"] + " "
    else:
        q["answer"] = data.draw(st.sampled_from(["E", "Z", "a"]))
    return [("R6.8", q["id"], None)]


def inject_b9(qs, data):
    q = data.draw(st.sampled_from(qs))
    kind = data.draw(st.sampled_from(["percent", "shown", "foo", "note", "expl_empty", "expl_blank", "expl_missing"]))
    if kind == "percent":
        q["percent"] = True
    elif kind == "shown":
        q["shown"] = [["1+1", "1+1=2"]]
    elif kind in ("foo", "note"):
        q[kind] = "x"
    elif kind == "expl_empty":
        q["explanation"] = ""
    elif kind == "expl_blank":
        q["explanation"] = "  \n"
    else:
        del q["explanation"]
    return [("R6.9", q["id"], None)]


class TestP15BatchRules(unittest.TestCase):
    # ---- 断言辅助 ------------------------------------------------------------------

    def assert_well_formed(self, probs):
        self.assertIsInstance(probs, list)
        for p in probs:
            self.assertIsInstance(p, ing_lib.Problem)
            self.assertTrue(isinstance(p.where, str) and p.where, p)

    def assert_pairs(self, probs, pairs):
        for code, where, prefix in pairs:
            self.assertTrue(
                any(p.code == code and p.where == where and (prefix is None or p.message.startswith(prefix))
                    for p in probs),
                (code, where, prefix, probs))

    def assert_against_ref(self, b, qs, p, pairs):
        """报告的 code 集合 == 独立参考判定；每个预期的 (code, where) 都出现；除六个 code 外没有别的规则被触发。"""
        probs = call(b, qs, p)
        self.assert_well_formed(probs)
        got = {x.code for x in probs}
        self.assertEqual(got, ref_codes(qs, b["nodes"], p), probs)
        self.assertLessEqual(got, SIX)
        self.assert_pairs(probs, pairs)
        return probs

    # ---- 合规批次 --------------------------------------------------------------------

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches())
    def test_compliant_batch_has_no_problems(self, b):
        """合规批次（含边界：advanced 恰等于上限、numeric+choice 恰等于下限）返回 []。"""
        self.assertEqual(ref_codes(b["qs"], b["nodes"], params_of(b)), set())
        probs = call(b)
        self.assertIsInstance(probs, list)
        self.assertEqual(probs, [])

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches())
    def test_extra_topics_outside_node_ids_are_ignored(self, b):
        """约定 C7：topics_by_id 里多出的别的节点，用 node_ids 指定本批节点后不影响结果。"""
        topics = dict(b["topics"])
        topics["cnm_980"] = {"id": "cnm_980", "name": "别批节点", "domain": "数与代数",
                             "diagnostic_question": {"question": "诊断乙", "answer": "1"}}
        probs = ing_lib.batch_rules(b["qs"], topics, node_ids=b["nodes"], **params_of(b))
        self.assertEqual(probs, [])

    # ---- B1 / R6.1 -------------------------------------------------------------------

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches(), data=st.data())
    def test_b1_question_level_violations(self, b, data):
        """节点题数 ≠ 4、缺 _qN、id 格式不对、重复 id、topicId 不属于本批：报 R6.1，where 为节点 id / 题 id。"""
        qs = copy.deepcopy(b["qs"])
        pairs = inject_b1(qs, data, b["nodes"])
        probs = self.assert_against_ref(b, qs, params_of(b), pairs)
        self.assertIn("R6.1", {x.code for x in probs})

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches(), data=st.data())
    def test_b1_batch_level_violations(self, b, data):
        """总题数 ≠ total_questions、节点数 ≠ node_count、per_node 与实际不符：报 R6.1，且只有 R6.1。"""
        p = params_of(b)
        pairs = inject_b1_params(data, p, b["nodes"], b["qs"])
        probs = self.assert_against_ref(b, b["qs"], p, pairs)
        self.assertEqual({x.code for x in probs}, {"R6.1"})

    # ---- B5 / R6.5 -------------------------------------------------------------------

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches(), data=st.data())
    def test_b5_difficulty_violations(self, b, data):
        """缺 basic、缺 standard、除 q1 外无 basic：报 R6.5，where 为该节点 id。"""
        qs = copy.deepcopy(b["qs"])
        pairs = inject_b5(qs, data, b["nodes"])
        probs = self.assert_against_ref(b, qs, params_of(b), pairs)
        self.assertIn("R6.5", {x.code for x in probs})

    # ---- B6 / R6.6 -------------------------------------------------------------------

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches(need_adv=True))
    def test_b6_advanced_limit_boundary(self, b):
        """advanced 总数恰等于上限时通过；上限少 1 时只报 R6.6（where=批次）。"""
        p = params_of(b)
        self.assertGreaterEqual(p["max_advanced"], 1)
        self.assertEqual(call(b, None, p), [])
        pairs = inject_b6_params(p, b["qs"])
        probs = self.assert_against_ref(b, b["qs"], p, pairs)
        self.assertEqual({x.code for x in probs}, {"R6.6"})

    # ---- B7 / R6.7 -------------------------------------------------------------------

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches())
    def test_b7_numeric_choice_minimum_boundary(self, b):
        """numeric+choice 总数恰等于下限时通过；下限多 1 时只报 R6.7（where=批次）。"""
        p = params_of(b)
        self.assertEqual(call(b, None, p), [])
        pairs = inject_b7_params(p, b["qs"])
        probs = self.assert_against_ref(b, b["qs"], p, pairs)
        self.assertEqual({x.code for x in probs}, {"R6.7"})

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches(), data=st.data())
    def test_b7_self_type_reported(self, b, data):
        """出现 self 题型：报 R6.7，where 为该题 id。"""
        qs = copy.deepcopy(b["qs"])
        pairs = inject_b7_self(qs, data)
        probs = self.assert_against_ref(b, qs, params_of(b), pairs)
        self.assertIn("R6.7", {x.code for x in probs})

    # ---- B8 / R6.8 -------------------------------------------------------------------

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches(force_choice=True), data=st.data())
    def test_b8_choice_violations(self, b, data):
        """选项 <3 或 >4、key 不连续 / 乱序、选项文字重复（含去空白后重复）、answer 不是任何 key：只报 R6.8。"""
        qs = copy.deepcopy(b["qs"])
        pairs = inject_b8(qs, data)
        self.assertTrue(pairs)
        probs = self.assert_against_ref(b, qs, params_of(b), pairs)
        self.assertEqual({x.code for x in probs}, {"R6.8"})

    # ---- B9 / R6.9 -------------------------------------------------------------------

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches(), data=st.data())
    def test_b9_field_violations(self, b, data):
        """白名单外字段（含 percent、shown）、explanation 为空 / 全空白 / 缺失：只报 R6.9，where 为该题 id。"""
        qs = copy.deepcopy(b["qs"])
        pairs = inject_b9(qs, data)
        probs = self.assert_against_ref(b, qs, params_of(b), pairs)
        self.assertEqual({x.code for x in probs}, {"R6.9"})

    # ---- 参数为 None / 默认值 ------------------------------------------------------------

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches(need_adv=True), skip=st.lists(st.booleans(), min_size=4, max_size=4))
    def test_none_params_skip_batch_count_checks(self, b, skip):
        """节点数 / 总题数 / advanced 上限 / numeric+choice 下限传 None 时跳过对应检查。"""
        qs = b["qs"]
        p = params_of(b)
        p["node_count"] = len(b["nodes"]) + 1
        p["total_questions"] = len(qs) + 1
        inject_b6_params(p, qs)
        inject_b7_params(p, qs)
        for key, flag in zip(("node_count", "total_questions", "max_advanced", "min_numeric_choice"), skip):
            if flag:
                p[key] = None
        probs = ing_lib.batch_rules(qs, b["topics"], **p)
        self.assert_well_formed(probs)
        want = set()
        if not (skip[0] and skip[1]):
            want.add("R6.1")
        if not skip[2]:
            want.add("R6.6")
        if not skip[3]:
            want.add("R6.7")
        self.assertEqual({x.code for x in probs}, want, probs)
        self.assertEqual({x.code for x in probs}, ref_codes(qs, b["nodes"], p))
        if all(skip):
            self.assertEqual(probs, [])

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches())
    def test_default_constants_are_the_full_batch(self, b):
        """不传常量时按默认的 16 节点 / 64 题 / numeric+choice ≥ 58 检查：小批次必报 R6.1 与 R6.7（where=批次）。"""
        probs = ing_lib.batch_rules(b["qs"], b["topics"])
        self.assert_pairs(probs, [("R6.1", BATCH, "B1"), ("R6.7", BATCH, "B7")])

    # ---- 一次报全、不修改入参 --------------------------------------------------------------

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches(force_choice=True, need_adv=True), data=st.data())
    def test_multiple_violation_kinds_all_reported(self, b, data):
        """同时注入两类以上违规时，每一类都出现，且总体与参考判定一致。"""
        cats = data.draw(st.lists(st.sampled_from(["B1", "B5", "B6", "B7", "B8", "B9"]),
                                  min_size=2, max_size=6, unique=True))
        qs = copy.deepcopy(b["qs"])
        p = params_of(b)
        pairs, targets = [], set()
        if "B5" in cats:
            pairs += inject_b5(qs, data, b["nodes"])
            targets.add("R6.5")
        if "B8" in cats:
            pairs += inject_b8(qs, data)
            targets.add("R6.8")
        if "B9" in cats:
            pairs += inject_b9(qs, data)
            targets.add("R6.9")
        if "B1" in cats:
            pairs += inject_b1_params(data, p, b["nodes"], qs)
            targets.add("R6.1")
        if "B6" in cats:
            got6 = inject_b6_params(p, qs)
            pairs += got6
            if got6:
                targets.add("R6.6")
        if "B7" in cats:
            pairs += inject_b7_params(p, qs)
            targets.add("R6.7")
        probs = self.assert_against_ref(b, qs, p, pairs)
        self.assertLessEqual(targets, {x.code for x in probs})

    # Feature: draft-nodes-ingestion, Property 15: 题库批次规则
    @settings(max_examples=100, deadline=None, database=None)
    @given(b=batches(force_choice=True), data=st.data())
    def test_returns_problem_list_and_does_not_mutate_inputs(self, b, data):
        """返回 list[Problem]、不抛异常、不修改任何入参（深拷贝比较）。"""
        qs = copy.deepcopy(b["qs"])
        inject_b9(qs, data)
        inject_b8(qs, data)
        inject_b1(qs, data, b["nodes"])
        existing = [{"id": "cnm_001_q1", "topicId": "cnm_001", "prompt": "已有题干甲乙丙"}]
        shown = {qs[0]["id"]: [("1+1", "1+1=2")]}
        geometry = {qs[0]["id"]}
        node_ids = list(b["nodes"])
        topics = b["topics"]
        p = params_of(b)
        snapshot = copy.deepcopy((qs, topics, existing, shown, geometry, node_ids, p))
        probs = ing_lib.batch_rules(qs, topics, existing, shown=shown, geometry_ids=geometry,
                                    node_ids=node_ids, **p)
        self.assert_well_formed(probs)
        self.assertEqual((qs, topics, existing, shown, geometry, node_ids, p), snapshot)

    # ---- 真实数据示例 ------------------------------------------------------------------

    @staticmethod
    def _load(name):
        with open(os.path.join(ROOT, "data", name), "r", encoding="utf-8") as f:
            return json.load(f)

    def test_real_data_single_node_smoke(self):
        """用 questions.json 里 cnm_h001、cnm_h002 的 4 题做单节点冒烟：不抛异常，code 均以 "R" 开头（不要求为空）。"""
        topics = {t["id"]: t for t in self._load("topics.json")}
        questions = self._load("questions.json")
        for tid in ("cnm_h001", "cnm_h002"):
            qs = [q for q in questions if q.get("topicId") == tid]
            self.assertEqual(len(qs), 4, tid)
            snapshot = copy.deepcopy((qs, topics[tid]))
            probs = ing_lib.batch_rules(qs, {tid: topics[tid]}, node_count=None, total_questions=None,
                                        max_advanced=None, min_numeric_choice=None)
            self.assertIsInstance(probs, list)
            for p in probs:
                self.assertIsInstance(p, ing_lib.Problem)
                self.assertTrue(p.code.startswith("R"), p)
            self.assertEqual((qs, topics[tid]), snapshot)


if __name__ == "__main__":
    unittest.main()
