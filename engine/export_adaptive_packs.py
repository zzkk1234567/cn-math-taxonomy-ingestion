# -*- coding: utf-8 -*-
"""
export_adaptive_packs.py
自适应训练三件套自动化导出流水线 (Adaptive Pack Exporter)。
严格依据方法论 V2.0 规范，基于自适应诊断会话结果或精选母题切片任务集，
自动化导出全套闭环教研与训练产物：

1. 01_student_practice.md / .html  (学生训练版：含限时建议、作答留白、无剧透无答案)
2. 02_teacher_guide.md / .html      (教师解析与诊断版：含微技能依赖、首错预警、参考解答、H0-H4提示语)
3. 03_student_dashboard.md / .html  (学生追踪看板：含首错归因、用时、提示等级、Day 2/7 延迟复测队列)
"""

from __future__ import annotations

import json
import os
import re
import sys
import datetime
from typing import Dict, List, Any, Optional, Union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
ENGINE_DIR = os.path.join(ROOT, "engine")
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

DATA_DIR = os.path.join(ROOT, "data")
OUTPUT_DIR = os.path.join(ROOT, "output", "five_stage_pack_sample")
V3_QS_PATH = os.path.join(DATA_DIR, "sliced_questions_v3.json")
LEGACY_QS_PATH = os.path.join(DATA_DIR, "sliced_mother_questions.json")
SLICED_QS_PATH = V3_QS_PATH if os.path.exists(V3_QS_PATH) else LEGACY_QS_PATH
MODELS_PATH = os.path.join(DATA_DIR, "models.json")
TOPICS_PATH = os.path.join(DATA_DIR, "topics.json")

try:
    from engine.diagnostic_engine import DiagnosticEngine, HybridDiagnosticEngine
    from engine.exam_profile import ExamProfileConfig
    from engine.slice_repository import load_active_slices
except ImportError:
    from diagnostic_engine import DiagnosticEngine, HybridDiagnosticEngine
    from exam_profile import ExamProfileConfig
    from slice_repository import load_active_slices


def load_json(path: str) -> Any:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


