# -*- coding: utf-8 -*-
"""draft-nodes-ingestion 的纯函数库（由 scripts/ing_build.py 调用）。

约定：
- 本模块不 import ing_nodes / ing_edges / ing_q*，所有数据都以参数传入，因此可以单独测试。
- 除 load_world 读磁盘外，其余函数都不碰磁盘；也不修改入参（未改动的对象与入参共享引用，
  被改动的对象先 deepcopy）。
- 检查类函数（后续部分）返回 Problem 列表而不是抛异常；布局这类"无法继续"的情形抛 Problem。

文件分段（后续任务往后追加，不要改动已有分段的函数签名）：
  第一部分（任务 1.5）：加载序列化、章节、布局、编号、剥离、补丁、先修子图
  第二部分（任务 1.6）：图与课标检查
  第三部分（任务 1.7）：题库规则
  第四部分（任务 1.8）：对象比较、文本替换、渲染、扫描
"""
import sys
sys.dont_write_bytecode = True  # 不在 scripts/ 下留下 __pycache__（Requirement 8.1 的"不污染工作区"约定）

import copy
import json
import os
import re
from collections import defaultdict, namedtuple
from types import SimpleNamespace


# ==========================================================================
# 共用基础：Problem 与 InputError（各部分都用）
# ==========================================================================

class Problem(Exception):
    """一条检查问题：code 是需求编号（如 "R3.6"），where 是节点 id / 题 id / 文件名，message 是说明。

    既可以放进列表返回（检查类函数），也可以 raise（无法继续的布局类函数）。
    """

    def __init__(self, code, where, message):
        Exception.__init__(self, code, where, message)
        self.code = code
        self.where = where
        self.message = message

    def __str__(self):
        return "[%s] %s: %s" % (self.code, self.where, self.message)

    def __repr__(self):
        return "Problem(%r, %r, %r)" % (self.code, self.where, self.message)

    def __eq__(self, other):
        return isinstance(other, Problem) and (self.code, self.where, self.message) == (other.code, other.where, other.message)

    def __hash__(self):
        return hash((self.code, self.where, self.message))


class InputError(Exception):
    """输入文件不可用（缺失 / 不可读 / 非法 JSON）。message 里含出问题的文件名，.paths 是文件路径列表。"""

    def __init__(self, message, paths=()):
        Exception.__init__(self, message)
        self.message = message
        self.paths = list(paths)


# ==========================================================================
# ========================== 第一部分（任务 1.5）开始 ==========================
# 加载序列化、章节、布局、编号、剥离、补丁、先修子图
# ==========================================================================

# ---- 常量 -----------------------------------------------------------------

DATA_FILES = {
    "topics": "data/topics.json",
    "dependencies": "data/dependencies.json",
    "questions": "data/questions.json",
}

FIRST_NEW_ID = 316                # 新节点从 cnm_316 起编号（Requirement 1.1）
NEW_NODE_COUNT = 16               # cnm_316 – cnm_331
OWN_IDS = frozenset("cnm_%03d" % n for n in range(FIRST_NEW_ID, FIRST_NEW_ID + NEW_NODE_COUNT))

JUNIOR_RE = re.compile(r"^cnm_\d{3}$")   # 初中数学知识点 id（小学 cnm_pNNN、高中 cnm_hNNN 不匹配）

# 与 diagnose/engine.js parseChapter 的初中分支正则逐字符相同：
#   /^(\S+) (第\S+章) (\S+?)(?: (\S+))?$/
CHAPTER_RE = re.compile(r"^(\S+) (第\S+章) (\S+?)(?: (\S+))?$")

Raw = namedtuple("Raw", ["path", "bytes", "obj"])


def new_id(n):
    """cnm_316 这种三位编号。"""
    return "cnm_%03d" % n


# ---- 加载与序列化 -----------------------------------------------------------

def load_world(root):
    """读 data/topics.json、dependencies.json、questions.json。

    返回 {"topics": Raw, "dependencies": Raw, "questions": Raw}，Raw = (path, 原始字节, 解析结果)。
    任一文件缺失、不可读、不是合法 UTF-8 / JSON、顶层不是数组时，一次性收集全部问题，
    抛 InputError（message 里逐个写出文件名；Requirement 13.5）。
    """
    world, errors, paths = {}, [], []
    for name, rel in DATA_FILES.items():
        path = os.path.join(root, *rel.split("/"))
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except OSError as e:
            errors.append("%s：无法读取（%s）" % (rel, e.strerror or e))
            paths.append(path)
            continue
        try:
            obj = json.loads(raw.decode("utf-8"))
        except UnicodeDecodeError as e:
            errors.append("%s：不是合法的 UTF-8（%s）" % (rel, e))
            paths.append(path)
            continue
        except ValueError as e:
            errors.append("%s：不是合法的 JSON（%s）" % (rel, e))
            paths.append(path)
            continue
        if not isinstance(obj, list):
            errors.append("%s：顶层应为数组" % rel)
            paths.append(path)
            continue
        world[name] = Raw(path, raw, obj)
    if errors:
        raise InputError("数据文件不可用：" + "；".join(errors), paths)
    return world


def dump_json(obj):
    """与项目现有生成脚本和数据文件的格式逐字节一致：indent=2、不转义中文、结尾换行。"""
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def dump_bytes(obj):
    """dump_json 的 UTF-8 字节形式（写盘时用字节，避免 Windows 文本模式把 \\n 变成 \\r\\n）。"""
    return dump_json(obj).encode("utf-8")


# ---- 章节 -------------------------------------------------------------------

def parse_chapter(s):
    """初中章节串 "八下 第二十一章 四边形 综合" -> ("八下", "第二十一章", "四边形", "综合")。

    节部分缺省为 ""。无法解析（含非字符串）返回 None。与 engine.js 一样整串匹配。
    """
    if not isinstance(s, str):
        return None
    m = CHAPTER_RE.fullmatch(s)
    if not m:
        return None
    return (m.group(1), m.group(2), m.group(3), m.group(4) or "")


def chapter_key(s):
    """(册, 章号, 章名)。章节串无法解析时抛 Problem("R3.4", …)。"""
    parts = parse_chapter(s)
    if parts is None:
        raise Problem("R3.4", s, "章节串无法按“册 第N章 章名 [节]”解析")
    return parts[:3]


# ---- 布局与 id 分配 ----------------------------------------------------------

def plan_layout(base_topics, nodes, moved=()):
    """把新节点放进 topics 数组，返回新的数组（不修改入参，元素对象与入参共享）。

    base_topics  已剥离的基线数组：不含本脚本的节点，也不含被迁移的节点（如 cnm_192）。
    nodes        新节点列表（按数据模块里的顺序），每个都带 "chapter"。
    moved        被迁移的已有节点，必须已是迁移后的字段（chapter 为目标章）。

    规则（design 3.1）：每个节点插到“同册同章（章键 = 册、章号、章名）最后一个已有初中数学知识点”之后；
    同一章内先放 nodes（保持传入顺序），再放 moved（迁移节点排在该章新增节点最后）。
    只有 cnm_NNN（三位数）的初中数学知识点参与“章末”判断。
    章键在基线里不存在时抛 Problem("R3.6", …)，message 里列出全部缺失的章；
    新节点章节串无法解析时抛 Problem("R3.4", …)。
    """
    last = {}  # 章键 -> 基线中该章最后出现的下标
    for i, t in enumerate(base_topics):
        if JUNIOR_RE.match(t["id"]):
            parts = parse_chapter(t.get("chapter"))
            if parts is not None:
                last[parts[:3]] = i

    groups = defaultdict(list)
    missing = []   # [(章键, 节点标识)]
    for n in list(nodes) + list(moved):
        label = n.get("draft_id") or n.get("id") or "?"
        parts = parse_chapter(n.get("chapter"))
        if parts is None:
            raise Problem("R3.4", label, "章节串无法按“册 第N章 章名 [节]”解析：%r" % (n.get("chapter"),))
        key = parts[:3]
        if key not in last:
            missing.append((key, label))
        groups[key].append(n)
    if missing:
        raise Problem("R3.6", ", ".join(l for _, l in missing),
                      "所属章在现有 topics.json 中不存在（不允许新增章号）：" + "；".join(
                          "%s %s %s（%s）" % (k + (l,)) for k, l in missing))

    at = {}   # 下标 -> 要插在它后面的节点
    for key, items in groups.items():
        at[last[key]] = items
    out = []
    for i, t in enumerate(base_topics):
        out.append(t)
        if i in at:
            out.extend(at[i])
    return out


def assign_ids(layout, first=FIRST_NEW_ID):
    """按节点在数组中的出现顺序给带 draft_id 的节点编号：first, first+1, …

    返回 Id_Map {draft_id: "cnm_NNN"}。已有 id 的节点（如被迁移的 cnm_192）没有 draft_id，被跳过。
    draft_id 重复时抛 Problem("R1.8", …)。
    """
    id_map, n = {}, first
    for t in layout:
        if "draft_id" not in t:
            continue
        d = t["draft_id"]
        if d in id_map:
            raise Problem("R1.8", d, "draft_id 重复")
        id_map[d] = new_id(n)
        n += 1
    return id_map


# ---- 补丁 -------------------------------------------------------------------

def make_standards(pairs, note=None):
    """课标映射 -> topics.json 里的形式，键序 id、confidence、note（同 cnm_314）。

    pairs 的元素可以是 (id, confidence) / (id, confidence, note) 元组，或已是 dict（原样复制）。
    note 非空时写进没有自带 note 的条目；为空则不写 note。
    """
    out = []
    for p in pairs:
        if isinstance(p, dict):
            out.append(copy.deepcopy(p))
            continue
        sid, conf = p[0], p[1]
        item = {"id": sid, "confidence": conf}
        n = p[2] if len(p) > 2 and p[2] else note
        if n:
            item["note"] = n
        out.append(item)
    return out


def _part(patch, which):
    """patch 可以是 PATCHES[tid]（含 "pre" / "post"）或直接是字段字典。"""
    if which in patch and isinstance(patch[which], dict):
        return patch[which]
    return patch


def apply_patch(topic, patch):
    """返回打了补丁的新 topic（不改入参）。patch 为 post 字段字典（或含 "post" 的 PATCHES 项）。

    "standards" 里的 (id, confidence) 元组会用 "std_note" 转成 topics.json 的条目形式；
    "std_note" 本身不写入 topic；其余字段原样覆盖，已有键的位置不变。
    """
    post = _part(patch, "post")
    out = copy.deepcopy(topic)
    for k, v in post.items():
        if k == "std_note":
            continue
        if k == "standards":
            out[k] = make_standards(v, post.get("std_note"))
        else:
            out[k] = copy.deepcopy(v)
    return out


