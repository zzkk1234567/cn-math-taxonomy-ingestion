# -*- coding: utf-8 -*-
"""
expand_mother_step_dags.py
补齐 12 大高频中考压轴母题的 StepDAG 覆盖（13 题 -> 25 题），严保既有 13 道错题 (T06~T28) 逐字节不动。

校验门禁（写盘前全量强制执行）：
  1. 既有 13 道错题 (T06~T28) 完整无损；
  2. 每道新增 StepDAG 经 engine.step_dag.StepDAG 实例化与 validate_topology() 拓扑无环校验；
  3. 每步 knowledge_point_id 校验物理存在于 data/topics.json；
  4. 严格符合 schemas/step_dag_schema.json 字段集合（无缺失、无未知字段）；
  5. 0 处 MOD_/model_ 内部代号泄露、0 处初中 21 项超纲禁用词。
"""

import argparse
import json
import os
import sys
from typing import Any, Dict, List

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SCRIPT_DIR)
DATA = os.path.join(ROOT, "data")
DAGS_PATH = os.path.join(DATA, "step_dags.json")
TOPICS_PATH = os.path.join(DATA, "topics.json")
SCHEMA_PATH = os.path.join(ROOT, "schemas", "step_dag_schema.json")

if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine.step_dag import StepDAG

FORBIDDEN_WORDS = (
    "cos(-60°)", "cos( -60° )", "旋转矩阵", "雅可比", "det(", "积分",
    "正弦定理", "余弦定理", "趋近于", "极限", "lim", "极坐标", "极角",
    "导数", "微元", "开区间", "邻域", "上确界", "下确界", "柯西不等式", "洛必达",
)


def _mk_step(
    idx: int,
    latex: str,
    natural: str,
    action: str,
    premises: List[str],
    theorem: str,
    kp_id: str,
    kp_name: str,
    ep_id: str,
    ep_name: str,
    model_zh: str,
    sub_derivs: List[str],
    misconceptions: List[str],
    thinking: str,
    cas_expr: str,
    cue_anchors: List[str],
    bug_id: str,
    bug_name: str,
    bug_manifest: str,
    bug_hint: str,
    gate_q: str,
    score_weight: float = 1.0,
) -> Dict[str, Any]:
    return {
        "step_id": f"step_{idx}",
        "step_index": idx,
        "statement_latex": latex,
        "statement_natural": natural,
        "action_type": action,
        "premises": premises,
        "theorem_justification": theorem,
        "knowledge_point_id": kp_id,
        "knowledge_point_name": kp_name,
        "exam_point_id": ep_id,
        "exam_point_name": ep_name,
        "pedagogical_model": model_zh,
        "score_weight": score_weight,
        "sub_derivations": sub_derivs,
        "common_misconceptions": misconceptions,
        "thinking_method": thinking,
        "cas_expression": cas_expr,
        "trigger_cue": {
            "cue_type": action,
            "visual_anchors": cue_anchors,
            "cue_statement": thinking,
        },
        "cognitive_bugs": [
            {
                "bug_id": bug_id,
                "bug_name": bug_name,
                "error_manifestation": bug_manifest,
                "remediation_hint": bug_hint,
            }
        ],
        "metacognitive_monitor": {
            "gate_name": f"步骤{idx}自检门禁",
            "self_question": gate_q,
            "validation_rule": theorem,
        },
    }


