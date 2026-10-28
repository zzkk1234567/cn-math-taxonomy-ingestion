# -*- coding: utf-8 -*-
"""draft-nodes-ingestion 的第二遍复核（Second_Pass）数据与日志记录命令（design 第 8 节，Requirement 7.6–7.11）。

本文件有两部分：
  1. 数据：ADJUDICATIONS（对每个“独立答案与题库答案不一致”的题写一条裁决）、SOLVERS（解题者元数据）。
     任务 10.3 / 10.4 才会填充它们；现在是空桩。
  2. 命令：record_second_pass(root) —— `python scripts/ing_build.py record-second-pass` 的实现。
     把比较结果（data/_second_pass/mismatches_c.json）和盲解文件（blind_c_NN.json）整理成
     data/second_pass_log.json 的第 F 轮，写回时遵守：
       - 名称以 “F：” 开头的轮次做替换而不是追加（重复运行幂等）；
       - 只追加 passes[] 一项和 method_nodes_checked、method_nodes_adjudicated 两个新顶层键，
         不改动任何已有键（second_pass_mismatch 保持原样，本命令从不改写它）；
       - 字节输出沿用 ing_lib.dump_bytes，同目录临时文件 + os.replace。

ADJUDICATIONS 元素格式：
    {"id": 题 id, "bank": 题库答案, "solver": 独立答案,
     "verdict": "solver_wrong"（解题者算错，题库正确）| "bank_wrong"（题库有误，已修正后重新盲解）,
     "work": 精确重算过程文字（用 Fraction 精确算术）}

退出码：0 记录成功（或日志已是最新）；1 还有未裁决 / 未解决的不一致，或日志里有多个 F 轮（拒绝记录）；
        2 输入不可用（尚无复核数据、文件缺失或格式不对）；3 写入失败（日志保持原样）。

对 design 未明确之处的约定：
  R1  有不一致的题仍出现在 mismatches_c.json 里时，必须有 verdict 为 solver_wrong 的裁决才允许记录；
      verdict 为 bank_wrong 的题应该已经改正题库并重新盲解，所以它不会再出现在比较结果里——
      若还出现，说明题库没改对，拒绝记录（exit 1）。已改正的 bank_wrong 裁决照样写进 method_nodes_adjudicated。
  R2  disagreements 取 ADJUDICATIONS 里不同 id 的个数（含已改正的），不是当前 mismatches_c.json 的条数。
  R3  checked / by_type 取 blind_c_NN.json 里的题（盲解的就是复核范围）；solvers 取 SOLVERS["count"]，None 时取盲解文件块数。
  R4  flagged_doubtful 取 data/_second_pass/notes_c_NN.json（若有）里条目数之和，没有这些文件记 0。
  R5  method_nodes_adjudicated 里每条的键：id、题库答案、独立答案、结论、裁决（与已有 adjudicated_solver_errors 同风格）。
  R6  写入前确认现有日志用 dump_bytes 重新序列化后与原文件逐字节相同，否则拒绝改写（避免产生无关 diff），退出码 2。
"""
import sys

sys.dont_write_bytecode = True

import copy
import json
import os
import re
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import ing_lib as L  # noqa: E402

# ==========================================================================
# 数据（任务 10.x 填充）
# ==========================================================================

ADJUDICATIONS = []   # 见文件头的元素格式

SOLVERS = {
    "prefix": "c",     # second_pass.py --prefix c：blind_c_NN.json / ans_c_NN.json / mismatches_c.json / notes_c_NN.json
    "count": None,     # 解题者个数；None 表示取盲解文件块数（每块一个独立解题者，同 A / B 轮）
    "names": [],       # 任务 10.3 填：每个解题者的简要说明
}

# second_pass.py 的 --only 参数（与 design 第 8 节相同）
ONLY_PATTERN = r"^cnm_3(1[6-9]|2[0-9]|3[01])_"
BATCH_QID_RE = re.compile(r"^cnm_3(1[6-9]|2[0-9]|3[01])_q\d+$")

ROUND_PREFIX = "F："
ROUND_NAME = "F：中考方法型节点题独立复核（second_pass.py --only，只读题干和选项，不读 answer / verify / explanation）"
VERDICTS = ("solver_wrong", "bank_wrong")
VERDICT_TEXT = {"solver_wrong": "解题者出错，题库正确", "bank_wrong": "题库有误，已修正并重新盲解"}

