# -*- coding: utf-8 -*-
"""
wp6b_relabel_skills.py — 题库质量提升方案 WP6（第二阶段）：技能（知识点）重标注

问题（2026-11-21 实测）：旧 skills 也是按专题查表生成的：活跃池 1880 道里 1073 道只有 1 个技能，171 道新题没有技能；
北京十年真题的科学记数法题被标成“多项式与整式”，统计题被标成“一次函数的概念”。
诊断引擎（diagnostic_engine.py）把 skills 当作知识点做合取贝叶斯更新（技能数 ≥2 走瓶颈分摊），
标错的技能会把学生的失分记到无关知识点上。

做法：
  1. 候选范围：topics.json 中初中数学的 369 个知识点（cnm_001 … cnm_369）；
  2. 知识点词表 LEX：为 ~230 个可从文字中识别的知识点各写一条触发规则（正则；列表表示须全部命中），
     规则表导出到 reports/slice_quality/wp6b_skill_lexicon.md 供审阅；
  3. 逐题打分：题干命中 ×2 + 解答命中 ×1（各封顶 3 次），再乘以 idf（在活跃池中命中的题越多，权重越低）；
     （实际：题干 ×2 且封顶 2 次、解答 ×0.5 且封顶 2 次、“本题考查”段 ×2 封顶 1 次，避免解题过程中顺带出现的“去括号”“勾股定理”喧宾夺主）
     专题/来源文件与知识点所在章节同名时 ×1.3；取得分 ≥ 最高分 35% 的前 4 个，并按 SUPPRESS 去掉被更具体知识点覆盖的概念类知识点；
  4. 模型技能：已有 model_id 的题，按 MODEL_KP 追加 1 个模型子技能（cnm_332–369 等），不占前 4 个名额；
  4b. 没有 model_id 的题：旧查表技能里的模型子技能（cnm_332–369），题面有对应结构线索（旋转/45°/中点…）时保留 1 个；
     每题技能总数封顶 4 个（模型子技能占 1 个）；
  5. 词表一个都没命中的，保留原查表技能（skill_source=kept_lookup），但去掉“词表能检出却没检出”的旧技能；
     若因此全部去掉，则保留原样并列入复核单 reports/slice_quality/wp6b_kept_review.md；
  5b. 情境/顺带类知识点（数轴、列代数式、代数式的值、规律、去括号、命题、象限、圆的概念、分类讨论、数据读取）
     只按题干计分，并在已选出任一其他知识点时去掉（只作为唯一线索时保留）；解答中的“本题考查/【点睛】/【命题方向】”段视同题干证据；
  5c. 模型子技能最多 2 个（按结构线索：手拉手的夹角/垂直/相似…），默认子技能须题面有模型基本对象（如抛物线）；
  6. 人工精选的技能（朱雨辰定制切片 targeted_step、代数微任务 micro_algebra）不改，
     **用它们检验词表召回率**（报告中给出）。

产出（由 migrate_slices_v3.py 重放）：
  data/slice_labels/wp6b_relabel_skills.json   （每条绑定 requires_skills_before）
  reports/slice_quality/wp6b_skill_lexicon.md   （词表 + 每个知识点的命中题数）
  reports/slice_quality/wp6b_review_sample.md   （随机 60 道抽检单）

用法（cn-math-taxonomy 目录下）：
  python scripts/wp6b_relabel_skills.py --check
  python scripts/wp6b_relabel_skills.py --write
"""
import argparse
import json
import math
import os
import random
import re
import sqlite3
import struct
import sys
from collections import Counter, defaultdict

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

import migrate_slices_v3 as mig

ROOT = mig.ROOT
DATA = mig.DATA
OUT_REL = "data/slice_labels/wp6b_relabel_skills.json"
OUT_PATH = os.path.join(ROOT, *OUT_REL.split("/"))
IDF_BASELINE_PATH = os.path.join(DATA, "skill_idf_baseline.json")
LEX_MD = os.path.join(ROOT, "reports", "slice_quality", "wp6b_skill_lexicon.md")
SAMPLE_MD = os.path.join(ROOT, "reports", "slice_quality", "wp6b_review_sample.md")
TRIAGE_MD = os.path.join(ROOT, "reports", "slice_quality", "wp6b_triage_review.md")
TRIAGE_JSON = os.path.join(ROOT, "reports", "slice_quality", "wp6b_triage_summary.json")
DEFAULT_VECTOR_DB = os.path.join(os.path.dirname(ROOT), "question_vectors.db")
KEEP_EXTRACTORS = {"targeted_step", "micro_algebra"}      # 人工精选技能，不改，用作召回检验
SKIP_EXTRACTORS = {"beijing_zhongkao"}                   # 来源不实（draft），不处理
MAX_LEX, REL_MIN, CHAPTER_BONUS, SOL_W, MAX_TOTAL, TAIL_MIN = 4, 0.35, 1.3, 0.5, 4, 0.5

IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
# 解答中的“考点说明”：本题考查… / 【点睛】… / 【命题方向】… —— 视同题干证据
KEYSEG = re.compile(r"(本题(主要)?考查|考查了|【考点】|考点[：:]|【命题方向】|【命题意图】|【点睛】)([^\n]{0,150})")
# 情境/顺带类知识点：只在题干出现才计分；已选出 ≥2 个其他知识点时去掉
CONTEXT_KP = {"cnm_%03d" % k for k in (4, 23, 27, 30, 35, 36, 64, 71, 72, 83, 250, 317, 321)}
MAX_MODEL_KP = 2
NUMKP = r"cnm_%03d"