def build_12_mother_dags() -> Dict[str, Dict[str, Any]]:
    dags: Dict[str, Dict[str, Any]] = {}

    # 1. 二次函数代数几何综合 (sliced_bjzk_2017_q26)
    m1 = "动点函数图象探究与几何最值模型"
    dags["sliced_bjzk_2017_q26"] = {
        "question_id": "sliced_bjzk_2017_q26",
        "model_name": m1,
        "standard_solution_latex": "在弦 $AB=6$ 上设 $AP=x$，过 $P$ 作 $PM\\perp AB$ 交弧于 $M$，过 $P$ 作 $PN\\perp MB$ 于 $N$，由 $Rt\\triangle PMB$ 等面积法得 $PN=\\frac{PM\\cdot PB}{MB}$；结合描点列表补全对称取值并画出光滑曲线，进而联立直线读取交点横坐标估计值。",
        "root_premises": [
            "premise_ab: 弦 AB = 6cm，动点 P 在线段 AB 上且 AP = x (0 <= x <= 6)",
            "premise_perp: PM ⊥ AB，PN ⊥ MB，PN = y",
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            _mk_step(
                1, "PB = 6 - x,\\; 0 \\le x \\le 6", "确定动点线段长度与自变量取值范围", "DOMAIN_AND_SEGMENT",
                ["premise_ab"], "线段和差关系与函数自变量定义域约束", "cnm_195", "自变量的取值范围",
                "EP.FUNC.EXPLORATION", "动点函数探究与定义域", m1,
                ["由 AP = x 且点 P 在弦 AB 上得 PB = 6 - x", "端点重合时 y = 0，故 0 ≤ x ≤ 6"],
                ["忽略端点处函数值为 0 的退化情形"], "先标出动点变量范围和端点特值，为后续描点定界。",
                "Eq(PB, 6 - x)", ["AP=x", "AB=6"], "BUG_M1_S1", "定义域端点遗漏", "未考虑 P 与 A、B 重合时 y=0",
                "先验算 x=0 和 x=6 的端点函数值。", "自变量 x 的边界是否包含 0 和 6？"
            ),
            _mk_step(
                2, "MB = \\sqrt{PM^2 + PB^2}", "在直角三角形 PMB 中用勾股定理表达斜边 MB", "PYTHAGOREAN_SETUP",
                ["premise_perp", "step_1"], "勾股定理：直角三角形两直角边平方和等于斜边平方", "cnm_174", "勾股定理",
                "EP.GEOM.PYTHAGORAS", "勾股定理求线段长", m1,
                ["由 PM ⊥ AB 得 ∠MPB = 90°", "在 Rt△PMB 中，斜边 MB = √(PM² + PB²)"],
                ["把直角边与斜边位置代反"], "看到双垂线结构优先锁定直角三角形三边关系。",
                "Eq(MB**2, PM**2 + PB**2)", ["PM⊥AB", "Rt△PMB"], "BUG_M1_S2", "斜边识别错误", "误将 PB 当作斜边",
                "标出直角符号 ∠MPB=90°，其对边 MB 必为斜边。", "Rt△PMB 的斜边是否为 MB？"
            ),
            _mk_step(
                3, "y = PN = \\frac{PM \\cdot PB}{MB}", "利用等面积法建立函数解析关系", "EQUAL_AREA_BRIDGE",
                ["premise_perp", "step_2"], "直角三角形斜边上的高等于两直角边之积除以斜边", "cnm_174", "勾股定理",
                "EP.FUNC.EXPLORATION", "等面积法建函数模型", m1,
                ["S_{△PMB} = 1/2·PM·PB = 1/2·MB·PN", "两边消去 1/2 得 PN = (PM·PB)/MB"],
                ["强行求角度导致表达式复杂化"], "直角三角形出现斜边高 PN 时，秒用等面积法最简洁。",
                "Eq(y, PM*PB/MB)", ["PN⊥MB", "斜边上的高"], "BUG_M1_S3", "忽略等面积捷径", "绕道求角无法化简",
                "见到直角+斜边垂线，直接列两直角边乘积=斜边×高。", "是否用等面积法消除了多余中间量？"
            ),
            _mk_step(
                4, "\\text{描点连线画出 } y=f(x) \\text{ 光滑图象}", "依据对称性与列表数据规范绘制函数图象", "GRAPH_PLOTTING",
                ["step_1", "step_3"], "函数图象的列表、描点、连线画法与单调性特征", "cnm_197", "函数的图象",
                "EP.FUNC.GRAPH", "函数图象绘制与读取", m1,
                ["逐一核对表格中 (x, y) 坐标并标点", "用光滑曲线依次连接各点，体现先增后减趋势"],
                ["用折线段生硬连接相邻描点"], "函数探究题必须用光滑曲线连接，并核对单峰最值位置。",
                "y >= 0", ["列表描点", "光滑曲线"], "BUG_M1_S4", "折线连点失范", "把平滑曲线画成折线导致读数偏差",
                "观察相邻斜率变化趋势，平滑过渡极值点。", "曲线在最高点附近是否平滑过渡？"
            ),
            _mk_step(
                5, "f(x) = y_0 \\implies x \\approx x_1 \\text{ 或 } x_2", "数形结合利用图象交点读出方程近似解", "GRAPHICAL_SOLVE",
                ["step_4"], "函数图象交点横坐标即为对应方程的解", "cnm_198", "函数的表示方法",
                "EP.FUNC.GRAPH", "数形结合读图求解", m1,
                ["在坐标系中画出对应水平参考线 y = y_0", "读取曲线与参考线交点的横坐标并按精度保留"],
                ["漏读曲线下降支上的第二个交点"], "单峰曲线与水平线通常有两个交点，左右两支都要读全。",
                "Eq(y, y0)", ["水平参考线", "双交点"], "BUG_M1_S5", "漏读单侧交点", "只写出上升段一个解漏掉下降段解",
                "沿参考线从左到右扫完整个定义域 [0,6]。", "是否检查了水平线与曲线的全部交点？"
            ),
        ],
    }

    # 2. 圆切线与垂径综合 (sliced_bjzk_2017_q24)
    m2 = "圆的切线性质与垂径定理综合计算模型"
    dags["sliced_bjzk_2017_q24"] = {
        "question_id": "sliced_bjzk_2017_q24",
        "model_name": m2,
        "standard_solution_latex": "连接 $OB$，由 $BD$ 为切线得 $OB\\perp BD$，结合 $OA=OB$ 与 $EC\\perp OA$ 导角证 $\\angle DBE=\\angle DEB$ 得 $DB=DE$；再作 $DF\\perp AB$ 于 $F$，连接 $OE$，由垂径定理得 $AE=6$，利用相似或三角比求得半径 $OA=\\frac{15}{2}$。",
        "root_premises": [
            "premise_chord: AB 是 ⊙O 的弦，E 是 AB 中点，AB = 12",
            "premise_tangent: EC ⊥ OA 于 C，BD 切 ⊙O 于 B 交 CE 延长线于 D，BD = 5",
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            _mk_step(
                1, "OB \\perp BD \\implies \\angle OBD = 90^{\\circ}", "连接过切点的半径 OB 构造直角", "CONNECT_RADIUS_TANGENT",
                ["premise_tangent"], "圆的切线垂直于过切点的半径", "cnm_262", "切线的性质",
                "EP.CIRCLE.TANGENT", "切线性质连半径得垂直", m2,
                ["BD 是 ⊙O 的切线，切点为 B", "连接 OB，立即得 OB ⊥ BD，即 ∠OBD = 90°"],
                ["忘记连接过切点半径导致无法导角"], "见到圆的切线和切点，第一反应连半径标直角。",
                "Eq(angle_OBD, 90)", ["切线BD", "连半径OB"], "BUG_M2_S1", "漏连切点半径", "未作辅助线 OB 导致角度断裂",
                "口诀：见切线连半径，必出 90° 直角。", "是否已连接切点 B 与圆心 O？"
            ),
            _mk_step(
                2, "\\angle DBE = 90^{\\circ} - \\angle OBA = 90^{\\circ} - \\angle OAB = \\angle AEC = \\angle DEB",
                "利用等腰半径与互余关系导角证等腰三角形", "ANGLE_CHASING_COMPLEMENT",
                ["premise_tangent", "step_1"], "等边对等角、同角的余角相等及对顶角相等", "cnm_137", "等腰三角形的性质",
                "EP.CIRCLE.ANGLE", "导角证等腰线段相等", m2,
                ["由 OA=OB 得 ∠OAB=∠OBA", "在 Rt△ACE 中 ∠AEC=90°-∠OAB", "又 ∠DBE=90°-∠OBA，故 ∠DBE=∠AEC=∠DEB"],
                ["对顶角 ∠AEC 与 ∠DEB 转换漏写依据"], "双直角配等腰 OA=OB，必然用等角的余角相等完成导角。",
                "Eq(DB, DE)", ["OA=OB", "EC⊥OA", "互余导角"], "BUG_M2_S2", "互余链条跳步", "直接写 ∠DBE=∠DEB 未经 OA=OB 过渡",
                "明确写出 ∠OAB=∠OBA → 等角的余角相等 → 对顶角相等。", "是否完整写出等腰与对顶角过渡？"
            ),
            _mk_step(
                3, "OE \\perp AB,\\; AE = BE = \\frac{1}{2}AB = 6", "连接 OE 运用垂径定理推论得半弦长", "PERPENDICULAR_CHORD",
                ["premise_chord"], "垂径定理推论：平分弦（非直径）的直径垂直于弦", "cnm_251", "垂径定理",
                "EP.CIRCLE.CHORD", "垂径定理求半弦长", m2,
                ["E 为弦 AB 中点，连接 OE 得 OE ⊥ AB", "由 AB=12 得 AE = BE = 6"],
                ["把弦长 AB=12 直接当半弦代入"], "见弦中点必连圆心，秒得垂直与半弦长。",
                "Eq(AE, 6)", ["弦中点E", "OE⊥AB"], "BUG_M2_S3", "半弦误用全弦", "计算时误代入 AE=12",
                "垂径定理直角三角形的一条直角边是半弦 AE=AB/2=6。", "AE 是否取了 AB 的一半？"
            ),
            _mk_step(
                4, "DF \\perp AB \\implies EF = \\frac{1}{2}BE = 3,\\; DF = \\sqrt{5^2 - 3^2} = 4",
                "在等腰 △DBE 中作底边高 DF 用勾股求高", "ISOSCELES_ALTITUDE_PYTHAGORAS",
                ["step_2", "step_3"], "等腰三角形三线合一与勾股定理", "cnm_174", "勾股定理",
                "EP.GEOM.PYTHAGORAS", "等腰作高求三边", m2,
                ["由 DB=DE=5，作 DF⊥BE 于 F 得 EF=BF=3", "在 Rt△DFE 中，DF = √(5²-3²) = 4"],
                ["误以为 F 是 AB 中点而非 BE 中点"], "已知等腰两腰和底边时，作底边垂线立刻出 3-4-5 勾股数。",
                "Eq(DF, sqrt(5**2 - 3**2))", ["等腰△DBE", "三线合一"], "BUG_M2_S4", "底边中点定位错", "把 EF 误算为 AB/2=6",
                "△DBE 的底边是 BE=6，故 EF=BE/2=3。", "DF 是否垂直于 BE 且 EF=3？"
            ),
            _mk_step(
                5, "\\triangle AOE \\sim \\triangle DEF \\implies \\frac{AE}{AO} = \\frac{DF}{DE} = \\frac{4}{5} \\implies AO = \\frac{15}{2}",
                "利用相似直角三角形对应边成比例求圆半径", "SIMILAR_RATIO_SOLVE",
                ["step_3", "step_4"], "两角分别相等的两个三角形相似及对应边成比例", "cnm_271", "相似三角形的判定",
                "EP.CIRCLE.RADIUS", "相似直角三角形求半径", m2,
                ["∠AOE = 90°-∠OAB = ∠DEF，且 ∠AEO=∠DFE=90°", "得 △AOE∽△DEF，故 AE/AO = DF/DE = 4/5", "代入 AE=6 解得 AO = 6×5/4 = 15/2"],
                ["相似对应边比例写反成 AO/AE=4/5"], "在两个含等角的直角三角形中，按“对边/斜边”对齐比例绝不写反。",
                "Eq(AO, Rational(15, 2))", ["△AOE∽△DEF", "4:5比例"], "BUG_M2_S5", "比例对应边颠倒", "把 AE/AO 错写成 AO/AE",
                "核对斜边：△AOE 斜边为 AO，△DEF 斜边为 DE=5，斜边同在分母。", "AO=15/2 是否大于半弦 AE=6？"
            ),
        ],
    }

    # 3. 反比例函数与一次函数交点面积模型 (sliced_bjzk_2017_q23)
    m3 = "反比例函数与一次函数交点及线段比较模型"
    dags["sliced_bjzk_2017_q23"] = {
        "question_id": "sliced_bjzk_2017_q23",
        "model_name": m3,
        "standard_solution_latex": "将 $A(3,m)$ 代入直线 $y=x-2$ 得 $m=1$，代入双曲线 $y=\\frac{k}{x}$ 得 $k=3$；对点 $P(n,n)$ 求得 $M(n+2,n)$、$N(n,\\frac{3}{n})$，当 $n=1$ 时 $PM=2, PN=2$ 故 $PM=PN$；由 $PN\\ge PM$ 结合图象临界点得 $0<n\\le 1$ 或 $n\\ge 3$。",
        "root_premises": [
            "premise_inter: y = k/x (x>0) 与 y = x - 2 交于 A(3, m)",
            "premise_p: P(n, n) (n>0)，PM ∥ x轴交直线于 M，PN ∥ y轴交双曲线于 N",
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            _mk_step(
                1, "m = 3 - 2 = 1,\\; k = 3 \\times 1 = 3", "代入交点坐标求待定系数 m 与 k", "UNDETERMINED_COEFF",
                ["premise_inter"], "函数图象交点同时满足两函数解析式", "cnm_240", "待定系数法求反比例函数解析式",
                "EP.INV.INTERSECTION", "双曲线与直线交点求参", m3,
                ["把 A(3,m) 代入 y=x-2 得 m=1", "把 A(3,1) 代入 y=k/x 得 k=3"],
                ["把横纵坐标代反成 k=1/3"], "先代入无参数直线求完整坐标，再代入双曲线求 k=xy。",
                "Eq(m, 1) & Eq(k, 3)", ["交点A(3,m)", "k=xy"], "BUG_M3_S1", "坐标代反", "误算 k=m/3",
                "反比例函数 y=k/x 恒有 k=x·y=3×1=3。", "代入 A(3,1) 检验是否同时满足两解析式？"
            ),
            _mk_step(
                2, "M(n+2,\\; n),\\; N\\left(n,\\; \\frac{3}{n}\\right)", "用含参 n 分别表示水平交点 M 与竖直交点 N 坐标", "PARAM_COORD_EXPRESS",
                ["premise_p", "step_1"], "平行于坐标轴的直线上点的纵/横坐标保持不变", "cnm_202", "一次函数的图象与性质",
                "EP.FUNC.COORD", "平行坐标轴交点坐标表示", m3,
                ["PM∥x轴故 y_M=n，代入 y=x-2 得 x_M=n+2", "PN∥y轴故 x_N=n，代入 y=3/x 得 y_N=3/n"],
                ["把 M 点横坐标误算成 n-2"], "平行 x 轴纵坐标不变，平行 y 轴横坐标不变。",
                "Eq(x_M, n + 2) & Eq(y_N, 3/n)", ["PM∥x轴", "PN∥y轴"], "BUG_M3_S2", "反解x符号错", "由 n=x-2 错解出 x=n-2",
                "移项变号：n = x - 2 ⇒ x = n + 2。", "把 M(n+2, n) 代回 y=x-2 是否恒成立？"
            ),
            _mk_step(
                3, "PM = (n+2) - n = 2,\\; PN = \\left|\\frac{3}{n} - n\\right|", "列出线段 PM 恒值与 PN 关于 n 的绝对值表达式", "SEGMENT_LENGTH_PARAM",
                ["step_2"], "平行坐标轴两点间距离等于对应坐标差的绝对值", "cnm_238", "反比例函数的图象和性质",
                "EP.INV.SEGMENT", "坐标系水平竖直线段长", m3,
                ["PM = |(n+2)-n| = 2（与 n 无关的定值）", "PN = |3/n - n|（需注意 N 在 P 上方或下方）"],
                ["忘记给 PN 加绝对值导致漏掉 n>√3 的另一侧解"], "竖直线段若未限定上下位置，必须保留绝对值号！",
                "Eq(PM, 2) & Eq(PN, Abs(3/n - n))", ["PM=定值2", "绝对值PN"], "BUG_M3_S3", "漏绝对值丢解", "直接写 PN=3/n-n 导致丢掉 n≥3 分支",
                "当 n>√3 时点 P 在双曲线上方，此时 PN=n-3/n，必须分类或加绝对值。", "PN 是否考虑了 P 在 N 上方与下方两种情形？"
            ),
            _mk_step(
                4, "n = 1 \\implies PM = 2,\\; PN = \\left|\\frac{3}{1} - 1\\right| = 2 \\implies PM = PN",
                "代入 n=1 判定特例线段相等关系", "SPECIAL_VALUE_CHECK",
                ["step_3"], "代数式代入求值与数量比较", "cnm_237", "反比例函数的概念",
                "EP.INV.SEGMENT", "特值求线段数量关系", m3,
                ["n=1 时 M(3,1), N(1,3), P(1,1)", "PM = 3-1 = 2, PN = 3-1 = 2，故 PM = PN"],
                ["未写清坐标推导直接猜相等"], "特例 n=1 恰好是后续不等式的一个关键临界点。",
                "Eq(Abs(3/1 - 1), 2)", ["n=1特例", "PM=PN=2"], "BUG_M3_S4", "计算粗心", "将 3/1-1 算错",
                "直接写出 P(1,1)、M(3,1)、N(1,3) 三点坐标一目了然。", "n=1 时三点坐标是否满足题设？"
            ),
            _mk_step(
                5, "\\left|\\frac{3}{n} - n\\right| \\ge 2 \\; (n>0) \\implies 0 < n \\le 1 \\text{ 或 } n \\ge 3",
                "解绝对值分式不等式并结合 n>0 得完整取值范围", "INEQUALITY_TWO_BRANCHES",
                ["step_3", "step_4"], "绝对值不等式等价分类与一元二次方程临界根", "cnm_239", "反比例函数系数k的几何意义",
                "EP.INV.RANGE", "数形结合求参数范围", m3,
                ["分支1：3/n - n ≥ 2 ⇒ n²+2n-3 ≤ 0 ⇒ 0 < n ≤ 1", "分支2：n - 3/n ≥ 2 ⇒ n²-2n-3 ≥ 0 ⇒ n ≥ 3", "合并得 0 < n ≤ 1 或 n ≥ 3"],
                ["漏写 n>0 下界或漏掉 n≥3 分支"], "临界值由 n=1 与 n=3 给出，结合图象双侧取满足 PN≥2 的区间。",
                "(n > 0) & ((n <= 1) | (n >= 3))", ["0<n≤1", "n≥3"], "BUG_M3_S5", "漏掉大n分支", "只写 0<n≤1 忽略 n≥3",
                "代入 n=4 检验：PN=|3/4-4|=3.25 ≥ 2，验证 n≥3 分支成立。", "是否检查了 n>0 约束和左右两支？"
            ),
        ],
    }

    # 4. 中点四大辅助线与菱形构造模型 (sliced_bjzk_2017_q22)
    m4 = "直角三角形斜边中线与特殊四边形判定模型"
    dags["sliced_bjzk_2017_q22"] = {
        "question_id": "sliced_bjzk_2017_q22",
        "model_name": m4,
        "standard_solution_latex": "由 $E$ 为 $AD$ 中点且 $AD=2BC$ 得 $DE=BC$，结合 $AD\\parallel BC$ 证四边形 $BCDE$ 为平行四边形；再由 $Rt\\triangle ABD$ 斜边中线得 $BE=DE$，证得 $BCDE$ 为菱形；由 $AC$ 平分 $\\angle BAD$ 导角证 $\\angle ADC=60^{\\circ}$ 进而求得 $AC=\\sqrt{3}$。",
        "root_premises": [
            "premise_quad: 四边形 ABCD 中 AD ∥ BC，AD = 2BC，∠ABD = 90°，E 为 AD 中点",
            "premise_bisect: AC 平分 ∠BAD，BC = 1",
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            _mk_step(
                1, "AE = DE = \\frac{1}{2}AD = BC", "利用中点定义与倍长条件得对边相等", "MIDPOINT_EQUAL_SIDE",
                ["premise_quad"], "线段中点定义与等量代换", "cnm_113", "三角形的中线",
                "EP.QUAD.PARALLELOGRAM", "中点转化对边相等", m4,
                ["E 为 AD 中点，故 AE = DE = 1/2 AD", "又 AD = 2BC，得 DE = BC"],
                ["未把 AD=2BC 与中点条件结合"], "见到“一边是另一边2倍+中点”，立即取中点拆成等长段。",
                "Eq(DE, BC)", ["AD=2BC", "E为AD中点"], "BUG_M4_S1", "条件未关联", "孤立看待中点与倍长条件",
                "写明 AE = DE = AD/2 = BC。", "DE 与 BC 是否既平行又相等？"
            ),
            _mk_step(
                2, "DE \\parallel BC \\land DE = BC \\implies \\text{四边形 } BCDE \\text{ 为平行四边形}",
                "一组对边平行且相等判定平行四边形", "PARALLELOGRAM_PROOF",
                ["premise_quad", "step_1"], "一组对边平行且相等的四边形是平行四边形", "cnm_184", "平行四边形的判定",
                "EP.QUAD.PARALLELOGRAM", "平行四边形判定", m4,
                ["由 AD∥BC 得 DE∥BC", "结合 DE=BC，判定四边形 BCDE 为平行四边形"],
                ["错用一组对边平行另一组对边相等判定"], "平行四边形判定必须核实是“同一组”对边平行且相等。",
                "True", ["DE∥BC", "DE=BC"], "BUG_M4_S2", "判定定理张冠李戴", "误选不同组对边",
                "确认平行与相等的是同一组对边 DE 与 BC。", "平行与相等是否为同一组对边？"
            ),
            _mk_step(
                3, "\\angle ABD = 90^{\\circ} \\implies BE = \\frac{1}{2}AD = DE \\implies BCDE \\text{ 为菱形}",
                "直角三角形斜边中线等于斜边一半证邻边相等得菱形", "RIGHT_TRIANGLE_MEDIAN_RHOMBUS",
                ["premise_quad", "step_2"], "直角三角形斜边上的中线等于斜边的一半；一组邻边相等的平行四边形是菱形", "cnm_187", "直角三角形斜边上的中线",
                "EP.QUAD.RHOMBUS", "斜边中线证菱形", m4,
                ["在 Rt△ABD 中，E 为斜边 AD 中点，故 BE = AD/2 = DE", "平行四边形 BCDE 有一组邻边 BE=DE，故为菱形"],
                ["忽略先证平行四边形直接由 BE=DE 断言菱形"], "证菱形两步走：先平行四边形，再由斜边中线补邻边相等。",
                "Eq(BE, DE)", ["Rt△ABD", "斜边中线BE"], "BUG_M4_S3", "跳步证菱形", "仅凭 BE=DE=BC 未证四边相等或平行四边形",
                "严格遵循“先平行四边形 + 一组邻边相等 ⇒ 菱形”。", "是否已完成平行四边形前提证明？"
            ),
            _mk_step(
                4, "\\angle BAC = \\angle DAC = \\angle BCA \\implies AB = BC = 1,\\; \\triangle ABE \\text{ 为等边三角形}",
                "由角平分线+平行线构造等腰并推出 60° 特殊角", "BISECTOR_PARALLEL_ISOSCELES",
                ["premise_bisect", "step_3"], "平行线内错角相等、等角对等边及三边相等的三角形是等边三角形", "cnm_139", "等边三角形",
                "EP.GEOM.SPECIAL_ANGLE", "角平分线配平行出等腰", m4,
                ["由 AD∥BC 得 ∠DAC=∠BCA，结合角平分线得 ∠BAC=∠BCA，故 AB=BC=1", "又 AE=BE=BC=1，故 △ABE 为等边三角形，∠BAD=60°"],
                ["未发现“角平分线+平行线必出等腰”结构"], "口诀：平行加角平分线，必造等腰三角形。",
                "Eq(AB, 1) & Eq(AE, 1) & Eq(BE, 1)", ["平行+角平分线", "等边△ABE"], "BUG_M4_S4", "漏挖等边隐藏条件", "未把 AB=1 与 AE=BE=1 联立出 60°",
                "标出图中全部长度为 1 的线段，立即显现等边 △ABE。", "AB、AE、BE 是否均为 1？"
            ),
            _mk_step(
                5, "\\angle ACD = 90^{\\circ},\\; AD = 2,\\; CD = 1 \\implies AC = \\sqrt{2^2 - 1^2} = \\sqrt{3}",
                "在含 30°/60° 的直角三角形中由勾股定理求 AC", "SPECIAL_RIGHT_TRIANGLE_CALC",
                ["step_3", "step_4"], "菱形性质与含 30° 角的直角三角形勾股定理", "cnm_174", "勾股定理",
                "EP.GEOM.PYTHAGORAS", "30-60-90直角三角形计算", m4,
                ["由菱形 BCDE 得 CD=BC=1 且 CD∥BE，∠ADC=60°", "在 △ACD 中 ∠CAD=30°，∠ADC=60° ⇒ ∠ACD=90°", "由勾股定理 AC = √(AD²-CD²) = √(4-1) = √3"],
                ["未证明 ∠ACD=90° 直接用勾股定理"], "先用内角和 180°-30°-60°=90° 严密证明直角，再下勾股定理。",
                "Eq(AC, sqrt(2**2 - 1**2))", ["∠ACD=90°", "AD=2,CD=1"], "BUG_M4_S5", "未证直角直接勾股", "缺少 ∠ACD=90° 的证明步骤",
                "写出 ∠CAD=30° 与 ∠ADC=60° 推出 ∠ACD=90°。", "是否已先证出 ∠ACD=90°？"
            ),
        ],
    }

    # 5. 共顶点旋转手拉手全等模型 (sliced_bjmid_dc_5fz_q27)
    m5 = "共顶点等腰直角三角形旋转手拉手全等模型"
    dags["sliced_bjmid_dc_5fz_q27"] = {
        "question_id": "sliced_bjmid_dc_5fz_q27",
        "model_name": m5,
        "standard_solution_latex": "利用共顶点双等腰直角三角形条件，通过公共角加减得夹角相等，由 SAS 证得旋转手拉手全等三角形，进而转移对应边相等与对应角相等；结合中点倍长中线或 8 字导角证得垂直及 $\\sqrt{2}$ 倍线段数量关系。",
        "root_premises": [
            "premise_iso: 两个共顶点的等腰直角三角形绕公共顶点旋转",
            "premise_mid: 点 E 为连接线中点，共线位置下判断两线段数量关系",
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            _mk_step(
                1, "CA = CB,\\; CD = CE,\\; \\angle ACB = \\angle DCE = 90^{\\circ}",
                "锁定共顶点双等腰直角三角形的“左手对左手、右手对右手”边角特征", "HAND_IN_HAND_IDENTIFY",
                ["premise_iso"], "等腰直角三角形两腰相等且顶角为 90°", "cnm_244", "图形的旋转",
                "EP.GEOM.HAND_IN_HAND", "手拉手结构识别", m5,
                ["识别公共旋转顶点 C 及两组相等腰长", "标出两组相等顶角 90°"],
                ["找错公共旋转中心导致配对错误"], "旋转题第一步：圈出公共顶点和两组等长放射边。",
                "Eq(CA, CB) & Eq(CD, CE)", ["共顶点C", "双等腰直角"], "BUG_M5_S1", "旋转中心识别错", "配对错三角形导致无法证全等",
                "公共顶点发出的两条短边与两条长边两两配对。", "是否已明确标出公共旋转顶点？"
            ),
            _mk_step(
                2, "\\angle ACD = \\angle ACB \\pm \\angle BCD = \\angle DCE \\pm \\angle BCD = \\angle BCE",
                "通过公共角和差证明旋转对应夹角相等", "ROTATION_ANGLE_EQUAL",
                ["step_1"], "等式性质：同加或同减同一个公共角仍相等", "cnm_245", "旋转的性质",
                "EP.GEOM.HAND_IN_HAND", "公共角加减证夹角等", m5,
                ["由 ∠ACB = ∠DCE = 90°", "两边同加（或同减）中间角 ∠BCD 得 ∠ACD = ∠BCE"],
                ["旋转进入不同象限时加减号写反"], "画清旋转后两顶角是否重叠：重叠相减，分离相加。",
                "Eq(angle_ACD, angle_BCE)", ["公共角加减", "夹角相等"], "BUG_M5_S2", "旋转夹角漏证", "直接写 ∠ACD=∠BCE 未说明和差关系",
                "必须写出 ∠ACB ± ∠BCD = ∠DCE ± ∠BCD。", "夹角相等是否写清公共角加减依据？"
            ),
            _mk_step(
                3, "\\triangle ACD \\cong \\triangle BCE \\; (\\text{SAS}) \\implies AD = BE,\\; \\angle CAD = \\angle CBE",
                "运用 SAS 判定手拉手全等并提取边角结论", "SAS_CONGRUENCE",
                ["step_1", "step_2"], "全等三角形判定定理 SAS 及全等性质", "cnm_123", "用SAS判定三角形全等",
                "EP.GEOM.CONGRUENCE", "SAS证手拉手全等", m5,
                ["CA=CB，∠ACD=∠BCE，CD=CE", "由 SAS 得 △ACD ≅ △BCE，从而 AD=BE 且对应角相等"],
                ["顶点对应字母顺序写错"], "按“公共顶点-大腰端-小腰端”顺序写全等符号绝不乱序。",
                "Eq(AD, BE)", ["SAS全等", "对应边相等"], "BUG_M5_S3", "对应顶点顺序乱", "把 △ACD≅△BCE 写成 △ACD≅△BEC",
                "逐一核对 C↔C, A↔B, D↔E。", "三个对应顶点顺序是否逐一对齐？"
            ),
            _mk_step(
                4, "\\text{倍长中线构造全等转移中点线段，化分散条件入同一三角形}",
                "结合中点条件倍长中线构建平行与等长过渡", "DOUBLE_MEDIAN_CONSTRUCT",
                ["premise_mid", "step_3"], "倍长中线法与对顶角 SAS 全等构造", "cnm_334", "手拉手全等模型",
                "EP.GEOM.MIDPOINT", "倍长中线与手拉手联动", m5,
                ["遇中点将中线延长一倍构造“8字形”全等", "把分散线段转移至同一等腰直角三角形中"],
                ["中点与旋转综合时不知如何串联"], "中点配旋转优先考虑倍长中线或三角形中位线。",
                "Eq(2*mid_seg, target_seg)", ["中点", "倍长中线"], "BUG_M5_S4", "辅助线断链", "只证出手拉手全等后卡在中点处",
                "延长中线一倍得平行且相等线段，立刻接上 90° 导角。", "倍长后是否产生了平行与等长转移？"
            ),
            _mk_step(
                5, "\\text{在等腰直角三角形中由 } 1:1:\\sqrt{2} \\text{ 得目标线段数量关系}",
                "利用等腰直角三角形三边比完成最终数量证明", "ISO_RIGHT_RATIO_CONCLUDE",
                ["step_4"], "等腰直角三角形斜边等于直角边的 √2 倍", "cnm_174", "勾股定理",
                "EP.GEOM.HAND_IN_HAND", "等腰直角数量收尾", m5,
                ["由全等与互余 8 字导角证得夹角为 90°", "两直角边相等故斜边与直角边满足 √2 倍关系"],
                ["漏证 90° 夹角直接写 √2 倍关系"], "结论出现 √2 时，本质是证出一个隐蔽等腰直角三角形。",
                "Eq(hyp, sqrt(2)*leg)", ["1:1:√2", "8字导角90°"], "BUG_M5_S5", "缺90°证明", "未证夹角直角直接下结论",
                "利用 8 字形对顶角与全等对应角补全 90° 证明。", "是否严格证明了等腰直角三角形的直角？"
            ),
        ],
    }

    # 6. 一线三等角模型 (mother_hb_p068)
    m6 = "一线三等角全等与相似导角模型"
    dags["mother_hb_p068"] = {
        "question_id": "mother_hb_p068",
        "model_name": m6,
        "standard_solution_latex": "在共线三等角结构中，利用平角 $180^{\\circ}$ 与三角形内角和 $180^{\\circ}$ 导角得 $\\angle 1=\\angle 3$，结合已知等角 $\\angle B=\\angle C$ 及等边/比例边证得两三角形全等或相似，从而求得目标线段长。",
        "root_premises": [
            "premise_line: 三点共线形成平角 180°，同侧存在三个相等的角 α",
            "premise_sides: 已知对应边长或等腰腰长条件",
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            _mk_step(
                1, "\\angle 1 + \\alpha + \\angle 2 = 180^{\\circ}", "在共线顶角处写出平角三段和为 180°", "STRAIGHT_ANGLE_SUM",
                ["premise_line"], "平角的定义：一条直线上的相邻角之和为 180°", "cnm_115", "三角形的内角和",
                "EP.GEOM.THREE_ANGLES", "一线三等角平角关系", m6,
                ["找到直线上中间角的顶点", "列出 ∠1 + α + ∠2 = 180°"],
                ["看漏中间等角位置"], "口诀：一条直线上排三个等角，先在中间顶点列平角方程。",
                "Eq(a1 + alpha + a2, 180)", ["共线平角", "三个等角α"], "BUG_M6_S1", "未识别一线三等角", "把图拆碎找不到相似三角形",
                "圈出直线上 3 个相等的角即可锁定两翼三角形。", "是否已标出直线上全部三个等角？"
            ),
            _mk_step(
                2, "\\angle 1 + \\alpha + \\angle 3 = 180^{\\circ} \\implies \\angle 2 = \\angle 3",
                "联合三角形内角和消去公共角 α 证得对应角相等", "TRIANGLE_SUM_ANGLE_CHASE",
                ["step_1"], "三角形内角和定理 180° 与等量代换", "cnm_115", "三角形的内角和",
                "EP.GEOM.THREE_ANGLES", "双180°消元导角", m6,
                ["在左侧三角形中 ∠1 + α + ∠3 = 180°", "与平角式 ∠1 + α + ∠2 = 180° 联立消元得 ∠2 = ∠3"],
                ["外角定理与内角和混用算错符号"], "两个 180° 一减，秒出两翼三角形第二组等角。",
                "Eq(a2, a3)", ["内角和180°", "∠2=∠3"], "BUG_M6_S2", "导角跳跃", "未交代 ∠2=∠3 的推导过程",
                "用两个 180° 等式相减，规范写出 ∠2 = ∠3。", "是否清楚写出平角与内角和两式？"
            ),
            _mk_step(
                3, "\\triangle_{\\text{左}} \\sim \\triangle_{\\text{右}} \\; (\\text{AA}) \\text{ 或 } \\cong \\; (\\text{AAS/ASA})",
                "由两组等角判定两翼三角形相似（有等边时全等）", "AA_SIMILARITY_OR_AAS",
                ["premise_line", "step_2"], "两角分别相等的两个三角形相似（含对应等边时全等）", "cnm_271", "相似三角形的判定",
                "EP.GEOM.SIMILARITY", "一线三等角证相似", m6,
                ["已有两组对应角：α=α 且 ∠2=∠3", "两角相等立得相似；若对应边相等则升级全等"],
                ["相似顶点对应顺序写错导致比例式全错"], "按“等角α—∠2/∠3—第三角”对齐顶点顺序。",
                "True", ["AA相似", "对应顶点对齐"], "BUG_M6_S3", "对应顺序错位", "把相似比分子分母写错位",
                "先列三组等角对应表，再按表写比例式。", "相似三角形三个顶点是否按等角严格对应？"
            ),
            _mk_step(
                4, "\\frac{a_1}{b_2} = \\frac{b_1}{a_2}", "列出对应边成比例方程代入已知线段", "PROPORTION_EQUATION",
                ["premise_sides", "step_3"], "相似三角形对应边成比例", "cnm_272", "相似三角形的性质",
                "EP.GEOM.SIMILARITY", "相似比列方程", m6,
                ["从相似式直接读出对应边比值相等", "代入已知线段长化为关于未知线段的一元方程"],
                ["交叉相乘时弄混左右两三角形的边"], "分子全放左三角形的边，分母全放右三角形的对应边。",
                "Eq(a1 * a2, b1 * b2)", ["对应边成比例", "乘积式"], "BUG_M6_S4", "分子分母混放", "同一分式里混入两个三角形边",
                "检查两个比值的分子是否同属左三角形。", "比例式两侧分子是否来自同一三角形？"
            ),
            _mk_step(
                5, "\\text{解方程并检验线段正值与在线段上的范围限制}",
                "解得目标线段长并检验多解合理性", "VERIFY_GEOM_ROOT",
                ["step_4"], "几何线段长度为正且不超过所在母线段长", "cnm_272", "相似三角形的性质",
                "EP.GEOM.SIMILARITY", "几何解检验收尾", m6,
                ["解比例方程或一元二次方程求出未知量", "检验解为正数且满足动点在线段/射线上的位置要求"],
                ["动点题出现两个正解时误舍或漏讨论"], "若方程有双正根，逐一核对是否落在线段范围内。",
                "x > 0", ["正值检验", "范围核对"], "BUG_M6_S5", "忽略增根或双解", "直接舍去第二个合理解",
                "把两个解都代回原图检验位置合法性。", "是否检验了每个解都在题设线段范围内？"
            ),
        ],
    }

    # 7. 瓜豆原理轨迹模型 (sliced_mc_gd_e1_1)
    m7 = "瓜豆原理主动点与从动点旋转缩放轨迹模型"
    dags["sliced_mc_gd_e1_1"] = {
        "question_id": "sliced_mc_gd_e1_1",
        "model_name": m7,
        "standard_solution_latex": "定点 $A$ 处主动点与从动点满足定夹角 $60^{\\circ}$ 与定比 $1:1$，将圆心 $O$ 绕定点 $A$ 同方向旋转 $60^{\\circ}$ 得新圆心 $O'$，由手拉手全等证 $O'C=OB=r$ 锁定从动点圆轨迹，再用“点到圆心距减半径”求最值。",
        "root_premises": [
            "premise_active: 主动点在定圆 ⊙O 上运动，定点 A 固定",
            "premise_slave: 从动点由主动点绕定点 A 旋转定角（如 60°）并按定比缩放得到",
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            _mk_step(
                1, "\\text{识别定点 } A\\text{、主动点轨迹圆 } \\odot O \\text{ 与旋转定角/定比}",
                "明确瓜豆原理三要素：定点、定角、定比", "MELON_BEAN_IDENTIFY",
                ["premise_active", "premise_slave"], "瓜豆原理：主从动点关于定点满足定角定比则轨迹形状相同", "cnm_244", "图形的旋转",
                "EP.GEOM.TRAJECTORY", "瓜豆三要素识别", m7,
                ["圈定静止定点 A 与主动点运动轨迹", "确认主从动点连线夹角恒定、长度比恒定"],
                ["找错定点导致构造不出全等/相似"], "口诀：种瓜得瓜、种豆得豆，先找不动定点 A。",
                "Eq(ratio, k)", ["定点A", "定角定比"], "BUG_M7_S1", "定点找错", "绕动点旋转导致圆心不固定",
                "必须绕完全静止的定点旋转圆心。", "旋转中心是否为完全静止的定点？"
            ),
            _mk_step(
                2, "\\text{将圆心 } O \\text{ 绕定点 } A \\text{ 同向旋转定角并按定比缩放得 } O'",
                "对主动圆圆心施行完全相同的旋转缩放变换定位从动圆心", "TRANSFORM_CENTER",
                ["step_1"], "旋转与位似变换保持图形形状与比例", "cnm_245", "旋转的性质",
                "EP.GEOM.TRAJECTORY", "变换圆心定新圆心", m7,
                ["连接 AO，将线段 AO 绕点 A 顺/逆时针旋转对应定角", "按相同比例截取 AO' 确定静止新圆心 O'"],
                ["旋转方向与从动点方向相反"], "从动点相对主动点怎么转，圆心 O' 就相对 O 怎么转。",
                "Eq(AO_prime, k * AO)", ["旋转圆心O→O'", "同向定比"], "BUG_M7_S2", "旋转方向画反", "把顺时针画成逆时针导致位置错",
                "核对 A→主动点→从动点 的转向，与 A→O→O' 保持一致。", "O→O' 的转向是否与主动点→从动点一致？"
            ),
            _mk_step(
                3, "\\triangle AOB \\sim \\triangle AO'C \\implies O'C = k \\cdot OB = k \\cdot r",
                "证手拉手相似（全等）证明从动点到新圆心距离为定值", "PROVE_SLAVE_RADIUS",
                ["step_1", "step_2"], "两边成比例且夹角相等的两个三角形相似（定比1时SAS全等）", "cnm_271", "相似三角形的判定",
                "EP.GEOM.TRAJECTORY", "手拉手证定长轨迹", m7,
                ["由旋转角相等得 ∠OAB = ∠O'AC", "由 AO'/AO = AC/AB = k 得 △AOB∽△AO'C", "从而 O'C = k·OB = 定值，锁定从动点轨迹为 ⊙O'"],
                ["只猜轨迹是圆但未证 O'C 为定值"], "解答题必须用手拉手相似/全等严格证出 O'C 为定半径。",
                "Eq(R_slave, k * r)", ["△AOB∽△AO'C", "定半径"], "BUG_M7_S3", "缺轨迹证明", "直接宣称从动点轨迹是圆",
                "写出 △AOB∽△AO'C 推出 O'C = k·r 才算完整证明。", "是否严格证出了从动点到 O' 距离恒定？"
            ),
            _mk_step(
                4, "\\text{在 } \\triangle \\text{ 中用勾股或特殊角算出定点到新圆心距离 } d",
                "计算目标参考点到新圆心 O' 的精确距离", "CALC_CENTER_DIST",
                ["step_2", "step_3"], "勾股定理与特殊角直角三角形计算", "cnm_174", "勾股定理",
                "EP.GEOM.TRAJECTORY", "计算参考点到新圆心距", m7,
                ["连接目标定点与新圆心 O'", "利用坐标系或作垂线构造直角三角形算出距离 d"],
                ["把旧圆心 O 的距离误当新圆心 O' 的距离"], "此时问题已彻底转化为“定点到定圆 ⊙O' 的最值”。",
                "d >= 0", ["新圆心距d", "勾股计算"], "BUG_M7_S4", "圆心混淆", "仍用原点到 O 的距离算最值",
                "确认连线端点是目标点与新圆心 O'。", "计算的是否是目标点到新圆心 O' 的距离？"
            ),
            _mk_step(
                5, "d_{\\min} = |d - R'|,\\; d_{\\max} = d + R'",
                "利用“一箭穿心”（三点共线）求点到圆上动点最值", "CIRCLE_EXTREMUM",
                ["step_3", "step_4"], "三角形三边关系与圆上点到定点最值原理", "cnm_328", "圆中的最值问题",
                "EP.GEOM.TRAJECTORY", "一箭穿心求圆最值", m7,
                ["最小值在目标点、从动点、圆心 O' 共线且同侧取得：|d - R'|", "最大值在异侧共线取得：d + R'"],
                ["圆心在圆内/圆外未核对符号导致负值"], "口诀：定点到定圆，一箭穿心加减半径。",
                "Eq(d_min, Abs(d - R_slave))", ["一箭穿心", "|d-R'|"], "BUG_M7_S5", "加减半径搞反", "求最小值误加半径",
                "画草图确认三点共线时最短为 |d-R'|，最长为 d+R'。", "是否验证了最值点在有效轨迹弧段上？"
            ),
        ],
    }

    # 8. 对角互补与旋转相似模型 (sliced_t19_ex2_sub3)
    m8 = "等腰120°中点旋转与一线三等角相似模型"
    dags["sliced_t19_ex2_sub3"] = {
        "question_id": "sliced_t19_ex2_sub3",
        "model_name": m8,
        "standard_solution_latex": "在等腰 $\\triangle ABC$ 中由三线合一得 $AD\\perp BC$ 且 $BD=CD=2\\sqrt{3}$，设 $AF=m$ 则 $AE=4m, BE=4-4m, CF=4-m$；由外角与旋转角 $30^{\\circ}$ 导角证 $\\triangle EBD\\sim\\triangle DCF$，列比例 $\\frac{4-4m}{2\\sqrt{3}}=\\frac{2\\sqrt{3}}{4-m}$ 解得 $AF$。",
        "root_premises": [
            "premise_tri: △ABC 中 ∠BAC = 120°，AB = AC = 4，D 为 BC 中点",
            "premise_rot: 射线 DE 绕 D 顺时针旋转 30° 交射线 CA 于 F，AE = 4AF",
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            _mk_step(
                1, "AD \\perp BC,\\; \\angle B = \\angle C = 30^{\\circ},\\; BD = CD = 2\\sqrt{3}",
                "利用等腰三角形三线合一求底角 30° 与半底长", "ISOSCELES_THREE_IN_ONE",
                ["premise_tri"], "等腰三角形三线合一及含 30° 角直角三角形三边比 1:√3:2", "cnm_137", "等腰三角形的性质",
                "EP.GEOM.ISOSCELES", "120°等腰三角形三线合一", m8,
                ["AB=AC=4，∠BAC=120° ⇒ ∠B=∠C=30°", "D 为中点得 AD⊥BC，AD=2，BD=CD=2√3"],
                ["把 BD 误算成 2 而非 2√3"], "120° 等腰三角形三边比恒为 1:1:√3，底边 BC=4√3，半底 2√3。",
                "Eq(BD, 2*sqrt(3))", ["∠BAC=120°", "BD=CD=2√3"], "BUG_M8_S1", "半底计算错", "把 30° 邻边误当对边算成 2",
                "∠B=30° 所对直角边 AD=AB/2=2，邻边 BD=2√3。", "BD=CD=2√3 是否满足 AD²+BD²=AB²？"
            ),
            _mk_step(
                2, "\\angle EDC = \\angle EDF + \\angle FDC = \\angle B + \\angle BED \\implies \\angle FDC = \\angle BED",
                "利用三角形外角定理与 ∠EDF=∠B=30° 完成一线三等角导角", "EXTERIOR_ANGLE_CHASE",
                ["premise_rot", "step_1"], "三角形外角等于不相邻两内角之和", "cnm_117", "三角形的外角",
                "EP.GEOM.THREE_ANGLES", "30°一线三等角导角", m8,
                ["∠EDC 是 △EBD 的外角，故 ∠EDC = ∠B + ∠BED", "又 ∠EDC = ∠EDF + ∠FDC 且 ∠EDF = ∠B = 30°", "消去 30° 得 ∠FDC = ∠BED"],
                ["看不出 ∠EDF=30° 与底角 ∠B=∠C=30° 构成一线三等角"], "底角 30° 配旋转角 30°，就是标准的 BC 边上一线三 30° 角！",
                "Eq(angle_FDC, angle_BED)", ["∠EDF=∠B=30°", "外角消元"], "BUG_M8_S2", "漏看一线三等角", "强行作辅助线绕远路",
                "圈出 B、D、C 共线上的三个 30° 角。", "是否已写出 ∠FDC = ∠BED？"
            ),
            _mk_step(
                3, "\\triangle EBD \\sim \\triangle DCF \\; (\\text{AA}) \\implies BE \\cdot CF = BD \\cdot CD = 12",
                "由 AA 证相似得定积关系 BE·CF = 12", "SIMILAR_CONSTANT_PRODUCT",
                ["step_1", "step_2"], "两角分别相等的两个三角形相似及对应边成比例", "cnm_271", "相似三角形的判定",
                "EP.GEOM.SIMILARITY", "相似得两边定积", m8,
                ["∠B=∠C=30° 且 ∠BED=∠FDC ⇒ △EBD∽△DCF", "得 BE/CD = BD/CF ⇒ BE·CF = BD·CD = (2√3)² = 12"],
                ["对应边写反成 BE/CF=BD/CD"], "一线三等角夹中点时，两翼斜边/侧边乘积恒等于半底平方！",
                "Eq(BE * CF, 12)", ["△EBD∽△DCF", "BE·CF=12"], "BUG_M8_S3", "乘积常数算错", "把 (2√3)² 错算为 6",
                "(2√3)² = 4 × 3 = 12。", "BE·CF 是否等于 BD²=12？"
            ),
            _mk_step(
                4, "\\text{设 } AF = m \\implies AE = 4m,\\; BE = |4 - 4m|,\\; CF = |4 - m|",
                "设未知数并注意射线 BA、CA 上动点的分段绝对值表达", "RAY_PARAM_CASE_SPLIT",
                ["premise_rot", "step_3"], "射线动点在线段内与延长线上的分类讨论", "cnm_317", "分类讨论思想",
                "EP.ALGEBRA.CASE_SPLIT", "射线动点分类列方程", m8,
                ["设 AF=m (m>0)，则 AE=4m", "当 E、F 在线段内时 BE=4-4m, CF=4-m；在延长线上时取相反数"],
                ["把“射线 BA、CA”误看成“线段 BA、CA”漏掉延长线解"], "审题圈出“射线”二字，必须兼顾在线段上与延长线上两种情形！",
                "Eq(AE, 4*m)", ["射线BA/CA", "分类讨论"], "BUG_M8_S4", "忽略射线延长线", "漏解 E、F 落在延长线上的情形",
                "分别检验 E 在 AB 上(0<m<1)与 E 在 BA 延长线上(m>1)。", "是否区分了线段内与延长线两种情况？"
            ),
            _mk_step(
                5, "(4 - 4m)(4 - m) = 12 \\implies 4m^2 - 20m + 4 = 0 \\implies m = \\frac{5 \\pm \\sqrt{21}}{2}",
                "解一元二次方程并按射线位置条件筛选有效解", "SOLVE_AND_FILTER_ROOTS",
                ["step_3", "step_4"], "一元二次方程求根公式与几何位置范围筛选", "cnm_222", "公式法解一元二次方程",
                "EP.QUAD_EQ.FORMULA", "求根公式与几何检验", m8,
                ["代入 (4-4m)(4-m)=12 展开得 4m²-20m+4=0 即 m²-5m+1=0", "由求根公式得 m=(5±√21)/2，检验与射线位置一致"],
                ["展开 (4-4m)(4-m) 漏掉交叉项 -20m"], "检验两个根：(5-√21)/2≈0.21(均在线段内) 与 (5+√21)/2≈4.79(均在延长线上) 均满足同号乘积为正。",
                "Eq(m**2 - 5*m + 1, 0)", ["m²-5m+1=0", "求根公式"], "BUG_M8_S5", "方程展开符号错", "把 -4m-16m 错合并成 -12m",
                "逐项展开：16 - 4m - 16m + 4m² = 12 ⇒ 4m² - 20m + 4 = 0。", "求得的两根代回 (4-4m)(4-m) 是否均等于 12？"
            ),
        ],
    }

    # 9. 半角旋转模型 (sliced_t29_ex3_sub3)
    m9 = "90°夹45°等腰直角半角旋转截长补短模型"
    dags["sliced_t29_ex3_sub3"] = {
        "question_id": "sliced_t29_ex3_sub3",
        "model_name": m9,
        "standard_solution_latex": "在等腰直角 $\\triangle ABC$ 中求得 $BC=4$，将 $\\triangle AEC$ 绕点 $A$ 逆时针旋转 $90^{\\circ}$ 至 $\\triangle AFB$ 使 $AC$ 与 $AB$ 重合，连接 $DF$，证 $\\triangle FAD\\cong\\triangle EAD$ 得 $DF=DE$，并在 $Rt\\triangle FBD$ 中由勾股定理 $BF^2+BD^2=DF^2$ 解得 $CE$ 及 $AE$。",
        "root_premises": [
            "premise_rt: △ABC 中 ∠BAC = 90°，AB = AC = 2√2",
            "premise_half: D、E 在边 BC 上，∠DAE = 45°，BD = 1",
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            _mk_step(
                1, "BC = \\sqrt{(2\\sqrt{2})^2 + (2\\sqrt{2})^2} = 4,\\; \\angle B = \\angle C = 45^{\\circ}",
                "在等腰直角三角形中求斜边 BC 与底角 45°", "CALC_HYPOTENUSE",
                ["premise_rt"], "等腰直角三角形性质与勾股定理", "cnm_174", "勾股定理",
                "EP.GEOM.PYTHAGORAS", "等腰直角求斜边", m9,
                ["AB=AC=2√2 且 ∠BAC=90°", "斜边 BC = √2·AB = 4，底角 ∠B=∠C=45°"],
                ["把 2√2 的平方算错为 4"], "(2√2)² = 4×2 = 8，故 BC = √(8+8) = 4。",
                "Eq(BC, 4)", ["AB=AC=2√2", "BC=4"], "BUG_M9_S1", "根式平方算错", "误算 (2√2)²=4",
                "系数与根号分别平方：2² × (√2)² = 8。", "BC=4 是否满足 1:1:√2？"
            ),
            _mk_step(
                2, "\\text{将 } \\triangle AEC \\text{ 绕 } A \\text{ 旋转 } 90^{\\circ} \\text{ 至 } \\triangle AFB \\implies BF = CE,\\; AF = AE,\\; \\angle FBA = 45^{\\circ}",
                "半角模型核心构造：绕顶点旋转 90° 拼合两小角", "HALF_ANGLE_ROTATION",
                ["premise_rt", "premise_half", "step_1"], "图形旋转的性质：旋转前后对应边相等、对应角相等", "cnm_245", "旋转的性质",
                "EP.GEOM.HALF_ANGLE", "90°夹45°旋转拼角", m9,
                ["因 AB=AC 且 ∠BAC=90°，把 △AEC 绕 A 旋转 90° 到 △AFB", "得 BF=CE，AF=AE，∠FAB=∠EAC，∠FBA=∠C=45°"],
                ["未想到旋转把分散的 BD、DE、CE 聚入直角三角形"], "见到“90°角内含45°半角+邻边相等”，必旋转外侧三角形拼出45°和90°！",
                "Eq(BF, CE) & Eq(AF, AE)", ["90°夹45°", "旋转△AEC→△AFB"], "BUG_M9_S2", "辅助线不会构造", "原地导角无法建立 BD、DE、CE 关系",
                "半角模型标准口诀：邻边相等夹半角，旋转外翼拼全等。", "旋转后 ∠FBD 是否恰好为 45°+45°=90°？"
            ),
            _mk_step(
                3, "\\angle FAD = \\angle FAB + \\angle BAD = \\angle EAC + \\angle BAD = 90^{\\circ} - 45^{\\circ} = 45^{\\circ} = \\angle DAE",
                "证明拼合角 ∠FAD 等于 45° 从而与 ∠DAE 相等", "HALF_ANGLE_SUM_45",
                ["premise_half", "step_2"], "角的和差与等量代换", "cnm_340", "半角旋转模型",
                "EP.GEOM.HALF_ANGLE", "拼合45°角证等角", m9,
                ["∠BAD + ∠EAC = ∠BAC - ∠DAE = 90° - 45° = 45°", "由旋转 ∠FAB = ∠EAC，故 ∠FAD = ∠FAB + ∠BAD = 45° = ∠DAE"],
                ["漏证 ∠FAD=45° 直接写全等"], "必须清晰写出由 90°-45°=45° 推出 ∠FAD=∠DAE。",
                "Eq(angle_FAD, 45)", ["∠FAD=45°", "半角拼合"], "BUG_M9_S3", "跳步证全等", "未交代 ∠FAD=45° 来源",
                "用 ∠FAB=∠EAC 代换即可得 ∠FAD=90°-45°=45°。", "是否完整写出 ∠FAD=45° 的推导？"
            ),
            _mk_step(
                4, "\\triangle FAD \\cong \\triangle EAD \\; (\\text{SAS}) \\implies DF = DE",
                "运用 SAS 证明拼合三角形全等得线段相等", "SAS_HALF_ANGLE_CONGRUENCE",
                ["step_2", "step_3"], "全等三角形判定定理 SAS 及对应边相等", "cnm_123", "用SAS判定三角形全等",
                "EP.GEOM.HALF_ANGLE", "半角模型SAS全等", m9,
                ["AF=AE，∠FAD=∠EAD=45°，AD=AD（公共边）", "由 SAS 得 △FAD ≅ △EAD，从而 DF = DE"],
                ["错写成 SSA 或遗漏公共边 AD"], "三个条件依次为：旋转等边 AF=AE、45°夹角、公共边 AD。",
                "Eq(DF, DE)", ["SAS全等", "DF=DE"], "BUG_M9_S4", "缺少公共边说明", "只列两条条件就写全等",
                "显式写出公共边 AD=AD 构成严格 SAS。", "全等条件是否严格满足两边及其夹角？"
            ),
            _mk_step(
                5, "\\angle FBD = 90^{\\circ} \\implies BD^2 + CE^2 = DE^2 \\implies 1^2 + x^2 = (3 - x)^2 \\implies x = \\frac{4}{3}",
                "在 Rt△FBD 中建立半角勾股经典关系 BD²+CE²=DE² 并求目标线段", "HALF_ANGLE_PYTHAGORAS_SOLVE",
                ["step_1", "step_2", "step_4"], "勾股定理与一元一次方程求解", "cnm_174", "勾股定理",
                "EP.GEOM.HALF_ANGLE", "BD²+CE²=DE²方程求解", m9,
                ["∠FBD = ∠FBA + ∠ABC = 45°+45° = 90°", "设 CE = BF = x，由 BC=4, BD=1 得 DE = DF = 3-x", "由 1² + x² = (3-x)² 解得 6x = 8 ⇒ x = 4/3，进而由 Rt△ 可算 AE"],
                ["把 DE 错写成 4-x 忘记减去 BD=1"], "记住等腰直角斜边半角黄金结论：BD² + CE² = DE²。",
                "Eq(1**2 + x**2, (3 - x)**2)", ["BD²+CE²=DE²", "x=4/3"], "BUG_M9_S5", "线段总长漏减BD", "把 DE 误表为 4-x",
                "BC=4 由 BD+DE+CE=1+DE+x=4 组成，故 DE=3-x。", "代入 x=4/3 检验 1²+(4/3)²=(5/3)² 是否成立？"
            ),
        ],
    }

    # 10. 一次函数方案选择与最值模型 (sliced_t09_ex18_sub3)
    m10 = "一次函数单调性与整数方案最值模型"
    dags["sliced_t09_ex18_sub3"] = {
        "question_id": "sliced_t09_ex18_sub3",
        "model_name": m10,
        "standard_solution_latex": "设住三人间人数为 $x$，建立总费用一次函数 $y=-50x+7500$；由 $k=-50<0$ 知 $y$ 随 $x$ 增大而减小，结合人数整除约束 $3\\mid x$ 且 $2\\mid(50-x)$ 得 $x_{\\max}=48$，求得最低费用 $5100$ 元（16 间三人间、1 间双人间）。",
        "root_premises": [
            "premise_cost: 总人数 50 人，三人间/双人间折后单价均为 300 元，必须住满",
            "premise_func: 费用一次函数 y = -50x + 7500（x 为住三人间人数）",
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            _mk_step(
                1, "y = 300 \\cdot \\frac{x}{3} + 300 \\cdot \\frac{50 - x}{2} = -50x + 7500",
                "依据折后单价与房间数建立总费用关于 x 的一次函数", "LINEAR_COST_MODEL",
                ["premise_cost", "premise_func"], "一次函数解析式建模与整式化简", "cnm_209", "一次函数的实际应用",
                "EP.FUNC.LINEAR_APP", "方案选择一次函数建模", m10,
                ["折后每间 600×0.5 = 300 元", "三人间 x/3 间，双人间 (50-x)/2 间", "化简得 y = 100x + 150(50-x) = -50x + 7500"],
                ["漏算五折优惠仍按 600 元建模"], "核对单价是否已乘折扣 0.5，再化简合并同类项。",
                "Eq(y, -50*x + 7500)", ["五折300元", "y=-50x+7500"], "BUG_M10_S1", "漏乘折扣", "直接用原价600元导致费用翻倍",
                "审题圈画“五折优惠”，每间单价 300 元。", "x=0 时全住双人间 25×300=7500 是否吻合？"
            ),
            _mk_step(
                2, "k = -50 < 0 \\implies y \\text{ 随 } x \\text{ 的增大而减小}",
                "由一次项系数 k<0 判定函数单调递减", "LINEAR_MONOTONICITY",
                ["step_1"], "一次函数 y=kx+b 当 k<0 时 y 随 x 增大而减小", "cnm_203", "一次函数的增减性",
                "EP.FUNC.LINEAR_MONO", "k正负判定最值端点", m10,
                ["识别解析式斜率系数 k = -50 < 0", "要使费用 y 最低，必须使自变量 x 取最大允许值"],
                ["把 k<0 误判成 x 越小费用越低"], "口诀：k 负递减，求最小找最大 x。",
                "k < 0", ["k=-50<0", "x最大则y最小"], "BUG_M10_S2", "增减性方向反", "取 x 最小值求最低费用",
                "代入 x=0(y=7500) 和 x=6(y=7200) 直观核对递减趋势。", "k=-50<0 对应的最低费用是在 x 最大处吗？"
            ),
            _mk_step(
                3, "\\frac{x}{3} \\in \\mathbb{Z}_{\\ge 0},\\; \\frac{50 - x}{2} \\in \\mathbb{Z}_{\\ge 0} \\implies x \\text{ 为 } 6 \\text{ 的倍数且 } 0 \\le x \\le 50",
                "结合“房间必须住满”建立整数整除约束", "INTEGER_DIVISIBILITY_CONSTRAINT",
                ["premise_cost"], "实际问题中房间数必须为非负整数", "cnm_049", "方案选择问题",
                "EP.FUNC.LINEAR_APP", "整数约束求可行域", m10,
                ["三人间数 x/3 为整数 ⇒ 3 整除 x", "双人间数 (50-x)/2 为整数 ⇒ x 为偶数", "故 x 必须同时是 2 和 3 的倍数即 6 的倍数"],
                ["忽略整除条件直接令 x=50 算出非整数房间"], "实际方案题最值往往卡在“整数解”约束上，不能直接代端点 50！",
                "Eq(Mod(x, 6), 0)", ["住满整数解", "x为6的倍数"], "BUG_M10_S3", "忽略整数房间约束", "直接取 x=50 得 50/3 间房",
                "同时满足 3|x 与 2|(50-x) 意味着 x 必须是 6 的倍数。", "x=48 时 48/3 与 (50-48)/2 是否均为整数？"
            ),
            _mk_step(
                4, "x_{\\max} = 48 \\implies y_{\\min} = -50 \\times 48 + 7500 = 5100",
                "取不超过 50 的最大 6 的倍数 x=48 代入求最低费用", "EVAL_OPTIMAL_POINT",
                ["step_2", "step_3"], "单调函数在离散可行域端点取得最值", "cnm_209", "一次函数的实际应用",
                "EP.FUNC.LINEAR_APP", "代入最优整数解求值", m10,
                ["不超过 50 的最大 6 的倍数为 x = 48", "代入 y = -50×48 + 7500 = -2400 + 7500 = 5100 元"],
                ["算错 50×48=2400"], "检验房间费用：16×300 + 1×300 = 17×300 = 5100 元。",
                "Eq(-50*48 + 7500, 5100)", ["x=48", "y_min=5100"], "BUG_M10_S4", "计算错误", "7500-2400 算错",
                "用总房数 17 间 × 300 元 = 5100 元交叉验算。", "16×3 + 1×2 是否正好等于 50 人？"
            ),
            _mk_step(
                5, "5100 < 6300 \\implies \\text{6300元非最低；最优方案：16间三人间、1间双人间，最低5100元}",
                "与题目给定 6300 元对比并完整作答最优方案", "COMPARE_AND_CONCLUDE",
                ["step_4"], "方案比较与规范应用题作答", "cnm_049", "方案选择问题",
                "EP.FUNC.LINEAR_APP", "方案结论规范收尾", m10,
                ["比较 5100 < 6300，回答“不是最低”", "写出具体房间配置：三人间 16 间，双人间 1 间，最低费用 5100 元"],
                ["只算出 5100 元漏写“是否最低”判断与具体房间数"], "应用题收尾三件套：是否判断 + 具体方案 + 最终费用。",
                "5100 < 6300", ["5100<6300", "16间+1间"], "BUG_M10_S5", "答非所问漏项", "只答5100元未写租房方案",
                "回头逐字核对设问的三个子要求是否全部回应。", "是否完整回应了判断、方案和费用三项？"
            ),
        ],
    }

    # 11. 平行与全等线段转化模型 (mother_hb_p062)
    m11 = "平行线导角与全等三角形共线线段转化模型"
    dags["mother_hb_p062"] = {
        "question_id": "mother_hb_p062",
        "model_name": m11,
        "standard_solution_latex": "由 $AB\\parallel DE$ 得 $\\angle B=\\angle E$，结合 $\\angle A=\\angle D$、$AC=DF$ 由 AAS 证 $\\triangle ABC\\cong\\triangle DEF$ 得 $BC=EF$；两边同减公共线段 $FC$ 得 $BF=EC=4$，故 $BE=BF+FC+EC=4+3+4=11$。",
        "root_premises": [
            "premise_para: 点 B、F、C、E 共线，AB ∥ DE，AC = DF，∠A = ∠D",
            "premise_len: BF = 4，FC = 3",
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            _mk_step(
                1, "AB \\parallel DE \\implies \\angle B = \\angle E",
                "由平行线性质转化得到对应等角", "PARALLEL_ANGLE_TRANSFER",
                ["premise_para"], "两直线平行，内错角（或同位角）相等", "cnm_069", "平行线的性质",
                "EP.GEOM.PARALLEL", "平行线定等角", m11,
                ["由 AB∥DE 且 B、F、C、E 共线", "直接得对应角 ∠B = ∠E"],
                ["把平行线判定与性质逻辑写反"], "由已知平行推角相等，依据必为“平行线的性质”。",
                "Eq(angle_B, angle_E)", ["AB∥DE", "∠B=∠E"], "BUG_M11_S1", "定理因果倒置", "错写成内错角相等两直线平行",
                "已知平行推角等用性质，已知角等推平行用判定。", "是否明确引用平行线的性质？"
            ),
            _mk_step(
                2, "\\triangle ABC \\cong \\triangle DEF \\; (\\text{AAS})",
                "联合两组等角与一组对边相等用 AAS 证全等", "AAS_CONGRUENCE",
                ["premise_para", "step_1"], "全等三角形判定定理 AAS", "cnm_124", "用ASA或AAS判定三角形全等",
                "EP.GEOM.CONGRUENCE", "AAS证全等", m11,
                ["在 △ABC 与 △DEF 中：∠B=∠E，∠A=∠D，AC=DF", "符合两角及其中一角对边相等（AAS），故 △ABC ≅ △DEF"],
                ["把 AAS 误写为 ASA"], "AC 是 ∠B 的对边而非 ∠A、∠B 夹边，故为 AAS。",
                "True", ["∠B=∠E,∠A=∠D,AC=DF", "AAS"], "BUG_M11_S2", "AAS与ASA混淆", "未区分夹边与对边",
                "看边 AC 是否夹在 ∠A 和 ∠B 之间：否，故为 AAS。", "AC 是否是 ∠B 的对边（AAS）？"
            ),
            _mk_step(
                3, "BC = EF", "由全等三角形对应边相等提取底边等量", "CONGRUENT_CORR_SIDE",
                ["step_2"], "全等三角形的对应边相等", "cnm_121", "全等三角形的性质",
                "EP.GEOM.CONGRUENCE", "全等性质转移线段", m11,
                ["由 △ABC ≅ △DEF 得对应边 BC = EF"],
                ["找错对应边写成 BC=DE"], "按 △ABC ≅ △DEF 字母第 2、3 位对齐：BC ↔ EF。",
                "Eq(BC, EF)", ["对应边", "BC=EF"], "BUG_M11_S3", "对应边错位", "把 BC 对应到 DF",
                "按全等式字母位置一一对应：B↔E, C↔F ⇒ BC=EF。", "BC 与 EF 在全等式中位置是否一致？"
            ),
            _mk_step(
                4, "BF + FC = EC + FC \\implies BF = EC = 4",
                "同减共线公共段 FC 得对称外段相等", "COMMON_SEGMENT_SUBTRACT",
                ["premise_len", "step_3"], "等式性质：等量同时减去公共线段 FC 仍相等", "cnm_121", "全等三角形的性质",
                "EP.GEOM.SEGMENT", "共线公共段加减转化", m11,
                ["BC = BF + FC，EF = EC + FC", "由 BC = EF 两边同减 FC 得 BF = EC = 4"],
                ["漏减公共段误把 EC 当成 BC=7"], "共线四点 B-F-C-E 上重叠段 FC 必用“同加同减公共段”法。",
                "Eq(EC, 4)", ["公共段FC", "BF=EC=4"], "BUG_M11_S4", "公共段重复计数", "误算 EC=BF+FC=7",
                "画数轴顺序标 B-F-C-E，显然 BF=BC-FC=EF-FC=EC=4。", "B、F、C、E 的共线顺序是否与减法一致？"
            ),
            _mk_step(
                5, "BE = BF + FC + EC = 4 + 3 + 4 = 11",
                "将三段不重叠共线子段相加求全长 BE", "SUM_COLLINEAR_SEGMENTS",
                ["premise_len", "step_4"], "共线线段和差运算法则", "cnm_121", "全等三角形的性质",
                "EP.GEOM.SEGMENT", "共线总长求和", m11,
                ["BE = BF + FC + EC", "代入 BF=4, FC=3, EC=4 得 BE = 11"],
                ["重复加上 FC 算成 7+7=14"], "也可验算 BE = BC + EF - FC = 7 + 7 - 3 = 11。",
                "Eq(4 + 3 + 4, 11)", ["4+3+4=11", "双法验算"], "BUG_M11_S5", "重叠段多加一次", "直接算 BC+EF=14 忘记减 FC",
                "用三段不重叠拼接 BF+FC+EC=4+3+4=11 杜绝重算。", "BC+EF-FC 是否也等于 11？"
            ),
        ],
    }

    # 12. 胡不归加权最短路径模型 (sliced_mc_hbg_e1_1)
    m12 = "胡不归折线加权最短路径与垂线段最短模型"
    dags["sliced_mc_hbg_e1_1"] = {
        "question_id": "sliced_mc_hbg_e1_1",
        "model_name": m12,
        "standard_solution_latex": "针对 $\\frac{1}{2}PA + PB$（动点 $P$ 在 $x$ 轴上），在 $x$ 轴另一侧过定点 $A(3,0)$ 作射线 $AC$ 使 $\\angle OAC=30^{\\circ}$，过 $P$ 作 $PH\\perp AC$ 得 $PH=\\frac{1}{2}PA$；由垂线段最短知当 $B、P、H$ 共线且 $BH\\perp AC$ 时最小，进而求出 $P$ 点坐标与最小值。",
        "root_premises": [
            "premise_line: 直线 y = x - 3 交 x 轴于 A(3,0)，交 y 轴于 B(0,-3)",
            "premise_obj: 动点 P 在 x 轴上，求 (1/2)PA + PB 的最小值及 P 坐标",
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            _mk_step(
                1, "A(3, 0),\\; B(0, -3),\\; OA = OB = 3",
                "求直线与坐标轴两交点坐标及直角边长", "AXIS_INTERCEPTS",
                ["premise_line"], "一次函数与坐标轴交点求法（令 y=0 与 x=0）", "cnm_202", "一次函数的图象与性质",
                "EP.FUNC.LINEAR_INTERCEPT", "求直线截距点坐标", m12,
                ["令 y=0 得 x=3 ⇒ A(3,0)；令 x=0 得 y=-3 ⇒ B(0,-3)", "得 OA = OB = 3，△OAB 为等腰直角三角形"],
                ["把 B 点纵坐标负号漏掉写成 (0,3)"], "求截距务必代入原式验算坐标符号。",
                "Eq(OA, 3) & Eq(OB, 3)", ["A(3,0)", "B(0,-3)"], "BUG_M12_S1", "截距符号漏负号", "误标 B(0,3)",
                "x=0 代入 y=x-3 得 y=-3，故 B 在 y 轴负半轴。", "A(3,0) 与 B(0,-3) 是否都在 y=x-3 上？"
            ),
            _mk_step(
                2, "\\sin 30^{\\circ} = \\frac{1}{2} \\implies \\text{过 } A \\text{ 在 } x \\text{ 轴上方作射线 } AC \\text{ 使 } \\angle OAC = 30^{\\circ}",
                "将加权系数 k=1/2 转化为特殊角 sin30° 构造辅助射线", "HU_BU_GUI_RAY",
                ["premise_obj", "step_1"], "锐角三角函数 sin30° = 1/2 及胡不归模型构造法", "cnm_277", "特殊角的三角函数值",
                "EP.GEOM.HU_BU_GUI", "系数转正弦构造射线", m12,
                ["系数 1/2 满足 0 < k < 1，对应 sin30° = 1/2", "因 B 在 x 轴下方，在 x 轴上方过 A 作 ∠OAC=30° 射线 AC 使 B 与 AC 分居 x 轴两侧"],
                ["把射线 AC 画在和 B 同侧导致无法三点共线拉直"], "口诀：系数化正弦，射线画异侧！",
                "Eq(sin(pi/6), Rational(1, 2))", ["k=1/2=sin30°", "异侧射线AC"], "BUG_M12_S2", "射线画在同侧", "把 AC 画在 x 轴下方导致折线无法拉直",
                "检查 B 点与射线 AC 是否分居动点直线（x 轴）两侧。", "射线 AC 与点 B 是否分居 x 轴两侧？"
            ),
            _mk_step(
                3, "\\text{作 } PH \\perp AC \\text{ 于 } H \\implies PH = PA \\cdot \\sin 30^{\\circ} = \\frac{1}{2}PA",
                "作垂线将加权线段 (1/2)PA 等价转化为无权垂线段 PH", "WEIGHTED_TO_PERP_SEG",
                ["step_2"], "直角三角形中 30° 角所对直角边等于斜边的一半", "cnm_140", "含30°角的直角三角形的性质",
                "EP.GEOM.HU_BU_GUI", "加权段化为垂线段", m12,
                ["在 Rt△PAH 中，∠PAH = 30°", "得 PH = (1/2)PA，原式转化为 PB + PH"],
                ["误把 PA 当直角边而非斜边"], "垂足 H 处为直角，故 PA 恒为 Rt△PAH 斜边。",
                "Eq(PH, PA / 2)", ["Rt△PAH", "PH=PA/2"], "BUG_M12_S3", "斜边直角边颠倒", "错写成 PA=PH/2",
                "∠PHA=90° 对边为 PA，故 PH = PA·sin30° = PA/2。", "转化后原目标是否彻底消去了 1/2 系数？"
            ),
            _mk_step(
                4, "PB + PH \\ge BH_{\\perp} \\quad (B, P, H \\text{ 共线且 } BH \\perp AC)",
                "应用“垂线段最短”锁定三点共线最小位置", "PERP_SHORTEST_ALIGN",
                ["step_3"], "垂线段最短公理：直线外一点到直线上各点连线中垂线段最短", "cnm_065", "垂线段最短",
                "EP.GEOM.HU_BU_GUI", "垂线段最短化折为直", m12,
                ["过定点 B 作 BH ⊥ AC 交 x 轴于 P", "此时 B、P、H 共线且 BH ⊥ AC，PB + PH 取得最小值 BH"],
                ["未检查交点 P 是否落在线段 OA 射线有效范围内"], "画图核实垂线 BH 确实与 x 轴相交于合理位置 P。",
                "PB + PH >= BH", ["B、P、H共线", "垂线段最短"], "BUG_M12_S4", "未验证P点位置", "垂足方向错导致 P 落在负半轴外",
                "因 ∠OAC=30° 且 B 在 y 轴负半轴，BH 必交 x 轴正半轴。", "当 BH⊥AC 时 P 是否在 x 轴正半轴？"
            ),
            _mk_step(
                5, "\\angle OBP = 30^{\\circ} \\implies OP = OB \\cdot \\tan 30^{\\circ} = \\sqrt{3},\\; P(\\sqrt{3}, 0),\\; BH = \\frac{3 + 3\\sqrt{3}}{2}",
                "在含 30° 的直角三角形中解出动点 P 坐标与最短距离 BH", "SOLVE_MIN_AND_COORD",
                ["step_1", "step_4"], "解直角三角形与 30° 特殊角三角函数计算", "cnm_278", "解直角三角形",
                "EP.GEOM.HU_BU_GUI", "解直角三角形求坐标与最值", m12,
                ["在 Rt△BOP 中由互余导角得 ∠OBP = ∠OAC = 30°", "OP = 3·tan30° = √3 ⇒ P(√3, 0)，BP = 2√3", "AP = 3 - √3 ⇒ PH = (3-√3)/2，故最小值 BH = 2√3 + (3-√3)/2 = (3+3√3)/2"],
                ["把 tan30° 误记为 √3 导致 OP 算成 3√3"], "口诀：tan30°=√3/3，且 OP < OA=3（√3 < 3 合理）。",
                "Eq(OP, sqrt(3)) & Eq(BH, (3 + 3*sqrt(3))/2)", ["P(√3,0)", "BH=(3+3√3)/2"], "BUG_M12_S5", "tan30°记错", "把 OP 错算成 3√3 超过 OA=3",
                "核对 P(√3,0) 横坐标 √3≈1.732 < 3，确实落在线段 OA 内。", "最小值 (3+3√3)/2 是否严格小于 A 点特值 3√2？"
            ),
        ],
    }

    # 将步骤中的 premise_* 短键精确展开为对应 root_premises 完整字符串，满足 StepDAG.validate_topology() 严格匹配
    for dag in dags.values():
        prem_map = {}
        for rp in dag["root_premises"]:
            key = rp.split(":", 1)[0].strip()
            prem_map[key] = rp
        for st in dag["steps"]:
            st["premises"] = [prem_map.get(p, p) for p in st["premises"]]

    return dags


