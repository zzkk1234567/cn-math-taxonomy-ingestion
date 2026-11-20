# -*- coding: utf-8 -*-
"""
inject_v4_rotation_taxonomy.py
向 cn-math-taxonomy 注入初中几何旋转模型体系：
- 6 大模型
- 38 项细粒度微技能 (cnm_332 ~ cnm_369)
- dependencies.json 先修依赖关系（软/硬边）
- questions.json 题库（每个微技能 3 道自适应题，含 basic/standard，匹配 _q1 规范）
- models.json 独立模型维度标签与映射表
"""

import json
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
TOPICS_PATH = os.path.join(DATA_DIR, "topics.json")
DEPS_PATH = os.path.join(DATA_DIR, "dependencies.json")
QUESTIONS_PATH = os.path.join(DATA_DIR, "questions.json")
MODELS_PATH = os.path.join(DATA_DIR, "models.json")

# 6 大模型定义
MODELS_CONFIG = [
    {
        "id": "model_hand_in_hand",
        "name": "手拉手模型",
        "alias": "Hand-in-Hand Rotation Model",
        "description": "共顶点的等腰三角形或等边三角形旋转产生的全等与垂直相似模型",
        "skills_range": (332, 338),
    },
    {
        "id": "model_half_angle",
        "name": "半角模型",
        "alias": "Half-Angle Rotation Model",
        "description": "正方形或等腰直角三角形中含半角特征的旋转全等与线段和差截长补短模型",
        "skills_range": (339, 344),
    },
    {
        "id": "model_three_equal_angles",
        "name": "一线三等角模型",
        "alias": "Three Equal Angles on a Line / K-Type Model",
        "description": "直线上三个顶点角相等的全等或相似三角形（K字型）模型",
        "skills_range": (345, 350),
    },
    {
        "id": "model_opposite_supplementary",
        "name": "对角互补模型",
        "alias": "Opposite Angles Supplementary Model",
        "description": "对角互补且邻边相等的四边形旋转全等、角平分线与共圆性质模型",
        "skills_range": (351, 356),
    },
    {
        "id": "model_midpoint_rotation",
        "name": "中点旋转模型",
        "alias": "Midpoint 180° Rotation / Doubled Median Model",
        "description": "线段中点、倍长中线与180度中心对称构造平行四边形及线段转化模型",
        "skills_range": (357, 362),
    },
    {
        "id": "model_hidden_apollonius_circle",
        "name": "隐形圆/阿氏圆模型",
        "alias": "Hidden Circle & Apollonius Circle Model",
        "description": "定点定长、定弦定角与阿波罗尼奥斯圆轨迹在几何最值中的综合应用模型",
        "skills_range": (363, 369),
    },
]