# ---------------------------------------------------------------------------
# 知识点词表：编号 → 正则（字符串）或正则列表（全部命中才算，命中次数取第一条）
# ---------------------------------------------------------------------------
LEX = {
    # 七上 有理数
    1: r"正数和负数|正数与负数|正负数", 2: r"相反意义的量",
    3: r"有理数[^。]{0,6}分类|非负整数|负分数", 4: r"数轴", 5: r"在数轴上表示[^。]{0,6}(数|点)|数轴上的?对应点|对应点的位置",
    6: r"相反数", 7: r"绝对值", 8: r"\|[^|\n]{1,12}\|\s*[+＋\-﹣−]\s*\|[^|\n]{1,12}\||化简\s*\$?\|",
    9: r"比较大小|从小到大|从大到小|最大的数|最小的数|大小关系",
    13: r"有理数[^。]{0,4}(加减|加法|减法)", 16: r"倒数", 18: r"有理数[^。]{0,4}混合运算",
    20: r"乘方|\^\{20\d\d\}", 22: r"科学记数法", 23: r"近似数|精确到|有效数字", 24: r"进制",
    # 七上 代数式、整式
    27: r"列代数式|用含\s*[a-zA-Z][^。]{0,8}的(代数)?式子?表示|用含[^。]{1,6}的代数式表示",
    29: r"代数式[^。]{0,30}的值|求[^。]{0,6}代数式|整体代入|若[^。]{1,30}[，,]\s*则(代数式)?[^。]{0,30}的值", 30: r"按此规律|按照此规律|依此类推|以此类推|第\s*n\s*个|规律",
    31: r"单项式", 32: r"多项式", 33: r"同类项", 34: r"合并同类项", 35: r"去括号|[（(][^（()）]{1,15}[)）]\s*[﹣\-−]\s*\d*\s*[（(]", 36: r"整式(的)?加减|化简[：:]?\s*[（(]?\s*1?\s*[)）]?\s*\d*\s*[（(][a-z]", 37: r"先化简[，,]?\s*再求值|整式[^。]{0,4}化简",
    # 七上 一元一次方程
    39: r"方程的解|是方程[^。]{0,12}的解", 40: r"等式的(基本)?性质", 41: r"一元一次方程", 44: r"去分母",
    46: r"工程|配套|工作效率|合作完成|单独(完成|做)", 47: r"相遇|追及|千米/时|km/h|米/分|行驶[^。]{0,10}(速度|时间)",
    48: r"利润|售价|进价|标价|打[一二三四五六七八九]?折|折扣|成本价", 49: r"分段|超过[^。]{1,14}的部分|哪种方案|方案选择|更(省钱|合算|划算)|方案[^。]{0,40}(最低|最少|最优惠|最省|最多|最短)|(费用|租金|赔付|时间)最(低|少|短)|最优惠的",
    # 七上 几何图形初步
    50: r"立体图形|正方体|长方体|棱柱|棱锥|圆柱", 51: r"展开图|从(正面|上面|左面)看",
    54: r"两点确定一条直线|两点之间[，,]?\s*线段最短", 57: r"度、分、秒|°\s*\d+\s*[′']|\d+\s*′\s*\d*\s*″",
    58: r"射线\s*O[A-Z]\s*平分|O[A-Z]\s*平分\s*∠[A-Z]O[A-Z]", 59: r"余角|补角", 60: r"同角的余角|等角的余角|同角的补角|等角的补角",
    # 七下 相交线与平行线
    62: r"邻补角", 63: r"对顶角", 64: r"垂线(?!段)|互相垂直", 65: r"垂线段最短|点到直线的距离",
    66: r"同位角|内错角|同旁内角", 67: r"平行公理|平行于同一条直线",
    68: r"(内错角相等|同位角相等|同旁内角互补)[，,]?\s*两直线平行", 69: r"两直线平行[，,]?\s*(内错角相等|同位角相等|同旁内角互补)",
    71: r"真命题|假命题|命题", 72: r"平移[^。]{0,12}(三角形|线段|图形)|(三角形|线段|图形)[^。]{0,12}平移",
    # 七下 实数
    74: r"平方根|算术平方根", 76: r"立方根|\\sqrt\[3\]|∛", 77: r"无理数", 79: r"估[计算][^。]{0,10}(的值|大小)|在哪两个(相邻)?整数之间|介于[^。]{0,12}之间",
    80: r"实数[^。]{0,4}运算|计算[：:][^。]{0,60}(\\sqrt|°|\^\{0\}|\|)",
    # 七下 坐标系
    83: r"象限", 86: r"(点|图形)[^。]{0,10}向(左|右|上|下)平移\s*\d", 136: r"关于\s*[xy]\s*轴(的)?对称",
    # 七下 二元一次方程组
    88: r"二元一次方程组|方程组", 89: r"代入消元|代入法", 90: r"加减消元|加减法|①\s*[+＋]\s*②|②\s*[-﹣−]\s*①|①\s*[-﹣−]\s*②|①\s*×\s*\d",
    91: [r"\\begin\{cases\}", r"根据题意|依题意|由题意"], 93: r"三元一次方程组",
    # 七下 不等式
    94: r"不等式的解集|解集", 95: r"在数轴上表示[^。]{0,10}解集|解集表示在数轴上", 96: r"不等式的(基本)?性质",
    97: r"一元一次不等式(?!组)", 98: [r"不等式", r"至少|最多|不少于|不超过|不低于|不高于"], 99: r"不等式组",
    100: [r"不等式组", r"方案|至少|最多|不少于|不超过"],
    # 七下 数据的收集
    102: r"全面调查|抽样调查|普查", 103: r"样本容量|总体|个体", 104: r"随机抽取|抽样|代表性",
    299: r"估计[^。]{0,30}(全校|该校|全市|全区|全县|该地区|这批|该年级|全年级)", 105: r"扇形(统计)?图|条形(统计)?图|折线(统计)?图",
    295: [r"扇形(统计)?图[^。]{0,30}圆心角|圆心角[^。]{0,12}(度数|°)[^。]{0,10}扇形(统计)?图", r"统计|百分比|%|％"], 106: r"频数分布表|组距|分组", 107: r"直方图",
    297: r"频率(?!估计|稳定)",
    # 八下 数据的分析
    211: r"平均数|平均(分|成绩|值)", 212: r"加权平均|权重|按[^。]{0,10}的比例(计算|确定)", 213: r"中位数|众数",
    215: r"(?<!平)方差|极差|标准差", 304: r"((?<!平)方差|s\^\{2\})[^。]{0,40}(稳定|波动)|(稳定|波动)[^。]{0,40}((?<!平)方差|s\^\{2\})", 216: r"四分位", 305: r"箱线图",
    # 八上 三角形
    111: r"三边关系|两边之和大于第三边|两边之差小于第三边", 112: r"三角形的高|边上的高", 113: r"中线(?!段)",
    114: r"三角形的角平分线|∠[A-Z]{3}的(角)?平分线|平分∠", 115: r"三角形(的)?内角和|内角和(定理)?[^。]{0,4}180", 116: r"两(个)?锐角互余", 117: r"外角(?!和)",
    # 八上 全等
    121: r"对应边相等|对应角相等|全等三角形的(性质|对应)", 122: r"SSS", 123: r"SAS", 124: r"ASA|AAS", 125: r"\bHL\b|（HL）|\(HL\)",
    126: r"≌", 127: r"尺规作图|作图痕迹|以点\s*[A-Z]\s*为圆心[^。]{0,24}画弧", 128: r"角平分线上的点到角的两边的距离相等|角平分线的性质",
    129: r"到角的两边(的)?距离相等的点在角的平分线上|角平分线的判定",
    # 八上 轴对称
    131: r"轴对称图形", 132: r"轴对称的性质|(图形|三角形|线段|点)[^。]{0,6}关于直线\s*[A-Za-z]{1,2}\s*(的)?对称|成轴对称|关于直线\s*[A-Za-z]{1,2}\s*(的)?对称", 133: r"垂直平分线", 134: r"作[^。]{0,8}垂直平分线",
    137: r"等边对等角|三线合一|等腰三角形的性质", 138: r"等角对等边|等腰三角形的判定", 139: r"等边三角形",
    140: r"30°[^。]{0,24}(所对的)?直角边[^。]{0,8}(等于|是)斜边的一半|30°角所对的直角边",
    141: r"最短路径|将军饮马|对称点[\s\S]{0,80}(最小值|最短)", 317: r"分类讨论|分情况讨论|分两种情况|分三种情况",
    # 八上 整式乘法、因式分解、分式
    142: r"同底数幂(的)?乘法|[a-z]\^\{\d+\}\s*[•·⋅×]\s*[a-z]\^\{", 143: r"幂的乘方|积的乘方|\(\s*[-﹣]?\s*\d*[a-z]+\^\{\d+\}\s*\)\^\{\d+\}", 146: r"多项式乘多项式", 147: r"平方差", 148: r"完全平方",
    150: r"因式分解|分解因式", 151: r"提公因式|公因式", 155: r"利用因式分解[^。]{0,10}(计算|求值|简便)|因式分解的应用",
    156: r"分式(有|无)意义|分式的值为\s*(0|零)", 157: r"分式的基本性质", 158: r"约分|最简分式", 159: r"通分|最简公分母",
    161: r"异分母|分式的加减", 162: r"分式[^。]{0,8}(化简|运算|混合运算)|先化简[^。]{0,40}\\frac\{[^}]*[a-z]", 163: r"同底数幂(的)?除法|[a-z]\^\{\d+\}\s*÷\s*[a-z]\^\{",
    164: r"\^\{0\}|\^\{\s*[﹣\-−]\s*\d\s*\}|零指数|负整数指数", 165: r"分式方程|增根",
    166: [r"分式方程", r"根据题意|依题意|符合题意"],
    # 八下 二次根式、勾股
    167: r"二次根式[^。]{0,8}有意义|有意义[^。]{0,24}\\sqrt", 168: r"\\sqrt\{\s*\(?[^}]{0,6}\)?\^\{2\}\s*\}|二次根式的性质",
    171: r"最简二次根式|分母有理化", 173: r"二次根式[^。]{0,6}(混合运算|运算|加减)",
    174: r"勾股定理", 176: r"勾股定理[^。]{0,8}(应用|实际)", 177: r"勾股定理的逆定理|逆定理",
    # 八下 四边形
    181: r"多边形(的)?内角和|\(\s*n\s*[﹣\-−]\s*2\s*\)\s*[×·•]\s*180", 182: r"外角和",
    183: r"平行四边形的性质|▱|平行四边形[A-Z]{4}中", 184: r"(是|为)平行四边形\s*[；;。．,，]|平行四边形的判定|一组对边平行且相等|两组对边分别平行",
    185: r"中位线", 186: r"矩形", 187: r"斜边(上的)?中线", 188: r"(是|为)矩形\s*[；;。．,，]|矩形的判定|有一个角是直角的平行四边形",
    189: r"菱形", 190: r"(是|为)菱形\s*[；;。．,，]|菱形的判定", 191: r"正方形",
    319: r"折叠|翻折|对折", 320: [r"折叠|翻折", r"勾股定理"], 192: [r"折叠|翻折", r"动点"],
    # 八下 函数、一次函数
    193: r"常量|哪些是变量", 194: r"是\s*[a-zA-Z]\s*的函数|函数关系", 195: r"自变量[^。]{0,8}取值范围", 197: r"函数(的)?图象(大致|可能|能)|图象(大致|可能)是|大致反映|能(大致)?反映", 198: r"(列表|解析式|图象)法|三种表示", 199: r"函数关系式", 200: r"正比例函数", 201: r"一次函数", 202: r"一次函数的图象|直线\s*y\s*[＝=]\s*[-﹣]?\s*\d*\s*x",
    203: [r"一次函数|kx\s*\+\s*b", r"增大而(增大|减小)|随[^。]{0,8}的?增大"], 204: r"(直线|一次函数)[^。]{0,24}平移",
    205: [r"一次函数|kx\s*\+\s*b|直线\s*[a-zA-Z]?(_\{?\d\}?|\d)?\s*[：:]?\s*y\s*[＝=]", r"待定系数|(求|的)[^。]{0,12}(表达式|解析式)|代入"],
    207: r"kx\s*\+\s*b\s*[＞>＜<≥≤]|y_\{?1\}?\s*[＞>＜<]\s*y_\{?2\}?", 208: r"两直线[^。]{0,6}交点|联立[^。]{0,16}(直线|一次函数)",
    209: [r"一次函数|kx\s*\+\s*b", r"\d\s*(元|万元|千克|kg|吨|件|米|cm|km|千米|小时|分钟|天)(?![a-zA-Z])|元/|实际问题"], 322: [r"动点", r"分段函数|当\s*\d+\s*[≤<＜]\s*[tx]\s*[≤<＜]"],
    # 九上 一元二次方程
    219: r"一元二次方程", 220: r"直接开平方", 221: r"配方", 222: r"求根公式|公式法",
    223: r"判别式|Δ|b\^\{2\}\s*[﹣\-−]\s*4ac|(有两个(不相等|相等)的实数根|没有实数根|有实数根)",
    224: r"因式分解法|十字相乘", 225: r"最优解法|解法(的)?选择|选择[^。]{0,6}解法|哪种(解)?法", 226: r"根与系数|韦达|x_\{1\}\s*[+＋]\s*x_\{2\}|x_\{1\}\s*x_\{2\}|x_\{1\}\s*[•·]\s*x_\{2\}",
    227: r"增长率|平均每(年|月|次)[^。]{0,8}(增长|下降)|传播|感染", 228: [r"一元二次方程", r"利润|销售|售价|面积|长方形|矩形"],
    # 九上 二次函数
    230: r"y\s*[＝=]\s*[-﹣]?\s*\d*\s*x\^\{2\}\s*[（(）),，的]", 231: r"顶点式|[（(]\s*x\s*[﹣\-−+＋]\s*\d+\s*[）)]\s*\^\{2\}|抛物线[^。]{0,16}平移",
    232: r"抛物线|二次函数", 233: [r"抛物线|二次函数", r"待定系数|代入|解析式为\s*y\s*[＝=]\s*a"],
    234: [r"抛物线|二次函数", r"与\s*x\s*轴[^。]{0,6}(交点|交于)|一元二次方程"], 235: [r"抛物线|二次函数", r"最大值|最小值|最值"],
    236: [r"抛物线|二次函数", r"喷水|喷泉|水柱|拱桥|拱|铅球|跳台|利润|销售|\d\s*(元|万元|千克|kg|吨|件|米|cm|km|千米|小时|分钟|天)(?![a-zA-Z])|元/|实际问题"],
    # 九上 反比例函数
    237: r"反比例函数", 238: [r"反比例函数|双曲线", r"图象|象限|随\s*x\s*的?增大"], 239: r"k\s*的几何意义|\|\s*k\s*\||(反比例|双曲线)[\s\S]{0,80}面积",
    240: [r"反比例函数|双曲线", r"解析式|表达式|代入|经过点"], 241: [r"反比例函数|双曲线", r"一次函数|直线\s*[a-zA-Z]?(_\{?\d\}?|\d)?\s*[：:]?\s*y\s*[＝=]"],
    242: r"压强|电流|电阻|气压|密度|反比例[^。]{0,16}(实际|应用)",
    # 九上 旋转
    244: r"旋转", 247: [r"旋转", r"≌|∽"], 245: r"由旋转(的性质)?(可|得|知)|旋转的性质", 246: r"(画出|作出)[^。]{0,24}旋转", 248: r"中心对称", 249: r"关于原点(的)?对称",
    # 九上 圆
    250: r"⊙|半径|直径", 251: r"垂径定理|弦心距|垂直于弦|平分弦", 252: r"等弧|弧相等|圆心角[^。]{0,10}(相等|所对)",
    253: r"圆周角", 254: r"直径所对的圆周角|是直径[，,]?\s*∴\s*∠[A-Z]{3}\s*[＝=]\s*90", 255: r"圆内接四边形", 256: r"弧长",
    257: r"扇形(的)?面积|S\s*_?\{?\s*扇形", 258: r"圆锥", 259: r"点与圆的位置关系|在圆(内|外|上)",
    260: r"直线与圆的位置关系|相切|相离", 261: r"(是|为)\s*⊙\s*[A-Z]\s*的切线\s*[；;。．,，]|切线的判定", 262: r"切线[^。]{0,4}(的)?性质|的切线[，,]?\s*∴\s*[A-Z]{2}\s*⊥",
    263: r"切线长", 264: r"内切圆|内心", 265: r"外接圆|外心", 266: r"正多边形|正[五六八]边形",
    327: r"定弦定角|隐圆|隐形圆|辅助圆", 328: [r"圆", r"最大值|最小值"],
    # 九下 相似、三角函数、投影、概率
    268: r"成比例线段|比例中项|黄金分割", 269: r"平行线分线段成比例", 270: r"相似多边形", 271: r"∽|相似三角形的判定",
    272: r"相似比|对应边成比例|面积比", 274: [r"∽|相似", r"影长|标杆|测量|镜子"], 275: r"位似",
    276: r"sin|cos|tan", 277: r"(sin|cos|tan)\s*(30|45|60)\s*°", 278: r"解直角三角形", 279: r"仰角|俯角|方向角|北偏|南偏",
    280: r"坡度|坡角|坡比", 281: r"平行投影|中心投影|影长|影子", 283: r"三视图|主视图|左视图|俯视图",
    284: r"随机事件|必然事件|不可能事件", 285: r"概率", 287: r"树状图|列表(法|如下)?[^。]{0,4}(得|可知|如下)|画树状图",
    288: r"频率估计概率|大量重复试验|频率(稳定|逐渐稳定)", 289: r"公平", 310: r"(不)?放回",
    313: [r"概率", r"统计图|扇形图|条形图|统计表"],
    # 综合
    321: r"根据[^。]{0,8}(统计图|图表|表格|表中|图中)[^。]{0,8}(信息|数据)|下面记录了|如下表所示|数据如下|有如下[一二三四五]?个结论|统计图",
    318: r"是否存在", 323: r"新定义|(给出|有)如下定义|我们(把|规定|定义|称)|称为[^。]{0,8}的“|定义[：:]", 324: r"不动点",
    330: r"类比|拓展探究|问题(发现|探究|解决)|【(问题|探究|拓展|类比)",
}