def revert_patch(topic, pre):
    """把补丁涉及的字段还原为补丁前的值（PRE_STATE），返回新 topic，其余字段不动。"""
    pre = _part(pre, "pre")
    out = copy.deepcopy(topic)
    for k, v in pre.items():
        if k == "standards":
            out[k] = make_standards(v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def pre_state_from_patches(patches):
    """PATCHES -> {topic_id: 补丁前字段字典}（strip_own 的 pre_state 参数）。"""
    return {tid: p["pre"] for tid, p in patches.items()}


def moved_ids_from_patches(patches):
    """PATCHES 中带 "move_to_chapter" 的节点 id 列表（strip_own 的 moved_ids 参数）。"""
    return [tid for tid, p in patches.items() if "move_to_chapter" in p]


# ---- 剥离 -------------------------------------------------------------------

def strip_own(data, pre_state, moved_ids=(), own_ids=None):
    """从内存数据里剥离“本脚本写入过的内容”，得到与是否入过库无关的基线（Requirement 8.6）。

    data       {"topics": [...], "dependencies": [...], "questions": [...]}（解析后的列表）。
    pre_state  {topic_id: 补丁前字段字典}，如 {"cnm_192": {...}, "cnm_130": {...}}。
    moved_ids  需要暂时从数组里取出的节点（cnm_192）。
    own_ids    本脚本的节点 id 集合，默认 cnm_316 – cnm_331。

    做的事：
      1. 删除 own_ids 里的 topic、以其为任一端点的边、topicId 属于它们的题；
      2. 把 pre_state 里的节点字段还原为补丁前的值；
      3. 把 moved_ids 的节点从数组中取出（放进 moved，位置信息不保留）。
    返回 SimpleNamespace：
      topics_full   删除并还原后的数组，moved 节点仍在原位置（用于逐对象比较）
      topics        在 topics_full 基础上取出 moved 节点（plan_layout 的 base_topics）
      moved         被取出的节点（已是补丁前字段），按数组顺序
      dependencies  剥离后的边（保持原顺序）
      questions     剥离后的题（保持原顺序）
      removed       {"topics": n, "dependencies": n, "questions": n}
      reverted      补丁字段确实发生变化而被还原的节点 id 列表
    对从未入库的数据：topics_full / dependencies / questions 与入参逐元素相等，removed 全 0，reverted 为空。
    pre_state 或 moved_ids 指向不存在的节点时抛 Problem("R8.6", …)。不修改入参。
    """
    own = OWN_IDS if own_ids is None else frozenset(own_ids)
    moved_set = set(moved_ids)

    present = {t["id"] for t in data["topics"]}
    absent = sorted((set(pre_state) | moved_set) - present)
    if absent:
        raise Problem("R8.6", ", ".join(absent), "补丁 / 迁移的目标节点不在 topics.json 中")

    topics_full, removed_topics, reverted = [], 0, []
    for t in data["topics"]:
        if t["id"] in own:
            removed_topics += 1
            continue
        if t["id"] in pre_state:
            r = revert_patch(t, pre_state[t["id"]])
            if r != t:
                reverted.append(t["id"])
            t = r
        topics_full.append(t)

    deps, removed_deps = [], 0
    for e in data["dependencies"]:
        if e["topicId"] in own or e["prerequisiteId"] in own:
            removed_deps += 1
            continue
        deps.append(e)

    qs, removed_qs = [], 0
    for q in data["questions"]:
        if q["topicId"] in own:
            removed_qs += 1
            continue
        qs.append(q)

    moved = [t for t in topics_full if t["id"] in moved_set]
    topics = [t for t in topics_full if t["id"] not in moved_set]
    return SimpleNamespace(
        topics_full=topics_full, topics=topics, moved=moved,
        dependencies=deps, questions=qs,
        removed={"topics": removed_topics, "dependencies": removed_deps, "questions": removed_qs},
        reverted=reverted,
    )


# ---- 先修子图 ----------------------------------------------------------------

def prereq_map(edges, strengths=None):
    """边列表 -> {topicId: [prerequisiteId, …]}（保持边的顺序、去重）。

    strengths 给定时（如 {"hard"}）只收这些强度；默认全部（与 engine.js 的祖先集合一致，hard + soft）。
    """
    out = defaultdict(list)
    seen = set()
    for e in edges:
        if strengths is not None and e.get("strength") not in strengths:
            continue
        k = (e["topicId"], e["prerequisiteId"])
        if k in seen:
            continue
        seen.add(k)
        out[e["topicId"]].append(e["prerequisiteId"])
    return out


def ancestors(prereqs, tid):
    """tid 递归可达的全部先修（去重、不含 tid 自身）。prereqs 为 {id: 先修 id 可迭代}，缺键视为无先修。"""
    seen, stack = set(), list(prereqs.get(tid, ()))
    while stack:
        x = stack.pop()
        if x in seen:
            continue
        seen.add(x)
        stack.extend(prereqs.get(x, ()))
    seen.discard(tid)
    return seen


def subgraph_size(prereqs, tid):
    """先修子图节点数：递归可达的先修去重后的个数，不含自身（Requirement 9.8）。"""
    return len(ancestors(prereqs, tid))


# ==========================================================================
# ========================== 第一部分（任务 1.5）结束 ==========================
# 后续任务在此线下方追加：第二部分（1.6）、第三部分（1.7）、第四部分（1.8）
# ==========================================================================

# ==========================================================================
# ========================== 第二部分（任务 1.6）开始 ==========================
# 图与课标检查。约定：
#   - 所有 check_* 返回 [Problem, …]（空列表表示通过），不抛异常；
#   - 一次报完全部问题，不遇到第一个就返回；
#   - validate.py 惰性 import（见 _validate）：import ing_lib 本身不 import validate；
#   - Problem.code 用需求编号：R2.2 / R2.6 / R3.8 / R4.4 / R4.5 / R4.6 / R4.8 / R4.10 / R5.1 / R5.8。
# ==========================================================================

CJK_RE = re.compile(r"[\u4e00-\u9fff]")

EXPECTED_EDGE_COUNTS = (47, 39, 8)   # (总数, hard, soft)，Requirement 4.1 / 4.10
VALID_STRENGTHS = ("hard", "soft")
MAX_STANDARDS = 3                    # 与 validate.MAX_STANDARDS_PER_TOPIC 一致（Requirement 5.1）


def _validate():
    """惰性 import scripts/validate.py（模块顶层只有常量和函数定义，但会改 sys.path 并 import check_figures，
    所以不在 ing_lib 顶层 import）。"""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import validate
    return validate


def _position_map(topics):
    """topics 数组 -> {id: 下标}。重复 id 取第一次出现的位置。"""
    pos = {}
    for i, t in enumerate(topics):
        pos.setdefault(t.get("id"), i)
    return pos


def _by_id(topics):
    out = {}
    for t in topics:
        out.setdefault(t.get("id"), t)
    return out


def _describe(t, pos=None):
    """节点的简短描述：id(grade=…, semester=…[, 位置 …])。"""
    s = "%s(grade=%r, semester=%r" % (t.get("id"), t.get("grade"), t.get("semester"))
    if pos is not None:
        s += ", 位置 %d" % pos
    return s + ")"


def _rank(vmod, t):
    """册次序号，委托 validate.volume_rank（grade 不是整数时返回 None）。bool 不算整数。"""
    if isinstance(t.get("grade"), bool):
        return None
    return vmod.volume_rank(t)


# ---- 边：位置与册次 -----------------------------------------------------------

def check_edges(topics, edges):
    """逐条检查 edges：先修在 topics 数组中的位置必须在本点之前（R3.8），
    先修册次（validate.volume_rank）不得晚于本点（R2.2）。

    topics  候选 topics 数组（位置检查用其下标）。
    edges   要检查的边（通常是 47 条新边，已换成正式 id）。
    端点不在 topics 里的边这里跳过（悬空由 check_edge_structure 报告）。
    一次报完全部违规；每条违规带先修 id、本点 id、两端 grade 与 semester（位置违规还带两端数组位置）。
    """
    vmod = _validate()
    pos = _position_map(topics)
    byid = _by_id(topics)
    out = []
    for e in edges:
        a, b = e.get("topicId"), e.get("prerequisiteId")   # a 本点，b 先修
        if a not in byid or b not in byid:
            continue
        ta, tb = byid[a], byid[b]
        where = "%s ← %s" % (a, b)
        if pos[b] >= pos[a]:
            out.append(Problem("R3.8", where,
                               "先修的数组位置不在本点之前：先修 %s，本点 %s"
                               % (_describe(tb, pos[b]), _describe(ta, pos[a]))))
        ra, rb = _rank(vmod, ta), _rank(vmod, tb)
        if ra is None or rb is None:
            out.append(Problem("R2.2", where,
                               "无法计算册次（grade 不是整数）：先修 %s，本点 %s" % (_describe(tb), _describe(ta))))
        elif rb > ra:
            out.append(Problem("R2.2", where,
                               "先修册次晚于本点：先修 %s（册次序号 %d），本点 %s（册次序号 %d）"
                               % (_describe(tb), rb, _describe(ta), ra)))
    return out


def check_nodes(topics, edges, node_ids, expected_volumes=None):
    """检查新节点自身（Requirement 2.5、2.6，代码 R2.6）。

    topics            候选 topics 数组。
    edges             合并后的全部边（含已有边与新边）；先修取 edges 中以该节点为 topicId 的边。
    node_ids          要检查的节点 id（16 个新节点，通常再加 cnm_192）。
    expected_volumes  可选 {id: (grade, semester)}，用于核对固定册次（如 draft_192c 对应节点必须 (9, "下")，Requirement 2.3）。
    规则：grade ∈ {7,8,9}（整数）、semester ∈ {上,下}、册次序号 ≥ 每个先修的册次序号。
    节点不在 topics 里报一条 R2.6。一次报完全部问题。
    """
    vmod = _validate()
    byid = _by_id(topics)
    pre = defaultdict(list)
    for e in edges:
        pre[e.get("topicId")].append(e.get("prerequisiteId"))
    out = []
    for nid in node_ids:
        t = byid.get(nid)
        if t is None:
            out.append(Problem("R2.6", nid, "节点不在 topics 中，无法检查册次"))
            continue
        g, s = t.get("grade"), t.get("semester")
        ok = True
        if isinstance(g, bool) or g not in (7, 8, 9) or not isinstance(g, int):
            out.append(Problem("R2.6", nid, "grade 必须是 7、8、9 之一：grade=%r, semester=%r" % (g, s)))
            ok = False
        if s not in ("上", "下"):
            out.append(Problem("R2.6", nid, "semester 必须是“上”或“下”：grade=%r, semester=%r" % (g, s)))
            ok = False
        if expected_volumes and nid in expected_volumes and (g, s) != tuple(expected_volumes[nid]):
            out.append(Problem("R2.6", nid, "册次应为 grade=%r, semester=%r，实际 grade=%r, semester=%r"
                               % (expected_volumes[nid][0], expected_volumes[nid][1], g, s)))
        if not ok:
            continue
        r = _rank(vmod, t)
        for p in pre.get(nid, ()):
            tp = byid.get(p)
            if tp is None:
                continue   # 悬空由 check_edge_structure 报告
            rp = _rank(vmod, tp)
            if rp is None:
                out.append(Problem("R2.6", nid, "先修 %s 的 grade 不是整数，无法比较册次" % _describe(tp)))
            elif rp > r:
                out.append(Problem("R2.6", nid, "节点册次低于先修：节点 %s（册次序号 %d），先修 %s（册次序号 %d）"
                                   % (_describe(t), r, _describe(tp), rp)))
    return out


# ---- 边：结构 ----------------------------------------------------------------

def check_edge_structure(topics, base_edges, new_edges, new_node_ids,
                         expected_counts=EXPECTED_EDGE_COUNTS, min_reason_cjk=0):
    """新边的结构检查，一次报完：

    - 数量（R4.10）：expected_counts=(总数, hard, soft)，默认 (47, 39, 8)；传 None 跳过。strength 非法的边不计入 hard/soft。
    - reason 去除首尾空白后为空（R4.10）；min_reason_cjk > 0 时汉字数不足也报 R4.10（正式入库传 9，design D9）。
    - strength 不是 hard / soft（R4.8）。
    - 悬空：topicId 或 prerequisiteId 不在 topics 中（R4.5），列出缺失的 id。
    - 重复：(topicId, prerequisiteId) 与基线边重复，或与另一条新边重复（R4.6）。
    - 新节点无先修：new_node_ids 中的节点在 base_edges + new_edges 里没有以其为 topicId 的边（R4.8）。
    环检测见 check_cycle；位置 / 册次见 check_edges。
    """
    ids = {t.get("id") for t in topics}
    out = []

    if expected_counts is not None:
        n_all, n_hard, n_soft = expected_counts
        hard = sum(1 for e in new_edges if e.get("strength") == "hard")
        soft = sum(1 for e in new_edges if e.get("strength") == "soft")
        if len(new_edges) != n_all:
            out.append(Problem("R4.10", "新边", "新增边数应为 %d，实际 %d" % (n_all, len(new_edges))))
        if hard != n_hard:
            out.append(Problem("R4.10", "新边", "hard 边数应为 %d，实际 %d" % (n_hard, hard)))
        if soft != n_soft:
            out.append(Problem("R4.10", "新边", "soft 边数应为 %d，实际 %d" % (n_soft, soft)))

    seen = {(e.get("topicId"), e.get("prerequisiteId")) for e in base_edges}
    for e in new_edges:
        a, b = e.get("topicId"), e.get("prerequisiteId")
        where = "%s ← %s" % (a, b)

        missing = [x for x in (a, b) if x not in ids]
        if missing:
            out.append(Problem("R4.5", where, "端点不存在于 topics：%s" % "、".join(repr(x) for x in missing)))

        st = e.get("strength")
        if st not in VALID_STRENGTHS:
            out.append(Problem("R4.8", where, "strength 必须是 hard 或 soft：%r" % (st,)))

        reason = e.get("reason")
        r = reason.strip() if isinstance(reason, str) else ""
        if not r:
            out.append(Problem("R4.10", where, "reason 为空"))
        elif min_reason_cjk and len(CJK_RE.findall(r)) < min_reason_cjk:
            out.append(Problem("R4.10", where, "reason 汉字不足 %d 个：%r" % (min_reason_cjk, r)))

        key = (a, b)
        if key in seen:
            out.append(Problem("R4.6", where, "重复的先修边 (%s, %s)" % key))
        seen.add(key)

    has_pre = {e.get("topicId") for e in list(base_edges) + list(new_edges)}
    for nid in new_node_ids:
        if nid not in has_pre:
            out.append(Problem("R4.8", nid, "新节点没有任何先修边"))
    return out


# ---- 环 ----------------------------------------------------------------------

def format_cycle(cycle, topics=None):
    """[A, B, …, A] -> "A(名称) → B(名称) → … → A(名称)"。名称从 topics 取，缺名称只写 id。"""
    names = {}
    for t in topics or ():
        if t.get("name"):
            names.setdefault(t.get("id"), t["name"])
    return " → ".join("%s(%s)" % (c, names[c]) if c in names else str(c) for c in cycle)


def check_cycle(topics, edges):
    """依赖图（edges 全部强度，同 validate.check_graph）无环（R4.4）。有环时返回 1 条 Problem，
    message 为 "节点A(名称) → 节点B(名称) → … → 节点A(名称)"；自环（a→a）也会被识别。
    端点不在 topics 里的边忽略（悬空由 check_edge_structure 报告）。直接调 validate.find_cycle。
    """
    vmod = _validate()
    ids = []
    seen = set()
    for t in topics:
        i = t.get("id")
        if i not in seen:
            seen.add(i)
            ids.append(i)
    prereqs = defaultdict(list)
    for e in edges:
        a, b = e.get("topicId"), e.get("prerequisiteId")
        if a in seen and b in seen:
            prereqs[a].append(b)
    cyc = vmod.find_cycle(ids, prereqs)
    if not cyc:
        return []
    return [Problem("R4.4", cyc[0], "依赖图存在环：" + format_cycle(cyc, topics))]


# ---- 冗余 hard 边 ---------------------------------------------------------------

def _hard_adj(edges):
    adj = defaultdict(set)
    for e in edges:
        if e.get("strength") == "hard":
            adj[e["topicId"]].add(e["prerequisiteId"])
    return adj


def _has_alt_path(adj, u, v):
    """是否存在 u ⇝ v、且由 ≥ 2 条 hard 边组成的路径（第一步不能直接走到 v）。"""
    seen, stack = set(), [x for x in adj.get(u, ()) if x != v]
    while stack:
        x = stack.pop()
        if x == v:
            return True
        if x in seen:
            continue
        seen.add(x)
        stack.extend(adj.get(x, ()))
    return False


def redundancy_report(base_edges, new_edges):
    """冗余 hard 边报告（design 5.3，Requirement 4.7）。返回 (A, B)：

    A  基线里的 hard 边：加入新边后存在 ≥2 条 hard 边组成的替代路径，而加入前不存在（因新边而变冗余）。保持基线顺序。
    B  新边（hard）自身：加入后存在这样的替代路径（出生即冗余，仅供参考）。保持新边顺序。
    返回的是边对象本身（不复制）。
    """
    before = _hard_adj(base_edges)
    after = _hard_adj(list(base_edges) + list(new_edges))
    new_keys = {(e["topicId"], e["prerequisiteId"]) for e in new_edges}
    a_list = []
    for e in base_edges:
        if e.get("strength") != "hard":
            continue
        u, v = e["topicId"], e["prerequisiteId"]
        if (u, v) in new_keys:
            continue   # 与新边重复的情形由 check_edge_structure 报 R4.6，这里不重复计入
        if _has_alt_path(after, u, v) and not _has_alt_path(before, u, v):
            a_list.append(e)
    b_list = [e for e in new_edges
              if e.get("strength") == "hard" and _has_alt_path(after, e["topicId"], e["prerequisiteId"])]
    return a_list, b_list


# ---- 课标 --------------------------------------------------------------------

def std_items_from_file(obj):
    """cn-curriculum-standards.json 的解析结果 -> {id: item}（其 "items" 为数组）。已是 {id: item} 的字典原样返回。"""
    if isinstance(obj, dict) and isinstance(obj.get("items"), list):
        return {it["id"]: it for it in obj["items"] if isinstance(it, dict) and "id" in it}
    return obj


_STD_WHERE_RE = re.compile(r"^(\S+?)\(")


def check_standards(topics, std_items, only_ids=None, min_count=1):
    """课标映射检查（R5.1、R5.8）。

    先调 validate.check_topic_standards（覆盖：id 存在、confidence 合法、条数 ≤ 3、同点内 id 不重复、note 非空），
    再加本脚本的检查：standards 至少 min_count 条（默认 1，R5.1）；条数 > 3 另给一条 R5.1 说明。
    topics     候选 topics 数组。
    std_items  {id: item}（validate.check_standards_file 的返回值或 std_items_from_file 的结果）；None 表示课标文件缺失。
    only_ids   只检查这些 id（16 个新节点 + cnm_192 + cnm_130）；None 检查全部。
    validate 报出的错误字符串原样放进 message，where 取字符串开头的知识点 id。
    不改动 validate 模块的 errors 列表（调用前后内容相同）。
    """
    vmod = _validate()
    sel = None if only_ids is None else set(only_ids)
    ids = {}
    for t in topics:
        if sel is None or t.get("id") in sel:
            ids.setdefault(t.get("id"), t)
    out = []
    if sel is not None:
        for missing in sorted(sel - set(ids)):
            out.append(Problem("R5.8", missing, "节点不在 topics 中，无法检查课标映射"))

    if isinstance(std_items, dict) and isinstance(std_items.get("items"), list):
        std_items = std_items_from_file(std_items)

    saved = list(vmod.errors)
    try:
        del vmod.errors[:]
        vmod.check_topic_standards(ids, std_items)
        found = list(vmod.errors)
    finally:
        vmod.errors[:] = saved
    for msg in found:
        m = _STD_WHERE_RE.match(msg)
        out.append(Problem("R5.8", m.group(1) if m else "standards", msg))

    for tid, t in ids.items():
        sts = t.get("standards")
        if isinstance(sts, list):
            if len(sts) < min_count:
                out.append(Problem("R5.1", tid, "standards 至少需要 %d 条，实际 %d 条" % (min_count, len(sts))))
            elif len(sts) > MAX_STANDARDS:
                out.append(Problem("R5.1", tid, "standards 最多 %d 条，实际 %d 条" % (MAX_STANDARDS, len(sts))))
        elif "standards" not in t or sts is None:
            out.append(Problem("R5.1", tid, "缺少 standards 字段（至少需要 %d 条）" % min_count))
        # standards 不是数组的情形 validate 已报 R5.8
    return out


# ==========================================================================
# ========================== 第二部分（任务 1.6）结束 ==========================
# ==========================================================================

# ==========================================================================
# ========================== 第三部分（任务 1.7）开始 ==========================
# 题库规则：batch_rules（design 7.7 的 B1–B14）及其构件。约定：
#   - 所有检查返回 [Problem, …]，不抛异常；一次报完全部问题；
#   - Problem.code 是需求编号字符串（"R6.1" … "R6.14"、"R7.1"、"R7.4"、"R7.5"），message 以规则号开头（如 "B10 …"），
#     where 是题 id 或知识点 id（批次级问题用 "批次"）；
#   - 字段 / id / choice 结构检查委托 validate.question_errors（惰性 import；调用前后保存 / 还原 validate.errors，
#     与 check_standards 同一做法），它的错误字符串按内容映射成需求编号，见 _qerr_problem；
#   - verify 一律走 verify_questions 的受限 ast 白名单求值（safe_eval）和 compare_numeric / compare_choice，不自己 eval；
#   - 编码 R6.14（“写入过程中任一题违反准则 1–13 即终止”）由调用方（ing_build）在 Problem 列表非空时执行，这里不重复产生。
#
# 对 design 未明确之处的约定（实现时做的决定）：
#   C1  B4 “q1 不是单个数” 时，q1 可以是 choice / 多值 numeric / 带 accept 的 short；另外也接受“单值 numeric 且带非空 accept”
#       （design 7.2 的 cnm_321：answer 14、accept ["超过 14 GB"]），这是对 R6.4 三种形式的有意放宽。
#   C2  “单个数” = 去掉末尾单位（° 度 cm m GB 元 秒 …）和外层括号后，能被 validate.parse_numeric_answer 解析为 1 个数。
#       所以 "21.5 m" 算单个数，"超过 14 GB"、"(3,3)"、"80° 或 20°"、"2π" 不算。
#   C3  shown 不是题目字段（字段白名单里没有它）：数据模块里的 q["shown"] 先用 extract_shown 抽走，再以 {题 id: [(表达式, 文字)]}
#       传给 batch_rules。“几何 numeric 题”默认指其知识点 domain 为“图形与几何”；也可用 geometry_ids 显式指定。
#       几何 numeric 题必须有至少 1 条 shown；每条 shown 都要满足：表达式经受限求值与 answer 一致（numeric 用 compare_numeric，
#       choice 用 compare_choice）、文字非空且含数字、文字是 explanation 的子串。
#   C4  norm_prompt / digit_skeleton 完全照 design 7.6 的写法（NFKC 之后 re.sub(r"[\W_]+", "") / 数字换 "#"）。
#   C5  verify 全由数字字面量构成的列表 / 元组（如 [3, 3]）也按“单个数字字面量”拒绝：整个表达式没有任何计算。
#   C6  本批题型只允许 numeric / choice / short（R6.7：其余题型只用 short），出现 self 报 R6.7。
#   C7  batch_rules 的 topics_by_id 约定为“本批新节点”的 {id: topic}；若传入的字典里还有别的节点，用 node_ids 指定本批节点。
# ==========================================================================

import ast
import unicodedata

# ---- 常量 -----------------------------------------------------------------

BATCH_NODE_COUNT = 16          # 本批节点数（design 7.1）
BATCH_PER_NODE = 4             # 每节点题数（R6.1）
BATCH_TOTAL = 64               # 本批题数（R6.1）
BATCH_MAX_ADVANCED = 16        # advanced 上限（R6.6）
BATCH_MIN_NUMERIC_CHOICE = 58  # numeric + choice 下限（R6.7）
BATCH_TYPES = ("numeric", "choice", "short")

# R6.9：题目只允许这些字段（比 validate.Q_FIELDS 更严：没有 percent）
QUESTION_ALLOWED_FIELDS = frozenset({
    "id", "topicId", "difficulty", "type", "prompt", "answer", "explanation",
    "choices", "figure", "hideChoiceText", "accept", "verify", "unordered", "fixed_from_source",
})

# R6.10：题干自含。design 7.5 的禁用语 + 引用其他题的写法；非 q1 题另有“不得以此开头”的列表（hs_sel_build.BAD_START）。
FORBIDDEN_PROMPT_RE = re.compile(
    r"上题|前一题|第\s*[0-9０-９一二三四五六七八九十百]+\s*题|本知识点|课标|是否要求|同上|该题|如图|见图|上图|下图|图中")
FORBIDDEN_PROMPT_START = ("同一", "上题", "该函数", "这个函数", "同上")

# R6.11：figure 整串里不得出现的子串（小写比较）；xmlns 只允许双引号形式（explore/app.js figureEl 只认这一种）
FIGURE_BAD_SUBSTRINGS = ("href", "src", "url(", "<image", "<script", "foreignobject")
FIGURE_XMLNS = 'xmlns="http://www.w3.org/2000/svg"'


def _vq():
    """惰性 import scripts/verify_questions.py（它在 import 时会 import validate，并改 sys.path）。"""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import verify_questions
    return verify_questions


def _nonempty_str(v):
    return isinstance(v, str) and v.strip() != ""


def _qid(q, default="?"):
    return q.get("id") if isinstance(q, dict) and _nonempty_str(q.get("id")) else default


# ---- 规范化 -------------------------------------------------------------------

def norm_prompt(s):
    """规范化题干（design 7.6）：NFKC 之后去掉全部空白与标点（含下划线）。非字符串当空串。"""
    if not isinstance(s, str):
        return ""
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s))