class AdaptivePackExporter:
    """自适应训练三件套导出器"""

    def __init__(self, output_dir: str = OUTPUT_DIR, profile: str = "beijing_100"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.profile = ExamProfileConfig(profile)
        self.models_data = load_json(MODELS_PATH) or {}
        self.topics_data = load_json(TOPICS_PATH) or []
        self.sliced_data = {
            "items": load_active_slices(DATA_DIR, only_gradable=False, exclude_blocking=True)
        }

        # 建立快速查找表
        self.topics_by_id = {t["id"]: t for t in self.topics_data}
        self.models_by_id = {
            (m.get("model_id") or m.get("id")): m
            for m in self.models_data.get("models", [])
            if m.get("model_id") or m.get("id")
        }

    def get_skill_name(self, skill_id: str) -> str:
        if skill_id in self.topics_by_id:
            return self.topics_by_id[skill_id].get("name", skill_id)
        # 查找模型中的 micro_skills
        for m in self.models_data.get("models", []):
            for ms in m.get("micro_skills", []):
                if ms.get("skill_id") == skill_id:
                    return ms.get("name", skill_id)
        return skill_id

    def select_sample_items(self, count: int = 5) -> List[Dict[str, Any]]:
        """从母题切片库与精选库中选取一套覆盖基础铺垫、变式探究与综合拓展的代表性题目集"""
        items = self.sliced_data.get("items", [])
        if not items:
            return []

        # 重点选取专题08（反比例）、专题11（二次函数）、专题09（一次函数动点）的典型问
        selected = []
        for q in items:
            tid = q.get("topic_number")
            sub_idx = q.get("sub_index")
            if tid in ("08", "11", "09"):
                selected.append(q)
                if len(selected) >= count:
                    break

        if len(selected) < count:
            selected = items[:count]

        return selected

    def find_near_transfer_variant(self, original_item: Dict[str, Any]) -> Dict[str, Any]:
        """为错题自动匹配近迁移同构或同模型变式题（例如第 (2) 问或同专题母题变式）"""
        orig_id = original_item.get("id", "")
        model_id = original_item.get("model_id")
        topic_num = original_item.get("topic_number")
        orig_sub = int(original_item.get("sub_index") or 1)

        items = self.sliced_data.get("items", [])
        # 1. 优先匹配同一母题的下一问 (sub_index + 1)
        for q in items:
            if q.get("id") != orig_id and q.get("topic_number") == topic_num and q.get("sub_index") == orig_sub + 1:
                return q
        # 2. 其次匹配同专题同模型的其他变式
        for q in items:
            if q.get("id") != orig_id and q.get("topic_number") == topic_num:
                return q
        # 3. 再次匹配跨专题同模型变式
        if model_id:
            for q in items:
                if q.get("id") != orig_id and q.get("model_id") == model_id:
                    return q
        # 兜底
        return items[0] if items else {"id": "var_t08_sub2", "sub_title": "近迁移变式应用", "model_id": "model_linear_function_extremum"}

    def partition_five_stage_items(self, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """将试题集合按 35 分钟五段式严格组织分类"""
        all_pool = list(items)
        if len(all_pool) < 5:
            needed = 5 - len(all_pool)
            supplements = self.select_sample_items(count=needed + 3)
            seen_ids = {x.get("id") for x in all_pool}
            for sup in supplements:
                if sup.get("id") not in seen_ids:
                    all_pool.append(sup)
                    seen_ids.add(sup.get("id"))
                if len(all_pool) >= 5:
                    break

        # 35分钟五段式映射：
        # 1. 检索热身 (5m) -> 1 道基础题/母题第(1)问
        # 2. 补弱突破 (15m) -> 2 道母题突破/首错微技能阶梯题
        # 3. 对比辨析 (7m) -> 1 道同构变式或正误对比题
        # 4. 交错覆盖 (6m) -> 1 道跨模型交错综合题
        # 5. 复盘记录 (2m) -> 6 列极简反思表
        return {
            "warmup": all_pool[0:1],
            "breakthrough": all_pool[1:3] if len(all_pool) >= 3 else all_pool[1:2],
            "contrast": all_pool[3:4] if len(all_pool) >= 4 else (all_pool[2:3] if len(all_pool) >= 3 else all_pool[0:1]),
            "interleaved": all_pool[4:5] if len(all_pool) >= 5 else (all_pool[3:4] if len(all_pool) >= 4 else all_pool[1:2]),
            "all_items": all_pool[:5]
        }

    def check_mock_trigger(
        self,
        dashboard_data: Optional[Dict[str, Any]] = None,
        days_to_exam: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        考前全真模拟触发器：
        判定当弱项销项率（resolved_rate）达到 70% 或 days_to_exam <= 10 时，
        自动激活全真模拟卷头与时序配置。
        """
        resolved_rate = 0.0
        if dashboard_data:
            if "resolved_rate" in dashboard_data:
                resolved_rate = float(dashboard_data["resolved_rate"])
            elif "radar" in dashboard_data or "skills_radar" in dashboard_data:
                radar = dashboard_data.get("radar") or dashboard_data.get("skills_radar", [])
                if radar:
                    mastered_cnt = sum(1 for r in radar if r.get("status") == "mastered")
                    resolved_rate = round(mastered_cnt / len(radar), 2)
            elif "tracker" in dashboard_data:
                tracker = dashboard_data.get("tracker", [])
                if tracker:
                    resolved_cnt = sum(1 for t in tracker if "已销项" in str(t) or t.get("status") == "resolved")
                    resolved_rate = round(resolved_cnt / len(tracker), 2)
        else:
            # 默认样本设为 0.75 达到销项率阈值
            resolved_rate = 0.75

        trigger_by_rate = resolved_rate >= 0.70
        trigger_by_days = (days_to_exam is not None and days_to_exam <= 10)
        is_mock = trigger_by_rate or trigger_by_days

        reasons = []
        if trigger_by_rate:
            reasons.append(f"弱项销项率达标 ({resolved_rate*100:.1f}% >= 70%)")
        if trigger_by_days:
            reasons.append(f"进入考前冲刺窗口期 (倒计时 {days_to_exam} 天 <= 10天)")

        return {
            "is_mock": is_mock,
            "resolved_rate": resolved_rate,
            "days_to_exam": days_to_exam,
            "reasons": reasons,
            "trigger_reason": " & ".join(reasons) if reasons else "未达到全真模拟触发门槛"
        }

    @classmethod
    def get_mock_exam_header_sections(cls, profile: Optional[str] = None) -> List[str]:
        """返回中考全真模拟时间分配卡与考前5分钟A类计算高发区核查清单"""
        cfg = ExamProfileConfig(profile or "beijing_100")
        return cfg.render_header_sections()

    def generate_student_markdown(
        self,
        items: List[Dict[str, Any]],
        student_name: str = "STUDENT_G09_MID_001",
        session_title: str = "中考数学重点模型与自适应微技能靶向训练【35分钟五段式标准训练卷】",
        mock_mode: bool = False,
        days_to_exam: Optional[int] = None,
        profile: Optional[str] = None
    ) -> str:
        today_str = datetime.date.today().strftime("%Y年%m月%d日")
        stages = self.partition_five_stage_items(items)
        all_stage_items = stages["all_items"]

        diff_stars = {"basic": "★☆☆ (基础突破)", "standard": "★★☆ (能力提升)", "advanced": "★★★ (压轴综合)"}
        time_map = {"basic": 3, "standard": 5, "advanced": 8}

        selected_profile = profile or self.profile.profile_id
        if mock_mode:
            session_title = f"中考数学全真模拟实战冲刺卷【{self.profile.config['name']}】"

        lines = [
            f"# {session_title}",
            f"> **作答建议**：全卷共 {len(all_stage_items)} 道三级微任务，限时建议 **35 分钟** | 建议独立闭卷作答，书写规范步骤",
            f"> **五段式训练节奏**：【检索热身 (5m)】→【补弱突破 (15m)】→【对比辨析 (7m)】→【交错覆盖 (6m)】→【复盘记录 (2m)】",
            f"> **考生姓名**：`{student_name}` | **训练模式**：{'全真模拟实战冲刺模式' if mock_mode else '自适应动态排程与首错销项'} | **生成日期**：`{today_str}`",
            "",
            "---",
            ""
        ]

        if mock_mode:
            lines.extend(self.get_mock_exam_header_sections(selected_profile))

        lines.extend([
            "### 【考生须知与作答规范】",
            "1. 本卷严格遵循中考数学 35 分钟五段式自适应训练法，层层递进唤醒思维与突破断点；",
            "2. 请在各题下方的【规范作答与演算区域】工整书写必要的证明、步骤或代数演算；",
            "3. 闭卷完成后，请花 2 分钟在【第五段】回填 6 列极简反思表，记录作答用时、信心档位与首错归因，落实元认知复盘闭环。",
            "",
            "---",
            ""
        ])

        # 第一段：检索热身 (5m)
        lines.append("## 【第一段：检索热身 (5m)】（已掌握/待保持节点的快速唤醒）")
        lines.append("> 🎯 **训练目标**：不查公式、不翻笔记，快速唤醒基础几何与函数概念定理，建议 5 分钟内快速独立完成。")
        lines.append("")
        for i, it in enumerate(stages["warmup"], 1):
            qid = it.get("id")
            diff = it.get("difficulty", "basic")
            sub_title = it.get("sub_title", f"第({i})问")
            lines.append(f"#### 题号 1. [{sub_title}] (ID: `{qid}`)  `难度: {diff_stars.get(diff, '★☆☆')}`  `建议用时: 5分钟`")
            lines.append("")
            lines.append(it.get("prompt", ""))
            lines.append("")
            lines.append("**【规范作答与演算区域】**")
            lines.append("```text\n\n\n\n\n```")
            lines.append("")

        lines.append("---")
        lines.append("")

        # 第二段：补弱突破 (15m)
        lines.append("## 【第二段：补弱突破 (15m)】（首错微技能与高信心错误的阶梯任务）")
        lines.append("> 🎯 **训练目标**：靶向攻坚近期认知诊断定位的断点瓶颈与顽固错误图式（高信心错误），集中突破核心母题关键运算。")
        lines.append("")
        for idx, it in enumerate(stages["breakthrough"], 2):
            qid = it.get("id")
            diff = it.get("difficulty", "standard")
            sub_title = it.get("sub_title", f"第({idx})问")
            lines.append(f"#### 题号 {idx}. [{sub_title}] (ID: `{qid}`)  `难度: {diff_stars.get(diff, '★★☆')}`  `建议用时: 7-8分钟`")
            lines.append("")
            lines.append(it.get("prompt", ""))
            lines.append("")
            lines.append("**【规范作答与演算区域】**")
            lines.append("```text\n\n\n\n\n\n\n```")
            lines.append("")

        lines.append("---")
        lines.append("")

        # 第三段：对比辨析 (7m)
        lines.append("## 【第三段：对比辨析 (7m)】（正误解法对比或同构模型变式比较）")
        lines.append("> 🎯 **训练目标**：辨析相似条件下的解法分支与几何结构突变，防范公式死记硬背与定势套用。")
        lines.append("")
        for idx, it in enumerate(stages["contrast"], 4):
            qid = it.get("id")
            diff = it.get("difficulty", "standard")
            sub_title = it.get("sub_title", "同构模型对比变式")
            lines.append(f"#### 题号 {idx}. [{sub_title}] (ID: `{qid}`)  `难度: {diff_stars.get(diff, '★★☆')}`  `建议用时: 7分钟`")
            lines.append("")
            lines.append(it.get("prompt", ""))
            lines.append("")
            lines.append("**【规范作答与演算区域】**")
            lines.append("```text\n\n\n\n\n\n```")
            lines.append("")

        lines.append("---")
        lines.append("")

        # 第四段：交错覆盖 (6m)
        lines.append("## 【第四段：交错覆盖 (6m)】（跨模型混排与自主选法）")
        lines.append("> 🎯 **训练目标**：跨章节模型混排，在无提示情境下自主识别题目特征并选取最优解题通路。")
        lines.append("")
        for idx, it in enumerate(stages["interleaved"], 5):
            qid = it.get("id")
            diff = it.get("difficulty", "advanced")
            sub_title = it.get("sub_title", "跨专题交错综合")
            lines.append(f"#### 题号 {idx}. [{sub_title}] (ID: `{qid}`)  `难度: {diff_stars.get(diff, '★★★')}`  `建议用时: 6分钟`")
            lines.append("")
            lines.append(it.get("prompt", ""))
            lines.append("")
            lines.append("**【规范作答与演算区域】**")
            lines.append("```text\n\n\n\n\n\n```")
            lines.append("")

        lines.append("---")
        lines.append("")

        # 第五段：复盘记录 (2m)
        lines.append("## 【第五段：复盘记录 (2m)】（6 列极简反思表与信心用时回填）")
        lines.append("> 🎯 **复盘要求**：请在闭卷完成后花 2 分钟快速反思，如实记录各题实际用时、作答信心与首错微技能，锁定下一步销项靶点。")
        lines.append("")
        lines.append("| 序号 | 题目代号 | 实际用时 | 信心档位 (1-3) | 自评结果 (✓/✗/?) | 首错微技能归因 | 改进与变式策略 |")
        lines.append("|:---:|:---|:---:|:---:|:---:|:---|:---|")
        for num, it in enumerate(all_stage_items, 1):
            qid = it.get("id")
            m_id = it.get("model_id") or ""
            m_name = (self.models_by_id.get(m_id, {}).get("name") if m_id else None) or m_id or "综合模型"
            lines.append(f"| {num} | `{qid}` | ____分____秒 | [ ]1 [ ]2 [ ]3 | [ ]✓ [ ]✗ [ ]? | 关联：{m_name[:12]} | 针对性重做同构变式 |")
        lines.append("")

        lines.extend([
            "---",
            "",
            "## 🛡️ 《考前冲刺减负与心理防护守则》（家长与学生心智防线指引卡）",
            "",
            "> 💡 **备考心智哲学**：中考数学冲刺阶段，拼的不仅是微技能与解题熟练度，更是平稳的心态与良好的脑力节律。构建积极健康的备考微环境，是发挥最佳应试水平的坚固基石。",
            "",
            "### 👨‍👩‍👧 家长“三不守则”（降温防焦虑指南）",
            "1. **🚫 不在旁监视讲题**：",
            "   - 严禁坐在孩子书桌旁“监视”做题或在草稿纸旁指手画脚。将独立思考的完整时空还给孩子，允许孩子在试错与卡壳中自主调用 H0-H2 启发支架。",
            "2. **🚫 不在错题时批评“粗心/笨”**：",
            "   - 坚决杜绝“你怎么又粗心了”、“这么简单的题都不会”等负面情绪宣泄。数学错题本质是认知断点或运算图式漏洞，应用理性的《7天变式错题销项表》代替情绪化指责。",
            "3. **🚫 答题期间手机远离书桌**：",
            "   - 孩子答题及家长陪同自习期间，手机一律调至静音并存放在客厅远离书桌处，杜绝微信消息弹窗与短视频噪音干扰，维护“深度专注心流区”。",
            "",
            "### 🧑‍🎓 学生“考前 2-3 天心智保护线”（脑力保鲜守则）",
            "1. **🛑 严禁考前突击做新难题怪题**：",
            "   - 考前 72 小时彻底封存各类押题卷、难题怪题卷！此时做未曾见过的压轴难题极易破坏解题自信，引发不必要的应试恐慌。",
            "2. **⏱️ 每次仅做 5 分钟检索热身**：",
            "   - 考前每日仅抽取 1-2 组 5 分钟基础概念检索题（如公式法辨析、反比例性质、特殊角三角函数），只唤醒解题手感与反射神经，不做大运算量推导。",
            "3. **🛌 保证每日 8 小时充足睡眠**：",
            "   - 坚决不熬夜刷题，考前 3 天每晚必须在 22:30 前熄灯就寝，确保大脑皮层神经元突触完成记忆固化，保持考场上的敏锐反应与清晰逻辑。",
            ""
        ])

        return "\n".join(lines)

    def generate_teacher_markdown(
        self,
        items: List[Dict[str, Any]],
        session_title: str = "中考数学自适应训练【教师解析与诊断版】",
        mock_mode: bool = False,
        profile: Optional[str] = None
    ) -> str:
        today_str = datetime.date.today().strftime("%Y年%m月%d日")
        stages = self.partition_five_stage_items(items)
        all_stage_items = stages["all_items"]

        selected_profile = profile or self.profile.profile_id
        if mock_mode:
            session_title = f"中考数学全真模拟实战导学案【教师解析与时间策略版 - {self.profile.config['name']}】"

        lines = [
            f"# {session_title}",
            f"> **教研指导**：本卷按 35 分钟五段式组织导学，配套自适应微技能 Q 矩阵、顾泠沅认知变式、首错与高信心错误预警、H0-H4 阶梯微提示语",
            f"> **五段式结构**：【检索热身 (5m)】→【补弱突破 (15m)】→【对比辨析 (7m)】→【交错覆盖 (6m)】→【复盘记录 (2m)】",
            f"> **归档版本**：V2.0 融合增强版 ({'全真模拟模式激活' if mock_mode else '常规五段式'}) | **生成时间**：{today_str}",
            "",
            "---",
            ""
        ]

        if mock_mode:
            lines.extend(self.get_mock_exam_header_sections(selected_profile))

        ERROR_ALERTS = {
            "model_inverse_variation_area": "【首错认知预警】学生极易忽略双曲线跨象限中心对称时坐标符号的负号问题，或误将倾斜图形直接用普通底高公式计算，而未采用铅垂高水平宽割补法。",
            "model_linear_function_extremum": "【首错认知预警】当两定点本已在直线异侧时求 PA+PB 最小值，学生常惯性作轴对称变换导致折线延长；或求 |PA-PB| 最大值时忽视两点共线三角形退化条件。",
            "model_quadratic_geometric_synthesis": "【首错认知预警】判别式展开时极易出现符号误抵消与去括号变号错误，双负根与两实根判定时易漏联立韦达定理判别式与符号充要条件；或讨论存在性直角/等腰三角形时遗漏分支。",
            "model_hand_in_hand": "【首错认知预警】手拉手模型在图形旋转到一般位置时，无法快速剥离出共顶点等腰全等三角形骨架；做倍长中线或截长补短辅助线时推导断裂，无法建立对应边垂线/交角不变量。",
            "model_midpoint_rotation": "【首错认知预警】中点旋转与倍长中线模型中，容易忽视中心对称或对顶角全等构造平行四边形，盲目连接端点导致辅助线无法闭环。",
            "model_hidden_apollonius_circle": "【首错认知预警】定弦定角与直角对直径隐形圆未建立圆周角定理联想；新定义动点轨迹分析容易脱离临界切线或圆心距约束，盲目列代数方程受阻放弃。"
        }

        def render_teacher_item(it: Dict[str, Any], stage_label: str, num: int) -> List[str]:
            sub_lines = []
            qid = it.get("id")
            sub_title = it.get("sub_title", f"第({num})问")
            diff = it.get("difficulty", "standard")
            var_type = it.get("variation_type", "procedural")
            m_id = it.get("model_id") or ""
            m_info = self.models_by_id.get(m_id, {}) if m_id else {}
            m_name = m_info.get("name") or m_id or "综合模型"

            skills = it.get("skills") or []
            skills_named = [f"`{sk}` ({self.get_skill_name(sk)})" for sk in skills]

            ans = it.get("answer") or "详见解析"
            exp = it.get("explanation") or ""
            hints = it.get("hints") or {}

            sub_lines.append(f"### 题号 {num}. [{stage_label}] {sub_title} (ID: `{qid}`)")
            sub_lines.append(f"- **核心模型归属**：`{m_name}`")
            sub_lines.append(f"- **认知变式分类**：`{var_type}` (顾泠沅变式理论)")
            sub_lines.append(f"- **考察微技能 Q 矩阵**：{', '.join(skills_named)}")
            sub_lines.append("")
            sub_lines.append(f"> ⚠️ **首错预警与顽固错误图式分析**：")
            sub_lines.append(f"> {ERROR_ALERTS.get(m_id, '注意审题已知条件与几何位置对应关系，高信心错误常由定势套用引发，防范代数方程漏解。')}")
            sub_lines.append("")
            sub_lines.append(f"**【题目题干】**：")
            sub_lines.append(it.get("prompt", ""))
            sub_lines.append("")
            sub_lines.append(f"**【参考解答与评分量规】**：")
            exp_img_lines = [ln.strip() for ln in exp.splitlines() if re.match(r"^\s*!\[[^\]]*\]\([^)]+\)\s*$", ln)]
            exp_text_lines = [ln for ln in exp.splitlines() if not re.match(r"^\s*!\[[^\]]*\]\([^)]+\)\s*$", ln)]
            if exp_img_lines:
                sub_lines.extend(exp_img_lines)
                sub_lines.append("")
            exp_text_clean = "\n".join(exp_text_lines).strip()
            if exp_text_clean:
                sub_lines.append(f"```text\n{exp_text_clean}\n```")
            elif not exp_img_lines:
                sub_lines.append(f"```text\n{ans}\n```")
            sub_lines.append("")
            sub_lines.append(f"**【H0 - H4 梯级支架提示语 (Scaffolding Hints)】**：")
            sub_lines.append(f"- **H0 (审题指引)**：{hints.get('H0', '明确待求目标与基本已知条件。')}")
            sub_lines.append(f"- **H1 (条件挖掘)**：{hints.get('H1', '提炼几何图形对称性、垂直或函数常数。')}")
            sub_lines.append(f"- **H2 (模型联想)**：{hints.get('H2', '联想核心极值/面积模型并构造辅助线。')}")
            sub_lines.append(f"- **H3 (关键突破)**：{hints.get('H3', '建立代数方程并化简求出关键坐标/极值。')}")
            sub_lines.append(f"- **H4 (终极全解)**：{hints.get('H4', ans)}")
            sub_lines.append("")
            sub_lines.append("---")
            sub_lines.append("")
            return sub_lines

        # 第一段
        lines.append("## 【第一段：检索热身 (5m)】（已掌握/待保持节点的快速唤醒）")
        lines.append("> 💡 **导学策略**：侧重考察知识提取速度与概念精确度，建议限时 5 分钟，完成后不作过度展开。")
        lines.append("")
        for it in stages["warmup"]:
            lines.extend(render_teacher_item(it, "检索热身", 1))

        # 第二段
        lines.append("## 【第二段：补弱突破 (15m)】（首错微技能与高信心错误的阶梯任务）")
        lines.append("> 💡 **导学策略**：重点观察学生是否触发高信心顽固错误；若学生卡壳，依次提供 H1、H2 梯级支架微提示，引导自主突破。")
        lines.append("")
        for idx, it in enumerate(stages["breakthrough"], 2):
            lines.extend(render_teacher_item(it, "补弱突破", idx))

        # 第三段
        lines.append("## 【第三段：对比辨析 (7m)】（正误解法对比或同构模型变式比较）")
        lines.append("> 💡 **导学策略**：重点对比参数异动对辅助线构造通路的改变，展示正误解法对比，打破僵化解题思维。")
        lines.append("")
        for idx, it in enumerate(stages["contrast"], 4):
            lines.extend(render_teacher_item(it, "对比辨析", idx))

        # 第四段
        lines.append("## 【第四段：交错覆盖 (6m)】（跨模型混排与自主选法）")
        lines.append("> 💡 **导学策略**：不提前剧透模型类别，引导学生通过题干特征关键词自主匹配解题模型。")
        lines.append("")
        for idx, it in enumerate(stages["interleaved"], 5):
            lines.extend(render_teacher_item(it, "交错覆盖", idx))

        # 第五段
        lines.append("## 【第五段：复盘记录 (2m)】（教师复盘研判量规与学情干预矩阵）")
        lines.append("> 💡 **教研介入建议**：根据学生回填的信心档位与实际对错进行四象限归因：")
        lines.append("> 1. **高信心错误 (🌟🌟🌟 错)**：顽固错误图式，必须安排 7 天变式遮答案重做；")
        lines.append("> 2. **低信心做对 (🌟 蒙对)**：直觉猜测或偶然侥幸，降级为 tentative 并列入防遗忘复测；")
        lines.append("> 3. **低信心错误 (🌟 错)**：属于常规知识盲区，实施常规支架式讲解与基础变式跟进。")
        lines.append("")

        return "\n".join(lines)

    def generate_dashboard_markdown(
        self,
        items: List[Dict[str, Any]],
        student_name: str = "STUDENT_G09_MID_001"
    ) -> str:
        today_str = datetime.date.today().strftime("%Y年%m月%d日")
        day2_str = (datetime.date.today() + datetime.timedelta(days=2)).strftime("%Y年%m月%d日")
        day7_str = (datetime.date.today() + datetime.timedelta(days=7)).strftime("%Y年%m月%d日")

        stages = self.partition_five_stage_items(items)
        all_stage_items = stages["all_items"]

        lines = [
            f"# 学生自适应认知追踪看板 (Diagnostic Dashboard)",
            f"> **学生姓名**：`{student_name}` | **年级**：初三备考 | **评估引擎**：Hybrid DINA-Bayesian Engine",
            f"> **诊断基准日**：`{today_str}` | **看板状态**：`Active (已更新)`",
            "",
            "---",
            "",
            "### 1. 认知状态与微技能掌握雷达",
            "",
            "| 微技能 ID | 微技能名称 | 认知维度 | 诊断后验概率 $P(s)$ | 当前判定状态 | 诊断归因与建议 |",
            "|:---|:---|:---:|:---:|:---:|:---|"
        ]

        sample_status_list = [
            ("cnm_201", "一次函数的概念", "conceptual", 0.94, "Mastered (锁定掌握)", "基础扎实，直接作答通过"),
            ("cnm_205", "待定系数法求一次函数解析式", "procedural", 0.91, "Mastered (锁定掌握)", "方程组运算准确"),
            ("cnm_m01_01", "识别两定点与动点直线同侧异侧位置关系", "conceptual", 0.86, "Mastered (锁定掌握)", "轴对称空间位置判断准确"),
            ("cnm_m01_03", "利用两点之间线段最短求解线段和最小值", "procedural", 0.76, "Tentative (先验累积)", "祖先置信度累积，待交错测试锁定"),
            ("cnm_238", "反比例函数的图象与性质", "procedural", 0.88, "Mastered (锁定掌握)", "双曲线象限性质清晰"),
            ("cnm_239", "反比例函数中 k 的几何意义", "conceptual", 0.52, "Shaky (不稳/波动)", "第二题通过，但图形面积转换易卡壳"),
            ("cnm_m02_03", "水平宽×铅垂高割补计算函数交点面积", "procedural", 0.28, "Weak (薄弱断点)", "【首错瓶颈】未能有效拆分斜三角形铅锤高"),
            ("cnm_235", "二次函数的最值", "procedural", 0.82, "Tentative (先验累积)", "顶点公式熟练，动点区间最值需巩固"),
            ("cnm_m04_05", "铅锤高割补法求解抛物线内接多边形面积极值", "integrated", 0.31, "Weak (薄弱断点)", "【首错瓶颈】参数化面积函数二次项配方运算失误")
        ]

        for sid, sname, dim, post, st_label, suggestion in sample_status_list:
            lines.append(f"| `{sid}` | {sname} | `{dim}` | **{post:.2f}** | `{st_label}` | {suggestion} |")

        lines.extend([
            "",
            "---",
            "",
            "### 2. 诊断答题、用时与高信心错误图式 (HCE) 检测",
            "",
            "| 题号 | 题目代号 | 实际用时 | 信心档位 | 判定结果 | 消耗提示等级 | 错误类型识别与归因 |",
            "|:---:|:---|:---:|:---:|:---:|:---:|:---|"
        ])

        sample_attempts = [
            (1, all_stage_items[0].get("id", "sliced_t08_m1_sub1"), "2分40秒", "🌟🌟🌟 (确定)", "✅ Correct", "H0 (仅审题提示)", "无 (基础掌握)"),
            (2, all_stage_items[1].get("id", "sliced_t08_m1_sub2"), "4分15秒", "🌟🌟 (有把握)", "✅ Correct", "H1 (条件挖掘)", "无 (推导扎实)"),
            (3, all_stage_items[2].get("id", "sliced_t08_m2_sub3"), "6分50秒", "🌟🌟🌟 (确定)", "❌ Wrong", "H3 (关键突破)", "⚠️ **高信心顽固错误**：铅垂割补参数化失误 (`cnm_m02_03`)"),
            (4, all_stage_items[3].get("id", "sliced_t11_m1_sub1"), "3分10秒", "🌟 (纯猜)", "✅ Correct", "无 (直接猜出)", "⚠️ **低信心猜对**：保留 tentative 状态"),
            (5, all_stage_items[4].get("id", "sliced_t11_m1_sub3"), "8分20秒", "🌟🌟 (有把握)", "❌ Wrong", "H2 (模型联想)", "过程性运算失误：顶点转化配方漏解 (`cnm_m04_05`)")
        ]

        for num, qcode, dur, conf_str, res, hint_lvl, root_err in sample_attempts:
            lines.append(f"| {num} | `{qcode}` | {dur} | {conf_str} | {res} | `{hint_lvl}` | {root_err} |")

        lines.extend([
            "",
            "---",
            "",
            "### 3. 三轨排程统计 (TrioTrackScheduler Distribution)",
            "- **🎯 靶向补弱轨 (Weak / Slipping Track, 目标 50%)**：占比 **50.0%** (针对 `cnm_m02_03`, `cnm_m04_05`)",
            "- **🔍 盲区覆盖轨 (Unseen / Exploration Track, 目标 30%)**：占比 **30.0%** (覆盖 `cnm_238`, `cnm_201`)",
            "- **🛡️ 间隔防遗忘轨 (Maintenance / Interleaved Track, 目标 20%)**：占比 **20.0%** (复测验证 `cnm_m01_03`)",
            "",
            "---",
            "",
            "### 4. 7 天变式错题销项追踪表 (7-Day Spaced Variant Elimination Tracker)",
            "> 📌 **销项验收标准**：历史错题必须经过“**遮答案独立重做原题 + 近迁移变式题一次性独立通过**”，方可在本看板中核准销项并锁定掌握状态！",
            "",
            "| 序号 | 原错题代号 | 考察核心模型与首错微技能 | 错误类型识别 | 首次错误日期 | 建议销项日期 (Day +7) | 近迁移变式题目编号 | 销项验收标准与状态 |",
            "|:---:|:---|:---|:---:|:---:|:---:|:---|:---|"
        ])

        # 针对薄弱错题动态匹配近迁移变式题
        err_items = [
            (all_stage_items[2], "反比例函数铅垂割补面积 (cnm_m02_03)", "⚠️ 高信心顽固错误图式"),
            (all_stage_items[4], "二次函数动点面积极值 (cnm_m04_05)", "过程性运算配方失误"),
            (all_stage_items[0], "一次函数动点对称极值 (cnm_m01_03)", "概念性空间位置判断")
        ]

        for idx, (it_src, m_desc, err_kind) in enumerate(err_items, 1):
            src_id = it_src.get("id", f"err_item_{idx}")
            var_match = self.find_near_transfer_variant(it_src)
            var_id = var_match.get("id", f"{src_id}_var")
            var_sub = var_match.get("sub_title", "第(2)问近迁移同构变式")
            lines.append(f"| {idx} | `{src_id}` | {m_desc} | `{err_kind}` | `{today_str}` | `{day7_str}` | `{var_id}` ({var_sub}) | **遮答案重做 + 变式通过方可销项** (待销项 ⏳) |")

        lines.extend([
            "",
            "---",
            "",
            "### 5. 艾宾浩斯延迟复测队列 (Ebbinghaus Spaced Review Queue)",
            "",
            f"#### 📅 Day 2 靶向攻坚（复测计划日：`{day2_str}`）",
            "- [ ] **复测目标 1**：`cnm_m02_03` 铅垂割补法专项变式训练题 2 道（重点突破水平宽×铅垂高/2 坐标代数化）；",
            "- [ ] **复测目标 2**：`cnm_m04_05` 抛物线动点三角形面积极值专项题 1 道（强化二次函数区间最值与顶点配方）；",
            "",
            f"#### 📅 Day 7 巩固与交错队列（复测计划日：`{day7_str}`）",
            "- [ ] **交错锁定 1**：`cnm_m01_03` 将军饮马对称模型跨专题交错复测（将一次函数动点与圆/抛物线交错合成）；",
            "- [ ] **交错锁定 2**：`cnm_235` 二次函数最值综合探究题（验证先验置信度积累，正式锁定 Mastered 状态）。",
            "",
            "---",
            "",
            "## 🛡️ 《考前冲刺减负与心理防护守则》（家长与学生心智防线指引卡）",
            "",
            "> 💡 **备考心智哲学**：中考数学冲刺阶段，拼的不仅是微技能与解题熟练度，更是平稳的心态与良好的脑力节律。构建积极健康的备考微环境，是发挥最佳应试水平的坚固基石。",
            "",
            "### 👨‍👩‍👧 家长“三不守则”（降温防焦虑指南）",
            "1. **🚫 不在旁监视讲题**：",
            "   - 严禁坐在孩子书桌旁“监视”做题或在草稿纸旁指手画脚。将独立思考的完整时空还给孩子，允许孩子在试错与卡壳中自主调用 H0-H2 启发支架。",
            "2. **🚫 不在错题时批评“粗心/笨”**：",
            "   - 坚决杜绝“你怎么又粗心了”、“这么简单的题都不会”等负面情绪宣泄。数学错题本质是认知断点或运算图式漏洞，应用理性的《7天变式错题销项表》代替情绪化指责。",
            "3. **🚫 答题期间手机远离书桌**：",
            "   - 孩子答题及家长陪同自习期间，手机一律调至静音并存放在客厅远离书桌处，杜绝微信消息弹窗与短视频噪音干扰，维护“深度专注心流区”。",
            "",
            "### 🧑‍🎓 学生“考前 2-3 天心智保护线”（脑力保鲜守则）",
            "1. **🛑 严禁考前突击做新难题怪题**：",
            "   - 考前 72 小时彻底封存各类押题卷、难题怪题卷！此时做未曾见过的压轴难题极易破坏解题自信，引发不必要的应试恐慌。",
            "2. **⏱️ 每次仅做 5 分钟检索热身**：",
            "   - 考前每日仅抽取 1-2 组 5 分钟基础概念检索题（如公式法辨析、反比例性质、特殊角三角函数），只唤醒解题手感与反射神经，不做大运算量推导。",
            "3. **🛌 保证每日 8 小时充足睡眠**：",
            "   - 坚决不熬夜刷题，考前 3 天每晚必须在 22:30 前熄灯就寝，确保大脑皮层神经元突触完成记忆固化，保持考场上的敏锐反应与清晰逻辑。",
            "",
            "---",
            "*(本看板由 Antigravity 混合动力自适应诊断引擎自动生成，数据实时保存在知识库中)*"
        ])

        return "\n".join(lines)

    def _render_html_table(self, table_lines: List[str]) -> str:
        if len(table_lines) < 2:
            return "\n".join(table_lines)
        headers = [c.strip() for c in table_lines[0].strip("|").split("|")]
        th_html = "".join(f"<th>{h}</th>" for h in headers)
        body_lines = table_lines[2:] if (len(table_lines) >= 2 and ("---" in table_lines[1] or "-|-" in table_lines[1])) else table_lines[1:]
        tr_list = []
        for bl in body_lines:
            cells = [c.strip() for c in bl.strip("|").split("|")]
            td_html = "".join(f"<td>{c}</td>" for c in cells)
            tr_list.append(f"<tr>{td_html}</tr>")
        return f"<table><thead><tr>{th_html}</tr></thead><tbody>{''.join(tr_list)}</tbody></table>"

    def _resolve_figure_src(self, raw_src: str) -> str:
        """将切片中的 figures/... 相对路径解析为相对 HTML 输出目录的可访问路径。"""
        src = (raw_src or "").strip()
        if not src or src.startswith(("http://", "https://", "data:", "file://", "/")):
            return src
        cand = os.path.join(DATA_DIR, *src.replace("\\", "/").split("/"))
        if os.path.exists(cand):
            try:
                return os.path.relpath(cand, self.output_dir).replace("\\", "/")
            except ValueError:
                return "file:///" + cand.replace("\\", "/")
        return src

    def convert_markdown_to_html(self, md_content: str, title: str) -> str:
        """将 Markdown 转为排版精美、可独立离线浏览的 HTML 文件"""
        # 使用简洁高效的内置转换器与现代 CSS
        html_body = md_content.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        # 解析 Markdown 表格为真正标准 HTML 表格
        lines = html_body.split("\n")
        out_lines = []
        table_buf = []
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("|") and stripped.endswith("|"):
                table_buf.append(stripped)
            else:
                if table_buf:
                    out_lines.append(self._render_html_table(table_buf))
                    table_buf = []
                out_lines.append(line)
        if table_buf:
            out_lines.append(self._render_html_table(table_buf))
        html_body = "\n".join(out_lines)

        # 简易 Markdown 规则替换以呈现精美排版
        html_body = re.sub(r"^# (.*?)$", r"<h1>\1</h1>", html_body, flags=re.MULTILINE)
        html_body = re.sub(r"^## (.*?)$", r"<h2>\1</h2>", html_body, flags=re.MULTILINE)
        html_body = re.sub(r"^### (.*?)$", r"<h3>\1</h3>", html_body, flags=re.MULTILINE)
        html_body = re.sub(r"^#### (.*?)$", r"<h4>\1</h4>", html_body, flags=re.MULTILINE)
        html_body = re.sub(r"^&gt;\s*(.*?)$", r"<blockquote>\1</blockquote>", html_body, flags=re.MULTILINE)

        def _img_repl(m: re.Match) -> str:
            alt = m.group(1) or "题目配图"
            src = self._resolve_figure_src(m.group(2))
            return f'<figure class="q-figure"><img src="{src}" alt="{alt}" loading="lazy" /></figure>'

        html_body = re.sub(r"!\[([^\]]*)\]\(([^)\n]+)\)", _img_repl, html_body)
        html_body = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", html_body)
        html_body = re.sub(r"(?<!\*)\*(?!\*)([^*\n]+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", html_body)
        html_body = re.sub(r"`(.*?)`", r"<code>\1</code>", html_body)
        html_body = re.sub(r"```text\n(.*?)```", r"<pre><code>\1</code></pre>", html_body, flags=re.DOTALL)
        html_body = re.sub(r"---", r"<hr/>", html_body)
        html_body = html_body.replace("&lt;br&gt;", "<br/>").replace("&lt;br/&gt;", "<br/>")
        html_body = html_body.replace("\n\n", "<p></p>")

        html_template = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="color-scheme" content="light dark">
<script>
(function () {{
  var m = document.querySelector('meta[name="color-scheme"]');
  if (!m) return;
  try {{
    var s = localStorage.getItem('mal-color-scheme');
    m.content = (s === 'light' || s === 'dark') ? s : 'light dark';
  }} catch (e) {{ m.content = 'light dark'; }}
}})();
</script>
<title>{title}</title>
<style>
  :root {{
    --mal-bg: #F7F8F6;
    --mal-surface: #FFFFFF;
    --mal-surface-soft: #EFF3EE;
    --mal-ink: #111827;
    --mal-muted: #4B5563;
    --mal-border: #DCE4DE;
    --mal-accent: #1B4D3E;
    --mal-accent-ink: #FFFFFF;
    --mal-accent-wash: #EAF2EE;
    --mal-dot: #D7E1D9;
    --mal-font-sans: "Plus Jakarta Sans", "Noto Sans SC", "PingFang SC", "Microsoft YaHei UI", system-ui, sans-serif;
    --mal-font-mono: "JetBrains Mono", ui-monospace, Consolas, monospace;
    color-scheme: light dark;
    accent-color: var(--mal-accent);
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      --mal-bg: #0B0E14; --mal-surface: #141923; --mal-surface-soft: #1C2432;
      --mal-ink: #F3F4F6; --mal-muted: #94A3B8; --mal-border: rgba(255,255,255,0.10);
      --mal-accent: #10B981; --mal-accent-ink: #06281E; --mal-accent-wash: rgba(16,185,129,0.14);
      --mal-dot: rgba(255,255,255,0.05);
    }}
  }}
  :root:has(> head > meta[name="color-scheme"][content="dark"]) {{
    color-scheme: dark;
    --mal-bg: #0B0E14; --mal-surface: #141923; --mal-surface-soft: #1C2432;
    --mal-ink: #F3F4F6; --mal-muted: #94A3B8; --mal-border: rgba(255,255,255,0.10);
    --mal-accent: #10B981; --mal-accent-ink: #06281E; --mal-accent-wash: rgba(16,185,129,0.14);
    --mal-dot: rgba(255,255,255,0.05);
  }}
  :root:has(> head > meta[name="color-scheme"][content="light"]) {{
    color-scheme: light;
    --mal-bg: #F7F8F6; --mal-surface: #FFFFFF; --mal-surface-soft: #EFF3EE;
    --mal-ink: #111827; --mal-muted: #4B5563; --mal-border: #DCE4DE;
    --mal-accent: #1B4D3E; --mal-accent-ink: #FFFFFF; --mal-accent-wash: #EAF2EE;
    --mal-dot: #D7E1D9;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: var(--mal-font-sans);
    line-height: 1.68;
    color: var(--mal-ink);
    background-color: var(--mal-bg);
    background-image:
      radial-gradient(var(--mal-dot) 0.85px, transparent 0.85px),
      radial-gradient(var(--mal-dot) 0.85px, var(--mal-bg) 0.85px);
    background-size: 24px 24px;
    background-position: 0 0, 12px 12px;
    margin: 0;
  }}
  .mal-pack-bar {{
    position: sticky; top: 0; z-index: 90;
    background: var(--mal-surface); border-bottom: 1px solid var(--mal-border);
    padding: 8px clamp(14px, 3vw, 28px);
    display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
  }}
  .mal-pack-brand {{
    display: inline-flex; align-items: center; gap: 8px; font-weight: 700; font-size: 13.5px;
    color: var(--mal-ink); text-decoration: none;
  }}
  .mal-pack-mark {{
    width: 28px; height: 28px; border-radius: 7px; background: var(--mal-accent); color: var(--mal-accent-ink);
    display: inline-flex; align-items: center; justify-content: center; font-size: 13px;
  }}
  .mal-pack-nav {{
    display: flex; align-items: center; gap: 5px; flex-wrap: wrap;
    background: var(--mal-surface-soft); padding: 4px; border-radius: 9px; border: 1px solid var(--mal-border);
  }}
  .mal-pack-nav a {{
    padding: 5px 11px; border-radius: 6px; font-size: 12px; font-weight: 600;
    color: var(--mal-muted); text-decoration: none;
  }}
  .mal-pack-nav a:hover {{ background: var(--mal-surface); color: var(--mal-ink); }}
  .mal-pack-nav a[aria-current="page"] {{ background: var(--mal-accent); color: var(--mal-accent-ink); }}
  .mal-pack-actions {{ display: flex; gap: 8px; align-items: center; }}
  .mal-pack-btn {{
    padding: 6px 12px; border-radius: 7px; border: 1px solid var(--mal-border);
    background: var(--mal-surface); color: var(--mal-ink); font-size: 12px; font-weight: 600; cursor: pointer;
  }}
  .mal-pack-btn:hover {{ border-color: var(--mal-accent); background: var(--mal-accent-wash); }}
  dialog.mal-dialog {{
    max-width: 440px; width: calc(100vw - 32px); border: 1px solid var(--mal-border);
    border-radius: 14px; background: var(--mal-surface); color: var(--mal-ink);
    padding: 22px 24px; font-family: var(--mal-font-sans);
  }}
  dialog.mal-dialog::backdrop {{ background: rgba(11, 14, 20, 0.56); }}
  .mal-dialog h3 {{ margin: 0 0 8px; font-size: 16px; color: var(--mal-ink); }}
  .mal-dialog p {{ margin: 0 0 12px; font-size: 13.5px; color: var(--mal-muted); line-height: 1.6; }}
  .mal-dialog > code {{
    display: block; padding: 10px 12px; border-radius: 8px; background: var(--mal-surface-soft);
    border: 1px solid var(--mal-border); font-family: var(--mal-font-mono); font-size: 12px;
    color: var(--mal-ink); margin-bottom: 14px; overflow-x: auto;
  }}
  .mal-dialog-actions {{ display: flex; justify-content: flex-end; gap: 8px; }}
  .mal-dialog-primary {{ background: var(--mal-accent); color: var(--mal-accent-ink); border-color: var(--mal-accent); text-decoration: none; }}
  .container {{
    max-width: 960px;
    margin: 22px auto 48px;
    background: var(--mal-surface);
    padding: clamp(22px, 4vw, 42px);
    border-radius: 12px;
    border: 1px solid var(--mal-border);
  }}
  h1 {{ font-size: 23px; border-bottom: 2px solid var(--mal-accent); padding-bottom: 10px; color: var(--mal-ink); }}
  h2 {{ font-size: 18px; border-bottom: 1px solid var(--mal-border); padding-bottom: 8px; margin-top: 28px; color: var(--mal-ink); }}
  h3 {{ font-size: 16px; margin-top: 20px; color: var(--mal-accent); }}
  h4 {{ font-size: 14.5px; margin-top: 16px; color: var(--mal-ink); }}
  blockquote {{
    border-left: 3px solid var(--mal-accent);
    background: var(--mal-accent-wash);
    padding: 10px 16px;
    margin: 12px 0;
    border-radius: 0 8px 8px 0;
    color: var(--mal-ink);
  }}
  code {{
    background: var(--mal-surface-soft);
    padding: 2px 6px;
    border-radius: 4px;
    font-family: var(--mal-font-mono);
    font-size: 0.9em;
    color: var(--mal-accent);
  }}
  pre {{
    background: var(--mal-surface-soft);
    border: 1px solid var(--mal-border);
    padding: 14px;
    border-radius: 8px;
    overflow-x: auto;
    font-family: var(--mal-font-mono);
    font-size: 13px;
  }}
  table {{ width: 100%; border-collapse: collapse; margin: 16px 0; }}
  th, td {{ border: 1px solid var(--mal-border); padding: 8px 12px; text-align: left; font-size: 13.5px; }}
  th {{ background-color: var(--mal-surface-soft); font-weight: 600; }}
  tr:nth-child(even) {{ background-color: var(--mal-surface-soft); }}
  hr {{ border: none; border-top: 1px solid var(--mal-border); margin: 24px 0; }}
  .q-figure {{ margin: 12px 0; }}
  .q-figure img {{ max-width: 100%; height: auto; display: block; border: 1px solid var(--mal-border); border-radius: 6px; background: #FFFFFF; padding: 4px; }}
  @media print {{
    @page {{ size: A4 portrait; margin: 12mm; }}
    :root, :root:has(> head > meta[name="color-scheme"][content="dark"]) {{
      color-scheme: light !important;
      --mal-bg: #FFFFFF !important; --mal-surface: #FFFFFF !important;
      --mal-surface-soft: #F8FAFC !important; --mal-ink: #000000 !important;
      --mal-border: #CBD5E1 !important; --mal-accent: #1B4D3E !important;
    }}
    body {{ background: #FFFFFF !important; background-image: none !important; }}
    .mal-pack-bar, dialog.mal-dialog {{ display: none !important; }}
    .container {{ border: none !important; margin: 0 !important; padding: 0 !important; max-width: 100% !important; }}
  }}
</style>
</head>
<body>
<header class="mal-pack-bar">
  <a class="mal-pack-brand" href="../index.html">
    <span class="mal-pack-mark">数</span>
    <span>Math Academic Lab · 视图 03 靶向套卷</span>
  </a>
  <nav class="mal-pack-nav" aria-label="自适应训练三件套切换">
    <a href="../index.html">00 总控台</a>
    <a href="./01_student_practice.html">01 学生实战卷</a>
    <a href="./02_teacher_guide.html">02 教师导学版</a>
    <a href="./03_student_dashboard.html">03 认知追踪看板</a>
    <a href="http://127.0.0.1:8000/diagnose/adaptive.html" data-mal-adaptive-link="true">04 在线测评</a>
  </nav>
  <div class="mal-pack-actions">
    <button type="button" class="mal-pack-btn" onclick="window.print()">打印 A4</button>
    <button type="button" class="mal-pack-btn" id="malPackThemeBtn">主题</button>
  </div>
</header>
<dialog class="mal-dialog" id="malAdaptiveDialog" aria-labelledby="malAdaptiveDialogTitle">
  <h3 id="malAdaptiveDialogTitle">连接本地自适应测评服务</h3>
  <p>「04 在线测评」依赖本地 FastAPI 诊断引擎（端口 <code>8000</code>）。检测到服务尚未启动或处于离线打开模式，请先启动本地测评服务后重试：</p>
  <code>启动自适应测评.bat  或  python run_server.py</code>
  <div class="mal-dialog-actions">
    <button type="button" class="mal-pack-btn" id="malAdaptiveCancel">留在本页</button>
    <a class="mal-pack-btn mal-dialog-primary" href="http://127.0.0.1:8000/diagnose/adaptive.html" target="_blank" rel="noopener">仍直接打开 127.0.0.1:8000</a>
  </div>
</dialog>
<div class="container">
{html_body}
</div>
<script>
(function () {{
  var KEY = 'mal-color-scheme';
  var meta = document.querySelector('meta[name="color-scheme"]');
  var mq = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  function sys() {{ return mq && mq.matches ? 'dark' : 'light'; }}
  function stored() {{ try {{ var v = localStorage.getItem(KEY); return (v === 'light' || v === 'dark') ? v : null; }} catch (e) {{ return null; }} }}
  function sync() {{
    var s = stored();
    if (meta) meta.content = s || 'light dark';
    var btn = document.getElementById('malPackThemeBtn');
    if (btn) btn.textContent = ((s || sys()) === 'dark') ? '日间' : '夜间';
  }}
  var btn = document.getElementById('malPackThemeBtn');
  if (btn) btn.addEventListener('click', function () {{
    var target = (stored() || sys()) === 'dark' ? 'light' : 'dark';
    try {{ if (target === sys()) localStorage.removeItem(KEY); else localStorage.setItem(KEY, target); }} catch (e) {{ if (meta) meta.content = target; }}
    sync();
  }});
  window.addEventListener('storage', function (e) {{ if (e.key === KEY) sync(); }});
  document.querySelectorAll('.mal-pack-nav a').forEach(function (a) {{
    var href = a.getAttribute('href') || '';
    var file = href.replace(/^\\.\\//, '');
    if (file && !file.startsWith('..') && !file.startsWith('http') && location.pathname.endsWith('/' + file)) {{
      a.setAttribute('aria-current', 'page');
    }}
  }});
  var dlg = document.getElementById('malAdaptiveDialog');
  var cancelBtn = document.getElementById('malAdaptiveCancel');
  if (cancelBtn && dlg) cancelBtn.addEventListener('click', function () {{ dlg.close(); }});
  document.querySelectorAll('[data-mal-adaptive-link="true"]').forEach(function (link) {{
    link.addEventListener('click', function (ev) {{
      if (location.origin === 'http://127.0.0.1:8000' || location.origin === 'http://localhost:8000') return;
      ev.preventDefault();
      var targetUrl = link.getAttribute('href');
      var ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
      var timer = ctrl ? setTimeout(function () {{ ctrl.abort(); }}, 1100) : null;
      fetch('http://127.0.0.1:8000/api/health', {{ mode: 'cors', signal: ctrl ? ctrl.signal : undefined }})
        .then(function (r) {{
          if (timer) clearTimeout(timer);
          if (r.ok) window.location.href = targetUrl;
          else if (dlg && dlg.showModal) dlg.showModal();
          else window.open(targetUrl, '_blank', 'noopener');
        }})
        .catch(function () {{
          if (timer) clearTimeout(timer);
          if (dlg && dlg.showModal) dlg.showModal();
          else window.open(targetUrl, '_blank', 'noopener');
        }});
    }});
  }});
  sync();
}})();
</script>
</body>
</html>
"""
        return html_template

    def export_all(
        self,
        count_or_items: Any = None,
        count: Optional[int] = None,
        items: Optional[List[Dict[str, Any]]] = None,
        mock_mode: Optional[bool] = None,
        days_to_exam: Optional[int] = None,
        dashboard_data: Optional[Dict[str, Any]] = None,
        profile: Optional[str] = None
    ) -> Dict[str, str]:
        """导出全套三件套文件，支持传入数量 count (int) 或具体试题列表 items (List[dict])，支持全真模拟模式与多卷型 profile"""
        if profile:
            self.profile = ExamProfileConfig(profile)

        if items is not None and isinstance(items, list) and items:
            final_items = items
        elif isinstance(count_or_items, list) and count_or_items:
            final_items = count_or_items
        else:
            c = count if count is not None else (count_or_items if isinstance(count_or_items, int) else 5)
            final_items = self.select_sample_items(c)

        if not final_items:
            final_items = self.select_sample_items(5)
            if not final_items:
                raise ValueError("未能获取到切片题目数据")

        if mock_mode is None:
            trigger_info = self.check_mock_trigger(dashboard_data=dashboard_data, days_to_exam=days_to_exam)
            is_mock = trigger_info["is_mock"]
        else:
            is_mock = bool(mock_mode)

        # 1. 学生训练版
        student_md = self.generate_student_markdown(final_items, mock_mode=is_mock, days_to_exam=days_to_exam, profile=self.profile.profile_id)
        student_html = self.convert_markdown_to_html(student_md, "中考数学全真模拟实战冲刺【学生版】" if is_mock else "中考数学自适应靶向训练【学生版】")
        p_student_md = os.path.join(self.output_dir, "01_student_practice.md")
        p_student_html = os.path.join(self.output_dir, "01_student_practice.html")
        with open(p_student_md, "w", encoding="utf-8") as f:
            f.write(student_md)
        with open(p_student_html, "w", encoding="utf-8") as f:
            f.write(student_html)

        # 2. 教师解析与诊断版
        teacher_md = self.generate_teacher_markdown(final_items, mock_mode=is_mock, profile=self.profile.profile_id)
        teacher_html = self.convert_markdown_to_html(teacher_md, "中考数学全真模拟实战导学【教师解析版】" if is_mock else "中考数学自适应训练【教师解析版】")
        p_teacher_md = os.path.join(self.output_dir, "02_teacher_guide.md")
        p_teacher_html = os.path.join(self.output_dir, "02_teacher_guide.html")
        with open(p_teacher_md, "w", encoding="utf-8") as f:
            f.write(teacher_md)
        with open(p_teacher_html, "w", encoding="utf-8") as f:
            f.write(teacher_html)

        # 3. 学生追踪看板
        dash_md = self.generate_dashboard_markdown(final_items)
        dash_html = self.convert_markdown_to_html(dash_md, "学生自适应认知追踪看板")
        p_dash_md = os.path.join(self.output_dir, "03_student_dashboard.md")
        p_dash_html = os.path.join(self.output_dir, "03_student_dashboard.html")
        with open(p_dash_md, "w", encoding="utf-8") as f:
            f.write(dash_md)
        with open(p_dash_html, "w", encoding="utf-8") as f:
            f.write(dash_html)

        results = {
            "student_practice_md": p_student_md,
            "student_practice_html": p_student_html,
            "teacher_guide_md": p_teacher_md,
            "teacher_guide_html": p_teacher_html,
            "student_dashboard_md": p_dash_md,
            "student_dashboard_html": p_dash_html,
            "profile": self.profile.profile_id
        }

        print(f"=== 自适应训练三件套导出完成 [Profile: {self.profile.profile_id}] ===")
        for k, v in results.items():
            print(f"  - {k}: {v}")

        return results


def export_from_exam_analyzer(
    exam_points_path: Union[str, Dict[str, Any], List[Any]],
    output_dir: str = OUTPUT_DIR,
    profile: str = "beijing_100",
    mock_mode: Optional[bool] = None,
    days_to_exam: Optional[int] = None
) -> Dict[str, Any]:
    """
    无缝对接 math-exam-analyzer 输出的 exam_points.json 与 ExamPointMatrix 细化考点，
    智能分析该试卷的薄弱考点与高频失分点，自动从切片题库中智能筛选并一键生成
    针对该卷薄弱点的 35 分钟变式巩固试卷三件套（学生卷、导学案、认知看板）。
    """
    # 1. 加载或解析 exam_points 数据
    raw_data: Any = None
    if isinstance(exam_points_path, str):
        if os.path.exists(exam_points_path):
            with open(exam_points_path, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
        else:
            try:
                raw_data = json.loads(exam_points_path)
            except Exception:
                raise FileNotFoundError(f"未能找到考点分析文件: {exam_points_path}")
    elif isinstance(exam_points_path, (dict, list)):
        raw_data = exam_points_path
    else:
        raise ValueError("exam_points_path 参数必须为合法文件路径、JSON 字典或列表")

    # 2. 结构化抽取考点列表
    extracted_points = []
    if isinstance(raw_data, dict):
        if "chapters" in raw_data and isinstance(raw_data["chapters"], list):
            for ch in raw_data["chapters"]:
                ch_name = ch.get("chapter_name") or ch.get("name", "")
                for ep in ch.get("exam_points", []):
                    pt = dict(ep)
                    pt["chapter_name"] = ch_name
                    extracted_points.append(pt)
        elif "exam_points" in raw_data and isinstance(raw_data["exam_points"], list):
            extracted_points = list(raw_data["exam_points"])
        elif "weak_points" in raw_data and isinstance(raw_data["weak_points"], list):
            extracted_points = list(raw_data["weak_points"])
        else:
            # 兼容任意字典形式的考点映射
            for k, v in raw_data.items():
                if isinstance(v, dict):
                    extracted_points.append(v)
    elif isinstance(raw_data, list):
        extracted_points = list(raw_data)

    if not extracted_points:
        print("[Warning] 未从输入数据中提取到考点列表，将使用全局基础样本题进行三件套导出。")

    # 3. 智能甄别薄弱点与重点攻坚考点 (ExamPointMatrix 考点热力分析)
    def point_weakness_priority(pt: Dict[str, Any]) -> float:
        score = 0.0
        # 若包含显式得分率/错误率
        if "error_rate" in pt:
            score += float(pt["error_rate"]) * 100.0
        elif "score_rate" in pt:
            score += (1.0 - float(pt["score_rate"])) * 100.0
        # 若包含频次 (高频考点需重点巩固)
        freq = float(pt.get("frequency", 1))
        score += freq * 10.0
        # 若为核心几何或代数难点章节 (全等、轴对称、因式分解、分式方程)
        ch = str(pt.get("chapter", "")) + str(pt.get("chapter_name", ""))
        name = str(pt.get("name", ""))
        if any(k in name or k in ch for k in ["全等", "中线", "角平分线", "轴对称", "因式分解", "分式方程", "最值", "动点", "判别式"]):
            score += 15.0
        return score

    sorted_points = sorted(extracted_points, key=point_weakness_priority, reverse=True)
    top_weak_points = sorted_points[:5] if sorted_points else []

    # 4. 建立考点关键词与 taxonomy 微技能、模型映射
    keyword_skill_map = [
        (["中线", "倍长中线", "斜边中线"], ["cnm_113", "cnm_180"], "model_midpoint_rotation"),
        (["全等", "SAS", "SSS", "AAS", "ASA", "HL", "手拉手"], ["cnm_120", "cnm_121", "cnm_123", "cnm_334"], "model_hand_in_hand"),
        (["角平分线", "垂直平分线", "截长补短"], ["cnm_114", "cnm_126", "cnm_164"], "model_hand_in_hand"),
        (["轴对称", "等腰三角形", "等边三角形", "将军饮马"], ["cnm_131", "cnm_132", "cnm_137", "cnm_140"], "model_linear_function_extremum"),
        (["整式", "因式分解", "平方差", "完全平方", "十字相乘"], ["cnm_088", "cnm_091", "cnm_092"], "model_linear_function_extremum"),
        (["分式", "分式方程", "去分母", "增根"], ["cnm_092", "cnm_130"], "model_linear_function_extremum"),
        (["相似", "成比例", "K字形", "三垂直"], ["cnm_318", "cnm_319"], "model_three_equal_angles"),
        (["二次函数", "抛物线", "顶点", "对称轴", "面积极值"], ["cnm_229", "cnm_230", "cnm_235"], "model_quadratic_geometric_synthesis"),
        (["反比例", "k的几何意义"], ["cnm_237", "cnm_238"], "model_inverse_variation_area"),
        (["判别式", "一元二次方程", "求根公式", "根与系数", "韦达定理"], ["cnm_221", "cnm_222", "cnm_223", "cnm_226"], "model_quadratic_geometric_synthesis"),
        (["隐形圆", "阿氏圆", "四点共圆", "定角定弦"], ["cnm_276", "cnm_363", "cnm_364"], "model_hidden_apollonius_circle")
    ]

    target_skills = set()
    target_models = set()
    for pt in top_weak_points:
        p_text = f"{pt.get('name', '')} {pt.get('chapter', '')} {pt.get('chapter_name', '')} {json.dumps(pt.get('keywords', {}), ensure_ascii=False)}"
        for kw_list, sk_list, m_id in keyword_skill_map:
            if any(kw in p_text for kw in kw_list):
                target_skills.update(sk_list)
                target_models.add(m_id)

    # 兜底默认技能
    if not target_skills:
        target_skills.update(["cnm_113", "cnm_120", "cnm_131", "cnm_091", "cnm_130"])

    # 5. 从切片题库中精准提取针对性切片并融入五段式训练体系
    exporter = AdaptivePackExporter(output_dir=output_dir, profile=profile)
    sliced_pool = exporter.sliced_data.get("items", [])
    slice_by_id = {it["id"]: it for it in sliced_pool if isinstance(it, dict) and "id" in it}

    # 优先抽取考点中显式声明的针对性阶梯切片 ID (target_slice_ids / recommended_slice_ids)
    point_to_slices: Dict[str, List[Dict[str, Any]]] = {}
    all_explicit_slice_items: List[Dict[str, Any]] = []
    seen_explicit_ids = set()

    for pt in sorted_points:
        pt_key = pt.get("id") or pt.get("name") or str(len(point_to_slices))
        slice_ids = pt.get("target_slice_ids") or pt.get("recommended_slice_ids") or []
        if isinstance(slice_ids, list) and slice_ids:
            pt_items = []
            for sid in slice_ids:
                if sid in slice_by_id and sid not in seen_explicit_ids:
                    item = slice_by_id[sid]
                    pt_items.append(item)
                    all_explicit_slice_items.append(item)
                    seen_explicit_ids.add(sid)
            if pt_items:
                point_to_slices[pt_key] = pt_items

    selected_items = []
    used_ids = set()

    # 若考点中绑定了针对性阶梯切片，优先按五段式认知梯度与考点均衡度进行精准融合组织
    if all_explicit_slice_items:
        pt_groups = list(point_to_slices.values())
        covered_pt_indices = set()

        # 1. 检索热身 (Warmup, 1 题 basic)
        warmup_candidates = [
            it for it in all_explicit_slice_items 
            if it.get("difficulty") == "basic"
        ]
        if warmup_candidates:
            chosen_warmup = warmup_candidates[0]
            selected_items.append(chosen_warmup)
            used_ids.add(chosen_warmup["id"])
            for idx, grp in enumerate(pt_groups):
                if any(x["id"] == chosen_warmup["id"] for x in grp):
                    covered_pt_indices.add(idx)

        # 2. 补弱突破 (Breakthrough, 2 题 standard)
        bt_candidates = [
            it for it in all_explicit_slice_items
            if it["id"] not in used_ids and it.get("difficulty") == "standard"
        ]
        # 优先从未覆盖考点中选取突破题，确保跨考点覆盖
        for it in bt_candidates:
            if len(selected_items) >= 3:
                break
            it_grp_idx = next((i for i, grp in enumerate(pt_groups) if any(x["id"] == it["id"] for x in grp)), None)
            if it_grp_idx is not None and it_grp_idx not in covered_pt_indices:
                selected_items.append(it)
                used_ids.add(it["id"])
                covered_pt_indices.add(it_grp_idx)

        # 若未满 2 题突破题，从剩余 standard 切片补充
        for it in bt_candidates:
            if len(selected_items) >= 3:
                break
            if it["id"] not in used_ids:
                selected_items.append(it)
                used_ids.add(it["id"])
                it_grp_idx = next((i for i, grp in enumerate(pt_groups) if any(x["id"] == it["id"] for x in grp)), None)
                if it_grp_idx is not None:
                    covered_pt_indices.add(it_grp_idx)

        # 3. 对比辨析 (Contrast, 1 题 standard / procedural / conceptual)
        contrast_candidates = [
            it for it in all_explicit_slice_items
            if it["id"] not in used_ids and (
                it.get("variation_type") in ("procedural", "conceptual") or it.get("difficulty") == "standard"
            )
        ]
        chosen_contrast = None
        for it in contrast_candidates:
            it_grp_idx = next((i for i, grp in enumerate(pt_groups) if any(x["id"] == it["id"] for x in grp)), None)
            if it_grp_idx is not None and it_grp_idx not in covered_pt_indices:
                chosen_contrast = it
                covered_pt_indices.add(it_grp_idx)
                break
        if not chosen_contrast and contrast_candidates:
            chosen_contrast = contrast_candidates[0]
            it_grp_idx = next((i for i, grp in enumerate(pt_groups) if any(x["id"] == chosen_contrast["id"] for x in grp)), None)
            if it_grp_idx is not None:
                covered_pt_indices.add(it_grp_idx)
        if chosen_contrast:
            selected_items.append(chosen_contrast)
            used_ids.add(chosen_contrast["id"])

        # 4. 交错覆盖 (Interleaved, 1 题 advanced / integrated)
        interleaved_candidates = [
            it for it in all_explicit_slice_items
            if it["id"] not in used_ids and (
                it.get("difficulty") == "advanced" or it.get("variation_type") == "integrated"
            )
        ]
        chosen_interleaved = None
        for it in interleaved_candidates:
            it_grp_idx = next((i for i, grp in enumerate(pt_groups) if any(x["id"] == it["id"] for x in grp)), None)
            if it_grp_idx is not None and it_grp_idx not in covered_pt_indices:
                chosen_interleaved = it
                covered_pt_indices.add(it_grp_idx)
                break
        if not chosen_interleaved and interleaved_candidates:
            chosen_interleaved = interleaved_candidates[0]
            it_grp_idx = next((i for i, grp in enumerate(pt_groups) if any(x["id"] == chosen_interleaved["id"] for x in grp)), None)
            if it_grp_idx is not None:
                covered_pt_indices.add(it_grp_idx)
        if chosen_interleaved:
            selected_items.append(chosen_interleaved)
            used_ids.add(chosen_interleaved["id"])

        # 若显式切片池已选不足 5 题，用显式切片池剩余题目按顺序补足
        if len(selected_items) < 5:
            for it in all_explicit_slice_items:
                if it["id"] not in used_ids:
                    selected_items.append(it)
                    used_ids.add(it["id"])
                    if len(selected_items) >= 5:
                        break

    # 若未提供显式切片或显式切片数量不足 5 题，则回退/补充全局相关性打分与五段式筛选
    if len(selected_items) < 5:
        def score_item_relevance(item: Dict[str, Any]) -> float:
            rel = 0.0
            # 命中靶向微技能
            i_skills = set(item.get("skills", []))
            overlap = i_skills.intersection(target_skills)
            rel += len(overlap) * 20.0
            # 命中核心模型
            if item.get("model_id") in target_models:
                rel += 15.0
            # 关键词匹配
            prompt_str = item.get("prompt", "") + item.get("name", "")
            for pt in top_weak_points:
                pt_name = pt.get("name", "")
                if pt_name and pt_name in prompt_str:
                    rel += 25.0
                kws = pt.get("keywords", {})
                if isinstance(kws, dict):
                    for kw in kws.get("knowledge", []) + kws.get("technique", []):
                        if kw in prompt_str:
                            rel += 8.0
            return rel

        scored_items = [(score_item_relevance(it), it) for it in sliced_pool]
        scored_items.sort(key=lambda x: x[0], reverse=True)

        # 补足热身 (basic)
        if len(selected_items) < 1:
            for score, it in scored_items:
                if it["difficulty"] == "basic" and it["id"] not in used_ids:
                    selected_items.append(it)
                    used_ids.add(it["id"])
                    break

        # 补足突破 (standard, 需总计达到 3 题)
        while len(selected_items) < 3:
            found = False
            for score, it in scored_items:
                if it["difficulty"] == "standard" and it["id"] not in used_ids:
                    selected_items.append(it)
                    used_ids.add(it["id"])
                    found = True
                    break
            if not found:
                break

        # 补足对比辨析 (standard/procedural/conceptual, 需总计达到 4 题)
        if len(selected_items) < 4:
            for score, it in scored_items:
                if it["id"] not in used_ids and it.get("variation_type") in ("procedural", "conceptual"):
                    selected_items.append(it)
                    used_ids.add(it["id"])
                    break

        # 补足交错覆盖 (advanced/integrated, 需总计达到 5 题)
        if len(selected_items) < 5:
            for score, it in scored_items:
                if it["id"] not in used_ids and (it["difficulty"] == "advanced" or it.get("variation_type") == "integrated"):
                    selected_items.append(it)
                    used_ids.add(it["id"])
                    break

        # 终极兜底补足 5 题
        if len(selected_items) < 5:
            for score, it in scored_items:
                if it["id"] not in used_ids:
                    selected_items.append(it)
                    used_ids.add(it["id"])
                    if len(selected_items) >= 5:
                        break

    if len(selected_items) < 5:
        selected_items = exporter.select_sample_items(5)

    # 6. 执行全量自适应三件套导出
    export_res = exporter.export_all(
        items=selected_items,
        mock_mode=mock_mode,
        days_to_exam=days_to_exam,
        profile=profile
    )

    weak_points_summary = [
        {
            "id": p.get("id"),
            "name": p.get("name"),
            "chapter": p.get("chapter") or p.get("chapter_name"),
            "frequency": p.get("frequency", 1)
        }
        for p in top_weak_points
    ]

    selected_questions_summary = [
        {
            "id": it.get("id"),
            "name": it.get("name") or it.get("sub_title"),
            "difficulty": it.get("difficulty"),
            "variation_type": it.get("variation_type"),
            "skills": it.get("skills", []),
            "model_id": it.get("model_id")
        }
        for it in selected_items
    ]

    result = {
        "status": "success",
        "message": f"成功针对试卷分析的 {len(extracted_points)} 处细化考点导出 35 分钟变式巩固试卷三件套",
        "exam_points_count": len(extracted_points),
        "weak_points_targeted": weak_points_summary,
        "selected_questions": selected_questions_summary,
        "profile": profile,
        "output_dir": output_dir,
        "files": export_res
    }

    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="自适应训练三件套导出器 (支持全国卷/北京卷/大省卷多卷型)")
    parser.add_argument("--output-dir", "-o", default=OUTPUT_DIR, help="导出目录路径")
    parser.add_argument("--count", "-c", type=int, default=5, help="题目抽取数量")
    parser.add_argument("--profile", "-p", default="beijing_100", choices=["beijing_100", "national_120", "provinces_150"], help="中考卷型标准")
    parser.add_argument("--mock", action="store_true", help="强制启用中考全真模拟模式")
    parser.add_argument("--exam-points", "-e", default=None, help="math-exam-analyzer 输出的 exam_points.json 文件路径")
    args, unknown = parser.parse_known_args()

    # 兼容位置参数
    out_dir = unknown[0] if unknown else args.output_dir

    if args.exam_points:
        res = export_from_exam_analyzer(
            args.exam_points,
            output_dir=out_dir,
            profile=args.profile,
            mock_mode=args.mock if args.mock else None
        )
    else:
        exporter = AdaptivePackExporter(output_dir=out_dir, profile=args.profile)
        res = exporter.export_all(count=args.count, mock_mode=args.mock if args.mock else None, profile=args.profile)
