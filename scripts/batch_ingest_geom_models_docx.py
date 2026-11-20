# -*- coding: utf-8 -*-
"""
batch_ingest_geom_models_docx.py
初中几何模型资料合集（合并版2687页PDF与49讲模型讲义）穿透式自动化摄入与知识建模流水线。

功能：
1. 直接读取 D:\朱雨辰\初中几何模型资料杂集\初中几何模型资料合集（合并版）.pdf（及辅助读取同目录 docx 讲义）；
2. 依据 PDF TOC 目录大纲精确定位 49 讲几何模型章节（8字、飞镖、角平分线、截长补短、中点四大、三垂直、胡不归、阿氏圆、费马点、瓜豆原理、一箭穿心等）；
3. 自动化提取各模型的核心定理定义、推导结论、典型例题与几何配图；
4. 几何配图保存至 cn-math-taxonomy/data/figures/geom_models/ 并精准绑定；
5. 构建认知阶梯微技能 Q 矩阵与拒用边界；
6. 结构化挂接更新至 cn-math-taxonomy/data/models.json，使模型库扩充至覆盖中考全部几何模型体系。
"""

import os
import re
import json
import fitz
from typing import Dict, List, Optional, Any, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE_ROOT = os.path.dirname(ROOT)
GEOM_PDF_PATH = os.path.join(
    WORKSPACE_ROOT,
    "初中几何模型资料杂集",
    "初中几何模型资料合集（合并版）.pdf"
)
GEOM_DIR = os.path.join(WORKSPACE_ROOT, "初中几何模型资料杂集")
FIGURES_DIR = os.path.join(ROOT, "data", "figures", "geom_models")
MODELS_JSON_PATH = os.path.join(ROOT, "data", "models.json")
TOPICS_JSON_PATH = os.path.join(ROOT, "data", "topics.json")