LOG_REL = "data/second_pass_log.json"
SP_DIR_REL = "data/_second_pass"


class ReviewInputError(Exception):
    """输入不可用（退出码 2）。"""


class ReviewRefused(Exception):
    """拒绝记录（退出码 1）：未裁决的不一致、日志里有多个 F 轮等。"""


# ==========================================================================
# 读取输入
# ==========================================================================

def _p(root, rel):
    return os.path.join(root, *rel.split("/"))


def _read_json(path, label):
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        raise ReviewInputError("%s：文件不存在" % label)
    except OSError as e:
        raise ReviewInputError("%s：无法读取（%s）" % (label, e.strerror or e))
    try:
        return raw, json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise ReviewInputError("%s：不是合法的 UTF-8 JSON（%s）" % (label, e))


def _numbered_files(directory, pattern):
    if not os.path.isdir(directory):
        return []
    rx = re.compile(pattern)
    return sorted(n for n in os.listdir(directory) if rx.match(n))


def load_inputs(root, prefix):
    """读盲解文件和比较结果。返回 (blind 条目列表, mismatches 列表, 盲解文件块数, 存疑条数)。"""
    d = _p(root, SP_DIR_REL)
    mism_name = "mismatches_%s.json" % prefix
    mism_path = os.path.join(d, mism_name)
    if not os.path.isfile(mism_path):
        raise ReviewInputError(
            "尚无复核数据：%s/%s 不存在。请先完成 10.2 / 10.3：second_pass.py prepare 导出盲解题，"
            "由独立解题者作答，再运行 second_pass.py compare --prefix %s --only \"%s\"。"
            % (SP_DIR_REL, mism_name, prefix, ONLY_PATTERN))
    _, mism = _read_json(mism_path, "%s/%s" % (SP_DIR_REL, mism_name))
    if not (isinstance(mism, list) and all(isinstance(m, dict) and isinstance(m.get("id"), str) for m in mism)):
        raise ReviewInputError("%s/%s：应是由 {id, …} 字典组成的数组" % (SP_DIR_REL, mism_name))

    blind_files = _numbered_files(d, r"^blind_%s_\d+\.json$" % re.escape(prefix))
    if not blind_files:
        raise ReviewInputError("尚无复核数据：%s 下没有 blind_%s_NN.json（复核范围无从确定）" % (SP_DIR_REL, prefix))
    blind = []
    for name in blind_files:
        _, arr = _read_json(os.path.join(d, name), "%s/%s" % (SP_DIR_REL, name))
        if not (isinstance(arr, list) and all(isinstance(b, dict) and isinstance(b.get("id"), str) for b in arr)):
            raise ReviewInputError("%s/%s：应是由 {id, type, …} 字典组成的数组" % (SP_DIR_REL, name))
        blind += arr
    ids = [b["id"] for b in blind]
    if len(set(ids)) != len(ids):
        raise ReviewInputError("盲解文件里有重复的题 id")
    stray = [m["id"] for m in mism if m["id"] not in set(ids)]
    if stray:
        raise ReviewInputError("%s 里的题不在盲解文件里：%s" % (mism_name, "、".join(stray)))

    doubtful = 0
    for name in _numbered_files(d, r"^notes_%s_\d+\.json$" % re.escape(prefix)):
        _, obj = _read_json(os.path.join(d, name), "%s/%s" % (SP_DIR_REL, name))
        if isinstance(obj, (list, dict)):
            doubtful += len(obj)
    return blind, mism, len(blind_files), doubtful


def load_bank(root):
    """data/questions.json -> {id: 题}；只用来描述复核范围，缺失不报错（返回空字典）。"""
    try:
        _, qs = _read_json(_p(root, "data/questions.json"), "data/questions.json")
    except ReviewInputError:
        return {}
    return {q["id"]: q for q in qs if isinstance(q, dict) and isinstance(q.get("id"), str)} if isinstance(qs, list) else {}


# ==========================================================================
# 裁决校验与第 F 轮的生成
# ==========================================================================

