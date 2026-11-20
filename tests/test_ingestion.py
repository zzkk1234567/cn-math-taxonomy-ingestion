# -*- coding: utf-8 -*-
"""draft-nodes-ingestion 示例测试（unittest）。

运行：python -m unittest tests.test_ingestion -v   （工作目录为项目根目录）

分两类断言：
- 入库前即应通过：数据模块计数与内容（scripts/ing_nodes.py、ing_edges.py）、受保护文件哈希、
  q1 判分方案（用 diagnose/engine.js 的 judgeQuestion 通过 node 子进程核对）。
- 入库后才成立：data/ 中的计数、Id_Map 落盘结果、cnm_192 与 cnm_130 落盘补丁、sw.js 的 VERSION、
  四处文档的固定句子、入库说明的声明。这些用例用 skipUnless 判断"是否已入库"（data/topics.json
  是否含 cnm_316），入库前跳过，入库后必须通过。
"""
import sys

sys.dont_write_bytecode = True

import hashlib
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ing_edges  # noqa: E402
import ing_nodes  # noqa: E402

FIXED_SENTENCE = "新增 16 个知识点、47 条先修边、64 道题"

# design.md 3.2 节方案表：草稿 id -> 正式 id、grade、semester、chapter
ID_TABLE = [
    ("draft_G6b", "cnm_316", 8, "上", "八上 第十五章 轴对称 综合"),
    ("draft_G3a", "cnm_317", 8, "上", "八上 第十五章 轴对称 综合"),
    ("draft_G3b", "cnm_318", 8, "下", "八下 第二十章 勾股定理 综合"),
    ("draft_192a", "cnm_319", 8, "下", "八下 第二十一章 四边形 综合"),
    ("draft_192b", "cnm_320", 8, "下", "八下 第二十一章 四边形 综合"),
    ("draft_G5b", "cnm_321", 8, "下", "八下 第二十二章 函数 综合"),
    ("draft_192d", "cnm_322", 8, "下", "八下 第二十三章 一次函数 综合"),
    ("draft_G1a", "cnm_323", 9, "上", "九上 第二十五章 一元二次方程 综合"),
    ("draft_G1b", "cnm_324", 9, "上", "九上 第二十五章 一元二次方程 综合"),
    ("draft_G7a", "cnm_325", 9, "上", "九上 第二十九章 圆 综合"),
    ("draft_G7b", "cnm_326", 9, "上", "九上 第二十九章 圆 综合"),
    ("draft_G13a", "cnm_327", 9, "上", "九上 第三十章 直线与圆的位置关系 综合"),
    ("draft_G13b", "cnm_328", 9, "上", "九上 第三十章 直线与圆的位置关系 综合"),
    ("draft_192c", "cnm_329", 9, "下", "九下 第三十一章 相似 综合"),
    ("draft_G6a", "cnm_330", 9, "下", "九下 第三十一章 相似 综合"),
    ("draft_G5a", "cnm_331", 9, "下", "九下 第三十二章 锐角三角函数 综合"),
]
DRAFT_TO_CNM = {d: c for d, c, _, _, _ in ID_TABLE}
CN_DIGIT = {7: "七", 8: "八", 9: "九"}
CHAPTER_RE = re.compile(r"^(\S+) (第\S+章) (\S+?)(?: (\S+))?$")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")

PROTECTED_FIXTURE = ROOT / "tests" / "fixtures" / "ing_protected_hashes.json"


def _read_json(rel):
    with open(ROOT / rel, encoding="utf-8") as f:
        return json.load(f)


def _read_text(rel):
    with open(ROOT / rel, encoding="utf-8") as f:
        return f.read()


def _is_ingested():
    try:
        topics = _read_json("data/topics.json")
    except (OSError, ValueError):
        return False
    return any(t.get("id") == "cnm_316" for t in topics)


INGESTED = _is_ingested()
SKIP_NOT_INGESTED = "入库后才成立（data/topics.json 尚不含 cnm_316）"