# ---- 第三轮补充（2026-11-21）：在原规则上追加“或”分支；针对 10 年真题 PDF 公式丢失、OCR 母题的写法 ----
LEX_OR = {
    22: r"×\s*10\^\{\s*[-﹣−]?\d+\s*\}",
    30: r"第\s*\d+\s*个(数|图形|式子|图案)|观察[^。]{0,20}(下列|一列|这列)",
    27: r"(可以|可)表示为|这个两位数",
    69: r"(∥|//)[\s\S]{0,60}(的度数|求∠)|过拐点",
    96: r"已知[^。]{0,14}[＞＜<>][^。]{0,10}[，,]\s*则下列(结论|不等式|各式|式子)",
    137: r"等腰三角形的(一个)?(内角|顶角|底角|腰长?|底边)",
    165: r"检验[^。]{0,30}(原方程|分式方程)的(根|解)|是原方程的(根|解)",
    181: r"[（(]\s*n\s*[﹣\-−]\s*2\s*[）)]\s*[×·•]?\s*180",
    202: r"直线\s*[a-zA-Z]?(_\{?\d\}?|\d)?\s*[：:]\s*y\s*[＝=]",
    207: r"的值(大于|小于)[^。]{0,24}的值|位于[^。]{0,12}(上方|下方)|(函数|y)\s*的值(大于|小于)\s*[0０]",
    226: r"x_?\{?1\}?\s*[+＋]\s*x_?\{?2\}?|x_?\{?1\}?\s*[•·]\s*x_?\{?2\}?",
    237: r"\\frac\{[km]\}\{x\}|y\s*[＝=]\s*[（(]\s*[km]\s*≠\s*0\s*[)）]|y\s*[＝=]\s*[（(]\s*x\s*[＞><＜]\s*0\s*[)）]",
    271: r"相似三角形|得\s*△[^。]{0,10}∽|两角分别相等的两个三角形相似",
    277: r"(sin|cos|tan)\s*(30|45|60)\s*[°º]|√3\s*/\s*[23]|\\frac\{\\sqrt\{3\}\}\{[23]\}",
    49: r"所需[^。]{0,12}最(少|低)|(至少|最少)(需要|使用|需)|最省|此方案|方案所需",
    65: r"点\s*[A-Z]?\s*到直线\s*[a-zA-Z]*\s*的距离",
    223: r"△\s*[＝=]|有两个(不相等的|相等的)?实数?根|(没有|有)实数?根|总有[^。]{0,6}实数?根",
    197: r"画出[^。]{0,10}(函数)?(的)?图象|描点[^。]{0,10}(连线|画出)|函数图象如下",
    91: r"设[^。]{1,40}?([a-z])\s*[^。]{0,20}[，,][^。]{0,30}(?!\1)[a-z]\s*(吨|个|件|元|台|人|辆|千克|kg|米|小时|袋|名|套|天|间|块)",
}
LEX_OR2 = {91: LEX_OR.pop(91)}  # 91 在下方 LEX.update 改写之后再合并
for _k, _v in LEX_OR.items():
    LEX[_k] = (r"(?:%s)|(?:%s)" % (LEX[_k], _v)) if isinstance(LEX.get(_k), str) else _v
