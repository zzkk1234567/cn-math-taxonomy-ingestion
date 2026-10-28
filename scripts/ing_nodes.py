"""16 个草稿节点的数据模块（唯一权威来源）。

由 ing_freeze.py --emit 从 exam-validation/draft_nodes.json 生成骨架，再人工补全。入库后以本模块为准，
ing_build.py 运行时不读取草稿文件。

与草稿相比有意的差异（白名单，对应 design.md D2 / D8 / D9）：
  - grade / semester / chapter：按 design.md 3.2 节方案表放进已有章，节部分统一写「综合」；
  - std_note：给每个节点的 inferred 课标映射补一句说明（D8）；
  - sources：草稿 evidence 整理成「卷名 + 题号」，供入库说明的出处表使用（不写入 topics.json）；
  - PATCHES：给 cnm_192、cnm_130 补课标映射，并记录补丁前的字段值（pre）。

数据格式：
  NODES[i]    节点字段 + draft_id + 可选 split_of / gap + std_note + sources；
              standards 为 (id, "inferred") 元组列表，std_note 在写入 topics.json 时落到每条映射的 note。
  PATCHES     {topic_id: {"pre": {...补丁前字段...}, "post": {...目标字段, "std_note": ...},
              ["move_to_chapter": True]}}，由 ing_lib.apply_patch / revert_patch / pre_state_from_patches /
              moved_ids_from_patches / make_standards 消费。
  LAYOUT      {"册 第N章 章名": [章内顺序...]}，元素是 draft_id，或被迁入的已有节点 id（cnm_192）；
              章的先后与 design.md 3.2 节方案表一致，章内顺序即新 id 的分配顺序。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

NODES = [
    # ---------------------------------------------------------------- cnm_316
    {
        "draft_id": "draft_G6b",
        "gap": "G6",
        "name": "特殊角背景下的角度与线段关系探究",
        "domain": "图形与几何",
        "grade": 8,
        "semester": "上",
        "chapter": "八上 第十五章 轴对称 综合",
        "type": "reasoning",
        "description": "在含 30°、60°、120° 等特殊角，且有中点、垂线的图形中，借助垂直平分线、含30°角的直角三角形和全等证明线段与角度的关系。",
        "mastery_criteria": [
            "能识别垂直平分线、30°直角三角形等基本图形",
            "能作垂线或连线构造全等并完成证明",
        ],
        "diagnostic_question": {
            "question": "△ABC 中 AB=AC，D 是 AC 的中点，DE⊥AC 交 AB 于 E。若 ∠A=30°，求 ∠AED 的度数。",
            "answer": "60",
        },
        "standards": [
            ("cms-2022:4.GG.34", "inferred"),
            ("cms-2022:4.GG.32", "inferred"),
            ("cms-2022:4.GG.57", "inferred"),
        ],
        "std_note": "课标未单列特殊角图形的综合探究，借直角三角形性质、垂直平分线性质和证明格式三条要求近似对应",
        "sources": [
            "北京2026 第27题",
        ],
    },
    # ---------------------------------------------------------------- cnm_317
    {
        "draft_id": "draft_G3a",
        "gap": "G3",
        "name": "几何中的分类讨论",
        "domain": "图形与几何",
        "grade": 8,
        "semester": "上",
        "chapter": "八上 第十五章 轴对称 综合",
        "type": "reasoning",
        "description": "条件没有唯一图形时，按位置、夹角或哪条边作腰等标准分类，逐类求解并检验是否合理。",
        "mastery_criteria": [
            "能找出需要分类的条件",
            "能分别画图求解并检验、合并结果",
        ],
        "diagnostic_question": {
            "question": "等腰三角形有一个内角为 80°，求它的顶角度数（可能不止一个答案）。",
            "answer": "80° 或 20°",
        },
        "standards": [
            ("cms-2022:4.GG.33", "inferred"),
            ("cms-2022:4.GG.57", "inferred"),
        ],
        "std_note": "课标没有单列几何分类讨论，借等腰三角形性质和证明要求近似对应，分类思想本身不在条文里",
        "sources": [
            "北京2026 第8题",
            "江西2025 第12题",
            "江西2025 第19题",
        ],
    },
    # ---------------------------------------------------------------- cnm_318
    {
        "draft_id": "draft_G3b",
        "gap": "G3",
        "name": "存在性问题与取值范围",
        "domain": "图形与几何",
        "grade": 8,
        "semester": "下",
        "chapter": "八下 第二十章 勾股定理 综合",
        "type": "reasoning",
        "description": "判断满足条件的点或参数是否存在：设坐标或字母，列方程或不等式，求出后检验，并给出范围。",
        "mastery_criteria": [
            "能设元并列出等量或不等关系",
            "能解出后检验存在性并写出范围",
        ],
        "diagnostic_question": {
            "question": "点 A(0,2)，B(4,0)。在 x 轴上是否存在点 P，使 PA=PB？若存在，求 P 的坐标。",
            "answer": "存在，P(3/2,0)",
        },
        "standards": [
            ("cms-2022:4.GG.32", "inferred"),
            ("cms-2022:4.NA.32", "inferred"),
        ],
        "std_note": "课标未单列存在性问题，借垂直平分线性质和一元一次不等式求解近似对应，存在性判断本身不在条文里",
        "sources": [
            "北京2026 第8题",
            "北京2026 第28题",
        ],
    },
    # ---------------------------------------------------------------- cnm_319
    {
        "draft_id": "draft_192a",
        "split_of": "cnm_192",
        "name": "折叠的对应关系",
        "domain": "图形与几何",
        "grade": 8,
        "semester": "下",
        "chapter": "八下 第二十一章 四边形 综合",
        "type": "conceptual",
        "description": "理解折叠就是轴对称：折痕是对称轴，对应点连线被折痕垂直平分，对应边相等、对应角相等。",
        "mastery_criteria": [
            "能在折叠图中标出对应点、对应边、对应角",
            "能说出折痕与对应点连线的位置关系",
        ],
        "diagnostic_question": {
            "question": "矩形纸片 ABCD 沿 AE 折叠，点 B 落在点 F 处。已知 ∠BAE=25°，求 ∠FAE 的度数。",
            "answer": "25",
        },
        "standards": [
            ("cms-2022:4.GG.60", "inferred"),
            ("cms-2022:4.GG.26", "inferred"),
        ],
        "std_note": "课标没有写折叠，折叠按轴对称理解，对应边对应角的识别近似对应全等图形的对应关系",
        "sources": [
            "内蒙古2025 第18题",
            "江西2025 第12题",
            "枣庄2025 第23题",
        ],
    },
    # ---------------------------------------------------------------- cnm_320
    {
        "draft_id": "draft_192b",
        "split_of": "cnm_192",
        "name": "折叠中用勾股定理列方程",
        "domain": "图形与几何",
        "grade": 8,
        "semester": "下",
        "chapter": "八下 第二十一章 四边形 综合",
        "type": "procedural",
        "description": "折叠后把未知线段设为 x，把相等的线段转到同一个直角三角形里，用勾股定理列方程求解。",
        "mastery_criteria": [
            "能设未知数并用折叠相等关系表示直角三角形三边",
            "能列出并解出勾股方程",
        ],
        "diagnostic_question": {
            "question": "矩形 ABCD 中 AB=8，AD=4。把点 B 折叠到与点 D 重合，折痕交 AB 于点 E。求 AE 的长。",
            "answer": "3",
        },
        "standards": [
            ("cms-2022:4.GG.35", "inferred"),
            ("cms-2022:4.GG.60", "inferred"),
        ],
        "std_note": "课标没有写折叠中列方程，用勾股定理解决问题加折叠所依据的轴对称性质近似对应",
        "sources": [
            "内蒙古2025 第18题",
            "枣庄2025 第23题",
        ],
    },
    # ---------------------------------------------------------------- cnm_321
    {
        "draft_id": "draft_G5b",
        "gap": "G5",
        "name": "真实情境中的数据读取、估算与方案比较",
        "domain": "综合与实践",
        "grade": 8,
        "semester": "下",
        "chapter": "八下 第二十二章 函数 综合",
        "type": "modeling",
        "description": "从表格、图象和文字中提取数据，补全或估读图象，建立关系式比较方案，答案可以不唯一。",
        "mastery_criteria": [
            "能从表格与图象读取并描点画图",
            "能建立不等式或函数比较方案并说明理由",
        ],
        "diagnostic_question": {
            "question": "套餐 A：月费 30 元，含 10 GB，超出部分每 GB 5 元。套餐 B：月费 50 元，流量不限。用多少 GB 以上时 B 更省钱？",
            "answer": "超过 14 GB",
        },
        "standards": [
            ("cms-2022:4.NA.35", "inferred"),
            ("cms-2022:4.NA.37", "inferred"),
            ("cms-2022:4.IP.01", "inferred"),
        ],
        "std_note": "课标未单列方案比较，借函数图象分析、函数表示和真实情境数学化三条要求近似对应",
        "sources": [
            "北京2026 第25题",
        ],
    },
    # ---------------------------------------------------------------- cnm_322
    {
        "draft_id": "draft_192d",
        "split_of": "cnm_192",
        "name": "四边形中的动点与分段讨论",
        "domain": "图形与几何",
        "grade": 8,
        "semester": "下",
        "chapter": "八下 第二十三章 一次函数 综合",
        "type": "application",
        "description": "动点沿四边形边运动时，用时间表示线段，按动点所在边分段写出面积或线段关系式。",
        "mastery_criteria": [
            "能用时间 t 表示动点经过的线段",
            "能按动点位置分段并写出关系式及 t 的范围",
        ],
        "diagnostic_question": {
            "question": "矩形 ABCD 中 AB=6，BC=8。点 P 从 B 出发沿 BC 以每秒 2 个单位运动。设运动 t 秒时 △ABP 的面积为 S，写出 S 与 t 的关系式及 t 的取值范围。",
            "answer": "S=6t，0≤t≤4",
        },
        "standards": [
            ("cms-2022:4.GG.43", "inferred"),
            ("cms-2022:4.NA.38", "inferred"),
        ],
        "std_note": "课标没有写动点问题，以矩形性质为图形背景，并借函数关系中变量变化情况的讨论近似对应",
        "sources": [
            "枣庄2025 第23题",
            "广西2025 第22题",
        ],
    },
    # ---------------------------------------------------------------- cnm_323
    {
        "draft_id": "draft_G1a",
        "gap": "G1",
        "name": "读懂新定义并转化为已学模型",
        "domain": "综合与实践",
        "grade": 9,
        "semester": "上",
        "chapter": "九上 第二十五章 一元二次方程 综合",
        "type": "reasoning",
        "description": "面对陌生的定义或符号规则，先用具体数验证理解，再把条件翻译成方程、不等式或已学的几何关系。",
        "mastery_criteria": [
            "能用一个具体例子检验自己对新定义的理解",
            "能把新定义的条件翻译成已学过的数学关系",
        ],
        "diagnostic_question": {
            "question": "对于实数 a、b，规定 a★b=2a−b。若 x★3=5，求 x 的值。",
            "answer": "4",
        },
        "standards": [
            ("cms-2022:4.GG.55", "inferred"),
            ("cms-2022:4.NA.22", "inferred"),
            ("cms-2022:4.IP.03", "inferred"),
        ],
        "std_note": "课标没有单列新定义题，借定义的意义、代数推理和现实问题数学化三条要求近似对应",
        "sources": [
            "北京2026 第8题",
            "北京2026 第28题",
            "广西2025 第23题",
        ],
    },
    # ---------------------------------------------------------------- cnm_324
    {
        "draft_id": "draft_G1b",
        "gap": "G1",
        "name": "新定义函数：不动点类问题",
        "domain": "数与代数",
        "grade": 9,
        "semester": "上",
        "chapter": "九上 第二十五章 一元二次方程 综合",
        "type": "reasoning",
        "description": "把“函数值等于自变量”这类新定义转化为方程，对一次函数、二次函数讨论解的个数与参数条件。",
        "mastery_criteria": [
            "能把新定义转化为方程并求解",
            "能用判别式讨论二次函数的相应交点个数",
        ],
        "diagnostic_question": {
            "question": "若函数值等于自变量的点叫“不动点”，求函数 y=2x−3 的不动点坐标。",
            "answer": "(3,3)",
        },
        "standards": [
            ("cms-2022:4.NA.39", "inferred"),
            ("cms-2022:4.NA.46", "inferred"),
        ],
        "std_note": "课标未单列不动点，借一次函数表达式和二次函数与一元二次方程的关系近似对应",
        "sources": [
            "江西2025 第22题",
        ],
    },
    # ---------------------------------------------------------------- cnm_325
    {
        "draft_id": "draft_G7a",
        "gap": "G7",
        "name": "坐标系中圆的交点与圆心坐标",
        "domain": "图形与几何",
        "grade": 9,
        "semester": "上",
        "chapter": "九上 第二十九章 圆 综合",
        "type": "procedural",
        "description": "在直角坐标系中，用半径、垂径定理和勾股定理求圆与坐标轴、直线或另一个圆交点的坐标。",
        "mastery_criteria": [
            "能用半径与勾股定理表示交点坐标",
            "能结合对称性判断另一个交点",
        ],
        "diagnostic_question": {
            "question": "⊙O 的圆心在原点，半径为 5。它与直线 y=3 在第一象限的交点 B 的坐标是什么？",
            "answer": "(4,3)",
        },
        "standards": [
            ("cms-2022:4.GG.85", "inferred"),
            ("cms-2022:4.GG.46", "inferred"),
            ("cms-2022:4.GG.45", "inferred"),
        ],
        "std_note": "课标没有写圆在坐标系中的交点计算，借平面直角坐标系、垂径定理和圆的概念三条要求近似对应",
        "sources": [
            "广西2025 第18题",
            "北京2026 第28题",
        ],
    },
    # ---------------------------------------------------------------- cnm_326
    {
        "draft_id": "draft_G7b",
        "gap": "G7",
        "name": "坐标系中的弧长与图形变换描述",
        "domain": "图形与几何",
        "grade": 9,
        "semester": "上",
        "chapter": "九上 第二十九章 圆 综合",
        "type": "application",
        "description": "在坐标系中求由弧围成图形的弧长、周长，并用平移、旋转、轴对称描述一个图形如何变成另一个。",
        "mastery_criteria": [
            "能由圆心角与半径算弧长",
            "能用变换语言描述两个图形的位置关系",
        ],
        "diagnostic_question": {
            "question": "圆心在原点、半径为 4 的圆，位于第一象限的那段弧（从 x 轴到 y 轴）长度是多少？",
            "answer": "2π",
        },
        "standards": [
            ("cms-2022:4.GG.53", "inferred"),
            ("cms-2022:4.GG.85", "inferred"),
        ],
        "std_note": "课标没有写坐标系中的弧与变换描述，借弧长计算和平面直角坐标系两条要求近似对应",
        "sources": [
            "广西2025 第18题",
            "北京2026 第28题",
        ],
    },
    # ---------------------------------------------------------------- cnm_327
    {
        "draft_id": "draft_G13a",
        "gap": "G13",
        "name": "定角定弦与隐圆",
        "domain": "图形与几何",
        "grade": 9,
        "semester": "上",
        "chapter": "九上 第三十章 直线与圆的位置关系 综合",
        "type": "reasoning",
        "description": "动点对定线段所张的角为定值时（如直角），该动点在某个圆上；先找出圆心与半径，再用圆的性质解题。",
        "mastery_criteria": [
            "能从定角（含直角）判断动点轨迹是圆",
            "能确定圆心与半径",
        ],
        "diagnostic_question": {
            "question": "线段 AB=4，点 P 满足 ∠APB=90°。点 P 在以什么为直径的圆上？该圆的半径是多少？",
            "answer": "以 AB 为直径，半径 2",
        },
        "standards": [
            ("cms-2022:4.GG.47", "inferred"),
            ("cms-2022:4.GG.45", "inferred"),
        ],
        "std_note": "课标未单列隐圆，借圆周角定理（直径所对的圆周角是直角）和圆的概念近似对应，隐圆这一说法不在条文里",
        "sources": [
            "北京2026 第28题",
            "枣庄2025 第23题",
        ],
    },
    # ---------------------------------------------------------------- cnm_328
    {
        "draft_id": "draft_G13b",
        "gap": "G13",
        "name": "点与圆的最值",
        "domain": "图形与几何",
        "grade": 9,
        "semester": "上",
        "chapter": "九上 第三十章 直线与圆的位置关系 综合",
        "type": "reasoning",
        "description": "动点在圆上运动时，定点到动点距离的最大值、最小值分别是定点到圆心的距离加、减半径。",
        "mastery_criteria": [
            "能画出过圆心的直线确定最近点与最远点",
            "能用“到圆心距离±半径”求最值",
        ],
        "diagnostic_question": {
            "question": "⊙O 的半径为 3，点 A 到圆心 O 的距离 OA=7。点 P 在圆上运动，求 AP 的最小值。",
            "answer": "4",
        },
        "standards": [
            ("cms-2022:4.GG.45", "inferred"),
            ("cms-2022:4.GG.25", "inferred"),
        ],
        "std_note": "课标没有写点圆最值，借点与圆的位置关系和三角形三边关系近似对应",
        "sources": [
            "枣庄2025 第23题",
            "北京2026 第28题",
        ],
    },
    # ---------------------------------------------------------------- cnm_329
    {
        "draft_id": "draft_192c",
        "split_of": "cnm_192",
        "name": "折叠后的相似与全等综合",
        "domain": "图形与几何",
        "grade": 9,
        "semester": "下",
        "chapter": "九下 第三十一章 相似 综合",
        "type": "reasoning",
        "description": "折叠产生直角或等角后，识别新出现的相似三角形或全等三角形，用比例或对应边求线段。",
        "mastery_criteria": [
            "能从折叠中找出新的直角、等角",
            "能用相似比或勾股方程求线段长",
        ],
        "diagnostic_question": {
            "question": "矩形 ABCD 中 AB=6，BC=8。沿 AF 折叠，使点 B 落在对角线 AC 上的点 E 处，折痕交 BC 于 F。求 BF 的长。",
            "answer": "3",
        },
        "standards": [
            ("cms-2022:4.GG.74", "inferred"),
            ("cms-2022:4.GG.60", "inferred"),
            ("cms-2022:4.GG.35", "inferred"),
        ],
        "std_note": "课标没有写折叠综合，借相似三角形判定、轴对称性质和勾股定理三条要求近似对应",
        "sources": [
            "内蒙古2025 第18题",
            "枣庄2025 第23题",
        ],
    },
    # ---------------------------------------------------------------- cnm_330
    {
        "draft_id": "draft_G6a",
        "gap": "G6",
        "name": "类比探究：由特殊到一般",
        "domain": "图形与几何",
        "grade": 9,
        "semester": "下",
        "chapter": "九下 第三十一章 相似 综合",
        "type": "reasoning",
        "description": "先在正方形等特殊图形中发现结论，再把条件一般化（如改成菱形、改变角度），判断结论是否仍成立并说明理由。",
        "mastery_criteria": [
            "能在特殊情形中归纳结论",
            "能改变条件后判断结论是否变化并给出理由",
        ],
        "diagnostic_question": {
            "question": "菱形 ABCD 中 ∠ABC=60°，较短的对角线与边长的比是多少？",
            "answer": "1",
        },
        "standards": [
            ("cms-2022:4.GG.57", "inferred"),
            ("cms-2022:4.GG.58", "inferred"),
            ("cms-2022:4.IP.02", "inferred"),
        ],
        "std_note": "课标未单列类比探究，借证明意义、反例的作用和综合分析问题三条要求近似对应",
        "sources": [
            "广西2025 第23题",
            "江西2025 第23题",
            "北京2026 第27题",
        ],
    },
    # ---------------------------------------------------------------- cnm_331
    {
        "draft_id": "draft_G5a",
        "gap": "G5",
        "name": "测量方案的数学建模",
        "domain": "综合与实践",
        "grade": 9,
        "semester": "下",
        "chapter": "九下 第三十二章 锐角三角函数 综合",
        "type": "modeling",
        "description": "把不可直接测量的长度转化为可测量的量，抽象出直角三角形或相似三角形模型，计算后判断是否符合要求。",
        "mastery_criteria": [
            "能画出示意图并抽象出几何模型",
            "能用三角函数或相似计算，并与要求比较作出判断",
        ],
        "diagnostic_question": {
            "question": "在距树底 20 m 处测得树顶的仰角为 45°，测量者眼睛离地 1.5 m。求树高。",
            "answer": "21.5 m",
        },
        "standards": [
            ("cms-2022:4.GG.80", "inferred"),
            ("cms-2022:4.GG.77", "inferred"),
            ("cms-2022:4.IP.02", "inferred"),
        ],
        "std_note": "课标没有单列测量方案建模，借解直角三角形、相似的实际应用和综合分析问题三条要求近似对应",
        "sources": [
            "枣庄2025 第21题",
        ],
    },
]

# 已有节点的补丁。
#   pre   补丁前的字段值，必须与入库前 data/topics.json 实测一致（ing_lib.strip_own 用它还原基线）；
#   post  目标字段，std_note 写进 post 里每条 standards 的 note；
#   move_to_chapter  存在时表示该节点被迁到 post["chapter"]，数组位置随之后移（design.md D1）。
PATCHES = {
    "cnm_192": {
        "pre": {
            "grade": 8,
            "semester": "下",
            "chapter": "八下 第二十一章 四边形 综合",
            "standards": [],
        },
        "post": {
            "grade": 9,
            "semester": "下",
            "chapter": "九下 第三十一章 相似 综合",
            "standards": [
                ("cms-2022:4.GG.60", "inferred"),
                ("cms-2022:4.GG.35", "inferred"),
                ("cms-2022:4.GG.43", "inferred"),
            ],
            "std_note": "课标没有写折叠与动点，折叠按轴对称、折叠列方程按勾股定理、矩形背景按矩形性质近似对应",
        },
        "move_to_chapter": True,
    },
    "cnm_130": {
        "pre": {
            "standards": [],
        },
        "post": {
            "standards": [
                ("cms-2022:4.GG.26", "inferred"),
                ("cms-2022:4.GG.57", "inferred"),
            ],
            "std_note": "课标没有写倍长中线、截长补短等模型，借全等三角形的对应关系和证明格式两条要求近似对应",
        },
    },
}

# 章节布局：每个章下新增节点（以及被迁入的 cnm_192）的顺序，章的先后与 design.md 3.2 节方案表一致。
# 键是“册 第N章 章名”，章名与册、章号必须是现有 data/topics.json 里已有的章；节部分统一写「综合」。
# 章内顺序就是 plan_layout + assign_ids 的结果顺序；被迁移的 cnm_192 排在所属章新增节点最后。
LAYOUT = {
    "八上 第十五章 轴对称": ["draft_G6b", "draft_G3a"],                      # cnm_316, cnm_317
    "八下 第二十章 勾股定理": ["draft_G3b"],                                 # cnm_318
    "八下 第二十一章 四边形": ["draft_192a", "draft_192b"],                  # cnm_319, cnm_320（cnm_192 由此迁出）
    "八下 第二十二章 函数": ["draft_G5b"],                                   # cnm_321
    "八下 第二十三章 一次函数": ["draft_192d"],                              # cnm_322
    "九上 第二十五章 一元二次方程": ["draft_G1a", "draft_G1b"],              # cnm_323, cnm_324
    "九上 第二十九章 圆": ["draft_G7a", "draft_G7b"],                        # cnm_325, cnm_326
    "九上 第三十章 直线与圆的位置关系": ["draft_G13a", "draft_G13b"],        # cnm_327, cnm_328
    "九下 第三十一章 相似": ["draft_192c", "draft_G6a", "cnm_192"],          # cnm_329, cnm_330, 之后是迁入的 cnm_192
    "九下 第三十二章 锐角三角函数": ["draft_G5a"],                           # cnm_331
}