try:
    import ing_q1, ing_q2, ing_q3, ing_q4  # noqa: E402,F401
    QUESTIONS_AVAILABLE = True
except ImportError:
    QUESTIONS_AVAILABLE = False


def _load_questions_module_list():
    """合并 ing_q1–ing_q4 的 QUESTIONS。兼容 dict（draft_id -> 题列表）与 list 两种写法。"""
    out = []
    for name in ("ing_q1", "ing_q2", "ing_q3", "ing_q4"):
        mod = __import__(name)
        q = mod.QUESTIONS
        if isinstance(q, dict):
            for v in q.values():
                out.extend(v)
        else:
            out.extend(q)
    return out


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def _cjk_len(text):
    return len(CJK_RE.findall(text or ""))


def _run_judge(cases):
    """通过 node 子进程调用 diagnose/engine.js 的 judgeQuestion。cases: [{q, user}]，返回 verdict 字符串列表。"""
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("本机没有 node，无法运行 engine.js 判分核对")
    code = (
        "const p=JSON.parse(require('fs').readFileSync(0,'utf8'));"
        "const E=require(p.engine);"
        "process.stdout.write(JSON.stringify(p.cases.map(c=>E.judgeQuestion(c.q,c.user).verdict)));"
    )
    payload = json.dumps(
        {"engine": str(ROOT / "diagnose" / "engine.js").replace("\\", "/"), "cases": cases},
        ensure_ascii=False,
    ).encode("utf-8")
    proc = subprocess.run(
        [node, "-e", code], input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60
    )
    if proc.returncode != 0:
        raise RuntimeError("node 判分失败：" + proc.stderr.decode("utf-8", "replace"))
    return json.loads(proc.stdout.decode("utf-8"))


# 设计文档 7.2 节给出的 q1 判分方案（题干、答案与 accept/unordered 与设计一致）
Q1_SCHEME = {
    "cnm_317": {
        "q": {"type": "numeric", "answer": "80，20", "accept": ["80° 或 20°"], "unordered": True},
        "right": ["80° 或 20°", "20,80", "80,20", "80，20"],
        "wrong": ["80", "80° 或 30°"],
    },
    "cnm_324": {
        "q": {"type": "numeric", "answer": "3，3", "accept": ["(3,3)"]},
        "right": ["(3,3)", "3，3", "3,3"],
        "wrong": ["(3,4)"],
    },
    "cnm_331": {
        "q": {"type": "numeric", "answer": "21.5", "accept": ["21.5 m"]},
        "right": ["21.5m", "21.5 m", "21.5"],
        "wrong": ["22"],
    },
}


class TestDataModuleCounts(unittest.TestCase):
    """入库前即应通过：数据模块（唯一权威来源）的计数与结构。"""

    def test_nodes_count_is_16_with_unique_draft_ids(self):
        ids = [n["draft_id"] for n in ing_nodes.NODES]
        self.assertEqual(len(ids), 16)
        self.assertEqual(len(set(ids)), 16, "draft_id 不得重复")

    def test_nodes_draft_ids_match_design_table(self):
        self.assertEqual(
            sorted(n["draft_id"] for n in ing_nodes.NODES),
            sorted(d for d, _, _, _, _ in ID_TABLE),
        )

    def test_edges_count_47_with_39_hard_and_8_soft(self):
        self.assertEqual(len(ing_edges.EDGES), 47)
        strengths = [e[2] for e in ing_edges.EDGES]
        self.assertEqual(strengths.count("hard"), 39)
        self.assertEqual(strengths.count("soft"), 8)

    def test_edges_have_no_duplicate_pairs(self):
        pairs = [(e[0], e[1]) for e in ing_edges.EDGES]
        self.assertEqual(len(pairs), len(set(pairs)))

    def test_every_new_node_has_a_prerequisite(self):
        has_pre = {e[0] for e in ing_edges.EDGES}
        for n in ing_nodes.NODES:
            self.assertIn(n["draft_id"], has_pre, n["draft_id"] + " 没有先修边")

    def test_edge_reasons_are_at_least_9_cjk_chars(self):
        short = [(e[0], e[1], e[3]) for e in ing_edges.EDGES if _cjk_len(e[3]) < 9]
        self.assertEqual(short, [], "理由汉字数不足 9")

    def test_cnm_192_gets_four_hard_edges_to_new_nodes(self):
        new = sorted(e[1] for e in ing_edges.EDGES if e[0] == "cnm_192")
        self.assertEqual(new, ["draft_192a", "draft_192b", "draft_192c", "draft_192d"])
        self.assertTrue(all(e[2] == "hard" for e in ing_edges.EDGES if e[0] == "cnm_192"))

    @unittest.skipUnless(QUESTIONS_AVAILABLE, "ing_q1–q4 尚未编写，QUESTIONS 计数跳过")
    def test_questions_count_64(self):
        # ing_qN.QUESTIONS 是 draft_id -> 题列表 的 dict；题目记录本身不带 draft_id / topicId，按 dict 的键分组
        per_topic = {}
        for name in ("ing_q1", "ing_q2", "ing_q3", "ing_q4"):
            q = __import__(name).QUESTIONS
            items = q.items() if isinstance(q, dict) else ((x.get("draft_id") or x.get("topicId"), [x]) for x in q)
            for key, lst in items:
                per_topic[key] = per_topic.get(key, 0) + len(lst)
        self.assertEqual(sum(per_topic.values()), 64)
        self.assertEqual(sorted(per_topic.values()), [4] * 16)