def validate_all_dags(dags: Dict[str, Dict[str, Any]], topic_ids: set, schema: dict) -> None:
    top_allowed = set(schema["properties"].keys())
    top_req = set(schema["required"])
    step_schema = schema["properties"]["steps"]["items"]
    step_allowed = set(step_schema["properties"].keys())
    step_req = set(step_schema["required"])

    for qid, raw in dags.items():
        # Schema 顶层检查
        missing = top_req - set(raw.keys())
        extra = set(raw.keys()) - top_allowed
        if missing or extra:
            raise SystemExit(f"[StepDAG Schema失败] {qid}: missing={missing}, extra={extra}")

        # Pydantic + 拓扑无环检查
        dag_obj = StepDAG(**raw)
        ok, err = dag_obj.validate_topology()
        if not ok:
            raise SystemExit(f"[StepDAG 拓扑失败] {qid}: {err}")
        if len(dag_obj.steps) < 5:
            raise SystemExit(f"[StepDAG 步骤不足] {qid}: 仅 {len(dag_obj.steps)} 步")

        # 逐步骤校验
        for st in raw["steps"]:
            sm = step_req - set(st.keys())
            se = set(st.keys()) - step_allowed
            if sm or se:
                raise SystemExit(f"[StepDAG Step Schema失败] {qid}.{st.get('step_id')}: missing={sm}, extra={se}")
            kpid = st["knowledge_point_id"]
            if kpid not in topic_ids:
                raise SystemExit(f"[StepDAG 知识点无效] {qid}.{st['step_id']}: {kpid} 不在 topics.json 中")

        # 课标超纲词 & 零 MOD_/model_ 检查（只扫字段值，不扫 JSON 键名如 model_name）
        def iter_str_values(obj):
            if isinstance(obj, str):
                yield obj
            elif isinstance(obj, list):
                for item in obj:
                    yield from iter_str_values(item)
            elif isinstance(obj, dict):
                for v in obj.values():
                    yield from iter_str_values(v)

        all_vals = "\n".join(iter_str_values(raw))
        if "MOD_" in all_vals or "model_" in all_vals:
            raise SystemExit(f"[StepDAG 代号泄露] {qid} 字段值包含 MOD_ 或 model_")
        for fw in FORBIDDEN_WORDS:
            if fw in all_vals:
                raise SystemExit(f"[StepDAG 超纲词拦截] {qid} 含超纲词 {fw}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="扩展 12 大高频中考压轴母题 StepDAG (13 -> 25)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="仅校验，不写盘")
    g.add_argument("--write", action="store_true", help="合并写回 data/step_dags.json")
    args = ap.parse_args(argv)

    with open(DAGS_PATH, "r", encoding="utf-8") as fh:
        orig_doc = json.load(fh)
    with open(TOPICS_PATH, "r", encoding="utf-8") as fh:
        topic_ids = {t["id"] for t in json.load(fh) if isinstance(t, dict) and "id" in t}
    with open(SCHEMA_PATH, "r", encoding="utf-8") as fh:
        schema = json.load(fh)

    orig_dags = orig_doc.get("dags", {})
    required_base = ["T06", "T08", "T16", "T19", "T20", "T21", "T22", "T23", "T24", "T25", "T26", "T27", "T28"]
    for rq in required_base:
        if rq not in orig_dags:
            raise SystemExit(f"[错误] 原 step_dags.json 缺少基线错题 {rq}")

    new_dags = build_12_mother_dags()
    # 先单独严格校验新增 12 道压轴母题
    validate_all_dags(new_dags, topic_ids, schema)

    merged = {}
    for rq in required_base:
        merged[rq] = orig_dags[rq]
    for k, v in orig_dags.items():
        if k not in merged:
            merged[k] = v
    for k, v in new_dags.items():
        merged[k] = v

    # 全量 25 道拓扑再检
    for qid, raw in merged.items():
        ok, err = StepDAG(**raw).validate_topology()
        if not ok:
            raise SystemExit(f"[全量拓扑失败] {qid}: {err}")

    print(
        f"[StepDAG] 校验通过：原基线 {len(required_base)} 题完整保留 + 新增高频压轴母题 {len(new_dags)} 题 = 共 {len(merged)} 题"
    )
    if not args.write:
        return 0

    out_doc = {
        "version": "2.0.0",
        "description": "中考数学重点题型步骤级因果推演有向无环图 (StepDAG) 数据集 - 全卷13题 + 12大高频中考压轴母题（共25题全覆盖）",
        "dags": merged,
    }
    tmp = DAGS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out_doc, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, DAGS_PATH)
    print(f"[写入] {DAGS_PATH}（共 {len(merged)} 道 StepDAG）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