# 38 项微技能详细定义
MICRO_SKILLS = [
    # --- 模型 1: 手拉手模型 (332 - 338) ---
    {
        "id": "cnm_332",
        "name": "识别共顶点等腰或等边三角形旋转特征",
        "model": "手拉手模型",
        "type": "conceptual",
        "description": "在复合几何图形中迅速观察出具有公共顶点的两个等腰三角形或等边三角形的旋转构型",
        "mastery_criteria": ["能在复杂背景中圈定共顶点的两组等长边", "能识别两三角形顶角大小与旋转角关系"],
        "diagnostic_question": {
            "question": "已知△ABC与△ADE均为等边三角形，点A为公共顶点，则△ABD绕点A旋转多少度可与△ACE重合？",
            "answer": "60°"
        },
        "prereqs": [("cnm_244", "hard", "旋转基本概念"), ("cnm_130", "soft", "全等几何模型基础")]
    },
    {
        "id": "cnm_333",
        "name": "识别共顶点等腰直角三角形产生全等",
        "model": "手拉手模型",
        "type": "reasoning",
        "description": "基于共顶点的等腰直角三角形，通过旋转变换证明SAS全等对应关系",
        "mastery_criteria": ["利用公共角加减等角证明夹角相等", "正确应用SAS判定对应两三角形全等"],
        "diagnostic_question": {
            "question": "Rt△ABC和Rt△ADE中，∠CAB=∠EAD=90°，AC=AB，AE=AD，若连接CD和BE，则线段CD与BE的数量关系是？",
            "answer": "CD=BE"
        },
        "prereqs": [("cnm_332", "hard", "共顶点等腰三角形识别"), ("cnm_123", "hard", "全等判定SAS")]
    },
    {
        "id": "cnm_334",
        "name": "手拉手全等三角形判定与对应元素分析",
        "model": "手拉手模型",
        "type": "reasoning",
        "description": "规范写出手拉手全等的严格几何推导，并提取对应边与对应角的全等结论",
        "mastery_criteria": ["完整规范书写手拉手SAS全等推导步骤", "准确写出对应线段相等与对应角相等结论"],
        "diagnostic_question": {
            "question": "在△ABD与△ACE全等的手拉手模型中，对应边BD与CE对应点排列一致，若∠ADB=30°，则∠AEC的度数为？",
            "answer": "30°"
        },
        "prereqs": [("cnm_333", "hard", "共顶点等腰直角三角形全等"), ("cnm_126", "soft", "规范几何证明书写")]
    },
    {
        "id": "cnm_335",
        "name": "手拉手模型中对应线段夹角与旋转角关系",
        "model": "手拉手模型",
        "type": "reasoning",
        "description": "通过八字形对顶角与全等三角形对应角相等，推导两对应线段所成夹角等于旋转角",
        "mastery_criteria": ["掌握利用对顶八字角转移角度的方法", "推导对应线段交角等于图形旋转顶角的定理"],
        "diagnostic_question": {
            "question": "两共顶点的等边三角形△ABC与△ADE绕点A旋转，连接BD与CE交于点P，则两线段所成锐角∠BPC度数为？",
            "answer": "60°"
        },
        "prereqs": [("cnm_334", "hard", "手拉手对应角分析"), ("cnm_121", "soft", "全等三角形性质")]
    },
    {
        "id": "cnm_336",
        "name": "手拉手对应线段交点垂直性质判定",
        "model": "手拉手模型",
        "type": "application",
        "description": "在等腰直角三角形手拉手模型中，应用旋转角为90°推导对应连线互相垂直的几何性质",
        "mastery_criteria": ["推导对应线段夹角为90°", "证明两对应线段交线互相垂直"],
        "diagnostic_question": {
            "question": "在共顶点A的Rt△ABC和Rt△ADE中顶角为90°，连线CD与BE交于点O，则CD与BE的位置关系是？",
            "answer": "互相垂直"
        },
        "prereqs": [("cnm_335", "hard", "对应线段夹角与旋转角关系")]
    },
    {
        "id": "cnm_337",
        "name": "手拉手旋转相似判定与线段比",
        "model": "手拉手模型",
        "type": "reasoning",
        "description": "当共顶点两三角形为不同底边比例的相似等腰三角形时，应用两边成比例且夹角相等判定旋转相似",
        "mastery_criteria": ["识别共顶点旋转相似比", "建立对应连线长度比例与旋转角相等关系"],
        "diagnostic_question": {
            "question": "顶角均为α的两等腰三角形顶角顶点重合，腰长比为1:2，若一组对应线段长为3，则另一组对应线段长为？",
            "answer": "6"
        },
        "prereqs": [("cnm_334", "hard", "手拉手全等分析"), ("cnm_247", "soft", "旋转变换证明应用")]
    },
    {
        "id": "cnm_338",
        "name": "动态手拉手模型中的轨迹与最值探究",
        "model": "手拉手模型",
        "type": "application",
        "description": "当手拉手一端固定另一端绕旋转点做圆周转动时，利用全等转化动点轨迹求解线段最值",
        "mastery_criteria": ["确定动点轨迹为定圆", "利用三点共线转化为两点间距离求解最值"],
        "diagnostic_question": {
            "question": "定长线段AB绕点A旋转，以AB为边向外作等边△ABC，点B轨迹为圆，则点C的运动轨迹为？",
            "answer": "以A为圆心的圆"
        },
        "prereqs": [("cnm_335", "hard", "线段夹角性质"), ("cnm_337", "soft", "手拉手旋转相似")]
    },

    # --- 模型 2: 半角模型 (339 - 344) ---
    {
        "id": "cnm_339",
        "name": "识别正方形或等腰直角三角形中半角特征",
        "model": "半角模型",
        "type": "conceptual",
        "description": "识别顶角为90°（或120°、60°）的背景图形中内部所含的一半度数角（如45°或30°）构型",
        "mastery_criteria": ["快速发现顶角为90°且内部含45°半角", "识别邻边相等的旋转旋转中心"],
        "diagnostic_question": {
            "question": "在正方形ABCD中，点E、F分别在BC、CD上，若∠EAF=45°，该角相对于正方形顶角∠BAD的关系是？",
            "answer": "半角关系（45°为90°的一半）"
        },
        "prereqs": [("cnm_244", "hard", "旋转概念"), ("cnm_191", "soft", "正方形性质")]
    },
    {
        "id": "cnm_340",
        "name": "构造旋转全等辅助线解决半角问题",
        "model": "半角模型",
        "type": "procedural",
        "description": "掌握将半角外侧的一个直角三角形绕公共顶点旋转90°与另一侧拼合的核心作图方法",
        "mastery_criteria": ["准确描述旋转90°拼合直角三角形辅助线作法", "证明两直角拼成一条平线段"],
        "diagnostic_question": {
            "question": "解决正方形中含45°半角问题时，常将△ADF绕点A顺时针旋转90°得到△ABG，其关键依据是哪组邻边相等？",
            "answer": "AD=AB"
        },
        "prereqs": [("cnm_339", "hard", "半角特征识别"), ("cnm_246", "hard", "旋转作图")]
    },
    {
        "id": "cnm_341",
        "name": "半角模型中夹边三角形全等证明",
        "model": "半角模型",
        "type": "reasoning",
        "description": "在完成辅助线旋转拼合后，利用公共边与半角相等（SAS）证明新拼成的大三角形全等",
        "mastery_criteria": ["推导旋转后拼合角等于半角45°", "利用SAS证明△AEF与△AEG全等"],
        "diagnostic_question": {
            "question": "在正方形半角旋转拼合辅助线中，若△ADF旋转后为△ABG，要证△AEF≌△AEG，所需公共边是？",
            "answer": "AE"
        },
        "prereqs": [("cnm_340", "hard", "半角旋转辅助线"), ("cnm_123", "hard", "SAS全等判定")]
    },
    {
        "id": "cnm_342",
        "name": "半角模型线段和差与截长补短推导",
        "model": "半角模型",
        "type": "reasoning",
        "description": "由全等对应边相等推导核心线段和差数量关系：EF=BE+DF（或类似截长补短结论）",
        "mastery_criteria": ["利用全等对应边转化线段长度", "完整证明EF=BE+DF"],
        "diagnostic_question": {
            "question": "正方形ABCD中∠EAF=45°，E、F在BC、CD上，由半角全等推得EF与BE、DF的数量关系是？",
            "answer": "EF=BE+DF"
        },
        "prereqs": [("cnm_341", "hard", "半角夹边全等证明")]
    },
    {
        "id": "cnm_343",
        "name": "半角模型中内切圆与三角形周长定值性质",
        "model": "半角模型",
        "type": "application",
        "description": "应用EF=BE+DF证明△CEF的周长等于正方形边长的2倍（周长为定值），推导内切圆性质",
        "mastery_criteria": ["计算△CEF周长与正方形边长关系", "推导顶点到截线的距离与内切圆切线性质"],
        "diagnostic_question": {
            "question": "正方形边长为4，点E、F分别在BC、CD上且∠EAF=45°，则△CEF的周长为？",
            "answer": "8"
        },
        "prereqs": [("cnm_342", "hard", "半角线段和差推导")]
    },
    {
        "id": "cnm_344",
        "name": "坐标系中半角模型结合勾股方程求解",
        "model": "半角模型",
        "type": "application",
        "description": "在直角坐标系或已知边长网格中，设未知数并结合Rt△CEF勾股定理建立方程求解线段长度",
        "mastery_criteria": ["在Rt△CEF中列出勾股定理方程", "正确解出未知线段长度或点坐标"],
        "diagnostic_question": {
            "question": "正方形边长为4，BE=1，∠EAF=45°，设DF=x，在Rt△CEF中列勾股方程(1+x)²=(4-1)²+(4-x)²，解得x=？",
            "answer": "2.4"
        },
        "prereqs": [("cnm_342", "hard", "半角线段和差推导"), ("cnm_175", "hard", "勾股定理应用")]
    },

    # --- 模型 3: 一线三等角模型 (345 - 350) ---
    {
        "id": "cnm_345",
        "name": "识别直线上共线三等角结构",
        "model": "一线三等角模型",
        "type": "conceptual",
        "description": "识别一条直线上排列的三个相等角（如三个直角形成的K字型，或三个60°/钝角），定位中间顶点",
        "mastery_criteria": ["找出同一直线上的三个顶点角", "确认三个角具有相等的度数特征"],
        "diagnostic_question": {
            "question": "直线l上有A、B、C三点，以B为顶点向同侧作∠1，两旁分别有∠2和∠3，当∠1=∠2=∠3时称为什么几何模型？",
            "answer": "一线三等角模型（或K字型模型）"
        },
        "prereqs": [("cnm_244", "hard", "几何变换基础"), ("cnm_120", "soft", "全等图形概念")]
    },
    {
        "id": "cnm_346",
        "name": "利用平角与内角和转化同角的余角相等",
        "model": "一线三等角模型",
        "type": "reasoning",
        "description": "利用平角180°减去中间等角，结合三角形内角和定理证明两侧直角三角形对应锐角相等",
        "mastery_criteria": ["利用平角180度建立两侧角度和关系", "应用同角或等角的余角相等得到对应角相等"],
        "diagnostic_question": {
            "question": "若点D在直线BC上，∠ADB=90°，∠CDE=90°，且点B、D、C共线，则∠1+∠2=90°可推得∠1与哪个角相等？",
            "answer": "∠DEC（或同角的余角）"
        },
        "prereqs": [("cnm_345", "hard", "三等角结构识别"), ("cnm_024", "soft", "余角与补角性质")]
    },
    {
        "id": "cnm_347",
        "name": "一线三等角全等三角形判定(AAS/ASA)",
        "model": "一线三等角模型",
        "type": "reasoning",
        "description": "当斜边或一组对应边相等时，利用一线三等角推导出的角相等由AAS或ASA判定两三角形全等",
        "mastery_criteria": ["结合已知等边条件选用AAS/ASA判定全等", "得出对应直角边分别相等的线段结论"],
        "diagnostic_question": {
            "question": "在直角K字型一线三等角中，若AB⊥l于B，CD⊥l于D，AC两端在l上投影且斜边AP=CP，两三角形全等的判定是？",
            "answer": "AAS（或ASA）"
        },
        "prereqs": [("cnm_346", "hard", "角转化与余角相等"), ("cnm_124", "hard", "AAS/ASA全等判定")]
    },
    {
        "id": "cnm_348",
        "name": "一线三等角相似三角形判定与线段比例",
        "model": "一线三等角模型",
        "type": "reasoning",
        "description": "当斜边不相等时，利用两组对应角相等判定两三角形相似，建立对应线段比例关系",
        "mastery_criteria": ["由两角对应相等判定△ABD∽△DCE", "列出对应边成比例等式AB/DC=BD/CE"],
        "diagnostic_question": {
            "question": "在直线l上一线三等角结构中，△ABD∽△DCE，若AB=2，BD=3，DC=4，则CE等于多少？",
            "answer": "6"
        },
        "prereqs": [("cnm_346", "hard", "角转化与余角相等"), ("cnm_247", "soft", "几何综合应用")]
    },
    {
        "id": "cnm_349",
        "name": "构造垂线形成一线三直角辅助线",
        "model": "一线三等角模型",
        "type": "procedural",
        "description": "题目中出现直角或45°线段时，向坐标轴或底边作垂线主动构造一线三直角K字型辅助线",
        "mastery_criteria": ["针对倾斜线段或直角作两端点向直线的垂线", "形成标准的K字全等或相似几何构型"],
        "diagnostic_question": {
            "question": "在平面直角坐标系中已知线段AB⊥BC且AB=BC，欲求点C坐标，通常从A、C向x轴作什么辅助线？",
            "answer": "作垂线构造一线三直角"
        },
        "prereqs": [("cnm_347", "hard", "一线三直角全等判定")]
    },
    {
        "id": "cnm_350",
        "name": "动点在线段上滑动的一线三等角函数建模",
        "model": "一线三等角模型",
        "type": "application",
        "description": "分析中间顶点在定直线上移动时，利用相似比例建立关于自变量x与因变量y的二次函数关系式",
        "mastery_criteria": ["根据动点位置表示分段线段长", "代入相似比例式化简得到二次函数表达式"],
        "diagnostic_question": {
            "question": "长为6的线段BC上动点P以x表示BP，两端作高AB=2，CD=3，由△ABP∽△PCD建立关于x的比例式为？",
            "answer": "2/(6-x)=x/3"
        },
        "prereqs": [("cnm_348", "hard", "一线三等角相似比例")]
    },

    # --- 模型 4: 对角互补模型 (351 - 356) ---
    {
        "id": "cnm_351",
        "name": "识别四边形对角互补且含邻边相等特征",
        "model": "对角互补模型",
        "type": "conceptual",
        "description": "识别四边形一组对角和为180°（常见如∠B+∠D=180°或90°+90°）且旋转中心两侧邻边相等的图形特征",
        "mastery_criteria": ["确认四边形对角互补条件", "找到以相等邻边为臂的旋转中心"],
        "diagnostic_question": {
            "question": "四边形ABCD中，∠B+∠D=180°，AB=AD，此时点A可以作为什么几何变换的旋转中心？",
            "answer": "旋转变换的中心"
        },
        "prereqs": [("cnm_244", "hard", "旋转基础"), ("cnm_182", "soft", "四边形性质")]
    },
    {
        "id": "cnm_352",
        "name": "构造旋转全等辅助线补全等边或全等形",
        "model": "对角互补模型",
        "type": "procedural",
        "description": "将对角互补四边形的一侧三角形绕公共顶点旋转使其相等邻边重合，利用补角互补拼成一条直线",
        "mastery_criteria": ["顺时针或逆时针旋转△ABC使AB与AD重合", "利用∠B+∠D=180度证明底边三点共线"],
        "diagnostic_question": {
            "question": "四边形ABCD中AB=AD且∠B+∠ADC=180°，将△ABC绕点A旋转至△ADE使AB与AD重合，点C、D、E三点的位置关系是？",
            "answer": "三点共线（在同一直线上）"
        },
        "prereqs": [("cnm_351", "hard", "对角互补特征识别"), ("cnm_246", "hard", "旋转作图")]
    },
    {
        "id": "cnm_353",
        "name": "对角互补模型角平分线与轴对称性质推导",
        "model": "对角互补模型",
        "type": "reasoning",
        "description": "在对角互补四边形中，当对角顶点连线平分顶角时推导对称轴与全等线段的性质",
        "mastery_criteria": ["推导旋转后拼成的大等腰三角形性质", "证明对角线是四边形的角平分线或对称轴"],
        "diagnostic_question": {
            "question": "在AB=AD且∠B+∠D=180°的四边形ABCD中，若AC平分∠BAD，则BC与CD的数量关系是？",
            "answer": "BC=CD"
        },
        "prereqs": [("cnm_352", "hard", "对角互补旋转辅助线")]
    },
    {
        "id": "cnm_354",
        "name": "对角互补模型中线段数量关系证明",
        "model": "对角互补模型",
        "type": "reasoning",
        "description": "利用旋转拼合后形成的新三角形全等或等腰三角形底边关系，证明线段和差或倍数关系",
        "mastery_criteria": ["由旋转全等转化边长", "证明四边形对角线与边长的线性组合等式"],
        "diagnostic_question": {
            "question": "在∠BAD=120°，∠C=60°，AB=AD的对角互补四边形中，旋转拼合后所得△ACE的形状是？",
            "answer": "等边三角形"
        },
        "prereqs": [("cnm_353", "hard", "对角互补性质推导"), ("cnm_132", "soft", "等腰等边三角形判定")]
    },
    {
        "id": "cnm_355",
        "name": "对角互补四边形四点共圆判定与圆周角转换",
        "model": "对角互补模型",
        "type": "reasoning",
        "description": "应用对角互补四边形必有外接圆（四点共圆），利用同弧所对圆周角相等快速转移角",
        "mastery_criteria": ["判定A、B、C、D四点共圆", "利用同圆同弧所对圆周角相等推导未知角度"],
        "diagnostic_question": {
            "question": "四边形ABCD中∠B+∠D=180°，根据几何定理，该四边形的四个顶点满足什么几何位置特性？",
            "answer": "四点共圆（有外接圆）"
        },
        "prereqs": [("cnm_351", "hard", "对角互补特征识别"), ("cnm_327", "soft", "隐圆概念")]
    },
    {
        "id": "cnm_356",
        "name": "对角互补模型在面积定值与最值中的应用",
        "model": "对角互补模型",
        "type": "application",
        "description": "通过旋转拼合将四边形面积转化为等底等高的规则三角形面积，求解面积定值与极值",
        "mastery_criteria": ["将四边形面积割补转化为单个三角形面积", "利用三角函数或高最大值求解面积最值"],
        "diagnostic_question": {
            "question": "四边形ABCD中AB=AD=2，∠A=90°，∠C=90°，将△ABC旋转拼合后得到的图形总面积为？",
            "answer": "2（或底乘高的一半等于定值）"
        },
        "prereqs": [("cnm_352", "hard", "旋转拼合辅助线"), ("cnm_354", "soft", "线段数量关系证明")]
    },

    # --- 模型 5: 中点旋转模型 (357 - 362) ---
    {
        "id": "cnm_357",
        "name": "识别线段中点与180度中心对称特征",
        "model": "中点旋转模型",
        "type": "conceptual",
        "description": "在三角形或四边形几何题中识别中点条件，联想以中点为中心的180°旋转或中心对称变换",
        "mastery_criteria": ["敏锐捕捉题目中“中点”或“中线”信息", "联想180度中心对称辅助线构想"],
        "diagnostic_question": {
            "question": "在几何题中遇到三角形中线AD时，若绕中点D旋转180°，可利用的变换本质是？",
            "answer": "中心对称变换（或旋转180°）"
        },
        "prereqs": [("cnm_244", "hard", "旋转概念"), ("cnm_245", "hard", "中心对称性质")]
    },
    {
        "id": "cnm_358",
        "name": "构造倍长中线辅助线产生全等三角形",
        "model": "中点旋转模型",
        "type": "procedural",
        "description": "延长三角形中线AD至点E使DE=AD，连接BE，利用SAS判定△ADC≌△EDB构造全等三角形",
        "mastery_criteria": ["规范写出倍长中线辅助线作法：延长AD至E使DE=AD", "由SAS证明△ADC≌△EDB并得出对应边角相等"],
        "diagnostic_question": {
            "question": "已知AD是△ABC的中线，延长AD至E使DE=AD，连接BE，能直接由SAS判定全等的一对三角形是？",
            "answer": "△ADC≌△EDB"
        },
        "prereqs": [("cnm_357", "hard", "中点旋转识别"), ("cnm_123", "hard", "SAS全等判定")]
    },
    {
        "id": "cnm_359",
        "name": "构造中位线辅助线转化平行与比例",
        "model": "中点旋转模型",
        "type": "procedural",
        "description": "出现多个中点时，连接两中点构造三角形中位线，利用中位线平行且等于第三边一半的性质转移线段",
        "mastery_criteria": ["准确作三角形中位线", "应用平行与1:2比例关系转化线段和角"],
        "diagnostic_question": {
            "question": "△ABC中D、E分别是AB、AC的中点，BC=8，则中位线DE的长及与BC的位置关系是？",
            "answer": "DE=4且DE∥BC"
        },
        "prereqs": [("cnm_357", "hard", "中点特征识别"), ("cnm_183", "hard", "中位线性质")]
    },
    {
        "id": "cnm_360",
        "name": "中点旋转构造中心对称平行四边形",
        "model": "中点旋转模型",
        "type": "reasoning",
        "description": "通过对角线互相平分判定由倍长中线所生成的四边形为平行四边形，快速获取对边平行且相等结论",
        "mastery_criteria": ["利用对角线互相平分证明四边形是平行四边形", "应用平行四边形对边平行且相等推导未知量"],
        "diagnostic_question": {
            "question": "倍长中线AD至E使DE=AD，已知D是BC中点，则四边形ABEC根据哪条判定定理必然是平行四边形？",
            "answer": "对角线互相平分的四边形是平行四边形"
        },
        "prereqs": [("cnm_358", "hard", "倍长中线全等构造"), ("cnm_182", "hard", "平行四边形判定")]
    },
    {
        "id": "cnm_361",
        "name": "垂直平分线与中点旋转结合的线段转化",
        "model": "中点旋转模型",
        "type": "application",
        "description": "当线段中点处同时存在垂线（垂直平分线）时，结合等腰三角形轴对称与中点旋转综合转化线段",
        "mastery_criteria": ["结合垂直平分线上点到两端点距离相等", "将折线段转化为同一直线上的两点间距离"],
        "diagnostic_question": {
            "question": "直线MN垂直平分线段AB于点O，点P在MN上，根据垂直平分线性质PA与PB满足什么数量关系？",
            "answer": "PA=PB"
        },
        "prereqs": [("cnm_358", "hard", "倍长中线构造"), ("cnm_134", "soft", "垂直平分线性质")]
    },
    {
        "id": "cnm_362",
        "name": "中点旋转模型在三边取值范围与最值中的应用",
        "model": "中点旋转模型",
        "type": "application",
        "description": "倍长中线后将分散的AB、AC与2AD集中在同一个△ABE中，利用三角形两边之和大于第三边求解中线取值范围",
        "mastery_criteria": ["在△ABE中列出两边之差与两边之和不等式", "推导中线AD的取值范围为 (b-c)/2 < AD < (b+c)/2"],
        "diagnostic_question": {
            "question": "△ABC中AB=5，AC=3，AD是BC边上的中线，则中线AD的取值范围是？",
            "answer": "1 < AD < 4"
        },
        "prereqs": [("cnm_358", "hard", "倍长中线构造"), ("cnm_120", "soft", "三角形三边关系")]
    },

    # --- 模型 6: 隐形圆/阿氏圆模型 (363 - 369) ---
    {
        "id": "cnm_363",
        "name": "识别定点定长产生隐形圆轨迹特征",
        "model": "隐形圆/阿氏圆模型",
        "type": "conceptual",
        "description": "动点到某定点的距离恒等于定值时，识别该动点的运动轨迹是以该定点为圆心、定长为半径的隐形圆",
        "mastery_criteria": ["从题目中提炼出OA=r（定长）条件", "明确动点A在以O为圆心、r为半径的圆上运动"],
        "diagnostic_question": {
            "question": "平面直角坐标系中，点A是动点，点O为原点，若始终保持OA=3，则点A的运动轨迹是什么图形？",
            "answer": "以点O为圆心，3为半径的圆"
        },
        "prereqs": [("cnm_244", "hard", "旋转与圆基础"), ("cnm_327", "soft", "隐圆基础概念")]
    },
    {
        "id": "cnm_364",
        "name": "识别定弦定角隐形圆",
        "model": "隐形圆/阿氏圆模型",
        "type": "reasoning",
        "description": "线段两端点固定且所对张角恒定（特别是90°直角对直径），识别动点在经过两端点的定圆弧上运动",
        "mastery_criteria": ["识别直角对直径特征确定圆心为线段中点", "根据圆周角定角确定外接圆半径与圆心位置"],
        "diagnostic_question": {
            "question": "线段AB长为4，动点P满足∠APB=90°，则动点P的运动轨迹是什么？",
            "answer": "以AB中点为圆心，2为半径的圆（不含A、B端点）"
        },
        "prereqs": [("cnm_363", "hard", "定点定长隐形圆"), ("cnm_327", "hard", "定角定弦与隐圆")]
    },
    {
        "id": "cnm_365",
        "name": "识别对角互补与同侧等角四点共圆",
        "model": "隐形圆/阿氏圆模型",
        "type": "reasoning",
        "description": "四边形中有一组对角互补，或线段同侧两点对该线段所张角相等，判定四点共圆并构筑辅助圆",
        "mastery_criteria": ["通过对角互补或同侧等角判定四点共圆", "连接辅助圆弦并利用同弧圆周角相等解决问题"],
        "diagnostic_question": {
            "question": "在四边形ABCD中，若∠ACB=∠ADB=50°，且点C、D在AB同侧，则A、B、C、D四点具有什么位置关系？",
            "answer": "四点共圆"
        },
        "prereqs": [("cnm_364", "hard", "定角定弦隐形圆"), ("cnm_355", "soft", "对角互补共圆")]
    },
    {
        "id": "cnm_366",
        "name": "识别两定点距离比为常数的阿氏圆特征",
        "model": "隐形圆/阿氏圆模型",
        "type": "conceptual",
        "description": "平面内动点P到两定点A、B的距离之比为常数k（k>0且k≠1）时，识别其轨迹为阿波罗尼奥斯圆",
        "mastery_criteria": ["识别PA/PB=k(k≠1)的几何特征", "理解阿氏圆的圆心在线段AB所在直线上"],
        "diagnostic_question": {
            "question": "平面上两定点A、B，动点P满足PA:PB=1:2，则动点P的轨迹形成的图形是什么？",
            "answer": "阿波罗尼奥斯圆（简称阿氏圆）"
        },
        "prereqs": [("cnm_363", "hard", "定点定长隐圆"), ("cnm_328", "soft", "点与圆的最值")]
    },
    {
        "id": "cnm_367",
        "name": "构造相似三角形转化阿氏圆线段比例",
        "model": "隐形圆/阿氏圆模型",
        "type": "procedural",
        "description": "在求解形如k·PA+PB（或PA+k·PB）的最值问题时，利用母子型相似三角形在圆内或圆外构造比例转化点",
        "mastery_criteria": ["在圆所在的射线上取一点C满足OC·OA=R²", "利用公共角与边成比例证明△OPC∽△OAP转化线段"],
        "diagnostic_question": {
            "question": "在圆O上求PA+0.5·PB的最值时，通常利用母子相似在OB上取点C，将0.5·PB等量转化为哪条线段？",
            "answer": "PC（线段PC）"
        },
        "prereqs": [("cnm_366", "hard", "阿氏圆特征识别"), ("cnm_348", "soft", "相似三角形比例")]
    },
    {
        "id": "cnm_368",
        "name": "利用两点之间线段最短求解隐形圆动点最值",
        "model": "隐形圆/阿氏圆模型",
        "type": "application",
        "description": "在完成动点轨迹转化为圆或阿氏圆线段转化后，利用“两点之间线段最短”或圆外点到圆上点距离最值求解",
        "mastery_criteria": ["将折线PA+PC最值转化为点A到点C的连线段", "利用三点共线时取得最小值求解几何极值"],
        "diagnostic_question": {
            "question": "点P为半径为2的圆O上动点，点A距圆心O为5，则线段PA的最小值为？",
            "answer": "3"
        },
        "prereqs": [("cnm_367", "hard", "阿氏圆线段转化"), ("cnm_328", "hard", "点与圆的最值")]
    },
    {
        "id": "cnm_369",
        "name": "隐形圆与切线长定理结合的极值分析",
        "model": "隐形圆/阿氏圆模型",
        "type": "application",
        "description": "分析隐形圆与定直线或另一圆的位置关系，利用圆心到直线距离等于半径（切线状态）求解极限角度或切线长",
        "mastery_criteria": ["识别相切临界状态为极值点", "结合切线长定理与勾股定理计算极值"],
        "diagnostic_question": {
            "question": "从圆外一点P向半径为3的圆O引切线PA，若PO=5，则切线长PA为？",
            "answer": "4"
        },
        "prereqs": [("cnm_368", "hard", "动点最值求解")]
    },
]