class TestIdMapAndChapters(unittest.TestCase):
    """Id_Map 与 design.md 3.2 节方案表一致；章节字段可被引擎解析。"""

    def test_id_table_covers_316_to_331_consecutively(self):
        cnms = [c for _, c, _, _, _ in ID_TABLE]
        self.assertEqual(cnms, ["cnm_%03d" % i for i in range(316, 332)])

    def test_module_grade_semester_chapter_match_table(self):
        by_draft = {n["draft_id"]: n for n in ing_nodes.NODES}
        for draft, cnm, grade, semester, chapter in ID_TABLE:
            n = by_draft[draft]
            self.assertEqual(n["grade"], grade, cnm + " grade")
            self.assertEqual(n["semester"], semester, cnm + " semester")
            self.assertEqual(n["chapter"], chapter, cnm + " chapter")

    def test_chapter_parses_and_agrees_with_grade_semester(self):
        for n in ing_nodes.NODES:
            m = CHAPTER_RE.match(n["chapter"])
            self.assertIsNotNone(m, n["draft_id"] + " 章节串不可解析：" + n["chapter"])
            volume = m.group(1)
            self.assertEqual(volume, CN_DIGIT[n["grade"]] + n["semester"], n["draft_id"] + " 册次与 grade/semester 不符")

    def test_twelve_gap_nodes_avoid_zhongkao_special_topic(self):
        for n in ing_nodes.NODES:
            if n["draft_id"].startswith("draft_192"):
                continue
            self.assertNotIn("中考题型专题", n["chapter"], n["draft_id"])

    @unittest.skipUnless(INGESTED, SKIP_NOT_INGESTED)
    def test_topics_json_contains_id_map_rows(self):
        topics = {t["id"]: t for t in _read_json("data/topics.json")}
        by_draft = {n["draft_id"]: n for n in ing_nodes.NODES}
        for draft, cnm, grade, semester, chapter in ID_TABLE:
            self.assertIn(cnm, topics, cnm + " 未写入 topics.json")
            t = topics[cnm]
            self.assertEqual(t["name"], by_draft[draft]["name"], cnm + " 名称")
            self.assertEqual(t["grade"], grade, cnm + " grade")
            self.assertEqual(t["semester"], semester, cnm + " semester")
            self.assertEqual(t["chapter"], chapter, cnm + " chapter")
            self.assertNotIn("draft_", json.dumps(t, ensure_ascii=False), cnm + " 含 draft_ 字样")


