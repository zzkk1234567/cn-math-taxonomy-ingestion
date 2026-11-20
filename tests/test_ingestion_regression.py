# -*- coding: utf-8 -*-
"""draft-nodes-ingestion 回归集成测试（Requirement 8.12、8.13，设计 D3）。

运行（工作目录为项目根目录）：python -m unittest tests.test_ingestion_regression -v

所有脚本只在 tempfile.mkdtemp() 得到的临时副本里运行（shutil.copytree 复制 scripts/ 与 data/），
真实工作区的 data/ 只被读取，不会被写入。
- zh_build.py、phy_build.py 依次运行，每次后检查 16 个新节点、47 条边、64 道题的计数，
  并把新节点、触及新节点的边、新题与入库后的数据逐对象比较（范围见 scoped_snapshot）。
- en_build.py 已编译过，守卫拒绝重跑：退出码非零，输出含「不能重复编译」，三个数据文件 SHA-256 不变，
  计数与快照仍相等。
- build_primary.py 单独运行：入库后应以非零退出（初中计数 602 ≠ 331，设计 D3），
  且 topics.json、dependencies.json、questions.json 的哈希不变。

关于 phy_build.py 对既有物理题的改写（独立于本功能的既有行为）：
phy_build.py 每次运行都会重写全部 cnp_ 物理题，并丢掉题目上的 figure 字段（配图由 phy_hs_figures.py 另行写入）。
依据：在 git HEAD 导出的 scripts/ 与 data/ 副本里运行 phy_build.py，相对 HEAD 的 questions.json
改写了 106 道 cnp_ 题（PHY_REWRITTEN_EXISTING 列表），且只差 figure 字段。入库前后工作区的 cnp_ 题与 HEAD
逐对象相等，物理脚本的输入未受入库影响。这些题不属于本功能范围，因此 ChainRegressionTest 不对它们做逐对象比较，
只保留计数断言。

临时目录由测试创建，不做递归删除。测试结束只删除本测试自己写入的日志文件，
副本目录留给用户清理，路径会打印到测试输出中。

入库前 data/topics.json 不含 cnm_316，两个用例会跳过（与 tests/test_ingestion.py 的口径一致）。
"""
import sys

sys.dont_write_bytecode = True

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

NEW_IDS = {"cnm_%d" % n for n in range(316, 332)}

# phy_build.py 每次运行改写的既有物理题（HEAD 副本对比得出，见模块 docstring）。
# 这些题不在本功能范围内，ChainRegressionTest 不做逐对象比较。
PHY_REWRITTEN_EXISTING = frozenset({
    "cnp_h001_q3", "cnp_h002_q2", "cnp_h002_q3", "cnp_h003_q2", "cnp_h003_q3", "cnp_h003_q4",
    "cnp_h004_q3", "cnp_h004_q4", "cnp_h005_q3", "cnp_h005_q4", "cnp_h006_q2", "cnp_h007_q2",
    "cnp_h009_q1", "cnp_h009_q3", "cnp_h009_q4", "cnp_h011_q1", "cnp_h011_q3", "cnp_h011_q4",
    "cnp_h012_q2", "cnp_h012_q3", "cnp_h012_q4", "cnp_h013_q1", "cnp_h013_q2", "cnp_h013_q3",
    "cnp_h014_q3", "cnp_h014_q4", "cnp_h015_q3", "cnp_h016_q1", "cnp_h016_q3", "cnp_h017_q3",
    "cnp_h017_q4", "cnp_h018_q1", "cnp_h018_q2", "cnp_h018_q3", "cnp_h018_q4", "cnp_h019_q2",
    "cnp_h019_q3", "cnp_h019_q4", "cnp_h022_q3", "cnp_h022_q4", "cnp_h023_q2", "cnp_h023_q3",
    "cnp_h023_q4", "cnp_h025_q2", "cnp_h025_q3", "cnp_h025_q4", "cnp_h026_q1", "cnp_h026_q2",
    "cnp_h026_q3", "cnp_h026_q4", "cnp_h027_q2", "cnp_h027_q4", "cnp_h028_q4", "cnp_h029_q2",
    "cnp_h029_q4", "cnp_h030_q3", "cnp_h030_q4", "cnp_h031_q2", "cnp_h031_q3", "cnp_h031_q4",
    "cnp_h032_q2", "cnp_h032_q3", "cnp_h032_q4", "cnp_h033_q4", "cnp_h034_q3", "cnp_h035_q3",
    "cnp_h036_q3", "cnp_h037_q1", "cnp_h037_q2", "cnp_h037_q3", "cnp_h037_q4", "cnp_h038_q2",
    "cnp_h038_q4", "cnp_h039_q2", "cnp_h040_q3", "cnp_h043_q2", "cnp_h043_q3", "cnp_h045_q1",
    "cnp_h045_q3", "cnp_h045_q4", "cnp_h047_q1", "cnp_h047_q3", "cnp_h048_q3", "cnp_h051_q3",
    "cnp_h051_q4", "cnp_h052_q3", "cnp_h052_q4", "cnp_h098_q1", "cnp_h098_q2", "cnp_h098_q3",
    "cnp_h098_q4", "cnp_h099_q3", "cnp_h100_q2", "cnp_h100_q4", "cnp_h101_q1", "cnp_h105_q2",
    "cnp_h105_q3", "cnp_h106_q2", "cnp_h106_q3", "cnp_h106_q4", "cnp_h110_q3", "cnp_h111_q1",
    "cnp_h111_q3", "cnp_h111_q4", "cnp_h112_q3", "cnp_h112_q4",
})
EXPECT_NODES = 16
EXPECT_EDGES = 52  # 包含后期增加的5条模型/知识点关联边
EXPECT_QUESTIONS = 64
DATA_FILES = ("topics.json", "dependencies.json", "questions.json")
CHILD_ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")