def digit_skeleton(s):
    """题干骨架（design 7.6）：NFKC 之后把每个数字（整数或小数）换成同一占位符 "#"。非字符串当空串。"""
    if not isinstance(s, str):
        return ""
    return re.sub(r"\d+(?:\.\d+)?", "#", unicodedata.normalize("NFKC", s))


# ---- 答案“同一结果”判定（R6.2 / R6.4）------------------------------------------------

# 数值后面可以紧跟的单位（NFKC 之后的写法：cm² -> cm2）。只有紧跟数字、且后面是 逗号 / 结尾 / 右括号 时才去掉。
_UNITS = ("平方厘米", "平方米", "厘米", "米", "cm2", "m2", "cm", "mm", "km", "dm", "kg", "GB", "MB", "m", "g",
          "°", "度", "元", "秒", "s")
_UNIT_RE = re.compile(r"(?<=\d)(?:%s)(?=,|$|\))" % "|".join(
    re.escape(u) for u in sorted(_UNITS, key=len, reverse=True)))


def _compact(s):
    """NFKC，去全部空白。"""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s))


def numeric_form(s):
    """答案文字 -> 数值元组（Fraction），无法解析为数则返回 None。

    规则（与 verify_questions / validate.parse_numeric_answer 的数值规则一致，再放宽书写差异）：
    NFKC（全角逗号 -> 半角）、去空白、“或 / 或者 / 和 / 、 / ;” 当逗号、数字后的单位去掉、
    整串被一对括号包住时去括号，然后交给 validate.parse_numeric_answer（整数、小数、分数 a/b、负数，逗号分隔多值）。
    """
    if not isinstance(s, str):
        return None
    t = _compact(s).replace("−", "-").replace("–", "-")
    t = re.sub(r"或者|或|和|、|;", ",", t)
    t = _UNIT_RE.sub("", t)
    if t.startswith("(") and t.endswith(")") and t.count("(") == 1 and t.count(")") == 1:
        t = t[1:-1]
    vals = _validate().parse_numeric_answer(t)
    return tuple(vals) if vals else None