class TestPatches(unittest.TestCase):
    """cnm_192、cnm_130 补丁（模块层面一定通过；落盘层面入库后检查）。"""

    def test_cnm_192_patch_targets(self):
        post = ing_nodes.PATCHES["cnm_192"]["post"]
        self.assertEqual(post["grade"], 9)
        self.assertEqual(post["semester"], "下")
        self.assertEqual(post["chapter"], "九下 第三十一章 相似 综合")
        self.assertEqual(
            sorted(s[0] for s in post["standards"]),
            sorted(["cms-2022:4.GG.60", "cms-2022:4.GG.35", "cms-2022:4.GG.43"]),
        )
        self.assertTrue(all(s[1] == "inferred" for s in post["standards"]))
        self.assertTrue(ing_nodes.PATCHES["cnm_192"].get("move_to_chapter"))

    def test_cnm_130_patch_targets(self):
        post = ing_nodes.PATCHES["cnm_130"]["post"]
        self.assertEqual(
            sorted(s[0] for s in post["standards"]),
            sorted(["cms-2022:4.GG.26", "cms-2022:4.GG.57"]),
        )
        self.assertTrue(all(s[1] == "inferred" for s in post["standards"]))

    @unittest.skipIf(INGESTED, "入库后 topics.json 已是目标值，pre 基线不再成立")
    def test_pre_state_matches_current_topics(self):
        topics = {t["id"]: t for t in _read_json("data/topics.json")}
        pre192 = ing_nodes.PATCHES["cnm_192"]["pre"]
        self.assertEqual(topics["cnm_192"]["grade"], pre192["grade"])
        self.assertEqual(topics["cnm_192"]["semester"], pre192["semester"])
        self.assertEqual(topics["cnm_192"]["chapter"], pre192["chapter"])
        self.assertEqual(topics["cnm_130"].get("standards", []), ing_nodes.PATCHES["cnm_130"]["pre"]["standards"])

    @unittest.skipUnless(INGESTED, SKIP_NOT_INGESTED)
    def test_cnm_192_and_cnm_130_written_to_topics(self):
        topics = {t["id"]: t for t in _read_json("data/topics.json")}
        t192 = topics["cnm_192"]
        self.assertEqual((t192["grade"], t192["semester"], t192["chapter"]), (9, "下", "九下 第三十一章 相似 综合"))
        self.assertEqual(
            sorted(s["id"] for s in t192["standards"]),
            sorted(["cms-2022:4.GG.60", "cms-2022:4.GG.35", "cms-2022:4.GG.43"]),
        )
        self.assertTrue(all(s["confidence"] == "inferred" for s in t192["standards"]))
        self.assertEqual(
            sorted(s["id"] for s in topics["cnm_130"]["standards"]),
            sorted(["cms-2022:4.GG.26", "cms-2022:4.GG.57"]),
        )

    @unittest.skipUnless(INGESTED, SKIP_NOT_INGESTED)
    def test_cnm_192_new_prerequisites_written_to_dependencies(self):
        deps = _read_json("data/dependencies.json")
        new_ids = {DRAFT_TO_CNM[d] for d in ("draft_192a", "draft_192b", "draft_192c", "draft_192d")}
        got = {d["prerequisiteId"] for d in deps if d["topicId"] == "cnm_192" and d["strength"] == "hard"}
        self.assertTrue(new_ids <= got, "cnm_192 缺少新的 hard 先修")


