"""Property 9：整条流水线幂等（Requirement 1.2、8.7）。

入库前的世界（git 提交 ddea0bf（入库前）的 data/ 与 sw.js、build_primary.py）上，连续运行两次正式入库：
两次之后的全部写入文件字节相同，Id_Map（草稿里的 idMap）也相同。
真实世界只有一个，所以输入域是有限的；每个例子都在全新的临时副本里重跑，不写真实工作区。
"""
import contextlib
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from hypothesis import given, settings, strategies as st  # noqa: E402

import ing_build  # noqa: E402
def make_world(label, pre=True):
    """在临时目录里搭一个可写的仓库副本。pre=True 时数据换成 git 提交 ddea0bf（入库前）的版本。"""
    base = tempfile.mkdtemp(prefix="ing_prop_%s_" % label)
    shutil.copytree(os.path.join(ROOT, "scripts"), os.path.join(base, "scripts"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(os.path.join(ROOT, "data"), os.path.join(base, "data"))
    shutil.copytree(os.path.join(ROOT, "docs"), os.path.join(base, "docs"))
    os.makedirs(os.path.join(base, "exam-validation"))
    shutil.copy(os.path.join(ROOT, "exam-validation", "draft_nodes.json"),
                os.path.join(base, "exam-validation", "draft_nodes.json"))
    shutil.copy(os.path.join(ROOT, "sw.js"), os.path.join(base, "sw.js"))
    if pre:
        for rel in ("data/topics.json", "data/dependencies.json", "data/questions.json",
                    "sw.js", "scripts/build_primary.py"):
            with open(os.path.join(base, *rel.split("/")), "wb") as f:
                f.write(git_head_bytes(rel))
        qb = os.path.join(base, "data", "_qbatches", "exam_method.json")
        if os.path.exists(qb):
            os.remove(qb)
    return base


PRE_COMMIT = "ddea0bf"   # 入库前的最后一个提交；不能用 HEAD，入库提交之后 HEAD 已是入库后的数据


def git_head_bytes(rel):
    r = subprocess.run(["git", "-C", ROOT, "show", PRE_COMMIT + ":" + rel], capture_output=True)
    if r.returncode != 0:
        raise unittest.SkipTest("无法从 git HEAD 读取 %s（需要 git 仓库）" % rel)
    return r.stdout


def tree_snapshot(root):
    """目录树：相对路径 -> 字节的 SHA-256（不跳过任何文件）。"""
    out = {}
    for d, _dirs, files in os.walk(root):
        for name in files:
            p = os.path.join(d, name)
            with open(p, "rb") as f:
                out[os.path.relpath(p, root)] = hashlib.sha256(f.read()).hexdigest()
    return out


def run_main(argv, root):
    """调用 ing_build.main，吞掉它的控制台输出。返回退出码。"""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return ing_build.main(list(argv), root=root)


class TestP09Idempotent(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 9: 整条流水线幂等
    @settings(max_examples=3, deadline=None, database=None)
    @given(st.just(0))
    def test_two_full_runs_give_identical_bytes(self, _unused):
        base = make_world("p09", pre=True)
        watched = ["data/topics.json", "data/dependencies.json", "data/questions.json", "sw.js",
                   "scripts/build_primary.py", "exam-validation/draft_nodes.json", "docs/exam-method-nodes.md",
                   "data/_qbatches/exam_method.json"]

        def snap():
            out = {}
            for rel in watched:
                p = os.path.join(base, *rel.split("/"))
                if os.path.exists(p):
                    with open(p, "rb") as f:
                        out[rel] = f.read()
            return out

        rc1 = run_main([], base)
        first = snap()
        rc2 = run_main([], base)
        second = snap()
        self.assertEqual(rc1, 0)
        self.assertEqual(rc2, 0)
        self.assertEqual(sorted(first), sorted(second))
        for rel in first:
            self.assertEqual(second[rel], first[rel], rel)


if __name__ == "__main__":
    unittest.main()