def answers_match(a, b, unordered=False):
    """两个答案文字是否表示同一结果：规范化文字相同，或两边都能解析成数值元组且（unordered 时忽略顺序）相等。"""
    if not isinstance(a, str) or not isinstance(b, str):
        return False
    if _compact(a) == _compact(b):
        return True
    na, nb = numeric_form(a), numeric_form(b)
    if na is None or nb is None or len(na) != len(nb):
        return False
    return sorted(na) == sorted(nb) if unordered else na == nb


def is_single_number(dq_answer):
    """diagnostic_question.answer 是否“单个数”（约定 C2）。"""
    nf = numeric_form(dq_answer)
    return nf is not None and len(nf) == 1


def correct_choice_text(q):
    """choice 题正确选项的文字；结构不合法时返回 None。"""
    ch = q.get("choices")
    if not isinstance(ch, list):
        return None
    for c in ch:
        if isinstance(c, dict) and c.get("key") == q.get("answer") and isinstance(c.get("text"), str):
            return c["text"]
    return None


def same_result(question, dq_answer):
    """q1 与 diagnostic_question.answer 是否表示同一结果（R6.2）。

    numeric / short：dq_answer 规范化后等于 answer 或 accept 中的某一项（含全角逗号分隔的多值、有无单位、“或”连接；
                     unordered 为 true 或 dq_answer 用“或 / 和 / 、”连接时，多值不计顺序）。
    choice：dq_answer 等于正确选项的文字（去空白、NFKC 后相同，或同为同一组数）。
    其他题型、结构不合法、dq_answer 为空：False。
    """
    if not isinstance(question, dict) or not _nonempty_str(dq_answer):
        return False
    typ = question.get("type")
    if typ == "choice":
        right = correct_choice_text(question)
        return right is not None and answers_match(dq_answer, right, False)
    if typ in ("numeric", "short"):
        unordered = question.get("unordered") is True or re.search(r"或|和|、", dq_answer) is not None
        cands = [question.get("answer")]
        acc = question.get("accept")
        if isinstance(acc, list):
            cands.extend(acc)
        return any(answers_match(dq_answer, c, unordered) for c in cands)
    return False


# ---- validate.question_errors 的接入 -----------------------------------------------

def _qerr_problem(msg):
    """validate.question_errors 的错误字符串 -> Problem（按内容归到需求编号）。where 取字符串开头的题 id。"""
    where = msg.split(" ", 1)[0] if msg else "?"
    if "的图" in msg or "hideChoiceText" in msg:
        code = "R6.11"
    elif "fixed_from_source" in msg:
        code = "R6.3"
    elif "verify 必须" in msg:
        code = "R7.1"
    elif "id 重复" in msg or "id 格式" in msg or "id 前缀" in msg or "topicId" in msg or "缺少 id" in msg:
        code = "R6.1"
    elif "choice 题" in msg or "选项" in msg or "answer(" in msg:
        code = "R6.8"
    else:   # 未知字段、字段缺失 / 为空、difficulty / type 取值、accept / unordered / percent、numeric answer 不可解析
        code = "R6.9"
    return Problem(code, where, "validate.question_errors：" + msg)


def validate_question_problems(questions, topics_by_id):
    """调 validate.question_errors（require_coverage=False：批次内不要求每点 ≥3 题），转成 Problem 列表。

    question_errors 自己不写 validate.errors，这里仍与 check_standards 一样在调用前后保存 / 还原它，防止以后被改成写全局。
    """
    vmod = _validate()
    saved = list(vmod.errors)
    try:
        del vmod.errors[:]
        errs, _stats = vmod.question_errors(list(questions), topics_by_id, require_coverage=False)
    finally:
        vmod.errors[:] = saved
    return [_qerr_problem(m) for m in errs]


# ---- 禁用语（R6.10）-----------------------------------------------------------------

def check_prompt_phrases(q):
    """B10：题干自含。返回 [Problem]。q1 以外的题另查“不得以 同一 / 上题 / 该函数 / 这个函数 / 同上 开头”。"""
    out = []
    qid = _qid(q)
    prompt = q.get("prompt")
    if not isinstance(prompt, str):
        return out   # 字段缺失由 validate 报告
    hits = []
    for m in FORBIDDEN_PROMPT_RE.finditer(prompt):
        if m.group(0) not in hits:
            hits.append(m.group(0))
    if hits:
        out.append(Problem("R6.10", qid, "B10 题干含禁用语（题干必须自包含）：" + "、".join(hits)))
    if not str(qid).endswith("_q1"):
        head = prompt.strip()
        for w in FORBIDDEN_PROMPT_START:
            if head.startswith(w):
                out.append(Problem("R6.10", qid, "B10 非 q1 题的题干不得以“%s”开头" % w))
                break
    return out


# ---- figure（R6.11）------------------------------------------------------------------

def figure_extra_problems(svg):
    """figure 字符串在 check_figures.figure_problems 之外的要求，返回说明列表（空 = 通过）。

    必须以 <svg 开头；含 viewBox 与 currentColor；整串（小写比较）不含 href / src / url( / <image / <script / foreignObject；
    xmlns 只能是双引号形式 xmlns="http://www.w3.org/2000/svg"；去掉它之后不得再出现 http:// 或 https://。
    非字符串或全空白不在这里报（validate 已报“图是空的”）。
    """
    if not isinstance(svg, str) or not svg.strip():
        return []
    out = []
    if not svg.lstrip().startswith("<svg"):
        out.append("figure 必须以 <svg 开头")
    if "viewBox" not in svg:
        out.append("figure 缺少 viewBox")
    if "currentColor" not in svg:
        out.append("figure 的描边或填充必须使用 currentColor")
    low = svg.lower()
    for bad in FIGURE_BAD_SUBSTRINGS:
        if bad in low:
            out.append("figure 含有不允许的 %r" % bad)
    if "xmlns" in svg and FIGURE_XMLNS not in svg:
        out.append('figure 的 xmlns 必须是双引号形式 %s' % FIGURE_XMLNS)
    if re.search(r"https?://", svg.replace(FIGURE_XMLNS, ""), re.I):
        out.append("figure 含 http(s):// 地址（只允许 xmlns 那一处）")
    return out


def check_question_figures(q):
    """B11：题干 figure 与每个选项的 figure 的额外要求。返回 [Problem]，where 为题 id（选项加“ 选项 X”）。"""
    out = []
    qid = _qid(q)
    if "figure" in q:
        for m in figure_extra_problems(q.get("figure")):
            out.append(Problem("R6.11", qid, "B11 " + m))
    ch = q.get("choices")
    if isinstance(ch, list):
        for c in ch:
            if isinstance(c, dict) and "figure" in c:
                for m in figure_extra_problems(c.get("figure")):
                    out.append(Problem("R6.11", "%s 选项 %s" % (qid, c.get("key")), "B11 " + m))
    return out


# ---- verify 规范（R7.1 / R7.5）----------------------------------------------------------

def _unwrap_unary(node):
    while isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        node = node.operand
    return node


def _is_number_const(node):
    return isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool)


def verify_literal_kind(expr):
    """verify 表达式的“字面量”类别（用 ast，不求值）：

      "number"   整个表达式是单个数字字面量（含一元负号），如 `25`、`-3`；
      "string"   整个表达式是单个字符串常量，如 `"不含任何元素的集合"`；
      "numbers"  整个表达式是只含数字字面量的列表 / 元组（如 `[3, 3]`），没有任何计算（约定 C5）；
      None       不是字面量（有运算、调用、名字等）。
    语法错误返回 None（由求值步骤报告）。
    """
    if not isinstance(expr, str):
        return None
    try:
        tree = ast.parse(expr.strip(), mode="eval")
    except (SyntaxError, ValueError):
        return None
    body = _unwrap_unary(tree.body)
    if _is_number_const(body):
        return "number"
    if isinstance(body, ast.Constant) and isinstance(body.value, str):
        return "string"
    if isinstance(body, (ast.List, ast.Tuple)) and body.elts and \
            all(_is_number_const(_unwrap_unary(e)) for e in body.elts):
        return "numbers"
    return None


def verify_references_answer(expr):
    """verify 表达式里是否出现名字 answer（用 ast，不求值）。语法错误返回 False。"""
    if not isinstance(expr, str):
        return False
    try:
        tree = ast.parse(expr.strip(), mode="eval")
    except (SyntaxError, ValueError):
        return False
    return any(isinstance(n, ast.Name) and n.id == "answer" for n in ast.walk(tree))


def _choice_well_formed(q):
    """compare_choice 需要的最小结构：choices 是 {key, text} 字典列表，answer 是其中一个 key。"""
    ch = q.get("choices")
    return (isinstance(ch, list) and ch
            and all(isinstance(c, dict) and "key" in c and isinstance(c.get("text"), str) for c in ch)
            and q.get("answer") in [c["key"] for c in ch])


def compare_with_answer(q, res):
    """用 verify_questions.compare_numeric / compare_choice 比较求值结果与 answer。返回 (是否一致, 说明)。

    结构不合法的题（numeric 答案解析不了、choice 结构有误）返回 (None, 原因)，表示“无法比较”，由 B8 / B9 报告结构问题。
    """
    vq = _vq()
    typ = q.get("type")
    if typ == "numeric":
        if _validate().parse_numeric_answer(q.get("answer")) is None:
            return None, "numeric 题 answer 无法解析"
        return vq.compare_numeric(q, res)
    if typ == "choice":
        if not _choice_well_formed(q):
            return None, "choice 题结构不合法，无法比较"
        return vq.compare_choice(q, res)
    return None, "只有 numeric / choice 题可以比较"


def check_verify(q):
    """B13：verify 规范与答案比较。返回 [Problem]。没有 verify 字段的题返回 []。

    R7.5：verify 不能是单个数字字面量 / 单个字符串常量 / 纯数字字面量列表，不能引用名字 answer；
    R7.1：verify 必须能在受限求值（verify_questions.safe_eval）中无错求值，并通过 compare_numeric / compare_choice 与 answer 一致；
          只有 numeric / choice 题可以带 verify。
    """
    if "verify" not in q:
        return []
    qid = _qid(q)
    expr = q.get("verify")
    if not _nonempty_str(expr):
        return []   # “verify 必须是非空字符串”由 validate 报告（R7.1）
    out = []
    typ = q.get("type")
    if typ not in ("numeric", "choice"):
        return [Problem("R7.1", qid, "B13 只有 numeric / choice 题可以带 verify（当前 type=%r）" % (typ,))]
    try:
        ast.parse(expr.strip(), mode="eval")
    except (SyntaxError, ValueError) as ex:
        return [Problem("R7.1", qid, "B13 verify 不是合法表达式：%s: %s" % (type(ex).__name__, ex))]
    if verify_references_answer(expr):
        out.append(Problem("R7.5", qid, "B13 verify 不得引用 answer：%s" % expr))
    kind = verify_literal_kind(expr)
    if kind:
        what = {"number": "单个数字字面量", "string": "单个字符串常量", "numbers": "纯数字字面量列表（没有任何计算）"}[kind]
        out.append(Problem("R7.5", qid, "B13 verify 是%s：%s（应由题干里的数值算出结果）" % (what, expr)))
    if out:
        return out   # 违规的 verify 不再求值比较
    vq = _vq()
    try:
        res = vq.safe_eval(expr)
    except Exception as ex:  # noqa: BLE001 —— 受限求值的任何失败都归为“无法求值”
        return [Problem("R7.1", qid, "B13 verify 无法在受限求值中求值：%s: %s（%s）" % (type(ex).__name__, ex, expr))]
    ok, detail = compare_with_answer(q, res)
    if ok is False:
        out.append(Problem("R7.1", qid, "B13 verify 结果与 answer 不一致：%s（verify=%s，结果=%r，answer=%r）"
                           % (detail, expr, res, q.get("answer"))))
    return out


# ---- shown 算式（R7.4）------------------------------------------------------------------

def extract_shown(questions):
    """把数据模块题目里的 "shown" 抽出来（shown 不是题目字段，不能写进 questions.json）。

    questions 的元素必须已有 "id"。返回 (去掉 shown 的新题目列表, {题 id: [(表达式, 文字), …]})；不修改入参。
    """
    clean, shown = [], {}
    for q in questions:
        if isinstance(q, dict) and "shown" in q:
            q2 = {k: v for k, v in q.items() if k != "shown"}
            shown[q.get("id")] = [tuple(x) if isinstance(x, (list, tuple)) else x for x in (q.get("shown") or [])]
            clean.append(q2)
        else:
            clean.append(q)
    return clean, shown


