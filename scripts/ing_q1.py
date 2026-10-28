#!/usr/bin/env python3
"""draft-nodes-ingestion 任务 7.2：cnm_316–cnm_319 共 16 题（每节点 q1–q4）。

节点与 draft_id：
  cnm_316  draft_G6b   特殊角背景下的角度与线段关系探究
  cnm_317  draft_G3a   几何中的分类讨论
  cnm_318  draft_G3b   存在性问题与取值范围
  cnm_319  draft_192a  折叠的对应关系

约定：
- 本文件只放题目数据和本节点的一张配图。共用辅助在 ing_figs.py。
- 题目不写 id / topicId，由 ing_build.py 按 Id_Map 填写。
- 四个节点的 domain 都是“图形与几何”，所以其中的 numeric 题都带 shown（B14）。
- q1 与 diagnostic_question 的对应：prompt 以 diagnostic_question.question 原文开头；
  追加了格式说明的 q1（317、318）写 fixed_from_source。
- 图形只用于 316_q1。题干文字已经完整，不依赖图。图形的数值断言在 _fig_316 里。
"""
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ing_figs import build, expect, near, line, poly, text, right_mark, angle_arc, angle_deg, edge, face  # noqa: E402


def _fig_316():
    """316_q1 配图：AB=AC，∠A=30°，D 为 AC 中点，DE⊥AC 交 AB 于 E。

    模型坐标：A 为原点，AC 在 x 轴上，边长 4。画图时 x 方向放大 40，y 方向翻转。
    每个条件都用 expect 断言，不成立就不生成图。
    """
    L = 4.0
    t30 = math.radians(30)
    A = (0.0, 0.0)
    C = (L, 0.0)
    B = (L * math.cos(t30), L * math.sin(t30))
    D = (L / 2, 0.0)
    E = (L / 2, (L / 2) * math.tan(t30))

    near(math.hypot(B[0] - A[0], B[1] - A[1]), L, 1e-9, "316 图：AB 应等于 AC")
    near(D[0] * 2, C[0], 1e-9, "316 图：D 应为 AC 的中点")
    near((B[0] - A[0]) * (E[1] - A[1]) - (B[1] - A[1]) * (E[0] - A[0]), 0, 1e-9, "316 图：E 应在 AB 上")
    near((E[0] - D[0]) * (C[0] - A[0]) + (E[1] - D[1]) * (C[1] - A[1]), 0, 1e-9, "316 图：DE 应垂直 AC")
    near(angle_deg(A, E, D), 60, 1e-6, "316 图：∠AED 应为 60°")

    def S(p):
        return (30 + 40 * p[0], 170 - 40 * p[1])

    As, Bs, Cs, Ds, Es = S(A), S(B), S(C), S(D), S(E)
    parts = [
        poly([As, Bs, Cs], face("0.10")),
        poly([As, Bs, Cs], edge(2.6)),
        line(Ds, Es, edge(2.2)),
        right_mark(Ds, As, Es, 12, 2.0),
        angle_arc(As, Es, Ds, r=22, sw=2.0),
        text(As[0] - 10, As[1] + 18, "A", 16, "end"),
        text(Bs[0] + 10, Bs[1] - 6, "B", 16, "start"),
        text(Cs[0] + 10, Cs[1] + 18, "C", 16, "start"),
        text(Ds[0], Ds[1] + 20, "D", 16, "middle"),
        text(Es[0] - 10, Es[1] + 4, "E", 16, "end"),
    ]
    return build(230, 200, parts, where="cnm_316_q1 配图")