def check_adjudications(adjs):
    """ADJUDICATIONS 的格式检查，返回问题文字列表。"""
    out, seen = [], set()
    for i, a in enumerate(adjs):
        if not isinstance(a, dict):
            out.append("第 %d 条裁决不是字典" % (i + 1))
            continue
        qid = a.get("id")
        if not (isinstance(qid, str) and qid):
            out.append("第 %d 条裁决缺少 id" % (i + 1))
            continue
        if qid in seen:
            out.append("%s 的裁决重复" % qid)
        seen.add(qid)
        if a.get("verdict") not in VERDICTS:
            out.append("%s 的 verdict 应为 %s，实际 %r" % (qid, " / ".join(VERDICTS), a.get("verdict")))
        for k in ("bank", "solver", "work"):
            if not (isinstance(a.get(k), str) and a[k].strip()):
                out.append("%s 的 %s 不能为空" % (qid, k))
    return out


def build_round(blind, adjs, bank, solvers, n_blind_files, doubtful):
    """生成第 F 轮的字典（键序同 design 第 8 节）。"""
    by = Counter(b.get("type") for b in blind)
    by_type = {t: by[t] for t in ("numeric", "choice", "short") if by.get(t)}
    n = len(blind)
    ids = [b["id"] for b in blind]

    known = [bank[i] for i in ids if i in bank]
    if known and len(known) == n:
        no_verify = [q["id"] for q in known if not q.get("verify")]
        adv = [q["id"] for q in known if q.get("difficulty") == "advanced"]
        both = sorted(set(no_verify) & set(adv))
        scope = "没有 verify 自动核验的 numeric/choice/short 题 %d 道 + 全部 advanced %d 道，%s" % (
            len(no_verify), len(adv),
            "两类重叠 %d 道（%s）" % (len(both), "、".join(both)) if both else "两类没有重叠")
    else:
        scope = "没有 verify 自动核验的 numeric/choice/short 题 + 全部 advanced 题（second_pass.py --only 过滤后的范围）"

    new_total = sum(1 for i in bank if BATCH_QID_RE.match(i))
    if new_total >= n > 0:
        note = ("本批其余 %d 道题只有 verify 表达式核验：answer 与 verify 由同一作者分别写出，"
                "属于“按两种写法比对”，不是盲解。" % (new_total - n))
    else:
        note = "本批其余题只有 verify 表达式核验：answer 与 verify 由同一作者分别写出，属于“按两种写法比对”，不是盲解。"

    nsol = solvers.get("count") if isinstance(solvers, dict) else None
    solved_wrong = sum(1 for a in adjs if a["verdict"] == "solver_wrong")
    bank_wrong = sum(1 for a in adjs if a["verdict"] == "bank_wrong")
    adjudication = "不一致的题逐条用精确算术裁决，见 method_nodes_adjudicated"
    if adjs:
        adjudication += "（解题者出错 %d 条，题库有误并已修正 %d 条）" % (solved_wrong, bank_wrong)
    return {
        "name": ROUND_NAME,
        "solvers": nsol if isinstance(nsol, int) else n_blind_files,
        "questions": n,
        "scope": scope,
        "by_type": by_type,
        "disagreements": len({a["id"] for a in adjs}),
        "flagged_doubtful": doubtful,
        "adjudication": adjudication,
        "note": note,
    }


def adjudicated_entries(adjs):
    """method_nodes_adjudicated 的内容。"""
    return [{"id": a["id"], "题库答案": a["bank"], "独立答案": a["solver"],
             "结论": VERDICT_TEXT[a["verdict"]], "裁决": a["work"]} for a in adjs]


def apply_round(log, rnd, checked, adjudicated):
    """返回新日志对象：替换 / 追加第 F 轮，新增或更新两个顶层键，其余原样。不修改入参。"""
    passes = log.get("passes")
    if not isinstance(passes, list):
        raise ReviewInputError("%s：缺少 passes 数组" % LOG_REL)
    f_idx = [i for i, p in enumerate(passes) if isinstance(p, dict) and str(p.get("name", "")).startswith(ROUND_PREFIX)]
    if len(f_idx) > 1:
        raise ReviewRefused("日志里已有 %d 个名称以“%s”开头的轮次（下标 %s），请人工处理后再记录"
                            % (len(f_idx), ROUND_PREFIX, "、".join(map(str, f_idx))))
    new = copy.deepcopy(log)
    if f_idx:
        new["passes"][f_idx[0]] = rnd           # 替换（幂等）
    else:
        new["passes"].append(rnd)
    new["method_nodes_checked"] = checked
    new["method_nodes_adjudicated"] = adjudicated
    return new