def check_shown(q, items, required=False):
    """B14：explanation 里代入题干数值的算式，其计算结果必须等于 answer。

    items  该题的 shown：[(表达式, 文字), …]，None 当空。
    required  为 True（几何 numeric 题）时，至少要有 1 条。
    每条要求：表达式是字符串、经受限求值与 answer 一致（numeric 用 compare_numeric，choice 用 compare_choice，
    short 用 str(结果) == answer）、文字非空且含数字、文字是 explanation 的子串。返回 [Problem]（R7.4）。
    """
    qid = _qid(q)
    items = list(items or [])
    out = []
    if required and not items:
        out.append(Problem("R7.4", qid, "B14 几何 numeric 题缺少 shown（explanation 中代入题干数值的算式）"))
    expl = q.get("explanation") if isinstance(q.get("explanation"), str) else ""
    vq = _vq()
    for i, it in enumerate(items):
        tag = "shown[%d]" % i
        if not (isinstance(it, (list, tuple)) and len(it) == 2 and _nonempty_str(it[0]) and _nonempty_str(it[1])):
            out.append(Problem("R7.4", qid, "B14 %s 必须是 (表达式, 文字) 两个非空字符串" % tag))
            continue
        expr, text = it
        if not re.search(r"\d", text):
            out.append(Problem("R7.4", qid, "B14 %s 的文字不含数字（应是代入了题干数值的算式）：%r" % (tag, text)))
        if text not in expl:
            out.append(Problem("R7.4", qid, "B14 %s 的文字不是 explanation 的子串：%r" % (tag, text)))
        try:
            res = vq.safe_eval(expr)
        except Exception as ex:  # noqa: BLE001
            out.append(Problem("R7.4", qid, "B14 %s 的表达式无法在受限求值中求值：%s: %s（%s）"
                               % (tag, type(ex).__name__, ex, expr)))
            continue
        typ = q.get("type")
        if typ in ("numeric", "choice"):
            ok, detail = compare_with_answer(q, res)
        else:
            ok, detail = (str(res).strip() == str(q.get("answer")).strip()), "结果 %r ≠ answer" % (res,)
        if ok is False:
            out.append(Problem("R7.4", qid, "B14 %s 的算式结果与 answer 不一致：%s（表达式=%s，结果=%r，answer=%r）"
                               % (tag, detail, expr, res, q.get("answer"))))
    return out


# ---- 单题级规则（B7 题型、B8–B14，加 validate.question_errors）--------------------------------

def question_rules(questions, topics_by_id, existing_math_questions=(), shown=None, geometry_ids=None):
    """单题级规则，不含批次计数（B1 计数、B5、B6、B7 总量）和 q1 对应（B2–B4）。返回 [Problem]。

    questions                本批题目（已有 id、topicId；不含 shown 字段）。
    topics_by_id             {节点 id: topic}，validate.question_errors 用它核对 topicId，B14 用它判断 domain。
    existing_math_questions  已有数学题（B12 去重用）；topicId 不以 cnm_ 开头的、id 与本批题相同的会被忽略。
    shown                    {题 id: [(表达式, 文字), …]}，见 check_shown。
    geometry_ids             显式指定“几何题”的 id 集合；None 时按知识点 domain == “图形与几何”判断（约定 C3）。
    """
    shown = shown or {}
    out = []
    questions = [q for q in questions]
    batch_ids = {q.get("id") for q in questions if isinstance(q, dict)}

    # --- validate.question_errors：id、topicId、字段、choice 结构、figure 基本检查 ---
    own_fig_ids = set()
    own_fig = []
    for q in questions:
        if isinstance(q, dict):
            ps = check_question_figures(q)
            if ps:
                own_fig_ids.add(_qid(q))
            own_fig.extend(ps)
    for p in validate_question_problems(questions, topics_by_id):
        if p.code == "R6.11" and p.where in own_fig_ids:
            continue   # 同一题自己的 B11 已经报了，不重复
        out.append(p)
    out.extend(own_fig)

    # --- B12 去重的参照集 ---
    existing = {}
    for eq in existing_math_questions:
        if not isinstance(eq, dict) or eq.get("id") in batch_ids:
            continue
        if not str(eq.get("topicId", "")).startswith("cnm_"):
            continue
        n = norm_prompt(eq.get("prompt"))
        if n:
            existing.setdefault(n, eq.get("id"))
    seen_norm = {}

    vfields = _validate().Q_FIELDS
    for q in questions:
        if not isinstance(q, dict):
            continue
        qid = _qid(q)

        # B7（题型）：本批只允许 numeric / choice / short
        if q.get("type") not in BATCH_TYPES and _nonempty_str(q.get("type")) and q.get("type") in _validate().Q_TYPES:
            out.append(Problem("R6.7", qid, "B7 本批题型只允许 numeric / choice / short，当前 type=%r" % q.get("type")))

        # B9：字段白名单（validate 已报 Q_FIELDS 之外的未知字段；这里补 percent 这类 validate 允许、本批不允许的）
        extra = sorted(k for k in q if k not in QUESTION_ALLOWED_FIELDS and k in vfields)
        if extra:
            out.append(Problem("R6.9", qid, "B9 含本批不允许的字段：" + "、".join(extra)))

        # B8 补充：选项文字去掉全部空白后互不相同（validate 只去首尾空白）
        ch = q.get("choices")
        if q.get("type") == "choice" and isinstance(ch, list) \
                and all(isinstance(c, dict) and isinstance(c.get("text"), str) for c in ch):
            stripped = [c["text"].strip() for c in ch]
            nospace = [re.sub(r"\s+", "", c["text"]) for c in ch]
            if len(set(stripped)) == len(stripped) and len(set(nospace)) != len(nospace):
                out.append(Problem("R6.8", qid, "B8 选项文字去掉空白后有重复：" + " | ".join(nospace)))

        # B10：题干自含
        out.extend(check_prompt_phrases(q))

        # B12：规范化题干与已有数学题 / 本批其他题不同
        n = norm_prompt(q.get("prompt"))
        if n:
            if n in existing:
                out.append(Problem("R6.13", qid, "B12 规范化题干与已有数学题 %s 相同" % existing[n]))
            elif n in seen_norm:
                out.append(Problem("R6.13", qid, "B12 规范化题干与本批题 %s 相同" % seen_norm[n]))
            seen_norm.setdefault(n, qid)

        # B13：verify
        out.extend(check_verify(q))

        # B14：shown
        t = topics_by_id.get(q.get("topicId")) if isinstance(q.get("topicId"), str) else None
        if geometry_ids is not None:
            geo = q.get("id") in geometry_ids
        else:
            geo = bool(t) and t.get("domain") == "图形与几何"
        out.extend(check_shown(q, shown.get(q.get("id")), required=(geo and q.get("type") == "numeric")))

    # B12：同一节点内把数字换成同一占位符后不得相同
    by_topic = defaultdict(list)
    for q in questions:
        if isinstance(q, dict) and isinstance(q.get("topicId"), str) and isinstance(q.get("prompt"), str):
            by_topic[q["topicId"]].append(q)
    for tid, qs in by_topic.items():
        groups = defaultdict(list)
        for q in qs:
            groups[digit_skeleton(q["prompt"])].append(_qid(q))
        for skel, ids in groups.items():
            if len(ids) > 1:
                out.append(Problem("R6.13", tid, "B12 节点内 %s 的题干只有数字不同（数字替换成同一占位符后相同）"
                                   % "、".join(ids)))
    return out


# ---- 批次规则 ---------------------------------------------------------------------------

def batch_rules(questions, topics_by_id, existing_math_questions=(), shown=None, geometry_ids=None, node_ids=None,
                node_count=BATCH_NODE_COUNT, per_node=BATCH_PER_NODE, total_questions=BATCH_TOTAL,
                max_advanced=BATCH_MAX_ADVANCED, min_numeric_choice=BATCH_MIN_NUMERIC_CHOICE):
    """题库批次规则 B1–B14（design 7.7），返回 [Problem]（空 = 通过）。一次报完全部问题。

    questions                本批全部题目（每题已有 id、topicId；没有 shown 字段，shown 用参数传，见 extract_shown）。
    topics_by_id             {节点 id: topic}：本批新节点（约定 C7）。每个 topic 需要 diagnostic_question {question, answer}，
                             B14 用到 domain。
    existing_math_questions  已有数学题（B12）。
    node_ids                 本批节点 id 列表，默认 topics_by_id 的全部键（按字典顺序）。
    node_count / per_node / total_questions / max_advanced / min_numeric_choice
                             批次总量常量，默认 16 节点 / 每节点 4 题 / 64 题 / advanced ≤ 16 / numeric+choice ≥ 58；
                             小数据测试时按需覆盖，传 None 则跳过对应检查。
    规则与需求编号：B1→R6.1，B2→R6.2，B3→R6.3，B4→R6.4，B5→R6.5，B6→R6.6，B7→R6.7，B8→R6.8，B9→R6.9，B10→R6.10，
                   B11→R6.11，B12→R6.13，B13→R7.1 / R7.5，B14→R7.4。
    """
    questions = list(questions)
    nodes = list(node_ids) if node_ids is not None else list(topics_by_id)
    out = []

    by_node = defaultdict(list)
    stray = []
    for q in questions:
        tid = q.get("topicId") if isinstance(q, dict) else None
        if tid in nodes:
            by_node[tid].append(q)
        else:
            stray.append(q)

    # ---- B1：节点数、每节点恰 4 题且 id 为 _q1.._q4、总数、不属于本批节点的题 ----
    if node_count is not None and len(nodes) != node_count:
        out.append(Problem("R6.1", "批次", "B1 本批节点数应为 %d，实际 %d" % (node_count, len(nodes))))
    if total_questions is not None and len(questions) != total_questions:
        out.append(Problem("R6.1", "批次", "B1 本批题数应为 %d，实际 %d" % (total_questions, len(questions))))
    for q in stray:
        out.append(Problem("R6.1", _qid(q), "B1 题的 topicId(%r) 不属于本批节点" % (q.get("topicId") if isinstance(q, dict) else None)))
    for tid in nodes:
        qs = by_node.get(tid, [])
        want = ["%s_q%d" % (tid, i) for i in range(1, per_node + 1)]
        got = [q.get("id") for q in qs]
        if len(qs) != per_node:
            out.append(Problem("R6.1", tid, "B1 每个节点应恰有 %d 题，实际 %d 题" % (per_node, len(qs))))
        missing = [w for w in want if w not in got]
        unexpected = [g for g in got if g not in want]
        if missing:
            out.append(Problem("R6.1", tid, "B1 缺少题 id：" + "、".join(missing)))
        if unexpected:
            out.append(Problem("R6.1", tid, "B1 题 id 应为 %s_q1 至 _q%d，出现了：%s" % (tid, per_node, "、".join(map(str, unexpected)))))

    # ---- B2 / B3 / B4：q1 与 diagnostic_question ----
    for tid in nodes:
        t = topics_by_id.get(tid)
        q1 = next((q for q in by_node.get(tid, []) if q.get("id") == tid + "_q1"), None)
        if q1 is None:
            continue   # 缺 q1 已在 B1 报告
        dq = (t or {}).get("diagnostic_question")
        if not (isinstance(dq, dict) and _nonempty_str(dq.get("question")) and _nonempty_str(dq.get("answer"))):
            out.append(Problem("R6.2", tid, "B2 节点缺少 diagnostic_question（question / answer），无法核对 %s" % q1["id"]))
            continue
        question, dq_answer = dq["question"], dq["answer"]
        prompt = q1.get("prompt") if isinstance(q1.get("prompt"), str) else ""
        if not prompt.startswith(question):
            out.append(Problem("R6.2", q1["id"], "B2 q1 的 prompt 必须以该节点 diagnostic_question.question 原文开头"))
        else:
            appended = prompt[len(question):].strip()
            if appended and not _nonempty_str(q1.get("fixed_from_source")):
                out.append(Problem("R6.3", q1["id"], "B3 题干在原题之后追加了说明（%r），但 fixed_from_source 为空" % appended))
        if not same_result(q1, dq_answer):
            out.append(Problem("R6.2", q1["id"], "B2 q1 的 answer / accept 与 diagnostic_question.answer(%r) 不是同一结果（answer=%r，accept=%r）"
                               % (dq_answer, q1.get("answer"), q1.get("accept"))))
        if not is_single_number(dq_answer):
            typ = q1.get("type")
            acc_ok = isinstance(q1.get("accept"), list) and any(_nonempty_str(a) for a in q1["accept"])
            multi = typ == "numeric" and len(_validate().parse_numeric_answer(q1.get("answer")) or []) >= 2
            ok = typ == "choice" or multi or (typ == "short" and acc_ok) or (typ == "numeric" and acc_ok)
            if not ok:
                out.append(Problem("R6.4", q1["id"],
                                   "B4 diagnostic_question.answer(%r) 不是单个数，q1 应写成 choice、多值 numeric、带 accept 的 short"
                                   "（或带 accept 的 numeric），当前 type=%r、answer=%r、accept=%r"
                                   % (dq_answer, typ, q1.get("answer"), q1.get("accept"))))

    # ---- B5：每节点含 basic 与 standard，且除 q1 外至少还有一道 basic ----
    for tid in nodes:
        qs = by_node.get(tid, [])
        if not qs:
            continue
        ds = {q.get("difficulty") for q in qs}
        for need in ("basic", "standard"):
            if need not in ds:
                out.append(Problem("R6.5", tid, "B5 难度需含 %s" % need))
        if not any(q.get("difficulty") == "basic" for q in qs if q.get("id") != tid + "_q1"):
            out.append(Problem("R6.5", tid, "B5 除 q1 之外至少还要有一道 basic"))

    # ---- B6：advanced 总数；B7：numeric + choice 总数 ----
    n_adv = sum(1 for q in questions if isinstance(q, dict) and q.get("difficulty") == "advanced")
    if max_advanced is not None and n_adv > max_advanced:
        out.append(Problem("R6.6", "批次", "B6 advanced 共 %d 道，超过上限 %d" % (n_adv, max_advanced)))
    n_auto = sum(1 for q in questions if isinstance(q, dict) and q.get("type") in ("numeric", "choice"))
    if min_numeric_choice is not None and n_auto < min_numeric_choice:
        out.append(Problem("R6.7", "批次", "B7 numeric + choice 共 %d 道，少于 %d 道" % (n_auto, min_numeric_choice)))

    # ---- B7（题型）、B8–B14、validate.question_errors ----
    out.extend(question_rules(questions, topics_by_id, existing_math_questions, shown=shown, geometry_ids=geometry_ids))
    return out


