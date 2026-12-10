# -*- coding: utf-8 -*-
"""
scripts/build_wp6f_governance_enrichment.py
确定性生成声明式标签精修补丁 data/slice_labels/wp6f_governance_triage_and_gap_enrichment.json（WP6f）：
- 批次 A：定向精修 10 道朱雨辰关联低置信题（清除 rj_24_10a_t5_q4 的 cnm_222 误标与 rj_24_10a_t2_q2 的 cnm_127 误标）；
- 批次 B：全量补标当前 v3 活跃池中全部 70 道空技能题（含 62 道北京历年中考/一二模真题 + 8 道模拟/母题），实现活跃池 0 空技能；
- 批次 C：定向充实朱雨辰期中错题暴露的 5 个稀疏模型微技能（cnm_332/333/335/367/369），全部推升至 ≥5 题 solid。

同一 ID 自动归并，requires_skills_before 严格取自当前 sliced_questions_v3.json（WP6e 后基线），
所有目标技能均校验存在于 topics.json 中。
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V3_PATH = ROOT / "data" / "sliced_questions_v3.json"
TOPICS_PATH = ROOT / "data" / "topics.json"
OUT_PATH = ROOT / "data" / "slice_labels" / "wp6f_governance_triage_and_gap_enrichment.json"

# 批次 A：10 道朱雨辰关联低置信题精准精修（覆盖式）
BATCH_A_REPLACE = {
    "sliced_wp1g_beijing_9a_final_exams_4995d183_q07": (
        ["cnm_254", "cnm_253", "cnm_261"],
        "1v1原错题精修：作圆切线尺规构造与直径所对圆周角为直角依据",
    ),
    "sliced_bjmid_xc_35_q27": (
        ["cnm_245", "cnm_139", "cnm_334", "cnm_332"],
        "1v1推荐#2精修：等边三角形60°旋转手拉手全等，同步补标共顶点等边旋转特征 cnm_332",
    ),
    "sliced_rj_24_10a_t5_q4": (
        ["cnm_257", "cnm_244", "cnm_245"],
        "1v1推荐#6消噪：半圆绕B旋转45°求阴影面积，清除词表误标 cnm_222(一元二次方程公式法)",
    ),
    "sliced_rj_24_10a_t2_q2": (
        ["cnm_257", "cnm_187", "cnm_174"],
        "1v1推荐#8消噪：等腰Rt△斜边中点画弧求阴影面积，清除误标 cnm_127(尺规作图)并补 cnm_187/174",
    ),
    "sliced_wp1g_beijing_9a_final_exams_f4fb3117_q04": (
        ["cnm_238", "cnm_237"],
        "期中拆解#1精修：反比例函数图象上三点比大小，移除非考查项 cnm_240(待定系数法)",
    ),
    "sliced_wp1i_beijing_9a_midterm_twopart_2e4b44e2_q21": (
        ["cnm_241", "cnm_240", "cnm_238", "cnm_205"],
        "期中拆解#4精修：一次与反比例交点求参、联立及不等式范围，补齐待定系数法 cnm_240/205",
    ),
    "sliced_wp1g_beijing_9a_final_exams_e84359e0_q14": (
        ["cnm_236", "cnm_233", "cnm_231", "cnm_235"],
        "期中拆解#7精修：推铅球抛物线最高点建系求顶点式解析式，补齐 cnm_233/231",
    ),
    "sliced_wp1g_beijing_9a_final_exams_b799e8ca_q15": (
        ["cnm_245", "cnm_244", "cnm_137", "cnm_115"],
        "期中拆解#13精修：旋转构造等腰三角形与三点共线导角，补齐核心技能 cnm_245(旋转的性质)",
    ),
    "sliced_rj_18_4a_t9_v9_1": (
        ["cnm_187", "cnm_137", "cnm_139", "cnm_113"],
        "期中拆解#15精修：等腰三线合一配斜边中线及60°等边三角形，补齐 cnm_137(等腰三角形性质)",
    ),
    "sliced_wp1g_beijing_9a_final_exams_492ce102_q14": (
        ["cnm_256", "cnm_245", "cnm_244", "cnm_174"],
        "期中拆解#17精修：坐标系点绕原点旋转轨迹弧长计算，补齐 cnm_244/174",
    ),
}

# 批次 B：全部 70 道当前 v3 活跃池空技能题精确补标（覆盖 62 道北京中考/一二模真题 + 8 道模拟/母题）
BATCH_B_EMPTY = {
    "mother_hb_p025": (["cnm_045", "cnm_046"], "人教七上积分赛问题：列一元一次方程解积分应用题"),
    "mother_hb_p128": (["cnm_205", "cnm_206"], "北师八上电动车剩余电量与路程一次函数实际应用"),
    "sliced_10yr_p190_q5_sub2": (["cnm_207", "cnm_205", "cnm_097"], "2023丰台一模：一次函数与一元一次不等式含参取值范围"),
    "sliced_10yr_p193_q8_sub2": (["cnm_207", "cnm_205", "cnm_097"], "2023平谷一模：两一次函数大小比较转化为不等式求参"),
    "sliced_10yr_p19_q5_single": (["cnm_057"], "2016北京中考：量角器度量角的度数"),
    "sliced_10yr_p19_q6_single": (["cnm_059", "cnm_060"], "2023北京中考：直角叠合角的和差与余角计算"),
    "sliced_10yr_p201_q1_single": (["cnm_045", "cnm_047"], "2025北京中考：京燕风筝骨架比例关系列一元一次方程"),
    "sliced_10yr_p201_q2_single": (["cnm_045", "cnm_098"], "2024北京中考：国六排放标准百分比方程与不等式检验"),
    "sliced_10yr_p202_q3_single": (["cnm_045", "cnm_047"], "2023北京中考：对联装裱尺寸比例列方程求解"),
    "sliced_10yr_p206_q3_sub2": (["cnm_049", "cnm_098"], "2023朝阳一模：旅游团男女分住客房最优费用方案选择"),
    "sliced_10yr_p20_q8_single": (["cnm_063", "cnm_064"], "2024北京中考：相交线对顶角相等与垂直互余求角"),
    "sliced_10yr_p221_q7_sub1": (["cnm_049", "cnm_098"], "2023昌平二模：研学团两人间与三人间最省钱方案"),
    "sliced_10yr_p249_q4_sub1": (["cnm_198", "cnm_199"], "2022丰台二模：跳台滑雪水平距离与高度描点画函数图象"),
    "sliced_10yr_p249_q4_sub3": (["cnm_236", "cnm_235"], "2022丰台二模：跳台滑雪抛物线最高点最值比较"),
    "sliced_10yr_p259_q10_sub1": (["cnm_198", "cnm_199"], "2022大兴二模：滑雪距离与时间列表描点画函数图象"),
    "sliced_10yr_p259_q10_sub2": (["cnm_198", "cnm_195"], "2022大兴二模：由函数表格/图象读取对应函数值"),
    "sliced_10yr_p262_q3_single": (["cnm_236", "cnm_220"], "北京中考/模拟：抛物线顶点式实际应用直接开平方法求解"),
    "sliced_10yr_p280_q8_sub2": (["cnm_183", "cnm_140", "cnm_174"], "2022大兴一模：平行四边形中60°构造直角三角形与勾股求边"),
    "sliced_10yr_p365_q9_sub1": (["cnm_105", "cnm_106"], "2022顺义二模：多类课程成绩统计图表读取与分析"),
    "sliced_10yr_p367_q10_sub1": (["cnm_211"], "2022大兴二模：演讲比赛按权重50%/40%/10%计算加权平均数"),
    "sliced_10yr_p422_q1_sub1": (["cnm_253", "cnm_250"], "2022海淀一模：圆形舞台灯光照射视角与同弧圆周角相等"),
    "sliced_10yr_p443_q1_single": (["cnm_203", "cnm_198"], "北京模拟：线性费用关系式 y=1.4n-0.5 增量与均值辨析"),
    "sliced_10yr_p443_q2_single": (["cnm_198", "cnm_201"], "2023西城一模：设备检修费用总和函数关系式理解"),
    "sliced_10yr_p443_q3_sub2": (["cnm_237", "cnm_194"], "2023朝阳一模：耕地面积一定时人均面积与总人口反比例关系"),
    "sliced_10yr_p449_q10_single": (["cnm_199", "cnm_139"], "2023房山一模：等边三角形动点面积/周长随自变量变化函数图象"),
    "sliced_10yr_p465_q7_sub1": (["cnm_137", "cnm_124", "cnm_347"], "2025大兴二模：等腰直角三角形内嵌一线三等角导角与全等"),
    "sliced_10yr_p465_q7_sub3": (["cnm_137", "cnm_347", "cnm_272"], "2025大兴二模：等腰直角三角形一线三等角面积比推导"),
    "sliced_10yr_p474_q2_single": (["cnm_321", "cnm_049"], "2024北京中考：联欢会节目彩排顺序与候场总时间最优统筹"),
    "sliced_10yr_p475_q4_sub1": (["cnm_321", "cnm_098"], "2022北京中考：包裹装运重量限制下的枚举组合优化"),
    "sliced_10yr_p475_q4_sub2": (["cnm_321", "cnm_098"], "2022北京中考：包裹装运Ⅱ号产品总重分类比较"),
    "sliced_10yr_p477_q6_single": (["cnm_321"], "2020北京中考：剧场第一排相邻选座逻辑推理与最优化"),
    "sliced_10yr_p479_q8_single": (["cnm_199", "cnm_321"], "2018北京中考：多维排名坐标系散点图表信息读取"),
    "sliced_10yr_p485_q4_single": (["cnm_321"], "2022朝阳一模：节目演出表互斥约束逻辑推理排序"),
    "sliced_10yr_p487_q6_single": (["cnm_321", "cnm_083", "cnm_049"], "2022石景山一模：坐标工地吨千米数最小运输路线规划"),
    "sliced_10yr_p490_q8_single": (["cnm_091", "cnm_028"], "2022房山一模：两种树苗成活率列方程组与代数式表示"),
    "sliced_10yr_p496_q1_sub1": (["cnm_321", "cnm_045"], "2022海淀二模：卡牌组合总数统计与人数计算"),
    "sliced_10yr_p499_q4_single": (["cnm_321", "cnm_030"], "2022朝阳二模：围棋棋盘黑子围白子最值构造规律探究"),
    "sliced_10yr_p503_q8_sub1": (["cnm_091", "cnm_049"], "2022密云二模：两家图文社收费标准列二元一次方程组求解"),
    "sliced_10yr_p505_q11_single": (["cnm_321"], "2022门头沟二模：扫雷游戏数字约束逻辑推理"),
    "sliced_10yr_p511_q3_sub1": (["cnm_051", "cnm_321"], "2023东城一模：骰子相对面和为7翻滚空间推理"),
    "sliced_10yr_p511_q3_sub2": (["cnm_051", "cnm_321"], "2023东城一模：骰子连续翻滚6次点数和规律推理"),
    "sliced_10yr_p519_q11_sub1": (["cnm_199", "cnm_321"], "2023延庆一模：溶解度随温度变化函数图象增减性读取"),
    "sliced_10yr_p519_q11_sub2": (["cnm_199", "cnm_321"], "2023延庆一模：函数图象交点两侧大小比较"),
    "sliced_10yr_p519_q11_sub3": (["cnm_199", "cnm_321"], "2023延庆一模：函数图象起点纵坐标范围读取"),
    "sliced_10yr_p524_q1_sub1": (["cnm_321", "cnm_049"], "2025海淀二模：生态农场多任务切换总耗时计算"),
    "sliced_10yr_p524_q1_sub2": (["cnm_321", "cnm_049"], "2025海淀二模：增加工人后多任务并行调度最短耗时"),
    "sliced_10yr_p525_q2_sub1": (["cnm_049", "cnm_321"], "2025西城二模：停车场分段计费时长区间查表计算"),
    "sliced_10yr_p525_q2_sub2": (["cnm_049", "cnm_098"], "2025西城二模：甲乙停车场费用比较列一元一次不等式"),
    "sliced_10yr_p526_q4_single": (["cnm_321", "cnm_049"], "2025丰台二模：双工序零件流水线加工最短时间统筹"),
    "sliced_10yr_p531_q8_sub1": (["cnm_321", "cnm_049"], "2025门头沟二模：单配送员延迟赔付总时间计算"),
    "sliced_10yr_p531_q8_sub2": (["cnm_321", "cnm_049"], "2025门头沟二模：最优配送排序最小延迟时间计算"),
    "sliced_10yr_p532_q10_sub1": (["cnm_098", "cnm_321"], "2025昌平二模：木材切割机使用次数列不等式取整"),
    "sliced_10yr_p580_q13_sub3": (["cnm_232", "cnm_231"], "2022平谷二模：抛物线三点纵坐标大小关系与对称轴范围"),
    "sliced_10yr_p631_q8_sub1": (["cnm_127", "cnm_064"], "2023平谷一模：依几何题意补全垂线与中点图形"),
    "sliced_10yr_p631_q8_sub2": (["cnm_116", "cnm_063"], "2023平谷一模：直角三角形两锐角互余与对顶角导角证明"),
    "sliced_10yr_p81_q2_single": (["cnm_080", "cnm_164", "cnm_277"], "2024北京中考：实数混合运算（零指数/绝对值/特殊三角函数）"),
    "sliced_10yr_p85_q7_single": (["cnm_080", "cnm_164", "cnm_277"], "2022通州一模：实数与特殊角三角函数混合计算"),
    "sliced_10yr_p88_q1_single": (["cnm_080", "cnm_164", "cnm_277"], "2022海淀二模：实数、负指数幂与特殊三角函数混合计算"),
    "sliced_10yr_p89_q4_single": (["cnm_080", "cnm_164", "cnm_277"], "2022朝阳二模：实数与二次根式混合计算"),
    "sliced_10yr_p89_q7_single": (["cnm_080", "cnm_164", "cnm_277"], "2022平谷二模：实数、零指数幂与特殊角三角函数混合计算"),
    "sliced_10yr_p8_q19_single": (["cnm_156", "cnm_157"], "2017北京中考：分式有意义的条件（分母不为0）"),
    "sliced_10yr_p99_q9_single": (["cnm_029", "cnm_145"], "2022大兴一模：整式乘法化简与整体代入求代数式的值"),
    "sliced_10yr_p9_q23_single": (["cnm_161", "cnm_029"], "2016北京中考：分式混合运算化简与整体代入求值"),
    "sliced_bjzk_2019_q25": (["cnm_205", "cnm_202", "cnm_207"], "2019北京中考第25题：一次函数解析式、交点与不等式综合"),
    "sliced_t05_ex15_single": (["cnm_161", "cnm_160"], "河南模拟：三个分式任选组合化简运算"),
    "sliced_t05_ex16_sub1": (["cnm_029", "cnm_020"], "河北模拟：新定义运算代入求代数式值"),
    "sliced_t05_ex16_sub2": (["cnm_043", "cnm_029"], "河北模拟：新定义运算转化为一元一次方程求解"),
    "sliced_t09_ex11_sub1": (["cnm_045", "cnm_048"], "洛阳二模：牡丹瓷盘批发价列一元一次方程应用题"),
    "sliced_t09_ex15_sub1": (["cnm_091", "cnm_092"], "驻马店二模：采购两种生产设备列二元一次方程组"),
    "sliced_t09_ex9_sub1": (["cnm_205", "cnm_206"], "榆阳区模拟：租书卡与会员卡费用一次函数解析式求解"),
}

# 批次 C：期中 5 个稀疏模型技能定向追加（每项推升至 ≥5 题 solid）
BATCH_C_ADD = {
    # cnm_332: 识别共顶点等腰或等边三角形旋转特征（当前3 + batchA的xc_35_q27 + 下列5题 = 9题）
    "sliced_t10_ex10_sub1": (["cnm_332"], "共顶点等腰△CAB绕点C旋转α手拉手，补标 cnm_332"),
    "sliced_t10_ex10_sub2": (["cnm_332", "cnm_335"], "共顶点等腰旋转手拉手及对应线段夹角关系，补标 cnm_332/335"),
    "sliced_t10_ex11_sub1": (["cnm_332", "cnm_335"], "等腰△ABC旋转α手拉手及60°夹角探究，补标 cnm_332/335"),
    "sliced_t18_m2_sub1": (["cnm_332", "cnm_335"], "等边△ABC内点绕A旋转60°手拉手证BD=CE与夹角，补标 cnm_332/335"),
    "sliced_t10_ex15_sub1": (["cnm_332"], "动点旋转60°构造共顶点等边手拉手，补标 cnm_332"),
    # cnm_333: 识别共顶点等腰直角三角形产生全等（当前1 + 下列5题 = 6题）
    "sliced_t17_ex4_single": (["cnm_333"], "正方形与共顶点等腰Rt△EBF手拉手全等证AF=CE，补标 cnm_333"),
    "sliced_t18_m4_sub2": (["cnm_333", "cnm_335"], "等腰Rt△ABC绕A旋转90°共顶点全等与垂直夹角，补标 cnm_333/335"),
    "sliced_t18_ex10_sub1": (["cnm_333", "cnm_335"], "等腰Rt△ABC外作正方形CDEF共顶点全等与垂直夹角，补标 cnm_333/335"),
    "sliced_10yr_p637_q11_sub2": (["cnm_333"], "2023延庆一模：等腰Rt△ABC绕C旋转90°共顶点手拉手全等，补标 cnm_333"),
    "sliced_t10_ex21_sub1": (["cnm_333", "cnm_335"], "等腰Rt△ABC绕A旋转90°共顶点全等与线段位置关系，补标 cnm_333/335"),
    # cnm_367: 构造相似三角形转化阿氏圆线段比例（当前1 + wp1k的1题 + 下列3题 = 5题 solid）
    "sliced_mc_hbg_e3_1": (["cnm_367"], "阿氏圆经典题：Rt△旋转定圆构造母子相似转化带系数线段和，补标 cnm_367"),
    "sliced_mc_hbg_v3_1": (["cnm_367"], "抛物线背景阿氏圆构造相似转化线段比例最值，补标 cnm_367"),
    "sliced_mc_hbg_v3_2": (["cnm_367"], "坐标系定角135°隐圆+2PD+PB阿氏圆相似转化最值，补标 cnm_367"),
    # cnm_369: 隐形圆与切线长定理结合的极值分析（当前1 + 下列5题 = 6题 solid）
    "sliced_10yr_p647_q1_sub1": (["cnm_369"], "2025北京中考28题：圆外点最大关联角度由两条切线长/相切边界决定，补标 cnm_369"),
    "sliced_10yr_p703_q8_sub2": (["cnm_369"], "2022大兴一模28题：动直线绕点旋转与圆相切临界极值，补标 cnm_369"),
    "sliced_mc_yy_q15": (["cnm_369"], "隐圆综合压轴：结合切线临界条件求动点极值，补标 cnm_369"),
    "sliced_bjzk_2018_q28": (["cnm_369"], "2018北京中考28题：新定义隐圆与相切临界极值分析，补标 cnm_369"),
    "sliced_bjzk_2023_q28": (["cnm_369"], "2023北京中考28题：单位圆新定义相切临界与轨迹极值分析，补标 cnm_369"),
}


def main() -> int:
    v3 = json.loads(V3_PATH.read_text(encoding="utf-8"))
    by_id = {q["id"]: q for q in v3["items"]}
    topics_raw = json.loads(TOPICS_PATH.read_text(encoding="utf-8"))
    valid_tids = {t["id"] for t in (topics_raw["topics"] if isinstance(topics_raw, dict) else topics_raw)}

    # 校验当前所有空技能活跃题都已纳入 BATCH_B_EMPTY
    actual_empty = {
        q["id"]
        for q in v3["items"]
        if q.get("status") in ("usable", "verified") and not (q.get("labels", {}).get("skills") or [])
    }
    missing_empty = actual_empty - set(BATCH_B_EMPTY.keys())
    if missing_empty:
        raise SystemExit(f"[FAIL] 仍有未覆盖的空技能活跃题: {sorted(missing_empty)}")

    merged = {}  # id -> (new_skills, reasons_list)

    for qid, (sks, reason) in BATCH_A_REPLACE.items():
        if qid not in by_id:
            raise SystemExit(f"[FAIL] BATCH_A id 不存在: {qid}")
        merged[qid] = (list(dict.fromkeys(sks)), [f"[BatchA] {reason}"])

    for qid, (sks, reason) in BATCH_B_EMPTY.items():
        if qid not in by_id:
            raise SystemExit(f"[FAIL] BATCH_B id 不存在: {qid}")
        if qid in merged:
            raise SystemExit(f"[FAIL] BATCH_A 与 BATCH_B ID 冲突: {qid}")
        merged[qid] = (list(dict.fromkeys(sks)), [f"[BatchB] {reason}"])

    for qid, (add_sks, reason) in BATCH_C_ADD.items():
        if qid not in by_id:
            raise SystemExit(f"[FAIL] BATCH_C id 不存在: {qid}")
        if qid in merged:
            base_sks, reasons = merged[qid]
            new_sks = list(dict.fromkeys(base_sks + list(add_sks)))
            reasons.append(f"[BatchC] {reason}")
            merged[qid] = (new_sks, reasons)
        else:
            cur_sks = list(by_id[qid]["labels"]["skills"])
            new_sks = list(dict.fromkeys(cur_sks + list(add_sks)))
            merged[qid] = (new_sks, [f"[BatchC] {reason}"])

    labels_list = []
    for qid in sorted(merged.keys()):
        new_sks, reasons = merged[qid]
        bad = [s for s in new_sks if s not in valid_tids]
        if bad:
            raise SystemExit(f"[FAIL] {qid} 含无效技能 ID: {bad}")
        cur_sks = list(by_id[qid]["labels"]["skills"])
        labels_list.append({
            "id": qid,
            "requires_skills_before": cur_sks,
            "set": {
                "skills": new_sks,
                "skill_source": "curated",
            },
            "evidence": {
                "reason": "；".join(reasons),
            },
        })

    doc = {
        "wp": "WP6f",
        "title": "P0-P2治理成果转化：10道关联低置信题消噪 + 70道空技能题全量清零 + 期中5稀疏模型技能补强",
        "generated_by": "scripts/build_wp6f_governance_enrichment.py",
        "summary": {
            "total_entries": len(labels_list),
            "batch_a_curated_fixes": len(BATCH_A_REPLACE),
            "batch_b_empty_cleared": len(BATCH_B_EMPTY),
            "batch_c_sparse_enriched": len(BATCH_C_ADD),
        },
        "labels": labels_list,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(
        f"[PASS] 生成 {OUT_PATH}：总计 {len(labels_list)} 条"
        f"（BatchA={len(BATCH_A_REPLACE)}, BatchB={len(BATCH_B_EMPTY)}, BatchC={len(BATCH_C_ADD)}）"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
