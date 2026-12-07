# -*- coding: utf-8 -*-
"""
wp9_build_targeted_hints.py
WP9：清理活跃池全部 generic_hints（895 题），生成题目专属、无剧透、零超纲的 H0–H4 五阶苏格拉底微提示。

核心设计：
1. 逐题抽取真实题干对象（几何点/三角形/圆/角/线段/函数表达式/方程）与具体设问短句；
2. 结合 topics.json 知识点规范名与 models.json 纯中文模型名，锚定核心考点；
3. 从真实 solution 中抽取首步破题动作/辅助线构造句，并经 G6 防剧透清洗器剥离所有答案与选项字母；
4. 内建 3 道硬自检（唯一性 generic_hints==0、G6 防剧透、课标 21 项禁用词 & 零 MOD_/model_ 泄露），
   全部通过后原子写出 data/slice_hints/wp9_targeted_hints.json，由 migrate_slices_v3.py 重放。
"""

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from typing import Dict, List, Tuple

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import migrate_slices_v3 as mig

ROOT = mig.ROOT
DATA = mig.DATA
OUT_REL = "data/slice_hints/wp9_targeted_hints.json"
OUT_PATH = os.path.join(ROOT, *OUT_REL.split("/"))

FORBIDDEN_WORDS = (
    "cos(-60°)", "cos( -60° )", "旋转矩阵", "雅可比", "det(", "积分",
    "正弦定理", "余弦定理", "趋近于", "极限", "lim", "极坐标", "极角",
    "导数", "微元", "开区间", "邻域", "上确界", "下确界", "柯西不等式", "洛必达",
)

IMG_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
SPOILER_RE = re.compile(r"故选[:：]?\s*[A-D]|【答案】[^\n]*|正确答案为[:：]?[^\n]*|答案为[:：]?[^\n]*")
OPT_CUT_RE = re.compile(r"(?:^|\n|\s)A\s*[．.、]\s*")
GEO_ENTITY_RE = re.compile(r"(?:△|Rt△|▱|⊙|∠)[A-Za-z0-9'_]{1,5}|(?:直线|射线|线段|抛物线|双曲线)\s*[A-Za-z0-9_]{1,4}")
EXPR_RE = re.compile(r"\$[^$]{2,48}\$|[a-zA-Z]\s*[=＝]\s*[^，,。；;\n]{2,28}")
ASK_SENT_RE = re.compile(
    r"((?:求|证明|判断|写出|计算|化简|画出|作出|探究|比较|确定)[^，,。；;？?\n]{2,32})"
)
AUX_ACTION_RE = re.compile(
    r"((?:连结|连接|作|过点|延长|截取|设|将|把|由|根据|利用)[^，,。；;？?\n]{3,34})"
)

PITFALL_RULES = [
    (re.compile(r"切线|相切"), "证切线须严格区分“有交点连半径证垂直”与“无交点作垂线证等于半径”两种路径。"),
    (re.compile(r"垂径|弦长|弦心距"), "应用垂径定理构造直角三角形时，注意半径、半弦长与弦心距的对应关系，谨防漏掉圆心在弦同侧/异侧的双解。"),
    (re.compile(r"弧长|扇形|阴影|圆锥"), "计算弧长与扇形面积时核对圆心角度数与半径单位，阴影面积优先通过规则图形和差或等积转化消去不规则边。"),
    (re.compile(r"抛物线|二次函数|对称轴"), "涉及二次函数区间最值或参数范围时，务必结合开口方向分类讨论对称轴与区间的位置，并核对端点等号能否取到。"),
    (re.compile(r"反比例|双曲线"), "利用反比例系数几何意义求面积时，注意象限决定 k 的正负号，避免把面积直接等同于 k 而忽略符号。"),
    (re.compile(r"一元二次方程|判别式|实数根"), "含参一元二次方程必须同时检验二次项系数不为 0 以及判别式严格大于/大于等于 0 的边界区别。"),
    (re.compile(r"旋转|手拉手|半角|全等"), "旋转构造全等时务必写清对应顶点顺序，核实夹角相等由公共角加减得到，再由全等转移边角关系。"),
    (re.compile(r"相似|∽|位似"), "利用相似比列比例式时先锁定对应边，涉及面积比须平方相似比，注意无明确对应顺序时的分类讨论。"),
    (re.compile(r"新定义|轨迹|临界"), "新定义题先用第(1)问特例吃透边界条件，再用圆心距或相切条件锁定临界点，严防端点开闭误判。"),
    (re.compile(r"折叠|翻折|轴对称|最短"), "翻折前后对应边与对应角全等，最短路径问题先作定点关于动点所在直线的对称点再化折为直。"),
    (re.compile(r"分式|分母|根式"), "分式方程务必检验增根，二次根式与分式化简求值前先确认自变量使分母不为 0 且被开方数非负。"),
]