def backup_files():
    for p in [TOPICS_PATH, DEPS_PATH, QUESTIONS_PATH]:
        bak = p + ".bak"
        if not os.path.exists(bak) and os.path.exists(p):
            shutil.copyfile(p, bak)
            print(f"Backed up {p} -> {bak}")

def build_questions_for_skill(skill):
    """为单个微技能生成 3 道合规题目：_q1 (standard/choice 或 numeric), _q2 (basic), _q3 (standard/advanced)"""
    tid = skill["id"]
    name = skill["name"]
    model = skill["model"]
    dq_q = skill["diagnostic_question"]["question"]
    dq_a = skill["diagnostic_question"]["answer"]

    # q1: prompt 必须以 diagnostic_question.question 开头
    q1 = {
        "id": f"{tid}_q1",
        "topicId": tid,
        "difficulty": "standard",
        "type": "choice",
        "prompt": f"{dq_q} 该问题属于【{model}】的典型应用。请选出正确答案。",
        "answer": "A",
        "choices": [
            {"key": "A", "text": f"{dq_a}"},
            {"key": "B", "text": "无法确定具体的数量或位置关系"},
            {"key": "C", "text": "与原题设给出的初始角度相反"},
            {"key": "D", "text": "以上结论均不成立"}
        ],
        "explanation": f"考查微技能【{name}】。根据【{model}】的性质推导，正确答案为 {dq_a}。"
    }

    # q2: basic 基础概念/识别题
    q2 = {
        "id": f"{tid}_q2",
        "topicId": tid,
        "difficulty": "basic",
        "type": "choice",
        "prompt": f"在初中几何综合题中，微技能【{name}】主要关注的核心图形特征或操作是：",
        "answer": "A",
        "choices": [
            {"key": "A", "text": f"{skill['description'][:35]}..."},
            {"key": "B", "text": "直接通过尺规测量得出近似数值"},
            {"key": "C", "text": "不依赖几何图形仅凭代数盲目计算"},
            {"key": "D", "text": "无关特征的随意连线"}
        ],
        "explanation": f"微技能【{name}】的核心目标是：{skill['description']}。"
    }

    # q3: standard / advanced 应用分析题
    q3 = {
        "id": f"{tid}_q3",
        "topicId": tid,
        "difficulty": "standard",
        "type": "choice",
        "prompt": f"在解决与【{name}】相关的几何压轴题时，下列关于推导逻辑的叙述最准确的是：",
        "answer": "B",
        "choices": [
            {"key": "A", "text": "无需证明前置全等或相似，可直接写出最终结论"},
            {"key": "B", "text": f"应遵循【{model}】严密的逻辑链：识别特征 -> 构造辅助线 -> 因果证明"},
            {"key": "C", "text": "该模型仅适用于特例，不能推广到一般旋转角情形"},
            {"key": "D", "text": "动点轨迹不能通过几何定圆方法求解"}
        ],
        "explanation": f"【{name}】必须依托【{model}】的严格几何推理，从图形特征识别到辅助线因果链完整推导。"
    }

    return [q1, q2, q3]