LEX.update({
    91: r"\\begin\{cases\}[\s\S]{0,400}?(根据题意|依题意|由题意)|(根据题意|依题意|由题意)[^。]{0,10}[：:]?[\s\S]{0,30}\\begin\{cases\}|设[^。]{1,40}x[^。]{1,60}y[^。]{0,60}(根据题意|依题意|由题意)",
    98: r"不等式[\s\S]{0,80}(至少|最多|不少于|不超过|不低于|不高于)|(至少|最多|不少于|不超过|不低于|不高于)[\s\S]{0,80}不等式|(根据题意|依题意)[^。]{0,20}[≥≤]",
})
for _k, _v in LEX_OR2.items():
    LEX[_k] = r"(?:%s)|(?:%s)" % (LEX[_k], _v)
LEX[45] = r"设[^。]{1,40}(根据题意|依题意|由题意)[^。]{0,4}(得|列)"
LEX = {NUMKP % k: v for k, v in LEX.items()}
# ---- 第四轮（2026-11-21）：收窄被几何/统计题顺带触发的规则 ----
_MONEY = r"元|费|租|购|方案|赔付|成本|价|收入|工资"
_REAL = r"\d\s*(元|万元|千克|kg|吨|件|米|cm|km|千米|小时|分钟|天|升|L)(?![a-zA-Z])|元/|实际|销售|利润|水箱|行驶|温度|电量"
LEX["cnm_049"] = [LEX["cnm_049"], _MONEY]
LEX["cnm_199"] = [r"函数关系式|刻画[^。]{0,8}(变化|关系)", _REAL]
LEX["cnm_194"] = r"是\s*[a-zA-Z]\s*的函数|(不)?是函数|函数的(概念|定义)|哪[个些][^。]{0,10}函数关系|两个变量[^。]{0,8}关系"
_PROVE = r"求证|证明|判断|说明理由|试说明|是否为|是什么(特殊)?四边形"
for _k in ("cnm_184", "cnm_188", "cnm_190", "cnm_261"):
    LEX[_k] = [LEX[_k], _PROVE]
LEX["cnm_231"] = [LEX["cnm_231"], r"抛物线|二次函数|y\s*[＝=]"]
LEX["cnm_237"] = r"(?:%s)|y\s*[＝=]?\s*[（(]\s*x\s*[＞><＜]\s*0\s*[)）]" % LEX["cnm_237"]
LEX["cnm_029"] = r"(?:%s)|已知[^。]{1,30}[，,]\s*(则|求)\s*代数式" % LEX["cnm_029"]
LEX["cnm_104"] = r"代表性|抽样(调查)?的?方式|哪种(调查|抽样)|简单随机抽样|抽取[^。]{0,16}(合理|不合理)"

# 有更具体的知识点时去掉的概念类知识点：具体 → 被覆盖
SUPPRESS = {
    "cnm_232": ["cnm_229", "cnm_009"], "cnm_202": ["cnm_201", "cnm_009"], "cnm_238": ["cnm_237", "cnm_009"], "cnm_239": ["cnm_237"], "cnm_241": ["cnm_237"],
    "cnm_203": ["cnm_201"], "cnm_205": ["cnm_201"], "cnm_209": ["cnm_201"],
    "cnm_221": ["cnm_219"], "cnm_222": ["cnm_219"], "cnm_223": ["cnm_219"], "cnm_224": ["cnm_219"], "cnm_226": ["cnm_219"],
    "cnm_287": ["cnm_285"], "cnm_313": ["cnm_285"], "cnm_288": ["cnm_285"],
    "cnm_122": ["cnm_126"], "cnm_123": ["cnm_126"], "cnm_124": ["cnm_126"], "cnm_125": ["cnm_126"],
    "cnm_190": ["cnm_189"], "cnm_188": ["cnm_186"], "cnm_184": ["cnm_183"], "cnm_261": ["cnm_250"], "cnm_262": ["cnm_250"],
    "cnm_253": ["cnm_250"], "cnm_251": ["cnm_250"], "cnm_277": ["cnm_276"], "cnm_279": ["cnm_276"], "cnm_280": ["cnm_276"],
    "cnm_304": ["cnm_215"], "cnm_299": ["cnm_104"], "cnm_100": ["cnm_099"], "cnm_166": ["cnm_165"], "cnm_320": ["cnm_319"],
    "cnm_089": ["cnm_088"], "cnm_090": ["cnm_088"], "cnm_091": ["cnm_088", "cnm_045"], "cnm_093": ["cnm_088"],
    "cnm_220": ["cnm_219"], "cnm_225": ["cnm_219"], "cnm_227": ["cnm_219", "cnm_045"], "cnm_228": ["cnm_219", "cnm_045"],
    "cnm_334": ["cnm_244"], "cnm_335": ["cnm_244"], "cnm_336": ["cnm_244"], "cnm_337": ["cnm_244"], "cnm_338": ["cnm_244"],
    "cnm_340": ["cnm_244"], "cnm_352": ["cnm_244"], "cnm_360": ["cnm_244"],
    **{"cnm_%03d" % _n: ["cnm_194", "cnm_193"] for _n in list(range(200, 210)) + list(range(229, 243))}, "cnm_166": ["cnm_045"], "cnm_098": ["cnm_045"],  "cnm_127": ["cnm_250"], "cnm_247": ["cnm_244"], "cnm_245": ["cnm_244"],
}

# 模型技能：model_id → [(正则或 None, 知识点)]，取第一条命中的
MODEL_KP = {
    "model_hand_in_hand": [(r"∽", "cnm_337"), (r"最大值|最小值|轨迹", "cnm_338"), (r"夹角|所夹|所成的?(锐|钝)?角", "cnm_335"),
                           (r"⊥|垂直", "cnm_336"), (r"≌", "cnm_334"), (None, "cnm_334")],
    "model_half_angle": [(r"截长|补短|BE\s*[+＋]\s*DF", "cnm_342"), (None, "cnm_340")],
    "model_three_equal_angles": [(r"≌", "cnm_347"), (r"∽", "cnm_348"), (None, "cnm_345")],
    "model_opposite_supplementary": [(r"共圆", "cnm_355"), (r"面积", "cnm_356"), (r"平分", "cnm_353"), (None, "cnm_354")],
    "model_midpoint_four": [(r"倍长", "cnm_358"), (r"中位线", "cnm_359"), (r"斜边(上的)?中线", "cnm_187"), (None, "cnm_357")],
    "model_hidden_apollonius_circle": [(r"定弦定角|∠[A-Z]{3}\s*[＝=]\s*\d+\s*°[^。]{0,30}动点", "cnm_364"), (r"共圆", "cnm_365"),
                                       (r"定点定长|[A-Z]{2}\s*[＝=]\s*\d+[^。]{0,20}动点", "cnm_363"), (r"最大值|最小值", "cnm_368"), (None, "cnm_368")],
    "model_apollonius_circle": [(None, "cnm_366")],
    "model_inverse_variation_area": [(None, "cnm_239")],
    "model_quadratic_geometric_synthesis": [(r"是否存在|存在点", "cnm_318"), (None, "cnm_232")],
    "model_linear_function_extremum": [(None, "cnm_141")],
    "model_arrow_heart": [(None, "cnm_328")],
    "model_melon_bean": [(None, "cnm_338")],
    "model_fermat_point": [(None, "cnm_245")],
    "model_hu_bu_gui": [(None, "cnm_276")],
    "model_figure8_dart": [(r"外角", "cnm_117"), (None, "cnm_115")],
    "model_angle_bisector": [(r"距离相等", "cnm_128"), (None, "cnm_114")],
    "model_intercept_extend": [(None, "cnm_130")],
}
# 模型结构线索：题面（题干+解答）没有任何线索时，不追加模型子技能，并把该题列入“可疑模型标签”清单
MODEL_CUE = {
    "model_hand_in_hand": r"旋转|绕点|共顶点|等腰直角三角形|分别以[^。]{0,16}为(一)?边[^。]{0,12}作|△[A-Z]{3}[^。]{0,12}△[A-Z]{3}[^。]{0,24}(都是|均为|均是)|∠[A-Z]{3}\s*[＝=]\s*∠[A-Z]{3}[^。]{0,40}(连接|连结)",
    "model_half_angle": r"45\s*°|半角|\\frac\{1\}\{2\}\s*∠|60\s*°[\s\S]{0,60}120\s*°|120\s*°[\s\S]{0,60}60\s*°",
    "model_three_equal_angles": r"一线三|三垂直|K\s*型|∠[A-Z1-3]{1,3}\s*[＝=]\s*∠[A-Z1-3]{1,3}\s*[＝=]\s*∠[A-Z1-3]{1,3}|∠[A-Z]{3}\s*[＝=]\s*∠[A-Z]\b|⊥[\s\S]{0,60}⊥[\s\S]{0,60}⊥|∠[A-Z]{3}\s*[＝=]\s*(60|90)\s*°",
    "model_opposite_supplementary": r"互补|对角|共圆|圆周角|[＋+]\s*∠[A-Z]{1,3}\s*[＝=]\s*180|90\s*°[\s\S]{0,80}90\s*°|⊥[\s\S]{0,60}⊥",
    "model_midpoint_four": r"中点|中线|中位线",
    "model_hidden_apollonius_circle": r"动点|最大值|最小值|轨迹|路径|运动|共圆|定长",
    "model_inverse_variation_area": r"反比例|双曲线|\\frac\{k\}\{x\}|y\s*[＝=]\s*[（(]\s*[kx]",
    "model_quadratic_geometric_synthesis": r"抛物线|二次函数",
    "model_angle_bisector": r"平分",
    "model_melon_bean": r"动点|轨迹|路径|最小值|最大值|运动",
    "model_hu_bu_gui": r"最小值|最大值|最短|速度",
    "model_apollonius_circle": r"最小值|最大值",
    "model_fermat_point": r"最小值|费马|120",
    "model_linear_function_extremum": r"最小值|最短|周长最小|和最小",
    "model_arrow_heart": r"最小值|最大值|最短|最长",
    "model_intercept_extend": r"截长|补短|[＝=]\s*[A-Z]{2}\s*[＋+]\s*[A-Z]{2}",
    "model_figure8_dart": r"∠",
}
# 默认子技能的前提：题面须有该模型的基本对象（防止模型标签本身标错时扩散）
MODEL_GUARD = {
    "model_quadratic_geometric_synthesis": r"抛物线|二次函数",
    "model_inverse_variation_area": r"反比例|双曲线|\\frac\{k\}\{x\}",
}