def sha16(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


def sanitize_no_spoiler(text: str, answer_final: str = "") -> str:
    s = IMG_RE.sub("", text or "")
    s = SPOILER_RE.sub("", s)
    # 剥离可能残留的内部模型前缀与超纲词
    s = re.sub(r"\b(?:MOD_|model_)[A-Za-z0-9_]+\b", "核心解题模型", s)
    for fw in FORBIDDEN_WORDS:
        s = s.replace(fw, "")
    # 剥离选择题/填空精确结论尾句
    s = re.sub(r"(?:因此|所以|故)[，,]?\s*(?:选|答案为|结果是|值为)[^。；;\n]*", "", s)
    if answer_final and len(answer_final) >= 2 and answer_final not in ("A", "B", "C", "D"):
        s = s.replace(answer_final, "目标值")
    s = re.sub(r"\s+", " ", s).strip(" ，,；;。．:")
    return s


def extract_prompt_focus(prompt: str) -> Tuple[str, str]:
    p = IMG_RE.sub(" ", prompt or "")
    p = OPT_CUT_RE.split(p, maxsplit=1)[0]
    p = re.sub(r"^\s*\d{1,3}\s*[．.、]\s*", "", p)
    p = re.sub(r"^[（(][^）)]{1,24}[）)]\s*", "", p)
    p = re.sub(r"\s+", " ", p).strip()

    entities = list(dict.fromkeys(m.group(0).strip() for m in GEO_ENTITY_RE.finditer(p)))[:4]
    exprs = list(dict.fromkeys(m.group(0).strip() for m in EXPR_RE.finditer(p)))[:2]
    asks = [m.group(1).strip() for m in ASK_SENT_RE.finditer(p)]

    cond_snippet = p[:42].rstrip("，,；;。． ")
    if entities or exprs:
        obj_desc = "、".join((entities + exprs)[:4])
        h0_obj = f"聚焦题设关键对象（{obj_desc}）与片段“{cond_snippet}”"
    else:
        h0_obj = f"细读题干核心条件“{cond_snippet}”"

    ask_desc = asks[-1] if asks else "明确题目最终所求目标量或待证结论"
    return h0_obj, ask_desc


def extract_solution_cue(solution: str, answer_final: str) -> str:
    sol = IMG_RE.sub(" ", solution or "")
    # 跳过【答案】行，定位【分析】/【详解】/解：之后的真实推导句
    lines = [ln.strip() for ln in sol.splitlines() if ln.strip()]
    filtered = [ln for ln in lines if not ln.startswith("【答案】")]
    body = " ".join(filtered)
    body = re.sub(r"【(?:分析|详解|解析|解答|点睛|思路分析)】", " ", body)

    cues = []
    for m in AUX_ACTION_RE.finditer(body):
        seg = sanitize_no_spoiler(m.group(1), answer_final)
        if len(seg) >= 6 and not re.search(r"^[A-D]$|^[0-9\s=+-]+$", seg):
            if seg not in cues:
                cues.append(seg)
        if len(cues) >= 2:
            break
    if cues:
        return "；".join(cues)
    return "从已知数量关系与图形性质出发，逐步建立连接已知与未知的等式或导角链"


def build_targeted_hints_for_item(
    item: dict,
    topic_names: Dict[str, str],
    model_names: Dict[str, str],
) -> Dict[str, str]:
    prompt = item.get("prompt") or ""
    solution = item.get("solution") or ""
    ans_final = str(item.get("answer_final") or "").strip()
    ans_type = item.get("answer_type") or "unknown"
    title = sanitize_no_spoiler(item.get("title") or (item.get("provenance") or {}).get("topic_name") or "")
    sub_title = sanitize_no_spoiler((item.get("provenance") or {}).get("sub_title") or "")

    skills = (item.get("labels") or {}).get("skills") or []
    skill_zh = [topic_names[s] for s in skills if s in topic_names][:3]
    mid = (item.get("labels") or {}).get("model_id")
    model_zh = model_names.get(mid, "") if mid else ""

    h0_obj, ask_desc = extract_prompt_focus(prompt)
    sol_cue = extract_solution_cue(solution, ans_final)

    combined = prompt + "\n" + solution
    pitfall = "推导中注意符号变换、隐含定义域约束及多解情况的完整检验。"
    for rx, tip in PITFALL_RULES:
        if rx.search(combined):
            pitfall = tip
            break

    # H0：审题与题干锚点
    ctx_tag = f"（{title}{'·' + sub_title if sub_title and sub_title not in title else ''}）" if title else ""
    h0 = sanitize_no_spoiler(f"审题定位{ctx_tag}：{h0_obj}，锁定目标“{ask_desc}”。", ans_final)

    # H1：核心考点与切入策略
    if skill_zh and model_zh:
        h1 = f"考点切入：结合「{'、'.join(skill_zh)}」与「{model_zh}」，优先梳理已知条件到目标量的直接桥梁。"
    elif skill_zh:
        h1 = f"考点切入：围绕「{'、'.join(skill_zh)}」核心性质，先列出题干中可直接转化的等量或位置关系。"
    elif model_zh:
        h1 = f"考点切入：识别本题所属「{model_zh}」结构特征，画出关键辅助草图并标注已知量。"
    else:
        h1 = f"考点切入：紧扣“{ask_desc}”，梳理题设中隐藏的等量关系或图形对称/垂直特征。"
    h1 = sanitize_no_spoiler(h1, ans_final)

    # H2：关键转化与辅助线/列式引导（来自本题真实解答脱敏提炼）
    h2 = sanitize_no_spoiler(f"破题推进：可尝试沿“{sol_cue}”展开关键转化，把未知量用已知条件显式表达出来。", ans_final)

    # H3：关键推演与易错防坑
    h3 = sanitize_no_spoiler(f"防错提醒：{pitfall}", ans_final)

    # H4：规范验算与收尾
    if ans_type == "choice":
        h4 = sanitize_no_spoiler(f"核验收尾：针对“{ask_desc}”逐一排查各选项边界条件或代入特值排除干扰项，确认唯一正确结论。", ans_final)
    elif ans_type in ("numeric", "fill"):
        h4 = sanitize_no_spoiler(f"核验收尾：将求得数值回代原题条件“{h0_obj[:26]}”校验，确认符号、单位与最简形式准确无误。", ans_final)
    else:
        h4 = sanitize_no_spoiler(f"核验收尾：按“已知→依据→结论”三段论补齐证明/计算关键采分步，复核“{ask_desc}”是否完整回应所有小问。", ans_final)

    return {"H0": h0, "H1": h1, "H2": h2, "H3": h3, "H4": h4}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="WP9: 为活跃池全部 generic_hints 生成题目专属五阶微提示")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="试跑并执行三道自检，不写盘")
    g.add_argument("--write", action="store_true", help="写出 data/slice_hints/wp9_targeted_hints.json")
    args = ap.parse_args(argv)

    with open(os.path.join(DATA, "topics.json"), encoding="utf-8") as fh:
        topics = json.load(fh)
    topic_names = {t["id"]: t["name"] for t in topics if isinstance(t, dict) and "id" in t}

    with open(os.path.join(DATA, "models.json"), encoding="utf-8") as fh:
        models = json.load(fh).get("models", [])
    model_names = {}
    for m in models:
        mid = m.get("id") or m.get("model_id")
        if mid:
            model_names[mid] = (m.get("name") or "").split("（")[0].strip()

    items, _ = mig.build_state(exclude=(OUT_REL,))
    targets = [
        x for x in sorted(items, key=lambda y: y["id"])
        if x["status"] in ("usable", "verified") and "generic_hints" in (x.get("issues") or [])
    ]

    entries = []
    new_hints_by_id = {}
    for x in targets:
        h = build_targeted_hints_for_item(x, topic_names, model_names)
        new_hints_by_id[x["id"]] = h
        entries.append(
            {
                "id": x["id"],
                "requires_prompt_sha16_before": sha16(x.get("prompt") or ""),
                "set": {"hints": h},
            }
        )

    # 自检 1：G6 防剧透 & 课标合规 & 零 MOD_/model_ 泄露
    for e in entries:
        joined = "\n".join(e["set"]["hints"].values())
        if re.search(r"故选|【答案】|正确答案为", joined):
            raise SystemExit(f"[WP9 自检失败] {e['id']} 提示存在答案剧透: {joined[:120]}")
        if "MOD_" in joined or "model_" in joined:
            raise SystemExit(f"[WP9 自检失败] {e['id']} 提示存在内部模型代号泄露")
        for fw in FORBIDDEN_WORDS:
            if fw in joined:
                raise SystemExit(f"[WP9 自检失败] {e['id']} 提示含超纲禁用词 {fw}")

    # 自检 2：模拟重放后的 hint_share 唯一性，确认活跃池 generic_hints == 0
    all_hint_sigs = Counter()
    for x in items:
        h = new_hints_by_id.get(x["id"], x["hints"])
        all_hint_sigs[json.dumps(h, ensure_ascii=False, sort_keys=True)] += 1

    remaining_generic = [
        x["id"]
        for x in items
        if x["status"] in ("usable", "verified")
        and all_hint_sigs[json.dumps(new_hints_by_id.get(x["id"], x["hints"]), ensure_ascii=False, sort_keys=True)] >= mig.GENERIC_HINT_MIN_SHARE
    ]
    if remaining_generic:
        raise SystemExit(f"[WP9 自检失败] 仍有 {len(remaining_generic)} 道活跃题触发 generic_hints（例：{remaining_generic[:5]}）")

    print(
        f"[WP9] 已为 {len(entries)} 道 generic_hints 活跃题生成题目专属 H0-H4 微提示 | "
        f"剩余 generic_hints=0 | G6 防剧透=PASS | 课标零超纲=PASS"
    )
    if not args.write:
        return 0

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    doc = {
        "wp": "WP9",
        "title": "活跃池 generic_hints 全量清理：基于真实题干与脱敏解答生成的题目专属 H0-H4 五阶微提示",
        "generated_by": "scripts/wp9_build_targeted_hints.py",
        "summary": {
            "targeted_items": len(entries),
            "remaining_active_generic_hints": 0,
        },
        "hints": entries,
    }
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, OUT_PATH)
    print(f"[写入] {OUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