def assert_additive(old, new):
    """自检：新日志相对旧日志只增加了第 F 轮和两个 method_nodes_* 键。违反即抛 AssertionError。"""
    own = {"method_nodes_checked", "method_nodes_adjudicated"}
    for k, v in old.items():
        if k == "passes":
            continue
        if k in own:
            continue
        assert k in new and new[k] == v, "已有键 %s 被改动" % k
    old_other = [p for p in old["passes"] if not (isinstance(p, dict) and str(p.get("name", "")).startswith(ROUND_PREFIX))]
    new_other = [p for p in new["passes"] if not (isinstance(p, dict) and str(p.get("name", "")).startswith(ROUND_PREFIX))]
    assert old_other == new_other, "已有轮次被改动"
    assert sum(1 for p in new["passes"] if isinstance(p, dict) and str(p.get("name", "")).startswith(ROUND_PREFIX)) == 1
    assert set(new) - set(old) <= own, "多出了不该有的顶层键"


def _atomic_write(path, data):
    d, b = os.path.split(path)
    tmp = os.path.join(d, ".%s.ing-tmp" % b)
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


# ==========================================================================
# 子命令
# ==========================================================================

def record_second_pass(root, adjudications=None, solvers=None):
    """`ing_build.py record-second-pass`。adjudications / solvers 可注入（测试用），缺省取本模块的 ADJUDICATIONS / SOLVERS。"""
    adjs = list(ADJUDICATIONS if adjudications is None else adjudications)
    solvers = SOLVERS if solvers is None else solvers
    prefix = (solvers or {}).get("prefix", "c")
    try:
        probs = check_adjudications(adjs)
        if probs:
            raise ReviewRefused("裁决记录格式有问题：" + "；".join(probs))
        blind, mism, n_files, doubtful = load_inputs(root, prefix)

        by_id = {a["id"]: a for a in adjs}
        unadjudicated = [m["id"] for m in mism if m["id"] not in by_id]
        if unadjudicated:
            raise ReviewRefused("还有 %d 个不一致的题没有裁决（请在 ing_review.ADJUDICATIONS 里为它们各写一条）：%s"
                                % (len(unadjudicated), "、".join(unadjudicated)))
        unresolved = [m["id"] for m in mism if by_id[m["id"]]["verdict"] == "bank_wrong"]
        if unresolved:
            raise ReviewRefused("这些题裁决为“题库有误”，但比较结果里仍然不一致，说明题库还没改对或没有重新盲解：%s"
                                % "、".join(unresolved))

        log_path = _p(root, LOG_REL)
        raw, log = _read_json(log_path, LOG_REL)
        if not isinstance(log, dict):
            raise ReviewInputError("%s：顶层应为对象" % LOG_REL)
        if L.dump_bytes(log) != raw:
            raise ReviewInputError("%s：用 dump_json 重新序列化后与原文件不是逐字节相同，拒绝改写（避免无关 diff）" % LOG_REL)

        rnd = build_round(blind, adjs, load_bank(root), solvers, n_files, doubtful)
        new = apply_round(log, rnd, len(blind), adjudicated_entries(adjs))
        assert_additive(log, new)
        data = L.dump_bytes(new)
    except ReviewInputError as e:
        print("输入不可用：%s" % e, file=sys.stderr)
        return 2
    except ReviewRefused as e:
        print("拒绝记录：%s" % e, file=sys.stderr)
        return 1

    if log.get("second_pass_mismatch"):
        print("警告：日志的 second_pass_mismatch 非空（本命令不改写它）：%s" % log["second_pass_mismatch"], file=sys.stderr)
    if data == raw:
        print("%s 已是最新（第 F 轮：%d 题，不一致 %d 条），没有写入。" % (LOG_REL, rnd["questions"], rnd["disagreements"]))
        return 0
    try:
        _atomic_write(log_path, data)
    except OSError as e:
        print("写入失败，%s 保持原样：%s" % (LOG_REL, e.strerror or e), file=sys.stderr)
        return 3
    replaced = any(isinstance(p, dict) and str(p.get("name", "")).startswith(ROUND_PREFIX) for p in log["passes"])
    print("已%s %s 的第 F 轮：复核 %d 题，不一致 %d 条（%s），存疑 %d 条。"
          % ("替换" if replaced else "追加", LOG_REL, rnd["questions"], rnd["disagreements"], rnd["adjudication"],
             rnd["flagged_doubtful"]))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    sys.exit(record_second_pass(os.path.dirname(HERE)))