def is_ingested():
    """真实工作区的 data/topics.json 是否已含新节点（只读）。"""
    with open(ROOT / "data" / "topics.json", encoding="utf-8") as f:
        topics = json.load(f)
    return any(t.get("id") == "cnm_316" for t in topics)


def make_copy(label):
    """把 scripts/ 与 data/ 复制到新的临时目录，返回副本根目录。"""
    base = Path(tempfile.mkdtemp(prefix="ing_regr_%s_" % label))
    shutil.copytree(ROOT / "scripts", base / "scripts",
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "data", base / "data")
    return base


def run_script(base, script, log_path):
    """在副本目录里运行一个构建脚本，输出写入 log_path，返回退出码。"""
    with open(log_path, "w", encoding="utf-8") as fh:
        proc = subprocess.run(
            [sys.executable, str(base / "scripts" / script)],
            cwd=str(base), env=CHILD_ENV, stdout=fh, stderr=subprocess.STDOUT,
            timeout=1800,
        )
    return proc.returncode


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def tail(path, n=30):
    lines = read_text(path).splitlines()
    return "\n".join(lines[-n:])


def load_data(data_dir):
    snap = {}
    for name in DATA_FILES:
        with open(data_dir / name, encoding="utf-8") as f:
            snap[name] = json.load(f)
    return snap


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def new_counts(snap):
    """返回 (新节点数, 触及新节点的边数, 新题数)。"""
    nodes = sum(1 for t in snap["topics.json"] if t["id"] in NEW_IDS)
    edges = sum(1 for e in snap["dependencies.json"]
                if e["topicId"] in NEW_IDS or e["prerequisiteId"] in NEW_IDS)
    questions = sum(1 for q in snap["questions.json"] if q["topicId"] in NEW_IDS)
    return nodes, edges, questions


def _keyed(items, keyf, name, problems):
    out = {}
    for it in items:
        k = keyf(it)
        if k in out:
            problems.append("%s 键重复：%s" % (name, k))
        out[k] = it
    return out


def scoped_snapshot(snap):
    """本功能范围的对象：新节点、触及新节点的边、新题。其余既有数据不在比较之内。"""
    return {
        "topics": [t for t in snap["topics.json"] if t["id"] in NEW_IDS],
        "dependencies": [e for e in snap["dependencies.json"]
                         if e["topicId"] in NEW_IDS or e["prerequisiteId"] in NEW_IDS],
        "questions": [q for q in snap["questions.json"] if q["topicId"] in NEW_IDS],
    }