# 旧查表技能中的“模型子技能”（cnm_332–369）：题面有对应结构线索时保留 1 个
OLD_MODEL_CUES = [
    (range(332, 339), r"旋转|绕点"),
    (range(339, 345), r"45°|半角|\\frac\{1\}\{2\}\s*∠"),
    (range(345, 351), r"一线三|三垂直|∠[A-Z]{3}\s*[＝=]\s*∠[A-Z]{3}\s*[＝=]\s*∠[A-Z]{3}"),
    (range(351, 357), r"互补|[＋+]\s*∠[A-Z]{1,3}\s*[＝=]\s*180"),
    (range(357, 363), r"中点"),
    (range(363, 370), r"动点|最大值|最小值|轨迹|共圆"),
]


def old_model_kp(x, text):
    for k in x["labels"]["skills"]:
        n = int(k[4:]) if re.match(r"cnm_\d+$", k) else -1
        for rg, cue in OLD_MODEL_CUES:
            if n in rg and re.search(cue, text):
                return k
    return None


def compile_lex():
    out = {}
    for k, v in LEX.items():
        out[k] = [re.compile(x) for x in (v if isinstance(v, list) else [v])]
    return out


def hits(rxs, text):
    if not all(r.search(text) for r in rxs):
        return 0
    return len(rxs[0].findall(text))


def chapter_subjects(topics):
    """知识点 → 章节主题词（“第二十七章 反比例函数” → “反比例函数”）。"""
    out = {}
    for t in topics:
        m = re.search(r"第[一二三四五六七八九十百]+章\s*([^\s\d]+)", t.get("chapter") or "")
        if m:
            out[t["id"]] = m.group(1)
    return out