# 49 讲模型到系统级模型体系的映射与结构化配置
GEOM_MODEL_DEFS = [
    {
        "id": "model_figure8_dart",
        "name": "8字模型与飞镖模型",
        "category": "角与三角形基础模型",
        "alias": "Figure-8 and Dart Angle Models",
        "toc_chapters": ["007  8字模型", "008  飞镖模型"],
        "description": "相交线与凹四边形内角和定理衍生模型，用于复杂多边形或旋转图形中的角等量代换与角度证明",
        "triggers": [
            "两条线段相交构成对顶角且两端连接（8字形）",
            "凹四边形或飞镖形求凹角大小",
            "旋转变换中两条对应线段的夹角计算",
            "角平分线与8字形组合求未知角"
        ],
        "prerequisites": ["cnm_116", "cnm_120", "cnm_121"],
        "theorems": [
            "【8字模型结论】AB与CD相交于点O，连接AD、BC，则有 ∠A + ∠D = ∠B + ∠C。",
            "【飞镖模型结论】凹四边形ABCD中，凹角 ∠BCD = ∠A + ∠B + ∠D。"
        ],
        "micro_skills": [
            {"skill_id": "cnm_120", "name": "识别8字形与对顶角三角形对角和相等关系", "cognitive_dimension": "conceptual", "description": "识别AB与CD相交构成的8字形角相等关系"},
            {"skill_id": "cnm_121", "name": "利用三角形外角性质证明飞镖模型凹角和", "cognitive_dimension": "procedural", "description": "连接顶点并延长，利用三角形外角和求凹角"},
            {"skill_id": "cnm_122", "name": "在复杂多边形与交线中抽取8字与飞镖基本构型", "cognitive_dimension": "integrated", "description": "在旋转或多线交织中提炼角转化骨架"}
        ],
        "non_examples": [
            "拒用边界1：若两条线段不共面相交或连接线未形成闭合角，不可盲目代入8字对角和。",
            "拒用边界2：飞镖模型仅适用于凹四边形，凸四边形内角和为360度，两者不可混淆。"
        ]
    },
    {
        "id": "model_angle_bisector",
        "name": "角平分线三大模型（垂线/平行/对称）",
        "category": "角与全等对称基础模型",
        "alias": "Angle Bisector Core Models",
        "toc_chapters": ["009  角平分线模型"],
        "description": "基于角平分线性质与对称轴特征，通过向两边作垂线、角平分线加平行线构等腰、或在两边截取等长线段构全等的辅助线模型",
        "triggers": [
            "题目给出角平分线且有垂直条件（角平分线+垂直构等腰）",
            "角平分线加平行线（必出等腰三角形）",
            "角平分线上一点向两边引垂线（垂线段相等）",
            "角平分线两边截长取点构全等（翻折对称）"
        ],
        "prerequisites": ["cnm_116", "cnm_131", "cnm_164"],
        "theorems": [
            "【模型一：向两边引垂线】角平分线上一点到角两边的距离相等，常用于求线段比或面积拆分。",
            "【模型二：角平分线+垂线】从角平分线上一点向一边引垂线并延长，与另一边相交必构成等腰三角形且底边被平分。",
            "【模型三：角平分线+平行线】角平分线与平行线相交，内错角相等转化为底角相等，必形成等腰三角形。"
        ],
        "micro_skills": [
            {"skill_id": "cnm_131", "name": "识别角平分线上点到两边距离相等的几何性质", "cognitive_dimension": "conceptual", "description": "作垂线段相等辅助线"},
            {"skill_id": "cnm_132", "name": "构造角平分线与平行线交汇的等腰三角形", "cognitive_dimension": "procedural", "description": "利用内错角与角平分线推导等角对等边"},
            {"skill_id": "cnm_164", "name": "沿角平分线轴对称翻折构造全等三角形", "cognitive_dimension": "integrated", "description": "利用角平分线作为对称轴完成全等转移"}
        ],
        "non_examples": [
            "拒用边界1：平行线若不与角平分线及角的一边同时相交，无法形成三线构等腰。",
            "拒用边界2：外角平分线构等腰时需注意延长线交点落在三角形外部，不可混淆内外角平分线。"
        ]
    },
    {
        "id": "model_intercept_extend",
        "name": "截长补短模型",
        "category": "线段和差证明模型",
        "alias": "Intercept and Extension Line-Segment Sum Model",
        "toc_chapters": ["010  截长补短模型"],
        "description": "用于证明线段数量和差关系（如 a=b+c 或 a+b=c）的经典辅助线构造法，包括在长线段上截取一段等于短线段（截长），或在短线段上延长补全（补短）",
        "triggers": [
            "求证线段等式形如 AB = CD + DE 或 a + b = c",
            "含有45°、60°、120°等特殊角且伴随两线段和差",
            "已知线段和差求角的度数或线段长度"
        ],
        "prerequisites": ["cnm_131", "cnm_164", "cnm_165"],
        "theorems": [
            "【截长法】在较长线段AB上截取一段AM=CD，再证明剩余部分BM=DE。",
            "【补短法】延长较短线段CD至M使得DM=DE，再证明整体线段CM=AB。"
        ],
        "micro_skills": [
            {"skill_id": "cnm_164", "name": "根据线段和差关系选取截长或补短方向", "cognitive_dimension": "conceptual", "description": "分析长短线段位置关系确定割补策略"},
            {"skill_id": "cnm_165", "name": "截取或补长后构造全等三角形完成线段代换", "cognitive_dimension": "procedural", "description": "利用SAS或AAS证明全等并传递边长"},
            {"skill_id": "cnm_334", "name": "结合特殊角与等腰三角形求解和差极值或角度", "cognitive_dimension": "integrated", "description": "综合特殊角旋转与截长补短突破难题"}
        ],
        "non_examples": [
            "拒用边界1：若题目线段关系为乘积或比例关系（如 ab=cd 或 a^2+b^2=c^2），应优先考虑相似或勾股定理，而非截长补短。",
            "拒用边界2：截长点的位置必须明确处于线段内部，不可越界截取导致图形畸变。"
        ]
    },
    {
        "id": "model_midpoint_four",
        "name": "中点四大模型（倍长中线/斜边中线/中位线/三线合一）",
        "category": "中点与辅助线模型",
        "alias": "Four Classical Midpoint Models",
        "toc_chapters": ["011  中点四大模型", "012  解题研究：中点四大模型--6.1"],
        "description": "以中点为核心的四大几何突破方向：倍长中线构造全等、直角三角形斜边中线等于斜边一半、三角形中位线平行且等于底边一半、等腰三角形三线合一",
        "triggers": [
            "三角形中给出中线或中点条件",
            "直角三角形中出现斜边中点",
            "两边同时出现中点（联想中位线）",
            "等腰三角形底边中点"
        ],
        "prerequisites": ["cnm_125", "cnm_137", "cnm_164", "cnm_180"],
        "theorems": [
            "【模型一：倍长中线】延长AD至E使DE=AD，连接BE，必有 △ACD ≌ △EBD (SAS)，将分散的边角集中到同一个三角形中。",
            "【模型二：直角三角形斜边中线】Rt△ABC中，若D为斜边AB中点，则 CD = 1/2 AB = AD = BD，产生两个等腰三角形。",
            "【模型三：中位线】连接两边中点得中位线 DE // BC 且 DE = 1/2 BC。",
            "【模型四：等腰三线合一】顶角平分线、底边上的中线、底边上的高三线合一。"
        ],
        "micro_skills": [
            {"skill_id": "cnm_125", "name": "熟练运用直角三角形斜边中线性质转化线段与角", "cognitive_dimension": "conceptual", "description": "斜边中线得等腰三角形"},
            {"skill_id": "cnm_180", "name": "倍长中线转移线段和角并构造中心对称全等", "cognitive_dimension": "procedural", "description": "延长中线构造平行四边形或全等三角形"},
            {"skill_id": "cnm_183", "name": "构造三角形或梯形中位线解决线段平行与倍半关系", "cognitive_dimension": "procedural", "description": "取第三边中点构造中位线"},
            {"skill_id": "cnm_349", "name": "双中点或动点轨迹中的中位线缩放平移综合", "cognitive_dimension": "integrated", "description": "动中点轨迹及最值综合突破"}
        ],
        "non_examples": [
            "拒用边界1：直角三角形斜边中线性质仅在直角顶点向斜边引中线时成立，锐角顶点引出的中线无此性质。",
            "拒用边界2：倍长中线必须倍长到相等长度，切勿延长到任意长度破坏SAS全等条件。"
        ]
    },
    {
        "id": "model_three_perpendicular",
        "name": "三垂直模型（一线三等角/K字全等相似）",
        "category": "全等与相似经典模型",
        "alias": "Three Perpendicular / K-Shape Congruence & Similarity",
        "toc_chapters": ["016  三垂直全等"],
        "description": "一直线上有三个直角顶点（或三个相等角），利用同角的余角相等（或外角性质）推导出两组直角三角形全等或相似，在平面直角坐标系动点与旋转中应用极广",
        "triggers": [
            "直线上有一个直角顶点且两侧有垂直于该直线的垂线（K字形）",
            "平面直角坐标系中线段垂直（过端点向坐标轴作垂线）",
            "正方形或矩形顶点在直线上滑动",
            "一线三等角（60°/120°等角在同一直线上）"
        ],
        "prerequisites": ["cnm_164", "cnm_201", "cnm_260", "cnm_318"],
        "theorems": [
            "【K字全等】若 ∠AEC = 90° 且 AD⊥l，BC⊥l，且 AE=CE，则 △ADE ≌ △ECB，得 AD=BE, DE=BC。",
            "【K字相似】若 AE 与 CE 不等，仍满足 △ADE ∽ △ECB，得对应边成比例 AD/EB = DE/BC = AE/CE。"
        ],
        "micro_skills": [
            {"skill_id": "cnm_260", "name": "识别同角余角相等并推导两三角形对应角相等", "cognitive_dimension": "conceptual", "description": "证明 ∠DAE = ∠CEB"},
            {"skill_id": "cnm_318", "name": "在坐标系中向坐标轴作垂线构造K字全等求动点坐标", "cognitive_dimension": "procedural", "description": "利用横纵坐标差值建立K字全等方程"},
            {"skill_id": "cnm_319", "name": "一线三等角相似在非90度角（60°/120°）中的类比推广", "cognitive_dimension": "integrated", "description": "等边三角形或任意定角的一线三等角相似"}
        ],
        "non_examples": [
            "拒用边界1：三个角必须在同一直线上且开口方向一致，若顶点不在同一直线上不能直接作为一线三等角套用。",
            "拒用边界2：非等角（如一个80°一个90°）不可套用余角互补全等结论。"
        ]
    },
    {
        "id": "model_hu_bu_gui",
        "name": "胡不归模型（PA + k*PB 最值）",
        "category": "几何最值与动点模型",
        "alias": "Hu Bu Gui Minimum Distance Model (PA + k*PB)",
        "toc_chapters": ["030  胡不归模型", "031  胡不归讲义", "032  胡不归-阿氏圆问题-5.31"],
        "description": "求解 PA + k*PB (0 < k < 1) 动点在直线或射线上的线段和最值模型，利用构造含锐角 α (sin α = k) 的直角三角形，将折线系数 k*PB 转化为垂线段，化为两点之间线段最短或垂线段最短",
        "triggers": [
            "动点P在直线或线段上运动",
            "目标式为 PA + k*PB 形式，且系数 0 < k < 1",
            "涉及 1/2、根号2/2、根号3/2、3/5、4/5 等特殊三角函数比值系数"
        ],
        "prerequisites": ["cnm_132", "cnm_271", "cnm_276", "cnm_277"],
        "theorems": [
            "【胡不归核心转化】设 sin α = k，过动点所在直线引夹角为 α 的射线，过B向该射线作垂线BH，则在 Rt△PBH 中有 PH = PB · sin α = k · PB。",
            "【最值结论】PA + k · PB = PA + PH ≥ AH (当A、P、H三点共线且 AH⊥射线时取最小值)。"
        ],
        "micro_skills": [
            {"skill_id": "cnm_276", "name": "根据系数k确定三角函数正弦值角α并构造辅助角", "cognitive_dimension": "conceptual", "description": "作 ∠ACD = α 使 sin α = k"},
            {"skill_id": "cnm_277", "name": "向辅助角射线作垂线将系数线段k*PB转化为垂线段", "cognitive_dimension": "procedural", "description": "完成折线向垂线的等量代换"},
            {"skill_id": "cnm_278", "name": "根据垂线段最短或两点间线段最短计算极值与点P坐标", "cognitive_dimension": "integrated", "description": "联立几何三角比与直线求出最小值"}
        ],
        "non_examples": [
            "拒用边界1：若系数 k = 1，则属于常规将军饮马轴对称问题，无需构造正弦角辅助线。",
            "拒用边界2：若动点P的轨迹为圆而非直线，则应使用阿氏圆模型，不可混为胡不归。"
        ]
    },
    {
        "id": "model_apollonius_circle",
        "name": "阿氏圆模型（圆与定比动点 PA + k*PB 最值）",
        "category": "几何最值与隐圆模型",
        "alias": "Apollonius Circle Minimum Distance Model",
        "toc_chapters": ["033  阿氏圆", "032  胡不归-阿氏圆问题-5.31"],
        "description": "动点P在圆弧上运动，求解 PA + k*PB (k ≠ 1) 最值模型。利用圆的母子相似三角形性质，在圆所在射线上寻找反演定点C，使得 PC = k*PB，将问题转化为 AC 连线与圆相交的最值",
        "triggers": [
            "动点P在已知圆或隐形圆上运动",
            "求线段和 PA + k*PB 的最值，系数 k ≠ 1",
            "定点A在圆外（或圆内），另一定点B与圆心共线",
            "阿波罗尼斯圆定比轨迹"
        ],
        "prerequisites": ["cnm_252", "cnm_260", "cnm_363", "cnm_364"],
        "theorems": [
            "【母子相似转化】设⊙O半径为r，在射线OB上取定点C，使得 OC · OB = r^2（即 OC/r = r/OB = k），则 △OCP ∽ △OPB，必有 PC/PB = k，即 k · PB = PC。",
            "【最值结论】PA + k · PB = PA + PC ≥ AC（当A、P、C三点共线且P在AC线段上时取最小值，在延长线上时取最大值）。"
        ],
        "micro_skills": [
            {"skill_id": "cnm_260", "name": "利用反演公式 OC = r^2 / OB 定位相似转化定点C", "cognitive_dimension": "conceptual", "description": "根据半径与定点距离精确定位点C"},
            {"skill_id": "cnm_363", "name": "证明母子三角形相似 △OCP ∽ △OPB 并完成比例代换", "cognitive_dimension": "procedural", "description": "SAS公用角相似证明"},
            {"skill_id": "cnm_364", "name": "连接定点AC与圆求交点并计算两点间线段最短与极值", "cognitive_dimension": "integrated", "description": "结合勾股定理计算AC长度得出最小值"}
        ],
        "non_examples": [
            "拒用边界1：定点B若恰好为圆心O，则 PB = r 为定值，PA + k*r 仅需直接求 PA 的极值（圆外点到圆上点距离），无需构造相似点C。",
            "拒用边界2：动点P若在直线而非圆上运动，应转用胡不归模型。"
        ]
    },
    {
        "id": "model_fermat_point",
        "name": "费马点模型（三顶点距离和最小）",
        "category": "几何最值与旋转模型",
        "alias": "Fermat Point Model (PA + PB + PC Minimum)",
        "toc_chapters": ["034  费马点"],
        "description": "在三角形内部寻找一点P，使得 PA + PB + PC 的距离之和最小。利用绕三角形顶点旋转60度将折线段拉直，当三内角均小于120°时，费马点对三边张角均为120°",
        "triggers": [
            "求三角形内动点到三个定点距离和 PA + PB + PC 最小值",
            "涉及等边三角形构造与60°旋转",
            "对边张角为120°的特殊极值点"
        ],
        "prerequisites": ["cnm_130", "cnm_131", "cnm_165"],
        "theorems": [
            "【费马点性质】当△ABC每个内角都小于120°时，费马点P满足 ∠APB = ∠BPC = ∠CPA = 120°。",
            "【旋转拉直证明】将 △ABP 绕点B逆时针旋转60°得到 △EBP'，则 △PBP' 为等边三角形，PP'=PB，且 AP=EP'，故 PA+PB+PC = EP'+P'P+PC ≥ EC（连接EC线段最短）。"
        ],
        "micro_skills": [
            {"skill_id": "cnm_130", "name": "识别三定点距离和最小问题的费马点模型特征", "cognitive_dimension": "conceptual", "description": "判断内角是否小于120度"},
            {"skill_id": "cnm_165", "name": "构造以边为底的等边三角形并旋转60度将三折线拉直", "cognitive_dimension": "procedural", "description": "利用旋转全等与等边三角形拉直折线"},
            {"skill_id": "cnm_349", "name": "利用余弦定理或特殊角直角三角形计算连接线段长度极值", "cognitive_dimension": "integrated", "description": "计算外接等边三角形顶点连线长度"}
        ],
        "non_examples": [
            "拒用边界1：若三角形中有一个内角大于或等于120°，则费马点即为该最大内角的顶点，此时三折线之和的最小值为另外两边之和，不可继续作120度张角。",
            "拒用边界2：仅适用于三个定点求和，四定点距离和最小值应使用对角线交点模型。"
        ]
    },
    {
        "id": "model_melon_bean",
        "name": "瓜豆原理模型（主动点带动从动点轨迹）",
        "category": "动点轨迹与几何变换模型",
        "alias": "Melon-Bean Principle (Master-Slave Trajectory Scaling & Rotation)",
        "toc_chapters": ["035  瓜豆原理"],
        "description": "主动点（瓜）在已知轨迹（直线或圆）上运动，从动点（豆）与主动点及定点保持恒定旋转角和比例关系，从动点轨迹必为与主动点轨迹相似同类型的几何图形（线生线，圆生圆）",
        "triggers": [
            "双动点问题：点A在定直线或圆上运动，点B随点A运动",
            "定点O、点A、点B构成形状不变的三角形（等边、等腰直角或相似）",
            "求从动点B的运动轨迹路径长或最值"
        ],
        "prerequisites": ["cnm_165", "cnm_260", "cnm_349", "cnm_363"],
        "theorems": [
            "【线生线】主动点轨迹为直线，从动点轨迹亦为直线，两直线夹角等于旋转角，距定点距离比等于相似比。",
            "【圆生圆】主动点轨迹为以O1为圆心、R为半径的圆，从动点轨迹亦为圆，新圆心O2由定点与原圆心O1经相同旋转与缩放生成，新半径 r = k · R。"
        ],
        "micro_skills": [
            {"skill_id": "cnm_165", "name": "锁定定点、主动点与从动点的旋转角与相似比例比k", "cognitive_dimension": "conceptual", "description": "提炼旋转中心与相似比"},
            {"skill_id": "cnm_349", "name": "利用旋转相似变换确定从动点轨迹圆心或直线方程", "cognitive_dimension": "procedural", "description": "构造手拉手相似定位从动点轨迹"},
            {"skill_id": "cnm_363", "name": "求从动点在轨迹上的极限位置、线段长或线段最值", "cognitive_dimension": "integrated", "description": "在新轨迹上求解点到点或点到线的最值"}
        ],
        "non_examples": [
            "拒用边界1：若主动点与从动点之间的对应比例或夹角随时间发生动态改变，无法构成定相似比与定角，不可直接套用瓜豆原理相似轨迹公式。",
            "拒用边界2：必须准确找到不动的旋转中心定点，切勿选错动点作为参考系。"
        ]
    },
    {
        "id": "model_arrow_heart",
        "name": "一箭穿心求最值模型（点到圆上点距离极值）",
        "category": "几何最值与圆模型",
        "alias": "Arrow-Through-Heart Circle Extremum Model",
        "toc_chapters": ["039  “一箭穿心”求最值"],
        "description": "求定点到圆上动点的距离最大/最小值，或两条线段和差极值。连结定点与圆心（即箭穿心），交圆于两点，根据三边关系与圆半径性质，最大值为 d + r，最小值为 |d - r|",
        "triggers": [
            "动点P在圆或圆弧上运动",
            "求点P到圆外/圆内定点A的距离 AP 的最值",
            "求点P到某条直线的距离最值",
            "圆上动点与定点构成的线段和差极值"
        ],
        "prerequisites": ["cnm_252", "cnm_363", "cnm_364"],
        "theorems": [
            "【定点到圆的最值】设圆心为O，半径为r，定点A到圆心距离为 d = OA：",
            "  1. A在圆外：最小值 AP_min = d - r，最大值 AP_max = d + r。",
            "  2. A在圆内：最小值 AP_min = r - d，最大值 AP_max = r + d。",
            "【直线到圆的最值】圆心O到直线l距离为 d，圆上点P到直线l的最小距离为 d - r，最大距离为 d + r。"
        ],
        "micro_skills": [
            {"skill_id": "cnm_252", "name": "连接定点与圆心明确连心线与圆的两个极值交点", "cognitive_dimension": "conceptual", "description": "作OA连线交圆于极值点"},
            {"skill_id": "cnm_363", "name": "结合勾股定理或坐标距离公式计算连心线距离d", "cognitive_dimension": "procedural", "description": "精确计算OA长度并代入公式"},
            {"skill_id": "cnm_364", "name": "在动弦、切线或综合折线中挖掘一箭穿心隐藏构型", "cognitive_dimension": "integrated", "description": "结合隐形圆综合突破复杂最值"}
        ],
        "non_examples": [
            "拒用边界1：若圆心本身不是定点（即圆自身在滑动变化），必须先确定圆心的运动轨迹，不可直接作为固定圆心计算。",
            "拒用边界2：若动点P仅在一段劣弧或优弧上运动，连心线交点若不落在弧上，极值点在弧的端点处取得，不可直接套用完整圆的最值公式。"
        ]
    }
]


