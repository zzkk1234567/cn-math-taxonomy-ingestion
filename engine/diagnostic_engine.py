# -*- coding: utf-8 -*-
"""
diagnostic_engine.py
初中数学混合动力认知诊断与自适应排程核心引擎 (Hybrid Diagnostic Engine)。
基于 NetworkX 有向无环图 (DAG)，融合轻量贝叶斯 Q 矩阵更新、祖先置信度累积及三轨排程器。

核心升级特性：
1. 多微技能 Q 矩阵支持：
   - 支持题目挂载 skills: List[str] 多微技能；
   - 引入轻量 DINA 贝叶斯后验更新 (Bayesian Knowledge Tracing / DINA Update)；
   - 答对增加微技能后验概率 P(s|Y=1)；
   - 答错优先根据首错步骤 (first_error_skill) 靶向降权，或按联合失误概率降权。
2. 纠正祖先过度激进推导：
   - 取消单题答对直接将所有祖先硬判定为 mastered 的激进假设；
   - 赋予祖先节点先验置信度累积 (Prior Confidence Accumulation, tentative_mastered)；
   - 必须通过后续间隔交错复测或直接验证答对后锁定为 mastered。
3. 三轨自适应排程器 (TrioTrackScheduler)：
   - 50% 靶向补弱 (Weak / Slipping Track)
   - 30% 盲区覆盖 (Unseen / Target Exploration Track)
   - 20% 间隔防遗忘 (Maintenance / Interleaved Track)
   - 具备动态配比平衡与自适应优雅回退容错机制。
4. 完整兼容模式：
   - 支持 legacy 模式以向下兼容既有代码与旧版测试断言。
"""

import copy
import hashlib
import json
import os
import re
from typing import Dict, List, Optional, Set, Tuple, Any
import networkx as nx

DIFF_RANK = {"basic": 0, "standard": 1, "advanced": 2}
RESULTS = {"correct", "wrong", "skip"}
DEFAULT_LIMIT = 16
SCREEN_LIMIT = 40

# 贝叶斯更新基础超参数与题型级先验 (Conjunctive Bayesian Skill Updater)
SLIP_RATE = 0.10   # 默认失误率 (掌握微技能但偶然失误概率 s)
GUESS_RATE = 0.20  # 默认猜测率 (未掌握微技能但猜对概率 g)
INITIAL_PRIOR = 0.50  # 微技能初始先验概率
CONFIDENCE_STEP = 0.15  # 祖先先验置信度单次增量上限 (衰减前基数)
CONFIDENCE_STEP_MAX = 0.15  # 单次置信度增量上限 (平滑防激进)
ANCESTOR_DECAY_FACTOR = 0.50  # 拓扑距离衰减因子
HARD_DEP_WEIGHT = 1.0  # 强先修依赖权重
SOFT_DEP_WEIGHT = 0.5  # 弱先修依赖权重
LOCK_THRESHOLD = 0.85   # 判定为掌握/锁定的后验概率阈值

# 题型级先验参数字典 (基于题型先验的在线合取贝叶斯更新)
ITEM_TYPE_PRIORS = {
    "choice": {"guess": 0.25, "slip": 0.10},
    "multiple_choice": {"guess": 0.25, "slip": 0.10},
    "blank": {"guess": 0.05, "slip": 0.15},
    "fill_in_the_blank": {"guess": 0.05, "slip": 0.15},
    "fill": {"guess": 0.05, "slip": 0.15},
    "numeric": {"guess": 0.05, "slip": 0.15},
    "short": {"guess": 0.05, "slip": 0.15},
    "free_response": {"guess": 0.01, "slip": 0.12},
    "proof": {"guess": 0.01, "slip": 0.12},
    "self": {"guess": 0.01, "slip": 0.12},
    "comprehensive": {"guess": 0.02, "slip": 0.12},
    "default": {"guess": 0.20, "slip": 0.10},
}


def get_item_priors(item_type: Optional[str] = None) -> Tuple[float, float]:
    """
    基于题型先验的在线合取贝叶斯更新参数映射：
    - 选择题 (choice / multiple_choice): guess=0.25, slip=0.10
    - 填空题/数值题 (blank / numeric / short / fill_in_the_blank): guess=0.05, slip=0.15
    - 解答/证明/自评题 (free_response / proof / self): guess=0.01, slip=0.12
    - 默认/通用题: guess=0.20, slip=0.10
    """
    if not item_type:
        return (GUESS_RATE, SLIP_RATE)
    t = str(item_type).lower().strip()
    if t in ITEM_TYPE_PRIORS:
        return (ITEM_TYPE_PRIORS[t]["guess"], ITEM_TYPE_PRIORS[t]["slip"])
    if "choice" in t:
        return (0.25, 0.10)
    elif any(k in t for k in ("numeric", "short", "blank", "fill")):
        return (0.05, 0.15)
    elif any(k in t for k in ("free", "proof", "self")):
        return (0.01, 0.12)
    return (GUESS_RATE, SLIP_RATE)


def parse_qnum(q: Dict[str, Any]) -> int:
    qid = str(q.get("id", ""))
    m = re.search(r"_q(\d+)$", qid)
    return int(m.group(1)) if m else 0


def rank_of(q: Dict[str, Any]) -> int:
    diff = q.get("difficulty", "standard")
    return DIFF_RANK.get(diff, 1)


def pseudo_rand01(seed: Any, key: str) -> float:
    """可重现的伪随机数生成器，与 JS 版 mulberry32 逻辑对齐"""
    combined = f"{seed}|{key}".encode("utf-8")
    h = int(hashlib.md5(combined).hexdigest()[:8], 16)
    return (h % 1000000) / 1000000.0


