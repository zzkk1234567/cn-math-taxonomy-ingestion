# -*- coding: utf-8 -*-
"""
inject_q20_q27_q28_slices.py
针对朱雨辰期中试卷三大高频失分认知断裂区（Q20 判别式代数符号运算与根的分布、
Q27 几何旋转手拉手与高阶辅助线、Q28 新定义动点等边旋转与隐形圆轨迹），
生成并注入 12 道具有严谨阶梯性与防错辨析属性的高价值微任务切片。
"""

import os
import json
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
SLICED_PATH = os.path.join(DATA_DIR, "sliced_mother_questions.json")

NEW_SLICES = [
    # ==========================================
    # 专题一：Q20 判别式代数符号运算与根的分布 (4题)
    # ==========================================
    {
        "id": "sliced_q20_step1_expand_sign_error",
        "name": "Q20阶梯切片(1) - 判别式展开符号误抵消与去括号变号辨析",
        "source": "北京初三期中诊断实操靶向题库",
        "source_type": "mother_topic_slice",
        "source_file": "初三期中数学代数与几何断裂区专项切片库",
        "topic_number": "22",
        "topic_name": "一元二次方程根的判别式",
        "mother_index": 201,
        "mother_source": "北京中考Q20一元二次方程代数运算专项",
        "sub_index": 1,
        "sub_title": "判别式去括号变号与同类项合并防错辨析",
        "prompt": "【限时 60 秒代数符号运算纠偏】\n在计算关于 $x$ 的一元二次方程 $x^2 - (2m+1)x + (m^2 + 2m) = 0$ 的根的判别式 $\\Delta$ 时，小辰同学的草稿纸上写道：\n$\\Delta = [-(2m+1)]^2 - 4\\times 1 \\times (m^2+2m) = (4m^2 + 4m + 1) - (4m^2 + 8m) = 4m - 8m + 1 = -4m + 1$。\n但在另一道题 $x^2 - 2(m-1)x + (m^2 - m) = 0$ 中，小辰展开 $\\Delta = [-2(m-1)]^2 - 4(m^2-m)$ 时，却将计算过程写为：\n$4(m^2-2m+1) - 4(m^2-m) = 4m^2 - 8m + 4 - 4m^2 - 4m$（误将 $-4\\times(-m)$ 写为 $-4m$），随后更误以为“-4m与-4m抵消为0”。\n请你：\n(1) 指出 $-4(m^2-m)$ 去括号后的正确化简结果；\n(2) 写出方程 $x^2 - 2(m-1)x + (m^2-m) = 0$ 的判别式 $\\Delta$ 最终化简正确结果，并总结去括号遇负号时的“防错口诀”。",
        "content": "【限时 60 秒代数符号运算纠偏】\n在计算关于 $x$ 的一元二次方程 $x^2 - (2m+1)x + (m^2 + 2m) = 0$ 的根的判别式 $\\Delta$ 时，小辰同学的草稿纸上写道：\n$\\Delta = [-(2m+1)]^2 - 4\\times 1 \\times (m^2+2m) = (4m^2 + 4m + 1) - (4m^2 + 8m) = 4m - 8m + 1 = -4m + 1$。\n但在另一道题 $x^2 - 2(m-1)x + (m^2 - m) = 0$ 中，小辰展开 $\\Delta = [-2(m-1)]^2 - 4(m^2-m)$ 时，却将计算过程写为：\n$4(m^2-2m+1) - 4(m^2-m) = 4m^2 - 8m + 4 - 4m^2 - 4m$（误将 $-4\\times(-m)$ 写为 $-4m$），随后更误以为“-4m与-4m抵消为0”。\n请你：\n(1) 指出 $-4(m^2-m)$ 去括号后的正确化简结果；\n(2) 写出方程 $x^2 - 2(m-1)x + (m^2-m) = 0$ 的判别式 $\\Delta$ 最终化简正确结果，并总结去括号遇负号时的“防错口诀”。",
        "answer": "(1) $-4(m^2-m) = -4m^2 + 4m$（注意负负得正）；\n(2) $\\Delta = 4(m^2 - 2m + 1) - 4m^2 + 4m = 4m^2 - 8m + 4 - 4m^2 + 4m = -4m + 4$。\n防错口诀：括号前面是负号，去掉括号各项都变号；同号相加符号不变绝对值相加（如 $-4m - 4m = -8m$ 绝非抵消为 0）。",
        "explanation": "本题精准靶向判别式展开的两大高频误区：①分配律展开 $-4(m^2-m)$ 时漏乘负号，把 $-4\\times(-m)$ 错算为 $-4m$；②混淆相反数抵消与同号合并，误将 $-4m-4m$ 当成 $4m-4m=0$。正确合并应为 $-8m$。严格遵循分配律与符号法则是避免假正确的第一步。",
        "difficulty": "basic",
        "variation_type": "procedural",
        "type": "short",
        "skills": ["cnm_221", "cnm_223"],
        "model_id": "model_quadratic_geometric_synthesis",
        "discrimination": 0.65,
        "duration_minutes": 3,
        "time_limit_sec": 60,
        "hints": {
            "H0": "【H0 审题与概念】审题注意判别式 $\\Delta = b^2 - 4ac$ 中 $b=-2(m-1), a=1, c=m^2-m$。",
            "H1": "【H1 条件挖掘】计算 $-4ac = -4\\times 1\\times (m^2-m)$，重点关注分配律乘入后的负负得正。",
            "H2": "【H2 变号规则】$-4\\times m^2 = -4m^2$，$-4\\times (-m) = +4m$。",
            "H3": "【H3 关键运算】展开完全平方得 $4m^2-8m+4$，与 $-4m^2+4m$ 合并同类项：$4m^2-4m^2=0$，$(-8m)+4m=-4m$，常数项为 4。",
            "H4": "【H4 参考答案要点】(1) $-4m^2+4m$；(2) $\\Delta = -4m+4$；口诀：负号去括号项项变号，同号相加绝不抵消。"
        },
        "ai_guided_question": "在去括号时，括号外部带有负系数时每一项的符号如何变化？同号两数相加与相反数相加的根本区别是什么？"
    },
    {
        "id": "sliced_q20_step2_discriminant_identity",
        "name": "Q20阶梯切片(2) - 含参判别式配方恒成立证明与不等号反转陷阱",
        "source": "北京初三期中诊断实操靶向题库",
        "source_type": "mother_topic_slice",
        "source_file": "初三期中数学代数与几何断裂区专项切片库",
        "topic_number": "22",
        "topic_name": "一元二次方程根的判别式",
        "mother_index": 202,
        "mother_source": "北京中考Q20一元二次方程代数运算专项",
        "sub_index": 2,
        "sub_title": "判别式恒成立证明与不等号反转陷阱",
        "prompt": "已知关于 $x$ 的一元二次方程 $x^2 - (2m-1)x + m^2 - m - 2 = 0$。\n(1) 求证：无论 $m$ 取何实数，该方程总有两个不相等的实数根；\n(2) 变式探究：若关于 $x$ 的一元二次方程 $x^2 - 2(k-2)x + k^2 - 3k = 0$ 的判别式为 $\\Delta_2$，小辰在求解 $\\Delta_2 > 0$ 时得到不等式 $-4k + 16 > 0$。小辰在两边同除以 $-4$ 时得出 $k > 4$。请纠正小辰的错误，写出正确的取值范围与所依据的不等式基本性质。",
        "content": "已知关于 $x$ 的一元二次方程 $x^2 - (2m-1)x + m^2 - m - 2 = 0$。\n(1) 求证：无论 $m$ 取何实数，该方程总有两个不相等的实数根；\n(2) 变式探究：若关于 $x$ 的一元二次方程 $x^2 - 2(k-2)x + k^2 - 3k = 0$ 的判别式为 $\\Delta_2$，小辰在求解 $\\Delta_2 > 0$ 时得到不等式 $-4k + 16 > 0$。小辰在两边同除以 $-4$ 时得出 $k > 4$。请纠正小辰的错误，写出正确的取值范围与所依据的不等式基本性质。",
        "answer": "(1) 证明：$\\Delta = [-(2m-1)]^2 - 4\\times 1 \\times (m^2 - m - 2) = (4m^2 - 4m + 1) - (4m^2 - 4m - 8) = 4m^2 - 4m + 1 - 4m^2 + 4m + 8 = 9$。因为 $9 > 0$ 恒成立，所以无论 $m$ 取何实数，方程总有两个不相等的实数根。\n(2) 纠正：小辰两边同除以负数 $-4$ 时忘记改变不等号方向。正确化简过程为：$-4k > -16$，两边同除以 $-4$ 得 $k < 4$。依据：不等式两边同乘以或除以同一个负数，不等号的方向必须改变。",
        "explanation": "(1) 展开平方与完全平方式时，二次项与一次项 $4m^2-4m$ 与 $-(4m^2-4m)$ 恰好精确抵消，常数项 $1 - (-8) = 9 > 0$ 恒成立。(2) 解不等式两边同除以负系数时必须反转不等号，这是中考一元一次不等式与判别式联立求解时极易扣分的致命细节。",
        "difficulty": "standard",
        "variation_type": "procedural",
        "type": "short",
        "skills": ["cnm_223", "cnm_100", "cnm_221"],
        "model_id": "model_quadratic_geometric_synthesis",
        "discrimination": 0.74,
        "duration_minutes": 6,
        "hints": {
            "H0": "【H0 审题与概念】审题明确题意：证明有两个不相等的实数根即证明 $\\Delta > 0$ 恒成立。",
            "H1": "【H1 条件挖掘】列出 $\\Delta = b^2 - 4ac$ 展开式，注意中括号内部 $(2m-1)^2 = 4m^2 - 4m + 1$。",
            "H2": "【H2 转化思路】后项 $-4(m^2-m-2) = -4m^2 + 4m + 8$。观察二次项与一次项是否能全部消去？",
            "H3": "【H3 关键运算】计算常数和：$1 + 8 = 9 > 0$；变式求解时，$-4k > -16$ 两边同除以负数方向反转。",
            "H4": "【H4 参考答案要点】(1) 展开得 $\\Delta = 9 > 0$ 恒成立；(2) 正确范围为 $k < 4$；依据为不等式性质3（同除负数不等号反向）。"
        },
        "ai_guided_question": "当判别式展开后各项含参二次与一次项均抵消时，剩余常数的符号意味着什么？在解不等式两边同除以负数时，最重要的操作是什么？"
    },
    {
        "id": "sliced_q20_step3_discriminant_complete_square",
        "name": "Q20阶梯切片(3) - 判别式完全平方配方证明实根恒存在",
        "source": "北京初三期中诊断实操靶向题库",
        "source_type": "mother_topic_slice",
        "source_file": "初三期中数学代数与几何断裂区专项切片库",
        "topic_number": "22",
        "topic_name": "一元二次方程根的判别式",
        "mother_index": 203,
        "mother_source": "北京中考Q20一元二次方程代数运算专项",
        "sub_index": 3,
        "sub_title": "判别式配方完全平方与非负性证明",
        "prompt": "已知关于 $x$ 的一元二次方程 $x^2 - (m+2)x + 2m - 1 = 0$。\n(1) 求该方程根的判别式 $\\Delta$（用含 $m$ 的代数式表示）；\n(2) 运用配方法证明：无论 $m$ 取何实数，该方程总有两个不相等的实数根；\n(3) 当 $m$ 为何值时，判别式 $\\Delta$ 取得最小值？最小值是多少？",
        "content": "已知关于 $x$ 的一元二次方程 $x^2 - (m+2)x + 2m - 1 = 0$。\n(1) 求该方程根的判别式 $\\Delta$（用含 $m$ 的代数式表示）；\n(2) 运用配方法证明：无论 $m$ 取何实数，该方程总有两个不相等的实数根；\n(3) 当 $m$ 为何值时，判别式 $\\Delta$ 取得最小值？最小值是多少？",
        "answer": "(1) $\\Delta = [-(m+2)]^2 - 4\\times 1 \\times (2m - 1) = (m^2 + 4m + 4) - (8m - 4) = m^2 - 4m + 8$。\n(2) 证明：对 $\\Delta$ 进行配方：$\\Delta = m^2 - 4m + 4 + 4 = (m-2)^2 + 4$。因为对任意实数 $m$，均有 $(m-2)^2 \\ge 0$，所以 $(m-2)^2 + 4 \\ge 4 > 0$ 恒成立。因此无论 $m$ 取何实数，方程总有两个不相等的实数根。\n(3) 当 $m = 2$ 时，完全平方式 $(m-2)^2 = 0$，$\\Delta$ 取得最小值 4。",
        "explanation": "当一元二次方程判别式展开后仍含有参数时，证明实数根恒存在的通用方法是配方法：将 $\\Delta$ 化为 $(m-a)^2 + k$ 的标准形式。由于完全平方式具备恒非负性 $(m-a)^2 \\ge 0$，只要常数项 $k > 0$，即可严谨证明 $\\Delta > 0$ 恒成立。",
        "difficulty": "standard",
        "variation_type": "conceptual",
        "type": "short",
        "skills": ["cnm_221", "cnm_223"],
        "model_id": "model_quadratic_geometric_synthesis",
        "discrimination": 0.76,
        "duration_minutes": 6,
        "hints": {
            "H0": "【H0 审题与概念】审题明确：参数不能直接消去时，如何证明一个关于参数的二次代数式恒大于0？",
            "H1": "【H1 条件挖掘】计算 $\\Delta = (m+2)^2 - 4(2m-1) = m^2 + 4m + 4 - 8m + 4 = m^2 - 4m + 8$。",
            "H2": "【H2 模型联想】回顾二次多项式配方法：$m^2 - 4m$ 加上一次项系数一半的平方 4，即可凑成完全平方式。",
            "H3": "【H3 关键运算】拆分常数项 $8 = 4 + 4$，得 $(m-2)^2 + 4$。利用 $(m-2)^2 \\ge 0$ 得出其严格大于 0。",
            "H4": "【H4 参考答案要点】(1) $\\Delta = m^2 - 4m + 8$；(2) 配方为 $(m-2)^2 + 4 \\ge 4 > 0$；(3) $m=2$ 时最小值 4。"
        },
        "ai_guided_question": "如何利用代数式的完全平方结构 $(X)^2 \\ge 0$ 来证明判别式 $\\Delta > 0$ 恒成立？"
    },
    {
        "id": "sliced_q20_step4_vieta_negative_roots_system",
        "name": "Q20阶梯切片(4) - 双负根/双实根符号分布与韦达定理三充要条件联立求解",
        "source": "北京初三期中诊断实操靶向题库",
        "source_type": "mother_topic_slice",
        "source_file": "初三期中数学代数与几何断裂区专项切片库",
        "topic_number": "22",
        "topic_name": "一元二次方程根的判别式与根与系数的关系",
        "mother_index": 204,
        "mother_source": "北京中考Q20一元二次方程代数运算专项",
        "sub_index": 4,
        "sub_title": "双负实根判定与韦达定理充要条件三式联立",
        "prompt": "已知关于 $x$ 的一元二次方程 $x^2 - 2(m-1)x + m^2 - 2m - 3 = 0$ 有两个不相等的实数根 $x_1, x_2$。\n(1) 求实数 $m$ 的取值范围；\n(2) 若这两个不相等的实数根均为负数（即双负实根），求实数 $m$ 的取值范围，请写出由判别式与韦达定理构成的三组充要不等式并求解交集；\n(3) 规律总结：若要求方程有两个同号实根、异号实根或双正实根，其充要条件分别是什么？",
        "content": "已知关于 $x$ 的一元二次方程 $x^2 - 2(m-1)x + m^2 - 2m - 3 = 0$ 有两个不相等的实数根 $x_1, x_2$。\n(1) 求实数 $m$ 的取值范围；\n(2) 若这两个不相等的实数根均为负数（即双负实根），求实数 $m$ 的取值范围，请写出由判别式与韦达定理构成的三组充要不等式并求解交集；\n(3) 规律总结：若要求方程有两个同号实根、异号实根或双正实根，其充要条件分别是什么？",
        "answer": "(1) 方程有两个不相等的实数根，必须 $\\Delta > 0$。$\\Delta = [-2(m-1)]^2 - 4(m^2-2m-3) = 4(m^2-2m+1) - 4m^2 + 8m + 12 = 16$。因为 $16 > 0$ 恒成立，所以 $m$ 取任意实数。\n(2) 两根均为负数（$x_1 < 0, x_2 < 0$）的充要条件为：\n① $\\Delta > 0 \\Rightarrow 16 > 0$（恒成立）；\n② 两根之和 $x_1 + x_2 < 0 \\Rightarrow 2(m-1) < 0 \\Rightarrow m < 1$；\n③ 两根之积 $x_1 x_2 > 0 \\Rightarrow m^2 - 2m - 3 > 0 \\Rightarrow (m-3)(m+1) > 0 \\Rightarrow m > 3$ 或 $m < -1$。\n联立不等式组取交集：$m < 1$ 与 ($m > 3$ 或 $m < -1$) 的公共部分为 $m < -1$。\n故实数 $m$ 的取值范围为 $m < -1$。\n(3) 规律总结：\n- 双正根：$\\Delta \\ge 0, x_1+x_2 > 0, x_1 x_2 > 0$；\n- 双负根：$\\Delta \\ge 0, x_1+x_2 < 0, x_1 x_2 > 0$；\n- 异号根：$\\Delta > 0, x_1 x_2 < 0$；\n- 异号且负根绝对值较大：$x_1 x_2 < 0$ 且 $x_1 + x_2 < 0$。",
        "explanation": "根的符号分布问题必须构筑三道防线：第一道防线 $\\Delta \\ge 0$ 保证实根存在；第二道防线 $x_1 x_2 > 0$ 锁定同号；第三道防线 $x_1 + x_2$ 定向正负。漏掉任一条件（如漏联立判别式或只看不等号不看乘积）都会导致严重解集错误。",
        "difficulty": "advanced",
        "variation_type": "integrated",
        "type": "short",
        "skills": ["cnm_223", "cnm_226", "cnm_100"],
        "model_id": "model_quadratic_geometric_synthesis",
        "discrimination": 0.86,
        "duration_minutes": 10,
        "hints": {
            "H0": "【H0 审题与概念】审题明确“双负实根”的代数刻画：两根都是实数，且各自小于0。",
            "H1": "【H1 条件挖掘】根据韦达定理：$x_1 + x_2 = -\\frac{b}{a} = 2(m-1)$，$x_1 x_2 = \\frac{c}{a} = m^2-2m-3$。",
            "H2": "【H2 模型联想】两负数相加为负（和小于0），两负数相乘为正（积大于0），不可遗漏判别式 $\\Delta > 0$。",
            "H3": "【H3 关键运算】解不等式组：$m < 1$ 与 $(m-3)(m+1)>0$。画数轴取公共区间得 $m < -1$。",
            "H4": "【H4 参考答案要点】(1) $m$ 为任意实数；(2) 联立三式求得 $m < -1$；(3) 总结同号、异号与双正双负判别准则。"
        },
        "ai_guided_question": "当两个实数根都小于 0 时，除了它们的和小于 0 之外，为什么必须同时满足积大于 0？如何防止遗漏判别式前提？"
    },

    # ==========================================
    # 专题二：Q27 几何旋转手拉手与高阶辅助线 (4题)
    # ==========================================
    {
        "id": "sliced_q27_step1_hand_in_hand_skeleton",
        "name": "Q27阶梯切片(1) - 等腰直角旋转手拉手全等骨架识别与旋转不变量提取",
        "source": "北京初三期中诊断实操靶向题库",
        "source_type": "mother_topic_slice",
        "source_file": "初三期中数学代数与几何断裂区专项切片库",
        "topic_number": "23",
        "topic_name": "图形的旋转与几何证明",
        "mother_index": 271,
        "mother_source": "北京中考Q27几何旋转压轴专项",
        "sub_index": 1,
        "sub_title": "手拉手模型全等骨架识别与旋转不变量提取",
        "prompt": "【手拉手全等骨架速辨】\n如图，在 $\\triangle ABC$ 和 $\\triangle ADE$ 中，$AB = AC, AD = AE, \\angle BAC = \\angle DAE = 90^\\circ$。连接 $BD, CE$。\n(1) 当 $\\triangle ADE$ 绕公共定点 $A$ 顺时针旋转任意角度（点 $D$ 不在 $AB$ 延长线上）时，请找出图中的一对全等三角形，并给出严格的几何证明；\n(2) 指出证明该全等三角形时所使用的核心旋转不变量（相等的边、公共角与旋转角的等量转化）。",
        "content": "【手拉手全等骨架速辨】\n如图，在 $\\triangle ABC$ 和 $\\triangle ADE$ 中，$AB = AC, AD = AE, \\angle BAC = \\angle DAE = 90^\\circ$。连接 $BD, CE$。\n(1) 当 $\\triangle ADE$ 绕公共定点 $A$ 顺时针旋转任意角度（点 $D$ 不在 $AB$ 延长线上）时，请找出图中的一对全等三角形，并给出严格的几何证明；\n(2) 指出证明该全等三角形时所使用的核心旋转不变量（相等的边、公共角与旋转角的等量转化）。",
        "answer": "(1) 全等三角形为 $\\triangle ABD \\cong \\triangle ACE$。\n证明：由题意知 $AB = AC, AD = AE$。\n$\\because \\angle BAC = \\angle DAE = 90^\\circ$，\n$\\therefore \\angle BAC - \\angle CAD = \\angle DAE - \\angle CAD$（或在旋转钝角时相加），\n即 $\\angle BAD = \\angle CAE$。\n在 $\\triangle ABD$ 和 $\\triangle ACE$ 中，\n$\\begin{cases} AB = AC \\\\ \\angle BAD = \\angle CAE \\\\ AD = AE \\end{cases}$，\n$\\therefore \\triangle ABD \\cong \\triangle ACE$ (SAS)。\n(2) 核心旋转不变量：① 绕公共定点 $A$ 旋转产生等长边 $AB=AC, AD=AE$；② 顶角相等通过同增/同减公共角 $\\angle CAD$ 导出夹角恒等 $\\angle BAD = \\angle CAE$。",
        "explanation": "手拉手模型的本质是共顶点的旋转变换。识别全等骨架时，紧盯公共旋转中心 $A$，提炼出两组等长旋转臂与恒等的顶角。同角加减公共角是推导旋转夹角相等的黄金法则。",
        "difficulty": "basic",
        "variation_type": "conceptual",
        "type": "short",
        "skills": ["cnm_332", "cnm_333", "cnm_334"],
        "model_id": "model_hand_in_hand",
        "discrimination": 0.66,
        "duration_minutes": 5,
        "hints": {
            "H0": "【H0 审题与概念】审题寻找图形的公共顶点是谁？是否存在两组等长线段？",
            "H1": "【H1 条件挖掘】两组等腰直角三角形共顶点 $A$，已知 $AB=AC, AD=AE, \\angle BAC=\\angle DAE=90^\\circ$。",
            "H2": "【H2 模型联想】观察由顶角分出的 $\\angle BAD$ 与 $\\angle CAE$：两顶角均减去中间公共角 $\\angle CAD$。",
            "H3": "【H3 关键运算】用 SAS 判定法则证明 $\\triangle ABD \\cong \\triangle ACE$。",
            "H4": "【H4 参考答案要点】(1) 证明 $\\triangle ABD \\cong \\triangle ACE$ (SAS)；(2) 旋转不变量为公共顶点两组对应边长及等角转化。"
        },
        "ai_guided_question": "在识别手拉手模型时，公共顶点是谁？哪两条线段是一对对应腰？如何利用同加或同减公共角证明夹角相等？"
    },
    {
        "id": "sliced_q27_step2_hand_in_hand_perpendicular",
        "name": "Q27阶梯切片(2) - 手拉手全等对应线段垂直与交角不变量探究",
        "source": "北京初三期中诊断实操靶向题库",
        "source_type": "mother_topic_slice",
        "source_file": "初三期中数学代数与几何断裂区专项切片库",
        "topic_number": "23",
        "topic_name": "图形的旋转与几何证明",
        "mother_index": 272,
        "mother_source": "北京中考Q27几何旋转压轴专项",
        "sub_index": 2,
        "sub_title": "手拉手对应边垂直与交角不变量证明",
        "prompt": "承接第(1)问的背景：在 $\\triangle ABC$ 和 $\\triangle ADE$ 中，$AB=AC, AD=AE, \\angle BAC=\\angle DAE=\\alpha (0^\\circ < \\alpha < 180^\\circ)$，连接 $BD$ 和 $CE$，两线段所在直线交于点 $P$。\n(1) 若 $\\alpha = 90^\\circ$，证明：$BD \\perp CE$；\n(2) 若 $\\alpha$ 为任意锐角或钝角，探究直线 $BD$ 与 $CE$ 所夹的锐角或直角与旋转角 $\\alpha$ 的数量关系，并结合“8字形”对顶角模型给出证明。",
        "content": "承接第(1)问的背景：在 $\\triangle ABC$ 和 $\\triangle ADE$ 中，$AB=AC, AD=AE, \\angle BAC=\\angle DAE=\\alpha (0^\\circ < \\alpha < 180^\\circ)$，连接 $BD$ 和 $CE$，两线段所在直线交于点 $P$。\n(1) 若 $\\alpha = 90^\\circ$，证明：$BD \\perp CE$；\n(2) 若 $\\alpha$ 为任意锐角或钝角，探究直线 $BD$ 与 $CE$ 所夹的锐角或直角与旋转角 $\\alpha$ 的数量关系，并结合“8字形”对顶角模型给出证明。",
        "answer": "(1) 证明：设 $BD$ 与 $AC$ 交于点 $O$，直线 $BD$ 与 $CE$ 交于点 $P$。\n由 $\\triangle ABD \\cong \\triangle ACE$ 得 $\\angle ABD = \\angle ACE$。\n在 $\\triangle AOB$ 和 $\\triangle POC$ 中，\n$\\because \\angle AOB = \\angle POC$（对顶角相等），且 $\\angle ABD = \\angle ACE$，\n$\\therefore \\angle CPO = \\angle BAO = \\angle BAC = 90^\\circ$。\n$\\therefore BD \\perp CE$。\n(2) 探究结论：直线 $BD$ 与 $CE$ 所夹的角恒等于 $\\alpha$（当 $\\alpha \\le 90^\\circ$ 时夹锐角为 $\\alpha$；当 $\\alpha > 90^\\circ$ 时夹角为 $180^\\circ-\\alpha$）。\n证明简析：由“8字导角”可知，$\\angle P = 180^\\circ - (\\angle ACE + \\angle POC) = 180^\\circ - (\\angle ABD + \\angle AOB) = \\angle BAC = \\alpha$。对应边旋转角与原图形旋转角严格保持一致。",
        "explanation": "手拉手模型的第二大核心性质：对应线段所在直线的夹角恒等于图形旋转角 $\\alpha$。运用 8 字形对顶角导角模型，可以瞬间将全等对应角相等转化为两直线的夹角，这是证明直线垂直或定角的核心破局点。",
        "difficulty": "standard",
        "variation_type": "procedural",
        "type": "short",
        "skills": ["cnm_334", "cnm_335", "cnm_336"],
        "model_id": "model_hand_in_hand",
        "discrimination": 0.76,
        "duration_minutes": 7,
        "hints": {
            "H0": "【H0 审题与概念】审题明确目标：证明两条直线垂直或夹角恒定，需要借助导角转化。",
            "H1": "【H1 条件挖掘】利用手拉手全等结论 $\\triangle ABD \\cong \\triangle ACE$，提炼对应角 $\\angle ABD = \\angle ACE$。",
            "H2": "【H2 模型联想】标出直线相交产生的 8 字形对顶角，寻找内角和传递途径。",
            "H3": "【H3 关键运算】在交点所在三角形中用 $180^\\circ$ 减去另外两角，代换出交角等于 $\\angle BAC = \\alpha$。",
            "H4": "【H4 参考答案要点】(1) 设交点利用8字形证 $\\angle CPO = \\angle BAO = 90^\\circ \\Rightarrow BD \\perp CE$；(2) 夹角恒等于 $\\alpha$。"
        },
        "ai_guided_question": "证明两直线垂直时，如何利用全等三角形产生的对应角相等以及‘对顶角8字模型’把直角传递到交点处？"
    },
    {
        "id": "sliced_q27_step3_midpoint_rotation_doubled_median",
        "name": "Q27阶梯切片(3) - 旋转变换中点连线与倍长中线构造平行四边形",
        "source": "北京初三期中诊断实操靶向题库",
        "source_type": "mother_topic_slice",
        "source_file": "初三期中数学代数与几何断裂区专项切片库",
        "topic_number": "23",
        "topic_name": "图形的旋转与几何证明",
        "mother_index": 273,
        "mother_source": "北京中考Q27几何旋转压轴专项",
        "sub_index": 3,
        "sub_title": "旋转至一般位置的倍长中线构造平行四边形",
        "prompt": "如图，在 $\\triangle ABC$ 和 $\\triangle ADE$ 中，$AB = AC, AD = AE, \\angle BAC = \\angle DAE = 90^\\circ$。\n取线段 $BC$ 的中点 $M$，连接 $AM$ 与 $DE$。当 $\\triangle ADE$ 绕点 $A$ 旋转至任意位置时：\n(1) 猜想线段 $AM$ 与 $DE$ 的数量关系与位置关系；\n(2) 针对你在(1)中的猜想给出证明。（破局引导：遇到线段中点 $M$，尝试延长 $AM$ 到点 $F$，使得 $MF = AM$，连接 $BF$ 构造倍长中线模型）。",
        "content": "如图，在 $\\triangle ABC$ 和 $\\triangle ADE$ 中，$AB = AC, AD = AE, \\angle BAC = \\angle DAE = 90^\\circ$。\n取线段 $BC$ 的中点 $M$，连接 $AM$ 与 $DE$。当 $\\triangle ADE$ 绕点 $A$ 旋转至任意位置时：\n(1) 猜想线段 $AM$ 与 $DE$ 的数量关系与位置关系；\n(2) 针对你在(1)中的猜想给出证明。（破局引导：遇到线段中点 $M$，尝试延长 $AM$ 到点 $F$，使得 $MF = AM$，连接 $BF$ 构造倍长中线模型）。",
        "answer": "(1) 猜想：$DE = 2AM$（即 $AM = \\frac{1}{2}DE$），且 $AM \\perp DE$。\n(2) 证明：延长 $AM$ 至点 $F$，使得 $MF = AM$，连接 $BF$。\n$\\because M$ 为 $BC$ 中点，$\\therefore BM = CM$。\n又 $\\because \\angle BMF = \\angle CMA$（对顶角），\n$\\therefore \\triangle BMF \\cong \\triangle CMA$ (SAS)，\n$\\therefore BF = AC$ 且 $\\angle MBF = \\angle C$。\n$\\therefore BF \\parallel AC \\Rightarrow \\angle ABF + \\angle BAC = 180^\\circ$。\n$\\because \\angle BAC = 90^\\circ, AB = AC$，\n$\\therefore \\angle ABF = 90^\\circ$，且 $BF = AB$。\n在 $\\triangle ABF$ 和 $\\triangle DAE$ 中，通过角的关系可证 $\\triangle ABF \\cong \\triangle DAE$（或等腰直角旋转全等），\n$\\therefore AF = DE$。$\\because AF = 2AM$，$\\therefore DE = 2AM$。\n同理结合角的关系可证 $AM \\perp DE$。",
        "explanation": "“遇中点，倍长中线”是破解分散线段的核心钥匙。倍长中线将线段 $AM$ 放大为 $AF=2AM$，并将中点另一侧的线段 $AC$ 平移转移至 $BF$，从而将原本毫无直接关联的 $AM$ 与旋转三角形 $ADE$ 组装至同一个全等三角形中。",
        "difficulty": "standard",
        "variation_type": "procedural",
        "type": "short",
        "skills": ["cnm_357", "cnm_358", "cnm_359", "cnm_334"],
        "model_id": "model_midpoint_rotation",
        "discrimination": 0.82,
        "duration_minutes": 9,
        "hints": {
            "H0": "【H0 审题与概念】审题关注题目关键条件“$M$ 是 $BC$ 的中点”。",
            "H1": "【H1 条件挖掘】中点联想：倍长中线 $AM$ 使 $MF=AM$，构造中心对称全等三角形 $\\triangle BMF \\cong \\triangle CMA$。",
            "H2": "【H2 模型联想】倍长后 $BF=AC=AB$，且 $BF \\parallel AC$，将角转化为互补角关系。",
            "H3": "【H3 关键运算】证明构造出的 $\\triangle ABF \\cong \\triangle EAD$ (SAS)，从而得到 $AF = DE$ 即 $2AM = DE$。",
            "H4": "【H4 参考答案要点】(1) $DE=2AM$ 且 $AM \\perp DE$；(2) 辅助线：倍长中线 $AM$ 至 $F$，构造平行四边形/全等三角形证明。"
        },
        "ai_guided_question": "遇到线段中点 $M$ 时，倍长中线构造的平行四边形或全等三角形如何将分散的线段关系集中到一起？"
    },
    {
        "id": "sliced_q27_step4_intercept_supplementary_he",
        "name": "Q27阶梯切片(4) - 对角互补模型与截长补短辅助线构造证明线段和差",
        "source": "北京初三期中诊断实操靶向题库",
        "source_type": "mother_topic_slice",
        "source_file": "初三期中数学代数与几何断裂区专项切片库",
        "topic_number": "23",
        "topic_name": "图形的旋转与几何证明",
        "mother_index": 274,
        "mother_source": "北京中考Q27几何旋转压轴专项",
        "sub_index": 4,
        "sub_title": "对角互补与旋转全等中的截长补短线段和差证明",
        "prompt": "如图，在四边形 $ABCD$ 中，$AB = AD, \\angle BAD = 60^\\circ, \\angle B + \\angle ADC = 180^\\circ$（对角互补）。连接 $AC$。\n(1) 探究线段 $BC, CD, AC$ 之间的数量关系，并运用“补短法”（延长 $CD$ 至 $E$ 使得 $DE = BC$，连接 $AE$）证明你的猜想；\n(2) 变式推广：若将条件“$\\angle BAD = 60^\\circ$”改为“$\\angle BAD = 90^\\circ$ 且 $AB=AD, \\angle B + \\angle ADC = 180^\\circ$”，线段 $BC, CD, AC$ 之间满足怎样的数量关系？请直接写出结论。",
        "content": "如图，在四边形 $ABCD$ 中，$AB = AD, \\angle BAD = 60^\\circ, \\angle B + \\angle ADC = 180^\\circ$（对角互补）。连接 $AC$。\n(1) 探究线段 $BC, CD, AC$ 之间的数量关系，并运用“补短法”（延长 $CD$ 至 $E$ 使得 $DE = BC$，连接 $AE$）证明你的猜想；\n(2) 变式推广：若将条件“$\\angle BAD = 60^\\circ$”改为“$\\angle BAD = 90^\\circ$ 且 $AB=AD, \\angle B + \\angle ADC = 180^\\circ$”，线段 $BC, CD, AC$ 之间满足怎样的数量关系？请直接写出结论。",
        "answer": "(1) 猜想：$AC = BC + CD$。\n证明（补短法）：延长 $CD$ 至点 $E$，使得 $DE = BC$，连接 $AE$。\n$\\because \\angle B + \\angle ADC = 180^\\circ$，又 $\\angle ADE + \\angle ADC = 180^\\circ$，\n$\\therefore \\angle B = \\angle ADE$。\n在 $\\triangle ABC$ 和 $\\triangle ADE$ 中，\n$\\begin{cases} AB = AD \\\\ \\angle B = \\angle ADE \\\\ BC = DE \\end{cases}$，\n$\\therefore \\triangle ABC \\cong \\triangle ADE$ (SAS)。\n$\\therefore AC = AE$ 且 $\\angle BAC = \\angle DAE$。\n$\\therefore \\angle CAE = \\angle CAD + \\angle DAE = \\angle CAD + \\angle BAC = \\angle BAD = 60^\\circ$。\n又 $\\because AC = AE$，\n$\\therefore \\triangle ACE$ 是等边三角形。\n$\\therefore AC = CE = CD + DE = CD + BC$。即 $AC = BC + CD$。\n(2) 变式结论：当 $\\angle BAD = 90^\\circ$ 时，同理旋转补短可得 $\\triangle ACE$ 为等腰直角三角形，故 $CE = \\sqrt{2}AC$，即 $BC + CD = \\sqrt{2}AC$（或 $AC = \\frac{\\sqrt{2}}{2}(BC+CD)$）。",
        "explanation": "当题目出现“对角互补且有等邻边 $AB=AD$”特征时，必有旋转全等！“补短法”将短线段 $BC$ 拼接到 $CD$ 的延长线上，利用互补角补成平角，将两条分散线段拉直拼接为一条连续线段 $CE$，再结合特殊顶角转化为等边或等腰直角三角形快速破解。",
        "difficulty": "advanced",
        "variation_type": "integrated",
        "type": "short",
        "skills": ["cnm_342", "cnm_352", "cnm_354", "cnm_338"],
        "model_id": "model_hand_in_hand",
        "discrimination": 0.88,
        "duration_minutes": 12,
        "hints": {
            "H0": "【H0 审题与概念】审题发现：$AB=AD$ 且 $\\angle B+\\angle D=180^\\circ$，这是极其标准的对角互补旋转模型特征。",
            "H1": "【H1 条件挖掘】补短辅助线：延长 $CD$ 至 $E$ 使 $DE=BC$，连接 $AE$。平角补角等于 $\\angle B$。",
            "H2": "【H2 模型联想】证明 $\\triangle ABC \\cong \\triangle ADE$ (SAS)，得出对应边 $AC=AE$ 以及对应角相等。",
            "H3": "【H3 关键运算】导角得 $\\angle CAE = \\angle BAD = 60^\\circ$，顶角为 $60^\\circ$ 的等腰三角形必为等边三角形。",
            "H4": "【H4 参考答案要点】(1) 证明 $AC = BC + CD$；(2) $\\angle BAD=90^\\circ$ 时结论为 $BC + CD = \\sqrt{2}AC$。"
        },
        "ai_guided_question": "当证明两条线段之和等于第三条线段时，截长法和补短法分别是如何通过全等构造把两条折线段拉直为一条线段的？"
    },

    # ==========================================
    # 专题三：Q28 新定义动点、等边三角形旋转与隐形圆轨迹 (4题)
    # ==========================================
    {
        "id": "sliced_q28_step1_equilateral_rotate_coords",
        "name": "Q28阶梯切片(1) - 动点等边三角形 60° 旋转对应点坐标计算与轨迹解析",
        "source": "北京初三期中诊断实操靶向题库",
        "source_type": "mother_topic_slice",
        "source_file": "初三期中数学代数与几何断裂区专项切片库",
        "topic_number": "24",
        "topic_name": "中考新定义动点与图形变换",
        "mother_index": 281,
        "mother_source": "北京中考Q28新定义动点探究专项",
        "sub_index": 1,
        "sub_title": "动点等边三角形旋转60度对应点坐标快速计算",
        "prompt": "在平面直角坐标系 $xOy$ 中，已知定点 $A(2, 0)$，动点 $P(t, 0)$ 在 $x$ 轴正半轴上运动（$t > 2$）。以 $AP$ 为边在 $x$ 轴上方作等边三角形 $\\triangle APQ$（按逆时针方向排列顶点 $A, P, Q$）。\n(1) 点 $Q$ 可以看作点 $P$ 绕定点 $A$ 逆时针旋转 $60^\\circ$ 得到。过点 $Q$ 作 $QH \\perp x$ 轴于 $H$，根据含 $30^\\circ$ 角的直角三角形三边比，用含 $t$ 的代数式表示点 $Q$ 的横、纵坐标；\n(2) 当 $t$ 在实数范围内变化（$t > 2$）时，求动点 $Q$ 的轨迹所在的直线解析式；\n(3) 变式思考：若动点 $P$ 在直线 $y = x$ 上运动，以定点 $O(0,0)$ 与 $P$ 的连线为边作等边三角形 $\\triangle OPQ$，动点 $Q$ 的轨迹是一条怎样的几何图形？",
        "content": "在平面直角坐标系 $xOy$ 中，已知定点 $A(2, 0)$，动点 $P(t, 0)$ 在 $x$ 轴正半轴上运动（$t > 2$）。以 $AP$ 为边在 $x$ 轴上方作等边三角形 $\\triangle APQ$（按逆时针方向排列顶点 $A, P, Q$）。\n(1) 点 $Q$ 可以看作点 $P$ 绕定点 $A$ 逆时针旋转 $60^\\circ$ 得到。过点 $Q$ 作 $QH \\perp x$ 轴于 $H$，根据含 $30^\\circ$ 角的直角三角形三边比，用含 $t$ 的代数式表示点 $Q$ 的横、纵坐标；\n(2) 当 $t$ 在实数范围内变化（$t > 2$）时，求动点 $Q$ 的轨迹所在的直线解析式；\n(3) 变式思考：若动点 $P$ 在直线 $y = x$ 上运动，以定点 $O(0,0)$ 与 $P$ 的连线为边作等边三角形 $\\triangle OPQ$，动点 $Q$ 的轨迹是一条怎样的几何图形？",
        "answer": "(1) 线段 $AP = t - 2$。\n在 Rt$\\triangle AHQ$ 中，$\\angle QAH = 60^\\circ, \\angle AQH = 30^\\circ$，斜边 $AQ = AP = t - 2$。\n$\\therefore AH = AQ \\cdot \\cos 60^\\circ = \\frac{1}{2}(t - 2)$，\n$QH = AQ \\cdot \\sin 60^\\circ = \\frac{\\sqrt{3}}{2}(t - 2)$。\n$\\therefore$ 点 $Q$ 的横坐标 $x_Q = x_A + AH = 2 + \\frac{1}{2}(t - 2) = \\frac{1}{2}t + 1$；\n点 $Q$ 的纵坐标 $y_Q = QH = \\frac{\\sqrt{3}}{2}(t - 2)$。\n故点 $Q$ 坐标为 $(\\frac{1}{2}t + 1, \\frac{\\sqrt{3}}{2}t - \\sqrt{3})$。\n(2) 消去参数 $t$：由 $x = \\frac{1}{2}t + 1 \\Rightarrow t = 2x - 2$。\n代入纵坐标：$y = \\frac{\\sqrt{3}}{2}(2x - 2) - \\sqrt{3} = \\sqrt{3}x - 2\\sqrt{3}$。\n因 $t > 2$，则 $x > 2$，故点 $Q$ 的轨迹是射线 $y = \\sqrt{3}x - 2\\sqrt{3} (x > 2)$。\n(3) 动点 $P$ 轨迹为过原点的直线 $y=x$，等边三角形旋转 $60^\\circ$ 本质是绕原点旋转定角 $60^\\circ$，因此动点 $Q$ 的轨迹依然是一条过原点的直线。",
        "explanation": "动点等边三角形旋转问题的破局核心是“几何坐标化”与“参数消元”：将旋转 $60^\\circ$ 借助特殊直角三角形三边比（$1:\\sqrt{3}:2$）化解为水平位移与竖直位移，表达出动点坐标 $(x(t), y(t))$，然后消去参数 $t$ 即可获得轨迹解析式。",
        "difficulty": "basic",
        "variation_type": "conceptual",
        "type": "short",
        "skills": ["cnm_276", "cnm_332", "cnm_348"],
        "model_id": "model_hand_in_hand",
        "discrimination": 0.70,
        "duration_minutes": 6,
        "hints": {
            "H0": "【H0 审题与概念】审题明确等边三角形边长为 $AP = t - 2$，内角均为 $60^\\circ$。",
            "H1": "【H1 条件挖掘】过 $Q$ 作 $x$ 轴垂线构造 Rt$\\triangle AHQ$，$\\angle QAH = 60^\\circ$。",
            "H2": "【H2 模型联想】特殊角边长比：$30^\\circ$ 所对直角边是斜边一半，另一直角边是其 $\\sqrt{3}$ 倍。",
            "H3": "【H3 关键运算】计算得横坐标 $x = \\frac{1}{2}t + 1$，纵坐标 $y = \\frac{\\sqrt{3}}{2}(t-2)$，消参化简得 $y = \\sqrt{3}x - 2\\sqrt{3}$。",
            "H4": "【H4 参考答案要点】(1) $Q(\\frac{1}{2}t+1, \\frac{\\sqrt{3}}{2}t-\\sqrt{3})$；(2) 射线 $y = \\sqrt{3}x - 2\\sqrt{3} (x > 2)$；(3) 依然是一条过原点的直线。"
        },
        "ai_guided_question": "如何利用 $30^\\circ-60^\\circ-90^\\circ$ 特殊直角三角形的高和底边比，将旋转 $60^\\circ$ 转化为坐标轴上的水平投影与竖直投影？"
    },
    {
        "id": "sliced_q28_step2_friendly_points_boundary",
        "name": "Q28阶梯切片(2) - 新定义“界距友好点”正方形区域边界轨迹与线段覆盖",
        "source": "北京初三期中诊断实操靶向题库",
        "source_type": "mother_topic_slice",
        "source_file": "初三期中数学代数与几何断裂区专项切片库",
        "topic_number": "24",
        "topic_name": "中考新定义动点与图形变换",
        "mother_index": 282,
        "mother_source": "北京中考Q28新定义动点探究专项",
        "sub_index": 2,
        "sub_title": "新定义点到正方形边界轨迹与线段参数覆盖",
        "prompt": "【新定义轨迹探究】\n在平面直角坐标系 $xOy$ 中，正方形 $ABCD$ 的四个顶点分别为 $A(0,0), B(4,0), C(4,4), D(0,4)$。\n对于平面内任意一点 $P$，若正方形 $ABCD$ 的四条边上存在点 $Q$，使得 $PQ \\le 1$，则称点 $P$ 是正方形 $ABCD$ 的“内聚友好点”。\n(1) 判断原点 $O(0,0)$ 是否为正方形 $ABCD$ 的“内聚友好点”，并说明理由；\n(2) 探究所有“内聚友好点”所围成的平面区域特征；\n(3) 已知线段 $EF$ 的两端点为 $E(t, 2), F(t+2, 2)$。若线段 $EF$ 上的每一个点都是正方形 $ABCD$ 的“内聚友好点”，求实数 $t$ 的取值范围。",
        "content": "【新定义轨迹探究】\n在平面直角坐标系 $xOy$ 中，正方形 $ABCD$ 的四个顶点分别为 $A(0,0), B(4,0), C(4,4), D(0,4)$。\n对于平面内任意一点 $P$，若正方形 $ABCD$ 的四条边上存在点 $Q$，使得 $PQ \\le 1$，则称点 $P$ 是正方形 $ABCD$ 的“内聚友好点”。\n(1) 判断原点 $O(0,0)$ 是否为正方形 $ABCD$ 的“内聚友好点”，并说明理由；\n(2) 探究所有“内聚友好点”所围成的平面区域特征；\n(3) 已知线段 $EF$ 的两端点为 $E(t, 2), F(t+2, 2)$。若线段 $EF$ 上的每一个点都是正方形 $ABCD$ 的“内聚友好点”，求实数 $t$ 的取值范围。",
        "answer": "(1) 原点 $O(0,0)$ 就是正方形的顶点 $A$。取边上点 $Q=A(0,0)$，则 $OQ = 0 \\le 1$，满足定义。故原点 $O$ 是内聚友好点。\n(2) “内聚友好点”几何意义为：到正方形四条边的最小距离不超过 1 的点。在外部为四边外扩 1 并在四角各带 $\\frac{1}{4}$ 圆弧的圆角矩形；在内部为四边内缩 1 的环形覆盖带（中心 $1 < x < 3, 1 < y < 3$ 区域到四边距离均大于 1，不属于友好点）。\n(3) 线段 $EF$ 位于水平直线 $y=2$ 上。在正方形内部，$y=2$ 处到上下边 $y=0$ 和 $y=4$ 的距离恒为 2（$>1$），因此只能靠左右边 $x=0$ 和 $x=4$ 提供友好点。\n点 $P(x, 2)$ 到左边距离为 $|x| \\le 1 \\Rightarrow -1 \\le x \\le 1$；到右边距离为 $|4-x| \\le 1 \\Rightarrow 3 \\le x \\le 5$。\n线段 $EF$ 对应区间为 $[t, t+2]$，长度为 2。而有效区间 $[-1, 1]$ 长度恰为 2，区间 $[3, 5]$ 长度也恰为 2。\n要使线段 $EF$ 全部落在友好点区域内，必须有：\n$[t, t+2] \\subseteq [-1, 1] \\Rightarrow t = -1$；\n或者 $[t, t+2] \\subseteq [3, 5] \\Rightarrow t = 3$。\n故实数 $t$ 的取值为 $t = -1$ 或 $t = 3$。",
        "explanation": "将新定义“存在边上一点使 $PQ \\le 1$”精准翻译为几何距离“点 $P$ 到图形边界的最小距离 $d(P, \\partial \\Omega) \\le 1$”。通过剖析水平直线 $y=2$ 穿过正方形时的距离约束，锁定有效区间 $[-1, 1]$ 与 $[3, 5]$，最后用线段区间包含关系确定参数值。",
        "difficulty": "standard",
        "variation_type": "procedural",
        "type": "short",
        "skills": ["cnm_363", "cnm_250", "cnm_323"],
        "model_id": "model_hidden_apollonius_circle",
        "discrimination": 0.80,
        "duration_minutes": 8,
        "hints": {
            "H0": "【H0 审题与概念】审题将新定义翻译为几何语言：点 $P$ 到正方形周界四条边的距离 $\\le 1$。",
            "H1": "【H1 条件挖掘】线段 $EF$ 处于直线 $y=2$ 上，此时点到上边 $y=4$ 和下边 $y=0$ 的距离都是 2，均大于 1。",
            "H2": "【H2 模型联想】因此线段上的点必须靠近左边 $x=0$（距离 $\\le 1$）或靠近右边 $x=4$（距离 $\\le 1$）。",
            "H3": "【H3 关键运算】解不等式：$-1 \\le x \\le 1$ 或 $3 \\le x \\le 5$。线段长为 2，两闭区间长度也恰为 2，端点必须对齐。",
            "H4": "【H4 参考答案要点】(1) 是，距离为0；(2) 周界外扩与内缩1形成的带状区域；(3) $t = -1$ 或 $t = 3$。"
        },
        "ai_guided_question": "新定义中‘存在点 $Q$ 使得 $PQ \\le 1$’，几何本质上是在考查点 $P$ 到正方形边界的什么距离？如何利用距离不等式确定线段的端点约束？"
    },
    {
        "id": "sliced_q28_step3_hidden_circle_diameter",
        "name": "Q28阶梯切片(3) - 直角对直径隐形圆轨迹与切线临界参数分析",
        "source": "北京初三期中诊断实操靶向题库",
        "source_type": "mother_topic_slice",
        "source_file": "初三期中数学代数与几何断裂区专项切片库",
        "topic_number": "24",
        "topic_name": "中考新定义动点与图形变换",
        "mother_index": 283,
        "mother_source": "北京中考Q28新定义动点探究专项",
        "sub_index": 3,
        "sub_title": "直角对直径隐形圆轨迹与相交临界斜率分析",
        "prompt": "【隐形圆轨迹与切线极值】\n在平面直角坐标系 $xOy$ 中，已知定点 $A(-2, 0), B(2, 0)$。动点 $P$ 满足 $\\angle APB = 90^\\circ$。\n(1) 指出动点 $P$ 的几何运动轨迹，并写出该轨迹的图形特征与方程；\n(2) 直线 $l$ 经过定点 $C(0, 3)$，斜率为 $k$，其表达式为 $y = kx + 3$。\n    ① 当直线 $l$ 与动点 $P$ 的轨迹恰好相切时，求斜率 $k$ 的值；\n    ② 若直线 $l$ 与动点 $P$ 的运动轨迹有两个不同的公共点，求实数 $k$ 的取值范围（注意：轨迹中是否包含点 $A$ 和点 $B$）。",
        "content": "【隐形圆轨迹与切线极值】\n在平面直角坐标系 $xOy$ 中，已知定点 $A(-2, 0), B(2, 0)$。动点 $P$ 满足 $\\angle APB = 90^\\circ$。\n(1) 指出动点 $P$ 的几何运动轨迹，并写出该轨迹的图形特征与方程；\n(2) 直线 $l$ 经过定点 $C(0, 3)$，斜率为 $k$，其表达式为 $y = kx + 3$。\n    ① 当直线 $l$ 与动点 $P$ 的轨迹恰好相切时，求斜率 $k$ 的值；\n    ② 若直线 $l$ 与动点 $P$ 的运动轨迹有两个不同的公共点，求实数 $k$ 的取值范围（注意：轨迹中是否包含点 $A$ 和点 $B$）。",
        "answer": "(1) 动点 $P$ 对定线段 $AB$ 的张角恒为 $90^\\circ$（直角所对的弦是直径）。因此点 $P$ 的轨迹是以 $AB$ 的中点 $O(0,0)$ 为圆心、$OA = 2$ 为半径的圆（除去点 $A(-2,0)$ 和点 $B(2,0)$ 两点，因为当 $P$ 与 $A$ 或 $B$ 重合时无法构成直角三角形）。轨迹方程为 $x^2 + y^2 = 4 (y \\ne 0)$。\n(2) ① 直线 $l: kx - y + 3 = 0$ 与圆 $x^2 + y^2 = 4$ 相切。圆心 $O(0,0)$ 到直线 $l$ 的距离等于半径 $R=2$：\n$d = \\frac{|3|}{\\sqrt{k^2 + 1}} = 2 \\Rightarrow \\frac{9}{k^2 + 1} = 4 \\Rightarrow k^2 = \\frac{5}{4} \\Rightarrow k = \\pm \\frac{\\sqrt{5}}{2}$。\n② 直线与轨迹相交有两个公共点，首先圆心距小于半径 $d < 2 \\Rightarrow \\frac{3}{\\sqrt{k^2+1}} < 2 \\Rightarrow k^2 > \\frac{5}{4}$，即 $k > \\frac{\\sqrt{5}}{2}$ 或 $k < -\\frac{\\sqrt{5}}{2}$。\n再检验空心端点 $A(-2,0)$ 与 $B(2,0)$：\n若直线过 $A(-2,0)$，代入得 $0 = -2k+3 \\Rightarrow k = \\frac{3}{2}$；\n若直线过 $B(2,0)$，代入得 $0 = 2k+3 \\Rightarrow k = -\\frac{3}{2}$。\n当 $k = \\pm \\frac{3}{2}$ 时，直线经过端点，交点只有 1 个，必须剔除。\n故实数 $k$ 的取值范围为：$k \\in (-\\infty, -\\frac{3}{2}) \\cup (-\\frac{3}{2}, -\\frac{\\sqrt{5}}{2}) \\cup (\\frac{\\sqrt{5}}{2}, \\frac{3}{2}) \\cup (\\frac{3}{2}, +\\infty)$。",
        "explanation": "“直角对直径”是中考最核心的隐形圆构型。本题的压轴陷阱在于“扣除退化端点”：因为点 $P$ 必须与 $A, B$ 构成三角形，所以直径两端点不能取。相交两个公共点的范围必须扣除经过端点的割线斜率 $k = \\pm 1.5$。",
        "difficulty": "advanced",
        "variation_type": "integrated",
        "type": "short",
        "skills": ["cnm_364", "cnm_368", "cnm_369", "cnm_252"],
        "model_id": "model_hidden_apollonius_circle",
        "discrimination": 0.88,
        "duration_minutes": 10,
        "hints": {
            "H0": "【H0 审题与概念】审题提取几何模型：动点对定线段张角恒为 $90^\\circ$，联想直角对直径隐形圆。",
            "H1": "【H1 条件挖掘】圆心为 $AB$ 中点 $O(0,0)$，半径为 2。务必注意：三点构成三角形，必须挖去 $A, B$ 两点！",
            "H2": "【H2 模型联想】利用点到直线距离公式 $d = \\frac{|ax_0+by_0+c|}{\\sqrt{a^2+b^2}}$ 计算圆心距与相切条件。",
            "H3": "【H3 关键运算】相切得 $k = \\pm \\frac{\\sqrt{5}}{2}$。割线有两个交点时 $k^2 > 5/4$，并扣除经过 $(\\pm 2, 0)$ 的斜率 $\\pm 3/2$。",
            "H4": "【H4 参考答案要点】(1) 以原点为圆心、2为半径的圆（除 $A,B$）；(2) ① $k=\\pm \\frac{\\sqrt{5}}{2}$；② 割线区间扣除 $\\pm 1.5$。"
        },
        "ai_guided_question": "当 $\\angle APB=90^\\circ$ 时，动点 $P$ 落在怎样的圆上？为什么点 $A$ 和点 $B$ 本身必须从轨迹中扣除？"
    },
    {
        "id": "sliced_q28_step4_trajectory_coverage_critical",
        "name": "Q28阶梯切片(4) - 阿氏圆/隐形圆轨迹覆盖与多边形边界相交参数临界讨论",
        "source": "北京初三期中诊断实操靶向题库",
        "source_type": "mother_topic_slice",
        "source_file": "初三期中数学代数与几何断裂区专项切片库",
        "topic_number": "24",
        "topic_name": "中考新定义动点与图形变换",
        "mother_index": 284,
        "mother_source": "北京中考Q28新定义动点探究专项",
        "sub_index": 4,
        "sub_title": "阿氏圆轨迹推导与线段覆盖单交点临界值讨论",
        "prompt": "【新定义压轴综合探究】\n在平面直角坐标系 $xOy$ 中，已知定点 $M(-3, 0)$，原点 $N(0, 0)$。对于平面内的动点 $P$，满足 $PM = 2PN$。\n(1) 设点 $P$ 的坐标为 $(x, y)$，根据两点间距离公式建立等式，化简证明动点 $P$ 的轨迹是一个圆（阿波罗尼奥斯圆），并求出该圆的圆心坐标与半径；\n(2) 若线段 $AB$ 的两端点分别为 $A(t, 0), B(t+3, 0)$，位于 $x$ 轴上。当动点 $P$ 的轨迹与线段 $AB$ 有且仅有一个公共点时，求参数 $t$ 的取值范围。",
        "content": "【新定义压轴综合探究】\n在平面直角坐标系 $xOy$ 中，已知定点 $M(-3, 0)$，原点 $N(0, 0)$。对于平面内的动点 $P$，满足 $PM = 2PN$。\n(1) 设点 $P$ 的坐标为 $(x, y)$，根据两点间距离公式建立等式，化简证明动点 $P$ 的轨迹是一个圆（阿波罗尼奥斯圆），并求出该圆的圆心坐标与半径；\n(2) 若线段 $AB$ 的两端点分别为 $A(t, 0), B(t+3, 0)$，位于 $x$ 轴上。当动点 $P$ 的轨迹与线段 $AB$ 有且仅有一个公共点时，求参数 $t$ 的取值范围。",
        "answer": "(1) 证明：由 $PM = 2PN \\Rightarrow PM^2 = 4PN^2$。\n代入坐标两点间距离公式：\n$(x+3)^2 + y^2 = 4(x^2 + y^2)$。\n展开得：$x^2 + 6x + 9 + y^2 = 4x^2 + 4y^2$。\n移项整理得：$3x^2 - 6x + 3y^2 = 9$。\n两边同除以 3：$x^2 - 2x + y^2 = 3$。\n配方得：$(x-1)^2 + y^2 = 4$。\n因此，动点 $P$ 的轨迹是以点 $(1, 0)$ 为圆心、半径 $R = 2$ 的圆（阿氏圆）。\n(2) 求圆与 $x$ 轴的交点：令 $y=0$，代入 $(x-1)^2 = 4 \\Rightarrow x-1 = \\pm 2$，解得 $x_1 = -1, x_2 = 3$。\n即该圆与 $x$ 轴的公共点为 $C(-1, 0)$ 和 $D(3, 0)$，两点间距离为 $3 - (-1) = 4$。\n线段 $AB$ 位于 $x$ 轴上，对应闭区间为 $[t, t+3]$，其长度为 $(t+3) - t = 3$。\n因为线段长度 $3 < 4$（两交点间距），所以线段 $AB$ 不可能同时覆盖两个交点。\n因此，线段 $AB$ 与轨迹圆有且仅有一个公共点的充要条件是：区间 $[t, t+3]$ 覆盖点 $-1$ 且不覆盖点 $3$，或者覆盖点 $3$ 且不覆盖点 $-1$。\n① 覆盖点 $-1$：$t \\le -1 \\le t+3 \\Rightarrow -4 \\le t \\le -1$；\n② 覆盖点 $3$：$t \\le 3 \\le t+3 \\Rightarrow 0 \\le t \\le 3$。\n综上所述，参数 $t$ 的取值范围为 $-4 \\le t \\le -1$ 或 $0 \\le t \\le 3$。",
        "explanation": "阿氏圆（定比点轨迹）在新定义压轴题中通常考查解析法转化与边界区间覆盖：第一步通过设坐标 $(x, y)$ 利用两点间距离平方比展开配方，直接求出阿氏圆的圆心与半径；第二步求出曲线与基准轴的交点，将“几何轨迹有且仅有一个公共点”转化为一维闭区间 $[t, t+L]$ 覆盖单点的不等式组求解。",
        "difficulty": "advanced",
        "variation_type": "integrated",
        "type": "short",
        "skills": ["cnm_366", "cnm_367", "cnm_368", "cnm_100"],
        "model_id": "model_hidden_apollonius_circle",
        "discrimination": 0.90,
        "duration_minutes": 12,
        "hints": {
            "H0": "【H0 审题与概念】审题明确：动点到两定点距离之比为常数 2，这是阿波罗尼奥斯圆的定义特征。",
            "H1": "【H1 条件挖掘】设 $P(x, y)$，代入两点距离平方公式 $(x+3)^2 + y^2 = 4(x^2 + y^2)$ 展开去括号。",
            "H2": "【H2 模型联想】化简得 $x^2 - 2x + y^2 = 3$，配方凑成圆的标准方程 $(x-a)^2 + (y-b)^2 = r^2$。",
            "H3": "【H3 关键运算】求出与 $x$ 轴交点为 $-1$ 和 $3$。线段长为 3，无法同时包住两点，分别建立包含单点的不等式。",
            "H4": "【H4 参考答案要点】(1) 轨迹是以 $(1, 0)$ 为圆心、2为半径的圆；(2) $t$ 的范围为 $[-4, -1] \\cup [0, 3]$。"
        },
        "ai_guided_question": "当动点到两定点的距离比为常数 $k \\ne 1$ 时，如何通过设动点坐标 $(x, y)$ 并配方证明其轨迹是一个圆？"
    }
]


def main():
    if not os.path.exists(SLICED_PATH):
        print(f"Error: {SLICED_PATH} does not exist.")
        sys.exit(1)

    with open(SLICED_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    existing_items = data.get("items", [])
    existing_id_map = {item["id"]: idx for idx, item in enumerate(existing_items)}

    added_count = 0
    updated_count = 0

    for new_item in NEW_SLICES:
        nid = new_item["id"]
        if nid in existing_id_map:
            idx = existing_id_map[nid]
            existing_items[idx] = new_item
            updated_count += 1
        else:
            existing_items.append(new_item)
            added_count += 1

    data["items"] = existing_items
    data["total_slices"] = len(existing_items)

    with open(SLICED_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"Injection Complete!")
    print(f"Added: {added_count}, Updated: {updated_count}")
    print(f"Total items in sliced_mother_questions.json: {len(existing_items)}")


if __name__ == "__main__":
    main()