QUESTIONS = {
    # ------------------------------------------------------------------ cnm_316（draft_G6b）
    "draft_G6b": [
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "△ABC 中 AB=AC，D 是 AC 的中点，DE⊥AC 交 AB 于 E。若 ∠A=30°，求 ∠AED 的度数。",
            "answer": "60",
            "explanation": "DE⊥AC，所以 ∠ADE = 90°。在 Rt△ADE 中 ∠A = 30°，所以 ∠AED = 90° - 30° = 60°。",
            "verify": "90-30",
            "shown": [("90-30", "∠AED = 90° - 30° = 60°")],
            "figure": _fig_316(),
        },
        {
            "difficulty": "basic",
            "type": "choice",
            "prompt": "在 △ABC 中，∠C=90°，∠A=30°，BC=2。点 P 在 AB 的垂直平分线上。下列结论哪一个一定正确？",
            "choices": [
                {"key": "A", "text": "PA = PB"},
                {"key": "B", "text": "PA = PC"},
                {"key": "C", "text": "PB = BC"},
                {"key": "D", "text": "PC = 2"},
            ],
            "answer": "A",
            "explanation": "线段垂直平分线上的点到线段两端的距离相等，所以 PA = PB 一定成立。"
                           "PA = PC、PB = BC、PC = 2 都要看 P 的具体位置，不一定成立。",
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "在 Rt△ABC 中，∠C=90°，∠A=30°，BC=3√3。线段 AB 的垂直平分线交 AC 于点 D，求 AD 的长。",
            "answer": "6",
            "explanation": "由 ∠A = 30° 得 AC = BC ÷ tan30° = 3√3 ÷ (√3/3) = 9。设 CD = x，则 AD = DB = 9 - x，"
                           "在 Rt△DCB 中 (9 - x)² = x² + 27，解得 x = 3，所以 AD = 9 - 3 = 6。"
                           "也可以用 AD = (AC² + BC²) ÷ (2 × AC) = (9² + 27) ÷ (2 × 9) = 6 核对。",
            "verify": "Fraction(9**2+27, 2*9)",
            "shown": [("Fraction(9**2+27, 2*9)", "AD = (AC² + BC²) ÷ (2 × AC) = (9² + 27) ÷ (2 × 9) = 6")],
        },
        {
            "difficulty": "advanced",
            "type": "numeric",
            "prompt": "在 △ABC 中，∠ABC=30°，AB=8。求点 A 到直线 BC 的距离。",
            "answer": "4",
            "explanation": "过 A 作 AD⊥BC，垂足为 D，AD 就是点 A 到直线 BC 的距离。在 Rt△ABD 中 ∠ABD = 30°，"
                           "所以 AD = AB × sin30° = 8 × 1/2 = 4。",
            "verify": "8*Fraction(1,2)",
            "shown": [("8*Fraction(1,2)", "AD = AB × sin30° = 8 × 1/2 = 4")],
        },
    ],
    # ------------------------------------------------------------------ cnm_317（draft_G3a）
    "draft_G3a": [
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "等腰三角形有一个内角为 80°，求它的顶角度数（可能不止一个答案）。只填度数，两个答案用逗号隔开，顺序不限。",
            "answer": "80，20",
            "accept": ["80° 或 20°"],
            "unordered": True,
            "explanation": "若 80° 是顶角，顶角为 80°；若 80° 是底角，顶角为 180° − 2×80°。"
                           "顶角 = 180° − 2×80° = 20°。所以顶角为 80° 或 20°。",
            "verify": "[80, 180-2*80]",
            "shown": [("[80, 180-2*80]", "顶角 = 180° − 2×80° = 20°")],
            "fixed_from_source": "原题没有给出答题格式，补充了“只填度数、两个答案用逗号隔开”的说明，答案不变",
        },
        {
            "difficulty": "basic",
            "type": "numeric",
            "prompt": "等腰三角形的两边长分别为 5 和 11，求它的周长。",
            "answer": "27",
            "explanation": "若腰长为 5，则 5 + 5 < 11，不能构成三角形，舍去。若腰长为 11，则三边为 11、11、5，"
                           "满足三边关系，周长 = 11 + 11 + 5 = 27。",
            "verify": "2*11+5",
            "shown": [("2*11+5", "周长 = 11 + 11 + 5 = 27")],
        },
        {
            "difficulty": "basic",
            "type": "choice",
            "prompt": "某同学求“一个等腰三角形有一个内角为 80° 时的顶角”，只考虑了 80° 是顶角的情形。下列说法哪一个正确？",
            "choices": [
                {"key": "A", "text": "漏掉了 80° 是底角的情形，此时顶角为 20°"},
                {"key": "B", "text": "他的分类正确，顶角只能是 80°"},
                {"key": "C", "text": "他多算了一种情形，应删去顶角为 20° 的答案"},
                {"key": "D", "text": "80° 不可能是等腰三角形的内角"},
            ],
            "answer": "A",
            "explanation": "80° 也可以是底角，这时顶角为 180° − 2×80° = 20°，这个情形被漏掉了。",
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "等腰三角形 ABC 中，AB=AC。过点 C 作直线 AB 的垂线，垂足为 H，已知 ∠HCA=40°。"
                      "求顶角 ∠BAC 的度数，两个答案用逗号隔开，顺序不限。",
            "answer": "50，130",
            "unordered": True,
            "explanation": "在 Rt△AHC 中 ∠HAC = 90° − 40° = 50°。H 在 AB 上或在 BA 的延长线上两种位置，"
                           "两种位置分别得到 ∠BAC = 90° − 40° = 50°，或 ∠BAC = 90° + 40° = 130°。所以顶角为 50° 或 130°。",
            "verify": "[90-40, 90+40]",
            "shown": [("[90-40, 90+40]", "∠BAC = 90° − 40° = 50°，或 ∠BAC = 90° + 40° = 130°")],
        },
    ],
    # ------------------------------------------------------------------ cnm_318（draft_G3b）
    "draft_G3b": [
        {
            "difficulty": "standard",
            "type": "choice",
            "prompt": "点 A(0,2)，B(4,0)。在 x 轴上是否存在点 P，使 PA=PB？若存在，求 P 的坐标。下列判断哪一个正确？",
            "choices": [
                {"key": "A", "text": "不存在"},
                {"key": "B", "text": "存在，P(3/2,0)"},
                {"key": "C", "text": "存在，P(2,0)"},
                {"key": "D", "text": "存在，P(3,0)"},
            ],
            "answer": "B",
            "explanation": "设 P(x,0)，由 PA² = PB² 得 x² + 4 = (x - 4)²，解得 x = 3/2，所以存在，P(3/2,0)。",
            "verify": "\"存在，P(%s,0)\" % Fraction(4**2-2**2, 2*4)",
            "fixed_from_source": "原题是问答题，没有选项，补充为四选一的判断题，正确选项与原答案一致",
        },
        {
            "difficulty": "basic",
            "type": "numeric",
            "prompt": "点 A(0,4)，B(6,0)。点 P 在 x 轴上，且 PA = PB，求点 P 的横坐标。",
            "answer": "5/3",
            "explanation": "设 P(x,0)，由 PA² = PB² 得 x² + 16 = (x - 6)²，化简得 12x = 20。"
                           "即 x = (6² − 4²) ÷ (2 × 6) = 20 ÷ 12 = 5/3。",
            "verify": "Fraction(6**2-4**2, 2*6)",
            "shown": [("Fraction(6**2-4**2, 2*6)", "x = (6² − 4²) ÷ (2 × 6) = 20 ÷ 12 = 5/3")],
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "点 P(m,0) 在 x 轴上，A(0,2)，B(4,0)。已知 PA < PB，且 m 是不小于 −2 的整数，求满足条件的整数 m 的个数。",
            "answer": "4",
            "explanation": "PA² = m² + 4，PB² = (m - 4)²，PA < PB 即 m² + 4 < (m - 4)²，化简得 m < 3/2。"
                           "结合 m ≥ −2，m 的整数值为 −2、−1、0、1，共 4 个。",
            "verify": "len([m for m in range(-2, 4) if m*m+4 < (m-4)**2])",
            "shown": [("len([m for m in range(-2, 4) if m*m+4 < (m-4)**2])", "m 的整数值为 −2、−1、0、1，共 4 个")],
        },
        {
            "difficulty": "advanced",
            "type": "numeric",
            "prompt": "点 A(0,3)，B(3,8)。在 x 轴上找点 P，使 PA = AB，求点 P 的横坐标，两个答案用逗号隔开，顺序不限。",
            "answer": "5，-5",
            "unordered": True,
            "explanation": "AB² = 3² + (8 - 3)² = 34。设 P(x,0)，由 PA = AB 得 x² + 3² = 34，"
                           "即 x² = AB² − 3² = 34 − 9 = 25，x = ±5。",
            "verify": "[isqrt(3**2+(8-3)**2-3**2), -isqrt(3**2+(8-3)**2-3**2)]",
            "shown": [("[isqrt(3**2+(8-3)**2-3**2), -isqrt(3**2+(8-3)**2-3**2)]",
                       "x² = AB² − 3² = 34 − 9 = 25，x = ±5")],
        },
    ],
    # ------------------------------------------------------------------ cnm_319（draft_192a）
    "draft_192a": [
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "矩形纸片 ABCD 沿 AE 折叠，点 B 落在点 F 处。已知 ∠BAE=25°，求 ∠FAE 的度数。",
            "answer": "25",
            "explanation": "折叠后 AF 与 AB 关于折痕 AE 对称，所以 ∠FAE = ∠BAE = 25°。"
                           "也就是 ∠BAF = 2∠BAE = 2 × 25° = 50°，∠FAE = ∠BAF ÷ 2 = (2 × 25°) ÷ 2 = 25°。",
            "shown": [("Fraction(2*25, 2)", "∠FAE = ∠BAF ÷ 2 = (2 × 25°) ÷ 2 = 25°")],
        },
        {
            "difficulty": "basic",
            "type": "choice",
            "prompt": "把纸片沿直线 l 对折后，点 M 恰好与点 N 重合（M、N 是两个不同的点）。下列关于直线 l 与线段 MN 的说法，哪一个正确？",
            "choices": [
                {"key": "A", "text": "l 垂直平分线段 MN"},
                {"key": "B", "text": "l 与线段 MN 平行"},
                {"key": "C", "text": "l 经过点 M"},
                {"key": "D", "text": "l 与线段 MN 的夹角为 60°"},
            ],
            "answer": "A",
            "explanation": "对折时对应点的连线被折痕垂直平分，所以 l 垂直平分线段 MN。"
                           "若 l 经过点 M，则 M 不会移动，也就不会与 N 重合。",
        },
        {
            "difficulty": "basic",
            "type": "numeric",
            "prompt": "在 △ABC 中，D 在线段 AB 上，E 在 AC 上。把 △ADE 沿 DE 翻折，点 A 落在 A′ 处。已知 ∠ADE = 65°，求 ∠A′DB 的度数。",
            "answer": "50",
            "explanation": "翻折后 ∠A′DE = ∠ADE = 65°，所以 ∠ADA′ = 2 × 65° = 130°。"
                           "D 在线段 AB 上，所以 ∠A′DB = 180° − ∠ADA′，即 ∠A′DB = 180° − 2 × 65° = 50°。",
            "verify": "180-2*65",
            "shown": [("180-2*65", "∠A′DB = 180° − 2 × 65° = 50°")],
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "矩形纸片 ABCD 中，AB=4，BC=3。将纸片折叠，使点 A 与点 C 重合，折痕与边 AB 交于点 E，求 AE 的长。",
            "answer": "25/8",
            "explanation": "折叠后 AE = CE。设 AE = x，则 EB = 4 - x，在 Rt△EBC 中 CE² = EB² + BC²，"
                           "即 x² = (4 - x)² + 3²，解得 x = 25/8。"
                           "也可以用 AE = (AB² + BC²) ÷ (2 × AB) = (4² + 3²) ÷ (2 × 4) = 25/8 核对。",
            "verify": "Fraction(4**2+3**2, 2*4)",
            "shown": [("Fraction(4**2+3**2, 2*4)", "AE = (AB² + BC²) ÷ (2 × AB) = (4² + 3²) ÷ (2 × 4) = 25/8")],
        },
    ],
}
