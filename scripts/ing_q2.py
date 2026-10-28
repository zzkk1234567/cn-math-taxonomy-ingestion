#!/usr/bin/env python3
"""draft-nodes-ingestion 任务 7.3：cnm_320–cnm_323 共 16 题（每节点 q1–q4）。

节点与 draft_id：
  cnm_320  draft_192b  折叠中用勾股定理列方程
  cnm_321  draft_G5b   真实情境中的数据读取、估算与方案比较
  cnm_322  draft_192d  四边形中的动点与分段讨论
  cnm_323  draft_G1a   读懂新定义并转化为已学模型

约定：
- 本文件只放题目数据，不放图形（本批 16 题不配图，题干靠文字即可解）。
- 题目不写 id / topicId，由 ing_build.py 按 Id_Map 填写。
- 几何 numeric 题（cnm_320、cnm_322 的 numeric）带 shown；数据类（cnm_321）与新定义类（cnm_323）的
  domain 不是“图形与几何”，不需要 shown。
- q1 与 diagnostic_question 的对应：prompt 以 diagnostic_question.question 原文开头；
  追加了说明的 q1（321、322）写 fixed_from_source。
- 难度：每节点 q1 standard、q2 basic；cnm_323 的 q3 为 basic，其余 q3 为 standard；
  cnm_320–322 的 q4 为 advanced，cnm_323 的 q4 为 standard。
"""
import sys

sys.dont_write_bytecode = True