def source_text(x):
    pv = x["provenance"]
    return " ".join(str(pv.get(k) or "") for k in ("topic_name", "source_file", "source_name", "chapter"))


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    g.add_argument("--triage", action="store_true", help="只读生成置信度门控与三类分流审核清单（不覆写 wp6b_relabel_skills.json）")
    g.add_argument("--freeze-idf", action="store_true", help="将当前活跃池 IDF 冻结写入 data/skill_idf_baseline.json")
    ap.add_argument("--recompute-idf", action="store_true", help="忽略冻结基线，基于当前活跃池重新计算 IDF")
    ap.add_argument("--vector-db", default=DEFAULT_VECTOR_DB, help="可选：根仓 question_vectors.db 路径，用于语义近邻技能推荐")
    args = ap.parse_args(argv)

    with open(os.path.join(DATA, "topics.json"), encoding="utf-8") as f:
        T = json.load(f)
    tl = T if isinstance(T, list) else next(v for v in T.values() if isinstance(v, list))
    tid = {t["id"]: t for t in tl}
    for k in list(LEX) + [kp for v in MODEL_KP.values() for _, kp in v] + [z for v in SUPPRESS.values() for z in v] + list(SUPPRESS):
        if k not in tid:
            raise SystemExit("[词表失败] %s 不在 topics.json 中" % k)
    subj = chapter_subjects(tl)
    lex = compile_lex()

    items, _ = mig.build_state(upto="wp6b_relabel_skills")
    active = [x for x in items if x["status"] in ("usable", "verified")]
    targets = [
        x for x in items
        if x["status"] != "retired"
        and x["provenance"]["extractor"] not in KEEP_EXTRACTORS | SKIP_EXTRACTORS
        and (x.get("labels") or {}).get("label_source") != "human_confirmed"
        and not (x.get("labels") or {}).get("locked")
    ]

    # 逐题命中
    def text_parts(x):
        return IMG.sub(" ", x["prompt"] or ""), IMG.sub(" ", x["solution"] or "")

    def key_part(sol):
        return "\n".join(m.group(3) for m in KEYSEG.finditer(sol))

    cache = {}
    for x in active + [y for y in targets if y not in active]:
        p, s = text_parts(x)
        kp_ = key_part(s)
        row = {}
        for k, rxs in lex.items():
            hp = hits(rxs, p)
            hs = hits(rxs, s) if not hp or len(rxs) == 1 else hits(rxs, p + "\n" + s)
            hk = hits(rxs, kp_) if kp_ else 0
            if k in CONTEXT_KP:
                hs = hk = 0
            if hp or hs or hk:
                row[k] = (hp, hs, hk)
        cache[x["id"]] = row
    N = len(active)
    df = Counter(k for x in active for k in cache[x["id"]])
    if args.freeze_idf:
        idf_calc = {k: round(math.log((N + 1) / (df[k] + 1)) + 0.2, 8) for k in sorted(lex)}
        baseline_doc = {
            "version": "1.0.0",
            "generated_by": "scripts/wp6b_relabel_skills.py --freeze-idf",
            "active_corpus_size": N,
            "df": {k: int(df.get(k, 0)) for k in sorted(lex)},
            "idf": idf_calc,
        }
        tmp_idf = IDF_BASELINE_PATH + ".tmp"
        with open(tmp_idf, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(baseline_doc, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        os.replace(tmp_idf, IDF_BASELINE_PATH)
        print("[WP6b] 已冻结 IDF 基线（N=%d，词条 %d）→ %s" % (N, len(idf_calc), IDF_BASELINE_PATH))
        return 0

    if os.path.exists(IDF_BASELINE_PATH) and not args.recompute_idf:
        with open(IDF_BASELINE_PATH, encoding="utf-8") as fh:
            bdoc = json.load(fh)
        base_N = int(bdoc.get("active_corpus_size") or N)
        base_idf = bdoc.get("idf") or {}
        default_idf = math.log((base_N + 1) / 1.0) + 0.2
        idf = {k: float(base_idf.get(k, default_idf)) for k in lex}
        print("[WP6b] 使用冻结 IDF 基线（baseline N=%d，当前活跃 N=%d）" % (base_N, N))
    else:
        idf = {k: math.log((N + 1) / (df[k] + 1)) + 0.2 for k in lex}

    def choose_with_meta(x):
        row = cache[x["id"]]
        st = source_text(x)
        sc = {}
        for k, (hp, hs, hk) in row.items():
            v = (2 * min(hp, 2) + SOL_W * min(hs, 2) + 2 * min(hk, 1)) * idf[k]
            if subj.get(k) and subj[k] in st:
                v *= CHAPTER_BONUS
            sc[k] = v
        if not sc:
            return [], {}, {}
        # 阈值以“非情境类”知识点的最高分为准（情境类只在没有其他线索时才参与）
        core = {k: v for k, v in sc.items() if k not in CONTEXT_KP}
        base = core or sc
        top = max(base.values())
        ranked = [k for k, v in sorted(base.items(), key=lambda kv: (-kv[1], kv[0])) if v >= REL_MIN * top]
        drop = {z for k in ranked for z in SUPPRESS.get(k, [])}
        ranked = [k for k in ranked if k not in drop]
        ranked = [k for i, k in enumerate(ranked) if i < 2 or base[k] >= TAIL_MIN * top][:MAX_LEX]
        return ranked, {k: round(sc[k], 2) for k in ranked}, base

    def choose(x):
        ranked, sc_out, _ = choose_with_meta(x)
        return ranked, sc_out

    suspects = []

    def model_kp(x):
        mid = x["labels"]["model_id"]
        if mid not in MODEL_KP:
            return []
        t = "\n".join(text_parts(x))
        if MODEL_CUE.get(mid) and not re.search(MODEL_CUE[mid], t):
            suspects.append(x["id"])
            return []
        got = [kp for rx, kp in MODEL_KP[mid] if rx is not None and isinstance(rx, str) and re.search(rx, t)]
        if not got:
            got = [kp for rx, kp in MODEL_KP[mid] if rx is None]
            got = [kp for kp in got if not MODEL_GUARD.get(mid) or re.search(MODEL_GUARD[mid], t)]
        out = []
        for kp in got:
            if kp not in out:
                out.append(kp)
        return out[:MAX_MODEL_KP]

    def merge(ks, mks):
        mks = [k for k in mks if k not in ks]
        return ks[:MAX_TOTAL - len(mks)] + mks

    labels = []
    conf_by_id = {}
    for x in sorted(targets, key=lambda y: y["id"]):
        ks, sc, base_sc = choose_with_meta(x)
        om = old_model_kp(x, "\n".join(text_parts(x)))
        mks = model_kp(x) or ([om] if om else [])
        if ks:
            src, new = "lexicon_rule", merge(ks, mks)
        else:
            src = "kept_lookup"
            old = list(x["labels"]["skills"])
            # 旧技能若在词表中有规则、而题面完全没有命中 → 判为查表误标，去掉；全部去掉时仍保留原样（列入复核）
            plaus = [k for k in old if k not in lex or k in cache[x["id"]]]
            new = merge(plaus, mks)
            if not new:
                src = "unlabeled"      # 旧技能全部可疑、又无替代：宁空勿错，等人工指定
        conf = compute_confidence(base_sc, ks, src, new)
        conf_by_id[x["id"]] = conf
        labels.append({"id": x["id"], "requires_skills_before": list(x["labels"]["skills"]),
                       "set": {"skills": new, "skill_source": src},
                       "evidence": {"scores": sc, "model_kp": mks, "confidence": conf}})

    # 统计/报表口径：最终活跃池。本文件之后还有退役、去重决策；退役判定不依赖技能标签、提示与盲解补丁，
    # 排除本文件及之后的所有下游标签/提示/盲解补丁取最终状态，避免重跑时触发下游前置校验死锁
    excl_final = [OUT_REL, "data/slice_hints/wp9_targeted_hints.json"]
    if os.path.isdir(mig.LABELS_DIR):
        excl_final.extend(
            "data/slice_labels/" + n
            for n in os.listdir(mig.LABELS_DIR)
            if n.endswith(".json") and n >= os.path.basename(OUT_REL)
        )
    if os.path.isdir(mig.VERIFY_DIR):
        excl_final.extend(
            "data/slice_verify/" + n
            for n in os.listdir(mig.VERIFY_DIR)
            if n.endswith(".json")
        )
    final_items, _ = mig.build_state(exclude=tuple(excl_final))
    final_active = {x["id"] for x in final_items if x["status"] in ("usable", "verified")}
    gold = [x for x in active if x["id"] in final_active and x["provenance"]["extractor"] in KEEP_EXTRACTORS and x["labels"]["skills"]]

    # 召回检验：人工精选技能的条目（不改）
    rec_hit = rec_tot = 0
    rec_rows = []
    for x in gold:
        ks, _ = choose(x)
        om = old_model_kp(x, "\n".join(text_parts(x)))
        pred = set(ks) | set(model_kp(x) or ([om] if om else []))
        g_ = set(x["labels"]["skills"])
        rec_hit += len(pred & g_)
        rec_tot += len(g_)
        rec_rows.append((x["id"], sorted(g_), sorted(pred)))
    recall = rec_hit / rec_tot if rec_tot else 0.0

    by_l = {r["id"]: r for r in labels}
    act_l = [r for r in labels if r["id"] in final_active]
    nsk = Counter(len(r["set"]["skills"]) for r in act_l)
    srcs = Counter(r["set"]["skill_source"] for r in act_l)
    changed = sum(1 for r in act_l if r["requires_skills_before"] != r["set"]["skills"])
    print("[WP6b] 重标注 %d 条（活跃 %d，技能有变 %d）；来源 %s；活跃池每题技能数 %s" % (
        len(labels), len(act_l), changed, dict(srcs), dict(sorted(nsk.items()))))
    print("[WP6b] 人工精选技能召回率 %.0f%%（%d/%d，%d 道）" % (100 * recall, rec_hit, rec_tot, len(gold)))
    conf_tiers = Counter(conf_by_id[r["id"]]["tier"] for r in act_l)
    print("[WP6b] 活跃池置信度分档：%s" % dict(sorted(conf_tiers.items())))
    if args.triage:
        write_triage_review(act_l, {x["id"]: x for x in items}, tid, conf_by_id, args.vector_db)
        return 0
    if not args.write:
        return {"labels": labels, "items": items, "suspects": sorted(set(i for i in suspects if i in final_active)), "final_active": final_active, "cache": cache, "df": df, "tid": tid, "rec": rec_rows, "recall": recall, "confidence_tiers": dict(conf_tiers)}

    tmp = OUT_PATH + ".tmp"
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"wp": "WP6", "title": "技能（知识点）重标注：知识点词表 + idf 打分 + 模型子技能",
                   "generated_by": "scripts/wp6b_relabel_skills.py",
                   "params": {"max_lexicon_skills": MAX_LEX, "max_total": MAX_TOTAL, "relative_min": REL_MIN, "chapter_bonus": CHAPTER_BONUS, "solution_weight": SOL_W},
                   "summary": {"labels": len(labels), "active": len(act_l), "changed_active": changed,
                               "skill_source_active": dict(srcs), "skills_per_item_active": dict(nsk),
                               "curated_recall": round(recall, 3), "curated_items": len(gold)},
                   "labels": labels}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, OUT_PATH)
    print("[写入] %s" % OUT_PATH)
    write_lexicon_md(df, tid, N, recall, rec_rows)
    write_kept_review(act_l, {x["id"]: x for x in items}, tid)
    write_model_suspects(sorted(set(i for i in suspects if i in final_active)), {x["id"]: x for x in items})
    write_sample(act_l, {x["id"]: x for x in items}, tid)
    write_triage_review(act_l, {x["id"]: x for x in items}, tid, conf_by_id, args.vector_db)
    return 0


