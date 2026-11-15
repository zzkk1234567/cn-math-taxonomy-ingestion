# -*- coding: utf-8 -*-
"""
exam_profile.py
全国卷与各省市中考数学卷型分值与实战时间策略配置器 (ExamProfileConfig)。

内置三大主流中考卷型：
1. beijing_100: 北京中考数学 (100分制, 120分钟: 选填40m + 中档30m + 压轴35m + 复查15m)
2. national_120: 全国主流中考 (120分制, 120分钟: 选填45m + 中档35m + 压轴30m + 复查10m)
3. provinces_150: 华东及大省中考 (150分制, 120分钟: 选填45m + 中档40m + 压轴25m + 复查10m)
"""

from typing import Dict, List, Any, Optional


class ExamProfileConfig:
    """中考卷型分值与实战配时策略配置"""

    PROFILES: Dict[str, Dict[str, Any]] = {
        "beijing_100": {
            "id": "beijing_100",
            "name": "北京中考数学标准卷型 (100分制)",
            "total_score": 100,
            "total_minutes": 120,
            "score_structure": [
                {"section": "选择题 (1-8题)", "count": 8, "score_per": 2, "subtotal": 16},
                {"section": "填空题 (9-16题)", "count": 8, "score_per": 2, "subtotal": 16},
                {"section": "解答题中档题 (17-23题)", "count": 7, "score_per": "6-8", "subtotal": 50},
                {"section": "压轴综合大题 (24-25题/27-28题)", "count": 2, "score_per": "9-10", "subtotal": 18},
            ],
            "time_strategy": [
                {
                    "stage": "第一阶段：快速起跑",
                    "scope": "选择题 (1-8) + 填空题 (9-16)",
                    "target_time": "≤ 40 分钟",
                    "pace": "基础题 1-1.5m/题<br>中档题 2-2.5m/题<br>选填压轴 ≤ 4m/题",
                    "strategy": "【3分钟卡题熔断】：任何选填题读题+草稿运算超 3 分钟无明确思路，必须果断打问号标记跳过，严防后方解答题大题时间被挤压！"
                },
                {
                    "stage": "第二阶段：主阵地巩固",
                    "scope": "解答题中档题 (17-23 题)",
                    "target_time": "≤ 30 分钟",
                    "pace": "4-5m / 题",
                    "strategy": "步骤工整、代数演算不跳步，抓满分率；牢记“分步给分”，遇到小问卡壳先写已知转化与公式。"
                },
                {
                    "stage": "第三阶段：攻坚冲顶",
                    "scope": "压轴综合大题 (24-25 题)",
                    "target_time": "≤ 35 分钟",
                    "pace": "第(1)问 3m<br>第(2)问 12m<br>第(3)问 15m",
                    "strategy": "压轴题第(1)问坚决拿满分；第(2)问踩满模型分；第(3)问遇动点多解先写出特殊位置分类与猜想结论争取得分点。"
                },
                {
                    "stage": "第四阶段：复盘保分",
                    "scope": "全卷系统核查与涂卡复验",
                    "target_time": "≥ 15 分钟",
                    "pace": "全卷地毯式扫描",
                    "strategy": "对照下方《考前 5 分钟 A 类计算高发区专项核查清单》重点复验选填与解答题前两道。"
                }
            ],
            "baseline_banner": "中考数学高分选手的胜负手往往不是压轴题能不能完全做出来，而是前 100 分的基础与中档运算是否“零失误”！"
        },

        "national_120": {
            "id": "national_120",
            "name": "全国主流中考数学标准卷型 (120分制)",
            "total_score": 120,
            "total_minutes": 120,
            "score_structure": [
                {"section": "选择题 (1-10题)", "count": 10, "score_per": 3, "subtotal": 30},
                {"section": "填空题 (11-16题)", "count": 6, "score_per": 3, "subtotal": 18},
                {"section": "解答题中档题 (17-22题)", "count": 6, "score_per": "8-9", "subtotal": 52},
                {"section": "压轴综合大题 (23-24题)", "count": 2, "score_per": "10", "subtotal": 20},
            ],
            "time_strategy": [
                {
                    "stage": "第一阶段：快速起跑",
                    "scope": "选择题 (1-10) + 填空题 (11-16)",
                    "target_time": "≤ 45 分钟",
                    "pace": "基础题 1.5-2m/题<br>中档题 2.5-3m/题<br>选填压轴 ≤ 4m/题",
                    "strategy": "【3分钟卡题熔断】：单题思考超 3 分钟立刻标记跳过，保住 48 分选填基本盘！"
                },
                {
                    "stage": "第二阶段：主阵地巩固",
                    "scope": "解答题中档题 (17-22 题)",
                    "target_time": "≤ 35 分钟",
                    "pace": "5-6m / 题",
                    "strategy": "计算不跳步，分式方程严密检验增根，几何证明标清定理依据，锁定 52 分主干分值。"
                },
                {
                    "stage": "第三阶段：攻坚冲顶",
                    "scope": "压轴综合大题 (23-24 题)",
                    "target_time": "≤ 30 分钟",
                    "pace": "第(1)问 3m<br>第(2)问 10m<br>第(3)问 14m",
                    "strategy": "第(1)问必得，第(2)问深挖几何旋转或二次函数顶点对称性，第(3)问分类写全拿步骤分。"
                },
                {
                    "stage": "第四阶段：复盘保分",
                    "scope": "全卷系统核查与填涂答题卡",
                    "target_time": "≥ 10 分钟",
                    "pace": "全卷快速复验",
                    "strategy": "对照《A 类计算核查清单》重点复核负号去括号与二次项系数非零设定。"
                }
            ],
            "baseline_banner": "全国卷 120 分制下，胜负手是前 100-105 分的基础与中档运算是否“零失误”！"
        },

        "provinces_150": {
            "id": "provinces_150",
            "name": "华东及大省中考数学标准卷型 (150分制)",
            "total_score": 150,
            "total_minutes": 120,
            "score_structure": [
                {"section": "选择题 (1-10题)", "count": 10, "score_per": 4, "subtotal": 40},
                {"section": "填空题 (11-16题)", "count": 6, "score_per": 4, "subtotal": 24},
                {"section": "解答题中档题 (17-22题)", "count": 6, "score_per": "10", "subtotal": 60},
                {"section": "压轴综合大题 (23-25题)", "count": 3, "score_per": "8-10", "subtotal": 26},
            ],
            "time_strategy": [
                {
                    "stage": "第一阶段：快速起跑",
                    "scope": "选择题 (1-10) + 填空题 (11-16)",
                    "target_time": "≤ 45 分钟",
                    "pace": "基础题 2m/题<br>中档题 2.5-3m/题<br>选填压轴 ≤ 4.5m/题",
                    "strategy": "【3分钟卡题熔断】：16道选填单题分值高达4分，遇阻超 3 分钟必须标记跳过，确保 64 分及格底线。"
                },
                {
                    "stage": "第二阶段：主阵地巩固",
                    "scope": "解答题中档题 (17-22 题)",
                    "target_time": "≤ 40 分钟",
                    "pace": "6-7m / 题",
                    "strategy": "60 分中档解答大题为大省拉分核心，书写规范完整，几何画图辅助线用虚线，严防步骤丢分。"
                },
                {
                    "stage": "第三阶段：攻坚冲顶",
                    "scope": "压轴综合大题 (23-25 题)",
                    "target_time": "≤ 25 分钟",
                    "pace": "第(1)问 2m<br>第(2)问 8m<br>第(3)问 12m",
                    "strategy": "两道压轴大题均优先做稳第(1)小问与基础几何模型小问，攻坚第(2)问，第(3)问写出判定逻辑。"
                },
                {
                    "stage": "第四阶段：复盘保分",
                    "scope": "全卷规范复验与涂卡终检",
                    "target_time": "≥ 10 分钟",
                    "pace": "重点题目复核",
                    "strategy": "针对 150 分大卷，重点核查前 125 分基础与中档计算，坚决消除草稿誊抄与正负号失误。"
                }
            ],
            "baseline_banner": "大省 150 分制下，核心得分盘是前 125 分的基础与中档运算是否“零失误”！"
        }
    }

    def __init__(self, profile_id: str = "beijing_100"):
        pid = profile_id.lower() if profile_id else "beijing_100"
        if pid not in self.PROFILES:
            # 兼容别名
            if "120" in pid or "national" in pid:
                pid = "national_120"
            elif "150" in pid or "province" in pid or "east" in pid:
                pid = "provinces_150"
            else:
                pid = "beijing_100"
        self.profile_id = pid
        self.config = self.PROFILES[pid]

    @classmethod
    def get_supported_profiles(cls) -> List[Dict[str, Any]]:
        return [
            {
                "id": k,
                "name": v["name"],
                "total_score": v["total_score"],
                "total_minutes": v["total_minutes"]
            }
            for k, v in cls.PROFILES.items()
        ]

    def render_header_sections(self) -> List[str]:
        """动态生成中考数学全真模拟实战时间分配卡与 A 类计算核查清单"""
        c = self.config
        lines = [
            f"### ⏱️ 【中考数学全真模拟实战时间分配与熔断策略卡 - {c['name']}】",
            f"> 📌 **核心作战原则**：总分 **{c['total_score']} 分**，考试时间 **{c['total_minutes']} 分钟**。中考考查的是“单位时间内的有效得分率”，绝非“与个别难题死磕到底”。严格执行四阶段配时与 3 分钟熔断机制！",
            "",
            "#### 📊 【卷型分值结构分布表】",
            "| 题型模块 | 题目数量 | 单题分值 | 模块小计 | 目标保底得分率 |",
            "|:---|:---:|:---:|:---:|:---:|",
        ]

        for s in c["score_structure"]:
            lines.append(f"| {s['section']} | {s['count']} 题 | {s['score_per']} 分 | **{s['subtotal']} 分** | ≥ 90% |")
        lines.append(f"| **全卷总计** | **{sum(s['count'] for s in c['score_structure'])} 题** | — | **{c['total_score']} 分** | 100% |")
        lines.append("")

        lines.extend([
            "#### ⏳ 【实战四大阶段时间分配与 3 分钟熔断机制】",
            "| 阶段分区 | 题型与题号范围 | 推荐目标限时 | 每题建议配时 | 关键防守策略与 3 分钟熔断机制 |",
            "|:---|:---|:---:|:---:|:---|",
        ])

        for t in c["time_strategy"]:
            lines.append(f"| **{t['stage']}** | {t['scope']} | **{t['target_time']}** | {t['pace']} | {t['strategy']} |")

        lines.extend([
            "",
            "---",
            "",
            f"### 🚨 【考前 5 分钟 A 类计算高发区专项核查清单】（防非智力失分底线）",
            f"> ⚠️ **考场血泪教训**：{c['baseline_banner']}交卷前必查以下 6 项：",
            "",
            "1. **去括号与负号分配法则**：",
            "   - 🔍 **核查点**：括号前为负号（例如 $-(ax+b)$ 或 $-2(3x-1)$）时，去括号后括号内**每一项**必须全面变号！常错断点：漏变第二项符号（如误写为 $-6x-2$）。",
            "2. **分式方程去分母防漏乘常数项**：",
            "   - 🔍 **核查点**：方程两边同乘以最简公分母时，**不含分母的独立整数/常数项严禁漏乘公分母**！解答题末尾必须明确书写“检验：当 $x=...$ 时最简公分母不为 0，原方程的解为...”检验闭环。",
            "3. **二次函数与一元二次方程二次项系数非零**：",
            "   - 🔍 **核查点**：题干提及“二次函数 $y=ax^2+bx+c$”或“一元二次方程”且二次项系数含字母参变量时，**切记立刻在草稿纸写下 $a \\ne 0$** 并计入定义域；若讨论方程根的个数，同步核算判别式 $\\Delta \\ge 0$。",
            "4. **根的判别式与求根公式负负得正运算**：",
            "   - 🔍 **核查点**：计算 $\\Delta = b^2 - 4ac$ 时，若 $c$ 为负数，$-4ac$ 必为正数（负负得正）；求根公式分母为 $2a$ 绝不能手滑写成 2！",
            "5. **算术平方根与开平方的符号与非负性**：",
            "   - 🔍 **核查点**：直接开平方求解 $(x+m)^2 = n$ 时，右侧必有 $\\pm\\sqrt{n}$ 双根；但在几何实际问题或线段长度计算中，必须明确写出“因线段长度大于0，舍去负根”。",
            "6. **待定系数法反比例系数 $k$ 的象限符号与面积绝对值**：",
            "   - 🔍 **核查点**：双曲线分支位于第二、四象限时必须确认 $k < 0$；利用 $k$ 计算三角形或矩形面积时，$S = \\frac{1}{2}|k|$ 必须带绝对值，切忌出现负面积。",
            "",
            "---",
            ""
        ])

        return lines