class Session:
    """诊断会话对象，包含多微技能后验分布、祖先置信度与排程历史"""
    def __init__(
        self,
        targets: List[str],
        limit: int,
        order: List[str],
        stack: List[str],
        status: Optional[Dict[str, Dict[str, Any]]] = None,
        answers: Optional[List[Dict[str, Any]]] = None,
        attempts: Optional[Dict[str, List[Dict[str, Any]]]] = None,
        mode: str = "target",
        scope: Optional[List[str]] = None,
        seed: str = "default",
        avoid: Optional[List[str]] = None,
        skills_posterior: Optional[Dict[str, float]] = None,
        ancestor_confidence: Optional[Dict[str, float]] = None,
        track_history: Optional[List[str]] = None,
        first_error_steps: Optional[Dict[str, str]] = None,
        high_confidence_errors: Optional[List[Dict[str, Any]]] = None,
        skill_weight_multipliers: Optional[Dict[str, float]] = None,
        duration_records: Optional[Dict[str, float]] = None,
        confidence_records: Optional[Dict[str, int]] = None
    ):
        self.targets = list(targets)
        self.limit = limit
        self.order = list(order)
        self.stack = list(stack)
        self.status = dict(status) if status else {}
        self.answers = list(answers) if answers else []
        self.attempts = {k: list(v) for k, v in attempts.items()} if attempts else {}
        self.mode = mode
        self.scope = list(scope) if scope else None
        self.seed = str(seed)
        self.avoid = list(set(avoid or []))

        # 混合动力新状态字段
        self.skills_posterior = dict(skills_posterior) if skills_posterior else {}
        self.ancestor_confidence = dict(ancestor_confidence) if ancestor_confidence else {}
        self.track_history = list(track_history) if track_history else []
        self.first_error_steps = dict(first_error_steps) if first_error_steps else {}

        # 信心与用时扩展字段 (行动项 2)
        self.high_confidence_errors = list(high_confidence_errors) if high_confidence_errors else []
        self.skill_weight_multipliers = dict(skill_weight_multipliers) if skill_weight_multipliers else {}
        self.duration_records = dict(duration_records) if duration_records else {}
        self.confidence_records = dict(confidence_records) if confidence_records else {}

    def clone(self) -> "Session":
        return Session(
            targets=self.targets,
            limit=self.limit,
            order=self.order,
            stack=self.stack,
            status=copy.deepcopy(self.status),
            answers=copy.deepcopy(self.answers),
            attempts={k: [dict(x) for x in v] for k, v in self.attempts.items()},
            mode=self.mode,
            scope=self.scope,
            seed=self.seed,
            avoid=self.avoid,
            skills_posterior=dict(self.skills_posterior),
            ancestor_confidence=dict(self.ancestor_confidence),
            track_history=list(self.track_history),
            first_error_steps=dict(self.first_error_steps),
            high_confidence_errors=copy.deepcopy(self.high_confidence_errors),
            skill_weight_multipliers=dict(self.skill_weight_multipliers),
            duration_records=dict(self.duration_records),
            confidence_records=dict(self.confidence_records)
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "targets": self.targets,
            "limit": self.limit,
            "order": self.order,
            "stack": self.stack,
            "status": self.status,
            "answers": self.answers,
            "attempts": self.attempts,
            "mode": self.mode,
            "scope": self.scope,
            "seed": self.seed,
            "avoid": self.avoid,
            "skills_posterior": self.skills_posterior,
            "ancestor_confidence": self.ancestor_confidence,
            "track_history": self.track_history,
            "first_error_steps": self.first_error_steps,
            "high_confidence_errors": self.high_confidence_errors,
            "skill_weight_multipliers": self.skill_weight_multipliers,
            "duration_records": self.duration_records,
            "confidence_records": self.confidence_records
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Session":
        """从字典反序列化还原 Session 对象"""
        return cls(
            targets=data.get("targets", []),
            limit=data.get("limit", 15),
            order=data.get("order", []),
            stack=data.get("stack", []),
            status=data.get("status"),
            answers=data.get("answers"),
            attempts=data.get("attempts"),
            mode=data.get("mode", "target"),
            scope=data.get("scope"),
            seed=data.get("seed", "default"),
            avoid=data.get("avoid"),
            skills_posterior=data.get("skills_posterior"),
            ancestor_confidence=data.get("ancestor_confidence"),
            track_history=data.get("track_history"),
            first_error_steps=data.get("first_error_steps"),
            high_confidence_errors=data.get("high_confidence_errors"),
            skill_weight_multipliers=data.get("skill_weight_multipliers"),
            duration_records=data.get("duration_records"),
            confidence_records=data.get("confidence_records")
        )


def greedy_set_cover_selection(
    candidate_pool: List[Dict[str, Any]],
    target_skills_status: Dict[str, str],
    skill_weights: Optional[Dict[str, float]] = None,
    target_mother_count: int = 12,
    target_short_count: int = 20,
    max_total_items: int = 80,
    min_coverage_ratio: float = 0.95,
    high_confidence_error_skills: Optional[Set[str]] = None
) -> Dict[str, Any]:
    """
    加权贪心集合覆盖算法 (Weighted Greedy Set Cover Selection)。
    
    输入：
    - candidate_pool: 候选微任务池（如 680 道切片母题库）
    - target_skills_status: 目标微技能状态字典（weak, tentative, unseen, mastered 等）
    - skill_weights: 考频/重要性权重映射（可选）
    - target_mother_count: 优先选出的高覆盖综合母题数 (10-15 道，默认 12)
    - target_short_count: 针对未覆盖弱项补足的局部短任务题数 (15-25 道，默认 20)
    - max_total_items: 最终生成最少覆盖题集上限 (默认 80，范围 60-90)
    - min_coverage_ratio: 最小覆盖率期望 (默认 0.95)
    - high_confidence_error_skills: 高信心错误微技能集合（自动赋予 2.0x 补弱调度权重）
    
    效用比函数：
      Score(Q) = sum(Weight(s) for s in Uncovered(Q)) / EstimatedCost(Q)
      
    贪心策略：
    1. 阶段 1：优先选出高覆盖综合母题 (10-15 道)；
    2. 阶段 2：针对未完全覆盖的弱项用 1-3 分钟局部短任务微技能题补足 (15-25 道)；
    3. 阶段 3：若仍有未覆盖技能且未达题量上限，补充覆盖至目标覆盖率。
    
    返回：
      包含挑选出的题目列表、覆盖率统计与微技能覆盖映射。
    """
    if not candidate_pool or not target_skills_status:
        return {
            "selected_questions": [],
            "selected_ids": [],
            "coverage_stats": {
                "total_target_skills": len(target_skills_status) if target_skills_status else 0,
                "covered_skills_count": 0,
                "coverage_ratio": 0.0,
                "mother_questions_count": 0,
                "short_questions_count": 0,
                "total_estimated_minutes": 0.0
            },
            "skill_coverage_map": {s: [] for s in (target_skills_status or {})},
            "uncovered_skills": list(target_skills_status.keys()) if target_skills_status else []
        }

    # 1. 计算每个目标技能的基础权重与高信心倍率
    STATUS_BASE_WEIGHTS = {
        "weak": 3.0,
        "shaky": 2.5,
        "tentative": 2.0,
        "unseen": 1.5,
        "unknown": 1.5,
        "mastered": 0.2
    }
    
    hce_set = set(high_confidence_error_skills or [])
    ext_weights = skill_weights or {}
    
    target_skills = set(target_skills_status.keys())
    skill_final_weights: Dict[str, float] = {}
    for s, st in target_skills_status.items():
        base_w = STATUS_BASE_WEIGHTS.get(str(st).lower(), 1.5)
        # 高信心错误（顽固错误图式）施加 2.0 倍补弱调度权重
        if s in hce_set:
            base_w *= 2.0
        # 叠加考频权重
        if s in ext_weights:
            base_w *= float(ext_weights[s])
        skill_final_weights[s] = base_w

    # 估算用时函数 (EstimatedCost)
    def estimate_cost(q: Dict[str, Any]) -> float:
        if "estimated_minutes" in q:
            return max(1.0, float(q["estimated_minutes"]))
        if "cost" in q:
            return max(1.0, float(q["cost"]))
        diff = q.get("difficulty", "standard")
        sub_idx = q.get("sub_index", 1)
        skills = q.get("skills", [])
        if diff == "advanced" or sub_idx >= 3 or len(skills) >= 3:
            return 8.0
        elif diff == "basic" or (sub_idx == 1 and len(skills) <= 1):
            return 2.5
        else:
            return 5.0

    # 题目技能提取
    def get_q_skills(q: Dict[str, Any]) -> Set[str]:
        s_set = set()
        for sk in q.get("skills", []):
            s_set.add(sk)
        if q.get("topicId"):
            s_set.add(q["topicId"])
        if q.get("topic_id"):
            s_set.add(q["topic_id"])
        return s_set

    # 题目分类：综合母题 vs 局部短任务
    def is_mother_q(q: Dict[str, Any]) -> bool:
        return (
            q.get("sub_index", 1) >= 2
            or q.get("difficulty") in ("standard", "advanced")
            or len(q.get("skills", [])) >= 2
            or q.get("is_mother", False)
        )

    def is_short_q(q: Dict[str, Any]) -> bool:
        return (
            q.get("sub_index", 1) == 1
            or q.get("difficulty") in ("basic", "standard")
            or len(q.get("skills", [])) <= 2
            or q.get("is_short", False)
        )

    covered_skills: Set[str] = set()
    selected_questions: List[Dict[str, Any]] = []
    selected_ids: Set[str] = set()
    skill_coverage_map: Dict[str, List[str]] = {s: [] for s in target_skills}
    total_cost: float = 0.0

    mother_pool = [q for q in candidate_pool if is_mother_q(q)]
    short_pool = [q for q in candidate_pool if is_short_q(q)]

    # 效用比函数 Score(Q) = sum(Weight(s) for s in Uncovered(Q)) / EstimatedCost(Q)
    def compute_score(q: Dict[str, Any], candidate_skills_subset: Optional[Set[str]] = None) -> float:
        q_skills = get_q_skills(q)
        uncovered = (q_skills & target_skills) - covered_skills
        if candidate_skills_subset is not None:
            uncovered = uncovered & candidate_skills_subset
        if not uncovered:
            return 0.0
        numerator = sum(skill_final_weights.get(s, 1.0) for s in uncovered)
        cost = estimate_cost(q)
        return numerator / cost

    # === 阶段 1：优先选出高覆盖综合母题 (target_mother_count, 如 10-15 道) ===
    mother_picked = 0
    while mother_picked < target_mother_count and len(selected_questions) < max_total_items:
        if target_skills.issubset(covered_skills):
            break
            
        best_q = None
        best_score = 0.0
        for q in mother_pool:
            qid = str(q.get("id", ""))
            if qid in selected_ids:
                continue
            sc = compute_score(q)
            if sc > best_score:
                best_score = sc
                best_q = q
                
        if not best_q or best_score <= 1e-6:
            break
            
        qid = str(best_q.get("id", ""))
        selected_questions.append(best_q)
        selected_ids.add(qid)
        total_cost += estimate_cost(best_q)
        mother_picked += 1
        
        for s in get_q_skills(best_q) & target_skills:
            covered_skills.add(s)
            skill_coverage_map[s].append(qid)

    # === 阶段 2：针对未完全覆盖的弱项用 1-3 分钟局部短任务微技能题补足 (target_short_count, 如 15-25 道) ===
    short_picked = 0
    weak_skills = {s for s, st in target_skills_status.items() if str(st).lower() in ("weak", "shaky", "tentative") or s in hce_set}
    
    while short_picked < target_short_count and len(selected_questions) < max_total_items:
        if target_skills.issubset(covered_skills):
            break
            
        uncovered_weak = weak_skills - covered_skills
        subset_to_focus = uncovered_weak if uncovered_weak else (target_skills - covered_skills)
        
        best_q = None
        best_score = 0.0
        for q in short_pool:
            qid = str(q.get("id", ""))
            if qid in selected_ids:
                continue
            sc = compute_score(q, candidate_skills_subset=subset_to_focus)
            if sc > best_score:
                best_score = sc
                best_q = q
                
        if (not best_q or best_score <= 1e-6) and uncovered_weak:
            for q in short_pool:
                qid = str(q.get("id", ""))
                if qid in selected_ids:
                    continue
                sc = compute_score(q, candidate_skills_subset=target_skills - covered_skills)
                if sc > best_score:
                    best_score = sc
                    best_q = q
                    
        if not best_q or best_score <= 1e-6:
            break
            
        qid = str(best_q.get("id", ""))
        selected_questions.append(best_q)
        selected_ids.add(qid)
        total_cost += estimate_cost(best_q)
        short_picked += 1
        
        for s in get_q_skills(best_q) & target_skills:
            covered_skills.add(s)
            skill_coverage_map[s].append(qid)

    # === 阶段 3：整体覆盖率兜底补充 ===
    cur_ratio = len(covered_skills) / max(1, len(target_skills))
    if cur_ratio < min_coverage_ratio and len(selected_questions) < max_total_items:
        rem_pool = [q for q in candidate_pool if str(q.get("id", "")) not in selected_ids]
        while len(selected_questions) < max_total_items and not target_skills.issubset(covered_skills):
            best_q = None
            best_score = 0.0
            for q in rem_pool:
                qid = str(q.get("id", ""))
                if qid in selected_ids:
                    continue
                sc = compute_score(q)
                if sc > best_score:
                    best_score = sc
                    best_q = q
            if not best_q or best_score <= 1e-6:
                break
            qid = str(best_q.get("id", ""))
            selected_questions.append(best_q)
            selected_ids.add(qid)
            total_cost += estimate_cost(best_q)
            for s in get_q_skills(best_q) & target_skills:
                covered_skills.add(s)
                skill_coverage_map[s].append(qid)

    final_ratio = len(covered_skills) / max(1, len(target_skills))
    
    return {
        "selected_questions": selected_questions,
        "selected_ids": [q.get("id") for q in selected_questions],
        "coverage_stats": {
            "total_target_skills": len(target_skills),
            "covered_skills_count": len(covered_skills),
            "coverage_ratio": round(final_ratio, 4),
            "mother_questions_count": mother_picked,
            "short_questions_count": short_picked,
            "total_estimated_minutes": round(total_cost, 1)
        },
        "skill_coverage_map": skill_coverage_map,
        "uncovered_skills": sorted(list(target_skills - covered_skills))
    }


class TrioTrackScheduler:
    """
    三轨自适应排程器 (TrioTrackScheduler)
    严格执行：
    - 50% 靶向补弱 (Weak / Slipping)
    - 30% 盲区覆盖 (Unseen)
    - 20% 间隔防遗忘 (Maintenance / Interleaved)
    """

    RATIOS = {"weak": 0.50, "unseen": 0.30, "maintenance": 0.20}

    def __init__(self, engine: "DiagnosticEngine"):
        self.engine = engine

    # 正交元数据权重乘数表（来自 data/topic_exam_meta.json）
    FREQ_MULT = {"high": 1.35, "medium": 1.15, "low": 1.00, "unobserved": 0.95}
    WEIGHT_MULT = {"high": 1.25, "medium": 1.10, "low": 1.00, "unobserved": 0.95}
    COV_MULT = {"solid": 1.15, "sparse": 1.00, "zero": 0.80}

    def exam_meta_priority_score(self, topic_id: str) -> float:
        """基于北京考频、分值权重与题库弹药健康度计算综合调度优先权重；无元数据时恒为 1.0。"""
        meta = (getattr(self.engine, "topic_exam_meta", None) or {}).get(topic_id)
        if not meta:
            return 1.0
        ft = (meta.get("beijing_exam_frequency") or {}).get("freq_tier", "unobserved")
        wt = (meta.get("score_weight_proxy") or {}).get("weight_tier", "unobserved")
        ct = (meta.get("coverage_health") or {}).get("tier", "sparse")
        return round(
            self.FREQ_MULT.get(ft, 1.0)
            * self.WEIGHT_MULT.get(wt, 1.0)
            * self.COV_MULT.get(ct, 1.0),
            4,
        )

    def get_exam_meta_badge(self, topic_id: str) -> Optional[Dict[str, Any]]:
        """返回该技能的结构化考频/权重/题库弹药徽章字典；无元数据时返回 None。"""
        meta = (getattr(self.engine, "topic_exam_meta", None) or {}).get(topic_id)
        if not meta:
            return None
        freq = meta.get("beijing_exam_frequency") or {}
        weight = meta.get("score_weight_proxy") or {}
        cov = meta.get("coverage_health") or {}
        return {
            "freq_tier": freq.get("freq_tier", "unobserved"),
            "weight_tier": weight.get("weight_tier", "unobserved"),
            "coverage_tier": cov.get("tier", "zero"),
            "active_count": int(cov.get("active_count", 0)),
            "priority_weight": self.exam_meta_priority_score(topic_id),
        }

    def get_track_candidates(self, session: Session, use_exam_meta: bool = True) -> Dict[str, List[str]]:
        """提取三条轨道的候选知识点/技能集合"""
        order = session.order
        st = lambda tid: self.engine.status_of(session, tid)

        # Track 1: Weak (已判定为 weak 或 shaky，或答错但待定点，或根因先修)
        weak_cands = []
        for tid in order:
            s_val = st(tid)
            if s_val in ("weak", "shaky"):
                weak_cands.append(tid)
            elif tid in session.attempts:
                # 答过且有错误记录
                att = session.attempts[tid]
                if att and any(x.get("result") in ("wrong", "skip") for x in att) and s_val != "mastered":
                    weak_cands.append(tid)

        # 若 weak 候选仍少，加入 weak 节点的直接先修
        for wid in list(weak_cands):
            for p in self.engine.prereqs.get(wid, []):
                pid = p["id"]
                if self.engine.is_testable(pid) and pid not in weak_cands and st(pid) != "mastered":
                    weak_cands.append(pid)

        # 针对薄弱微技能，若存在高信心错误（顽固错误图式），优先置顶排程 (2.0x 调度权重)
        # 若引擎加载了 topic_exam_meta 且启用加权，则以「北京考频 × 分值权重 × 弹药健康度」作为次级排序键
        has_meta = bool(use_exam_meta and getattr(self.engine, "topic_exam_meta", None))
        unique_weak = list(dict.fromkeys(weak_cands))
        unique_weak.sort(
            key=lambda tid: (
                -session.skill_weight_multipliers.get(tid, 1.0),
                0 if any(hce.get("topic_id") == tid or hce.get("first_error_skill") == tid for hce in session.high_confidence_errors) else 1,
                -self.exam_meta_priority_score(tid) if has_meta else 0.0,
            )
        )

        # Track 2: Unseen (在 order 中从未测试过、无答题记录且未锁定的节点)
        unseen_cands = [
            tid for tid in order
            if tid not in session.attempts and st(tid) in ("unknown", "tentative")
            and self.engine.is_testable(tid)
        ]
        if has_meta and len(unseen_cands) > 1:
            unseen_cands.sort(key=lambda tid: -self.exam_meta_priority_score(tid))

        # Track 3: Maintenance (处于 tentative 置信度累积待锁定、或早期 mastered 需防遗忘/交错验证)
        maint_cands = []
        for tid in order:
            s_obj = session.status.get(tid, {})
            s_val = s_obj.get("s")
            # tentative 祖先节点是最高优先级的交错验证对象
            if s_val == "tentative":
                maint_cands.append(tid)
            elif s_val == "mastered" and s_obj.get("src") == "direct":
                # 早期掌握的节点加入防遗忘池
                if tid in session.attempts and len(session.attempts[tid]) >= 1:
                    maint_cands.append(tid)

        return {
            "weak": unique_weak,
            "unseen": list(dict.fromkeys(unseen_cands)),
            "maintenance": list(dict.fromkeys(maint_cands))
        }

    def pick_next_track(self, session: Session) -> str:
        """根据历史分布与 5:3:2 目标动态判定下一道题应当分配给哪条轨道"""
        history = session.track_history
        total = len(history)
        if total == 0:
            return "unseen"  # 首题从盲区/目标出发

        counts = {
            "weak": sum(1 for t in history if t == "weak"),
            "unseen": sum(1 for t in history if t == "unseen"),
            "maintenance": sum(1 for t in history if t == "maintenance"),
        }

        # 计算各轨道的配额缺口: deficit = target_ratio * (total + 1) - current_count
        deficits = {
            k: (self.RATIOS[k] * (total + 1)) - counts[k]
            for k in ("weak", "unseen", "maintenance")
        }

        # 优先选择缺额最大的轨道
        sorted_tracks = sorted(deficits.keys(), key=lambda k: deficits[k], reverse=True)
        return sorted_tracks[0]

    def schedule_next(self, session: Session) -> Optional[Dict[str, Any]]:
        """
        三轨调度器主入口：
        返回包含 topicId, question, attempt, track 的推荐题
        """
        if len(session.answers) >= session.limit:
            return None

        cands = self.get_track_candidates(session)
        preferred_track = self.pick_next_track(session)

        # 尝试按 preferred_track -> 其余缺额轨道 进行自适应降级回退
        track_order = [preferred_track] + [t for t in ("weak", "unseen", "maintenance") if t != preferred_track]

        chosen_tid = None
        chosen_track = None

        for tr in track_order:
            cand_list = cands.get(tr, [])
            if cand_list:
                # 选取一个可测试的题目
                for tid in cand_list:
                    attempt = len(session.attempts.get(tid, [])) + 1
                    q = self.engine.pick_question(session, tid, attempt)
                    if q:
                        chosen_tid = tid
                        chosen_track = tr
                        break
            if chosen_tid:
                break

        # 如果三轨候选池均未直接命中，从 stack 或 order 中回退搜寻可用未决点
        if not chosen_tid:
            fallback_tid = self.engine.next_question(session)
            if fallback_tid:
                chosen_tid = fallback_tid
                chosen_track = "unseen" if fallback_tid not in session.attempts else "weak"

        if not chosen_tid:
            return None

        attempt = len(session.attempts.get(chosen_tid, [])) + 1
        q = self.engine.pick_question(session, chosen_tid, attempt)
        if not q:
            return None

        res = {
            "topicId": chosen_tid,
            "question": q,
            "attempt": attempt,
            "track": chosen_track or "unseen"
        }
        badge = self.get_exam_meta_badge(chosen_tid)
        if badge is not None:
            res["exam_meta_badge"] = badge
        return res


class DiagnosticEngine:
    """初中数学混合动力认知诊断与图谱自适应核心引擎"""

    def __init__(
        self,
        topics: List[Dict[str, Any]],
        dependencies: List[Dict[str, Any]],
        questions: Optional[List[Dict[str, Any]]] = None,
        legacy_ancestor_inference: bool = True,
        models: Optional[List[Dict[str, Any]]] = None,
        topic_exam_meta: Optional[Dict[str, Any]] = None,
    ):
        self.topics = topics
        self.dependencies = dependencies
        self.by_id: Dict[str, Dict[str, Any]] = {t["id"]: t for t in topics}
        self.index: Dict[str, int] = {t["id"]: i for i, t in enumerate(topics)}
        self.legacy_ancestor_inference = legacy_ancestor_inference
        self.models = models or []
        self.topic_exam_meta: Dict[str, Dict[str, Any]] = topic_exam_meta or {}

        self.graph = nx.DiGraph()
        self.prereqs: Dict[str, List[Dict[str, Any]]] = {t["id"]: [] for t in topics}
        self.dependents: Dict[str, List[Dict[str, Any]]] = {t["id"]: [] for t in topics}

        for t in topics:
            self.graph.add_node(
                t["id"],
                name=t.get("name", t["id"]),
                external=t.get("external", False),
                topic=t
            )

        seen_deps = set()
        for d in dependencies:
            tid = d.get("topicId")
            pid = d.get("prerequisiteId")
            if not tid or not pid or tid not in self.by_id or pid not in self.by_id:
                continue
            key = (tid, pid)
            if key in seen_deps:
                continue
            seen_deps.add(key)
            strength = "soft" if d.get("strength") == "soft" else "hard"
            reason = d.get("reason", "")

            self.graph.add_edge(pid, tid, strength=strength, reason=reason)
            self.prereqs[tid].append({"id": pid, "strength": strength, "reason": reason})
            self.dependents[pid].append({"id": tid, "strength": strength})

        # 排序：先修按 hard 优先、再 soft，同级按 topics 索引
        for tid in self.prereqs:
            self.prereqs[tid].sort(
                key=lambda e: (0 if e["strength"] == "hard" else 1, self.index.get(e["id"], 0))
            )
        for pid in self.dependents:
            self.dependents[pid].sort(
                key=lambda e: self.index.get(e["id"], 0)
            )

        # 构建题库
        self.bank: Dict[str, List[Dict[str, Any]]] = {t["id"]: [] for t in topics}
        from_file = 0
        if questions:
            for q in questions:
                qid_tid = q.get("topicId") or q.get("topic_id")
                skills_to_mount = set()
                if qid_tid:
                    skills_to_mount.add(qid_tid)
                raw_skills = q.get("skills") or (q.get("labels") or {}).get("skills") or []
                for sk in raw_skills:
                    skills_to_mount.add(sk)

                for stid in skills_to_mount:
                    if stid in self.bank and not self.by_id[stid].get("external"):
                        if not any(x.get("id") == q.get("id") for x in self.bank[stid]):
                            q_inst = dict(q)
                            q_inst["topicId"] = stid
                            self.bank[stid].append(q_inst)
                            from_file += 1

        for t in topics:
            tid = t["id"]
            dq = t.get("diagnostic_question")
            if not t.get("external") and not self.bank[tid] and dq and dq.get("question"):
                self.bank[tid].append({
                    "id": f"{tid}_q1",
                    "topicId": tid,
                    "difficulty": "standard",
                    "type": "legacy",
                    "prompt": dq["question"],
                    "answer": dq.get("answer", ""),
                    "explanation": ""
                })

        for tid in self.bank:
            self.bank[tid].sort(key=parse_qnum)

        self.has_bank = from_file > 0
        self._anc_cache: Dict[str, Set[str]] = {}
        self.scheduler = TrioTrackScheduler(self)

    @classmethod
    def from_data_dir(
        cls,
        data_dir: str,
        legacy_ancestor_inference: bool = False,
        slice_only_gradable: bool = True,
    ) -> "DiagnosticEngine":
        try:
            from engine.slice_repository import load_active_slices
        except ImportError:
            from slice_repository import load_active_slices

        topics_file = os.path.join(data_dir, "topics.json")
        deps_file = os.path.join(data_dir, "dependencies.json")
        qs_file = os.path.join(data_dir, "questions.json")
        models_file = os.path.join(data_dir, "models.json")

        with open(topics_file, "r", encoding="utf-8") as f:
            topics = json.load(f)
        with open(deps_file, "r", encoding="utf-8") as f:
            deps = json.load(f)
        questions = None
        if os.path.exists(qs_file):
            with open(qs_file, "r", encoding="utf-8") as f:
                questions = json.load(f)

        # 通过唯一适配器加载干净活跃切片：在线测评池默认仅挂载可机判且允许闭卷投放的题 (slice_only_gradable=True)
        all_active_slices = load_active_slices(
            data_dir, only_gradable=False, exclude_blocking=True
        )
        bank_slices = (
            [
                it for it in all_active_slices
                if it.get("gradable")
                and it.get("answer_final")
                and it.get("allow_closed_book", True)
            ]
            if slice_only_gradable
            else [it for it in all_active_slices if it.get("allow_closed_book", True)]
        )
        if bank_slices:
            if questions is None:
                questions = []
            questions.extend(bank_slices)

        models = None
        if os.path.exists(models_file):
            with open(models_file, "r", encoding="utf-8") as f:
                m_doc = json.load(f)
                models = m_doc.get("models")
        topic_exam_meta = None
        exam_meta_file = os.path.join(data_dir, "topic_exam_meta.json")
        if os.path.exists(exam_meta_file):
            with open(exam_meta_file, "r", encoding="utf-8") as f:
                em_doc = json.load(f)
                topic_exam_meta = em_doc.get("items") or {}
        inst = cls(
            topics,
            deps,
            questions,
            legacy_ancestor_inference=legacy_ancestor_inference,
            models=models,
            topic_exam_meta=topic_exam_meta,
        )
        inst.all_active_slices = all_active_slices
        return inst

    def is_testable(self, topic_id: str) -> bool:
        t = self.by_id.get(topic_id)
        return bool(t and not t.get("external") and self.bank.get(topic_id))

    def ancestors(self, targets: Any) -> Set[str]:
        if isinstance(targets, str):
            targets = [targets]
        out: Set[str] = set()

        def _rec(cur_id: str):
            if cur_id in self._anc_cache:
                return self._anc_cache[cur_id]
            res = set()
            for p in self.prereqs.get(cur_id, []):
                pid = p["id"]
                res.add(pid)
                res.update(_rec(pid))
            self._anc_cache[cur_id] = res
            return res

        for tid in targets:
            out.update(_rec(tid))
        return out

    def get_ancestor_decay_info(self, topic_id: str) -> Dict[str, Dict[str, Any]]:
        """
        计算从 topic_id 向上回溯的所有祖先节点的拓扑最短距离与依赖强度 (hard / soft)。
        采用广度优先遍历 (BFS)，记录最短距离与路径依赖特征。
        返回: {anc_id: {"distance": int, "is_hard": bool}}
        """
        decay_info: Dict[str, Dict[str, Any]] = {}
        queue = [(topic_id, 0, True)]
        visited = {topic_id: 0}

        while queue:
            cur, d, cur_hard = queue.pop(0)
            for prereq in self.prereqs.get(cur, []):
                pid = prereq["id"]
                edge_hard = (prereq.get("strength") != "soft")
                path_hard = cur_hard and edge_hard
                new_dist = d + 1
                if pid not in visited or new_dist < visited[pid]:
                    visited[pid] = new_dist
                    decay_info[pid] = {"distance": new_dist, "is_hard": path_hard}
                    queue.append((pid, new_dist, path_hard))
        return decay_info

    def topo_sort(self, ids: Any) -> List[str]:
        id_set = set(ids)
        indeg = {i: 0 for i in id_set}
        for i in id_set:
            indeg[i] = sum(1 for p in self.prereqs[i] if p["id"] in id_set)

        ready = [i for i in id_set if indeg[i] == 0]
        order = []
        while ready:
            ready.sort(key=lambda x: self.index.get(x, 0))
            node = ready.pop(0)
            order.append(node)
            for d in self.dependents.get(node, []):
                did = d["id"]
                if did in id_set:
                    indeg[did] -= 1
                    if indeg[did] == 0:
                        ready.append(did)

        if len(order) != len(id_set):
            raise ValueError("拓扑排序失败：先修子图中存在环路")
        return order

    def subgraph(self, targets: List[str]) -> Dict[str, Any]:
        nodes_set = set(targets)
        nodes_set.update(self.ancestors(targets))
        sorted_nodes = self.topo_sort(nodes_set)
        return {"nodes": sorted_nodes, "set": nodes_set}

    def create_session(
        self,
        targets: List[str],
        limit: Optional[int] = None,
        mode: str = "target",
        seed: str = "default",
        avoid: Optional[List[str]] = None
    ) -> Session:
        ts = list(dict.fromkeys(targets))
        if not ts:
            raise ValueError("至少需要一个目标知识点")
        for tid in ts:
            if tid not in self.by_id:
                raise ValueError(f"未知知识点: {tid}")

        is_screen = (mode == "screen")
        default_lim = SCREEN_LIMIT if is_screen else DEFAULT_LIMIT
        lim = max(1, int(default_lim if limit is None else limit))

        if is_screen:
            sub = {"nodes": self.topo_sort(ts)}
        elif mode == "sliced_mother":
            # 中考母题切片模式：聚焦初中知识树，排除小学跨学段先修
            mid_ancs = {anc for anc in self.ancestors(ts) if not anc.startswith("cnm_p")}
            nodes_set = set(ts) | mid_ancs
            sub = {"nodes": self.topo_sort(nodes_set), "set": nodes_set}
        else:
            sub = self.subgraph(ts)
        pos = {tid: i for i, tid in enumerate(sub["nodes"])}

        stack = [t for t in ts if self.is_testable(t)]
        stack.sort(key=lambda x: pos.get(x, 0), reverse=True)

        return Session(
            targets=ts,
            limit=lim,
            order=sub["nodes"],
            stack=stack,
            mode=mode,
            scope=list(ts) if is_screen else None,
            seed=seed,
            avoid=avoid
        )

    def pick_question(self, session: Session, topic_id: str, attempt: int) -> Optional[Dict[str, Any]]:
        all_qs = self.bank.get(topic_id, [])
        tried_qids = {a.get("qid") for a in session.attempts.get(topic_id, [])}
        pool = [q for q in all_qs if q.get("id") not in tried_qids]
        if not pool:
            return None

        avoid_set = set(session.avoid or [])

        def fresh_first(lst: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            f = [q for q in lst if q.get("id") not in avoid_set]
            return f if f else lst

        if attempt <= 1:
            cand = fresh_first(pool)
            non_adv = [q for q in cand if rank_of(q) < 2]
            if non_adv:
                cand = non_adv
        else:
            first_qid = session.attempts[topic_id][0].get("qid") if session.attempts.get(topic_id) else None
            first_q = next((q for q in all_qs if q.get("id") == first_qid), None)
            r0 = rank_of(first_q) if first_q else 1
            tiers = [
                [q for q in pool if rank_of(q) == 0],
                [q for q in pool if rank_of(q) == r0],
                [q for q in pool if rank_of(q) < r0]
            ]
            hit = next((t for t in tiers if t), None)
            if hit:
                cand = fresh_first(hit)
            else:
                lowest_rank = min(rank_of(q) for q in pool)
                cand = fresh_first([q for q in pool if rank_of(q) == lowest_rank])

        if session.mode == "sliced_mother":
            with_hints = [q for q in cand if q.get("hints")]
            if with_hints:
                cand = with_hints

        rnd = pseudo_rand01(session.seed, f"{topic_id}|{attempt}")
        idx = min(len(cand) - 1, int(rnd * len(cand)))
        return cand[idx]

    def next_question(self, session: Session) -> Optional[str]:
        if len(session.answers) >= session.limit:
            return None
        for tid in session.stack:
            if tid not in session.status and self.is_testable(tid):
                return tid
        return None

    def next_item(self, session: Session) -> Optional[Dict[str, Any]]:
        tid = self.next_question(session)
        if not tid:
            return None
        attempt = len(session.attempts.get(tid, [])) + 1
        q = self.pick_question(session, tid, attempt)
        if not q:
            return None
        return {
            "topicId": tid,
            "question": q,
            "attempt": attempt
        }

    def schedule_next_item(self, session: Session) -> Optional[Dict[str, Any]]:
        """三轨调度器接口：按 50% 补弱 + 30% 盲区 + 20% 维护 进行自适应推荐"""
        return self.scheduler.schedule_next(session)

    def update_bayesian_skills(
        self,
        session: Session,
        skills: List[str],
        result: str,
        failed_skill: Optional[str] = None,
        is_high_confidence_error: bool = False,
        is_low_confidence_correct: bool = False,
        is_g6_blocked: bool = False,
        item_type: Optional[str] = None
    ):
        """
        基于题型先验的在线合取贝叶斯微技能更新 (Conjunctive Bayesian Skill Updater)：
        - 支持题型级先验 (选择题 guess=0.25/slip=0.10, 填空题 guess=0.05/slip=0.15 等)；
        - correct: P(s|Y=1) 上升；
        - wrong: 若有 failed_skill，重点靶向降权；
                 若未指定首错，合取模型按当前掌握概率最低项 (瓶颈项) 优先承担失误责任分摊；
        - is_high_confidence_error: 超矫正效应认知预警，失误概率断崖式惩罚降权；
        - is_low_confidence_correct: 低信心猜对，提升受限，后验稳妥保持在待定/先验累积区间；
        - is_g6_blocked: G6硬门禁触发，后验概率严格限制在 tentative 区间(<=0.65)。
        """
        is_corr = (result == "correct")
        cur_guess, cur_slip = get_item_priors(item_type)

        # 针对无 failed_skill 且答错时的合取瓶颈项识别
        bottlenecks = set()
        if not is_corr and not is_high_confidence_error and not failed_skill and skills:
            priors_map = {sk: session.skills_posterior.get(sk, INITIAL_PRIOR) for sk in skills}
            min_prior = min(priors_map.values())
            bottlenecks = {sk for sk, p in priors_map.items() if abs(p - min_prior) < 1e-5}

        for sk in skills:
            prior = session.skills_posterior.get(sk, INITIAL_PRIOR)
            if is_corr:
                if is_g6_blocked:
                    # G6门禁：AI辅助或高阶提示答对，掌握概率提升受限，后验上限锁定在 0.65 (tentative级别)
                    p_y1_given_1 = 0.55
                    p_y1_given_0 = 0.45
                elif is_low_confidence_correct:
                    # 猜对：未掌握却猜对的概率极高，掌握提升幅度受限
                    p_y1_given_1 = 0.60
                    p_y1_given_0 = 0.50
                else:
                    p_y1_given_1 = 1.0 - cur_slip
                    p_y1_given_0 = cur_guess
                denom = p_y1_given_1 * prior + p_y1_given_0 * (1.0 - prior)
                post = (p_y1_given_1 * prior) / denom if denom > 0 else prior
                if is_g6_blocked:
                    post = min(post, 0.65)
            else:
                if is_high_confidence_error:
                    # 超矫正效应认知预警：几乎不可能是偶然失误，断崖式降权
                    p_y0_given_1 = 0.05
                    p_y0_given_0 = 0.95
                elif failed_skill:
                    if sk == failed_skill:
                        # 首错步骤微技能进行重点重度降权
                        p_y0_given_1 = cur_slip
                        p_y0_given_0 = 1.0 - (cur_guess * 0.5)
                    else:
                        # 伴随技能轻度微调
                        p_y0_given_1 = 0.35
                        p_y0_given_0 = 0.65
                else:
                    # 合取模型多微技能分摊：瓶颈项承担主要失误权重，其余项次要分摊
                    if sk in bottlenecks:
                        p_y0_given_1 = cur_slip
                        p_y0_given_0 = 1.0 - cur_guess
                    else:
                        p_y0_given_1 = 0.30
                        p_y0_given_0 = 0.70

                denom = p_y0_given_1 * prior + p_y0_given_0 * (1.0 - prior)
                post = (p_y0_given_1 * prior) / denom if denom > 0 else prior

            session.skills_posterior[sk] = round(max(0.01, min(0.99, post)), 4)

    def apply_answer(
        self,
        session: Session,
        topic_id: str,
        result: str,
        extra: Optional[Dict[str, Any]] = None
    ) -> Session:
        """
        应用学生作答结果：
        - 支持多微技能 Q 矩阵贝叶斯后验概率更新；
        - 支持祖先节点先验置信度累积 (tentative)；
        - 记录三轨排程历史与首错步骤；
        - 记录作答信心 (confidence: 1蒙/2准/3定) 与答题用时 (duration_sec)；
        - 识别高信心错误（顽固错误图式）并赋予 2.0 倍补弱排程权重；
        - 识别低信心猜对并安全保留为 tentative 状态；
        - 支持 legacy_ancestor_inference 兼容开关。
        """
        if result not in RESULTS:
            raise ValueError(f"作答结果必须是 {RESULTS} 之一，得到: {result}")
        if topic_id not in self.by_id:
            raise ValueError(f"未知知识点: {topic_id}")

        s = session.clone()
        if topic_id in s.status and s.status[topic_id].get("s") not in ("tentative",):
            del s.status[topic_id]
            s.attempts[topic_id] = []

        prev_attempts = s.attempts.get(topic_id, [])
        attempt_num = len(prev_attempts) + 1
        
        # 优先使用 extra 指定的具体题目或 qid
        q = None
        if extra and extra.get("question"):
            q = extra["question"]
            qid = q.get("id")
        elif extra and extra.get("qid"):
            qid = extra["qid"]
            q = next((item for item in self.bank.get(topic_id, []) if item.get("id") == qid), None)
        else:
            q = self.pick_question(s, topic_id, attempt_num)
            qid = q.get("id") if q else None

        rec = {"id": topic_id, "qid": qid, "result": result}
        if extra and extra.get("text"):
            rec["text"] = str(extra["text"])

        # 行动项 2: 提取作答信心与答题秒表用时
        confidence = int(extra.get("confidence", 2)) if extra and extra.get("confidence") is not None else 2
        duration_sec = float(extra.get("duration_sec", 0.0)) if extra and extra.get("duration_sec") is not None else 0.0
        rec["confidence"] = confidence
        rec["duration_sec"] = duration_sec

        # 行动项 3: G6 AI 使用硬门禁检测
        ai_assisted = bool(extra.get("ai_assisted", False)) if extra else False
        hint_level = str(extra.get("hint_level", "H0")).upper() if extra else "H0"
        is_g6_blocked = bool(extra.get("is_g6_blocked", False)) if extra else False
        if not is_g6_blocked and (ai_assisted or hint_level in ("H3", "H4")):
            is_g6_blocked = True

        rec["ai_assisted"] = ai_assisted
        rec["hint_level"] = hint_level
        rec["is_g6_blocked"] = is_g6_blocked

        is_hce = (confidence == 3 and result in ("wrong", "skip"))
        is_lcc = (confidence == 1 and result == "correct")

        rec["is_high_confidence_error"] = is_hce
        rec["is_low_confidence_correct"] = is_lcc

        if qid:
            s.confidence_records[qid] = confidence
            s.duration_records[qid] = duration_sec
        s.confidence_records[topic_id] = confidence
        s.duration_records[topic_id] = duration_sec

        # 记录分配轨道 (Track)
        track = extra.get("track") if extra and extra.get("track") else None
        if not track:
            # 自动推断当前轨道
            if topic_id in s.attempts and any(x.get("result") in ("wrong", "skip") for x in s.attempts[topic_id]):
                track = "weak"
            elif s.status.get(topic_id, {}).get("s") == "tentative":
                track = "maintenance"
            else:
                track = "unseen"

        s.track_history.append(track)
        rec["track"] = track

        # 多微技能与首错步骤更新
        skills = extra.get("skills") if extra and extra.get("skills") else (q.get("skills") if q and q.get("skills") else [topic_id])
        failed_sk = extra.get("first_error_skill") if extra else None
        if failed_sk:
            s.first_error_steps[qid or topic_id] = failed_sk
            if failed_sk not in skills:
                skills = list(skills) + [failed_sk]

        if is_hce:
            # 高信心错误（顽固错误图式）：自动打标并对该微技能赋予 2.0 倍补弱排程权重
            target_sk_keys = [failed_sk] if failed_sk else (skills if skills else [topic_id])
            for tsk in target_sk_keys:
                s.skill_weight_multipliers[tsk] = round(s.skill_weight_multipliers.get(tsk, 1.0) * 2.0, 2)
            s.high_confidence_errors.append({
                "qid": qid,
                "topic_id": topic_id,
                "first_error_skill": failed_sk,
                "skills": list(skills),
                "duration_sec": duration_sec,
                "confidence": confidence,
                "result": result
            })

        item_type = extra.get("type") or extra.get("item_type") if extra else None
        if not item_type and q:
            item_type = q.get("type") or q.get("question_type")

        self.update_bayesian_skills(
            s, skills, result,
            failed_skill=failed_sk,
            is_high_confidence_error=is_hce,
            is_low_confidence_correct=is_lcc,
            is_g6_blocked=is_g6_blocked,
            item_type=item_type
        )

        s.answers.append(rec)
        new_attempts = prev_attempts + [{"qid": qid, "result": result}]
        s.attempts[topic_id] = new_attempts
        nth = len(new_attempts)

        if result == "correct":
            if is_g6_blocked:
                # 行动项 3: G6 硬门禁规则：若 ai_assisted is True 或使用的提示等级 hint_level >= 'H3'，
                # 即便作答结果正确，系统强制阻断将其写入 mastered 掌握状态，
                # 只能判定为 assisted 或最多累积先验置信度为 tentative，绝不可作为专项退出判据
                s.status[topic_id] = {
                    "s": "assisted",
                    "src": "g6_ai_guard",
                    "confidence": 0.55,
                    "ai_assisted": ai_assisted,
                    "hint_level": hint_level,
                    "g6_blocked": True
                }
                decay_map = self.get_ancestor_decay_info(topic_id)
                for anc in self.ancestors(topic_id):
                    cur_status = s.status.get(anc, {}).get("s")
                    if cur_status != "mastered":
                        cur_conf = s.ancestor_confidence.get(anc, 0.40)
                        info = decay_map.get(anc, {"distance": 1, "is_hard": True})
                        dist = info.get("distance", 1)
                        is_hard = info.get("is_hard", True)
                        edge_w = HARD_DEP_WEIGHT if is_hard else SOFT_DEP_WEIGHT
                        inc = min(0.05, 0.05 * (ANCESTOR_DECAY_FACTOR ** (dist - 1)) * edge_w)
                        new_conf = round(min(0.60, cur_conf + inc), 3)
                        s.ancestor_confidence[anc] = new_conf
                        s.status[anc] = {
                            "s": "tentative",
                            "src": "accumulated_prior_assisted",
                            "confidence": new_conf,
                            "dist": dist,
                            "is_hard": is_hard
                        }
            elif is_lcc:
                # 行动项 2：低信心猜对，不直接判定 mastered，仅记为 tentative 并保留待定置信度
                s.status[topic_id] = {
                    "s": "tentative",
                    "src": "low_confidence_guess",
                    "confidence": 0.58
                }
            elif nth == 1:
                s.status[topic_id] = {"s": "mastered", "src": "direct"}

                if self.legacy_ancestor_inference:
                    # 旧版兼容模式：硬判定所有祖先为 mastered
                    for anc in self.ancestors(topic_id):
                        if anc not in s.status:
                            s.status[anc] = {"s": "mastered", "src": "inferred"}
                else:
                    # 混合动力模式：纠正祖先过度激进推导，废除固定+0.35硬累加，
                    # 改为带衰减传播（区分 hard/soft 依赖，单次增量上限 0.15，衰减因子 0.5）
                    decay_map = self.get_ancestor_decay_info(topic_id)
                    for anc in self.ancestors(topic_id):
                        cur_status = s.status.get(anc, {}).get("s")
                        if cur_status != "mastered":
                            cur_conf = s.ancestor_confidence.get(anc, 0.40)
                            info = decay_map.get(anc, {"distance": 1, "is_hard": True})
                            dist = info.get("distance", 1)
                            is_hard = info.get("is_hard", True)
                            edge_w = HARD_DEP_WEIGHT if is_hard else SOFT_DEP_WEIGHT
                            inc = min(CONFIDENCE_STEP_MAX, CONFIDENCE_STEP_MAX * (ANCESTOR_DECAY_FACTOR ** (dist - 1)) * edge_w)
                            new_conf = round(min(0.95, cur_conf + inc), 3)
                            s.ancestor_confidence[anc] = new_conf
                            s.status[anc] = {
                                "s": "tentative",
                                "src": "accumulated_prior",
                                "confidence": new_conf,
                                "dist": dist,
                                "is_hard": is_hard
                            }
            else:
                # 第 2 题答对 -> 判定不稳 (shaky)
                s.status[topic_id] = {"s": "shaky", "src": "direct"}
        elif nth == 1 and self.pick_question(s, topic_id, 2):
            # 第 1 题错但有第 2 题，保留在栈顶等待验证
            pass
        else:
            # 确认薄弱
            s.status[topic_id] = {"s": "weak", "src": "direct"}
            # 降级所有依赖该薄弱点的先验祖先置信度
            scope_set = set(s.scope) if s.scope else None
            push_prereqs = [
                p["id"] for p in self.prereqs.get(topic_id, [])
                if self.is_testable(p["id"]) and p["id"] not in s.status and (not scope_set or p["id"] in scope_set)
            ]
            push_set = set(push_prereqs)
            # 深度优先回溯：将先修压入栈顶
            s.stack = push_prereqs + [x for x in s.stack if x not in push_set]

        return s

    def status_of(self, session: Session, topic_id: str) -> str:
        st = session.status.get(topic_id)
        if st:
            return st["s"]
        if len(session.answers) >= session.limit:
            a = session.attempts.get(topic_id)
            if a and len(a) == 1 and a[0].get("result") != "correct":
                return "weak"
        return "unknown"

    def get_track_stats(self, session: Session) -> Dict[str, Any]:
        """获取当前三轨出题统计分布"""
        history = session.track_history
        total = len(history)
        counts = {
            "weak": sum(1 for t in history if t == "weak"),
            "unseen": sum(1 for t in history if t == "unseen"),
            "maintenance": sum(1 for t in history if t == "maintenance"),
        }
        shares = {
            k: (counts[k] / total if total > 0 else 0.0)
            for k in counts
        }
        return {
            "total": total,
            "counts": counts,
            "shares": shares,
            "target_shares": TrioTrackScheduler.RATIOS
        }

    def summarize(self, session: Session) -> Dict[str, Any]:
        """生成全面的混合动力自适应诊断报告"""
        nodes = session.order
        st = lambda tid: self.status_of(session, tid)

        mastered = [tid for tid in nodes if st(tid) == "mastered"]
        tentative = [tid for tid in nodes if st(tid) == "tentative"]
        shaky = [tid for tid in nodes if st(tid) == "shaky"]
        weak = [tid for tid in nodes if st(tid) == "weak"]
        untested = [tid for tid in nodes if st(tid) == "unknown"]

        # 根因识别：自身 weak，且其所有先修都不为 weak 的节点
        roots = []
        for tid in weak:
            pre_weak = any(st(p["id"]) == "weak" for p in self.prereqs.get(tid, []))
            if not pre_weak:
                unk = [p["id"] for p in self.prereqs.get(tid, []) if st(p["id"]) in ("unknown", "tentative")]
                testable_unk = [u for u in unk if self.is_testable(u)]
                scope_set = set(session.scope) if session.scope else None
                roots.append({
                    "id": tid,
                    "name": self.by_id[tid].get("name", tid),
                    "pendingPrereqs": [u for u in testable_unk if not scope_set or u in scope_set],
                    "externalPrereqs": [u for u in unk if not self.is_testable(u)]
                })

        # 靶向学习与修复路径
        in_sub = set(nodes)
        reach = set(r["id"] for r in roots) | set(shaky)
        queue = list(reach)
        while queue:
            cur = queue.pop(0)
            for d in self.dependents.get(cur, []):
                did = d["id"]
                if did in in_sub and did not in reach:
                    reach.add(did)
                    queue.append(did)

        root_set = {r["id"] for r in roots}
        target_set = set(session.targets)
        topo_pos = {tid: i for i, tid in enumerate(nodes)}

        path = [
            {
                "id": tid,
                "name": self.by_id[tid].get("name", tid),
                "status": st(tid),
                "isRoot": tid in root_set,
                "isTarget": tid in target_set
            }
            for tid in nodes if tid in reach and st(tid) != "mastered"
        ]
        path.sort(key=lambda x: topo_pos.get(x["id"], 0))

        next_q = self.next_question(session)
        track_stats = self.get_track_stats(session)

        return {
            "mode": session.mode,
            "targets": session.targets,
            "asked": len(session.answers),
            "limit": session.limit,
            "finished": next_q is None,
            "mastered": mastered,
            "tentative": tentative,
            "shaky": shaky,
            "weak": weak,
            "untested": untested,
            "roots": roots,
            "path": path,
            "track_stats": track_stats,
            "skills_posterior": session.skills_posterior,
            "first_error_steps": session.first_error_steps,
            "high_confidence_errors": session.high_confidence_errors,
            "skill_weight_multipliers": session.skill_weight_multipliers,
            "duration_records": session.duration_records,
            "confidence_records": session.confidence_records
        }

    def select_greedy_set_cover(
        self,
        target_skills_status: Optional[Dict[str, str]] = None,
        candidate_pool: Optional[List[Dict[str, Any]]] = None,
        skill_weights: Optional[Dict[str, float]] = None,
        target_mother_count: int = 12,
        target_short_count: int = 20,
        max_total_items: int = 80,
        min_coverage_ratio: float = 0.95,
        high_confidence_error_skills: Optional[Set[str]] = None
    ) -> Dict[str, Any]:
        """
        DiagnosticEngine 加权贪心集合覆盖入口方法：
        自动从全库汇集候选池，根据目标微技能与状态执行最少覆盖题集优选。
        """
        if candidate_pool is None:
            pool = []
            seen_qids = set()
            for qlist in self.bank.values():
                for q in qlist:
                    qid = str(q.get("id", ""))
                    if qid not in seen_qids:
                        seen_qids.add(qid)
                        pool.append(q)
            candidate_pool = pool

        if target_skills_status is None:
            target_skills_status = {
                t["id"]: "unseen" for t in self.topics if not t.get("external") and self.is_testable(t["id"])
            }

        return greedy_set_cover_selection(
            candidate_pool=candidate_pool,
            target_skills_status=target_skills_status,
            skill_weights=skill_weights,
            target_mother_count=target_mother_count,
            target_short_count=target_short_count,
            max_total_items=max_total_items,
            min_coverage_ratio=min_coverage_ratio,
            high_confidence_error_skills=high_confidence_error_skills
        )


class HybridDiagnosticEngine(DiagnosticEngine):
    """
    混合动力自适应诊断引擎（默认关闭过度激进祖先硬推导，启用先验置信度累积）
    """
    def __init__(
        self,
        topics: List[Dict[str, Any]],
        dependencies: List[Dict[str, Any]],
        questions: Optional[List[Dict[str, Any]]] = None,
        legacy_ancestor_inference: bool = False,
        models: Optional[List[Dict[str, Any]]] = None,
        topic_exam_meta: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            topics=topics,
            dependencies=dependencies,
            questions=questions,
            legacy_ancestor_inference=legacy_ancestor_inference,
            models=models,
            topic_exam_meta=topic_exam_meta,
        )


# 规范化算法全称导出：基于题型先验的在线合取贝叶斯微技能更新器 (Conjunctive Bayesian Skill Updater)
ConjunctiveBayesianSkillUpdater = HybridDiagnosticEngine
ConjunctiveBayesianUpdater = HybridDiagnosticEngine