def main():
    backup_files()

    with open(TOPICS_PATH, "r", encoding="utf-8") as f:
        topics = json.load(f)

    with open(DEPS_PATH, "r", encoding="utf-8") as f:
        deps = json.load(f)

    with open(QUESTIONS_PATH, "r", encoding="utf-8") as f:
        questions = json.load(f)

    existing_topic_ids = {t["id"] for t in topics}
    existing_q_ids = {q["id"] for q in questions}
    existing_dep_keys = {(d["topicId"], d["prerequisiteId"]) for d in deps}

    new_topics = []
    new_deps = []
    new_questions = []

    for s in MICRO_SKILLS:
        tid = s["id"]
        if tid in existing_topic_ids:
            continue

        topic_entry = {
            "id": tid,
            "name": s["name"],
            "domain": "图形与几何",
            "grade": 9,
            "semester": "上",
            "chapter": "九上 第二十八章 旋转 28.1",
            "type": s["type"],
            "description": s["description"],
            "mastery_criteria": s["mastery_criteria"],
            "diagnostic_question": s["diagnostic_question"],
            "model": s["model"],
            "external": False,
            "standards": [
                {
                    "id": "cms-2022:4.GG.64",
                    "confidence": "inferred",
                    "note": f"初中旋转几何模型：{s['model']} - {s['name']}"
                }
            ]
        }
        new_topics.append(topic_entry)
        existing_topic_ids.add(tid)

        # 依赖边
        for pre_id, strength, reason in s["prereqs"]:
            key = (tid, pre_id)
            if key not in existing_dep_keys:
                new_deps.append({
                    "topicId": tid,
                    "prerequisiteId": pre_id,
                    "strength": strength,
                    "reason": reason
                })
                existing_dep_keys.add(key)

        # 3 道自适应题目
        for q in build_questions_for_skill(s):
            if q["id"] not in existing_q_ids:
                new_questions.append(q)
                existing_q_ids.add(q["id"])

    print(f"注入新微技能节点数: {len(new_topics)}")
    print(f"注入新先修依赖边数: {len(new_deps)}")
    print(f"注入新自适应题库数: {len(new_questions)}")

    # 插入 topics 时保持第二十八章连续性，紧随 cnm_244 之后插入，避免拓扑孤岛
    idx_244 = next((i for i, t in enumerate(topics) if t["id"] == "cnm_244"), -1)
    if idx_244 != -1:
        topics = topics[:idx_244 + 1] + new_topics + topics[idx_244 + 1:]
    else:
        topics.extend(new_topics)
    deps.extend(new_deps)
    questions.extend(new_questions)

    with open(TOPICS_PATH, "w", encoding="utf-8") as f:
        json.dump(topics, f, ensure_ascii=False, indent=2)

    with open(DEPS_PATH, "w", encoding="utf-8") as f:
        json.dump(deps, f, ensure_ascii=False, indent=2)

    with open(QUESTIONS_PATH, "w", encoding="utf-8") as f:
        json.dump(questions, f, ensure_ascii=False, indent=2)

    # 导出 models.json 独立模型维度标签与映射表
    models_data = {
        "version": "4.0.0",
        "description": "初中数学几何旋转压轴题6大模型与38项微技能映射体系",
        "models": []
    }
    for m in MODELS_CONFIG:
        start_id, end_id = m["skills_range"]
        skill_ids = [f"cnm_{i}" for i in range(start_id, end_id + 1)]
        models_data["models"].append({
            "id": m["id"],
            "name": m["name"],
            "alias": m["alias"],
            "description": m["description"],
            "skill_count": len(skill_ids),
            "skills": skill_ids
        })

    with open(MODELS_PATH, "w", encoding="utf-8") as f:
        json.dump(models_data, f, ensure_ascii=False, indent=2)
    print(f"模型元数据已写入: {MODELS_PATH}")

if __name__ == "__main__":
    main()