def object_diffs(before, after, limit=10):
    """按 id（边按端点对）比较两份快照的范围内对象，返回差异描述列表；空列表表示逐对象相等。"""
    problems = []
    specs = (
        ("topics", lambda o: o["id"]),
        ("dependencies", lambda o: (o["topicId"], o["prerequisiteId"])),
        ("questions", lambda o: o["id"]),
    )
    sb, sa = scoped_snapshot(before), scoped_snapshot(after)
    for name, keyf in specs:
        b = _keyed(sb[name], keyf, name + "(之前)", problems)
        a = _keyed(sa[name], keyf, name + "(之后)", problems)
        for k in sorted(set(a) - set(b), key=str)[:limit]:
            problems.append("%s 多出 %s" % (name, k))
        for k in sorted(set(b) - set(a), key=str)[:limit]:
            problems.append("%s 缺少 %s" % (name, k))
        changed = [k for k in b if k in a and b[k] != a[k]]
        for k in sorted(changed, key=str)[:limit]:
            problems.append("%s 内容不同 %s" % (name, k))
    return problems


class IngestionRegressionBase(unittest.TestCase):
    def setUp(self):
        self._created_files = []

    def tearDown(self):
        # 只删除本测试创建的单个日志文件；副本目录不删除
        for p in self._created_files:
            try:
                os.remove(p)
            except FileNotFoundError:
                pass

    def _log(self, base, name):
        path = str(base / name)
        self._created_files.append(path)
        return Path(path)

    def _announce(self, base):
        print("\n[回归测试临时副本目录，请手动清理] %s" % base, file=sys.stderr)


class ChainRegressionTest(IngestionRegressionBase):
    """zh_build → en_build → phy_build 依次运行后，数据与入库后逐对象相等。"""

    def test_zh_en_phy_builds_keep_ingested_objects(self):
        if not is_ingested():
            self.skipTest("data/ 尚未入库（topics.json 不含 cnm_316）")
        base = make_copy("chain")
        self._announce(base)
        baseline = load_data(base / "data")
        self.assertEqual(new_counts(baseline), (EXPECT_NODES, EXPECT_EDGES, EXPECT_QUESTIONS),
                         "入库后数据的新节点 / 边 / 题数不对")

        for script in ("zh_build.py", "en_build.py", "phy_build.py"):
            log = self._log(base, script + ".run.log")
            hashes_before = {f: sha256(base / "data" / f) for f in DATA_FILES}
            rc = run_script(base, script, log)

            if script == "en_build.py":
                # 英语已编译，守卫应拒绝重跑：非零退出、带拒绝信息、数据文件哈希不变
                self.assertNotEqual(rc, 0, "en_build.py 重跑应被拒绝\n" + tail(log))
                self.assertIn("不能重复编译", read_text(log))
                hashes_after = {f: sha256(base / "data" / f) for f in DATA_FILES}
                self.assertEqual(hashes_after, hashes_before,
                                 "en_build.py 被拒绝后仍改写了 data/")
            else:
                self.assertEqual(rc, 0, "%s 退出码 %s\n%s" % (script, rc, tail(log)))

            after = load_data(base / "data")
            self.assertEqual(
                new_counts(after), (EXPECT_NODES, EXPECT_EDGES, EXPECT_QUESTIONS),
                "%s 之后新节点 / 边 / 题数变化" % script)
            # 只比较本功能范围（新节点 / 触及新节点的边 / 新题）。phy_build 对既有物理题的改写
            # 属于 PHY_REWRITTEN_EXISTING 所列的既有行为，不在此比较。
            diffs = object_diffs(baseline, after)
            self.assertEqual(diffs, [], "%s 之后范围内对象与入库后不一致：\n%s" % (
                script, "\n".join(diffs)))


class BuildPrimaryRegressionTest(IngestionRegressionBase):
    """build_primary.py 入库后应非零退出，且三个数据文件哈希不变（D3）。"""

    def test_build_primary_exits_nonzero_and_leaves_data_untouched(self):
        if not is_ingested():
            self.skipTest("data/ 尚未入库（topics.json 不含 cnm_316）")
        base = make_copy("primary")
        self._announce(base)
        before = {f: sha256(base / "data" / f) for f in DATA_FILES}

        log = self._log(base, "build_primary.py.run.log")
        rc = run_script(base, "build_primary.py", log)
        self.assertNotEqual(rc, 0, "build_primary.py 应因初中计数 602 ≠ 331 非零退出\n" + tail(log))

        after = {f: sha256(base / "data" / f) for f in DATA_FILES}
        for f in DATA_FILES:
            self.assertEqual(after[f], before[f], "build_primary.py 改写了 data/%s" % f)


if __name__ == "__main__":
    unittest.main()