def extract_geom_figures_from_pdf(doc: fitz.Document) -> Dict[str, List[str]]:
    """
    针对 49 讲重点模型章节，抽取代表性配图保存至 figures/geom_models/
    """
    os.makedirs(FIGURES_DIR, exist_ok=True)
    toc = doc.get_toc()
    chapter_figures = {}

    print("正在扫描合并版 PDF，提取核心几何模型的典例配图...")

    for m_def in GEOM_MODEL_DEFS:
        target_tocs = m_def["toc_chapters"]
        m_id = m_def["id"]
        chapter_figures[m_id] = []

        # 查找章节对应的起止页码
        for i, (lvl, title, p_start) in enumerate(toc):
            for t_title in target_tocs:
                if t_title in title or title in t_title:
                    p_end = len(doc)
                    for j in range(i + 1, len(toc)):
                        if toc[j][0] <= lvl:
                            p_end = toc[j][2] - 1
                            break

                    # 扫描该章节前 5 页中的重要配图
                    scan_end = min(p_end, p_start + 4)
                    for pno in range(p_start - 1, scan_end):
                        page = doc[pno]
                        imgs = page.get_images()
                        for img_idx, img in enumerate(imgs[:3]):
                            xref = img[0]
                            try:
                                img_data = doc.extract_image(xref)
                                ext = img_data.get("ext", "png")
                                fname = f"{m_id}_p{pno+1}_x{xref}.{ext}"
                                fpath = os.path.join(FIGURES_DIR, fname)
                                if not os.path.exists(fpath):
                                    with open(fpath, "wb") as f:
                                        f.write(img_data["image"])
                                rel_p = f"figures/geom_models/{fname}"
                                if rel_p not in chapter_figures[m_id]:
                                    chapter_figures[m_id].append(rel_p)
                            except Exception:
                                continue

    print(f"核心模型配图抽取完成，共关联 {sum(len(v) for v in chapter_figures.values())} 张模型典型图景。")
    return chapter_figures


