"""Property 12：写入失败时全部回滚（Requirement 8.15）。

在入库前的世界上，把第 k 次原子替换（os.replace 的包装 ing_build._replace）注入失败：
流水线以退出码 3 结束，目录树中每个文件的字节都与运行前相同（已替换的文件被恢复，草稿文件不被修改）。
k 取 1–4：三个数据文件之外至少还有 sw.js 等附带文件，前四次替换一定会发生。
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


class TestP12Rollback(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 12: 写入失败时全部回滚
    @settings(max_examples=4, deadline=None, database=None)
    @given(k=st.integers(1, 4))
    def test_failure_at_kth_replace_restores_every_byte(self, k):
        base = make_world("p12", pre=True)
        before = tree_snapshot(base)
        real = ing_build._replace
        calls = {"n": 0}

        def failing(src, dst):
            calls["n"] += 1
            if calls["n"] == k:
                raise OSError("注入的写入失败（第 %d 次替换）" % k)
            return real(src, dst)

        ing_build._replace = failing
        try:
            rc = run_main([], base)
        finally:
            ing_build._replace = real
        self.assertEqual(rc, 3)
        self.assertEqual(calls["n"], k)
        self.assertEqual(tree_snapshot(base), before)


if __name__ == "__main__":
    unittest.main()