# ==========================================================================
# ========================== 第三部分（任务 1.7）结束 ==========================
# ==========================================================================

# ==========================================================================
# ========================== 第四部分（任务 1.8）开始 ==========================
# 对象比较、文本替换、渲染、扫描。约定：
#   - 全是纯函数：不碰磁盘、不修改入参；
#   - diff_worlds / scan_world_draft 返回 Problem 列表（不抛异常）；
#     文本替换函数签名统一为 fn(text, ...) -> new_text：输入不满足预期时抛 Problem；
#     已经是目标状态时原样返回（幂等，返回值与入参逐字符相等）；
#   - 渲染函数返回 Markdown 字符串（不带结尾换行），可直接交给 replace_auto_block 写进
#     `<!-- ing:auto:begin NAME -->…<!-- ing:auto:end NAME -->` 之间；
#   - 文本替换按“行”做：text.split("\n") 再原样用 "\n" 拼回，行尾的 "\r" 原样保留，因此除目标行外逐字节相同。
#
# 需求编号在 diff_worlds 里的分工（design 未逐项规定，这里的约定，见 Problem.code）：
#   R13.1  白名单之外的修改（含白名单对象改了不允许的字段）
#   R13.2  数量 / 总数 / 键集合不符、白名单应改未改、重复键
#   R13.3  条目被删除、非预期新增
#   R13.4  cnm_192、cnm_130 已有的题被删除 / 修改（优先于 R13.1 / R13.3）
#   R8.8   已有对象的顺序（已有边是候选边序列的前缀、已有 topic 相对顺序不变、小学 topic 位置不变）
# 对 design 未明确之处的约定（本部分实现时做的决定）：
#   D-a  diff_worlds 的 base 必须是 strip_own 之后的“topics_full”（被迁移的 cnm_192 仍在原位置），
#        可用 strip_as_world(stripped) 构造；cand 是候选世界。两边都可以是 {"topics","dependencies"|"edges","questions"}
#        的字典，值是列表或 Raw。
#   D-b  白名单里的修改必须真的发生（cnm_192 与 cnm_130 都要变），否则报 R13.2；变化的字段只要是允许字段的子集即可
#        （cnm_192 的 semester 前后都是“下”，所以不要求每个允许字段都变）。
#   D-c  对象“相等”按 JSON 序列化（sort_keys）比较，键序不同不算差异，1 与 1.0 与 true 算差异。
#   D-d  replace_draft_meta 对已有的 idMap 行做更新（design 9.3“重复运行时更新”），不是拒绝。
#   D-e  同一 Id_Map 的 idMap 行写成单行 json.dumps(id_map, ensure_ascii=False)（默认分隔符 ", " 与 ": "）。
# ==========================================================================

import bisect

# ---- 对象比较 ---------------------------------------------------------------------------

# 修改白名单（Requirement 13.1）：id -> 允许变化的字段
ALLOWED_MODIFIED = {
    "cnm_192": frozenset({"grade", "semester", "chapter", "standards"}),
    "cnm_130": frozenset({"standards"}),
}
# 入库后的总数（Requirement 13.2）
FINAL_TOTALS = {"topics": 2238, "dependencies": 3500, "questions": 9099}

DIFF_KINDS = ("topics", "dependencies", "questions")
_KIND_LABEL = {"topics": "topic", "dependencies": "edge", "questions": "question"}
_MAX_LISTED = 20   # 单类问题最多逐条列出的条数（其余并入一条汇总）


def make_allowed(n_topics=16, n_edges=47, n_questions=64,
                 added_topic_ids=None, added_edge_keys=None, added_question_ids=None,
                 modified=None, may_move=None, totals=None):
    """diff_worlds 的白名单。默认即真实入库的口径：新增 16 / 47 / 64，修改 cnm_192 与 cnm_130，cnm_192 允许后移。

    n_topics / n_edges / n_questions   新增条数（None 不检查数量）。
    added_*                            可选的精确键集合：topic / question 为 id，edge 为 (topicId, prerequisiteId)。
                                       给定时新增的键必须恰好等于它。
    modified                           {id: 允许变化的字段集合}；None 用 ALLOWED_MODIFIED，{} 表示不允许任何修改。
    may_move                           允许在数组里改变位置的 topic id；None 为 ("cnm_192",)。
    totals                             可选 {"topics": n, "dependencies": n, "questions": n}，候选的总数（如 FINAL_TOTALS）。
    """
    mod = ALLOWED_MODIFIED if modified is None else modified
    return SimpleNamespace(
        added_counts={"topics": n_topics, "dependencies": n_edges, "questions": n_questions},
        added_ids={
            "topics": None if added_topic_ids is None else set(added_topic_ids),
            "dependencies": None if added_edge_keys is None else {tuple(k) for k in added_edge_keys},
            "questions": None if added_question_ids is None else set(added_question_ids),
        },
        modified={k: frozenset(v) for k, v in mod.items()},
        may_move=frozenset(("cnm_192",) if may_move is None else may_move),
        totals=None if totals is None else dict(totals),
    )


def strip_as_world(stripped):
    """strip_own 的返回值 -> diff_worlds 的 base：{"topics": topics_full, "dependencies", "questions"}。"""
    return {"topics": stripped.topics_full, "dependencies": stripped.dependencies, "questions": stripped.questions}


def _world_lists(w):
    out = {}
    for kind in DIFF_KINDS:
        names = (kind, "edges") if kind == "dependencies" else (kind,)
        for n in names:
            if n in w:
                v = w[n]
                out[kind] = list(v.obj if isinstance(v, Raw) else v)
                break
        else:
            raise Problem("R13.2", "/".join(names), "世界数据缺少该部分，无法比较")
    return out


