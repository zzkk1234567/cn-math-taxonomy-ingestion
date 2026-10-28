"""Property 11：有问题或 --dry-run 时磁盘不变（Requirement 1.6、1.7、3.10、8.9）。

(a) 干跑类选项（--dry-run、--partial、--facts）在入库前和入库后两种世界上，都不改动目录树里的任何字节；
(b) 输入不可用（草稿文件缺失）时，无论是否干跑，流水线以退出码 2 结束，目录树不变。
目录树比较包含所有文件（含 __pycache__，本次运行已关闭字节码写入）。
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


class TestP11DiskUnchanged(unittest.TestCase):
    # Feature: draft-nodes-ingestion, Property 11: 有问题或 --dry-run 时磁盘不变
    @settings(max_examples=6, deadline=None, database=None)
    @given(flag=st.sampled_from(["--dry-run", "--partial", "--facts"]), pre=st.booleans())
    def test_dry_modes_never_touch_the_tree(self, flag, pre):
        base = make_world("p11a", pre=pre)
        before = tree_snapshot(base)
        run_main([flag], base)
        self.assertEqual(tree_snapshot(base), before)

    # Feature: draft-nodes-ingestion, Property 11: 有问题或 --dry-run 时磁盘不变
    @settings(max_examples=6, deadline=None, database=None)
    @given(flag=st.sampled_from(["", "--dry-run", "--partial"]), pre=st.booleans())
    def test_missing_draft_is_refused_and_tree_unchanged(self, flag, pre):
        base = make_world("p11b", pre=pre)
        os.remove(os.path.join(base, "exam-validation", "draft_nodes.json"))
        before = tree_snapshot(base)
        argv = [flag] if flag else []
        self.assertEqual(run_main(argv, base), 2)
        self.assertEqual(tree_snapshot(base), before)


if __name__ == "__main__":
    unittest.main()