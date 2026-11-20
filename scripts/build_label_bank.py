# -*- coding: utf-8 -*-
"""
build_label_bank.py
构建封闭标签库统一本体 (Label Bank) - 版本 v1.3.0
整合：
- topics.json & draft_nodes.json -> KP (Knowledge Points)
- zhuyuchen_exam_points.json -> EP (Exam Points)
- models.json micro_skills & verified_solutions -> SK (Micro Skills)
- models.json & canonical_solving_templates.json -> MOD (Problem Solving Models) 并补齐 19 类模型的 negative_cases
- 初中数学 8 大解题思想与通法 -> Method
- 12+ 项典型易错认知 -> Misconception
- 初中新课标六大核心素养 -> Competency
输出目标：cn-math-taxonomy/data/label_bank.json
"""

import json
import os
import sys

def build_label_bank():
    # 根目录与数据目录定位
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    data_dir = os.path.join(root_dir, 'cn-math-taxonomy', 'data')

    # 1. 读取已有源文件
    models_path = os.path.join(data_dir, 'models.json')
    with open(models_path, 'r', encoding='utf-8') as f:
        models_raw = json.load(f)

    ep_path = os.path.join(data_dir, 'zhuyuchen_exam_points.json')
    with open(ep_path, 'r', encoding='utf-8') as f:
        ep_raw = json.load(f)

    templates_path = os.path.join(root_dir, 'canonical_solving_templates.json')
    with open(templates_path, 'r', encoding='utf-8') as f:
        templates_raw = json.load(f)

    topics_path = os.path.join(data_dir, 'topics.json')
    with open(topics_path, 'r', encoding='utf-8') as f:
        topics_raw = json.load(f)

    draft_nodes_path = os.path.join(root_dir, 'cn-math-taxonomy', 'exam-validation', 'draft_nodes.json')
    draft_nodes_raw = {}
    if os.path.exists(draft_nodes_path):
        with open(draft_nodes_path, 'r', encoding='utf-8') as f:
            draft_nodes_raw = json.load(f)

    verified_solutions_path = os.path.join(root_dir, 'verified_solutions.json')
    verified_solutions_raw = {}
    if os.path.exists(verified_solutions_path):
        with open(verified_solutions_path, 'r', encoding='utf-8') as f:
            verified_solutions_raw = json.load(f)

    # 2. 构建 19 类核心模型的 negative_cases 深度反例知识卡片
    negative_cases_map = {
        "model_linear_function_extremum": [
            {
                "confusing_model": "model_perpendicular_shortest",
                "confusing_model_name": "垂线段最短模型",
                "discrimination_dimension": "动点数与距离形式（双线段折线和/差 vs 单点到直线单一垂线段）",
                "positive_features": "两个定点、一条定直线、一个动点在直线上运动，求 PA+PB 最小值或 |PA-PB| 最大值。",
                "negative_features": "动点到直线的单一距离 d 最小，或定点到动点轨迹的距离，无需作对称点。",
                "decision_rule": "遇两定点求和差折线最值作对称（两点之间线段最短）；遇点到线单一距离直接作垂线（垂线段最短）。"
            },
            {
                "confusing_model": "model_hu_bu_gui",
                "confusing_model_name": "胡不归模型 (PA + k*PB)",
                "discrimination_dimension": "线段系数比（系数为 1 vs 系数 k!=1 且 0<k<1）",
                "positive_features": "PA 与 PB 系数均为 1，直接关于直线作对称点连接。",
                "negative_features": "线段带有非 1 系数形如 PA + k*PB (0<k<1)，动点在直线上。",
                "decision_rule": "系数相等为将军饮马；系数不等构造三角函数辅助角转化为垂线段（胡不归）。"
            }
        ],
        "model_inverse_variation_area": [
            {
                "confusing_model": "model_linear_function_triangle_area",
                "confusing_model_name": "一次函数截距面积模型",
                "discrimination_dimension": "面积恒定性（常数不变性 vs 坐标截距依赖）",
                "positive_features": "双曲线 y=k/x 上动点向坐标轴引垂线，矩形面积为 |k|，直角三角形面积为 1/2|k|，与动点位置无关。",
                "negative_features": "直线与两坐标轴围成的直角三角形面积依赖截距乘积 1/2|x_0 * y_0|，位置变动面积随之改变。",
                "decision_rule": "动点在双曲线上向轴引垂线直接利用 |k| 恒定性割补；直线围成面积需先联立待定系数求交点坐标。"
            },
            {
                "confusing_model": "model_quadratic_vertical_horizontal_area",
                "confusing_model_name": "二次函数铅垂高水平宽求面积模型",
                "discrimination_dimension": "几何曲线类型与极值特征（反比例面积不变 vs 抛物线割补二次函数极值）",
                "positive_features": "反比例函数分支上的四边形或三角形面积平移拆分，代数乘积 xy=k 抵消。",
                "negative_features": "抛物线上动点形成的弦长三角形，需过动点作 y 轴平行线求铅垂高 h(x)，建立二次函数求最值。",
                "decision_rule": "双曲线问题利用恒等式 xy=k；抛物线动点面积问题立足铅垂高水平宽构建二次函数解析式。"
            }
        ],
        "model_hidden_apollonius_circle": [
            {
                "confusing_model": "model_fixed_length_sweep",
                "confusing_model_name": "定长线段扫过区域模型",
                "discrimination_dimension": "轨迹形态（圆周/圆弧 vs 平行四边形/环形区域）",
                "positive_features": "定点定长（OP=R）、定弦定角（圆周角定理）、直角对直径，动点轨迹为严格圆弧。",
                "negative_features": "线段平行移动或平移翻转扫过的多边形区域，轨迹边界为平行线或直线段。",
                "decision_rule": "发现固定直角（90°）或固定夹角对定弦，动点必在隐形圆上；单纯平移滑动动点轨迹为直线段。"
            },
            {
                "confusing_model": "model_apollonius_circle",
                "confusing_model_name": "阿氏圆模型 (定比圆)",
                "discrimination_dimension": "轨迹约束几何条件（定角/定点距 vs 动点到两定点距离之比为常数）",
                "positive_features": "动点到单一固定圆心距离恒定，或定弦对定角，直接画外接圆即可确定圆心与半径。",
                "negative_features": "动点 P 满足 PA/PB = k (k != 1)，轨迹为阿氏圆，圆心不在两定点中点。",
                "decision_rule": "定角定弦画外接圆；定比动点需找内分点与外分点或母子相似化简比例线段。"
            }
        ],
        "model_quadratic_geometric_synthesis": [
            {
                "confusing_model": "model_pure_geometric_construction",
                "confusing_model_name": "纯几何无坐标综合题",
                "discrimination_dimension": "解题方法范式（代数函数解析式设参联立 vs 纯综合几何辅助线）",
                "positive_features": "抛物线已知解析式，动点在抛物线上，求直角三角形/等腰三角形/平行四边形存在性。",
                "negative_features": "无坐标系或抛物线条件，纯三角形全等、相似或圆定理推导。",
                "decision_rule": "动点在抛物线上必设坐标 (t, at^2+bt+c)，用代数距离公式或斜率垂直关系列方程求解并分类讨论。"
            },
            {
                "confusing_model": "model_quadratic_algebraic_vieta",
                "confusing_model_name": "纯代数一元二次方程根系模型",
                "discrimination_dimension": "几何直观与图形依存度（抛物线几何图形存在性 vs 纯代数判别式与韦达定理）",
                "positive_features": "问题核心是平面内点的几何构型（菱形、直角、面积等）与抛物线交点。",
                "negative_features": "不涉及几何图形与抛物线图像，纯代数方程根的符号、整数根分布。",
                "decision_rule": "几何图形存在性立足图形顶点分类；纯代数根分布立足 Delta、两根之和、两根之积。"
            }
        ],
        "model_hand_in_hand": [
            {
                "confusing_model": "model_three_equal_angles",
                "confusing_model_name": "一线三等角模型",
                "discrimination_dimension": "几何顶点拓扑（共公共顶点旋转 vs 共共线直线三顶点）",
                "positive_features": "两等顶角的等腰三角形（或等边、等腰直角）共顶点，绕公共顶点旋转产生全等。",
                "negative_features": "三个相等的角顶点共线排布在同一条直线上，利用平角互补产生内角相等传递相似/全等。",
                "decision_rule": "共顶点旋转为手拉手（对应连线相等且夹角等于旋转角）；共线排列为一线三等角（K字型）。"
            },
            {
                "confusing_model": "model_half_angle",
                "confusing_model_name": "半角模型",
                "discrimination_dimension": "角的大小关系与旋转辅助线（两等角旋转全等 vs 角含半角旋转拼合）",
                "positive_features": "两个共顶点的完整等角图形（如两个等腰直角三角板共直角顶点），无倍角关系。",
                "negative_features": "从公共顶点引出一个角恰为大角的一半（如正方形中含 45°角），需将外侧三角形旋转拼合。",
                "decision_rule": "两等腰旋转对应边全等为手拉手；半角在中间需旋转外角补成对称全等为半角模型。"
            }
        ],
        "model_half_angle": [
            {
                "confusing_model": "model_hand_in_hand",
                "confusing_model_name": "手拉手模型",
                "discrimination_dimension": "半角倍半特征（90°含45°或120°含60°旋转拼大角 vs 双全等图形同角旋转）",
                "positive_features": "顶点处大角固定，内部夹着其一半大小的旋转角，辅助线必为将一侧三角形旋转至另一侧重合。",
                "negative_features": "无半角关系，单纯两个独立等腰三角形共顶点旋转。",
                "decision_rule": "看到 90°含45°或 120°含60°且动角两边交外侧两边，必用半角模型旋转拼角。"
            },
            {
                "confusing_model": "model_opposite_supplementary",
                "confusing_model_name": "对角互补模型",
                "discrimination_dimension": "四边形内角条件（对角互补对边相等 vs 单顶点内角含半角）",
                "positive_features": "单顶点处有一个半角，主要考查折线段和展开（如 EF=BE+DF）。",
                "negative_features": "凸四边形两对角和为 180°，且邻边相等，通过作垂线或绕顶点旋转转化。",
                "decision_rule": "半角在内旋转翻折求线段和为半角模型；四边形对角互补作双垂线或四点共圆为对角互补模型。"
            }
        ],
        "model_three_equal_angles": [
            {
                "confusing_model": "model_hand_in_hand",
                "confusing_model_name": "手拉手全等模型",
                "discrimination_dimension": "基准线与顶点分布（一条直线上三个等角 vs 一个公共旋转顶点）",
                "positive_features": "三个等角的顶点全都在同一直线上，通过两角互补传递内角相等，证明两端三角形相似或全等。",
                "negative_features": "两等腰三角形共用一个顶点，顶点非同一直线上的三点排列。",
                "decision_rule": "三个顶点都在直线上是一线三等角；一个定点旋转是手拉手。"
            },
            {
                "confusing_model": "model_three_perpendicular",
                "confusing_model_name": "三垂直模型（K字模型）",
                "discrimination_dimension": "等角角度类型（任意锐角/钝角 alpha vs 特化为 90° 直角）",
                "positive_features": "三个等角为任意角（如 60°、120° 或锐角 alpha），三角形通常为相似关系。",
                "negative_features": "三个等角严格为 90° 直角，形成经典 K 字型直角三角形全等或相似。",
                "decision_rule": "角度为 90° 时直接使用三垂直K字全等（横平竖直坐标投影）；非 90° 时利用相似比。"
            }
        ],
        "model_opposite_supplementary": [
            {
                "confusing_model": "model_cyclic_quadrilateral",
                "confusing_model_name": "圆内接四边形托勒密定理模型",
                "discrimination_dimension": "初中几何解法规范（旋转/双垂线初中通法 vs 高中圆内接托勒密定理）",
                "positive_features": "四边形对角互补且有一组邻边相等，辅助线作法为绕公共顶点旋转或作两角平分线垂线段。",
                "negative_features": "四边形邻边不相等，仅对角互补，属于四点共圆角平分线定理或相似。",
                "decision_rule": "对角互补且有邻边相等必用旋转法或双垂线法；邻边不等则利用圆周角同弧性质。"
            },
            {
                "confusing_model": "model_angle_bisector",
                "confusing_model_name": "角平分线对称模型",
                "discrimination_dimension": "对称轴类型（对角互补旋转对称 vs 角平分线轴对称）",
                "positive_features": "四边形两不相邻角和为 180°，通过旋转将互补角补成平角（180°直线）。",
                "negative_features": "已知一条射线平分一个角，向两边作垂线或沿角平分线翻折。",
                "decision_rule": "两个内角互补补成一条直线用对角互补；一个角被平分用角平分线性质。"
            }
        ],
        "model_midpoint_rotation": [
            {
                "confusing_model": "model_midpoint_double_median",
                "confusing_model_name": "倍长中线模型",
                "discrimination_dimension": "图形运动类型（围绕中点刚体旋转定角 vs 沿中线反向延长等长）",
                "positive_features": "含有线段中点，同时存在 90° 或特殊角度的垂直/旋转条件，以中点为中心旋转构造全等。",
                "negative_features": "三角形中只有一条中线或中点，无旋转角条件，沿中线延长一倍构造平行四边形全等。",
                "decision_rule": "有中点且有特殊旋转角（如直角）选中点旋转；仅有中点且求线段和差取值范围选倍长中线。"
            },
            {
                "confusing_model": "model_central_symmetry_drawing",
                "confusing_model_name": "中心对称几何作图",
                "discrimination_dimension": "考查重点（动态综合证明计算 vs 基础作图对称中心求坐标）",
                "positive_features": "综合证明题，中点为旋转中心，带动动点或折线旋转构造几何关系。",
                "negative_features": "网格或坐标系基础作图题，求对应点坐标或对称中心坐标。",
                "decision_rule": "求坐标与作图为中心对称；综合几何证明线段相等与垂直为中点旋转模型。"
            }
        ],
        "model_figure8_dart": [
            {
                "confusing_model": "model_x_similarity",
                "confusing_model_name": "X字型相似模型",
                "discrimination_dimension": "几何维度（角度和差守恒 vs 线段比例与相似三角形）",
                "positive_features": "仅涉及三角形内外角和与对顶角性质（角A+角B=角C+角D），用于快速导角与角度转移。",
                "negative_features": "涉及平行线或线段成比例（OA/OD=OB/OC），用于求解线段长度。",
                "decision_rule": "纯角转移用 8 字角/飞镖模型（外角定理）；求线段长用 X 字相似。"
            },
            {
                "confusing_model": "model_triangle_exterior_angle",
                "confusing_model_name": "单三角形外角性质题",
                "discrimination_dimension": "图形复合度（双三角形对顶相交/凹四边形 vs 单一三角形外角）",
                "positive_features": "两相交线段形成 8 字形或凹四边形飞镖，多角传递关系。",
                "negative_features": "单个三角形的一条边延长形成外角，直接等于不相邻两内角和。",
                "decision_rule": "复合交错图形用 8 字模型；单一三角形外角直接用外角定理。"
            }
        ],
        "model_angle_bisector": [
            {
                "confusing_model": "model_perpendicular_bisector",
                "confusing_model_name": "线段垂直平分线模型",
                "discrimination_dimension": "几何研究对象（角的对称轴 vs 线段的对称轴）",
                "positive_features": "已知一条射线平分一个角，性质：角平分线上的点到角两边的距离相等。",
                "negative_features": "已知一条直线垂直且平分一条线段，性质：垂直平分线上的点到线段两端点距离相等。",
                "decision_rule": "到角两边距离相等判定角平分线；到线段两端距离相等判定垂直平分线。"
            },
            {
                "confusing_model": "model_median_area_bisector",
                "confusing_model_name": "中线面积等分模型",
                "discrimination_dimension": "等分目标（等分角 vs 等分线段与面积）",
                "positive_features": "从顶点出发将内角平分为两个相等的角，不一定平分对边或面积（除非等腰）。",
                "negative_features": "从顶点出发连接对边中点，平分对边且平分三角形面积，不一定平分内角。",
                "decision_rule": "角平分线不等于中线，切勿在非等腰三角形中把角平分线当作对边中线使用。"
            }
        ],
        "model_intercept_extend": [
            {
                "confusing_model": "model_midpoint_double_median",
                "confusing_model_name": "倍长中线模型",
                "discrimination_dimension": "辅助线出发点与条件（无中点但有线段和差关系 vs 有明确中点）",
                "positive_features": "结论为线段和差形如 a+b=c，题目无中点条件，在较长线段截取一段等于较短线段构造全等。",
                "negative_features": "题目明确给出中点或中线，沿中线反向延长相等长度构造对顶全等。",
                "decision_rule": "看到 a+b=c 且无中点用截长补短；看到中点或中线用倍长中线。"
            },
            {
                "confusing_model": "model_pythagorean_algebra",
                "confusing_model_name": "勾股定理代数方程求线段",
                "discrimination_dimension": "求解策略（纯几何全等构造线段转化 vs 设未知数列勾股方程）",
                "positive_features": "通过在图形内部截取或外部延长直接构造全等三角形完成线段代换证明。",
                "negative_features": "在直角三角形中设未知数 x，利用勾股定理列出一元二次方程求解数值。",
                "decision_rule": "证明线段和差恒等式优先截长补短；计算特定未知线段长度优先设参列方程。"
            }
        ],
        "model_midpoint_four": [
            {
                "confusing_model": "model_intercept_extend",
                "confusing_model_name": "截长补短模型",
                "discrimination_dimension": "已知条件标志（明确存在中点中位线 vs 只有线段长度关系）",
                "positive_features": "条件明确出现中点（斜边中点、底边中点、两边中点、中线），直接调用中点四大招。",
                "negative_features": "题目无中点，仅有角平分线和线段和差，需自行构造全等。",
                "decision_rule": "中点四大招：倍长中线、斜边中线、中位线、三线合一；无中点勿强行取中点。"
            },
            {
                "confusing_model": "model_trapezoid_parallel_shift",
                "confusing_model_name": "梯形平移腰与高辅助线模型",
                "discrimination_dimension": "图形特征（任意三角形中点 vs 梯形上下底平行辅助线）",
                "positive_features": "三角形或四边形中有中点，通过连接或延长中点构造全等或中位线。",
                "negative_features": "四边形两底平行且两腰不平行，通过平移一腰或作两条高解决。",
                "decision_rule": "中点连线构中位线；梯形腰平移构平行四边形与三角形。"
            }
        ],
        "model_three_perpendicular": [
            {
                "confusing_model": "model_three_equal_angles",
                "confusing_model_name": "一线三等角一般模型",
                "discrimination_dimension": "直角特化与坐标投影（严格 90° 直角 K字型全等 vs 任意非直角三等角相似）",
                "positive_features": "平角直线上三个角均为 90°，两直角三角形全等，具有极强的坐标系横纵坐标投影直观。",
                "negative_features": "平角直线上三个角为非 90°（如 60° 或 120°），两三角形相似但对应边不垂直坐标轴。",
                "decision_rule": "直角三垂直可直接利用水平宽与铅垂高互换求坐标；斜角三等角需列相似比乘积。"
            },
            {
                "confusing_model": "model_double_perpendicular_projection",
                "confusing_model_name": "双垂直母子相似模型（射影定理）",
                "discrimination_dimension": "几何构型与共线平角（三顶点共线平角 vs 直角三角形斜边上的高）",
                "positive_features": "三个直角顶点共线，位于直线的同侧形成 K 字型，两直角三角形并列。",
                "negative_features": "一个大直角三角形，从直角顶点向斜边作垂线，母子两直角三角形嵌套包含。",
                "decision_rule": "并列并排直角共线为三垂直（K字型）；直角三角形高线嵌套为双垂直（母子相似）。"
            }
        ],
        "model_hu_bu_gui": [
            {
                "confusing_model": "model_linear_function_extremum",
                "confusing_model_name": "将军饮马轴对称模型",
                "discrimination_dimension": "线段系数比（系数为 1 vs 系数 0<k<1）",
                "positive_features": "求 PA + k*PB 最小值，0 < k < 1，动点 P 在定直线上，必须构造辅助角将 k*PB 转化为垂线段。",
                "negative_features": "求 PA + PB 最小值，两线段系数均为 1，直接作轴对称点连线。",
                "decision_rule": "系数不等（带小于1系数）构造角胡不归；系数全为1对称连线将军饮马。"
            },
            {
                "confusing_model": "model_apollonius_circle",
                "confusing_model_name": "阿氏圆模型",
                "discrimination_dimension": "动点运动轨迹（定直线 vs 定圆周）",
                "positive_features": "动点 P 的轨迹为定直线，通过作辅助角 sin/cos theta = k 将折线化垂线段最短。",
                "negative_features": "动点 P 的轨迹为圆周，通过圆内/圆外母子相似点转化线段比。",
                "decision_rule": "动点在直线上且求 PA+k*PB 选胡不归；动点在圆上且求 PA+k*PB 选阿氏圆。"
            }
        ],
        "model_apollonius_circle": [
            {
                "confusing_model": "model_hu_bu_gui",
                "confusing_model_name": "胡不归模型",
                "discrimination_dimension": "动点运动轨迹形态（圆周轨迹 vs 直线轨迹）",
                "positive_features": "动点在圆周上运动，求 PA + k*PB 或 |PA - k*PB| 最值，构造相似比求基准点转换线段。",
                "negative_features": "动点在直线上运动，作辅助角转化垂线段。",
                "decision_rule": "圆上动点带系数最值必为阿氏圆；直线上动点带系数最值为胡不归。"
            },
            {
                "confusing_model": "model_hidden_apollonius_circle",
                "confusing_model_name": "定角定弦隐形圆模型",
                "discrimination_dimension": "动点生成几何定义（到两定点距离比为常数 vs 动角顶点对定弦圆周角）",
                "positive_features": "条件直接给出 PA:PB=k，或通过动点与两定点比例约束确定轨迹为圆。",
                "negative_features": "条件给出定弦对定角（如 ∠APB=45°），利用圆周角定理确定外接圆轨迹。",
                "decision_rule": "定角对定弦是圆周角隐形圆；距离之比为常数（非1）是阿氏圆。"
            }
        ],
        "model_fermat_point": [
            {
                "confusing_model": "model_linear_function_extremum",
                "confusing_model_name": "将军饮马双动点模型",
                "discrimination_dimension": "动点约束与求和对象（动点在平面内任意自由运动到三定点距离和 vs 动点在定线上）",
                "positive_features": "动点 P 在三角形内部自由移动，求 PA+PB+PC 最小值，通过绕顶点旋转 60° 转化为四点共线。",
                "negative_features": "动点 P 限制在直线上或多边形边上运动，求折线距离和。",
                "decision_rule": "平面内自由动点到三定点距离和最小为费马点（旋转60°）；动点受直线约束为将军饮马。"
            },
            {
                "confusing_model": "model_triangle_centroid_orthocenter",
                "confusing_model_name": "三角形重心/垂心性质",
                "discrimination_dimension": "几何优化极值点 vs 基础几何三角形五心交点",
                "positive_features": "距离和最值极值优化问题，各角小于 120° 时对三边张角均为 120°。",
                "negative_features": "三条中线的交点（重心）或三条高的交点（垂心），不具备距离和最小值性质。",
                "decision_rule": "三距离和最小是费马点（旋转60°共线）；平分面积中线交点是重心。"
            }
        ],
        "model_melon_bean": [
            {
                "confusing_model": "model_midpoint_rotation",
                "confusing_model_name": "中点旋转轨迹模型",
                "discrimination_dimension": "主动点-从动点联动映射（相似定比旋转放缩 vs 刚体全等中心对称）",
                "positive_features": "主动点在定线/圆上移动，从动点与主动点连线绕定点旋转固定角度且长度成固定比例（定角定比），轨迹相似。",
                "negative_features": "旋转比例严格为 1（等长），且为 180° 中心对称，属于特殊全等变换。",
                "decision_rule": "从动点由定角定比联动生成为瓜豆原理（直变直、圆变圆）；无定角定比仅中点用中点旋转。"
            },
            {
                "confusing_model": "model_quadratic_algebraic_parameter_elimination",
                "confusing_model_name": "代数参数消元轨迹法",
                "discrimination_dimension": "解题范式（几何位似旋转直观判定 vs 代数列动点坐标参数方程消参）",
                "positive_features": "主从动点几何图形形态固定，直接由主动点轨迹推导从动点轨迹线/圆特征参数。",
                "negative_features": "动点坐标依赖代数函数表达式，通过消去参数 t 得到 y 关于 x 的二次方程。",
                "decision_rule": "几何旋转放缩联动直接用瓜豆确定圆心半径；坐标代数关联设参消元。"
            }
        ],
        "model_arrow_heart": [
            {
                "confusing_model": "model_circle_tangent_length",
                "confusing_model_name": "切线长定理模型",
                "discrimination_dimension": "极值方向与切线状态（连心线割线极值距离 vs 切线垂径直角三角形）",
                "positive_features": "圆外定点 A 到圆上动点 P 距离，连结 AO 交圆于两点，最小值 AO-R，最大值 AO+R（一箭穿心）。",
                "negative_features": "从圆外一点向圆引两条切线，切线长相等，构成以切线与半径为直角边的直角三角形。",
                "decision_rule": "求圆外点到圆上点极值距离连心线一箭穿心；涉及相切条件连半径得垂直利用切线长。"
            },
            {
                "confusing_model": "model_hidden_apollonius_circle",
                "confusing_model_name": "隐形圆定弦最值",
                "discrimination_dimension": "题目已知约束（圆为显式已知定圆 vs 动点隐式轨迹构造圆）",
                "positive_features": "圆心与半径已经完全确定，动点在圆上，求到定点的距离极值。",
                "negative_features": "题目未明确给出圆，需要根据定角定弦或直角直径首先构造出隐形圆。",
                "decision_rule": "已知圆求点圆距离极值连心线一箭穿心；未见圆先找定角对定弦作隐形圆。"
            }
        ]
    }

    # 3. 构造 7 类实体统一字典

    # (1) MOD 实体 (19 类核心模型)
    mod_entities = []
    models_list = models_raw.get('models', [])
    for m in models_list:
        m_id = m.get('id') or m.get('model_id')
        m_name = m.get('name')
        
        # 获取补齐的 negative_cases
        neg_cases = negative_cases_map.get(m_id, [])

        mod_entity = {
            "entity_type": "MOD",
            "id": m_id,
            "name": m_name,
            "category": m.get('category', '初中几何与函数解题模型'),
            "alias": m.get('alias', ''),
            "description": m.get('description', ''),
            "triggers": m.get('triggers', []),
            "prerequisites": m.get('prerequisites', []),
            "micro_skills": m.get('micro_skills', []),
            "non_examples": m.get('non_examples', []),
            "skills": m.get('skills', []),
            "negative_cases": neg_cases,
            "standard_solving_flow": m.get('standard_solving_flow', []),
            "auxiliary_lines": m.get('auxiliary_lines', [])
        }
        mod_entities.append(mod_entity)

    # (2) KP 实体 (Knowledge Points)
    kp_entities = []
    math_domains = {'数与代数', '图形与几何', '统计与概率', '综合与实践'}
    for t in topics_raw:
        if t.get('domain') in math_domains and t.get('grade') in [7, 8, 9]:
            kp_entities.append({
                "entity_type": "KP",
                "id": t.get('id'),
                "name": t.get('name'),
                "domain": t.get('domain'),
                "grade": t.get('grade'),
                "semester": t.get('semester', ''),
                "description": f"义务教育数学初中阶段核心知识点：{t.get('name')}"
            })
    
    # 加入 draft_nodes.json 中的补充切片知识节点
    for dn in draft_nodes_raw.get('nodes', []):
        kp_entities.append({
            "entity_type": "KP",
            "id": dn.get('id'),
            "name": dn.get('name'),
            "domain": dn.get('domain', '图形与几何'),
            "grade": dn.get('grade', 8),
            "semester": dn.get('semester', '下'),
            "description": dn.get('description', ''),
            "mastery_criteria": dn.get('mastery_criteria', []),
            "prerequisites": dn.get('prerequisites', [])
        })

    # (3) EP 实体 (Exam Points - 考点实体)
    ep_entities = []
    for ep in ep_raw.get('exam_points', []):
        ep_entities.append({
            "entity_type": "EP",
            "id": ep.get('id'),
            "name": ep.get('name'),
            "chapter": ep.get('chapter', ''),
            "question_ref": ep.get('question_ref', ''),
            "error_rate": ep.get('error_rate', 0.5),
            "score_rate": ep.get('score_rate', 0.5),
            "model_id": ep.get('model_id'),
            "skills": ep.get('skills', []),
            "misconception": ep.get('misconception', ''),
            "keywords": ep.get('keywords', {}),
            "description": f"中考期中重点切片考点：{ep.get('name')}，关联模型 {ep.get('model_id')}"
        })

    # (4) SK 实体 (Micro-Skills - 微技能)
    sk_entities_map = {}
    # 从 19 类模型中收集 micro_skills
    for m in models_list:
        for sk in m.get('micro_skills', []):
            raw_sk_id = sk.get('skill_id')
            if not raw_sk_id:
                continue
            # 规范化唯一微技能 ID: 统一添加 SK. 前缀，彻底避免与 KP 命名空间碰撞
            canonical_sk_id = f"SK.{raw_sk_id}" if not raw_sk_id.startswith("SK.") else raw_sk_id
            if canonical_sk_id not in sk_entities_map:
                sk_entities_map[canonical_sk_id] = {
                    "entity_type": "SK",
                    "id": canonical_sk_id,
                    "raw_id": raw_sk_id,
                    "kp_id": raw_sk_id if raw_sk_id.startswith("cnm_") and not raw_sk_id.startswith("cnm_m") else None,
                    "name": sk.get('name'),
                    "cognitive_dimension": sk.get('cognitive_dimension', 'procedural'),
                    "description": sk.get('description', ''),
                    "model_id": m.get('id')
                }
    # 从 verified_solutions 中提取 step_skill_mappings
    for q_id, q_sol in verified_solutions_raw.get('solutions', {}).items():
        for mapping in q_sol.get('step_skill_mappings', []):
            sk_code = mapping.get('skill_code')
            if not sk_code:
                continue
            canonical_sk_id = f"SK.{sk_code}" if not sk_code.startswith("SK.") else sk_code
            if canonical_sk_id not in sk_entities_map:
                sk_entities_map[canonical_sk_id] = {
                    "entity_type": "SK",
                    "id": canonical_sk_id,
                    "raw_id": sk_code,
                    "name": mapping.get('action_name', sk_code),
                    "cognitive_dimension": "procedural",
                    "description": f"解题步骤操作微技能：{mapping.get('action_name')}，作用于 {mapping.get('target_entity', '')}",
                    "question_ref": q_id
                }
    sk_entities = list(sk_entities_map.values())

    # (5) Method 实体 (数学解题思想与通法)
    method_entities = [
        {
            "entity_type": "Method",
            "id": "METHOD.COORDINATE_GEOMETRY",
            "name": "待定系数与建系坐标法",
            "category": "数形结合",
            "core_idea": "建立平面直角坐标系，将几何点、线、图形的位置与最值关系转化为代数坐标与函数方程运算求解。",
            "applicable_scenarios": ["一次函数与反比例函数交点综合", "二次函数抛物线存在性问题", "几何旋转新定义动点轨迹"]
        },
        {
            "entity_type": "Method",
            "id": "METHOD.CASE_ANALYSIS",
            "name": "分类讨论思想",
            "category": "逻辑推理",
            "core_idea": "当几何图形顶点位置、旋转方向或代数参数取值不确定时，根据本质区别分门别类，逐一求解并检验自洽性。",
            "applicable_scenarios": ["等腰三角形腰与底分类", "直角三角形直角顶点分类", "二次函数对称轴与区间相对位置分类", "网格旋转方向顺逆讨论"]
        },
        {
            "entity_type": "Method",
            "id": "METHOD.FUNCTION_EQUATION",
            "name": "方程与函数思想",
            "category": "代数综合",
            "core_idea": "设未知数建立几何量或实际变量之间的等量关系与函数关系，利用方程求根或函数性质求取极值区间。",
            "applicable_scenarios": ["一元二次方程实际商业利润应用题", "二次函数射程与高度范围建模", "几何线段比例列方程求解"]
        },
        {
            "entity_type": "Method",
            "id": "METHOD.TRANSFORMATION",
            "name": "转化与化归思想",
            "category": "通法思想",
            "core_idea": "将未知转化为已知、复杂转化为简单、折线转化为直线、立体转化为平面、非特殊角转化为特殊角。",
            "applicable_scenarios": ["将军饮马轴对称折线化直", "旋转变换构造全等三角形", "胡不归构造三角函数辅助角转化为垂线段"]
        },
        {
            "entity_type": "Method",
            "id": "METHOD.SPECIAL_VALUE",
            "name": "特值检验与排除法",
            "category": "选择填空速解",
            "core_idea": "在选择题与多结论判定中，选取符合题设条件的干净特殊参数（如顶点、特殊角、特殊坐标）快速排除错误选项并确认唯一真值。",
            "applicable_scenarios": ["二次函数含参不等式与结论判定", "代数恒等式与字母取值选择题", "几何极端位置验证"]
        },
        {
            "entity_type": "Method",
            "id": "METHOD.DOUBLE_EXTEND",
            "name": "倍长中线与中位线构造法",
            "category": "几何辅助线通法",
            "core_idea": "见中点倍长中线构造中心对称全等，转移线段与角，将分散条件集中到同一个三角形中。",
            "applicable_scenarios": ["三角形中线最值与范围证明", "几何压轴题中点旋转全等", "梯形与四边形中点综合"]
        },
        {
            "entity_type": "Method",
            "id": "METHOD.INTERCEPT_EXTEND",
            "name": "截长补短全等构造法",
            "category": "几何辅助线通法",
            "core_idea": "证明线段和差关系 a+b=c 时，在长线段上截取一段等于短线段（截长）或在短线段上延长一段（补短），构造全等三角形证明。",
            "applicable_scenarios": ["几何旋转线段和证明", "角平分线与等腰三角形和差证明", "四边形对边和关系"]
        },
        {
            "entity_type": "Method",
            "id": "METHOD.PARAMETRIC_BOUNDS",
            "name": "含参不等式穿根与轴动区间分析法",
            "category": "代数与函数分析",
            "core_idea": "利用一元二次不等式根分布、二次函数对称轴动态滑动与区间端点几何距离，严密确定参数取值范围与极值。",
            "applicable_scenarios": ["二次函数轴动区间距离极值", "二次函数实际问题喷水车区间参数求解", "一元二次方程判别式不等式求解"]
        }
    ]

    # (6) Misconception 实体 (典型易错认知卡片)
    misconception_entities = [
        {
            "entity_type": "Misconception",
            "id": "MISCONCEPTION.QUAD_EQ.SIGN_EXPANSION_ERROR",
            "name": "展开判别式时负号分配律错误",
            "trigger_pattern": "计算一元二次方程根的判别式 Delta = b^2 - 4ac，当系数含负号时",
            "erroneous_belief": "展开判别式时将 -4m - 4m 想当然抵消为 0 得出假正确结果，或去括号时漏乘导致符号反转",
            "counter_strategy": "严格加括号规范：Delta = (b)^2 - 4(a)(c)，先去括号逐项化简，代入特值核算验证。"
        },
        {
            "entity_type": "Misconception",
            "id": "MISCONCEPTION.QUAD_EQ.OMIT_ROOT_EXISTENCE",
            "name": "双负根或实根分布漏联立判别式非负条件",
            "trigger_pattern": "已知一元二次方程有两实数根且满足特定符号（如两负根、一正一负）",
            "erroneous_belief": "仅联立韦达定理 x1+x2<0 与 x1*x2>0，遗漏核心前提 Delta >= 0 导致解集扩大",
            "counter_strategy": "实数根三步闭环：① a!=0; ② Delta >= 0; ③ 韦达定理符号联合求解。"
        },
        {
            "entity_type": "Misconception",
            "id": "MISCONCEPTION.QUAD_FUNC.ENDPOINT_EQUALITY_CONFUSION",
            "name": "二次函数限定区间最值端点取值范围等号漏判",
            "trigger_pattern": "已知自变量取值开闭区间 x1 <= x < x2，求因变量 y 的取值范围",
            "erroneous_belief": "盲目将两端点值作为 y 的最大最小值，或未结合抛物线顶点是否在区间内，导致开闭区间等号错判",
            "counter_strategy": "数形结合三步法：① 标出对称轴位置；② 画出抛物线在限定区间内的实线轨迹；③ 观察最高点与最低点（开区间端点取不到时因变量不得加等号）。"
        },
        {
            "entity_type": "Misconception",
            "id": "MISCONCEPTION.GEOM_ROT.ROTATION_DIRECTION_CONFUSION",
            "name": "旋转变换顺逆时针混淆导致坐标符号颠倒",
            "trigger_pattern": "将线段或图形绕原点或定点顺时针/逆时针旋转 90°",
            "erroneous_belief": "顺时针与逆时针旋转公式混同，将顺时针旋转 90° 的 (x, y) -> (y, -x) 误算为 (-y, x)",
            "counter_strategy": "十字辅助线与象限投影自检法：在草稿纸上画出第一象限基准点，顺时针旋转必入第四象限 (x>0, y<0)，逆时针必入第二象限 (x<0, y>0)。"
        },
        {
            "entity_type": "Misconception",
            "id": "MISCONCEPTION.GEOM_EXTREMUM.REFLECT_TO_FIXED_POINT",
            "name": "将军饮马动点在定线上却误对称到定点",
            "trigger_pattern": "求动点 P 在定直线 l 上运动时 PA+PB 的最小值",
            "erroneous_belief": "把对称轴搞混，误将定点关于另一定点作中心对称，或者将动点直线关于定点翻折",
            "counter_strategy": "对称口诀：对称轴永远是动点所在的轨迹直线！作定点关于动点直线的轴对称点，连结对称点与另一定点。"
        },
        {
            "entity_type": "Misconception",
            "id": "MISCONCEPTION.FUNC_AREA.RECT_TRIANGLE_FACTOR_OMIT",
            "name": "反比例函数面积漏乘二分之一或漏加绝对值",
            "trigger_pattern": "双曲线 y=k/x 上点向坐标轴引垂线求三角形面积",
            "erroneous_belief": "将直角三角形面积误算为矩形面积 |k|，漏乘 1/2；或忽略 k<0 时面积必须为正数漏绝对值",
            "counter_strategy": "双曲线面积公式：直角三角形 S = 1/2|k|；矩形 S = |k|；凡求面积几何量必加绝对值。"
        },
        {
            "entity_type": "Misconception",
            "id": "MISCONCEPTION.GEOM.OVERLOOK_CASE_DISCUSSIONS",
            "name": "直角或等腰三角形存在性遗漏分类讨论分支",
            "trigger_pattern": "探究在抛物线或坐标轴上是否存在点 P 使得三点构成等腰或直角三角形",
            "erroneous_belief": "只画出图中最显眼的一种直角或等腰情形，遗漏其他两个顶点为直角顶点或另一底角的分支",
            "counter_strategy": "分类穷举口诀：直角三角形三顶点轮流为直角顶点（三种情况）；等腰三角形两腰相等两两配对（三圆一线共三类四点）。"
        },
        {
            "entity_type": "Misconception",
            "id": "MISCONCEPTION.ALGEBRA.INEQUALITY_SIGN_REVERSAL",
            "name": "不等式两边同除以负数时遗漏不等号方向反转",
            "trigger_pattern": "解形如 -4k > -12 或 (a-1)x > b 含负系数的一元一次不等式",
            "erroneous_belief": "除以负系数时习惯性保持大于号不变，导致不等式解集方向完全颠倒",
            "counter_strategy": "红笔高亮警示：不等式两边同乘或同除以负数，不等号方向必须立即反转（>变<，<变>）。"
        },
        {
            "entity_type": "Misconception",
            "id": "MISCONCEPTION.WORD_PROBLEM.PRACTICAL_DOMAIN_IGNORE",
            "name": "商业利润应用题忽略自变量整数与成本进价现实边界",
            "trigger_pattern": "一元二次方程商业利润销售定价应用题",
            "erroneous_belief": "求出两个方程根后直接全选，未检验售价不得低于进价、利润率限制、尽快销售等实际题干约束",
            "counter_strategy": "现实双重门禁：① 售价 x > 进价；② 结合“尽快售出”、“减少库存”锁定较小或较大合理根。"
        },
        {
            "entity_type": "Misconception",
            "id": "MISCONCEPTION.NEW_DEF.MISREAD_SET_MEMBERSHIP",
            "name": "坐标几何新定义动点混淆主动点与满足条件点的充要性",
            "trigger_pattern": "压轴题给出新概念（如友好点、关联点、距离倍数点）",
            "erroneous_belief": "直接将新定义与现成几何定理等同，忽略新定义给出的充要条件必须双向成立",
            "counter_strategy": "新定义拆解法则：① 画出概念基本示意图；② 提炼定义代数不等式/几何距离判据；③ 结合极限位置确定参数范围。"
        },
        {
            "entity_type": "Misconception",
            "id": "MISCONCEPTION.AUX_LINE.BLIND_PARALLEL_OVER_CONGRUENCE",
            "name": "几何旋转压轴题盲目作平行线破坏原有旋转角等腰性质",
            "trigger_pattern": "题目包含共顶点旋转与等腰三角形背景",
            "erroneous_belief": "一看到线段关系习惯性作平行线截比例，结果破坏了旋转的刚体全等性，无法找到对应边",
            "counter_strategy": "旋转辅助线优先级：优先找旋转中心与旋转角（手拉手/一线三垂直/倍长中线），慎作无旋转关联的平行线。"
        },
        {
            "entity_type": "Misconception",
            "id": "MISCONCEPTION.TRIG.INVALID_THEOREM_USAGE",
            "name": "非直角三角形中未作高直接套用锐角三角函数定义",
            "trigger_pattern": "在普通斜三角形中已知一边一角，直接写 sin A = 对边/斜边",
            "erroneous_belief": "忽略初中锐角三角函数仅在直角三角形中成立的严格前提，误将任意边当作斜边计算",
            "counter_strategy": "三角函数前置门禁：无直角先造直角！过顶点作对边的垂线构造直角三角形，再运用锐角三角函数。"
        }
    ]

    # (7) Competency 实体 (初中课标六大核心素养)
    competency_entities = [
        {
            "entity_type": "Competency",
            "id": "COMPETENCY.MATHEMATICAL_ABSTRACTION",
            "name": "数学抽象",
            "dimension": "思维素养",
            "description": "从数量与位置关系中抽取数学研究对象，用数学语言符号化表达现实生活中的数量与几何关系。",
            "performance_indicators": ["能从喷水车轨迹中抽象出抛物线函数模型", "能从实际销售利润中抽象出一元二次方程模型", "能用字母符号严密表示动点坐标"]
        },
        {
            "entity_type": "Competency",
            "id": "COMPETENCY.LOGICAL_REASONING",
            "name": "逻辑推理",
            "dimension": "推理素养",
            "description": "从事实与前提出发，依据数学规则推导出结论，形成论证严密的证明链条。",
            "performance_indicators": ["能运用一线三垂直与全等三角形性质进行几何逻辑演绎证明", "能对含参二次函数与存在性问题进行完备分类讨论", "能通过反例有效排除伪结论"]
        },
        {
            "entity_type": "Competency",
            "id": "COMPETENCY.MATHEMATICAL_MODELING",
            "name": "数学建模",
            "dimension": "应用素养",
            "description": "针对实际情境建立数学模型，求解模型并在现实背景中检验与解释结果。",
            "performance_indicators": ["能针对商业定价建立利润二次函数或一元二次方程模型", "能建立物理射程轨迹的二次函数不等式模型", "能根据实际现实约束对解进行合理取舍"]
        },
        {
            "entity_type": "Competency",
            "id": "COMPETENCY.SPATIAL_IMAGINATION",
            "name": "直观想象",
            "dimension": "几何素养",
            "description": "借助几何直观和空间想象感知事物的形态与变化，利用图形理解和解决数学问题。",
            "performance_indicators": ["能准确想象图形绕定点旋转的刚体运动轨迹", "能画出折叠、中心对称与轴对称的辅助线", "能结合抛物线图象直观判断函数增减性与最值"]
        },
        {
            "entity_type": "Competency",
            "id": "COMPETENCY.MATHEMATICAL_COMPUTATION",
            "name": "数学运算",
            "dimension": "代数素养",
            "description": "根据运算法则进行准确、迅速、灵活的代数运算与变形，寻求合理简洁的运算途径。",
            "performance_indicators": ["能准确展开一元二次方程根的判别式并因式分解", "能熟练运用待定系数法联立方程组求函数解析式", "能运用特值法迅速计算并校验表达式真值"]
        },
        {
            "entity_type": "Competency",
            "id": "COMPETENCY.DATA_ANALYSIS",
            "name": "数据分析",
            "dimension": "统计素养",
            "description": "从数据中提取信息、发现规律，形成基于客观数据的科学推断与决策。",
            "performance_indicators": ["能解读平面直角坐标系中散点与轨迹规律", "能根据实验测量或表格数据归纳函数变化趋势", "能利用频数分布合理进行学情诊断与错题定位"]
        }
    ]

    # 4. 汇总为 Unified Label Bank
    label_bank = {
        "version": "1.3.0",
        "schema_version": "https://cn-math-taxonomy.internal/schema/label_bank_v1_3_0.json",
        "generated_at": "2026-11-13T00:00:00Z",
        "metadata": {
            "description": "Unified Closed Label Bank for Junior High Mathematics Reasoning (KP, EP, SK, MOD, Method, Misconception, Competency)",
            "author": "Antigravity Math Reasoning Core Engine",
            "framework": "MathNet-Aligned Semantic Labeling",
            "counts": {
                "KP": len(kp_entities),
                "EP": len(ep_entities),
                "SK": len(sk_entities),
                "MOD": len(mod_entities),
                "Method": len(method_entities),
                "Misconception": len(misconception_entities),
                "Competency": len(competency_entities),
                "total_entities": len(kp_entities) + len(ep_entities) + len(sk_entities) + len(mod_entities) + len(method_entities) + len(misconception_entities) + len(competency_entities)
            }
        },
        "entities": {
            "KP": kp_entities,
            "EP": ep_entities,
            "SK": sk_entities,
            "MOD": mod_entities,
            "Method": method_entities,
            "Misconception": misconception_entities,
            "Competency": competency_entities
        }
    }

    output_path = os.path.join(data_dir, 'label_bank.json')
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(label_bank, f, ensure_ascii=False, indent=2)

    print(f"[SUCCESS] Label Bank v1.3.0 successfully generated at: {output_path}")
    print(f"Summary of counts:")
    for k, v in label_bank["metadata"]["counts"].items():
        print(f"  {k}: {v}")

    return label_bank

if __name__ == '__main__':
    build_label_bank()