def _same(a, b):
    """逐值相等（D-c）：JSON 序列化后相同。无法序列化时退回 ==。"""
    if a is b:
        return True
    try:
        return json.dumps(a, sort_keys=True, ensure_ascii=False) == json.dumps(b, sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        return a == b


def _changed_fields(a, b):
    """两个对象之间值不同的字段名（缺失也算不同），保持 a 的键序，再接 b 独有的键。"""
    if not (isinstance(a, dict) and isinstance(b, dict)):
        return ["（整体）"]
    keys = list(a) + [k for k in b if k not in a]
    return [k for k in keys if k not in a or k not in b or not _same(a[k], b[k])]


def _diff_key(kind, item):
    if kind == "dependencies":
        return (item.get("topicId"), item.get("prerequisiteId"))
    return item.get("id")


def _diff_where(kind, key):
    return "%s ← %s" % key if kind == "dependencies" else str(key)


def _index(kind, items):
    idx, dups = {}, []
    for it in items:
        k = _diff_key(kind, it)
        if k in idx:
            dups.append(k)
        else:
            idx[k] = it
    return idx, dups


def _out_of_order(seq):
    """seq 是互不相同的整数。返回不在最长递增子序列上的下标（即“被挪动过”的元素）。"""
    tails, tails_idx, prev = [], [], [-1] * len(seq)
    for i, v in enumerate(seq):
        p = bisect.bisect_left(tails, v)
        if p == len(tails):
            tails.append(v)
            tails_idx.append(i)
        else:
            tails[p] = v
            tails_idx[p] = i
        prev[i] = tails_idx[p - 1] if p > 0 else -1
    keep, k = set(), (tails_idx[-1] if tails_idx else -1)
    while k != -1:
        keep.add(k)
        k = prev[k]
    return [i for i in range(len(seq)) if i not in keep]


def _coerce_allowed(allowed):
    if allowed is None:
        return make_allowed()
    if isinstance(allowed, dict):
        return make_allowed(**allowed)
    return allowed


def diff_worlds(base, cand, allowed=None):
    """逐对象比较“剥离后的基线”与“候选”（Requirement 13.1–13.4、8.8；design 9.1）。

    base / cand  世界数据（见约定 D-a）。topic、question 按 id，edge 按 (topicId, prerequisiteId) 比较。
    allowed      make_allowed() 的返回值（或其参数字典）；None 用真实入库口径。
    差异必须恰好是白名单：新增数量 / 键集合、修改的对象与字段、总数；另外
      - 已有边按原顺序是候选边序列的前缀（新边只能追加在末尾）；
      - 已有 topic 的相对顺序不变（allowed.may_move 里的 id 除外）；基线里排在第一个初中知识点之前的 topic（小学）位置不变。
    返回 SimpleNamespace：
      ok        问题为空
      problems  [Problem]：where 是 topic / question 的 id 或 "topicId ← prerequisiteId"；message 以“topic / edge / question”
                和差异类型（新增、删除、修改）开头，修改类还写出字段名
      added     {"topics": [id], "dependencies": [(topicId, prerequisiteId)], "questions": [id]}（候选中的顺序）
      removed   同上形状（基线中的顺序）
      modified  {"topics": {id: [字段名]}, "dependencies": {(t, p): [字段名]}, "questions": {id: [字段名]}}
      counts    {kind: {"base","cand","added","removed","modified"}, "modified_total": n}
    """
    allowed = _coerce_allowed(allowed)
    bl, cl = _world_lists(base), _world_lists(cand)
    problems = []
    added, removed, modified, counts = {}, {}, {}, {}
    frozen = set(allowed.modified)   # 这些节点下已有的题不得变化（R13.4）

    for kind in DIFF_KINDS:
        label = _KIND_LABEL[kind]
        bitems, citems = bl[kind], cl[kind]
        bidx, bdup = _index(kind, bitems)
        cidx, cdup = _index(kind, citems)

        for k in cdup:
            if k not in bdup:
                problems.append(Problem("R13.2", _diff_where(kind, k), "%s 键重复出现（候选中有多条相同的键）" % label))

        rem = [k for k in bidx if k not in cidx]
        add = [k for k in cidx if k not in bidx]
        mod = {}
        for k, bo in bidx.items():
            if k in cidx and not _same(bo, cidx[k]):
                mod[k] = _changed_fields(bo, cidx[k])
        added[kind], removed[kind], modified[kind] = add, rem, mod
        counts[kind] = {"base": len(bitems), "cand": len(citems), "added": len(add),
                        "removed": len(rem), "modified": len(mod)}

        def frozen_question(k, kind=kind):
            return kind == "questions" and (bidx.get(k) or cidx.get(k) or {}).get("topicId") in frozen

        # 删除（R13.3；cnm_192 / cnm_130 的题 R13.4）
        for k in rem:
            if frozen_question(k):
                problems.append(Problem("R13.4", k, "question %s 被删除：它属于 %s，其已有题不得变化"
                                        % (k, bidx[k].get("topicId"))))
            else:
                problems.append(Problem("R13.3", _diff_where(kind, k), "%s %s 被删除" % (label, _diff_where(kind, k))))

        # 修改
        for k, fields in mod.items():
            w = _diff_where(kind, k)
            names = "、".join(fields)
            if frozen_question(k):
                problems.append(Problem("R13.4", w, "question %s 被修改（字段 %s）：它属于 %s，其已有题不得变化"
                                        % (k, names, bidx[k].get("topicId"))))
            elif kind == "topics" and k in allowed.modified:
                extra = [f for f in fields if f not in allowed.modified[k]]
                if extra:
                    problems.append(Problem("R13.1", w, "topic %s 修改了字段 %s，其中不在白名单内的字段：%s（允许：%s）"
                                            % (k, names, "、".join(extra), "、".join(sorted(allowed.modified[k])))))
            else:
                problems.append(Problem("R13.1", w, "%s %s 被修改（字段 %s），不在白名单内" % (label, w, names)))

        # 白名单应改未改
        if kind == "topics":
            for k in allowed.modified:
                if k not in bidx:
                    problems.append(Problem("R13.2", k, "白名单节点 %s 不在基线 topics 中" % k))
                elif k not in mod and k in cidx:
                    problems.append(Problem("R13.2", k, "topic %s 应被修改（字段 %s 之一）但没有变化"
                                            % (k, "、".join(sorted(allowed.modified[k])))))

        # 新增：数量与键集合
        want = allowed.added_counts.get(kind)
        want_ids = allowed.added_ids.get(kind)
        if want is not None and len(add) != want:
            shown = "、".join(_diff_where(kind, k) for k in add[:_MAX_LISTED]) + ("…" if len(add) > _MAX_LISTED else "")
            problems.append(Problem("R13.2", "批次", "%s 新增数应为 %d，实际 %d（%s）" % (label, want, len(add), shown or "无")))
        if want_ids is not None:
            for k in add:
                if k not in want_ids:
                    problems.append(Problem("R13.3", _diff_where(kind, k), "%s %s 新增，但不在名单内" % (label, _diff_where(kind, k))))
            for k in sorted(want_ids - set(add), key=str):
                problems.append(Problem("R13.2", _diff_where(kind, k), "%s %s 应新增但候选中没有" % (label, _diff_where(kind, k))))

        # 总数
        if allowed.totals and kind in allowed.totals and len(citems) != allowed.totals[kind]:
            problems.append(Problem("R13.2", "批次", "%s 总数应为 %d，实际 %d" % (label, allowed.totals[kind], len(citems))))

    # ---- 顺序（R8.8）----
    # 已有边：按原顺序是候选边序列的前缀（只有没有删除时才有意义）
    if not removed["dependencies"]:
        bkeys = [_diff_key("dependencies", e) for e in bl["dependencies"]]
        ckeys = [_diff_key("dependencies", e) for e in cl["dependencies"]]
        if ckeys[:len(bkeys)] != bkeys:
            i = next((i for i in range(len(bkeys)) if i >= len(ckeys) or ckeys[i] != bkeys[i]), 0)
            got = ckeys[i] if i < len(ckeys) else None
            problems.append(Problem("R8.8", _diff_where("dependencies", bkeys[i]),
                                    "已有边不是候选边序列的前缀：第 %d 条应为 (%s, %s)，候选中是 %s"
                                    % (i + 1, bkeys[i][0], bkeys[i][1], "(%s, %s)" % got if got else "缺失")))

    # 已有 topic 的相对顺序
    reported = set()
    bt, ct = bl["topics"], cl["topics"]
    bpos = {}
    for i, t in enumerate(bt):
        bpos.setdefault(t.get("id"), i)
    cpos = {}
    for i, t in enumerate(ct):
        cpos.setdefault(t.get("id"), i)
    movable = allowed.may_move
    base_ids = [i for i in bpos if i in cpos and i not in movable]
    rank = {tid: n for n, tid in enumerate(sorted(base_ids, key=lambda x: bpos[x]))}
    cand_seq_ids = sorted(base_ids, key=lambda x: cpos[x])
    for i in _out_of_order([rank[t] for t in cand_seq_ids])[:_MAX_LISTED]:
        tid = cand_seq_ids[i]
        reported.add(tid)
        problems.append(Problem("R8.8", tid, "已有 topic 的相对顺序改变：%s 基线中第 %d 位，候选中第 %d 位（只有 %s 允许改变位置）"
                                % (tid, bpos[tid] + 1, cpos[tid] + 1, "、".join(sorted(movable)) or "无")))

    # 小学（排在第一个初中知识点之前的）topic 位置不变
    first_junior = next((i for i, t in enumerate(bt)
                         if JUNIOR_RE.match(str(t.get("id"))) and t.get("id") not in movable), None)
    if first_junior:
        n_bad = 0
        for i in range(first_junior):
            tid = bt[i].get("id")
            if tid in reported or tid in movable or tid not in cpos:
                continue
            if cpos[tid] != i:
                n_bad += 1
                if n_bad <= _MAX_LISTED:
                    problems.append(Problem("R8.8", tid, "小学 topic %s 的位置改变：基线第 %d 位，候选第 %d 位"
                                            % (tid, i + 1, cpos[tid] + 1)))

    counts["modified_total"] = sum(len(m) for m in modified.values())
    return SimpleNamespace(ok=not problems, problems=problems, added=added, removed=removed,
                           modified=modified, counts=counts)


# ---- draft_ 前缀扫描（Requirement 1.6）-------------------------------------------------------

def scan_draft_prefix(obj, prefix="draft_", path="$"):
    """找出嵌套 dict / list / tuple 里所有含 prefix 的字符串及位置，返回 [(位置, 字符串)]（遍历顺序）。

    位置形如 "$[3].standards[0].id"（dict 键用 .键名，数组用 [下标]）。字典的键含 prefix 时也报，
    位置末尾加“（键）”，字符串为键本身。含是“子串包含”，不要求出现在开头（Requirement 1.6 说“含 draft_”）。
    """
    hits = []

    def walk(x, p):
        if isinstance(x, str):
            if prefix in x:
                hits.append((p, x))
        elif isinstance(x, dict):
            for k, v in x.items():
                kp = "%s.%s" % (p, k)
                if isinstance(k, str) and prefix in k:
                    hits.append((kp + "（键）", k))
                walk(v, kp)
        elif isinstance(x, (list, tuple)):
            for i, v in enumerate(x):
                walk(v, "%s[%d]" % (p, i))

    walk(obj, path)
    return hits


def scan_world_draft(world, prefix="draft_"):
    """扫描三个数据文件，返回 [Problem("R1.6", "文件名:节点 / 边 / 题标识", 位置与字符串)]。

    world 同 diff_worlds 的 base / cand。节点与题用 id 标识，边用 "topicId ← prerequisiteId"，
    没有 id 的元素用 [下标]。
    """
    lists = _world_lists(world)
    out = []
    for kind in DIFF_KINDS:
        fname = DATA_FILES[kind]
        for i, item in enumerate(lists[kind]):
            hits = scan_draft_prefix(item, prefix, path="")
            if not hits:
                continue
            if kind == "dependencies" and isinstance(item, dict):
                ident = "%s ← %s" % (item.get("topicId"), item.get("prerequisiteId"))
            elif isinstance(item, dict) and item.get("id") is not None:
                ident = str(item["id"])
            else:
                ident = "[%d]" % i
            for p, s in hits:
                out.append(Problem("R1.6", "%s:%s" % (fname, ident),
                                   "字段 %s 含 %s：%r" % (p.lstrip(".") or "（元素本身）", prefix, s)))
    return out


# ---- 文本替换：草稿 meta、build_primary.py、sw.js -------------------------------------------------

_META_OPEN_RE = re.compile(r'^([ \t]*)"meta"[ \t]*:[ \t]*\{[ \t\r]*$')
_STATUS_LINE_RE = re.compile(r'^([ \t]*"status"[ \t]*:[ \t]*)"(draft|ingested)"([ \t]*,?[ \t\r]*)$')
_STATUS_ANY_RE = re.compile(r'^[ \t]*"status"[ \t]*:')
_IDMAP_ANY_RE = re.compile(r'^[ \t]*"idMap"[ \t]*:')
_IDMAP_LINE_RE = re.compile(r'^([ \t]*"idMap"[ \t]*:[ \t]*)(\{.*\})([ \t]*,?[ \t\r]*)$')


def idmap_line_text(id_map):
    """idMap 的单行 JSON 文本（约定 D-e）。"""
    return json.dumps(id_map, ensure_ascii=False)


def replace_draft_meta(text, id_map):
    """草稿文件文本：把 meta 里的 "status": "draft" 改成 "ingested"，并在其后插入（已有则更新）一行 "idMap": {…}。

    除这两行外逐字节不动（Requirement 8.5、D13）。已经是目标状态（status 为 ingested 且 idMap 行与 id_map 相同）时原样返回。
    预检失败抛 Problem("R8.5", …)：找不到唯一的 "meta": { 行；meta 内 "status" 行不是恰好一行
    "draft" / "ingested"；idMap 出现多次或不是单行 {…}；id_map 为空。
    """
    if not isinstance(id_map, dict) or not id_map:
        raise Problem("R8.5", "idMap", "Id_Map 不能为空")
    lines = text.split("\n")
    opens = [i for i, l in enumerate(lines) if _META_OPEN_RE.match(l)]
    if len(opens) != 1:
        raise Problem("R8.5", "draft_nodes.json", '找不到唯一的 "meta": { 行（找到 %d 行）' % len(opens))
    i0 = opens[0]
    indent = _META_OPEN_RE.match(lines[i0]).group(1)
    close_re = re.compile(r"^" + re.escape(indent) + r"\},?[ \t\r]*$")
    close = next((j for j in range(i0 + 1, len(lines)) if close_re.match(lines[j])), None)
    if close is None:
        raise Problem("R8.5", "draft_nodes.json", "meta 对象没有结束行")
    body = range(i0 + 1, close)
    status_any = [j for j in body if _STATUS_ANY_RE.match(lines[j])]
    status_ok = [j for j in body if _STATUS_LINE_RE.match(lines[j])]
    if len(status_any) != 1 or len(status_ok) != 1:
        raise Problem("R8.5", "draft_nodes.json",
                      'meta 内应恰有一行 "status": "draft" 或 "ingested"（找到 %d 行 status，其中 %d 行格式符合）'
                      % (len(status_any), len(status_ok)))
    s = status_ok[0]
    idmap_any = [j for j in body if _IDMAP_ANY_RE.match(lines[j])]
    if len(idmap_any) > 1:
        raise Problem("R8.5", "draft_nodes.json", 'meta 内 "idMap" 出现 %d 次，应至多 1 次' % len(idmap_any))

    ms = _STATUS_LINE_RE.match(lines[s])
    new_status = ms.group(1) + '"ingested"' + ms.group(3)
    idtext = idmap_line_text(id_map)
    out = list(lines)
    if idmap_any:
        k = idmap_any[0]
        mi = _IDMAP_LINE_RE.match(lines[k])
        if not mi:
            raise Problem("R8.5", "draft_nodes.json", 'meta 内的 "idMap" 必须写成单行 {…}')
        out[k] = mi.group(1) + idtext + mi.group(3)
        out[s] = new_status
    else:
        cr = "\r" if lines[s].endswith("\r") else ""
        lead = re.match(r"[ \t]*", lines[s]).group(0)
        tail = ms.group(3).rstrip("\r")
        if tail.strip() == ",":
            out[s] = new_status
            out.insert(s + 1, lead + '"idMap": ' + idtext + "," + cr)
        else:   # status 是 meta 的最后一项：给它补逗号，idMap 成为最后一项
            out[s] = ms.group(1) + '"ingested",' + cr
            out.insert(s + 1, lead + '"idMap": ' + idtext + cr)
    return "\n".join(out)


_BP_IF_RE = re.compile(r'^([ \t]*if len\(junior_topics\) != )(\d+)(:[ \t\r]*)$', re.M)
_BP_MSG_RE = re.compile(r'^([ \t]*raise SystemExit\("初中正式知识点应是 )(\d+)(，实际 %d" % len\(junior_topics\)\)[ \t\r]*)$', re.M)


def replace_build_primary_count(text, old=315, new=331):
    """build_primary.py 文本：初中知识点数校验 `if len(junior_topics) != 315:` 与消息“初中正式知识点应是 315”两处 315 → 331。

    只改这两行里的数字，不碰其他任何 315（Requirement 8.12）。两处都已是 new 时原样返回（幂等）。
    抛 Problem("R8.12", …)：任一处找不到或出现多次；某处既不是 old 也不是 new；两处一个是 old、一个是 new。
    """
    ifs, msgs = list(_BP_IF_RE.finditer(text)), list(_BP_MSG_RE.finditer(text))
    if len(ifs) != 1 or len(msgs) != 1:
        raise Problem("R8.12", "build_primary.py",
                      "应恰有一处 `if len(junior_topics) != N:` 和一处“初中正式知识点应是 N”消息，实际找到 %d 处和 %d 处"
                      % (len(ifs), len(msgs)))
    states = []
    for m in (ifs[0], msgs[0]):
        v = int(m.group(2))
        if v == old:
            states.append("old")
        elif v == new:
            states.append("new")
        else:
            raise Problem("R8.12", "build_primary.py", "初中知识点数校验值是 %d，既不是旧值 %d 也不是新值 %d" % (v, old, new))
    if states == ["new", "new"]:
        return text
    if states != ["old", "old"]:
        raise Problem("R8.12", "build_primary.py", "两处校验值不一致（`if` 行与消息行一个是 %d、一个是 %d），请人工处理" % (old, new))
    a, b = ifs[0], msgs[0]
    first, second = (a, b) if a.start() < b.start() else (b, a)
    parts, pos = [], 0
    for m in (first, second):
        parts.append(text[pos:m.start(2)])
        parts.append(str(new))
        pos = m.end(2)
    parts.append(text[pos:])
    return "".join(parts)


_SW_VERSION_RE = re.compile(r"""^([ \t]*(?:var|let|const)[ \t]+VERSION[ \t]*=[ \t]*)(['"])([^'"\r\n]*)\2([ \t]*;[ \t\r]*)$""", re.M)


def replace_sw_version(text, old="v3", new="v4"):
    """sw.js 文本：`var VERSION = 'v3';` → `'v4'`，只改这一个常量的取值，引号风格保持不变（Requirement 9.1）。

    已是 new 时原样返回；抛 Problem("R9.1", …)：VERSION 声明找不到或出现多次；当前值既不是 old 也不是 new（不降级、不覆盖未知值）。
    """
    ms = list(_SW_VERSION_RE.finditer(text))
    if len(ms) != 1:
        raise Problem("R9.1", "sw.js", "应恰有一行 `var VERSION = '…';`，实际找到 %d 行" % len(ms))
    m = ms[0]
    cur = m.group(3)
    if cur == new:
        return text
    if cur != old:
        raise Problem("R9.1", "sw.js", "VERSION 当前值是 %r，既不是旧值 %r 也不是新值 %r，请人工处理" % (cur, old, new))
    return text[:m.start(3)] + new + text[m.end(3):]


# ---- 自动区块（docs/exam-method-nodes.md）-----------------------------------------------------

AUTO_BEGIN = "<!-- ing:auto:begin %s -->"
AUTO_END = "<!-- ing:auto:end %s -->"
_AUTO_NAME_RE = re.compile(r"^[A-Za-z0-9_\-]+$")


def wrap_auto_block(name, content):
    """生成带标记的完整区块文本（建文档骨架时用）。"""
    if not _AUTO_NAME_RE.match(str(name)):
        raise Problem("R12.7", str(name), "自动区块名只能用字母、数字、下划线、连字符")
    body = str(content).replace("\r\n", "\n").strip("\n")
    return AUTO_BEGIN % name + "\n" + (body + "\n" if body else "") + AUTO_END % name


def replace_auto_block(text, name, content):
    """把 `<!-- ing:auto:begin NAME -->` 与 `<!-- ing:auto:end NAME -->` 之间的内容换成 content，标记之外的字节不动。

    区块内容的格式固定为：begin 标记换行、content（去掉首尾空行）、换行、end 标记；因此重复应用结果不变。
    换行沿用文本的风格（文本全是 \\r\\n 时用 \\r\\n，否则 \\n）。
    抛 Problem("R12.7", …)：NAME 不合法；begin / end 标记缺失、出现多次或 end 在 begin 之前（缺失的区块一律拒绝，不自动创建）。
    """
    if not _AUTO_NAME_RE.match(str(name)):
        raise Problem("R12.7", str(name), "自动区块名只能用字母、数字、下划线、连字符")
    b, e = AUTO_BEGIN % name, AUTO_END % name
    nb, ne = text.count(b), text.count(e)
    if nb == 0 or ne == 0:
        raise Problem("R12.7", name, "文档中缺少自动区块标记：%s" % "、".join(
            m for m, n in ((b, nb), (e, ne)) if n == 0))
    if nb != 1 or ne != 1:
        raise Problem("R12.7", name, "自动区块标记出现多次（begin %d 次、end %d 次），应各 1 次" % (nb, ne))
    i, j = text.index(b), text.index(e)
    if j < i:
        raise Problem("R12.7", name, "end 标记在 begin 标记之前")
    eol = "\r\n" if text.count("\r\n") and text.count("\r\n") == text.count("\n") else "\n"
    body = str(content).replace("\r\n", "\n").strip("\n")
    middle = eol + (body.replace("\n", eol) + eol if body else "")
    return text[:i + len(b)] + middle + text[j:]


def replace_auto_blocks(text, blocks):
    """依次替换多个区块：blocks 是 {NAME: content}（按字典顺序）。任一区块缺失即抛 Problem，不返回半成品。"""
    for name, content in blocks.items():
        text = replace_auto_block(text, name, content)
    return text


def auto_block_names(text):
    """文本里出现的自动区块名（按 begin 标记的先后顺序，去重）。"""
    names = []
    for m in re.finditer(r"<!-- ing:auto:begin ([A-Za-z0-9_\-]+) -->", text):
        if m.group(1) not in names:
            names.append(m.group(1))
    return names


# ---- 渲染（返回 Markdown 字符串，无结尾换行）-----------------------------------------------------

EMPTY_TEXT = "无"

GAP_TITLES = {
    "G1": "新定义",
    "G3": "分类讨论与存在性",
    "G5": "测量方案与真实情境建模",
    "G6": "由特殊到一般的几何探究",
    "G7": "坐标系中的圆与弧",
    "G13": "隐圆与点圆最值",
}
HEAT_NOTE_GAP = "相关考题的热度仍记在原来的相近知识点上，新节点为“样本未涉及”"
HEAT_NOTE_SPLIT = "`cnm_192` 的份额不变，不分摊给新节点"


def _md_cell(v):
    s = "" if v is None else str(v)
    return s.replace("|", "\\|").replace("\r\n", " ").replace("\n", " ")


def _md_table(headers, rows):
    out = ["| " + " | ".join(_md_cell(h) for h in headers) + " |",
           "| " + " | ".join("---" for _ in headers) + " |"]
    for r in rows:
        out.append("| " + " | ".join(_md_cell(c) for c in r) + " |")
    return "\n".join(out)


def _first_name(names, *keys):
    if names:
        for k in keys:
            if names.get(k):
                return names[k]
    return ""


def render_id_map(id_map, names=None):
    """Id_Map 表（Requirement 1.3）：三列“Draft_Node id | 正式 id | 节点名称”，每个 draft id 恰一行，保持 id_map 的顺序。

    names 是 {正式 id 或 draft id: 名称}，查不到名称留空。id_map 为空时输出“无”。
    """
    if not id_map:
        return EMPTY_TEXT
    rows = [(d, n, _first_name(names, n, d)) for d, n in id_map.items()]
    return _md_table(["Draft_Node id", "正式 id", "节点名称"], rows)


def _gap_sort_key(label):
    m = re.fullmatch(r"G(\d+)", label)
    return (0, int(m.group(1)), "") if m else (1, 0, label)


def group_by_gap(nodes, id_map):
    """NODES -> [(分组标签, [正式 id …])]，用于 render_gap_table。

    分组：节点的 gap（G1、G3、…）按编号升序在前，其后是 split_of（标签为“cnm_192 拆分”）按 id 升序，
    两者都没有的归入“（未归类）”放最后；组内正式 id 升序。节点的 draft_id 不在 id_map 里时抛 Problem("R10.5", …)。
    """
    groups = defaultdict(list)
    for n in nodes:
        d = n.get("draft_id")
        if d not in id_map:
            raise Problem("R10.5", str(d), "draft_id 不在 Id_Map 中，无法生成缺口对应表")
        if n.get("gap"):
            label = str(n["gap"])
        elif n.get("split_of"):
            label = "%s 拆分" % n["split_of"]
        else:
            label = "（未归类）"
        groups[label].append(id_map[d])

    def key(label):
        if label == "（未归类）":
            return (2, 0, label)
        return _gap_sort_key(label)

    return [(label, sorted(groups[label])) for label in sorted(groups, key=key)]


def render_gap_table(groups, names=None, titles=None):
    """缺口对应表（Requirement 10.5）：每个缺口 / 拆分一行，列出全部新节点正式 id。

    groups  [(标签, [正式 id …])] 或 {标签: [正式 id …]}，见 group_by_gap。
    列：缺口 | 含义 | 新节点 | 热度处理。新节点格式“cnm_323（名称）”，顿号分隔；names 缺省时只写 id。
    groups 为空时输出“无”。
    """
    items = list(groups.items()) if isinstance(groups, dict) else list(groups)
    if not items:
        return EMPTY_TEXT
    titles = GAP_TITLES if titles is None else titles
    rows = []
    for label, ids in items:
        title = titles.get(label, "")
        if not title and str(label).endswith(" 拆分"):
            title = "%s 拆分出的先修节点" % str(label)[:-3]
        cells = "、".join("%s（%s）" % (i, names[i]) if names and names.get(i) else str(i) for i in ids)
        note = HEAT_NOTE_SPLIT if str(label).startswith("cnm_") else HEAT_NOTE_GAP
        rows.append((label, title, cells, note))
    return _md_table(["缺口", "含义", "新节点", "热度处理"], rows)


def render_sources_table(nodes, id_map):
    """出处表（Requirement 12.7）：新 id | Draft_Node id | 节点名称 | 出处（卷名 + 题号），按正式 id 升序。

    出处取节点的 sources（多个用“；”连接）；没有出处的节点写“（缺出处）”，让缺口在文档里一眼可见。
    节点的 draft_id 不在 id_map 里时抛 Problem("R12.7", …)。nodes 为空输出“无”。
    """
    if not nodes:
        return EMPTY_TEXT
    rows = []
    for n in nodes:
        d = n.get("draft_id")
        if d not in id_map:
            raise Problem("R12.7", str(d), "draft_id 不在 Id_Map 中，无法生成出处表")
        src = [s for s in (n.get("sources") or []) if isinstance(s, str) and s.strip()]
        rows.append((id_map[d], d, n.get("name", ""), "；".join(src) if src else "（缺出处）"))
    rows.sort(key=lambda r: r[0])
    return _md_table(["新 id", "Draft_Node id", "节点名称", "出处"], rows)


def render_subgraph_table(sizes, names=None, expected=None):
    """先修子图规模表（Requirement 9.8）：节点 id | 名称 | 先修子图节点数（不含自身）。保持 sizes 的顺序。

    expected 给定（{id: 预期数}）时多两列“设计预期”“是否一致”（一致写“是”，不一致写“否”，没有预期值留空）。
    sizes 为空输出“无”。
    """
    if not sizes:
        return EMPTY_TEXT
    if expected is None:
        rows = [(i, _first_name(names, i), n) for i, n in sizes.items()]
        return _md_table(["节点 id", "名称", "先修子图节点数（不含自身）"], rows)
    rows = []
    for i, n in sizes.items():
        e = expected.get(i)
        rows.append((i, _first_name(names, i), n, "" if e is None else e, "" if e is None else ("是" if e == n else "否")))
    return _md_table(["节点 id", "名称", "先修子图节点数（不含自身）", "设计预期", "是否一致"], rows)


def _edge_pair(e):
    if isinstance(e, dict):
        return e.get("topicId"), e.get("prerequisiteId")
    return e[0], e[1]


def render_redundancy_table(edges, names=None):
    """冗余 hard 边表（Requirement 12.7、12.9）：本点（起点）id | 名称 | 先修（终点）id | 名称。

    edges 的元素是边字典（topicId / prerequisiteId）或 (本点, 先修) 元组。空时输出“无”（12.9：不省略这一项）。
    """
    edges = list(edges or ())
    if not edges:
        return EMPTY_TEXT
    rows = []
    for e in edges:
        a, b = _edge_pair(e)
        rows.append((a, _first_name(names, a), b, _first_name(names, b)))
    return _md_table(["本点 id（起点）", "本点名称", "先修 id（终点）", "先修名称"], rows)


def render_redundancy(a_edges, b_edges, names=None):
    """冗余边两张表合一：A 表（因新边而变冗余的已有 hard 边）、B 表（新边自身冗余，仅供参考）；任一为空都写“无”。"""
    return "\n".join([
        "**A 表：因新增边而变冗余的已有 hard 边**（共 %d 条）" % len(list(a_edges or ())),
        "",
        render_redundancy_table(a_edges, names),
        "",
        "**B 表：新增边自身冗余**（共 %d 条，仅供参考）" % len(list(b_edges or ())),
        "",
        render_redundancy_table(b_edges, names),
    ])


def diff_expected(items):
    """items: [(项目, 预期, 实际[, 差异原因])] -> 预期与实际不相等的项 [(项目, 预期, 实际, 原因)]（保持顺序）。

    原因缺省时写“实际值与预期不符”。预期与实际按 != 判断，类型不同（如 16 与 "16"）也算不同。
    """
    out = []
    for it in items:
        label, exp, act = it[0], it[1], it[2]
        reason = it[3] if len(it) > 3 and it[3] else "实际值与预期不符"
        if type(exp) is not type(act) or exp != act:
            out.append((label, exp, act, reason))
    return out


def pair_expected_actual(expected, actual, reasons=None):
    """两个扁平字典 -> render_expected_actual 的 items：按 expected 的键顺序，再接 actual 独有的键；缺失的一侧记为 None。"""
    keys = list(expected) + [k for k in actual if k not in expected]
    return [(k, expected.get(k), actual.get(k), (reasons or {}).get(k)) for k in keys]


def render_expected_actual(items):
    """“预期 vs 实际”差异表（Requirement 11.8）：只列预期与实际不相等的项，给出预期值、实际值、差异原因。

    没有差异时输出“无差异”（不是空表）。
    """
    diffs = diff_expected(items)
    if not diffs:
        return "无差异"
    return _md_table(["项目", "预期值", "实际值", "差异原因"], diffs)


# ==========================================================================
# ========================== 第四部分（任务 1.8）结束 ==========================
# ==========================================================================
