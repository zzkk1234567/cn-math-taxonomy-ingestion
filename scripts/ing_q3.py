#!/usr/bin/env python3
"""draft-nodes-ingestion 任务 7.4：cnm_324–cnm_327 共 16 题（每节点 q1–q4）。

节点与 draft_id：
  cnm_324  draft_G1b   新定义函数：不动点类问题
  cnm_325  draft_G7a   坐标系中圆的交点与圆心坐标
  cnm_326  draft_G7b   坐标系中的弧长与图形变换描述
  cnm_327  draft_G13a  定角定弦与隐圆

约定（与 ing_q1.py 一致）：
- 本文件只放题目数据和本批的配图。共用辅助在 ing_figs.py（本文件不修改它）。
- 题目不写 id / topicId，由 ing_build.py 按 Id_Map 填写。
- q1 的 prompt 以 diagnostic_question.question 原文开头（B2）；追加了设问或格式说明的 q1 写 fixed_from_source（B3）。
- 几何节点（325、326、327）的 numeric 题都带 shown（B14）；shown 的算式结果与 answer 一致，文字是 explanation 的子串。
- 图形只作辅助，题干文字已经完整。配图：325_q1、326_q1 各一张，每张图的数值用 expect / near 断言。
- 概念类 choice（324_q2、326_q4、327_q3）不写 verify，交给第二遍复核。
"""
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ing_figs import build, expect, near, line, text, circ, angle_deg, edge, thin, hidden, face  # noqa: E402

# 与 ing_nodes.py 中 diagnostic_question.question 的原文逐字相同（B2 要求 q1 以它开头）
DQ_324 = "若函数值等于自变量的点叫“不动点”，求函数 y=2x−3 的不动点坐标。"
DQ_325 = "⊙O 的圆心在原点，半径为 5。它与直线 y=3 在第一象限的交点 B 的坐标是什么？"
DQ_326 = "圆心在原点、半径为 4 的圆，位于第一象限的那段弧（从 x 轴到 y 轴）长度是多少？"
DQ_327 = "线段 AB=4，点 P 满足 ∠APB=90°。点 P 在以什么为直径的圆上？该圆的半径是多少？"


def _fig_325():
    """325_q1 配图：圆心 O 在原点、半径 5，直线 y=3 与圆在第一象限交于 B。

    模型坐标每单位 20 像素，原点在 (170, 170)，y 轴向上。每个条件都用 expect / near 断言。
    """
    S = 20.0
    OX, OY = 170.0, 170.0

    def P(x, y):
        return (OX + S * x, OY - S * y)

    O = P(0, 0)
    B = P(4, 3)
    near(math.hypot(4, 3), 5, 1e-9, "325 图：OB 应为半径 5")
    near(math.hypot(B[0] - O[0], B[1] - O[1]) / S, 5, 1e-9, "325 图：B 到 O 的距离应为 5")
    near(B[1], P(0, 3)[1], 1e-9, "325 图：B 应在 y=3 上")
    expect(4 > 0 and 3 > 0, "325 图：B 应在第一象限")

    parts = [
        line((30, OY), (320, OY), thin(1.6)),
        line((OX, 10), (OX, 330), thin(1.6)),
        circ(OX, OY, 5 * S, edge(2.6)),
        line((60, B[1]), (300, B[1]), hidden(2.0)),
        line(O, B, hidden(2.0)),
        circ(B[0], B[1], 3.2, face("1")),
        text(B[0] + 12, B[1] - 10, "B", 18, "start"),
        text(O[0] - 10, O[1] + 22, "O", 18, "end"),
        text(312, OY + 22, "x", 18, "middle"),
        text(OX + 14, 22, "y", 18, "start"),
    ]
    return build(340, 340, parts, where="cnm_325_q1 配图")


