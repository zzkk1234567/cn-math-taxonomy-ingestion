#!/usr/bin/env python3
"""draft-nodes-ingestion 任务 7.5：cnm_328–cnm_331 共 16 题（每节点 q1–q4）。

节点与 draft_id：
  cnm_328  draft_G13b   点与圆的最值
  cnm_329  draft_192c   折叠后的相似与全等综合
  cnm_330  draft_G6a    类比探究：由特殊到一般
  cnm_331  draft_G5a    测量方案的数学建模

约定：
- 本文件只放题目数据和本批的一张配图（cnm_328_q1）。共用辅助在 ing_figs.py。
- 题目不写 id / topicId，由 ing_build.py 按 Id_Map 填写。
- 难度与题型：每节点 q1 standard numeric、q2 basic choice（330、329、328）或 basic numeric（331）、
  q3 standard numeric、q4 advanced numeric。概念类 choice 不写 verify。
- q1 与 diagnostic_question 的对应：prompt 以 diagnostic_question.question 原文开头；
  330_q1 追加了格式说明，写 fixed_from_source。
- 几何 numeric 题（328、329、330、331）都带 shown，每条算式的文字都是 explanation 的子串。
- 配图只用于 328_q1，图中的数值由 _fig_328 里的 expect 断言。题干文字已完整，不依赖图。
"""
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ing_figs import build, expect, near, line, circ, text, edge, hidden  # noqa: E402


def _fig_328():
    """328_q1 配图：⊙O 半径 3，OA = 7，P 为圆上一点（不是最近点，图中不给出答案）。

    模型单位 1 = 10 像素，O 在 (100, 100)，A 在 OA 方向上。每个条件都用 expect 断言。
    """
    s = 10.0
    r = 3.0
    d_oa = 7.0
    O = (100.0, 100.0)
    A = (O[0] + d_oa * s, O[1])
    ang = math.radians(120)
    P = (O[0] + r * s * math.cos(ang), O[1] - r * s * math.sin(ang))

    near(math.hypot(P[0] - O[0], P[1] - O[1]) / s, r, 1e-9, "328 图：OP 应等于半径")
    near(math.hypot(A[0] - O[0], A[1] - O[1]) / s, d_oa, 1e-9, "328 图：OA 应为 7")
    expect(math.hypot(A[0] - O[0], A[1] - O[1]) / s > r, "328 图：A 应在圆外")

    parts = [
        circ(O[0], O[1], r * s, edge(2.6)),
        line(O, A, hidden(2.0)),
        line(A, P, edge(2.2)),
        text(O[0] - 8, O[1] + 18, "O", 16, "end"),
        text(A[0] + 8, A[1] + 18, "A", 16, "start"),
        text(P[0] - 10, P[1] - 6, "P", 16, "end"),
    ]
    return build(240, 200, parts, where="cnm_328_q1 配图")