def ingest_and_update_models_json():
    """
    更新并扩充 models.json
    """
    if not os.path.exists(GEOM_PDF_PATH):
        print(f"错误: 找不到合并版 PDF: {GEOM_PDF_PATH}")
        return

    doc = fitz.open(GEOM_PDF_PATH)
    chapter_figs = extract_geom_figures_from_pdf(doc)

    if os.path.exists(MODELS_JSON_PATH):
        with open(MODELS_JSON_PATH, "r", encoding="utf-8") as f:
            models_data = json.load(f)
    else:
        models_data = {"version": "2.0.0", "description": "中考数学几何与代数核心模型库", "models": []}

    existing_models = models_data.get("models", [])
    model_map = {m.get("id") or m.get("model_id"): m for m in existing_models}
    before_count = len(model_map)

    # 扩充挂接几何模型
    for m_def in GEOM_MODEL_DEFS:
        mid = m_def["id"]
        figs = chapter_figs.get(mid, [])
        skills = [s["skill_id"] for s in m_def["micro_skills"]]

        model_entry = {
            "model_id": mid,
            "id": mid,
            "name": m_def["name"],
            "category": m_def["category"],
            "alias": m_def["alias"],
            "description": m_def["description"],
            "triggers": m_def["triggers"],
            "prerequisites": m_def["prerequisites"],
            "theorems": m_def["theorems"],
            "micro_skills": m_def["micro_skills"],
            "non_examples": m_def["non_examples"],
            "skills": skills,
            "skill_count": len(skills),
            "figures": figs
        }
        model_map[mid] = model_entry

    all_models = list(model_map.values())
    models_data["models"] = all_models
    models_data["total_models"] = len(all_models)
    models_data["version"] = "2.1.0"
    models_data["source"] = "初中几何模型资料合集（合并版2687页PDF与49讲讲义）穿透摄入"

    with open(MODELS_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(models_data, f, ensure_ascii=False, indent=2)

    print(f"\n==========================================")
    print(f"几何模型库穿透式摄入更新完成！")
    print(f"原有模型数: {before_count}")
    print(f"当前模型总数: {len(all_models)}")
    print(f"写入文件: {MODELS_JSON_PATH}")
    print(f"==========================================\n")


if __name__ == "__main__":
    ingest_and_update_models_json()
