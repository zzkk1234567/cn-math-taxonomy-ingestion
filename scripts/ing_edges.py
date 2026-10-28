"""47 条新增先修边的数据模块（唯一权威来源）。

由 ing_freeze.py --emit 从草稿生成的骨架。端点是 draft_ id 或已有的 cnm_xxx。
任务 1.3 改写 14 条不足 9 个汉字的理由，并给 cnm_192 的 4 条新边补理由（reason 现为空串）。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

# (topicId, prerequisiteId, strength, reason)
EDGES = [
    ("draft_192a", "cnm_132", "hard", "折叠的性质就是轴对称的性质"),
    ("draft_192a", "cnm_121", "hard", "对应边角相等来自全等三角形的性质"),

    ("draft_192b", "draft_192a", "hard", "先要找出折叠产生的相等线段"),
    ("draft_192b", "cnm_176", "hard", "用勾股定理建立方程"),
    ("draft_192b", "cnm_042", "soft", "折叠后列出的方程常需移项合并来求解"),

    ("draft_192c", "draft_192b", "hard", "在勾股列方程的基础上加入相似"),
    ("draft_192c", "cnm_271", "hard", "需要判定并使用相似三角形"),

    ("draft_192d", "cnm_191", "hard", "在特殊四边形背景下讨论"),
    ("draft_192d", "cnm_209", "hard", "用函数关系式刻画随时间的变化"),

    ("draft_G1a", "cnm_071", "hard", "需要理解定义、命题的含义"),
    ("draft_G1a", "cnm_029", "soft", "代入求值是检验理解的常用手段"),

    ("draft_G1b", "draft_G1a", "hard", "先具备读懂新定义的能力"),
    ("draft_G1b", "cnm_205", "hard", "一次函数解析式与方程联立"),
    ("draft_G1b", "cnm_223", "hard", "二次函数情形用判别式讨论"),

    ("draft_G6a", "cnm_130", "hard", "类比探究常用全等与辅助线证明"),
    ("draft_G6a", "cnm_271", "hard", "一般化后常转为相似关系"),
    ("draft_G6a", "cnm_189", "soft", "特殊四边形性质是常见背景"),

    ("draft_G6b", "cnm_140", "hard", "含30°角的直角三角形性质"),
    ("draft_G6b", "cnm_133", "hard", "线段垂直平分线的性质"),
    ("draft_G6b", "cnm_125", "hard", "作垂线构造直角三角形后，用 HL 判定证明全等"),
    ("draft_G6b", "cnm_130", "soft", "特殊角图形中作辅助线，常用到全等的常见模型"),

    ("draft_G3a", "cnm_137", "hard", "等腰三角形是最常见的分类背景"),
    ("draft_G3a", "cnm_115", "hard", "分类讨论求角度时，要用内角和定理列式并检验"),

    ("draft_G3b", "draft_G3a", "hard", "存在性问题要先会按不同情形分类讨论，再逐类检验"),
    ("draft_G3b", "cnm_174", "hard", "坐标系中用勾股表示距离"),
    ("draft_G3b", "cnm_099", "soft", "范围问题常转为不等式组"),

    ("draft_G13a", "cnm_254", "hard", "直径所对的圆周角是直角"),
    ("draft_G13a", "cnm_253", "hard", "同弧所对圆周角相等"),
    ("draft_G13a", "cnm_259", "hard", "判断动点在圆上、圆内还是圆外，要用点与圆的位置关系"),

    ("draft_G13b", "draft_G13a", "hard", "动点在圆上运动的前提，是先找出隐含的圆"),
    ("draft_G13b", "cnm_111", "hard", "三角形三边关系给出最值依据"),

    ("draft_G7a", "cnm_082", "hard", "求交点坐标要先会在平面直角坐标系中表示点的坐标"),
    ("draft_G7a", "cnm_251", "hard", "求圆心坐标和弦的端点，要用垂径定理作垂线取中点"),
    ("draft_G7a", "cnm_174", "hard", "已知半径和弦的一半，用勾股定理求交点的坐标"),

    ("draft_G7b", "draft_G7a", "hard", "先会求圆的交点与圆心"),
    ("draft_G7b", "cnm_256", "hard", "求弧围成图形的周长，要先会用弧长公式计算弧长"),
    ("draft_G7b", "cnm_244", "soft", "描述一个图形如何变成另一个，要会说明旋转的中心和角度"),

    ("draft_G5a", "cnm_279", "hard", "测量高度和距离常用仰角、俯角转化为直角三角形"),
    ("draft_G5a", "cnm_274", "hard", "相似三角形的实际应用"),
    ("draft_G5a", "cnm_262", "soft", "含圆的测量情境需要切线性质"),

    ("draft_G5b", "cnm_198", "hard", "函数的表格、图象、解析式表示"),
    ("draft_G5b", "cnm_197", "hard", "读取数据和估读图象，需要先会从函数图象中获取信息"),
    ("draft_G5b", "cnm_098", "soft", "方案比较常转为不等式"),

    ("cnm_192", "draft_192a", "hard", "折叠题的第一步是找出折叠的对应关系，即对应点、对应边和对应角"),
    ("cnm_192", "draft_192b", "hard", "折叠综合题常设未知线段为 x，在直角三角形中用勾股定理列方程"),
    ("cnm_192", "draft_192c", "hard", "折叠后常出现新的相似或全等三角形，需要综合运用比例与对应边求解"),
    ("cnm_192", "draft_192d", "hard", "四边形中动点沿边运动时，需要按所在边分段讨论并写出关系式"),
]