QUESTIONS = {
    # ------------------------------------------------------------------ cnm_320（draft_192b）
    "draft_192b": [
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "矩形 ABCD 中 AB=8，AD=4。把点 B 折叠到与点 D 重合，折痕交 AB 于点 E。求 AE 的长。",
            "answer": "3",
            "explanation": "设 AE = x，折叠后 ED = EB = 8 − x。在 Rt△ADE 中 AE² + AD² = DE²，即 x² + 4² = (8 − x)²，"
                           "解得 x = 3。也可以用 AE = AB − (AB² + AD²) ÷ (2 × AB) = 8 − (8² + 4²) ÷ (2 × 8) = 3 核对。",
            "verify": "8 - Fraction(8**2+4**2, 2*8)",
            "shown": [("8 - Fraction(8**2+4**2, 2*8)",
                       "AE = AB − (AB² + AD²) ÷ (2 × AB) = 8 − (8² + 4²) ÷ (2 × 8) = 3")],
        },
        {
            "difficulty": "basic",
            "type": "choice",
            "prompt": "矩形 ABCD 中 AB=8，AD=4。把点 B 折叠到与点 D 重合，折痕交 AB 于点 E。关于折叠后的线段，下列哪一个结论正确？",
            "choices": [
                {"key": "A", "text": "BE = DE"},
                {"key": "B", "text": "AE = DE"},
                {"key": "C", "text": "BE = AD"},
                {"key": "D", "text": "DE ⊥ AB"},
            ],
            "answer": "A",
            "explanation": "折痕是 BD 的垂直平分线，E 在折痕上，所以 EB = ED。AE = DE 与 BE = AD 在本图中都不成立"
                           "（AE = 3，DE = 5，BE = 5，AD = 4），DE 也不与 AB 垂直。",
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "矩形 ABCD 中 AB=10，BC=8。把纸片折叠，使点 A 落在边 BC 上的点 P 处，且 BP=4，折痕交 AB 于点 E。求 AE 的长。",
            "answer": "29/5",
            "explanation": "设 AE = x，折叠后 EP = AE = x，EB = 10 − x。在 Rt△EBP 中 EB² + BP² = EP²，即 (10 − x)² + 4² = x²，"
                           "解得 x = 29/5。也可以用 AE = (AB² + BP²) ÷ (2 × AB) = (10² + 4²) ÷ (2 × 10) = 29/5 核对。",
            "verify": "Fraction(10**2+4**2, 2*10)",
            "shown": [("Fraction(10**2+4**2, 2*10)",
                       "AE = (AB² + BP²) ÷ (2 × AB) = (10² + 4²) ÷ (2 × 10) = 29/5")],
        },
        {
            "difficulty": "advanced",
            "type": "numeric",
            "prompt": "矩形 ABCD 中 AB=10，AD=6。把点 B 折叠到与点 D 重合，折痕交 AB 于点 E。求 △ADE 的面积。",
            "answer": "48/5",
            "explanation": "由折叠得 EB = ED。先求 EB：EB = (AB² + AD²) ÷ (2 × AB) = (10² + 6²) ÷ (2 × 10) = 34/5，"
                           "于是 AE = 10 − 34/5 = 16/5。△ADE 是直角三角形（∠A = 90°），所以 "
                           "S = 1/2 × AE × AD = 1/2 × 16/5 × 6 = 48/5。",
            "verify": "Fraction(1,2)*(10-Fraction(10**2+6**2, 2*10))*6",
            "shown": [("Fraction(1,2)*(10-Fraction(10**2+6**2, 2*10))*6",
                       "S = 1/2 × AE × AD = 1/2 × 16/5 × 6 = 48/5")],
        },
    ],
    # ------------------------------------------------------------------ cnm_321（draft_G5b）
    "draft_G5b": [
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "套餐 A：月费 30 元，含 10 GB，超出部分每 GB 5 元。套餐 B：月费 50 元，流量不限。"
                      "用多少 GB 以上时 B 更省钱？只填一个数（单位 GB）。",
            "answer": "14",
            "accept": ["超过 14 GB"],
            "explanation": "设月用量为 x GB。x ≤ 10 时 A 收 30 元，比 B 的 50 元便宜；x > 10 时 A 的费用为 30 + 5(x − 10) 元。"
                           "令 30 + 5(x − 10) = 50，得 x = 14，所以用量超过 14 GB 时 B 更省钱。也可以用 (50 − 30) ÷ 5 + 10 = 14 核对。",
            "verify": "Fraction(50-30,5)+10",
            "fixed_from_source": "原题缺答题格式，补充了只填一个数（单位 GB）的说明，答案不变",
        },
        {
            "difficulty": "basic",
            "type": "choice",
            "prompt": "套餐 A 月费 30 元，含 10 GB，超出部分每 GB 5 元；套餐 B 月费 50 元，流量不限。小王这个月用了 12 GB，下列判断哪一个正确？",
            "choices": [
                {"key": "A", "text": "A 的费用比 B 少 10 元"},
                {"key": "B", "text": "A 的费用比 B 多 10 元"},
                {"key": "C", "text": "A 与 B 的费用相同"},
                {"key": "D", "text": "B 的费用比 A 少 5 元"},
            ],
            "answer": "A",
            "explanation": "12 GB 中前 10 GB 包含在 30 元里，超出的 2 GB 每 GB 5 元，共 30 + 2 × 5 = 40 元。"
                           "B 为 50 元，所以 A 比 B 少 10 元。",
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "套餐 C 月费 20 元，含 5 GB，超出部分每 GB 4 元。套餐 D 月费 36 元，含 8 GB，超出部分每 GB 2 元。"
                      "用量超过多少 GB 时 D 比 C 更省钱？",
            "answer": "10",
            "explanation": "用量超过 8 GB 时 D 的费用为 36 + 2(x − 8) 元，C 的费用为 20 + 4(x − 5) 元。"
                           "令 36 + 2(x − 8) = 20 + 4(x − 5)，得 2x + 20 = 4x，x = 10。所以用量超过 10 GB 时 D 更省钱。"
                           "也可以用 (36 − 2 × 8) ÷ (4 − 2) = 10 核对。",
            "verify": "Fraction(36-2*8, 4-2)",
        },
        {
            "difficulty": "advanced",
            "type": "numeric",
            "prompt": "某快递的计费规则：不超过 1 kg 收 12 元；超过 1 kg 的部分，每 1 kg（不足 1 kg 按 1 kg 计）加收 5 元。"
                      "一件包裹重 3.2 kg，应付多少元？",
            "answer": "27",
            "explanation": "第一个 1 kg 收 12 元。超出部分为 3.2 − 1 = 2.2 kg，不足 1 kg 按 1 kg 计，即按 3 kg 计费，"
                           "加收 3 × 5 = 15 元，共 12 + 15 = 27 元。",
            "verify": "12 + 5 * ((Fraction(32, 10) - 1 + Fraction(9, 10)) // 1)",
        },
    ],
    # ------------------------------------------------------------------ cnm_322（draft_192d）
    "draft_192d": [
        {
            "difficulty": "standard",
            "type": "choice",
            "prompt": "矩形 ABCD 中 AB=6，BC=8。点 P 从 B 出发沿 BC 以每秒 2 个单位运动。"
                      "设运动 t 秒时 △ABP 的面积为 S，写出 S 与 t 的关系式及 t 的取值范围。下列哪一个正确？",
            "choices": [
                {"key": "A", "text": "S=12t，0≤t≤4"},
                {"key": "B", "text": "S=6t，0≤t≤4"},
                {"key": "C", "text": "S=6t，0≤t≤8"},
                {"key": "D", "text": "S=3t，0≤t≤4"},
            ],
            "answer": "B",
            "explanation": "△ABP 以 AB = 6 为底，P 在 BC 上，高为 BP = 2t，所以 S = 1/2 × 6 × 2t = 6t。"
                           "P 不超过点 C，即 2t ≤ 8，t ≤ 4，所以 0 ≤ t ≤ 4。",
            "verify": '"S=%st，0≤t≤%s" % (Fraction(1,2)*6*2, Fraction(8,2))',
            "fixed_from_source": "原题是问答题，补充了四选一选项与“下列哪一个正确？”的设问，关系式与取值范围不变",
        },
        {
            "difficulty": "basic",
            "type": "numeric",
            "prompt": "矩形 ABCD 中 AB=5，BC=9。点 P 从点 B 出发沿 BC 方向以每秒 3 个单位运动，求运动 2 秒时 BP 的长。",
            "answer": "6",
            "explanation": "点 P 的速度为每秒 3 个单位，运动 2 秒，所以 BP = 3 × 2 = 6。此时 6 ≤ 9，P 仍在 BC 上。",
            "verify": "3*2",
            "shown": [("3*2", "BP = 3 × 2 = 6")],
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "矩形 ABCD 中 AB=4，BC=10。点 P 从 B 出发沿 BC 以每秒 1 个单位运动，设运动 t 秒时 △ABP 的面积为 6，求 t。",
            "answer": "3",
            "explanation": "△ABP 的面积为 1/2 × 4 × t = 2t。令 2t = 6，t = 6 ÷ 2 = 3。此时 BP = 3 ≤ 10，P 仍在 BC 上。",
            "verify": "Fraction(6, Fraction(1,2)*4)",
            "shown": [("Fraction(6, Fraction(1,2)*4)", "2t = 6，t = 6 ÷ 2 = 3")],
        },
        {
            "difficulty": "advanced",
            "type": "choice",
            "prompt": "矩形 ABCD 中 AB=6，BC=8。点 P 从 B 出发沿 B→C→D 的路线运动，速度为每秒 2 个单位。"
                      "设运动 t 秒时 △ABP 的面积为 S，下列哪一项关于 S 与 t 的对应关系正确？",
            "choices": [
                {"key": "A", "text": "0≤t≤4 时 S=3t；4≤t≤7 时 S=12"},
                {"key": "B", "text": "0≤t≤8 时 S=6t；8≤t≤14 时 S=24"},
                {"key": "C", "text": "0≤t≤4 时 S=6t；4≤t≤7 时 S=6t"},
                {"key": "D", "text": "0≤t≤4 时 S=6t；4≤t≤7 时 S=24"},
            ],
            "answer": "D",
            "explanation": "P 在 BC 上（0 ≤ t ≤ 4）时，BP = 2t，S = 1/2 × 6 × 2t = 6t；P 在 CD 上（4 ≤ t ≤ 7）时，"
                           "P 到 AB 的距离恒为 BC = 8，S = 1/2 × 6 × 8 = 24，与 t 无关。",
            "verify": '"0≤t≤%s 时 S=%st；%s≤t≤%s 时 S=%s" % (Fraction(8,2), Fraction(1,2)*6*2, Fraction(8,2), Fraction(14,2), Fraction(1,2)*6*8)',
        },
    ],
    # ------------------------------------------------------------------ cnm_323（draft_G1a）
    "draft_G1a": [
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "对于实数 a、b，规定 a★b=2a−b。若 x★3=5，求 x 的值。",
            "answer": "4",
            "explanation": "由定义 x★3 = 2x − 3 = 5，移项得 2x = 8，所以 x = (5 + 3) ÷ 2 = 4。",
            "verify": "Fraction(5+3,2)",
        },
        {
            "difficulty": "basic",
            "type": "numeric",
            "prompt": "对于实数 a、b，规定 a★b=2a−b。求 5★(−2) 的值。",
            "answer": "12",
            "explanation": "由定义 5★(−2) = 2 × 5 − (−2) = 10 + 2 = 12。",
            "verify": "2*5-(-2)",
        },
        {
            "difficulty": "basic",
            "type": "choice",
            "prompt": "对于实数 a、b，规定 a★b=2a−b。下列哪一个结果符合这个定义？",
            "choices": [
                {"key": "A", "text": "2★3 = 7"},
                {"key": "B", "text": "1★(−1) = 1"},
                {"key": "C", "text": "(−1)★2 = 0"},
                {"key": "D", "text": "3★2 = 4"},
            ],
            "answer": "D",
            "explanation": "按定义 a★b = 2a − b 逐个代入：2★3 = 1，1★(−1) = 3，(−1)★2 = −4，只有 3★2 = 4 符合。",
        },
        {
            "difficulty": "standard",
            "type": "numeric",
            "prompt": "对于实数 a、b，规定 a★b=2a−b。若 x★(x+2)=7，求 x 的值。",
            "answer": "9",
            "explanation": "由定义 x★(x + 2) = 2x − (x + 2) = x − 2 = 7，所以 x = 7 + 2 = 9。",
            "verify": "7+2",
        },
    ],
}