def _fig_326():
    """326_q1 配图：圆心 O 在原点、半径 4 的圆在第一象限的扇形（圆心角 90°）。

    每单位 30 像素。O 在 (50, 290)，A 在 x 轴上（x=4），C 在 y 轴上（y=4）。
    """
    S = 30.0
    OX, OY = 50.0, 290.0
    A = (OX + 4 * S, OY)
    C = (OX, OY - 4 * S)
    near(math.hypot(A[0] - OX, A[1] - OY) / S, 4, 1e-9, "326 图：OA 应为半径 4")
    near(math.hypot(C[0] - OX, C[1] - OY) / S, 4, 1e-9, "326 图：OC 应为半径 4")
    near(angle_deg(A, (OX, OY), C), 90, 1e-6, "326 图：扇形圆心角应为 90°")

    sector = '<path d="M %g %g L %g %g A %g %g 0 0 0 %g %g Z" %s/>' % (
        OX, OY, A[0], A[1], 4 * S, 4 * S, C[0], C[1], face("0.12"))
    arc = '<path d="M %g %g A %g %g 0 0 0 %g %g" %s/>' % (A[0], A[1], 4 * S, 4 * S, C[0], C[1], edge(2.6))
    parts = [
        sector,
        arc,
        line((OX, OY), A, edge(2.2)),
        line((OX, OY), C, edge(2.2)),
        line((30, OY), (240, OY), thin(1.6)),
        line((OX, 300), (OX, 26), thin(1.6)),
        text(OX - 10, OY + 20, "O", 18, "end"),
        text(240, OY + 22, "x", 18, "start"),
        text(OX + 12, 26, "y", 18, "start"),
        text(OX + 60 * 0.707 + 6, OY - 60 * 0.707 - 6, "4", 18, "start"),
    ]
    return build(260, 330, parts, where="cnm_326_q1 配图")


