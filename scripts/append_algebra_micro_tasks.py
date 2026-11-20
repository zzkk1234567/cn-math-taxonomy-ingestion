# -*- coding: utf-8 -*-
"""
append_algebra_micro_tasks.py
扩充代数解法比较与解析式表征互化快速辨析微任务库（10道）
"""

import os
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
SLICED_PATH = os.path.join(DATA_DIR, "sliced_mother_questions.json")

NEW_ITEMS = [
    {
        "id": "sliced_micro_algebra_01",
        "source_file": "中考数学代数解法快速辨析微任务库（限时60秒）",
        "topic_number": "22",
        "topic_name": "一元二次方程解法选择",
        "mother_index": 101,
        "mother_source": "中考代数解法比较微任务库",
        "sub_index": 1,
        "sub_title": "提公因式最优解法辨析",
        "prompt": "【限时 60 秒最优解法辨析】对于方程 $(2x-3)^2 = 5(2x-3)$，请在 1 分钟内指出求解该方程的最优解法，并写出选择该法的核心触发词（注意：严禁两边直接同除以 $2x-3$，不要求解出方程的具体根）。",
        "answer": "最优解法：因式分解法（提公因式法）；核心触发词：方程两边均含整体公因式 $(2x-3)$，移项提公因式。",
        "explanation": "观察方程两边均含有整体公因式 $(2x-3)$，移项整理得 $(2x-3)(2x-3-5)=0$，一步即可降次化为两个一次因式相乘为零。若展开化为一般式再用公式法或配方法，运算步骤繁琐且易在去括号符号上出错；若两边同除以 $2x-3$ 则会造成丢根 ($x=1.5$)。",
        "difficulty": "basic",
        "variation_type": "conceptual",
        "type": "short",
        "skills": ["cnm_225", "cnm_224"],
        "model_id": "model_quadratic_geometric_synthesis",
        "time_limit_sec": 60,
        "hints": {
            "H0": "【H0 审题与概念】审题观察等号左右两侧结构，是否存在整体重复出现的代数块？",
            "H1": "【H1 条件挖掘】两侧都有 $(2x-3)$，严禁直接两边相除以免漏根。",
            "H2": "【H2 模型联想】移项使右侧为 0，提取整体公因式 $(2x-3)$。",
            "H3": "【H3 关键运算】提公因式后瞬间拆解为两个一元一次方程，运算量最小。",
            "H4": "【H4 参考答案要点】选因式分解法（提公因式），触发词：整体含公因式 $(2x-3)$。"
        }
    },
    {
        "id": "sliced_micro_algebra_02",
        "source_file": "中考数学代数解法快速辨析微任务库（限时60秒）",
        "topic_number": "22",
        "topic_name": "一元二次方程解法选择",
        "mother_index": 102,
        "mother_source": "中考代数解法比较微任务库",
        "sub_index": 1,
        "sub_title": "直接开平方法最优解法辨析",
        "prompt": "【限时 60 秒最优解法辨析】对于方程 $3(x-1)^2 - 12 = 0$，请在 1 分钟内选择最优解法并简述触发特征词（不要求解出最终根）。",
        "answer": "最优解法：直接开平方法；核心触发词：完全平方式等于非负常数 / 形如 $(x+m)^2=n (n\\ge 0)$。",
        "explanation": "移项除以 3 得 $(x-1)^2 = 4$，左侧为纯完全平方式，右侧为常数 4，直接两边开平方即可快速求解 $x-1=\\pm 2$，无需展开多项式。",
        "difficulty": "basic",
        "variation_type": "procedural",
        "type": "short",
        "skills": ["cnm_225", "cnm_221"],
        "model_id": "model_quadratic_geometric_synthesis",
        "time_limit_sec": 60,
        "hints": {
            "H0": "【H0 审题与概念】审题：方程中未知数 $x$ 是否仅出现在平方式内部？",
            "H1": "【H1 条件挖掘】观察常数项：移项后右侧为正数，左侧为完全平方。",
            "H2": "【H2 模型联想】形如 $(x+a)^2=k (k>0)$，最直接的降次途径是什么？",
            "H3": "【H3 关键运算】直接开平方，避免展开后二次多项式繁琐计算。",
            "H4": "【H4 参考答案要点】直接开平方法；触发词：平方式等于常数。"
        }
    },
    {
        "id": "sliced_micro_algebra_03",
        "source_file": "中考数学代数解法快速辨析微任务库（限时60秒）",
        "topic_number": "22",
        "topic_name": "一元二次方程解法选择",
        "mother_index": 103,
        "mother_source": "中考代数解法比较微任务库",
        "sub_index": 1,
        "sub_title": "因式分解十字相乘辨析",
        "prompt": "【限时 60 秒最优解法辨析】对于方程 $x^2 - 7x + 12 = 0$，请在 1 分钟内指出耗时最短的解法，写出其因式分解的常数拆分策略与触发词（不要求书写完整解题过程）。",
        "answer": "最优解法：因式分解法（十字相乘法）；核心触发词：常数项 12 拆成 $(-3)\\times(-4)$，和为一次项系数 $-7$。",
        "explanation": "二次项系数为 1，常数项 12 容易心算分解为 $(-3)\\times(-4)$，且 $(-3)+(-4)=-7$ 恰好等于一次项系数，直接得 $(x-3)(x-4)=0$，心算 5 秒即可完成，效率远高于公式法和配方法。",
        "difficulty": "standard",
        "variation_type": "procedural",
        "type": "short",
        "skills": ["cnm_225", "cnm_224"],
        "model_id": "model_quadratic_geometric_synthesis",
        "time_limit_sec": 60,
        "hints": {
            "H0": "【H0 审题与概念】观察系数：二次项系数为 1，一次项为 $-7$，常数项为 12。",
            "H1": "【H1 条件挖掘】心算常数项因数对：$12 = 1\\times 12 = 2\\times 6 = 3\\times 4$。",
            "H2": "【H2 模型联想】匹配符号特征：两负数相乘为正、相加为负，寻找和为 $-7$ 的组合。",
            "H3": "【H3 关键运算】$-3$ 与 $-4$，满足十字相乘定则。",
            "H4": "【H4 参考答案要点】因式分解法（十字相乘法）；触发词：常数分解和为一次项系数。"
        }
    },
    {
        "id": "sliced_micro_algebra_04",
        "source_file": "中考数学代数解法快速辨析微任务库（限时60秒）",
        "topic_number": "22",
        "topic_name": "一元二次方程解法选择",
        "mother_index": 104,
        "mother_source": "中考代数解法比较微任务库",
        "sub_index": 1,
        "sub_title": "偶数一次项配方法优选辨析",
        "prompt": "【限时 60 秒最优解法辨析】对于方程 $x^2 - 6x - 1 = 0$，若常数项不能通过有理数十字相乘拆分，请在 1 分钟内指出最佳有理推导解法，并说明为什么配方法优于求根公式法（给出配方触发词与关键步骤特征）。",
        "answer": "最优解法：配方法；核心触发词：二次项系数为 1 且一次项系数为偶数（$-6$），加半的平方口算出 $(x-3)^2=10$。",
        "explanation": "二次项系数 $a=1$，一次项系数 $b=-6$ 为偶数，两边加上 $(-6/2)^2 = 9$ 极为顺畅且不易出错：$(x-3)^2 = 10$，一步转化为直接开平方。而公式法代入 $b^2-4ac = 36 - 4(1)(-1) = 40$，再开方化简 $2\\sqrt{10}$，涉及分数与根号化简，步骤多于配方法。",
        "difficulty": "standard",
        "variation_type": "conceptual",
        "type": "short",
        "skills": ["cnm_225", "cnm_221"],
        "model_id": "model_quadratic_geometric_synthesis",
        "time_limit_sec": 60,
        "hints": {
            "H0": "【H0 审题与概念】审题：常数项 $-1$ 无法拆出整数和为 $-6$，无法十字相乘。",
            "H1": "【H1 条件挖掘】观察一次项系数：$-6$ 为偶数，其一半的平方容易计算。",
            "H2": "【H2 模型联想】配方结构：$x^2 - 6x + 9 = (x-3)^2$。",
            "H3": "【H3 关键运算】偶数配方口算一步即出，避免公式法开根号约分繁琐。",
            "H4": "【H4 参考答案要点】配方法；触发词：二次项系数为1且一次项系数为偶数。"
        }
    },
    {
        "id": "sliced_micro_algebra_05",
        "source_file": "中考数学代数解法快速辨析微任务库（限时60秒）",
        "topic_number": "22",
        "topic_name": "一元二次方程解法选择",
        "mother_index": 105,
        "mother_source": "中考代数解法比较微任务库",
        "sub_index": 1,
        "sub_title": "公式法避坑通法辨析",
        "prompt": "【限时 60 秒最优解法辨析】对于方程 $2x^2 + 5x - 4 = 0$，请在 1 分钟内判断最优解法，并说明为何不宜选用配方法和十字相乘法（写出触发词与判别式计算）。",
        "answer": "最优解法：公式法（求根公式法）；核心触发词：$a\\ne 1$、一次项系数为奇数（5）、无法整数十字相乘，直用判别式 $\\Delta=57$。",
        "explanation": "二次项系数 $a=2\\ne 1$，若配方两边除以 2 会产生分数 $x^2 + \\frac{5}{2}x - 2 = 0$，配方加 $(\\frac{5}{4})^2 = \\frac{25}{16}$，繁分数运算极易出错；且常数与系数无法整数十字相乘。此时直接计算 $\\Delta = 5^2 - 4(2)(-4) = 25 + 32 = 57 > 0$，套求根公式 $x=\\frac{-5\\pm\\sqrt{57}}{4}$ 是唯一安全且规范的通用路径。",
        "difficulty": "standard",
        "variation_type": "procedural",
        "type": "short",
        "skills": ["cnm_225", "cnm_222"],
        "model_id": "model_quadratic_geometric_synthesis",
        "time_limit_sec": 60,
        "hints": {
            "H0": "【H0 审题与概念】审题：二次项系数为 2，一次项系数为奇数 5。",
            "H1": "【H1 条件挖掘】排除障碍：十字相乘无法凑出 5；配方会出现分母 16。",
            "H2": "【H2 模型联想】当特征法均受阻时，采用什么通法？",
            "H3": "【H3 关键运算】先求判别式 $\\Delta = b^2 - 4ac$ 检验正负。",
            "H4": "【H4 参考答案要点】公式法；触发词：二次项系数非1且一次项为奇数的分数避坑通法。"
        }
    },
    {
        "id": "sliced_micro_algebra_06",
        "source_file": "中考数学代数解法快速辨析微任务库（限时60秒）",
        "topic_number": "22",
        "topic_name": "一元二次方程解法选择",
        "mother_index": 106,
        "mother_source": "中考代数解法比较微任务库",
        "sub_index": 1,
        "sub_title": "平方差公式因式分解辨析",
        "prompt": "【限时 60 秒最优解法辨析】对于方程 $(3x+1)^2 = (x-2)^2$，请在 1 分钟内选择能够完全避免二次展开的最优解法，写出其代数恒等变形触发词（不要求计算具体解）。",
        "answer": "最优解法：因式分解法（平方差公式法）；核心触发词：$A^2 = B^2$ 结构 / 移项得 $A^2 - B^2 = 0$ / 平方差直接裂项 $(A+B)(A-B)=0$。",
        "explanation": "方程呈现 $A^2 = B^2$ 结构，移项得 $(3x+1)^2 - (x-2)^2 = 0$，利用平方差公式直接写成 $[(3x+1)+(x-2)][(3x+1)-(x-2)]=0$，即 $(4x-1)(2x+3)=0$；或直接开方 $3x+1 = \\pm(x-2)$。绝对不要两边平方展开化简，展开需要算完全平方，耗时翻倍且极易在负号上去括号失误。",
        "difficulty": "standard",
        "variation_type": "inverse",
        "type": "short",
        "skills": ["cnm_225", "cnm_224", "cnm_152"],
        "model_id": "model_quadratic_geometric_synthesis",
        "time_limit_sec": 60,
        "hints": {
            "H0": "【H0 审题与概念】审题：等号两边都是完全平方结构 $A^2 = B^2$。",
            "H1": "【H1 条件挖掘】警惕陷阱：坚决不展开两边平方，避免复杂的代数多项式化简。",
            "H2": "【H2 模型联想】逆向联想：移项后 $A^2 - B^2 = 0$，联想平方差公式。",
            "H3": "【H3 关键运算】$(A+B)(A-B)=0$ 一步到位分解为两个一次项。",
            "H4": "【H4 参考答案要点】因式分解法（平方差公式）；触发词：两端平方差结构 $A^2-B^2=0$。"
        }
    },
    {
        "id": "sliced_micro_algebra_07",
        "source_file": "中考数学代数解法快速辨析微任务库（限时60秒）",
        "topic_number": "23",
        "topic_name": "二次函数解析式表征互化",
        "mother_index": 107,
        "mother_source": "中考代数解法比较微任务库",
        "sub_index": 1,
        "sub_title": "已知顶点坐标设顶点式辨析",
        "prompt": "【限时 60 秒解析式表征互化辨析】已知抛物线顶点坐标为 $(2, -3)$，且经过点 $(1, -1)$。请在 1 分钟内判断：求解该二次函数解析式时，首选设哪种表征形式（一般式/顶点式/交点式）？并写出代入参数后的初始设式与核心触发词（无需展开为一般式）。",
        "answer": "首选顶点式；初始设式：$y = a(x-2)^2 - 3$ ($a\\ne 0$)；核心触发词：已知顶点坐标 $(h, k)$，直接锁定顶点式。",
        "explanation": "已知抛物线顶点 $(h, k)=(2, -3)$，顶点式 $y=a(x-h)^2+k$ 仅剩未知数 $a$ 一个待定系数。只需代入一个点 $(1, -1)$ 即可 5 秒解出 $a$。若设一般式 $y=ax^2+bx+c$，需要列三元一次方程组，计算量增加 3 倍以上。",
        "difficulty": "basic",
        "variation_type": "conceptual",
        "type": "short",
        "skills": ["cnm_229", "cnm_232", "cnm_235"],
        "model_id": "model_quadratic_geometric_synthesis",
        "time_limit_sec": 60,
        "hints": {
            "H0": "【H0 审题与概念】审题：题目直接给出了抛物线的哪个特殊几何点？",
            "H1": "【H1 条件挖掘】顶点坐标包含对称轴与极值，能固定几个系数？",
            "H2": "【H2 模型联想】一般式、顶点式、交点式中哪个天然具备顶点参数？",
            "H3": "【H3 关键运算】$y = a(x-2)^2 - 3$，只需代入 $(1,-1)$ 解单个未知数 $a$。",
            "H4": "【H4 参考答案要点】首选顶点式；触发词：已知顶点坐标直接列 $y=a(x-h)^2+k$。"
        }
    },
    {
        "id": "sliced_micro_algebra_08",
        "source_file": "中考数学代数解法快速辨析微任务库（限时60秒）",
        "topic_number": "23",
        "topic_name": "二次函数解析式表征互化",
        "mother_index": 108,
        "mother_source": "中考代数解法比较微任务库",
        "sub_index": 1,
        "sub_title": "已知x轴交点设交点式辨析",
        "prompt": "【限时 60 秒解析式表征互化辨析】已知抛物线与 $x$ 轴交于两点 $A(-1, 0)$，$B(5, 0)$，且过点 $C(0, -5)$。请在 1 分钟内选择求该函数解析式的最优表征形式，写出初始设式，并口算出其对称轴方程（不要求展开为一般式）。",
        "answer": "首选交点式（两根式）；初始设式：$y = a(x+1)(x-5)$ ($a\\ne 0$)；对称轴方程：直线 $x = 2$；核心触发词：已知两点在 $x$ 轴上 / 给出抛物线与 $x$ 轴两交点坐标。",
        "explanation": "当已知抛物线与 $x$ 轴两交点 $(x_1, 0)$ 和 $(x_2, 0)$ 时，交点式 $y=a(x-x_1)(x-x_2)$ 能够直接锁定两根，代入纵截距点 $C$ 即可口算 $a=1$；对称轴为两交点中点横坐标 $x = \\frac{-1+5}{2} = 2$，比用一般式解三元方程快数倍。",
        "difficulty": "basic",
        "variation_type": "procedural",
        "type": "short",
        "skills": ["cnm_232", "cnm_233", "cnm_234"],
        "model_id": "model_quadratic_geometric_synthesis",
        "time_limit_sec": 60,
        "hints": {
            "H0": "【H0 审题与概念】审题：点 $A(-1,0)$ 和 $B(5,0)$ 的纵坐标均为 0，位于哪条坐标轴？",
            "H1": "【H1 条件挖掘】两点关于对称轴对称，对称轴横坐标为两根中点。",
            "H2": "【H2 模型联想】与 $x$ 轴交点即为对应方程的实数根，选择交点式。",
            "H3": "【H3 关键运算】设 $y=a(x+1)(x-5)$，对称轴 $x = (-1+5)/2 = 2$。",
            "H4": "【H4 参考答案要点】交点式；触发词：已知与 $x$ 轴两交点锁定 $y=a(x-x_1)(x-x_2)$。"
        }
    },
    {
        "id": "sliced_micro_algebra_09",
        "source_file": "中考数学代数解法快速辨析微任务库（限时60秒）",
        "topic_number": "23",
        "topic_name": "二次函数解析式表征互化",
        "mother_index": 109,
        "mother_source": "中考代数解法比较微任务库",
        "sub_index": 1,
        "sub_title": "一般式配方转顶点式关键操作辨析",
        "prompt": "【限时 60 秒解析式表征互化辨析】二次函数解析式一般式为 $y = -2x^2 + 8x - 5$。请在 1 分钟内写出利用配方法将其转化为顶点式 $y=a(x-h)^2+k$ 的第一步提取公因数关键操作，并口算出其顶点坐标与抛物线开口方向（不要求画图）。",
        "answer": "第一步关键操作：提取二次项系数 $-2$，得 $-2(x^2 - 4x)$；顶点坐标：$(2, 3)$；开口方向：向下；核心触发词：提二次项系数变 $-2(x-2)^2+3$ / 顶点 $(-\\frac{b}{2a}, \\frac{4ac-b^2}{4a})$ 或配方法互化。",
        "explanation": "$y = -2(x^2 - 4x) - 5 = -2[(x-2)^2 - 4] - 5 = -2(x-2)^2 + 8 - 5 = -2(x-2)^2 + 3$。最容易错的断点是提取负号时一次项没有变号，以及括号外还原常数时漏乘 $-2$。",
        "difficulty": "standard",
        "variation_type": "inverse",
        "type": "short",
        "skills": ["cnm_232", "cnm_233"],
        "model_id": "model_quadratic_geometric_synthesis",
        "time_limit_sec": 60,
        "hints": {
            "H0": "【H0 审题与概念】审题：二次项系数 $a=-2<0$，开口方向瞬间确定。",
            "H1": "【H1 条件挖掘】配方关键：提系数时 $-2(x^2 - 4x)$，务必注意 $+8x$ 变号为 $-4x$。",
            "H2": "【H2 模型联想】括号内完全平方：$x^2 - 4x + 4 = (x-2)^2$。",
            "H3": "【H3 关键运算】移出常数项：内部加 4 相当于整体减 8，外部需补加 8，得 $8-5=3$。",
            "H4": "【H4 参考答案要点】顶点式 $y=-2(x-2)^2+3$，顶点 $(2,3)$，开口向下。"
        }
    },
    {
        "id": "sliced_micro_algebra_10",
        "source_file": "中考数学代数解法快速辨析微任务库（限时60秒）",
        "topic_number": "23",
        "topic_name": "二次函数解析式表征互化",
        "mother_index": 110,
        "mother_source": "中考代数解法比较微任务库",
        "sub_index": 1,
        "sub_title": "对称轴已知情境下顶点式与一般式选法辨析",
        "prompt": "【限时 60 秒解析式表征互化辨析】已知抛物线对称轴为直线 $x = 1$，且经过点 $P(-1, 8)$ 和 $Q(2, 2)$。请在 1 分钟内对比说明：设“顶点式 $y=a(x-1)^2+k$”与设“一般式 $y=ax^2+bx+c$ 联立 $-\\frac{b}{2a}=1$”，哪种设式在代数运算中未知数数量更少、更不易发生符号错误？写出判断结论与最优设式。",
        "answer": "最优设式：顶点式 $y=a(x-1)^2+k$；判断结论：顶点式直接将对称轴转化为固定常数 $h=1$，仅含 $a, k$ 两个待定系数，只需联立两元一次方程组，未知数少且彻底避免了 $-\\frac{b}{2a}$ 分数交叉相乘过程中的符号错漏。",
        "explanation": "对称轴 $x=1$ 直接代入顶点式得 $y=a(x-1)^2+k$。代入点 $P(-1,8)$ 得 $4a+k=8$；代入点 $Q(2,2)$ 得 $a+k=2$。两式直接作差得 $3a=6 \\Rightarrow a=2, k=0$，5 秒算完。若设一般式，三个未知数加上分式对称轴条件，极易卡壳超时。",
        "difficulty": "standard",
        "variation_type": "integrated",
        "type": "short",
        "skills": ["cnm_229", "cnm_232", "cnm_233", "cnm_234"],
        "model_id": "model_quadratic_geometric_synthesis",
        "time_limit_sec": 60,
        "hints": {
            "H0": "【H0 审题与概念】审题：对称轴是抛物线顶点的横坐标，即 $h=1$。",
            "H1": "【H1 条件挖掘】比较未知数自由度：一般式需要 3 个待定系数，顶点式已知 $h$ 后只剩几个？",
            "H2": "【H2 模型联想】建立方程：顶点式代入两点直接得到关于 $a$ 和 $k$ 的二元一次方程组。",
            "H3": "【H3 关键运算】极速口算：$4a+k=8$ 与 $a+k=2$ 作差，口算即得 $a=2, k=0$。",
            "H4": "【H4 参考答案要点】首选顶点式；触发词：已知对称轴直接固定 $h$ 降低未知数维度。"
        }
    }
]


def main():
    if not os.path.exists(SLICED_PATH):
        print(f"Error: {SLICED_PATH} does not exist.")
        return 1

    with open(SLICED_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    existing_ids = {it["id"] for it in data.get("items", [])}
    added_count = 0
    for it in NEW_ITEMS:
        if it["id"] not in existing_ids:
            data["items"].append(it)
            added_count += 1
        else:
            # 更新已有项
            for idx, old_it in enumerate(data["items"]):
                if old_it["id"] == it["id"]:
                    data["items"][idx] = it
                    break

    data["total_sliced"] = len(data["items"])

    with open(SLICED_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"Success: Added/Updated {len(NEW_ITEMS)} items. Total items in sliced_mother_questions.json: {len(data['items'])}")
    return 0


if __name__ == "__main__":
    main()