def write_lexicon_md(df, tid, N, recall, rec_rows):
    L = ["# WP6 第二阶段：知识点词表（待人工审阅）", "",
         "每行一个知识点的触发规则；“命中题数”是活跃池 %d 道中命中该规则的题数（用于 idf 降权）。"
         "命中过多（> 300）的通用知识点会被自动降权；命中为 0 的规则可能写得太窄。" % N, "",
         "人工精选技能（朱雨辰定制切片 + 代数微任务）的召回率：**%.0f%%**。" % (100 * recall), "",
         "| 知识点 | 名称 | 章节 | 规则 | 命中题数 |", "|---|---|---|---|---|"]
    for k in sorted(LEX):
        v = LEX[k]
        rule = " **且** ".join("`%s`" % z.replace("|", "\\|") for z in (v if isinstance(v, list) else [v]))
        L.append("| %s | %s | %s | %s | %d |" % (k, tid[k]["name"], (tid[k].get("chapter") or "")[:16], rule, df.get(k, 0)))
    L += ["", "## 模型子技能（已有 model_id 的题追加 1 个）", "", "| 模型 | 条件 → 知识点 |", "|---|---|"]
    for m, rules in MODEL_KP.items():
        L.append("| %s | %s |" % (m.replace("model_", ""), "；".join("%s → %s %s" % (
            ("`%s`" % rx.replace("|", "\\|")) if rx else "其余", kp, tid[kp]["name"]) for rx, kp in rules)))
    L += ["", "## 召回检验明细", "", "| 条目 | 人工技能 | 词表给出 |", "|---|---|---|"]
    for i, gl, pr in rec_rows:
        L.append("| `%s` | %s | %s |" % (i, "、".join("%s %s" % (k, tid[k]["name"]) for k in gl),
                                       "、".join("%s %s" % (k, tid[k]["name"]) for k in pr)))
    with open(LEX_MD, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("[写入] %s" % LEX_MD)


def write_kept_review(act_l, by_id, tid):
    rows = [r for r in act_l if r["set"]["skill_source"] in ("kept_lookup", "unlabeled")]
    nm = lambda ks: "、".join("%s %s" % (k[4:], tid[k]["name"]) for k in ks) or "（空）"
    L = ["# WP6 第二阶段：词表未命中、保留查表技能的题（%d 道）" % len(rows), "",
         "这些题的知识点词表一个都没命中（多为北京卷的方案设计/逻辑推理/读表题，或 OCR 文字残缺）。"
         "“当前技能”已去掉词表能检出却未检出的旧技能；为“（空）”的表示旧技能全部可疑又无替代（skill_source=unlabeled），"
         "诊断引擎不会用它们做知识点诊断，请人工指定。", "",
         "| # | id | 旧技能 | 当前技能 | 题干开头 |", "|---|---|---|---|---|"]
    for k, r in enumerate(sorted(rows, key=lambda r: r["id"]), 1):
        x = by_id[r["id"]]
        head = IMG.sub("[图]", x["prompt"] or "")[:60].replace("\n", " ").replace("|", "\\|")
        L.append("| %d | `%s` | %s | %s | %s |" % (k, r["id"], nm(r["requires_skills_before"]), nm(r["set"]["skills"]), head))
    path = os.path.join(ROOT, "reports", "slice_quality", "wp6b_kept_review.md")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("[写入] %s" % path)


def write_model_suspects(ids, by_id):
    L = ["# WP6 第二阶段附带：可疑模型标签（%d 道）" % len(ids), "",
         "这些题有 model_id，但题干和解答中都找不到该模型的结构线索（见 wp6b_relabel_skills.py 的 MODEL_CUE），"
         "因此**没有追加模型子技能**；model_id 本身未改动（属 WP6 第一阶段，改动需人工确认）。"
         "结论栏填：保留 / 改为某模型 / 置空。", "",
         "| # | id | 当前模型 | 标签来源 | 题干开头 | 结论 |", "|---|---|---|---|---|---|"]
    for k, i in enumerate(ids, 1):
        x = by_id[i]
        head = IMG.sub("[图]", x["prompt"] or "")[:70].replace("\n", " ").replace("|", "\\|")
        L.append("| %d | `%s` | %s | %s | %s | |" % (k, i, x["labels"]["model_id"], x["labels"]["label_source"], head))
    path = os.path.join(ROOT, "reports", "slice_quality", "wp6b_model_suspects.md")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("[写入] %s" % path)


def write_sample(act_l, by_id, tid, n=60):
    rnd = random.Random(20261121)
    pool = sorted(act_l, key=lambda r: r["id"])
    by_l = {r["id"]: r for r in act_l}
    keep = []
    if os.path.exists(SAMPLE_MD):
        # 抽检单可能已在审阅中：题库增减后仍沿用原来的抽样（只刷新内容），原题全部仍在活跃池时才沿用
        with open(SAMPLE_MD, encoding="utf-8") as fh:
            keep = re.findall(r"^\| \d+ \| `([^`]+)`", fh.read(), re.M)
    if keep and len(keep) == min(n, len(pool)) and all(i in by_l for i in keep):
        S = [by_l[i] for i in keep]
    else:
        S = rnd.sample(pool, min(n, len(pool)))
    fix = lambda t: re.sub(r"\]\((figures/[^)]+)\)", r"](../../data/\1)", t or "")
    nm = lambda ks: "、".join("%s %s" % (k[4:], tid[k]["name"]) for k in ks) or "（空）"
    L = ["# WP6 第二阶段：技能标签抽检单（随机 %d 道活跃题，种子 20261121）" % len(S), "",
         "逐题判断：新技能是否是**这道题真正考查的知识点**（1–4 个核心点即可，不要求面面俱到）。"
         "结论栏填 ✅（都对）/ ⚠️（有多余或漏掉核心点）/ ❌（核心点错了），并写出应有的知识点。", "",
         "| # | id | 旧技能 | **新技能** | 来源 | 结论 |", "|---|---|---|---|---|---|"]
    for k, r in enumerate(S, 1):
        L.append("| %d | `%s` | %s | **%s** | %s | |" % (k, r["id"], nm(r["requires_skills_before"]),
                                                        nm(r["set"]["skills"]), r["set"]["skill_source"]))
    L += ["", "## 题目原文", ""]
    for k, r in enumerate(S, 1):
        x = by_id[r["id"]]
        L += ["### %d. `%s`" % (k, r["id"]), "", "- 新技能：%s" % nm(r["set"]["skills"]), "",
              "> " + fix(x["prompt"])[:500].replace("\n", "\n> "), "",
              "<details><summary>解答</summary>", "", fix(x["solution"])[:900], "", "</details>", ""]
    with open(SAMPLE_MD, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("[写入] %s" % SAMPLE_MD)


def compute_confidence(base_scores, ranked, src, new_skills):
    """计算单题规则标注置信度与 margin，用于三类标签不足分流门控。"""
    vals = sorted(base_scores.values(), reverse=True) if base_scores else []
    top1 = round(float(vals[0]), 3) if vals else 0.0
    top2 = round(float(vals[1]), 3) if len(vals) >= 2 else 0.0
    margin = round(top1 - top2, 3) if vals else 0.0
    margin_ratio = round(margin / top1, 3) if top1 > 0 else 0.0
    hit_count = len(vals)

    if src == "unlabeled" or not new_skills:
        tier = "zero"
    elif src == "kept_lookup":
        tier = "low"
    elif top1 < 2.2 or (hit_count >= 3 and margin_ratio < 0.15):
        tier = "low"
    elif top1 < 3.5:
        tier = "medium"
    else:
        tier = "high"

    return {
        "tier": tier,
        "top1": top1,
        "top2": top2,
        "margin": margin,
        "margin_ratio": margin_ratio,
        "hit_count": hit_count,
    }


def _load_vector_index(vector_db_path, active_ids):
    """只读加载 question_vectors.db 向量矩阵，用于待审题的 Top-K 语义近邻技能推荐。"""
    if not vector_db_path or not os.path.exists(vector_db_path):
        return {}, [], None, []
    conn = sqlite3.connect(vector_db_path)
    try:
        rows = conn.execute("SELECT item_id, skills, embedding FROM questions WHERE embedding IS NOT NULL").fetchall()
    finally:
        conn.close()

    vec_by_id = {}
    ref_ids = []
    ref_vecs = []
    ref_skills = []
    for iid, sk_raw, blob in rows:
        if not blob or len(blob) % 4 != 0:
            continue
        dim = len(blob) // 4
        if np is not None:
            v = np.frombuffer(blob, dtype=np.float32).astype(np.float32, copy=True)
            norm = float(np.linalg.norm(v))
            if norm > 1e-8:
                v = v / norm
        else:
            v = list(struct.unpack("<%df" % dim, blob))
            norm = math.sqrt(sum(c * c for c in v))
            if norm > 1e-8:
                v = [c / norm for c in v]
        vec_by_id[iid] = v
        try:
            sks = json.loads(sk_raw) if sk_raw else []
        except Exception:
            sks = []
        sks = [s for s in sks if isinstance(s, str) and s.startswith("cnm_")]
        if sks and (not active_ids or iid in active_ids):
            ref_ids.append(iid)
            ref_vecs.append(v)
            ref_skills.append(sks)

    ref_mat = np.vstack(ref_vecs) if (np is not None and ref_vecs) else ref_vecs
    return vec_by_id, ref_ids, ref_mat, ref_skills


def _recommend_skills_for_item(iid, vec_by_id, ref_ids, ref_mat, ref_skills, tid, top_k=5):
    qvec = vec_by_id.get(iid)
    if qvec is None or not ref_ids:
        return 0.0, [], 0
    if np is not None:
        sims = ref_mat.dot(qvec)
        order = np.argsort(-sims)[: top_k + 3]
        neighbors = []
        for idx in order:
            rid = ref_ids[int(idx)]
            if rid == iid:
                continue
            neighbors.append((float(sims[int(idx)]), ref_skills[int(idx)]))
            if len(neighbors) >= top_k:
                break
    else:
        scored = []
        for rid, rv, rsk in zip(ref_ids, ref_mat, ref_skills):
            if rid == iid:
                continue
            sim = sum(a * b for a, b in zip(qvec, rv))
            scored.append((sim, rsk))
        scored.sort(key=lambda t: -t[0])
        neighbors = scored[:top_k]

    if not neighbors:
        return 0.0, [], 0

    best_sim = round(max(0.0, neighbors[0][0]), 4)
    sk_votes = defaultdict(float)
    chapters = set()
    for sim, sks in neighbors:
        w = max(0.0, sim)
        if w <= 0:
            continue
        for s in sks:
            sk_votes[s] += w
            ch = (tid.get(s) or {}).get("chapter") or ""
            if ch:
                chapters.add(ch.split(" ")[0] + " " + (ch.split(" ")[1] if len(ch.split(" ")) > 1 else ""))
    top_recs = [
        {"skill": s, "name": (tid.get(s) or {}).get("name", ""), "score": round(v, 3)}
        for s, v in sorted(sk_votes.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
    ]
    return best_sim, top_recs, len(chapters)


def write_triage_review(act_l, by_id, tid, conf_by_id, vector_db_path=DEFAULT_VECTOR_DB):
    """输出置信度门控与三类标签不足分流清单（表述漂移 / 组合新颖性 / 真正新类或纯图缺字）。
    若最终 sliced_questions_v3.json 中该题已由 wp6d/e/f 人工精修（skill_source == 'curated' 且 skills 非空），
    则视为已消项，单独计入 curated_resolved_count，不再重复进入待审噪声队列。
    """
    active_ids = {r["id"] for r in act_l}
    vec_by_id, ref_ids, ref_mat, ref_skills = _load_vector_index(vector_db_path, active_ids)
    vector_enabled = bool(ref_ids)

    v3_curated_ids = set()
    v3_path = os.path.join(DATA, "sliced_questions_v3.json")
    if os.path.exists(v3_path):
        try:
            with open(v3_path, encoding="utf-8") as fh:
                v3_doc = json.load(fh)
            for item in v3_doc.get("items", []):
                lbl = item.get("labels") or {}
                if lbl.get("skill_source") == "curated" and lbl.get("skills"):
                    v3_curated_ids.add(item["id"])
        except Exception:
            v3_curated_ids = set()

    conf_tiers = Counter(conf_by_id[r["id"]]["tier"] for r in act_l)
    src_counts = Counter(r["set"]["skill_source"] for r in act_l)

    raw_candidates = [
        r for r in act_l
        if conf_by_id[r["id"]]["tier"] in ("zero", "low")
        or r["set"]["skill_source"] in ("unlabeled", "kept_lookup")
    ]
    curated_resolved_count = sum(1 for r in raw_candidates if r["id"] in v3_curated_ids)
    candidates = [r for r in raw_candidates if r["id"] not in v3_curated_ids]
    tier_order = {"zero": 0, "low": 1, "medium": 2, "high": 3}
    candidates.sort(key=lambda r: (tier_order.get(conf_by_id[r["id"]]["tier"], 9), r["id"]))

    triage_items = []
    triage_counts = Counter()
    for r in candidates:
        iid = r["id"]
        x = by_id[iid]
        conf = conf_by_id[iid]
        raw_text = IMG.sub("", (x.get("prompt") or "") + " " + (x.get("solution") or "")).strip()
        readable_len = len(re.sub(r"\s+", "", raw_text))
        head = IMG.sub("[图]", x.get("prompt") or "")[:64].replace("\n", " ").replace("|", "\\|")

        best_sim, top_recs, chap_span = _recommend_skills_for_item(
            iid, vec_by_id, ref_ids, ref_mat, ref_skills, tid, top_k=5
        )

        if readable_len < 15:
            bucket = "3a_visual_only"
            action = "纯图/缺文字切片：需结合原题高清切图人工补标（不扩 taxonomy）"
        elif vector_enabled and best_sim >= 0.72:
            bucket = "1_concept_drift"
            action = "表述漂移：优先扩充 wp6b LEX 同义词表正则（不扩 taxonomy）"
        elif vector_enabled and best_sim >= 0.45:
            bucket = "2_compositional_novelty"
            action = "组合新颖性：采纳语义近邻候选人工核验（不扩 taxonomy）"
        else:
            bucket = "3b_novel_candidate"
            action = "低相似度/疑似新题型：纳入季度 taxonomy 评审候选池"

        triage_counts[bucket] += 1
        triage_items.append({
            "id": iid,
            "skill_source": r["set"]["skill_source"],
            "current_skills": r["set"]["skills"],
            "confidence": conf,
            "readable_len": readable_len,
            "vector_best_sim": best_sim,
            "neighbor_chapter_span": chap_span,
            "semantic_recommendations": top_recs,
            "triage_bucket": bucket,
            "recommended_action": action,
            "prompt_head": head,
        })

    summary = {
        "total_active": len(act_l),
        "vector_index_enabled": vector_enabled,
        "vector_reference_count": len(ref_ids),
        "curated_resolved_count": curated_resolved_count,
        "skill_source_counts": dict(sorted(src_counts.items())),
        "confidence_tiers": dict(sorted(conf_tiers.items())),
        "triage_total": len(triage_items),
        "triage_counts": dict(sorted(triage_counts.items())),
        "items": triage_items,
    }

    os.makedirs(os.path.dirname(TRIAGE_MD), exist_ok=True)
    with open(TRIAGE_JSON, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    nm = lambda ks: "、".join("%s %s" % (k, (tid.get(k) or {}).get("name", "")) for k in ks) or "（空）"
    rec_fmt = lambda recs: "；".join("`%s` %s (%.2f)" % (rc["skill"], rc["name"], rc["score"]) for rc in recs) or "（无近邻推荐）"

    bucket_titles = [
        ("1_concept_drift", "一、表述漂移候选（Concept Drift · 建议扩充 LEX 同义词表，不新增标签）"),
        ("2_compositional_novelty", "二、组合新颖性候选（Compositional Novelty · 建议按语义近邻复核，不新增标签）"),
        ("3a_visual_only", "三（A）、纯图/缺字切片（Visual-Only Gap · 需看原图人工补标，不新增标签）"),
        ("3b_novel_candidate", "三（B）、低相似度/疑似新类别候选（Novel Class Candidate · 纳入季度 taxonomy 评审）"),
    ]

    L = [
        "# WP6b 标注置信度门控与三类标签不足分流审核清单",
        "",
        "> **统计口径**：活跃池共 **%d** 道题；向量语义协同状态：**%s**（参考库 %d 题）。" % (
            len(act_l), "已启用（基于 question_vectors.db 余弦近邻）" if vector_enabled else "未启用（降级纯规则模式）", len(ref_ids)
        ),
        "> **置信度分档**：`high`=%d ｜ `medium`=%d ｜ `low`=%d ｜ `zero`=%d（其中 `unlabeled`=%d，`kept_lookup`=%d；已由 `curated` 精修消项 **%d** 题）。" % (
            conf_tiers.get("high", 0), conf_tiers.get("medium", 0), conf_tiers.get("low", 0), conf_tiers.get("zero", 0),
            src_counts.get("unlabeled", 0), src_counts.get("kept_lookup", 0), curated_resolved_count,
        ),
        "",
        "## 分流总览（共 %d 道待审题）" % len(triage_items),
        "",
        "| 分流类别 | 题数 | 治理动作 |",
        "|:---|:---:|:---|",
        "| `1_concept_drift`（表述漂移） | %d | 扩充 `wp6b` 规则词表同义表述，不增新标签 |" % triage_counts.get("1_concept_drift", 0),
        "| `2_compositional_novelty`（组合新颖性） | %d | 借助语义近邻推荐复核补标，不增新标签 |" % triage_counts.get("2_compositional_novelty", 0),
        "| `3a_visual_only`（纯图/缺字切片） | %d | 对照高清切图补标或补 OCR，不增新标签 |" % triage_counts.get("3a_visual_only", 0),
        "| `3b_novel_candidate`（疑似新类别） | %d | 进入季度 taxonomy 扩展评审池 |" % triage_counts.get("3b_novel_candidate", 0),
        "",
    ]

    for bkey, btitle in bucket_titles:
        sub = [it for it in triage_items if it["triage_bucket"] == bkey]
        L += ["## %s（%d 道）" % (btitle, len(sub)), ""]
        if not sub:
            L += ["本类别当前为 0 道。", ""]
            continue
        L += [
            "| # | 题目 ID | 来源/置信度 | top1 / margin | 当前技能 | 近邻最高相似度 | Top-3 语义近邻推荐技能 | 题干摘要 |",
            "|:---:|:---|:---:|:---:|:---|:---:|:---|:---|",
        ]
        for idx, it in enumerate(sub[:120], 1):
            c = it["confidence"]
            L.append(
                "| %d | `%s` | `%s` / `%s` | %.2f / %.2f | %s | %.3f | %s | %s |" % (
                    idx, it["id"], it["skill_source"], c["tier"], c["top1"], c["margin"],
                    nm(it["current_skills"]), it["vector_best_sim"],
                    rec_fmt(it["semantic_recommendations"]), it["prompt_head"],
                )
            )
        if len(sub) > 120:
            L += ["", "*（本类共 %d 道，完整清单见同目录 `wp6b_triage_summary.json`）*" % len(sub)]
        L.append("")

    with open(TRIAGE_MD, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("[写入] %s" % TRIAGE_MD)
    print("[写入] %s" % TRIAGE_JSON)


if __name__ == "__main__":
    r = main()
    sys.exit(r if isinstance(r, int) else 0)
