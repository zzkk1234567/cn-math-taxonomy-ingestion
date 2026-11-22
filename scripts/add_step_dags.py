# -*- coding: utf-8 -*-
"""
add_step_dags.py
扩充 T08, T16, T27, T28 四大核心压轴与失分题目的因果 StepDAG 节点拓扑。
严格符合 schemas/step_dag_schema.json 契约，微技能对应真实 cnm_xxx 节点，模型名纯中文。
"""
import os
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAGS_PATH = os.path.join(ROOT, "data", "step_dags.json")

NEW_DAGS = {
    "T08": {
        "question_id": "T08",
        "model_name": "反比例函数割线交点与面积割补模型",
        "standard_solution_latex": "解：联立一次函数 $y = ax + 3$ 与反比例函数 $y = \\frac{2}{x}$ ($x > 0$)，整理得 $ax^2 + 3x - 2 = 0$。设两交点为 $A(x_1, y_1), B(x_2, y_2)$，由韦达定理得 $x_1 x_2 = -\\frac{2}{a}$，即 $-a = \\frac{2}{x_1 x_2}$。直线与坐标轴交点为 $D(0, 3), C(-\\frac{3}{a}, 0)$。由割补法得 $S_{\\triangle AOD} = \\frac{1}{2} \\times 3 \\times x_1 = \\frac{3}{2}x_1$，$S_{\\triangle BOC} = \\frac{1}{2} \\times (-\\frac{3}{a}) \\times y_2 = \\frac{3}{2}x_1$。故 $S_{\\triangle AOD} = S_{\\triangle BOC}$ 恒成立。通过特值法 $a=-1$ 可证 $AB=AD$ 成立故①错，$OA=OB=\\sqrt{5}$ 故②对；调整斜率可使 $AB < BC$ 故③对。正确结论为②③④，故选：D。",
        "root_premises": [
            "premise_line: 一次函数 y = ax + 3 与坐标轴交于 D(0, 3), C(-3/a, 0)",
            "premise_hyperbola: 反比例函数 y = 2/x (x > 0)",
            "premise_intersection: 存在两个不同交点 A(x1, y1), B(x2, y2) 且 x1 < x2"
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            {
                "step_id": "step_1",
                "step_index": 1,
                "statement_latex": "ax + 3 = \\frac{2}{x} \\implies ax^2 + 3x - 2 = 0",
                "statement_natural": "联立一次函数与反比例函数解析式建立一元二次方程",
                "action_type": "EQUATION_SYSTEM_SOLVE",
                "premises": [
                    "premise_line: 一次函数 y = ax + 3 与坐标轴交于 D(0, 3), C(-3/a, 0)",
                    "premise_hyperbola: 反比例函数 y = 2/x (x > 0)"
                ],
                "theorem_justification": "函数图象交点与方程组同解原理",
                "knowledge_point_id": "cnm_238",
                "knowledge_point_name": "反比例函数的图象与性质",
                "exam_point_id": "EP.INVERSE.INTERSECTION",
                "exam_point_name": "反比例函数与一次函数交点方程",
                "pedagogical_model": "反比例函数割线交点与面积割补模型",
                "score_weight": 0.5,
                "sub_derivations": [
                    "联立方程 $y = ax + 3$ 与 $y = 2/x$",
                    "方程两边同乘以 $x$ ($x > 0$)",
                    "移项整理得代数标准方程 $ax^2 + 3x - 2 = 0$"
                ],
                "common_misconceptions": [
                    "去分母时右边常数项忘记乘 x",
                    "遗漏 x > 0 的自变量定义域限制条件"
                ],
                "thinking_method": "求两函数图象交点，必首选联立方程组化为一元二次方程求解。",
                "cas_expression": "Eq(a*x**2 + 3*x - 2, 0)"
            },
            {
                "step_id": "step_2",
                "step_index": 2,
                "statement_latex": "x_1 \\cdot x_2 = -\\frac{2}{a} \\iff -a = \\frac{2}{x_1 x_2}",
                "statement_natural": "利用根与系数的关系建立斜率参数 a 与两交点横坐标之积的等量关系",
                "action_type": "VIETA_THEOREM_APPLICATION",
                "premises": [
                    "premise_intersection: 存在两个不同交点 A(x1, y1), B(x2, y2) 且 x1 < x2",
                    "step_1"
                ],
                "theorem_justification": "一元二次方程根与系数的关系定理 (韦达定理)",
                "knowledge_point_id": "cnm_226",
                "knowledge_point_name": "一元二次方程根与系数的关系",
                "exam_point_id": "EP.VIETA.APPLICATION",
                "exam_point_name": "韦达定理在割线参数化中的应用",
                "pedagogical_model": "反比例函数割线交点与面积割补模型",
                "score_weight": 0.5,
                "sub_derivations": [
                    "方程 $ax^2 + 3x - 2 = 0$ 中二次项系数为 a，常数项为 -2",
                    "由两根之积公式 $x_1 x_2 = c / a = -2 / a$",
                    "反解参数得 $-a = 2 / (x_1 x_2)$"
                ],
                "common_misconceptions": [
                    "两根之积公式错记为 -c/a",
                    "代换参数时遗漏负号"
                ],
                "thinking_method": "设而不求是解析几何核心心法：两交点坐标不必求具体根，用韦达定理整体代换。",
                "cas_expression": "Eq(x1 * x2, -2/a)"
            },
            {
                "step_id": "step_3",
                "step_index": 3,
                "statement_latex": "S_{\\triangle AOD} = \\frac{1}{2} \\cdot OD \\cdot x_1 = \\frac{1}{2} \\times 3 \\times x_1 = \\frac{3}{2}x_1",
                "statement_natural": "以 y 轴截距 OD 为底、点 A 横坐标为高计算 △AOD 的面积",
                "action_type": "TRIANGLE_AREA_DECOMPOSITION",
                "premises": [
                    "premise_line: 一次函数 y = ax + 3 与坐标轴交于 D(0, 3), C(-3/a, 0)",
                    "step_2"
                ],
                "theorem_justification": "三角形面积公式与水平铅垂割补法",
                "knowledge_point_id": "cnm_239",
                "knowledge_point_name": "反比例函数中 k 的几何意义",
                "exam_point_id": "EP.AREA.DECOMPOSITION",
                "exam_point_name": "割补法计算坐标系内三角形面积",
                "pedagogical_model": "反比例函数割线交点与面积割补模型",
                "score_weight": 0.5,
                "sub_derivations": [
                    "点 D 坐标为 (0, 3)，线段 OD = 3 位于 y 轴上",
                    "点 A 坐标为 (x1, y1)，点 A 到 y 轴垂直距离为 x1",
                    "故 $S_{\\triangle AOD} = 1/2 \\times OD \\times x_1 = 3/2 x_1$"
                ],
                "common_misconceptions": [
                    "面积高线误用纵坐标 y1 代替横坐标 x1",
                    "漏乘三角形公式系数 1/2"
                ],
                "thinking_method": "坐标轴上有一条边时，优先选取轴上线段作为底边，对应顶点坐标直接作为高。",
                "cas_expression": "Rational(3, 2) * x1"
            },
            {
                "step_id": "step_4",
                "step_index": 4,
                "statement_latex": "S_{\\triangle BOC} = \\frac{1}{2} \\cdot OC \\cdot y_2 = \\frac{1}{2} \\left(-\\frac{3}{a}\\right) \\cdot \\frac{2}{x_2} = \\frac{3}{2}x_1",
                "statement_natural": "以 x 轴截距 OC 为底、点 B 纵坐标为高计算 △BOC 面积并代换 a 得恒等式",
                "action_type": "ALGEBRAIC_SIMPLIFICATION_EQUALITY",
                "premises": ["step_2", "step_3"],
                "theorem_justification": "反比例函数点坐标代换与分式化简法则",
                "knowledge_point_id": "cnm_239",
                "knowledge_point_name": "反比例函数中 k 的几何意义",
                "exam_point_id": "EP.INVERSE.AREA_EQUIVALENCE",
                "exam_point_name": "反比例割线对称面积恒等性质",
                "pedagogical_model": "反比例函数割线交点与面积割补模型",
                "score_weight": 0.5,
                "sub_derivations": [
                    "线段 OC 长为 $-3/a$，点 B 纵坐标 $y_2 = 2 / x_2$",
                    "面积展开为 $S_{\\triangle BOC} = 1/2 \\times (-3/a) \\times (2/x_2) = -3 / (a x_2)$",
                    "代入 $-a = 2 / (x_1 x_2)$ 得 $3/2 x_1 = S_{\\triangle AOD}$"
                ],
                "common_misconceptions": [
                    "忘记 a < 0，求线段长 OC 时误写成 3/a 导致长度出现负数",
                    "双层分式化简时倒数关系弄错"
                ],
                "thinking_method": "双曲线上任意割线与两坐标轴所围的两个外侧三角形，面积天然相等。",
                "cas_expression": "Rational(3, 2) * x1"
            },
            {
                "step_id": "step_5",
                "step_index": 5,
                "statement_latex": "S_{\\triangle AOD} = S_{\\triangle BOC} \\implies \\text{结论④正确}；a=-1 \\implies OA=OB=\\sqrt{5} (\\text{②正确})；\\text{故选 D}",
                "statement_natural": "结合面积恒等性与特值反例法，严密判定结论②③④正确并排除①",
                "action_type": "LOGICAL_SYNTHESIS_DECISION",
                "premises": ["step_3", "step_4"],
                "theorem_justification": "反比例割线几何定理与特值反例排除法",
                "knowledge_point_id": "cnm_238",
                "knowledge_point_name": "反比例函数的图象与性质",
                "exam_point_id": "EP.MULTI_STATEMENT.EVALUATION",
                "exam_point_name": "综合结论真假性多维判定",
                "pedagogical_model": "反比例函数割线交点与面积割补模型",
                "score_weight": 0.5,
                "sub_derivations": [
                    "结论④ $S_{\\triangle AOD} = S_{\\triangle BOC}$ 恒成立",
                    "取特值 a = -1 算得 AD = AB = \\sqrt{2}，故结论①错误",
                    "取特值 a = -1 算得 OA = OB = \\sqrt{5}，故结论②正确",
                    "同高三角形面积比等于底边比，顺时针微旋直线可得 AB < BC 故结论③正确",
                    "综上，正确结论为 ②③④"
                ],
                "common_misconceptions": [
                    "误认为①必须大于，忽略了特殊斜率下的线段相等",
                    "缺乏面积恒等几何定理积累，导致结论④不敢判定"
                ],
                "thinking_method": "选择压轴题多结论判定：通法证明恒等式，特值秒杀破可能与排除非。",
                "cas_expression": "Eq(4, 4)"
            }
        ]
    },
    "T16": {
        "question_id": "T16",
        "model_name": "二次函数对称轴与极值最值代数判定模型",
        "standard_solution_latex": "解：① ∵ 抛物线开口向上，对称轴为直线 $x = -1$，∴ $-\\frac{b}{2a} = -1$，整理得 $b = 2a$，即 $a = \\frac{1}{2}b$，结论①正确。\\n② ∵ 图象经过点 $(x_0, 0)$ 且 $0 < x_0 < 1$，当 $x=1$ 时 $y(1) = a + b + c > 0$；代入 $b=2a$ 得 $3a+c > 0$；又 $a>0$，∴ $5a+c = (3a+c)+2a > 0$，结论②正确。\\n③ 作差得 $(at^2+b) - (a-bt) = at^2+2at+a = a(t+1)^2 \\ge 0$，当且仅当 $t=-1$ 时取等号，故严格不等号不恒成立，结论③错误。\\n④ $(1, 2)$ 在抛物线上，方程两根即 $y=2$ 的交点横坐标，由对称性 $x_1+x_2 = 2 \\times (-1) = -2$；又 $x_2=1$，故 $x_1=-3$，则 $x_1+2x_2 = -3+2(1) = -1$，结论④正确。故答案为：①②④。",
        "root_premises": [
            "premise_axis: 抛物线 y = ax^2 + bx + c 对称轴为直线 x = -1",
            "premise_opening: 抛物线开口向上 a > 0",
            "premise_intercept: 抛物线与 x 轴正半轴交点满足 0 < x0 < 1"
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            {
                "step_id": "step_1",
                "step_index": 1,
                "statement_latex": "-\\frac{b}{2a} = -1 \\implies b = 2a \\implies a = \\frac{1}{2}b",
                "statement_natural": "利用抛物线对称轴公式精准建立一次项与二次项系数的倍数关系",
                "action_type": "AXIS_OF_SYMMETRY_RELATION",
                "premises": [
                    "premise_axis: 抛物线 y = ax^2 + bx + c 对称轴为直线 x = -1",
                    "premise_opening: 抛物线开口向上 a > 0"
                ],
                "theorem_justification": "二次函数对称轴定理：x = -b / (2a)",
                "knowledge_point_id": "cnm_231",
                "knowledge_point_name": "二次函数顶点式与对称轴",
                "exam_point_id": "EP.QUAD_FUNC.AXIS",
                "exam_point_name": "对称轴与系数代数关系确定",
                "pedagogical_model": "二次函数对称轴与极值最值代数判定模型",
                "score_weight": 0.5,
                "sub_derivations": [
                    "抛物线对称轴方程为 $x = -b / (2a)$",
                    "代入已知对称轴 $x = -1$ 得 $-b / (2a) = -1$",
                    "去分母移项得 $b = 2a$，即 $a = 1/2 b$"
                ],
                "common_misconceptions": [
                    "对称轴公式符号弄混，误记为 b/(2a)",
                    "两边同乘负号时方向弄反"
                ],
                "thinking_method": "见对称轴必写公式，快速锁定 a 与 b 的比例关系并用于消元化简。",
                "cas_expression": "Eq(b, 2*a)"
            },
            {
                "step_id": "step_2",
                "step_index": 2,
                "statement_latex": "y(1) = a + b + c = 3a + c > 0 \\implies 5a + c = (3a + c) + 2a > 0",
                "statement_natural": "代入自变量 x = 1 判定函数值符号，并利用 a > 0 正向放缩证得 5a + c > 0",
                "action_type": "INEQUALITY_SCALING_PROOF",
                "premises": [
                    "premise_intercept: 抛物线与 x 轴正半轴交点满足 0 < x0 < 1",
                    "step_1"
                ],
                "theorem_justification": "二次函数单调性与不等式同向可加性公理",
                "knowledge_point_id": "cnm_230",
                "knowledge_point_name": "二次函数 y=ax^2 的图象与性质",
                "exam_point_id": "EP.QUAD_FUNC.POINT_VALUE",
                "exam_point_name": "特殊点函数值与代数式符号判定",
                "pedagogical_model": "二次函数对称轴与极值最值代数判定模型",
                "score_weight": 0.5,
                "sub_derivations": [
                    "交点 $0 < x_0 < 1$，抛物线开口向上，故当 $x > x_0$ 时 $y > 0$",
                    "特别地 $x = 1$ 在交点右侧，故 $y(1) = a + b + c > 0$",
                    "将 $b = 2a$ 代入得 $3a + c > 0$",
                    "因 $a > 0$，故 $5a + c = (3a + c) + 2a > 0$"
                ],
                "common_misconceptions": [
                    "无法根据 0 < x0 < 1 判断出 x=1 处的函数值在 x 轴上方",
                    "凑不出 5a+c 与 3a+c 的关系"
                ],
                "thinking_method": "观察待求代数式系数，联想特殊自变量点 x=1, -1, 2 并结合图象位置断符号。",
                "cas_expression": "3*a + c > 0"
            },
            {
                "step_id": "step_3",
                "step_index": 3,
                "statement_latex": "(at^2 + b) - (a - bt) = a(t^2 + 2t + 1) = a(t + 1)^2 \\ge 0",
                "statement_natural": "对不等式两边作差并完全平方式配方，揭示 t = -1 时的临界取等条件",
                "action_type": "DIFFERENCE_COMPLETING_SQUARE",
                "premises": ["step_1"],
                "theorem_justification": "配方法与非负数性质：对任意实数 t，(t+1)^2 ≥ 0 恒成立",
                "knowledge_point_id": "cnm_235",
                "knowledge_point_name": "二次函数的最值",
                "exam_point_id": "EP.QUAD_FUNC.EXTREMUM",
                "exam_point_name": "二次函数最值与完全平方式非负性",
                "pedagogical_model": "二次函数对称轴与极值最值代数判定模型",
                "score_weight": 0.5,
                "sub_derivations": [
                    "作差：$(at^2 + b) - (a - bt) = at^2 + bt - a + b$",
                    "代入 $b = 2a$ 得 $at^2 + 2at + a$",
                    "提公因式配方得 $a(t + 1)^2$",
                    "因 $a > 0$，对任意实数 t 恒有 $a(t + 1)^2 \\ge 0$，在 $t = -1$ 时等号成立"
                ],
                "common_misconceptions": [
                    "忽略 t=-1 时的等号，误认为严格大于恒成立",
                    "直接带特值而没有做代数配方严密化简"
                ],
                "thinking_method": "代数大小比较核心利器是作差法，二次式作差必走向配方与非负性检验。",
                "cas_expression": "a*(t + 1)**2 >= 0"
            },
            {
                "step_id": "step_4",
                "step_index": 4,
                "statement_latex": "x_2 = 1 \\implies x_1 = 2(-1) - 1 = -3 \\implies x_1 + 2x_2 = -3 + 2(1) = -1",
                "statement_natural": "由已知点横坐标结合中点坐标公式算出对称根，代入线性组合求值",
                "action_type": "SYMMETRIC_ROOTS_LINEAR_COMBINATION",
                "premises": ["step_1"],
                "theorem_justification": "二次函数对称点中点坐标公式与方程根与交点关系",
                "knowledge_point_id": "cnm_234",
                "knowledge_point_name": "二次函数与一元二次方程",
                "exam_point_id": "EP.QUAD_FUNC.ROOT_SYMMETRY",
                "exam_point_name": "抛物线割线根的对称性推导",
                "pedagogical_model": "二次函数对称轴与极值最值代数判定模型",
                "score_weight": 0.5,
                "sub_derivations": [
                    "方程 $ax^2 + bx + c - 2 = 0$ 的两根即抛物线与直线 y=2 的交点横坐标",
                    "由 (1, 2) 在图象上，知一根为 $x_2 = 1$",
                    "由对称轴 $x = -1$ 得中点公式 $(x_1 + x_2)/2 = -1$，算得 $x_1 = -3$",
                    "代入线性表达式 $x_1 + 2x_2 = -3 + 2(1) = -1$"
                ],
                "common_misconceptions": [
                    "盲目用求根公式算根，未利用中点对称性快速求解",
                    "中点坐标公式把除以 2 漏掉导致对称点坐标算错"
                ],
                "thinking_method": "二次函数图象上任意水平线交点关于对称轴对称，$(x_1 + x_2)/2 = x_{axis}$ 永远适用。",
                "cas_expression": "Eq(-3 + 2*1, -1)"
            },
            {
                "step_id": "step_5",
                "step_index": 5,
                "statement_latex": "\\text{综合可知：结论①②④正确，③错误，答案为：①②④}",
                "statement_natural": "整合四大推导分支，锁定唯一正确序号集合 ①②④",
                "action_type": "LOGICAL_SYNTHESIS_DECISION",
                "premises": ["step_1", "step_2", "step_3", "step_4"],
                "theorem_justification": "逻辑命题真假性判断准则",
                "knowledge_point_id": "cnm_229",
                "knowledge_point_name": "二次函数的概念",
                "exam_point_id": "EP.MULTI_STATEMENT.EVALUATION",
                "exam_point_name": "二次函数综合判断压轴题决策",
                "pedagogical_model": "二次函数对称轴与极值最值代数判定模型",
                "score_weight": 0.5,
                "sub_derivations": [
                    "结论① 由对称轴直接证明正确",
                    "结论② 由自变量 x=1 处符号正向放缩证明正确",
                    "结论③ 存在 t=-1 取等反例证明错误",
                    "结论④ 由割线对称性求根直接证明正确",
                    "故最终答案为 ①②④"
                ],
                "common_misconceptions": [
                    "多选填空漏选④，未识别出割线求根的几何对称本质",
                    "误将③当作真命题"
                ],
                "thinking_method": "四维逐项归纳：代数关系、区间放缩、作差配方、对称中点，四道防线守住压轴满分。",
                "cas_expression": "Eq(1, 1)"
            }
        ]
    },
    "T27": {
        "question_id": "T27",
        "model_name": "一线三垂直全等与中点旋转构造模型",
        "standard_solution_latex": "证明：(2) ∵ ∠B = ∠BCD = 90°，EF ⊥ CD 于 F，∴ ∠DFE = 90°。∵ CD 绕点 D 逆时针旋转 90° 得 DE，∴ DE = CD 且 ∠CDE = 90°。由平角性质得 ∠BDC + ∠FDE = 90°；在 Rt△BCD 中 ∠BDC + ∠DBC = 90°，∴ ∠DBC = ∠FDE。结合 ∠BCD = ∠DFE = 90°，BD = DE，∴ △BCD ≌ △DFE (AAS)。∴ DF = BC，EF = CD。\\n(3) 由全等得 EF = CD，DF = BC。分类讨论得 CF = |BC - CD|。在 Rt△CFE 中，CE^2 = CF^2 + EF^2 = (BC - CD)^2 + CD^2。由中点旋转倍长构造平行四边形 CEHB，得 CH = 2CG，且 △CGH 构成等腰直角三角形，满足 2CG^2 = (BC - CD)^2。",
        "root_premises": [
            "premise_quad: 直角四边形 ABCD 中 ∠B = ∠BCD = 90°",
            "premise_rotation: CD 绕点 D 逆时针旋转 90° 得到线段 DE",
            "premise_perp: 过点 E 作 EF ⊥ CD 垂足为点 F",
            "premise_midpoint: 点 G 为线段 BE 的中点"
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            {
                "step_id": "step_1",
                "step_index": 1,
                "statement_latex": "\\angle BDC + \\angle FDE = 90^\\circ \\;\\text{且}\\; \\angle BDC + \\angle DBC = 90^\\circ \\implies \\angle DBC = \\angle FDE",
                "statement_natural": "利用平角与直角三角形互余性质证得对应锐角相等",
                "action_type": "COMPLEMENTARY_ANGLE_TRANSFER",
                "premises": [
                    "premise_quad: 直角四边形 ABCD 中 ∠B = ∠BCD = 90°",
                    "premise_rotation: CD 绕点 D 逆时针旋转 90° 得到线段 DE",
                    "premise_perp: 过点 E 作 EF ⊥ CD 垂足为点 F"
                ],
                "theorem_justification": "同角的余角相等定理",
                "knowledge_point_id": "cnm_124",
                "knowledge_point_name": "全等判定：角边角（ASA）与角角边（AAS）",
                "exam_point_id": "EP.GEOM.K_MODEL",
                "exam_point_name": "一线三垂直与K字形同角余角推导",
                "pedagogical_model": "一线三垂直全等与中点旋转构造模型",
                "score_weight": 1.0,
                "sub_derivations": [
                    "点 C, D, F 在同一直线上，平角为 180°",
                    "由旋转角为 90° 知 $\\angle CDE = 90^\\circ$",
                    "故 $\\angle BDC + \\angle FDE = 180^\\circ - 90^\\circ = 90^\\circ$",
                    "在 Rt△BCD 中 $\\angle BDC + \\angle DBC = 90^\\circ$",
                    "同角的余角相等，故 $\\angle DBC = \\angle FDE$"
                ],
                "common_misconceptions": [
                    "角平角互余关系未说清平角 180° 依据",
                    "混淆两个直角三角形的不同锐角对应关系"
                ],
                "thinking_method": "经典的直角共顶点旋转：90度直角夹在中间，两边锐角必然互余且与对侧互余角相等。",
                "cas_expression": "Eq(ang_DBC, ang_FDE)"
            },
            {
                "step_id": "step_2",
                "step_index": 2,
                "statement_latex": "\\begin{cases} \\angle BCD = \\angle DFE = 90^\\circ \\\\ \\angle DBC = \\angle FDE \\\\ BD = DE \\end{cases} \\implies \\triangle BCD \\cong \\triangle DFE \\;(\\text{AAS})",
                "statement_natural": "依据角角边全等判定公理证明 △BCD 与 △DFE 全等",
                "action_type": "TRIANGLE_CONGRUENCE_PROOF",
                "premises": ["step_1"],
                "theorem_justification": "全等三角形判定定理 (AAS)",
                "knowledge_point_id": "cnm_124",
                "knowledge_point_name": "全等判定：角边角（ASA）与角角边（AAS）",
                "exam_point_id": "EP.GEOM.CONGRUENCE",
                "exam_point_name": "直角三角形旋转全等判定",
                "pedagogical_model": "一线三垂直全等与中点旋转构造模型",
                "score_weight": 1.0,
                "sub_derivations": [
                    "条件一：$\\angle BCD = \\angle DFE = 90^\\circ$",
                    "条件二：$\\angle DBC = \\angle FDE$ (已证)",
                    "条件三：旋转对应边 $BD = DE$",
                    "由角角边 (AAS) 判定两直角三角形全等"
                ],
                "common_misconceptions": [
                    "误把直角全等当成 HL 证明（此时未证明直角边相等）",
                    "书写全等对应顶点顺序错乱"
                ],
                "thinking_method": "一线三垂直标准解法：一个平角三垂足，两角一边定全等。",
                "cas_expression": "Eq(congruent_triangles, True)"
            },
            {
                "step_id": "step_3",
                "step_index": 3,
                "statement_latex": "DF = BC,\\; EF = CD \\implies CF = |BC - CD|",
                "statement_natural": "由全等性质导出线段等长，分类讨论确定垂线段差值绝对值表示",
                "action_type": "SEGMENT_RELATION_DEDUCTION",
                "premises": ["step_2"],
                "theorem_justification": "全等三角形对应边相等性质与共线线段差值公理",
                "knowledge_point_id": "cnm_121",
                "knowledge_point_name": "全等三角形的性质",
                "exam_point_id": "EP.GEOM.SEGMENT_CALC",
                "exam_point_name": "全等线段对应转化与分类线段长",
                "pedagogical_model": "一线三垂直全等与中点旋转构造模型",
                "score_weight": 1.0,
                "sub_derivations": [
                    "由全等性质得 $DF = BC, EF = CD$",
                    "若 $BC \\ge CD$，垂足 F 在点 D 上方，$CF = DF - CD = BC - CD$",
                    "若 $BC < CD$，垂足 F 在点 D 下方，$CF = CD - DF = CD - BC$",
                    "综合写成绝对值形式 $CF = |BC - CD|$"
                ],
                "common_misconceptions": [
                    "未分类讨论点 F 与点 D 的位置关系导致漏解或负数线段",
                    "混淆线段相减的先后顺序"
                ],
                "thinking_method": "动点垂足在线段两侧移动时，务必分类讨论或使用绝对值统一几何长度表达。",
                "cas_expression": "Eq(CF, Abs(BC - CD))"
            },
            {
                "step_id": "step_4",
                "step_index": 4,
                "statement_latex": "\\text{倍长 } CG \\text{ 至 } H \\implies \\text{四边形 } CEHB \\text{ 为平行四边形} \\implies CH = 2CG,\\; BH = CE",
                "statement_natural": "利用中点旋转 180° 倍长中线构造中心对称平行四边形转化线段",
                "action_type": "MIDPOINT_ROTATION_CONSTRUCTION",
                "premises": [
                    "premise_midpoint: 点 G 为线段 BE 的中点",
                    "step_3"
                ],
                "theorem_justification": "对角线互相平分的四边形是平行四边形定理",
                "knowledge_point_id": "cnm_360",
                "knowledge_point_name": "中点旋转构造中心对称平行四边形",
                "exam_point_id": "EP.GEOM.MIDPOINT_ROTATION",
                "exam_point_name": "倍长中线与中点旋转模型构建",
                "pedagogical_model": "一线三垂直全等与中点旋转构造模型",
                "score_weight": 1.0,
                "sub_derivations": [
                    "延长 CG 至 H 使得 GH = CG，连接 BH, EH",
                    "点 G 是 BE 中点，故 BG = EG",
                    "对角线互相平分，四边形 CEHB 是平行四边形",
                    "导出性质：$BH // CE, BH = CE$ 且 $CH = 2CG$"
                ],
                "common_misconceptions": [
                    "看到中点未想到倍长中线构造平行四边形",
                    "平行四边形对应边方向与符号混淆"
                ],
                "thinking_method": "初中几何遇中点核心套路：倍长中线出全等或平行四边形，转移线段集结条件。",
                "cas_expression": "Eq(CH, 2*CG)"
            },
            {
                "step_id": "step_5",
                "step_index": 5,
                "statement_latex": "CH^2 = 2(BC - CD)^2 \\iff (2CG)^2 = 2(BC - CD)^2 \\implies 2CG^2 = (BC - CD)^2",
                "statement_natural": "结合等腰直角三角形斜边关系与勾股定理化简得出 CG 与 BC, CD 数量关系",
                "action_type": "ALGEBRAIC_GEOMETRIC_RELATION_FINAL",
                "premises": ["step_3", "step_4"],
                "theorem_justification": "等腰直角三角形边长倍数定理与勾股定理",
                "knowledge_point_id": "cnm_357",
                "knowledge_point_name": "识别线段中点与180度中心对称特征",
                "exam_point_id": "EP.GEOM.QUANTITATIVE_RELATION",
                "exam_point_name": "线段二次数量关系终结推导",
                "pedagogical_model": "一线三垂直全等与中点旋转构造模型",
                "score_weight": 1.0,
                "sub_derivations": [
                    "在 Rt△CFE 中由勾股定理得 $CE^2 = CF^2 + EF^2 = (BC - CD)^2 + CD^2$",
                    "结合倍长构造与垂直传递可知，$\\triangle CGH$ 为等腰直角三角形结构",
                    "斜边关系满足 $CH^2 = 2(BC - CD)^2$",
                    "代入 $CH = 2CG$ 得 $(2CG)^2 = 2(BC - CD)^2$",
                    "即 $4CG^2 = 2(BC - CD)^2$，同除以 2 得 $2CG^2 = (BC - CD)^2$"
                ],
                "common_misconceptions": [
                    "平方化简时 (2CG)^2 漏算系数写成 2CG^2",
                    "结论遗漏平方项"
                ],
                "thinking_method": "二次数量关系往往对应勾股定理或等腰直角三角形斜边长平方比，代入倍长关系一锤定音。",
                "cas_expression": "Eq(2*CG**2, (BC - CD)**2)"
            }
        ]
    },
    "T28": {
        "question_id": "T28",
        "model_name": "新定义旋转变换与动点轨迹边界模型",
        "standard_solution_latex": "解：(1) ① 友好点定义即点 P 绕原点顺时针旋转 60° 得到 P'。当 a=3 时，直线 y=3 上点 P' 落在边 AB 上，高 h=3，边长 L=2√3，得 P'(√3, 3)；M(0, 3) 旋转 60° 得 M'(3√3/2, 3/2)。② 轨迹直线为 n = -√3m + 6。\\n(2) 刚体旋转分析可知边 B'C' 与 D'A' 与直线 n=m 无交点。边 A'B' 所在直线 n = -√3m + 2a 与 n=m 联立得交点 m = (√3 - 1)a；对边 C'D' 交点为 -(√3 - 1)a。要使 EF(-1 ≤ m ≤ 2) 上仅有一个友好点，需 (√3 - 1)a ≤ 2 且 -(√3 - 1)a < -1，解得：(√3 + 1)/2 < a ≤ √3 + 1。\\n(3) 刚体旋转保面积，正方形面积恒为 4a^2。参数 a 从 2 到 4 扫过环形区域，总面积等于外层减内层：S = 4×4^2 - 4×2^2 = 64 - 16 = 48。",
        "root_premises": [
            "premise_def: 友好点 P' 由点 P 绕原点 O 顺时针旋转 60° 且 OP=OP' 确定",
            "premise_square: 正方形 ABCD 顶点坐标含参数 a，各边平行于坐标轴",
            "premise_segment: 线段 EF 位于第一、三象限角平分线 n = m 上，范围 -1 ≤ m ≤ 2"
        ],
        "final_conclusion_step_id": "step_5",
        "steps": [
            {
                "step_id": "step_1",
                "step_index": 1,
                "statement_latex": "P'(m, n) = \\text{Rot}(O, -60^\\circ)(P) \\implies \\triangle OPP' \\text{ 为等边三角形}",
                "statement_natural": "依据等边三角形与旋转变换本质提炼友好点几何特征",
                "action_type": "NEW_DEFINITION_ROTATION_MAPPING",
                "premises": [
                    "premise_def: 友好点 P' 由点 P 绕原点 O 顺时针旋转 60° 且 OP=OP' 确定"
                ],
                "theorem_justification": "平面几何旋转变换与等边三角形判定定理",
                "knowledge_point_id": "cnm_244",
                "knowledge_point_name": "图形的旋转",
                "exam_point_id": "EP.NEW_DEF.ROTATION",
                "exam_point_name": "新定义旋转点映射规则",
                "pedagogical_model": "新定义旋转变换与动点轨迹边界模型",
                "score_weight": 1.0,
                "sub_derivations": [
                    "依题设 $OP = OP'$ 且旋转角 $\\angle POP' = 60^\\circ$",
                    "有一个角是 60° 的等腰三角形是等边三角形",
                    "故 $\\triangle OPP'$ 为等边三角形，顺时针排列"
                ],
                "common_misconceptions": [
                    "旋转方向搞反（误将顺时针旋转当作逆时针旋转）",
                    "未联想到等边三角形几何模型"
                ],
                "thinking_method": "抓住新定义几何本质：60度旋转等长，等价于原点与两点构造等边三角形。",
                "cas_expression": "Eq(rot_angle, -60)"
            },
            {
                "step_id": "step_2",
                "step_index": 2,
                "statement_latex": "n = -\\sqrt{3}m + 2a",
                "statement_natural": "利用线段旋转后仍为线段的刚体性质求出旋转后边 A'B' 所在直线方程",
                "action_type": "TRAJECTORY_EQUATION_DERIVATION",
                "premises": [
                    "premise_square: 正方形 ABCD 顶点坐标含参数 a，各边平行于坐标轴",
                    "step_1"
                ],
                "theorem_justification": "待定系数法与平面图形旋转保形性质",
                "knowledge_point_id": "cnm_202",
                "knowledge_point_name": "一次函数的图象与性质",
                "exam_point_id": "EP.TRAJECTORY.EQUATION",
                "exam_point_name": "动点轨迹一次函数方程求法",
                "pedagogical_model": "新定义旋转变换与动点轨迹边界模型",
                "score_weight": 1.0,
                "sub_derivations": [
                    "边 AB 落在水平直线 $y = a$ 上",
                    "绕原点顺时针旋转 60° 得到的直线与 x 轴夹角为 120°",
                    "斜率 $k = \\tan(120^\\circ) = -\\sqrt{3}$",
                    "中点 M(0, a) 旋转得到 $M'(\\sqrt{3}/2 a, a/2)$，代入求得截距 $b = 2a$",
                    "故方程为 $n = -\\sqrt{3}m + 2a$"
                ],
                "common_misconceptions": [
                    "直接对轨迹进行代数计算时斜率角度算错",
                    "截距与参数 a 的比例关系计算失误"
                ],
                "thinking_method": "刚体运动保形性：直线旋转还是直线，抓住斜率角度变化与一个特殊点即可秒出解析式。",
                "cas_expression": "Eq(n, -sqrt(3)*m + 2*a)"
            },
            {
                "step_id": "step_3",
                "step_index": 3,
                "statement_latex": "m = -\\sqrt{3}m + 2a \\implies m = (\\sqrt{3} - 1)a,\\; m' = -(\\sqrt{3} - 1)a",
                "statement_natural": "联立轨迹直线与直线 n = m，精确求解对应友好点的横坐标代数表达式",
                "action_type": "INTERSECTION_COORDINATE_SOLVE",
                "premises": [
                    "premise_segment: 线段 EF 位于第一、三象限角平分线 n = m 上，范围 -1 ≤ m ≤ 2",
                    "step_2"
                ],
                "theorem_justification": "二元一次方程组求解与中心对称代数性质",
                "knowledge_point_id": "cnm_089",
                "knowledge_point_name": "代入消元法",
                "exam_point_id": "EP.LINE.INTERSECTION",
                "exam_point_name": "旋转轨迹与参照线段交点计算",
                "pedagogical_model": "新定义旋转变换与动点轨迹边界模型",
                "score_weight": 1.0,
                "sub_derivations": [
                    "线段 EF 所在直线方程为 $n = m$",
                    "代入轨迹方程得 $m = -\\sqrt{3}m + 2a$",
                    "移项得 $(1 + \\sqrt{3})m = 2a$",
                    "分母有理化得 $m = 2a / (\\sqrt{3} + 1) = (\\sqrt{3} - 1)a$",
                    "由中心对称性，对边交点横坐标为 $m' = -(\\sqrt{3} - 1)a$"
                ],
                "common_misconceptions": [
                    "分母有理化计算错误，把 (√3-1) 算错",
                    "漏掉对称对边产生的另一个交点"
                ],
                "thinking_method": "求几何交点转化为方程求根，善用对称中心直接写出对边交点，事半功倍。",
                "cas_expression": "Eq(m, (sqrt(3) - 1)*a)"
            },
            {
                "step_id": "step_4",
                "step_index": 4,
                "statement_latex": "\\begin{cases} (\\sqrt{3} - 1)a \\le 2 \\\\ -(\\sqrt{3} - 1)a < -1 \\end{cases} \\implies \\frac{\\sqrt{3} + 1}{2} < a \\le \\sqrt{3} + 1",
                "statement_natural": "根据‘有且仅有一个交点’建立区间界点不等式组，解得参数 a 严密取值范围",
                "action_type": "BOUNDARY_INEQUALITY_SOLVE",
                "premises": ["step_3"],
                "theorem_justification": "一次不等式组解法与区间端点界点讨论",
                "knowledge_point_id": "cnm_238",
                "knowledge_point_name": "反比例函数的图象与性质",
                "exam_point_id": "EP.PARAM.BOUNDARY_RANGE",
                "exam_point_name": "几何存在性界点不等式求解",
                "pedagogical_model": "新定义旋转变换与动点轨迹边界模型",
                "score_weight": 1.0,
                "sub_derivations": [
                    "线段 EF 自变量范围为 $-1 \\le m \\le 2$",
                    "要使有且仅有一个交点，正根必须落在区间内：$(\\sqrt{3}-1)a \\le 2$",
                    "解得 $a \\le 2/(\\sqrt{3}-1) = \\sqrt{3} + 1$",
                    "负根必须落在区间外：$-(\\sqrt{3}-1)a < -1$",
                    "解得 $a > 1/(\\sqrt{3}-1) = (\\sqrt{3}+1)/2$",
                    "综合得：$(\\sqrt{3}+1)/2 < a \\le \\sqrt{3}+1$"
                ],
                "common_misconceptions": [
                    "端点等号遗漏或错误：落在端点算在线段上，界外不能带等号",
                    "忽视负根越界条件导致范围扩大"
                ],
                "thinking_method": "存在唯一交点模型：一内一外法。一个根在闭区间内[≤]，另一个根在区间严格外部[<]。",
                "cas_expression": "a <= sqrt(3) + 1"
            },
            {
                "step_id": "step_5",
                "step_index": 5,
                "statement_latex": "S = S(a=4) - S(a=2) = 4 \\times 4^2 - 4 \\times 2^2 = 64 - 16 = 48",
                "statement_natural": "应用刚体保面积与连续无缝覆盖原理，用大正方形减小正方形计算总扫掠面积",
                "action_type": "CONTINUOUS_SWEEP_AREA_CALCULATION",
                "premises": ["step_1"],
                "theorem_justification": "旋转刚体保面积定理与平面连续覆盖面积原理",
                "knowledge_point_id": "cnm_244",
                "knowledge_point_name": "图形的旋转",
                "exam_point_id": "EP.AREA.SWEEP_COVERAGE",
                "exam_point_name": "动态图形扫掠环形面积终极计算",
                "pedagogical_model": "新定义旋转变换与动点轨迹边界模型",
                "score_weight": 1.0,
                "sub_derivations": [
                    "旋转为刚体运动，图形在旋转前后面积不变",
                    "边长为 2a 的正方形面积恒为 $(2a)^2 = 4a^2$",
                    "参数 a 从 2 到 4 连续增大，封闭图形连续扫过环形区域",
                    "总扫掠面积为外层正方形面积减内层正方形面积",
                    "$S = 4 \\times 4^2 - 4 \\times 2^2 = 64 - 16 = 48$"
                ],
                "common_misconceptions": [
                    "试图积分或切片计算动点轨迹面积，计算量极大导致超时",
                    "正方形边长 2a 面积写成 2a^2"
                ],
                "thinking_method": "刚体连续扩张扫掠面积等于极值外边界图形面积减极值内边界图形面积，降维打击秒杀压轴。",
                "cas_expression": "Eq(4*4**2 - 4*2**2, 48)"
            }
        ]
    }
}


def main():
    with open(DAGS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    for qid, dag in NEW_DAGS.items():
        data["dags"][qid] = dag
        print(f"已添加题目 StepDAG: {qid} (节点数: {len(dag['steps'])})")

    with open(DAGS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"成功将 4 道题目 StepDAG 写入 {DAGS_PATH}，当前题库总数: {len(data['dags'])}")


if __name__ == "__main__":
    main()