QUESTIONS = {
    # ------------------------------------------------------------------ cnm_328（draft_G13b）
    "draft_G13b": [
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "⊙O 的半径为 3，点 A 到圆心 O 的距离 OA=7。点 P 在圆上运动，求 AP 的最小值。",
            "answer": "4",
            "explanation": "P 在线段 OA 上时 AP 最短，此时 AP = OA − 半径 = 7 − 3 = 4。",
            "verify": "7 - 3",
            "shown": [("7 - 3", "AP = OA − 半径 = 7 − 3 = 4")],
            "figure": _fig_328(),
        },
        {
            "difficulty": "basic",
            "type": "choice",
            "prompt": "⊙O 的半径为 2，点 A 在 ⊙O 外，点 P 在 ⊙O 上运动。当线段 AP 分别取最大值和最小值时，关于点 P 的位置，下列说法哪一个正确？",
            "choices": [
                {"key": "A", "text": "两个位置都在直线 OA 上"},
                {"key": "B", "text": "两个位置都在线段 OA 的垂直平分线上"},
                {"key": "C", "text": "两个位置都在过 O 且与 OA 垂直的直线上"},
                {"key": "D", "text": "两个位置都在以 A 为圆心的圆上"},
            ],
            "answer": "A",
            "explanation": "AP 最小时 P 在线段 OA 上，AP 最大时 P 在射线 AO 上 O 的另一侧，两个位置都在直线 OA 上。"
                           "B、C、D 的说法都与这两个位置不符。",
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "⊙O 的半径为 2，点 A 到圆心的距离为 6，点 P 在 ⊙O 上运动，求线段 AP 长度的最大值。",
            "answer": "8",
            "explanation": "P 落在射线 AO 上 O 的另一侧时 AP 最长，此时 AP = OA + 半径 = 6 + 2 = 8。",
            "verify": "6 + 2",
            "shown": [("6 + 2", "AP = OA + 半径 = 6 + 2 = 8")],
        },
        {
            "difficulty": "advanced",
            "type": "numeric",
            "prompt": "线段 AB=10，M 为 AB 的中点。点 C 满足 CM=12 且 CM⊥AB。点 P 满足 ∠APB=90°，求线段 CP 长度的最小值。",
            "answer": "7",
            "explanation": "∠APB=90° 说明 P 在以 M 为圆心、AB 为直径的圆上，半径为 10 ÷ 2 = 5。"
                           "CP 最短时 P 落在线段 CM 上，此时 CP 的最小值 = CM − 半径 = 12 − 5 = 7。",
            "verify": "12 - Fraction(10, 2)",
            "shown": [("12 - Fraction(10, 2)", "CP 的最小值 = CM − 半径 = 12 − 5 = 7")],
        },
    ],
    # ------------------------------------------------------------------ cnm_329（draft_192c）
    "draft_192c": [
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "矩形 ABCD 中 AB=6，BC=8。沿 AF 折叠，使点 B 落在对角线 AC 上的点 E 处，折痕交 BC 于 F。求 BF 的长。",
            "answer": "3",
            "explanation": "AC = √(6² + 8²) = 10，折叠后 AE = AB = 6，所以 EC = 10 − 6 = 4。由折叠 FE = FB，且 ∠FEC = 90°。"
                           "设 BF = x，则 FC = 8 − x，在 Rt△FEC 中 (8 − x)² = x² + 4²，解得 x = 3。"
                           "也就是 BF = (BC² − EC²) ÷ (2 × BC) = (8² − 4²) ÷ (2 × 8) = 3。",
            "verify": "Fraction(8**2-(isqrt(6**2+8**2)-6)**2, 2*8)",
            "shown": [("Fraction(8**2-4**2, 2*8)", "BF = (BC² − EC²) ÷ (2 × BC) = (8² − 4²) ÷ (2 × 8) = 3")],
        },
        {
            "difficulty": "basic",
            "type": "choice",
            "prompt": "矩形 ABCD 中，沿 AF 折叠使点 B 落在对角线 AC 上的点 E 处，折痕交 BC 于 F。下列哪一对三角形一定相似？",
            "choices": [
                {"key": "A", "text": "△ECF 与 △ABC"},
                {"key": "B", "text": "△ECF 与 △ABE"},
                {"key": "C", "text": "△AEF 与 △ACD"},
                {"key": "D", "text": "△ABF 与 △ACD"},
            ],
            "answer": "A",
            "explanation": "由折叠可知 ∠AEF = ∠B = 90°，所以 ∠FEC = 90°。△ECF 与 △ABC 都有一个直角，且 ∠C 为公共角，"
                           "因此 △ECF ∽ △ABC。另外三组三角形在一般情形下都不相似。",
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "在 Rt△ABC 中，∠C=90°，AC=6，BC=8。点 D 在 AB 上且 AD = AB ÷ 2，过 D 作 DE⊥AC，垂足为 E。求 DE 的长。",
            "answer": "4",
            "explanation": "DE⊥AC、BC⊥AC，所以 DE∥BC，△ADE ∽ △ABC。AB = √(6² + 8²) = 10，AD = 5，"
                           "相似比为 AD : AB = 1 : 2，所以 DE = BC ÷ 2 = 8 ÷ 2 = 4。",
            "verify": "Fraction(8, 2)",
            "shown": [("Fraction(8, 2)", "DE = BC ÷ 2 = 8 ÷ 2 = 4")],
        },
        {
            "difficulty": "advanced",
            "type": "numeric",
            "prompt": "矩形 ABCD 中 AB=8，BC=6。沿 AF 折叠，使点 B 落在对角线 AC 上的点 E 处，折痕交 BC 于 F。求 △CEF 的周长。",
            "answer": "8",
            "explanation": "AC = √(8² + 6²) = 10，AE = AB = 8，所以 EC = 10 − 8 = 2。折叠后 FE = FB，"
                           "因此 FE + FC = FB + FC = BC = 6。△CEF 的周长 = EC + (FE + FC) = EC + BC = 2 + 6 = 8。",
            "verify": "(isqrt(8**2+6**2)-8) + 6",
            "shown": [("(isqrt(8**2+6**2)-8) + 6", "周长 = EC + (FE + FC) = EC + BC = 2 + 6 = 8")],
        },
    ],
    # ------------------------------------------------------------------ cnm_330（draft_G6a）
    "draft_G6a": [
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "菱形 ABCD 中 ∠ABC=60°，较短的对角线与边长的比是多少？把这个比写成比值（如 2、1/2）。",
            "answer": "1",
            "explanation": "AB = BC，∠ABC = 60°，所以 △ABC 是等边三角形，AC = AB。较短对角线 AC 与边长之比为 "
                           "AC : AB = 2sin30° = 2 × 1/2 = 1。",
            "verify": "2*sin(radians(30))",
            "shown": [("2*sin(radians(30))", "AC : AB = 2sin30° = 2 × 1/2 = 1")],
            "fixed_from_source": "原题没有给出答题格式，补充了“把这个比写成比值”的说明，答案不变",
        },
        {
            "difficulty": "basic",
            "type": "choice",
            "prompt": "把正方形 ABCD 的条件换成菱形 ABCD（∠ABC=60°），下列结论哪一个仍一定成立？",
            "choices": [
                {"key": "A", "text": "∠ABC = 90°"},
                {"key": "B", "text": "AB = BC"},
                {"key": "C", "text": "AC = BD"},
                {"key": "D", "text": "AC ⊥ AB"},
            ],
            "answer": "B",
            "explanation": "菱形的四条边都相等，所以 AB = BC 仍然成立。∠ABC 已变为 60°，不再是直角；"
                           "对角线 AC = AB，BD = √3·AB，两者不相等；∠CAB = 60°，AC 与 AB 不垂直。",
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "菱形 ABCD 的周长为 24，∠ABC=60°，求较短对角线 AC 的长。",
            "answer": "6",
            "explanation": "菱形四条边相等，AB = 24 ÷ 4 = 6。由 ∠ABC = 60° 得 △ABC 为等边三角形，所以 AC = AB = 6。",
            "verify": "Fraction(24, 4)",
            "shown": [("Fraction(24, 4)", "AB = 24 ÷ 4 = 6")],
        },
        {
            "difficulty": "advanced",
            "type": "numeric",
            "prompt": "菱形 ABCD 中 ∠ABC=60°，AB=10。E 是 BC 的中点，求线段 AE 长度的平方。",
            "answer": "75",
            "explanation": "在 △ABE 中，BE = BC ÷ 2 = 5，∠ABE = ∠ABC = 60°。由余弦定理 "
                           "AE² = AB² + BE² − 2·AB·BE·cos60° = 100 + 25 − 50 = 75。",
            "verify": "10**2 + 5**2 - 2*10*5*Fraction(1,2)",
            "shown": [("10**2 + 5**2 - 2*10*5*Fraction(1,2)", "AE² = AB² + BE² − 2·AB·BE·cos60° = 100 + 25 − 50 = 75")],
        },
    ],
    # ------------------------------------------------------------------ cnm_331（draft_G5a）
    "draft_G5a": [
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "在距树底 20 m 处测得树顶的仰角为 45°，测量者眼睛离地 1.5 m。求树高。",
            "answer": "21.5",
            "accept": ["21.5 m"],
            "explanation": "树高 = 20 × tan45° + 1.5 = 20 × 1 + 1.5 = 21.5 m，即树顶相对眼睛高 20 m，加上眼睛离地的 1.5 m。",
            "verify": "20*tan(radians(45)) + 1.5",
            "shown": [("20*tan(radians(45)) + 1.5", "树高 = 20 × tan45° + 1.5 = 20 × 1 + 1.5 = 21.5")],
        },
        {
            "difficulty": "basic",
            "type": "numeric",
            "prompt": "一座楼房 AC 垂直于地面，从楼顶 A 处测得地面上一点 B 的俯角为 45°，B 到楼底 C 的水平距离为 18 m。求楼高 AC（单位 m）。",
            "answer": "18",
            "explanation": "俯角与仰角相等，所以 ∠ABC = 45°。在 Rt△ABC 中 AC = BC × tan45° = 18 × 1 = 18，楼高为 18 m。",
            "verify": "18*tan(radians(45))",
            "shown": [("18*tan(radians(45))", "AC = BC × tan45° = 18 × 1 = 18")],
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "河对岸一棵树的树底为 C。在本岸取点 A、B，AB 沿河岸，且 AC 与 AB 垂直。沿岸测得 AB=16 m，在 B 处测得 ∠ABC 的正切值为 3/4。求河宽 AC（单位 m）。",
            "answer": "12",
            "explanation": "在 Rt△ABC 中 ∠CAB = 90°，所以 AC = AB × tan∠ABC = 16 × 3/4 = 12 m。",
            "verify": "16*Fraction(3,4)",
            "shown": [("16*Fraction(3,4)", "AC = AB × tan∠ABC = 16 × 3/4 = 12")],
        },
        {
            "difficulty": "advanced",
            "type": "numeric",
            "prompt": "阳光下某一时刻，一根 2 m 高的标杆竖直立在平地上，其影长为 1.6 m；旗杆竖直立在同一片平地上，影长为 12 m。求旗杆的高度（单位 m）。",
            "answer": "15",
            "explanation": "同一时刻太阳光线平行，物高与影长成正比，所以旗杆高 = 2 × 12 ÷ 1.6 = 15 m。",
            "verify": "Fraction(2*12)/Fraction(16,10)",
            "shown": [("Fraction(2*12)/Fraction(16,10)", "旗杆高 = 2 × 12 ÷ 1.6 = 15")],
        },
    ],
}