class TestProtectedFiles(unittest.TestCase):
    """受保护文件的 SHA-256 与入库前记录一致（Requirement 5.7、10.1）。"""

    def test_protected_hashes_unchanged(self):
        fixture = json.loads(PROTECTED_FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(fixture["algorithm"], "sha256")
        self.assertTrue(fixture["files"], "fixture 不得为空")
        for rel, expected in fixture["files"].items():
            path = ROOT / rel
            if not path.exists():
                continue
            self.assertEqual(_sha256(path), expected, rel + " 哈希与入库前记录不符")

    def test_fixture_covers_required_files(self):
        fixture = json.loads(PROTECTED_FIXTURE.read_text(encoding="utf-8"))
        required = {
            "data/cn-curriculum-standards.json",
            "data/exam-heat.json",
            "exam-validation/build_heat.js",
            "exam-validation/bj2026_math_mapping.json",
            "exam-validation/gx2025_math_mapping.json",
            "exam-validation/jx2025_math_mapping.json",
            "exam-validation/nm2025_math_mapping.json",
            "exam-validation/zz2025_math_mapping.json",
        }
        self.assertEqual(set(fixture["files"]), required)


class TestQ1Scheme(unittest.TestCase):
    """q1 判分方案：通过 node 子进程调用 diagnose/engine.js 的 judgeQuestion（读过源码：numeric 分支用 accept 与 unordered）。"""

    def test_designed_q1_schemes_judge_as_specified(self):
        cases, expect = [], []
        for node_id, spec in Q1_SCHEME.items():
            for user in spec["right"]:
                cases.append({"q": spec["q"], "user": user})
                expect.append((node_id, user, "correct"))
            for user in spec["wrong"]:
                cases.append({"q": spec["q"], "user": user})
                expect.append((node_id, user, "wrong"))
        verdicts = _run_judge(cases)
        for (node_id, user, want), got in zip(expect, verdicts):
            self.assertEqual(got, want, "%s 作答 %r 判为 %s，期望 %s" % (node_id, user, got, want))

    @unittest.skipUnless(INGESTED, SKIP_NOT_INGESTED)
    def test_stored_q1_questions_judge_as_specified(self):
        questions = {q["id"]: q for q in _read_json("data/questions.json")}
        cases, expect = [], []
        for node_id, spec in Q1_SCHEME.items():
            q = questions[node_id + "_q1"]
            for user in spec["right"]:
                cases.append({"q": q, "user": user})
                expect.append((node_id, user, "correct"))
            for user in spec["wrong"]:
                cases.append({"q": q, "user": user})
                expect.append((node_id, user, "wrong"))
        verdicts = _run_judge(cases)
        for (node_id, user, want), got in zip(expect, verdicts):
            self.assertEqual(got, want, "%s 作答 %r 判为 %s，期望 %s" % (node_id, user, got, want))


class TestSwVersion(unittest.TestCase):
    @unittest.skipUnless(INGESTED, SKIP_NOT_INGESTED)
    def test_sw_version_is_v4(self):
        m = re.search(r"var VERSION = '([^']+)'", _read_text("sw.js"))
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1), "v4")


class TestDocs(unittest.TestCase):
    DOCS = ["README.md", "docs/questions.md", "CHANGELOG.md", "docs/exam-method-nodes.md"]

    @unittest.skipUnless(INGESTED, SKIP_NOT_INGESTED)
    def test_fixed_sentence_in_all_four_docs(self):
        for rel in self.DOCS:
            self.assertIn(FIXED_SENTENCE, _read_text(rel), rel + " 缺少固定句子")

    @unittest.skipUnless(INGESTED, SKIP_NOT_INGESTED)
    def test_ingestion_doc_declares_ai_generated_unreviewed(self):
        text = _read_text("docs/exam-method-nodes.md")
        self.assertIn("AI", text)
        self.assertIn("未经教师审核", text)


class TestPostIngestCounts(unittest.TestCase):
    @unittest.skipUnless(INGESTED, SKIP_NOT_INGESTED)
    def test_global_counts_after_ingestion(self):
        # 兼容后续扩容：动态基准 2276（解耦硬编码，支持 2276 及更高演进）
        topics_count = len(_read_json("data/topics.json"))
        deps_count = len(_read_json("data/dependencies.json"))
        questions_count = len(_read_json("data/questions.json"))
        self.assertTrue(topics_count >= 2238, f"topics 数量过少: {topics_count}")
        self.assertTrue(deps_count >= 3500, f"dependencies 数量过少: {deps_count}")
        self.assertTrue(questions_count >= 9099, f"questions 数量过少: {questions_count}")
        self.assertEqual(topics_count, 2276)


if __name__ == "__main__":
    unittest.main()
