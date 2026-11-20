# -*- coding: utf-8 -*-
"""
generate_v2_models.py
扩充并升级 cn-math-taxonomy/data/models.json 为 V2.0 规范的模型卡（Model Cards）体系。
涵盖：
1. 一次函数动点最值模型 (将军饮马与轴对称变换)
2. 反比例函数面积不变性模型 (k的几何意义与割补拆分)
3. 隐形圆与阿氏圆最值模型 (定角定弦与定比轨迹极值)
4. 二次函数抛物线几何综合模型 (存在性直角/等腰/平行四边形)
5. 手拉手模型
6. 半角模型
7. 一线三等角模型
8. 对角互补模型
9. 中点旋转模型

每张卡严格包含：
- model_id / id
- name
- category
- alias
- description
- triggers (题干触发词特征)
- prerequisites (先修知识点列表)
- micro_skills (细粒度微技能结构化列表)
- non_examples (拒用边界与反例剖析)
- skills (微技能 ID 列表)
- skill_count
"""

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_PATH = os.path.join(ROOT, "data", "models.json")

MODELS_DATA = [
    {
        "model_id": "model_linear_function_extremum",
        "id": "model_linear_function_extremum",
        "name": "一次函数动点最值模型（将军饮马与轴对称）",
        "category": "一次函数与几何最值综合",
        "alias": "Linear Function Dynamic Extremum / Heron Model",
        "description": "基于平面直角坐标系与一次函数直线轨迹，利用轴对称变换将折线段和/差转化为两点之间线段最短或三角形三边关系的最值模型",
        "triggers": [
            "动点P在一次函数直线或坐标轴上运动",
            "求 PA+PB 最小值（两定点一动点线段和）",
            "求 |PA-PB| 最大值（两定点一动点线段差）",
            "求 PA+k*PB 或 AP+BP+CP 多折线周长极值",
            "角平分线与双动点对称轴连线"
        ],
        "prerequisites": [
            "cnm_131",  # 轴对称图形与两个图形成轴对称
            "cnm_132",  # 轴对称的性质
            "cnm_135",  # 画轴对称图形
            "cnm_136",  # 坐标系中的轴对称
            "cnm_201",  # 一次函数的概念
            "cnm_202",  # 一次函数的图象与性质
            "cnm_205"   # 待定系数法求一次函数解析式
        ],
        "micro_skills": [
            {
                "skill_id": "cnm_m01_01",
                "name": "识别两定点与动点直线同侧异侧位置关系",
                "cognitive_dimension": "conceptual",
                "description": "根据定点坐标与动点所在直线方程，准确判断两定点处于直线同侧还是异侧，确定是否需要作对称变换"
            },
            {
                "skill_id": "cnm_m01_02",
                "name": "作定点关于动点直线的轴对称点并计算坐标",
                "cognitive_dimension": "procedural",
                "description": "运用垂直且平分或直线对称点公式，求出定点关于坐标轴或一次函数斜直线的对称点坐标"
            },
            {
                "skill_id": "cnm_m01_03",
                "name": "利用两点之间线段最短求解线段和最小值",
                "cognitive_dimension": "procedural",
                "description": "连接对称点与另一定点，利用两点之间线段最短确定动点极值位置并求解最小值及动点坐标"
            },
            {
                "skill_id": "cnm_m01_04",
                "name": "利用三角形三边关系求解线段差绝对值最大值",
                "cognitive_dimension": "inverse",
                "description": "针对同侧两点求差最大或异侧两点对称后求差最大，利用三角形两边之差小于第三边当三点共线时取最大"
            },
            {
                "skill_id": "cnm_m01_05",
                "name": "联立直线方程与待定系数法求解极值交点",
                "cognitive_dimension": "integrated",
                "description": "联立对称连线与动点轨迹直线方程，精确求解取最值时动点的实际几何与代数坐标"
            }
        ],
        "non_examples": [
            "拒用边界1：当两定点本已位于动点直线异侧且求 PA+PB 最小值时，直接连结两定点即得线段最短，切勿多此一举作轴对称变换。",
            "拒用边界2：求 |PA-PB| 最大值且两定点位于动点直线同侧时，直接连结两定点延长与直线相交即为最值点，若盲目作对称则转化为异侧求差反致错误。",
            "拒用边界3：动点轨迹若为圆、抛物线或折线，不可直接套用单次直线轴对称公式，须结合圆轨迹最值或抛物线焦点准线性质。"
        ]
    },
    {
        "model_id": "model_inverse_variation_area",
        "id": "model_inverse_variation_area",
        "name": "反比例函数面积不变性模型（k的几何意义与割补拆分）",
        "category": "反比例函数与几何综合",
        "alias": "Inverse Variation Area Invariance / Constant k Model",
        "description": "依托双曲线 xy=k 的代数几何特征，利用垂线段乘积不变性、中心对称性及铅垂高水平宽割补法，解决面积不变性、几何图形倍数与动点面积综合题",
        "triggers": [
            "反比例函数 y=k/x 图象上的动点",
            "双曲线上点向坐标轴引垂线构造矩形或直角三角形",
            "一次函数与反比例函数交点围成的三角形/四边形面积",
            "反比例函数中心对称原点与线段比例",
            "阴影部分面积与未知参数 k 的求解"
        ],
        "prerequisites": [
            "cnm_237",  # 反比例函数的概念
            "cnm_238",  # 反比例函数的图象与性质
            "cnm_239",  # 反比例函数中 k 的几何意义
            "cnm_240",  # 待定系数法求反比例函数解析式
            "cnm_241"   # 反比例函数与一次函数的综合
        ],
        "micro_skills": [
            {
                "skill_id": "cnm_m02_01",
                "name": "识别双曲线上任一点引坐标轴垂线构造面积|k|或|k|/2",
                "cognitive_dimension": "conceptual",
                "description": "识别过双曲线 y=k/x 上任意点向两坐标轴作垂线构成的矩形面积为 |k|，直角三角形面积为 |k|/2"
            },
            {
                "skill_id": "cnm_m02_02",
                "name": "运用反比例函数中心对称性转化坐标与图形面积",
                "cognitive_dimension": "procedural",
                "description": "利用双曲线关于原点中心对称特征，判定过原点割线交点关于原点对称，实现跨象限图形的等积平移转化"
            },
            {
                "skill_id": "cnm_m02_03",
                "name": "利用水平宽×铅垂高（铅锤法）割补计算函数交点三角形面积",
                "cognitive_dimension": "procedural",
                "description": "在双曲线与一次函数相交分割的斜向三角形中，通过坐标轴垂线将三角形割补为两个同底或同高三角形，用水平宽×铅垂高/2 快速求解"
            },
            {
                "skill_id": "cnm_m02_04",
                "name": "建立双曲线上动点坐标参数方程并表示图形面积代数式",
                "cognitive_dimension": "inverse",
                "description": "设双曲线上动点坐标为 (t, k/t)，将几何长度转化为参数 t 的代数表达式，化简求解动点面积关系与参数取值"
            },
            {
                "skill_id": "cnm_m02_05",
                "name": "结合相似比与平行线分线段成比例转化未知边界面积",
                "cognitive_dimension": "integrated",
                "description": "综合平行线截线段比例、面积比等于相似比平方等几何定理，联立反比例解析式解决多图形复合面积问题"
            }
        ],
        "non_examples": [
            "拒用边界1：双曲线上两点不在同一象限或涉及跨支时，矩形面积为常数仅在同支向两轴引垂线成立，跨支连线必须严格依坐标代数绝对值运算，切勿漏掉负号。",
            "拒用边界2：非反比例函数点（如动点仅在一次函数或二次函数上）切勿误套 xy=k 的矩形面积恒定公式。",
            "拒用边界3：倾斜三角形面积计算不能直接用底乘高（底高均倾斜难求），须采用铅垂高水平宽割补或外接矩形网格割补法。"
        ]
    },
    {
        "model_id": "model_hidden_apollonius_circle",
        "id": "model_hidden_apollonius_circle",
        "name": "隐形圆与阿氏圆最值模型（定角定弦与定比轨迹）",
        "category": "几何轨迹与圆最值综合",
        "alias": "Hidden Circle & Apollonius Circle Model",
        "description": "定点定长、定弦定角与阿波罗尼奥斯圆轨迹在几何最值中的综合应用模型，通过构造辅助圆将隐蔽动态几何关系转化为圆上动点到定点或直线的极值问题",
        "triggers": [
            "动点对定线段张角恒定（定弦定角）",
            "动点到定点距离为定长（定点定长）",
            "直角顶点与斜边定长动点（直角对直径）",
            "动点到两定点距离之比为常数 PA:PB=k (k!=1)",
            "求 PA+k*PB 或折线段最值",
            "圆外一点引切线与最值"
        ],
        "prerequisites": [
            "cnm_250",  # 圆的有关概念
            "cnm_251",  # 垂径定理
            "cnm_252",  # 圆周角定理
            "cnm_253",  # 切线的判定与性质
            "cnm_363",  # 识别定点定长产生隐形圆轨迹特征
            "cnm_364",  # 识别定弦定角隐形圆
            "cnm_366"   # 识别两定点距离比为常数的阿氏圆特征
        ],
        "micro_skills": [
            {
                "skill_id": "cnm_363",
                "name": "识别定点定长产生隐形圆轨迹特征",
                "cognitive_dimension": "conceptual",
                "description": "从题目中识别一动点到某一固定点距离保持不变的特征，确认其轨迹为以该定点为圆心的圆弧或整圆"
            },
            {
                "skill_id": "cnm_364",
                "name": "识别定弦定角隐形圆并确定圆心与半径",
                "cognitive_dimension": "procedural",
                "description": "识别动点对固定线段的张角恒定，利用圆周角定理构造外接圆，通过正弦定理或等腰三角形求出隐形圆圆心和半径"
            },
            {
                "skill_id": "cnm_365",
                "name": "识别对角互补与同侧等角四点共圆",
                "cognitive_dimension": "procedural",
                "description": "通过四边形对角互补或线段同侧两角相等识别四点共圆，转化为圆内角与圆周角性质探究"
            },
            {
                "skill_id": "cnm_366",
                "name": "识别两定点距离比为常数的阿氏圆特征",
                "cognitive_dimension": "conceptual",
                "description": "识别动点P到两定点A、B的距离满足 PA/PB=k (k!=1) 的轨迹为阿波罗尼奥斯圆"
            },
            {
                "skill_id": "cnm_367",
                "name": "构造母子相似三角形转化阿氏圆线段比例",
                "cognitive_dimension": "inverse",
                "description": "在圆所在直线上构造特定比例点C，使得 △PAC 相似于 △PBO，将带系数线段 k*PB 转化为单一线段 PC"
            },
            {
                "skill_id": "cnm_368",
                "name": "利用两点之间线段最短求解隐形圆动点最值",
                "cognitive_dimension": "integrated",
                "description": "将转化后的线段和 AP+PC 利用三点共线（两点之间线段最短，最值为 AC）或点到圆的距离公式 d±r 求解最值"
            },
            {
                "skill_id": "cnm_369",
                "name": "隐形圆与切线长定理结合的极值分析",
                "cognitive_dimension": "integrated",
                "description": "在动直线与隐形圆相切时求解距离或角度的临界极限值"
            }
        ],
        "non_examples": [
            "拒用边界1：当两定点距离比 k=1 时（即 PA=PB），动点轨迹为定线段 AB 的垂直平分线（中垂线），绝非阿氏圆；只有当 k>0 且 k!=1 时才构成阿氏圆。",
            "拒用边界2：定弦定角模型中，若动点张角为 90°，轨迹为以定线段为直径的圆（不含两端点）；若张角不是 90°，轨迹通常为弦一侧的优弧或劣弧，不能盲目按整圆处理，必须检查动点是否能跨越基准弦。",
            "拒用边界3：如果折线段中没有比例系数（即 PA+PB）且动点在圆上，应用点到圆的距离公式，勿需构造阿氏圆母子相似。"
        ]
    },
    {
        "model_id": "model_quadratic_geometric_synthesis",
        "id": "model_quadratic_geometric_synthesis",
        "name": "二次函数抛物线几何综合模型（存在性直角/等腰/平行四边形）",
        "category": "二次函数压轴综合",
        "alias": "Quadratic Function Geometric Synthesis / Existence Model",
        "description": "以抛物线为代数载体，综合分类讨论直角三角形、等腰三角形、平行四边形、菱形及特殊四边形存在性问题，结合铅垂高割补法与坐标方程联立的压轴模型",
        "triggers": [
            "抛物线上是否存在点P，使△PAB为直角三角形",
            "抛物线上是否存在点P，使△PAB为等腰三角形",
            "以A,B,C,P为顶点的四边形是以AB为边的平行四边形",
            "是否存在点P使四边形面积最大或等于已知值",
            "二次函数解析式与几何图形顶点存在性分类讨论"
        ],
        "prerequisites": [
            "cnm_229",  # 二次函数的概念
            "cnm_233",  # 待定系数法求二次函数解析式
            "cnm_234",  # 二次函数与一元二次方程
            "cnm_235",  # 二次函数的最值
            "cnm_202"   # 一次函数的图象与性质
        ],
        "micro_skills": [
            {
                "skill_id": "cnm_m04_01",
                "name": "抛物线上动点坐标参数化及代数方程联立",
                "cognitive_dimension": "procedural",
                "description": "设定抛物线上动点坐标 P(m, am^2+bm+c)，将几何距离、斜率、垂直关系转化为参数 m 的一元代数方程"
            },
            {
                "skill_id": "cnm_m04_02",
                "name": "分类讨论直角三角形存在性（两线垂直斜率积为-1或勾股逆定理）",
                "cognitive_dimension": "inverse",
                "description": "分别以三个顶点作为 90° 直角进行三级分类讨论：利用勾股定理 a^2+b^2=c^2 或直角三角形两锐角顶点引水平竖直线构造 K 字型全等/相似建立方程"
            },
            {
                "skill_id": "cnm_m04_03",
                "name": "分类讨论等腰三角形存在性（两圆一线法）",
                "cognitive_dimension": "inverse",
                "description": "以已知两定点分别作为圆心作圆（两腰相等）以及作已知线段垂直平分线（底边垂直平分线），联立抛物线方程求解符合条件的动点"
            },
            {
                "skill_id": "cnm_m04_04",
                "name": "分类讨论平行四边形存在性（对角线中点重合公式）",
                "cognitive_dimension": "procedural",
                "description": "利用平行四边形对角线互相平分性质，建立中点坐标公式 x1+x3=x2+x4, y1+y3=y2+y4，分类讨论以哪条线段为对角线或边快速求解"
            },
            {
                "skill_id": "cnm_m04_05",
                "name": "运用铅锤高×水平宽割补法求解二次函数抛物线内接多边形面积极值",
                "cognitive_dimension": "integrated",
                "description": "过动点作平行于 y 轴的铅垂线交底边于点 Q，用动点纵坐标与直线点纵坐标之差表示铅垂高 h(m)，乘以水平宽 L/2 得到二次函数求最值"
            },
            {
                "skill_id": "cnm_m04_06",
                "name": "检验代数解与几何点重合、三点共线退化排除",
                "cognitive_dimension": "conceptual",
                "description": "对代数方程求得的 m 进行几何位置复验，剔除与已知点重合或导致三点共线无法围成三角形/四边形的退化伪解"
            }
        ],
        "non_examples": [
            "拒用边界1：讨论平行四边形时，若题目强调“以 A、B、C、P 为顶点的平行四边形”，需分类讨论以 AB、BC、AC 分别为对角线的三种情形；若题目明确“以 AB 为边”，则 AB 必为邻边，对角线只能是 AC 或 BP，不可多算把 AB 当对角线的情形。",
            "拒用边界2：等腰三角形讨论求出参数后，必须检验动点 P 是否落在已知线段 AB 所在的直线上；若三点共线，虽代数满足距离相等但几何图形退化，必须坚决舍去。",
            "拒用边界3：铅垂割补法中铅垂高必须严格沿平行于对称轴（y轴）方向取点坐标差；若直线斜率不存在或动点跨越交点左右区间，需对纵坐标差的绝对值分段讨论。"
        ]
    },
    {
        "model_id": "model_hand_in_hand",
        "id": "model_hand_in_hand",
        "name": "手拉手模型",
        "category": "几何变换与全等相似",
        "alias": "Hand-in-Hand Rotation Model",
        "description": "共顶点的等腰三角形或等边三角形旋转产生的全等与垂直相似模型",
        "triggers": [
            "共顶点的两个等边三角形或等腰直角三角形",
            "旋转产生的全等三角形对应边相等",
            "对应边所在直线夹角等于旋转角",
            "旋转全等与垂直相似"
        ],
        "prerequisites": ["cnm_131", "cnm_132", "cnm_164", "cnm_165"],
        "micro_skills": [
            {"skill_id": "cnm_332", "name": "识别共顶点等腰/等边三角形的手拉手模型特征", "cognitive_dimension": "conceptual", "description": "识别共顶点的旋转基本图形"},
            {"skill_id": "cnm_333", "name": "证明手拉手模型中的全等三角形", "cognitive_dimension": "procedural", "description": "通过SAS证明全等"},
            {"skill_id": "cnm_334", "name": "证明手拉手模型中的对应线段相等及夹角恒定", "cognitive_dimension": "procedural", "description": "对应边相等及交角等于旋转角"},
            {"skill_id": "cnm_335", "name": "利用手拉手模型解决线段垂直关系", "cognitive_dimension": "procedural", "description": "利用8字模型等证明垂直"},
            {"skill_id": "cnm_336", "name": "手拉手模型在共顶点相似三角形中的推广应用", "cognitive_dimension": "inverse", "description": "相似比与旋转相似"},
            {"skill_id": "cnm_337", "name": "手拉手模型中动点轨迹与最值分析", "cognitive_dimension": "integrated", "description": "结合轨迹分析极值"},
            {"skill_id": "cnm_338", "name": "构造手拉手辅助线解决旋转综合题", "cognitive_dimension": "integrated", "description": "自主构造等边或等腰辅助线"}
        ],
        "non_examples": [
            "拒用边界1：两三角形非共顶点时不可直接套用手拉手旋转全等结论，需先平移使之顶点重合。",
            "拒用边界2：两三角形顶角不相等时，不能构成手拉手全等（若两边夹角不等无法用SAS），仅能在满足两组对应边成比例且夹角相等时构成旋转相似。"
        ]
    },
    {
        "model_id": "model_half_angle",
        "id": "model_half_angle",
        "name": "半角模型",
        "category": "几何变换与全等相似",
        "alias": "Half-Angle Rotation Model",
        "description": "正方形或等腰直角三角形中含半角特征的旋转全等与线段和差截长补短模型",
        "triggers": [
            "正方形中含45度半角",
            "等腰直角三角形中含45度半角",
            "等边三角形中含60度的一半30度",
            "线段截长补短与旋转重合"
        ],
        "prerequisites": ["cnm_131", "cnm_164", "cnm_167"],
        "micro_skills": [
            {"skill_id": "cnm_339", "name": "识别正方形/等腰直角三角形中的半角特征", "cognitive_dimension": "conceptual", "description": "识别角的一半"},
            {"skill_id": "cnm_340", "name": "利用旋转法证明半角模型中的全等三角形", "cognitive_dimension": "procedural", "description": "旋转90度拼接"},
            {"skill_id": "cnm_341", "name": "证明半角模型中的线段和差数量关系", "cognitive_dimension": "procedural", "description": "截长补短求和差"},
            {"skill_id": "cnm_342", "name": "利用勾股定理建立半角模型中的代数方程", "cognitive_dimension": "procedural", "description": "代数化求线段长"},
            {"skill_id": "cnm_343", "name": "含半角的三角形周长最值与面积计算", "cognitive_dimension": "integrated", "description": "定周长与面积极值"},
            {"skill_id": "cnm_344", "name": "非正方形背景（菱形/一般等腰）下半角模型的推广构造", "cognitive_dimension": "integrated", "description": "推广到任意2α角"}
        ],
        "non_examples": [
            "拒用边界1：夹角不等于所在大角的一半时，旋转后无法拼出全等三角形，不可套用截长补短公式。",
            "拒用边界2：两边不相等（如一般矩形而非正方形）时，旋转一边后与另一边无法重合，需改用相似比或代数坐标法。"
        ]
    },
    {
        "model_id": "model_three_equal_angles",
        "id": "model_three_equal_angles",
        "name": "一线三等角模型",
        "category": "几何变换与全等相似",
        "alias": "Three Equal Angles on a Line / K-Type Model",
        "description": "直线上三个顶点角相等的全等或相似三角形（K字型）模型",
        "triggers": [
            "一条直线上有三个相等的角",
            "一线三直角构造K字型全等/相似",
            "动点在线段上滑动产生两直角三角形相似",
            "坐标系中水平/铅垂线作K字辅助线"
        ],
        "prerequisites": ["cnm_111", "cnm_164", "cnm_271"],
        "micro_skills": [
            {"skill_id": "cnm_345", "name": "识别直线上三个相等角的几何构型", "cognitive_dimension": "conceptual", "description": "识别一线三等角"},
            {"skill_id": "cnm_346", "name": "证明一线三等角中的三角形相似关系", "cognitive_dimension": "procedural", "description": "两角对应相等证明相似"},
            {"skill_id": "cnm_347", "name": "利用一线三等角相似比求解未知线段长度", "cognitive_dimension": "procedural", "description": "比例式方程求解"},
            {"skill_id": "cnm_348", "name": "在平面直角坐标系中构造K字形一线三直角辅助线", "cognitive_dimension": "procedural", "description": "作坐标轴垂线构造K字型"},
            {"skill_id": "cnm_349", "name": "一线三等角模型中的动点极值与函数关系建立", "cognitive_dimension": "inverse", "description": "建立二次函数或反比例函数"},
            {"skill_id": "cnm_350", "name": "构造一线三等角解决几何综合探究题", "cognitive_dimension": "integrated", "description": "综合探究题中的辅助线构造"}
        ],
        "non_examples": [
            "拒用边界1：三个角的顶点不在同一条直线上（有折角或曲折线），不能构成标准一线三等角模型，无法利用平角 180° 进行互余/互补角代换。",
            "拒用边界2：三个角彼此不相等（如 30°、45°、60° 混杂），角转化失败无法得出三角形相似。"
        ]
    },
    {
        "model_id": "model_opposite_supplementary",
        "id": "model_opposite_supplementary",
        "name": "对角互补模型",
        "category": "几何变换与全等相似",
        "alias": "Opposite Angles Supplementary Model",
        "description": "对角互补且邻边相等的四边形旋转全等、角平分线与共圆性质模型",
        "triggers": [
            "四边形中一组对角互补（和为180度）",
            "对角互补且邻边相等",
            "动角绕定点旋转",
            "四点共圆性质转化"
        ],
        "prerequisites": ["cnm_111", "cnm_131", "cnm_164"],
        "micro_skills": [
            {"skill_id": "cnm_351", "name": "识别四边形对角互补且邻边相等的特征", "cognitive_dimension": "conceptual", "description": "识别对角互补"},
            {"skill_id": "cnm_352", "name": "利用旋转法证明对角互补四边形中的线段关系", "cognitive_dimension": "procedural", "description": "绕公共顶点旋转全等"},
            {"skill_id": "cnm_353", "name": "对角互补模型结合角平分线与对称性质的判定", "cognitive_dimension": "procedural", "description": "角平分线与对称点"},
            {"skill_id": "cnm_354", "name": "对角互补模型中线段平方和与勾股定理的代数转化", "cognitive_dimension": "inverse", "description": "代数平方和转化"},
            {"skill_id": "cnm_355", "name": "利用四点共圆辅助圆分析对角互补极值", "cognitive_dimension": "integrated", "description": "外接圆与托勒密定理"},
            {"skill_id": "cnm_356", "name": "对角互补模型在梯形与一般多边形中的构造拓展", "cognitive_dimension": "integrated", "description": "推广到多边形拓展"}
        ],
        "non_examples": [
            "拒用边界1：对角不互补（如对角和为 150° 或 210°），不能旋转补成平角，旋转拼接法失效。",
            "拒用边界2：两邻边不相等，旋转后两邻边无法完全重合，必须改用作垂线或四点共圆相似求解。"
        ]
    },
    {
        "model_id": "model_midpoint_rotation",
        "id": "model_midpoint_rotation",
        "name": "中点旋转模型",
        "category": "几何变换与全等相似",
        "alias": "Midpoint 180° Rotation / Doubled Median Model",
        "description": "线段中点、倍长中线与180度中心对称构造平行四边形及线段转化模型",
        "triggers": [
            "三角形中线或线段中点",
            "倍长中线构造全等或平行四边形",
            "180度中心对称变换",
            "两线段和差与中线取值范围"
        ],
        "prerequisites": ["cnm_131", "cnm_164", "cnm_165"],
        "micro_skills": [
            {"skill_id": "cnm_357", "name": "识别线段中点并联想倍长中线辅助线", "cognitive_dimension": "conceptual", "description": "识别中点倍长"},
            {"skill_id": "cnm_358", "name": "利用倍长中线证明三角形全等", "cognitive_dimension": "procedural", "description": "SAS证明全等"},
            {"skill_id": "cnm_359", "name": "利用中点旋转180°构造平行四边形", "cognitive_dimension": "procedural", "description": "对角线平分性质构造"},
            {"skill_id": "cnm_360", "name": "求解三角形中线取值范围（三角形三边不等式）", "cognitive_dimension": "procedural", "description": "两边之差<2倍中线<两边之和"},
            {"skill_id": "cnm_361", "name": "中点模型在梯形中位线与斜边中线中的综合应用", "cognitive_dimension": "inverse", "description": "直角斜边中线与中位线"},
            {"skill_id": "cnm_362", "name": "倍长类中线构造辅助线解决中考几何压轴题", "cognitive_dimension": "integrated", "description": "综合压轴中的中点构造"}
        ],
        "non_examples": [
            "拒用边界1：已知点非中点（如三分之一点或比例分点），不能按倍长中线方式延长等长，需按比例延长或作平行线截分定理。",
            "拒用边界2：直角三角形中求斜边中线，应直接使用“直角三角形斜边中线等于斜边一半”，无需盲目倍长繁琐证明。"
        ]
    }
]

# 统一补充兼容字段 skills 与 skill_count
for m in MODELS_DATA:
    m["skills"] = [s["skill_id"] for s in m["micro_skills"]]
    m["skill_count"] = len(m["skills"])

output_doc = {
    "version": "5.0.0",
    "description": "初中数学核心高频中考模型卡（Model Cards）与微技能Q矩阵体系（含非旋转函数最值、面积不变性、几何存在性及经典旋转变换）",
    "total_models": len(MODELS_DATA),
    "models": MODELS_DATA
}

with open(MODELS_PATH, "w", encoding="utf-8") as f:
    json.dump(output_doc, f, ensure_ascii=False, indent=2)

print(f"Successfully generated {len(MODELS_DATA)} model cards to {MODELS_PATH}")