QUESTIONS = {
    # ------------------------------------------------------------------ cnm_324（draft_G1b）
    "draft_G1b": [
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": DQ_324 + "依次填横坐标、纵坐标，用逗号隔开。",
            "answer": "3，3",
            "accept": ["(3,3)"],
            "explanation": "不动点满足 y = x。代入 y = 2x − 3 得 x = 2x − 3，解得 x = 3，所以 y = 3，不动点为 (3,3)。",
            "verify": "solve2(2,-1,3, 1,-1,0)",
            "fixed_from_source": "原题没有给出答题格式，补充了横坐标、纵坐标的填写顺序",
        },
        {
            "difficulty": "basic",
            "type": "choice",
            "prompt": "若函数值等于自变量的点叫做该函数的不动点，下列哪一个说法符合这个定义？",
            "choices": [
                {"key": "A", "text": "图象与 x 轴的交点"},
                {"key": "B", "text": "图象与直线 y = x 的交点"},
                {"key": "C", "text": "图象的最高点或最低点"},
                {"key": "D", "text": "图象与 y 轴的交点"},
            ],
            "answer": "B",
            "explanation": "函数值等于自变量，即 f(x) = x，这样的点满足 y = x，所以不动点就是图象与直线 y = x 的交点。"
                           "其余三个选项描述的都是别的点。",
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "若函数 y = x² − 3x + c 的图象上只有一个不动点，求 c 的值。",
            "answer": "4",
            "explanation": "不动点满足 x² − 3x + c = x，即 x² − 4x + c = 0。只有一个不动点，即判别式为零："
                           "Δ = 16 − 4c = 0，所以 c = 4² ÷ 4 = 4。",
            "verify": "Fraction(4**2, 4)",
        },
        {
            "difficulty": "advanced",
            "type": "numeric",
            "prompt": "若函数 y = x² + bx + 1 的图象上只有一个不动点，求 b 的值，两个答案用逗号隔开，顺序不限。",
            "answer": "3，-1",
            "unordered": True,
            "explanation": "不动点满足 x² + bx + 1 = x，即 x² + (b − 1)x + 1 = 0。只有一个不动点，判别式为零："
                           "(b − 1)² − 4 = 0，所以 b − 1 = ±2，即 b = 3 或 b = −1。",
            "verify": "[1+2, 1-2]",
        },
    ],
    # ------------------------------------------------------------------ cnm_325（draft_G7a）
    "draft_G7a": [
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": DQ_325 + "依次填横坐标、纵坐标，用逗号隔开。",
            "answer": "4，3",
            "accept": ["(4,3)"],
            "explanation": "B 在直线 y = 3 上，设 B(x, 3)。由 OB = 5 得 x² + 3² = 5²，即 x² = 5² − 3² = 16，"
                           "所以 x = 4，B(4,3)。",
            "verify": "[isqrt(5**2-3**2), 3]",
            "shown": [("[isqrt(5**2-3**2), 3]", "x² = 5² − 3² = 16，所以 x = 4，B(4,3)")],
            "fixed_from_source": "原题没有给出答题格式，补充了横坐标、纵坐标的填写顺序",
            "figure": _fig_325(),
        },
        {
            "difficulty": "basic",
            "type": "numeric",
            "prompt": "⊙O 的圆心在原点，半径为 17。圆上一点 C 在第二象限，它的纵坐标为 8，求点 C 的横坐标。",
            "answer": "-15",
            "explanation": "设 C(x, 8)，由 x² + 8² = 17² 得 x² = 17² − 8² = 225，第二象限的横坐标为负，所以 x = −15。",
            "verify": "-isqrt(17**2-8**2)",
            "shown": [("-isqrt(17**2-8**2)", "x² = 17² − 8² = 225，第二象限的横坐标为负，所以 x = −15")],
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "⊙O 的圆心为 (3,1)，半径为 5。圆与 y 轴交于 D、E 两点，其中 D 在 y 轴正半轴上，求点 D 的纵坐标。",
            "answer": "5",
            "explanation": "设 D(0, y)，由 3² + (y − 1)² = 5² 得 (y − 1)² = 5² − 3² = 16，所以 y − 1 = ±4。"
                           "D 在正半轴上，取 y = 1 + 4 = 5。",
            "verify": "1+isqrt(5**2-3**2)",
            "shown": [("1+isqrt(5**2-3**2)", "取 y = 1 + 4 = 5")],
        },
        {
            "difficulty": "advanced",
            "type": "numeric",
            "prompt": "⊙O 的圆心在原点，半径为 13。它与直线 y = 5 有两个交点，求这两个交点的横坐标，"
                      "两个答案用逗号隔开，顺序不限。",
            "answer": "12，-12",
            "unordered": True,
            "explanation": "设交点为 (x, 5)，由 x² + 5² = 13² 得 x² = 13² − 5² = 144，所以 x = ±12。",
            "verify": "[isqrt(13**2-5**2), -isqrt(13**2-5**2)]",
            "shown": [("[isqrt(13**2-5**2), -isqrt(13**2-5**2)]", "x² = 13² − 5² = 144，所以 x = ±12")],
        },
    ],
    # ------------------------------------------------------------------ cnm_326（draft_G7b）
    "draft_G7b": [
        {
            "difficulty": "standard",
            "type": "choice",
            "prompt": DQ_326 + "下列哪一个正确？",
            "choices": [
                {"key": "A", "text": "2π"},
                {"key": "B", "text": "4π"},
                {"key": "C", "text": "8π"},
                {"key": "D", "text": "π"},
            ],
            "answer": "A",
            "explanation": "第一象限的弧从 x 轴到 y 轴，对应的圆心角为 90°。弧长 = 90/360 × 2π × 4 = 2π。",
            "verify": "\"%sπ\" % (Fraction(90,360)*2*4)",
            "fixed_from_source": "原题没有给出选项，补充为四选一的选择题，正确选项与原答案一致",
            "figure": _fig_326(),
        },
        {
            "difficulty": "basic",
            "type": "numeric",
            "prompt": "圆心角为 60°、半径为 6 的扇形，其弧长记为 kπ，求 k 的值。",
            "answer": "2",
            "explanation": "弧长 = 60/360 × 2π × 6 = 2π，即 k = 60/360 × 2 × 6 = 2。",
            "verify": "Fraction(60,360)*2*6",
            "shown": [("Fraction(60,360)*2*6", "k = 60/360 × 2 × 6 = 2")],
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "圆心角为 120°、半径为 3 的扇形，它的周长可以写成 a + bπ 的形式（a、b 为有理数），求 b 的值。",
            "answer": "2",
            "explanation": "扇形的周长由两条半径和一段弧组成。弧长 = 120/360 × 2π × 3 = 2π，周长 = 2 × 3 + 2π = 6 + 2π，"
                           "即 b = 120/360 × 2 × 3 = 2。",
            "verify": "Fraction(120,360)*2*3",
            "shown": [("Fraction(120,360)*2*3", "b = 120/360 × 2 × 3 = 2")],
        },
        {
            "difficulty": "advanced",
            "type": "choice",
            "prompt": "在平面直角坐标系中，△ABC 的顶点坐标为 A(1,2)、B(3,2)、C(2,4)，△A′B′C′ 的顶点坐标为 "
                      "A′(−1,−2)、B′(−3,−2)、C′(−2,−4)。下列哪一个变换可以把△ABC 变为△A′B′C′？",
            "choices": [
                {"key": "A", "text": "绕原点旋转 180°"},
                {"key": "B", "text": "关于 x 轴作轴对称"},
                {"key": "C", "text": "关于 y 轴作轴对称"},
                {"key": "D", "text": "向左平移 2 个单位"},
            ],
            "answer": "A",
            "explanation": "每个顶点 (x, y) 都变成 (−x, −y)，这是绕原点旋转 180°。关于 x 轴或 y 轴的轴对称只改变一个坐标的符号；"
                           "向左平移 2 个单位只改变横坐标，纵坐标不变，都不符合。",
        },
    ],
    # ------------------------------------------------------------------ cnm_327（draft_G13a）
    "draft_G13a": [
        {
            "difficulty": "standard",
            "type": "choice",
            "prompt": DQ_327 + "下列哪一个正确？",
            "choices": [
                {"key": "A", "text": "以 AB 为直径，半径 2"},
                {"key": "B", "text": "以 AB 为直径，半径 4"},
                {"key": "C", "text": "以 AB 为半径作圆，半径 4"},
                {"key": "D", "text": "以 AB 的中点为圆心，半径 4"},
            ],
            "answer": "A",
            "explanation": "∠APB = 90° 时，点 P 在以 AB 为直径的圆上，半径为 AB ÷ 2 = 4 ÷ 2 = 2。",
            "verify": "\"以 AB 为直径，半径 %s\" % Fraction(4,2)",
            "fixed_from_source": "原题是问答题，补充为四选一的选择题，正确选项与原答案一致",
        },
        {
            "difficulty": "basic",
            "type": "numeric",
            "prompt": "线段 AB 长为 10，点 P 满足 ∠APB=90°，求点 P 所在圆的半径。",
            "answer": "5",
            "explanation": "∠APB = 90° 时，P 在以 AB 为直径的圆上，所以半径 r = AB ÷ 2 = 10 ÷ 2 = 5。",
            "verify": "Fraction(10,2)",
            "shown": [("Fraction(10,2)", "r = AB ÷ 2 = 10 ÷ 2 = 5")],
        },
        {
            "difficulty": "basic",
            "type": "choice",
            "prompt": "线段 AB 固定，动点 P 不与 A、B 重合。下列哪一个条件下，P 的轨迹是以 AB 为直径的圆？",
            "choices": [
                {"key": "A", "text": "∠APB 恒为 90°"},
                {"key": "B", "text": "∠APB 恒为 60°"},
                {"key": "C", "text": "PA + PB 恒为定值"},
                {"key": "D", "text": "PA = PB"},
            ],
            "answer": "A",
            "explanation": "∠APB 恒为 90° 时，P 的轨迹是以 AB 为直径的圆。∠APB 恒为 60° 时轨迹是两段圆弧；"
                           "PA + PB 为定值时轨迹是椭圆；PA = PB 时轨迹是 AB 的垂直平分线。",
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "线段 AB=10，点 P 满足 ∠APB=90°，且 PA=6。O 为 AB 的中点，M 为 PA 的中点，求 OM 的长。",
            "answer": "4",
            "explanation": "∠APB = 90°，所以 PB = √(10² − 6²) = 8。O、M 分别是 AB、PA 的中点，OM 是 △PAB 的中位线，"
                           "所以 OM = PB ÷ 2 = 8 ÷ 2 = 4。",
            "verify": "Fraction(isqrt(10**2-6**2), 2)",
            "shown": [("Fraction(isqrt(10**2-6**2), 2)", "OM = PB ÷ 2 = 8 ÷ 2 = 4")],
        },
    ],
}
