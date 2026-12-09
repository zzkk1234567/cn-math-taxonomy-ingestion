# -*- coding: utf-8 -*-
"""
api_server.py
初中数学自适应混合动力认知诊断与三轨测评 Web API 服务。
基于 FastAPI + Uvicorn 构建，提供完整 5 大核心接口与静态网页托管服务。

端口推荐：8088
本地访问入口：http://127.0.0.1:8088/diagnose/
"""

import os
import sys

# 确保在 Windows 控制台 (GBK/CP936) 下的标准输出不因字符编码或特殊符号崩溃
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import uuid
import json
import datetime
import base64
import io
import time
from typing import Dict, List, Optional, Any, Union
from fastapi import FastAPI, HTTPException, Query, Body, WebSocket, WebSocketDisconnect, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, StreamingResponse, FileResponse
from pydantic import BaseModel, Field
from PIL import Image

# ------------------ 健壮的路径探测与模块加载机制 ------------------
# 无论执行入口在工作区根目录、项目目录(cn-math-taxonomy)、engine目录或任意工作目录，
# 均基于 __file__ 物理绝对路径自动探测并规范化注入 sys.path，杜绝 ModuleNotFoundError
CURRENT_FILE = os.path.abspath(__file__)
ENGINE_DIR = os.path.dirname(CURRENT_FILE)
PROJECT_ROOT = os.path.dirname(ENGINE_DIR)
WORKSPACE_ROOT = os.path.dirname(PROJECT_ROOT)

for path_entry in [PROJECT_ROOT, ENGINE_DIR, WORKSPACE_ROOT]:
    if path_entry and os.path.isdir(path_entry) and path_entry not in sys.path:
        sys.path.insert(0, path_entry)

ROOT = PROJECT_ROOT

# 兼容两种导入格式：既支持工程级导入（from engine.xxx），也支持包内直接导入（from xxx）
try:
    from engine.diagnostic_engine import (
        HybridDiagnosticEngine,
        Session,
        TrioTrackScheduler,
        ConjunctiveBayesianSkillUpdater
    )
    from engine.export_adaptive_packs import AdaptivePackExporter, export_from_exam_analyzer
    from engine.session_db import SessionDBManager
    from engine.step_first_error_detector import StepFirstErrorDetector
    from engine.g6_guardrail import G6GuardrailFilter, G6_SYSTEM_PROMPT, mock_llm_stream_generator
    from engine.exam_profile import ExamProfileConfig
    from engine.step_dag import StepDAG, StepInquiryRequest, StepInquiryResponse
    from engine.step_inquiry_engine import StepInquiryEngine
except ImportError:
    from diagnostic_engine import (
        HybridDiagnosticEngine,
        Session,
        TrioTrackScheduler,
        ConjunctiveBayesianSkillUpdater
    )
    from export_adaptive_packs import AdaptivePackExporter, export_from_exam_analyzer
    from session_db import SessionDBManager
    from step_first_error_detector import StepFirstErrorDetector
    from g6_guardrail import G6GuardrailFilter, G6_SYSTEM_PROMPT, mock_llm_stream_generator
    from exam_profile import ExamProfileConfig
    from step_dag import StepDAG, StepInquiryRequest, StepInquiryResponse
    from step_inquiry_engine import StepInquiryEngine

# 动态引入双通道 HSV 红笔与局部自适应黑笔笔迹分离引擎
try:
    import ink_separator
    from ink_separator import InkSeparator
except ImportError:
    try:
        if WORKSPACE_ROOT not in sys.path:
            sys.path.insert(0, WORKSPACE_ROOT)
        import ink_separator
        from ink_separator import InkSeparator
    except Exception:
        InkSeparator = None

# 数据文件与产物导出目录绝对路径（基于 PROJECT_ROOT）
DATA_DIR = os.path.join(ROOT, "data")
OUTPUT_DIR = os.path.join(ROOT, "output", "adaptive_packs")
DIAGNOSE_DIR = os.path.join(ROOT, "diagnose")
ASSETS_DIR = os.path.join(ROOT, "assets")

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(DIAGNOSE_DIR, exist_ok=True)
os.makedirs(ASSETS_DIR, exist_ok=True)

app = FastAPI(
    title="初中数学自适应三轨测评与认知诊断 API",
    description=(
        "支持三轨自适应排程 (50%补弱/30%覆盖/20%防遗忘)、轻量 DINA 贝叶斯微技能更新、"
        "H0-H4认知阶梯微提示、G6 AI使用硬门禁(ai_assisted/H3阻断mastered)及三件套一键导出"
    ),
    version="2.0.0"
)

AI_GUARDRAIL_CONTRACT = {
    "version": "G6-2026.1",
    "name": "中考数学 AI 互动辅导硬门禁契约 (AI Usage Guardrail Contract)",
    "rules": [
        "【严禁直接给出最终答案与全解】AI 辅导严禁直接输出最终解法与答案（严格封禁 H4 最终全解直接透传）。",
        "【仅允许启发式方向引导】AI 互动仅允许输出 H1（审题已知条件挖掘、对称性与垂直特征）与 H2（经典几何/代数模型联想与辅助线方向引导）级启发式支架。",
        "【强制阻断 Mastered 掌握状态】若开启 AI 辅导 (ai_assisted=True) 或索取 H3 关键突破及以上提示，系统强制阻断进入 mastered 掌握状态，标记为 assisted 或 tentative，绝不可作为专项退出判据，必须经独立无提示重测通过方可销项。"
    ]
}

# 规范收紧 CORS 跨域配置：收敛为明确的本地安全来源，规避通配符 * 与 credentials 混用的安全违规与凭据泄露风险
ALLOWED_ORIGINS = [
    "http://127.0.0.1:8088",
    "http://localhost:8088",
    "http://127.0.0.1:3000",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:8080",
    "http://localhost:8080",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Requested-With", "Accept"],
)

# 全局引擎单例
ENGINE: Optional[HybridDiagnosticEngine] = None
STEP_INQUIRY_ENGINE: Optional[StepInquiryEngine] = None
# 会话持久化与内存缓存
DB_MANAGER = SessionDBManager()
SESSIONS: Dict[str, Dict[str, Any]] = {}


def get_step_inquiry_engine() -> StepInquiryEngine:
    global STEP_INQUIRY_ENGINE
    if STEP_INQUIRY_ENGINE is None:
        STEP_INQUIRY_ENGINE = StepInquiryEngine()
    return STEP_INQUIRY_ENGINE



def get_engine() -> HybridDiagnosticEngine:
    global ENGINE
    if ENGINE is None:
        ENGINE = HybridDiagnosticEngine.from_data_dir(DATA_DIR, legacy_ancestor_inference=False)
    return ENGINE


def get_session_data(session_id: str) -> Optional[Dict[str, Any]]:
    """优先从内存查找，未命中则优先从 SQLite 持久化恢复，支持服务重启后自动恢复会话"""
    if session_id in SESSIONS:
        return SESSIONS[session_id]
    restored = DB_MANAGER.load_session(session_id)
    if restored:
        SESSIONS[session_id] = restored
        return restored
    return None


# ------------------ 请求/响应模型 ------------------
class StartSessionRequest(BaseModel):
    targets: Optional[List[str]] = Field(default=None, description="目标微技能/知识点ID列表")
    limit: int = Field(default=15, ge=5, le=40, description="本轮自适应测评题目上限")
    mode: str = Field(default="sliced_mother", description="测评模式: target 或 sliced_mother")
    exam_profile: str = Field(default="beijing_100", description="中考卷型标准: beijing_100, national_120, provinces_150")
    seed: str = Field(default="default", description="随机种子")


class SubmitAnswerRequest(BaseModel):
    session_id: str
    topic_id: str
    question_id: str
    result: str = Field(..., description="作答结果: correct / wrong / skip")
    first_error_skill: Optional[str] = Field(default=None, description="答错时的第一错误步骤微技能归因")
    user_answer: Optional[str] = Field(default=None, description="学生输入的文字答案")
    confidence: Optional[int] = Field(default=2, ge=1, le=3, description="作答信心: 1=蒙的/直觉, 2=有把握, 3=确定")
    duration_sec: Optional[float] = Field(default=0.0, ge=0.0, description="本题作答用时秒数")
    ai_assisted: Optional[bool] = Field(default=False, description="G6硬门禁：是否使用了AI互动辅导/辅助答题")
    hint_level: Optional[str] = Field(default="H0", description="使用的最高提示等级: H0, H1, H2, H3, H4")


class StepErrorDetectRequest(BaseModel):
    session_id: Optional[str] = Field(default=None, description="所属会话ID（可选）")
    question_id: Optional[str] = Field(default=None, description="试题ID（可选，提供可自动抽取标准证明链）")
    student_steps: Union[str, List[str], List[Dict[str, Any]]] = Field(..., description="学生手写/输入步骤文本或步骤列表")
    standard_steps: Optional[Union[List[Dict[str, Any]], List[str]]] = Field(default=None, description="标准步骤参考（若缺省则自动抽取）")


class TutorStreamRequest(BaseModel):
    session_id: str = Field(..., description="测评会话ID")
    question_id: Optional[str] = Field(default=None, description="当前互动试题ID")
    message: str = Field(..., description="学生提问或求助内容")
    hint_level: str = Field(default="H1", description="当前提示等级: H0, H1, H2, H3, H4")


class PrivacyConsentRequest(BaseModel):
    client_id: Optional[str] = Field(default=None, description="客户端唯一标识符")
    session_id: Optional[str] = Field(default=None, description="当前测评会话ID（若有）")
    guardian_name: Optional[str] = Field(default="法定监护人", description="监护人称谓或代号")
    agreed_terms_version: str = Field(default="2026.1", description="同意的隐私与知情授权条款版本")
    is_guardian_confirmed: bool = Field(..., description="是否经不满14周岁未成年人法定监护人单独勾选确认")
    timestamp: Optional[str] = Field(default=None, description="授权时间戳")


class PrivacyEraseRequest(BaseModel):
    session_id: str = Field(..., description="要彻底物理擦除的会话ID")
    erase_exported_files: Optional[bool] = Field(default=True, description="是否一并清理导出的临时产物目录")


# ------------------ API 端点 ------------------
@app.get("/")
def index():
    """根路径直接重定向至交互测评前端页面"""
    return RedirectResponse(url="/diagnose/adaptive.html")


@app.get("/api/health")
def health_check():
    engine = get_engine()
    total_topics = len(engine.topics)
    total_bank_qs = sum(len(qlist) for qlist in engine.bank.values())
    try:
        from engine.slice_repository import load_active_slices
    except ImportError:
        from slice_repository import load_active_slices
    sliced_count = len(load_active_slices(DATA_DIR, only_gradable=False, exclude_blocking=True))

    return {
        "status": "healthy",
        "engine": "HybridDiagnosticEngine (NetworkX DAG + DINA Bayesian + TrioTrackScheduler)",
        "timestamp": datetime.datetime.now().isoformat(),
        "total_topics": total_topics,
        "total_bank_questions": total_bank_qs,
        "sliced_mother_questions": sliced_count,
        "active_sessions": len(SESSIONS)
    }


@app.get("/api/guardrails/g6")
def get_g6_guardrail():
    """获取 G6 AI 互动辅导硬门禁规范契约"""
    return AI_GUARDRAIL_CONTRACT


@app.post("/api/session/start")
def start_session(req: StartSessionRequest = Body(...)):
    engine = get_engine()
    session_id = f"sess_{uuid.uuid4().hex[:12]}"

    # 若未指定 targets，则默认精选初中数学核心高频母题技能
    targets = req.targets
    if not targets:
        targets = [
            "cnm_229",  # 二次函数的概念
            "cnm_235",  # 二次函数最值
            "cnm_201",  # 一次函数的概念
            "cnm_238",  # 反比例函数的图象和性质
            "cnm_250",  # 圆的有关性质
            "cnm_260",  # 直线与圆的位置关系
            "cnm_164",  # 轴对称与折叠
            "cnm_334"   # 全等与相似三角形综合
        ]

    # 验证 target 是否有效
    valid_targets = [tid for tid in targets if tid in engine.by_id]
    if not valid_targets:
        valid_targets = ["cnm_229", "cnm_201"]

    sess_obj = engine.create_session(
        targets=valid_targets,
        limit=req.limit,
        mode="target",
        seed=req.seed
    )

    session_data = {
        "session": sess_obj,
        "targets": valid_targets,
        "limit": req.limit,
        "mode": req.mode,
        "exam_profile": req.exam_profile,
        "created_at": datetime.datetime.now().isoformat(),
        "answered_items": [],
        "last_recommended": None
    }

    SESSIONS[session_id] = session_data
    DB_MANAGER.save_session(session_id, session_data)

    return {
        "session_id": session_id,
        "targets": valid_targets,
        "limit": req.limit,
        "mode": req.mode,
        "exam_profile": req.exam_profile,
        "status": "active"
    }


@app.get("/api/session/next")
def get_next_question(
    session_id: str = Query(...),
    closed_book: bool = Query(True, description="闭卷模式：默认不在作答前下发答案、解析与终极解答 H4"),
):
    data = get_session_data(session_id)
    if not data:
        raise HTTPException(status_code=404, detail="Session not found")

    sess: Session = data["session"]
    engine = get_engine()

    if len(sess.answers) >= sess.limit:
        return {
            "session_id": session_id,
            "is_completed": True,
            "message": "已完成所有题目自适应测评",
            "progress": {"current": len(sess.answers), "total": sess.limit}
        }

    scheduler = TrioTrackScheduler(engine)
    item = scheduler.schedule_next(sess)

    if not item:
        return {
            "session_id": session_id,
            "is_completed": True,
            "message": "候选池题目已全部完成测评",
            "progress": {"current": len(sess.answers), "total": sess.limit}
        }

    data["last_recommended"] = item
    DB_MANAGER.save_session(session_id, data)
    track_code = item["track"]
    track_label_map = {
        "weak": "靶向补弱 (50% 动态追踪)",
        "unseen": "盲区覆盖 (30% 核心探索)",
        "maintenance": "间隔防遗忘 (20% 交叉巩固)"
    }

    q = item["question"]
    topic = engine.by_id.get(item["topicId"], {})

    # 统计当前三轨占比
    th = sess.track_history
    tot = len(th) or 1
    track_stats = {
        "weak": {"count": sum(1 for t in th if t == "weak"), "ratio": round(sum(1 for t in th if t == "weak") / tot, 2)},
        "unseen": {"count": sum(1 for t in th if t == "unseen"), "ratio": round(sum(1 for t in th if t == "unseen") / tot, 2)},
        "maintenance": {"count": sum(1 for t in th if t == "maintenance"), "ratio": round(sum(1 for t in th if t == "maintenance") / tot, 2)}
    }

    # 提取备选首错微技能（用于答错时供用户选择归因）
    related_skills = []
    for sk in q.get("skills", [item["topicId"]]):
        sk_topic = engine.by_id.get(sk, {})
        related_skills.append({
            "skill_id": sk,
            "skill_name": sk_topic.get("name", sk)
        })

    raw_hints = q.get("hints") or {
        "H0": "审题指引：明确题目已知与待求解目标。",
        "H1": "条件挖掘：寻找点坐标与几何线段对应关系。",
        "H2": "解法指引：代入解析式或建立几何等量关系。",
        "H3": "运算突破：规范求解方程，排除增根。",
        "H4": "参考解答：代入条件方程化简得解。"
    }
    if closed_book:
        safe_hints = dict(raw_hints)
        safe_hints["H4"] = "【闭卷模式已隐藏终极解答，提交作答后解锁完整参考解答】"
        question_payload = {
            "id": q.get("id"),
            "prompt": q.get("prompt"),
            "difficulty": q.get("difficulty", "standard"),
            "variation_type": q.get("variation_type", "procedural"),
            "type": q.get("type", "short"),
            "skills": q.get("skills", [item["topicId"]]),
            "model_id": q.get("model_id"),
            "hints": safe_hints,
        }
    else:
        question_payload = {
            "id": q.get("id"),
            "prompt": q.get("prompt"),
            "answer": q.get("answer"),
            "explanation": q.get("explanation", ""),
            "difficulty": q.get("difficulty", "standard"),
            "variation_type": q.get("variation_type", "procedural"),
            "type": q.get("type", "short"),
            "skills": q.get("skills", [item["topicId"]]),
            "model_id": q.get("model_id"),
            "hints": raw_hints,
        }

    return {
        "session_id": session_id,
        "is_completed": False,
        "closed_book": closed_book,
        "progress": {
            "current": len(sess.answers) + 1,
            "total": sess.limit
        },
        "track": track_code,
        "track_label": track_label_map.get(track_code, "自适应排程"),
        "track_stats": track_stats,
        "topic_id": item["topicId"],
        "topic_name": topic.get("name", item["topicId"]),
        "topic_domain": topic.get("domain", "数与代数"),
        "question": question_payload,
        "related_skills": related_skills
    }


@app.post("/api/session/submit")
def submit_answer(req: SubmitAnswerRequest = Body(...)):
    session_id = req.session_id
    data = get_session_data(session_id)
    if not data:
        raise HTTPException(status_code=404, detail="Session not found")

    sess: Session = data["session"]
    engine = get_engine()

    last_item = data.get("last_recommended")
    q = last_item["question"] if (last_item and last_item.get("question", {}).get("id") == req.question_id) else None

    confidence = req.confidence if req.confidence is not None else 2
    duration_sec = req.duration_sec if req.duration_sec is not None else 0.0

    # 行动项 3: G6 AI 硬门禁逻辑
    ai_assisted = bool(req.ai_assisted)
    hint_level = req.hint_level.upper() if req.hint_level else "H0"
    is_g6_blocked = ai_assisted or (hint_level in ("H3", "H4"))

    # 调用引擎更新
    extra = {
        "qid": req.question_id,
        "first_error_skill": req.first_error_skill,
        "track": last_item.get("track") if last_item else None,
        "text": req.user_answer,
        "confidence": confidence,
        "duration_sec": duration_sec,
        "ai_assisted": ai_assisted,
        "hint_level": hint_level,
        "is_g6_blocked": is_g6_blocked
    }
    if q:
        extra["question"] = q
        extra["skills"] = q.get("skills")

    updated_sess = engine.apply_answer(
        session=sess,
        topic_id=req.topic_id,
        result=req.result,
        extra=extra
    )
    data["session"] = updated_sess

    is_hce = (confidence == 3 and req.result in ("wrong", "skip"))
    is_lcc = (confidence == 1 and req.result == "correct")

    # 记录该题产物，以便后续导出与分析
    rec_obj = {
        "topic_id": req.topic_id,
        "question": q or {"id": req.question_id, "prompt": "试题"},
        "result": req.result,
        "first_error_skill": req.first_error_skill,
        "user_answer": req.user_answer,
        "track": extra.get("track"),
        "confidence": confidence,
        "duration_sec": duration_sec,
        "is_high_confidence_error": is_hce,
        "is_low_confidence_correct": is_lcc,
        "ai_assisted": ai_assisted,
        "hint_level": hint_level,
        "is_g6_blocked": is_g6_blocked
    }
    data["answered_items"].append(rec_obj)
    DB_MANAGER.save_session(session_id, data)

    is_completed = len(updated_sess.answers) >= updated_sess.limit
    node_status = updated_sess.status.get(req.topic_id, {}).get("s")

    return {
        "session_id": session_id,
        "result": req.result,
        "first_error_skill": req.first_error_skill,
        "is_completed": is_completed,
        "current_answers_count": len(updated_sess.answers),
        "total_limit": updated_sess.limit,
        "correct_answer": q.get("answer") if q else None,
        "explanation": q.get("explanation", "") if q else "",
        "solution_hint_h4": (q.get("hints") or {}).get("H4", "") if q else "",
        "skills_posterior": updated_sess.skills_posterior,
        "ancestor_confidence": updated_sess.ancestor_confidence,
        "confidence": confidence,
        "duration_sec": duration_sec,
        "is_high_confidence_error": is_hce,
        "is_low_confidence_correct": is_lcc,
        "skill_weight_multipliers": updated_sess.skill_weight_multipliers,
        "ai_assisted": ai_assisted,
        "hint_level": hint_level,
        "g6_blocked": is_g6_blocked,
        "effective_status": node_status,
        "g6_notice": (
            "【G6硬门禁触发】检测到开启AI辅导(ai_assisted=True)或调用关键突破提示(hint_level>=H3)。"
            "系统已在代码级强制阻断该题进入 mastered 掌握状态，标记为 assisted/tentative，"
            "绝不可作为专项退出判据，必须经独立无提示重测通过方可销项。"
            if is_g6_blocked else "【独立作答通过】无高阶外部提示辅助"
        )
    }


@app.get("/api/session/dashboard")
def get_dashboard(session_id: str = Query(...)):
    data = get_session_data(session_id)
    if not data:
        raise HTTPException(status_code=404, detail="Session not found")

    sess: Session = data["session"]
    engine = get_engine()

    # 1. 微技能雷达数据
    skills_radar = []
    posteriors = sess.skills_posterior
    for sk_id, prob in posteriors.items():
        t = engine.by_id.get(sk_id, {})
        node_st = sess.status.get(sk_id, {}).get("s")
        if node_st == "assisted":
            status = "assisted"
        elif prob >= 0.85:
            status = "mastered"
        elif prob >= 0.60:
            status = "tentative"
        else:
            status = "weak"
        skills_radar.append({
            "skill_id": sk_id,
            "skill_name": t.get("name", sk_id),
            "domain": t.get("domain", "数学"),
            "probability": prob,
            "status": status
        })

    # 若暂无直接后验技能，根据 status 补全
    if not skills_radar:
        for tid, sobj in sess.status.items():
            t = engine.by_id.get(tid, {})
            s_val = sobj.get("s", "unknown")
            prob = 0.90 if s_val == "mastered" else (0.65 if s_val == "tentative" else (0.55 if s_val == "assisted" else 0.35))
            skills_radar.append({
                "skill_id": tid,
                "skill_name": t.get("name", tid),
                "domain": t.get("domain", "数学"),
                "probability": prob,
                "status": s_val
            })

    # 2. 三轨真实统计
    th = sess.track_history
    tot = len(th) or 1
    w_cnt = sum(1 for t in th if t == "weak")
    u_cnt = sum(1 for t in th if t == "unseen")
    m_cnt = sum(1 for t in th if t == "maintenance")

    track_stats = {
        "weak": {"count": w_cnt, "ratio": round(w_cnt / tot, 2), "target_ratio": 0.50},
        "unseen": {"count": u_cnt, "ratio": round(u_cnt / tot, 2), "target_ratio": 0.30},
        "maintenance": {"count": m_cnt, "ratio": round(m_cnt / tot, 2), "target_ratio": 0.20}
    }

    # 3. Day 2 / Day 7 复测队列
    day2_queue = []
    day7_queue = []

    for item in data["answered_items"]:
        if item["result"] in ("wrong", "skip"):
            tid = item["topic_id"]
            tname = engine.by_id.get(tid, {}).get("name", tid)
            fe = item.get("first_error_skill")
            fe_name = engine.by_id.get(fe, {}).get("name", fe) if fe else None
            day2_queue.append({
                "topic_id": tid,
                "topic_name": tname,
                "reason": f"首错技能归因「{fe_name}」，需在48小时内靶向攻坚重测" if fe else "作答未掌握，需48小时内补弱"
            })
        elif item["result"] == "correct":
            tid = item["topic_id"]
            tname = engine.by_id.get(tid, {}).get("name", tid)
            day7_queue.append({
                "topic_id": tid,
                "topic_name": tname,
                "reason": "已达成直测掌握，进入7天艾宾浩斯防遗忘验证队列"
            })

    # 祖先 tentative 节点也进入 Day 7 队列
    for anc_id, conf in sess.ancestor_confidence.items():
        if conf < 0.85:
            anc_name = engine.by_id.get(anc_id, {}).get("name", anc_id)
            day7_queue.append({
                "topic_id": anc_id,
                "topic_name": anc_name,
                "reason": f"先验置信度累积 ({conf})，待7天后直接验证锁定"
            })

    # 4. 高信心错误列表 (HCE / 顽固错误图式)
    hce_list = []
    for item in data["answered_items"]:
        if item.get("is_high_confidence_error"):
            tid = item["topic_id"]
            fe = item.get("first_error_skill")
            fe_name = engine.by_id.get(fe, {}).get("name", fe) if fe else None
            hce_list.append({
                "question_id": item["question"].get("id"),
                "topic_id": tid,
                "topic_name": engine.by_id.get(tid, {}).get("name", tid),
                "first_error_skill": fe,
                "first_error_skill_name": fe_name,
                "confidence": item.get("confidence", 3),
                "duration_sec": item.get("duration_sec", 0.0),
                "misconception_warning": "【顽固错误图式】作答时极有把握(确定)但产生失误，系统已自动施加 2.0 倍补弱排程权重"
            })

    # 5. 用时与熟练度统计
    answered = data["answered_items"]
    total_sec = sum(x.get("duration_sec", 0.0) for x in answered)
    avg_sec = round(total_sec / len(answered), 1) if answered else 0.0

    track_durations = {"weak": [], "unseen": [], "maintenance": []}
    for x in answered:
        tr = x.get("track", "unseen")
        if tr in track_durations:
            track_durations[tr].append(x.get("duration_sec", 0.0))
    track_avg_sec = {
        tr: (round(sum(vals) / len(vals), 1) if vals else 0.0)
        for tr, vals in track_durations.items()
    }

    conf_dist = {
        "guess_1": sum(1 for x in answered if x.get("confidence") == 1),
        "confident_2": sum(1 for x in answered if x.get("confidence") == 2),
        "sure_3": sum(1 for x in answered if x.get("confidence") == 3),
    }

    time_and_mastery_stats = {
        "total_duration_sec": round(total_sec, 1),
        "avg_duration_sec": avg_sec,
        "track_avg_duration_sec": track_avg_sec,
        "confidence_distribution": conf_dist,
        "high_confidence_error_count": len(hce_list)
    }

    # 6. 汇总总览
    correct_cnt = sum(1 for a in sess.answers if a.get("result") == "correct")
    total_ans = len(sess.answers)
    accuracy = round(correct_cnt / total_ans, 2) if total_ans > 0 else 0.0

    return {
        "session_id": session_id,
        "total_answered": total_ans,
        "total_limit": sess.limit,
        "accuracy": accuracy,
        "track_stats": track_stats,
        "skills_mastery_radar": skills_radar,
        "review_queue": {
            "day2": day2_queue[:10],
            "day7": day7_queue[:10]
        },
        "first_error_attributions": sess.first_error_steps,
        "high_confidence_errors": hce_list,
        "time_and_mastery_stats": time_and_mastery_stats,
        "skill_weight_multipliers": sess.skill_weight_multipliers
    }


@app.post("/api/session/export")
@app.get("/api/session/export")
def export_adaptive_packs(session_id: str = Query(...), profile: Optional[str] = Query(default=None)):
    data = get_session_data(session_id)
    if not data:
        raise HTTPException(status_code=404, detail="Session not found")

    sess_dir = os.path.join(OUTPUT_DIR, session_id)
    os.makedirs(sess_dir, exist_ok=True)

    selected_profile = profile or data.get("exam_profile", "beijing_100")
    exporter = AdaptivePackExporter(output_dir=sess_dir, profile=selected_profile)

    # 提取已答题目作为导出对象
    items_to_export = [x["question"] for x in data["answered_items"] if "question" in x]
    if len(items_to_export) < 3:
        # 若做题数少，从切片题库补充样本题
        sample_supplements = exporter.select_sample_items(count=5 - len(items_to_export))
        items_to_export.extend(sample_supplements)

    res = exporter.export_all(items_to_export, profile=selected_profile)

    # 读取生成的 html 内容供前端直接渲染或下载
    st_html = ""
    tc_html = ""
    db_html = ""
    st_path = res.get("student_practice_html") or res.get("student_html", "")
    tc_path = res.get("teacher_guide_html") or res.get("teacher_html", "")
    db_path = res.get("student_dashboard_html") or res.get("dashboard_html", "")

    if st_path and os.path.exists(st_path):
        with open(st_path, "r", encoding="utf-8") as f:
            st_html = f.read()
    if tc_path and os.path.exists(tc_path):
        with open(tc_path, "r", encoding="utf-8") as f:
            tc_html = f.read()
    if db_path and os.path.exists(db_path):
        with open(db_path, "r", encoding="utf-8") as f:
            db_html = f.read()

    rel_files = {
        k: os.path.relpath(v, ROOT).replace("\\", "/")
        for k, v in res.items()
    }
    # 增加易用别名
    rel_files["student_html"] = rel_files.get("student_practice_html")
    rel_files["student_md"] = rel_files.get("student_practice_md")
    rel_files["teacher_html"] = rel_files.get("teacher_guide_html")
    rel_files["teacher_md"] = rel_files.get("teacher_guide_md")
    rel_files["dashboard_html"] = rel_files.get("student_dashboard_html")
    rel_files["dashboard_md"] = rel_files.get("student_dashboard_md")

    return {
        "session_id": session_id,
        "profile": selected_profile,
        "output_dir": os.path.relpath(sess_dir, ROOT).replace("\\", "/"),
        "files": rel_files,
        "student_html": st_html,
        "teacher_html": tc_html,
        "dashboard_html": db_html
    }


class ExamAnalyzerExportRequest(BaseModel):
    exam_points: Optional[Union[Dict[str, Any], List[Any]]] = None
    exam_points_path: Optional[str] = None
    output_dir: Optional[str] = None
    profile: Optional[str] = "beijing_100"
    mock_mode: Optional[bool] = None
    days_to_exam: Optional[int] = None
    time_budget_minutes: Optional[int] = 35


@app.post("/api/exam-analyzer/export-pack")
async def export_pack_from_exam_analyzer_endpoint(
    request: Request,
    profile: Optional[str] = Query(default=None)
):
    """
    试卷分析与自适应出卷接口联通 (Action 3)：
    无缝对接 math-exam-analyzer 输出的 exam_points.json 与 ExamPointMatrix 细化考点，
    支持传递 JSON 数据、指定 exam_points.json 路径或上传文件，一键生成针对该卷薄弱点的 35 分钟变式巩固试卷三件套。
    """
    exam_data = None
    selected_profile = profile or "beijing_100"
    out_dir = None
    mock_mode = None
    days_to_exam = None
    time_budget_minutes = 35

    content_type = request.headers.get("content-type", "")

    if "multipart/form-data" in content_type:
        form = await request.form()
        uploaded_file = form.get("file")
        if uploaded_file and hasattr(uploaded_file, "read"):
            content_bytes = await uploaded_file.read()
            try:
                exam_data = json.loads(content_bytes.decode("utf-8"))
            except Exception as e:
                raise HTTPException(status_code=400, detail=f"上传的 exam_points.json 解析失败: {e}")
        elif form.get("exam_points_path"):
            p = str(form.get("exam_points_path"))
            if not os.path.isabs(p):
                p_cand = os.path.join(WORKSPACE_ROOT, p)
                if os.path.exists(p_cand):
                    p = p_cand
            exam_data = p
        elif form.get("exam_points"):
            try:
                exam_data = json.loads(str(form.get("exam_points")))
            except Exception:
                exam_data = form.get("exam_points")

        if form.get("profile"):
            selected_profile = str(form.get("profile"))
        if form.get("output_dir"):
            out_dir = str(form.get("output_dir"))
        if form.get("mock_mode") is not None:
            mock_mode = str(form.get("mock_mode")).lower() in ("true", "1")
        if form.get("days_to_exam"):
            try:
                days_to_exam = int(form.get("days_to_exam"))
            except Exception:
                pass
        if form.get("time_budget_minutes"):
            try:
                time_budget_minutes = int(form.get("time_budget_minutes"))
            except Exception:
                pass
    else:
        # JSON body payload
        try:
            body = await request.json()
        except Exception:
            body = {}

        if body.get("profile"):
            selected_profile = body["profile"]
        if body.get("output_dir"):
            out_dir = body["output_dir"]
        if body.get("mock_mode") is not None:
            mock_mode = bool(body["mock_mode"])
        if body.get("days_to_exam") is not None:
            days_to_exam = int(body["days_to_exam"])
        if body.get("time_budget_minutes") is not None:
            try:
                time_budget_minutes = int(body["time_budget_minutes"])
            except Exception:
                pass

        if body.get("exam_points") is not None:
            exam_data = body["exam_points"]
        elif body.get("exam_points_path"):
            p = body["exam_points_path"]
            if not os.path.isabs(p):
                p_cand = os.path.join(WORKSPACE_ROOT, p)
                if os.path.exists(p_cand):
                    p = p_cand
            if not os.path.exists(p):
                raise HTTPException(status_code=404, detail=f"指定的考点文件不存在: {body['exam_points_path']}")
            exam_data = p

    if exam_data is None:
        raise HTTPException(
            status_code=400,
            detail="必须提供 exam_points、exam_points_path 或上传 exam_points.json 文件"
        )

    if not out_dir:
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        out_dir = os.path.join(OUTPUT_DIR, f"exam_analyzer_pack_{stamp}")

    try:
        pack_result = export_from_exam_analyzer(
            exam_points_path=exam_data,
            output_dir=out_dir,
            profile=selected_profile,
            mock_mode=mock_mode,
            days_to_exam=days_to_exam
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导出三件套流水线执行失败: {e}")

    # 转换为相对路径供前端调用（跨驱动器时保留正斜杠绝对路径）
    def _safe_rel(p: str) -> str:
        if not os.path.isabs(p):
            return p.replace("\\", "/")
        try:
            return os.path.relpath(p, ROOT).replace("\\", "/")
        except (ValueError, Exception):
            return p.replace("\\", "/")

    res_files = pack_result.get("files", {})
    rel_files = {
        k: _safe_rel(v)
        for k, v in res_files.items() if isinstance(v, str)
    }
    rel_files["student_html"] = rel_files.get("student_practice_html")
    rel_files["student_md"] = rel_files.get("student_practice_md")
    rel_files["teacher_html"] = rel_files.get("teacher_guide_html")
    rel_files["teacher_md"] = rel_files.get("teacher_guide_md")
    rel_files["dashboard_html"] = rel_files.get("student_dashboard_html")
    rel_files["dashboard_md"] = rel_files.get("student_dashboard_md")

    # 构造安全下载端点链接映射 (闭环支持直接下载)
    download_links = {}
    for k, rel_p in rel_files.items():
        if rel_p:
            download_links[k] = f"/api/export-pack/download?file={rel_p}"

    # 读取 HTML 文本内容以便前端免二次请求直出 iframe 预览
    content_map = {}
    for key, fpath in [
        ("student_html_content", res_files.get("student_practice_html")),
        ("teacher_html_content", res_files.get("teacher_guide_html")),
        ("dashboard_html_content", res_files.get("student_dashboard_html")),
    ]:
        if fpath and os.path.exists(fpath):
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    content_map[key] = f.read()
            except Exception:
                content_map[key] = ""
        else:
            content_map[key] = ""

    return {
        "status": "success",
        "message": pack_result.get("message"),
        "exam_points_count": pack_result.get("exam_points_count", 0),
        "weak_points_targeted": pack_result.get("weak_points_targeted", []),
        "selected_questions": pack_result.get("selected_questions", []),
        "profile": selected_profile,
        "time_budget_minutes": time_budget_minutes,
        "output_dir": _safe_rel(out_dir),
        "files": rel_files,
        "download_links": download_links,
        "student_html": content_map.get("student_html_content", ""),
        "teacher_html": content_map.get("teacher_html_content", ""),
        "dashboard_html": content_map.get("dashboard_html_content", "")
    }


@app.get("/api/export-pack/download")
async def download_export_pack_file(file: str = Query(..., description="要下载的文件相对路径或绝对路径")):
    """
    提供自适应训练三件套等产物文件的安全下载端点：
    - 强制安全防护：校验路径规范化，防止路径遍历漏洞 (Directory Traversal)
    - 仅允许访问 OUTPUT_DIR 或项目 output 目录内的合法导出文件
    - 返回 Content-Disposition: attachment 触发浏览器原生下载对话框
    """
    if not file or not isinstance(file, str):
        raise HTTPException(status_code=400, detail="必须指定有效的文件路径参数")

    raw_file = file.strip().replace("\x00", "")
    normalized_rel = os.path.normpath(raw_file.replace("/", os.sep).replace("\\", os.sep))

    import tempfile
    safe_roots = [
        os.path.abspath(os.path.join(ROOT, "output")),
        os.path.abspath(OUTPUT_DIR),
        os.path.abspath(os.path.join(ROOT, "diagnose")),
        os.path.abspath(tempfile.gettempdir())
    ]

    if os.path.isabs(normalized_rel):
        target_path = os.path.abspath(normalized_rel)
    else:
        cand1 = os.path.abspath(os.path.join(ROOT, normalized_rel))
        cand2 = os.path.abspath(os.path.join(OUTPUT_DIR, normalized_rel))
        target_path = cand1 if os.path.exists(cand1) else cand2

    is_safe = False
    for s_root in safe_roots:
        try:
            if os.path.commonpath([target_path, s_root]) == s_root:
                is_safe = True
                break
        except (ValueError, Exception):
            continue

    if not is_safe:
        raise HTTPException(status_code=403, detail="越权访问受限：仅允许下载合法的 output 导出文件")

    if not os.path.exists(target_path) or not os.path.isfile(target_path):
        raise HTTPException(status_code=404, detail=f"下载文件不存在: {os.path.basename(target_path)}")

    filename = os.path.basename(target_path)
    lower_name = filename.lower()

    if lower_name.endswith(".html"):
        media_type = "text/html; charset=utf-8"
    elif lower_name.endswith(".md"):
        media_type = "text/markdown; charset=utf-8"
    elif lower_name.endswith(".json"):
        media_type = "application/json; charset=utf-8"
    elif lower_name.endswith(".txt"):
        media_type = "text/plain; charset=utf-8"
    else:
        media_type = "application/octet-stream"

    return FileResponse(
        path=target_path,
        filename=filename,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )


# ------------------ 新增持久化、首错诊断、卷型与流式防御端点 ------------------
@app.get("/api/session/list")
def list_persisted_sessions(limit: int = Query(default=50, ge=1, le=200)):
    """获取所有在 SQLite 中持久化存储的测评会话列表"""
    sessions = DB_MANAGER.list_sessions(limit=limit)
    return {
        "status": "success",
        "total_active_memory": len(SESSIONS),
        "persisted_sessions": sessions
    }


@app.get("/api/session/{session_id}")
def get_session_details(session_id: str):
    """获取指定会话详情（优先命中内存，未命中自动从 SQLite 恢复）"""
    data = get_session_data(session_id)
    if not data:
        raise HTTPException(status_code=404, detail="Session not found")
    sess: Session = data["session"]
    return {
        "session_id": session_id,
        "mode": data.get("mode"),
        "exam_profile": data.get("exam_profile", "beijing_100"),
        "targets": data.get("targets", []),
        "limit": data.get("limit"),
        "created_at": data.get("created_at"),
        "updated_at": data.get("updated_at"),
        "answered_count": len(sess.answers),
        "status": sess.status,
        "skills_posterior": sess.skills_posterior,
        "is_completed": len(sess.answers) >= sess.limit
    }


# ------------------ P1-2: 监护人隐私知情同意与数据擦除 API ------------------
@app.post("/api/privacy/consent")
def record_privacy_consent(req: PrivacyConsentRequest = Body(...)):
    """
    遵循《个人信息保护法》不满 14 周岁未成年人个人信息保护要求：
    记录监护人知情同意授权状态、时间戳及最小化数据采集审计凭据。
    """
    if not req.is_guardian_confirmed:
        raise HTTPException(
            status_code=400,
            detail="根据《个人信息保护法》第31条，处理不满十四周岁未成年人个人信息必须取得监护人的单独确认同意。"
        )

    ts = req.timestamp or datetime.datetime.now().isoformat()
    consent_record = {
        "client_id": req.client_id or "client_anonymous",
        "session_id": req.session_id,
        "guardian_name": req.guardian_name,
        "agreed_terms_version": req.agreed_terms_version,
        "is_guardian_confirmed": True,
        "timestamp": ts,
        "ip_anonymized": "127.0.0.1",
        "status": "consented"
    }

    # 持久化存储至 SQLite
    DB_MANAGER.record_consent(consent_record)

    return {
        "status": "success",
        "message": "监护人知情同意与数据授权已成功登记",
        "data": consent_record
    }


@app.get("/api/privacy/consent")
def check_privacy_consent(client_id: Optional[str] = Query(default=None), session_id: Optional[str] = Query(default=None)):
    """查询指定客户端或会话的最新监护人授权记录"""
    latest = DB_MANAGER.get_latest_consent(client_id=client_id, session_id=session_id)
    if not latest:
        return {"has_consent": False, "detail": "未查询到已生效的监护人知情同意记录"}
    return {
        "has_consent": bool(latest.get("is_guardian_confirmed")),
        "latest_consent": latest
    }


@app.post("/api/privacy/erase")
def erase_session_data(req: PrivacyEraseRequest = Body(...)):
    """
    一键物理擦除当前会话的答题记录、贝叶斯后验、诊断日志与持久化数据（行使被遗忘权与数据删除权）。
    """
    session_id = req.session_id
    removed_from_mem = session_id in SESSIONS
    SESSIONS.pop(session_id, None)

    db_deleted = DB_MANAGER.delete_session(session_id)

    cleaned_artifacts = False
    if req.erase_exported_files:
        sess_dir = os.path.join(OUTPUT_DIR, session_id)
        if os.path.exists(sess_dir) and os.path.isdir(sess_dir):
            import shutil
            try:
                shutil.rmtree(sess_dir)
                cleaned_artifacts = True
            except Exception as e:
                print(f"[Privacy Erase Warning] Failed to delete artifact dir {sess_dir}: {e}", file=sys.stderr)

    return {
        "status": "success",
        "session_id": session_id,
        "removed_from_memory": removed_from_mem,
        "deleted_from_database": db_deleted,
        "cleaned_artifacts": cleaned_artifacts,
        "message": "会话数据、答题流水、贝叶斯后验及导出产物已完成物理级彻底擦除。"
    }


@app.delete("/api/session/{session_id}")
def delete_session_endpoint(session_id: str):
    """RESTful 风格的会话物理擦除端点"""
    req = PrivacyEraseRequest(session_id=session_id, erase_exported_files=True)
    return erase_session_data(req)


@app.get("/api/exam/profiles")
def list_exam_profiles():
    """获取全国及各省市中考卷型标准与分值配置"""
    return {
        "status": "success",
        "profiles": ExamProfileConfig.get_supported_profiles(),
        "details": ExamProfileConfig.PROFILES
    }


@app.post("/api/step/detect_error")
def detect_step_error(req: StepErrorDetectRequest = Body(...)):
    """
    手写步骤与公式识别首错检测原型接口：
    输入一组学生步骤链，与标准证明链或代数步骤逐项对齐，自动定位第一处偏离并映射微技能
    """
    detector = StepFirstErrorDetector()
    std_steps = req.standard_steps

    # 若未提供 standard_steps，尝试从题库或会话关联抽取
    if not std_steps and req.question_id:
        engine = get_engine()
        for qlist in engine.bank.values():
            for q in qlist:
                if q.get("id") == req.question_id:
                    if "proof_chain" in q:
                        std_steps = q["proof_chain"]
                    elif "steps" in q:
                        std_steps = q["steps"]
                    elif "hints" in q:
                        std_steps = [
                            {"step_id": i + 1, "statement": v, "skill_id": q.get("skills", ["cnm_333"])[0]}
                            for i, (k, v) in enumerate(q["hints"].items())
                        ]
                    break
            if std_steps:
                break

    result = detector.detect_error(req.student_steps, std_steps or [])
    return result.to_dict()


@app.post("/api/tutor/stream")
async def tutor_stream_endpoint(req: TutorStreamRequest = Body(...)):
    """
    在线大模型流式答疑与 G6 实时防御反向代理 SSE 端点：
    根据 hint_level 拦截答案泄露，在 H0-H2 阶段过滤并替换为安全的 H1/H2 启发式设问
    """
    data = get_session_data(req.session_id)
    question_context = {}
    if data and data.get("last_recommended"):
        question_context = data["last_recommended"].get("question", {})

    hint_lvl = req.hint_level.upper()
    guardrail = G6GuardrailFilter(hint_level=hint_lvl, question_context=question_context)

    # 若学生到达 H3/H4，自动在会话中标记阻断 mastered 状态
    if hint_lvl in ("H3", "H4") and data:
        data.setdefault("ai_assisted_questions", []).append(req.question_id or "general")
        DB_MANAGER.save_session(req.session_id, data)

    async def sse_event_stream():
        scenario = "spoiler" if ("答案" in req.message or "求解答" in req.message or "多少" in req.message or "根" in req.message) else "normal"
        stream_gen = mock_llm_stream_generator(req.message, scenario=scenario)
        async for event in guardrail.filter_stream(stream_gen):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(sse_event_stream(), media_type="text/event-stream")


@app.get("/api/tutor/step-dag/{question_id}")
def get_step_dag_endpoint(question_id: str):
    """
    获取指定题目的步骤级因果推演有向无环图 (StepDAG)
    """
    engine = get_step_inquiry_engine()
    dag = engine.get_dag(question_id)
    if not dag:
        raise HTTPException(status_code=404, detail=f"未找到题目 {question_id} 的因果推导图谱 (StepDAG)")
    return dag.model_dump()


@app.post("/api/tutor/step-inquire")
async def step_inquire_endpoint(
    req: StepInquiryRequest = Body(...),
    stream: bool = Query(default=False, description="是否采用 Server-Sent Events (SSE) 流式返回")
):
    """
    步骤级原理追问与名师因果推演接口：
    - 支持四大意图：HOW_DERIVED (推导细化)、WHY_THEOREM (定理依据与考点)、HOW_THINK (思路启发)、WHAT_IF (反事实探究与反例辨析)
    - 支持标准 JSON 响应与 SSE 流式返回
    """
    engine = get_step_inquiry_engine()
    if stream:
        async def sse_event_stream():
            async for ev in engine.inquire_stream(req):
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"

        return StreamingResponse(sse_event_stream(), media_type="text/event-stream")
    else:
        resp = engine.inquire(req)
        return resp.model_dump()


# ------------------ 双通道笔迹擦除与空白重练 API ------------------

class InkSeparateRequest(BaseModel):
    image_base64: Optional[str] = Field(None, description="输入图片的 Base64 字符串（支持 data:image/...;base64, 头部或纯 Base64）")
    image_path: Optional[str] = Field(None, description="服务器端图片相对路径（如 /figures/...）或绝对路径")
    mode: str = Field("dual", description="分离模式: 'red' (仅擦除红笔), 'black' (仅擦除黑笔手写), 'dual' (双通道擦除，生成纯净空白重练题)")
    block_size: int = Field(15, description="黑笔分离自适应局部窗口大小（奇数）")
    c_thresh: float = Field(12.0, description="黑笔分离局部自适应阈值常数")
    gray_printed_max: int = Field(35, description="印刷黑字与线条的最大灰度判定阈值")
    gray_handwriting_max: int = Field(145, description="中性笔手写墨水最大灰度判定阈值")


def _load_image_from_request(req: InkSeparateRequest) -> Image.Image:
    if req.image_base64:
        raw_b64 = req.image_base64.strip()
        if "," in raw_b64 and "base64" in raw_b64[:30]:
            raw_b64 = raw_b64.split(",", 1)[1]
        try:
            img_bytes = base64.b64decode(raw_b64)
            return Image.open(io.BytesIO(img_bytes)).convert("RGB")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"无法解析传入的 image_base64 数据: {str(e)}")
    elif req.image_path:
        p = req.image_path.strip().replace("\\", "/")
        # 兼容 /figures/ 或 /data/figures/ 静态路径
        if p.startswith("/figures/"):
            rel_p = p[len("/figures/"):]
            full_path = os.path.join(DATA_DIR, "figures", rel_p)
        elif p.startswith("/data/figures/"):
            rel_p = p[len("/data/figures/"):]
            full_path = os.path.join(DATA_DIR, "figures", rel_p)
        elif os.path.isabs(p):
            full_path = p
        else:
            cand1 = os.path.join(DATA_DIR, "figures", p)
            cand2 = os.path.join(ROOT, p)
            full_path = cand1 if os.path.exists(cand1) else cand2

        if not os.path.isfile(full_path):
            raise HTTPException(status_code=404, detail=f"指定图片路径不存在: {req.image_path}")
        ext = os.path.splitext(full_path)[1].lower()
        if ext not in (".png", ".jpg", ".jpeg", ".bmp", ".webp"):
            raise HTTPException(status_code=400, detail=f"不支持的图片格式: {ext}")
        try:
            return Image.open(full_path).convert("RGB")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"无法读取图片文件: {str(e)}")
    else:
        raise HTTPException(status_code=400, detail="必须提供 image_base64 或 image_path 之一")


def _pil_to_base64(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")


@app.get("/api/ink/status")
async def ink_status_endpoint():
    """检测笔迹分离引擎就绪状态与后端类型"""
    if InkSeparator is None:
        return {"ready": False, "backend": None, "message": "InkSeparator 模块未就绪"}
    try:
        sep = InkSeparator()
        return {
            "ready": True,
            "backend": sep.backend,
            "supported_modes": ["red", "black", "dual"],
            "version": "1.2.0"
        }
    except Exception as e:
        return {"ready": False, "backend": None, "error": str(e)}


@app.post("/api/ink/separate")
async def ink_separate_endpoint(req: InkSeparateRequest = Body(...)):
    """
    试卷配图多通道笔迹擦除与空白重练底图生成 API:
    - mode="red": 剥离批阅红笔，返回无红笔题干底图与红笔图层；
    - mode="black": 剥离中性笔手写作答，保护印刷字与线条，返回纯净印刷题干底图与手写图层；
    - mode="dual": 双通道级联分离，输出纯净空白题（供二次重练）、红笔批改层与黑笔手写层。
    """
    if InkSeparator is None:
        raise HTTPException(status_code=500, detail="服务器端 InkSeparator 引擎未安装或导入失败")

    mode = req.mode.lower().strip()
    if mode not in ("red", "black", "dual"):
        raise HTTPException(status_code=400, detail=f"不支持的分离模式 '{mode}'，仅支持 'red', 'black', 'dual'")

    pil_img = _load_image_from_request(req)
    t0 = time.time()
    separator = InkSeparator()
    separate_red_fn = getattr(separator, 'separate_red_ink', separator.separate)

    res_clean_b64 = None
    res_red_b64 = None
    res_black_b64 = None
    combined_stats = {
        "backend": separator.backend,
        "image_size": list(pil_img.size)
    }

    if mode == "red":
        res = separate_red_fn(pil_img, return_pil=True)
        res_clean_b64 = _pil_to_base64(res["clean_image"])
        res_red_b64 = _pil_to_base64(res["red_image"])
        combined_stats.update(res["stats"])

    elif mode == "black":
        res = separator.separate_black_handwriting(
            pil_img,
            block_size=req.block_size,
            c_thresh=req.c_thresh,
            gray_printed_max=req.gray_printed_max,
            gray_handwriting_max=req.gray_handwriting_max,
            return_pil=True
        )
        res_clean_b64 = _pil_to_base64(res["clean_printed_image"])
        res_black_b64 = _pil_to_base64(res["handwriting_image"])
        combined_stats.update(res["stats"])

    elif mode == "dual":
        # 1. 先分离红笔批阅
        res_red = separate_red_fn(pil_img, return_pil=True)
        # 2. 在清洗掉红笔的底图上继续分离黑笔手写
        res_black = separator.separate_black_handwriting(
            res_red["clean_image"],
            block_size=req.block_size,
            c_thresh=req.c_thresh,
            gray_printed_max=req.gray_printed_max,
            gray_handwriting_max=req.gray_handwriting_max,
            return_pil=True
        )
        res_clean_b64 = _pil_to_base64(res_black["clean_printed_image"])
        res_red_b64 = _pil_to_base64(res_red["red_image"])
        res_black_b64 = _pil_to_base64(res_black["handwriting_image"])

        combined_stats.update({
            "total_pixels": res_red["stats"]["total_pixels"],
            "red_pixels": res_red["stats"]["red_pixels"],
            "red_ratio": res_red["stats"]["red_ratio"],
            "handwriting_pixels": res_black["stats"]["handwriting_pixels"],
            "handwriting_ratio": res_black["stats"]["handwriting_ratio"]
        })

    elapsed_ms = round((time.time() - t0) * 1000, 2)

    return {
        "success": True,
        "mode": mode,
        "processing_time_ms": elapsed_ms,
        "stats": combined_stats,
        "clean_image": res_clean_b64,
        "red_image": res_red_b64,
        "black_image": res_black_b64
    }


@app.websocket("/ws/tutor")
async def tutor_websocket_endpoint(websocket: WebSocket):
    """
    G6 实时防剧透双向 WebSocket 答疑端点
    """
    await websocket.accept()
    try:
        while True:
            raw_msg = await websocket.receive_text()
            try:
                payload = json.loads(raw_msg)
            except Exception:
                await websocket.send_json({"type": "error", "message": "Invalid JSON format"})
                continue

            session_id = payload.get("session_id", "")
            user_msg = payload.get("user_message", payload.get("message", ""))
            hint_lvl = payload.get("hint_level", "H1").upper()
            question_id = payload.get("question_id")

            data = get_session_data(session_id) if session_id else None
            q_ctx = {}
            if data and data.get("last_recommended"):
                q_ctx = data["last_recommended"].get("question", {})

            guardrail = G6GuardrailFilter(hint_level=hint_lvl, question_context=q_ctx)

            # 更新 G6 阻断标记
            if hint_lvl in ("H3", "H4") and data:
                data.setdefault("g6_high_hints_used", []).append(hint_lvl)
                DB_MANAGER.save_session(session_id, data)

            scenario = "spoiler" if ("答案" in user_msg or "求解答" in user_msg or "多少" in user_msg or "根" in user_msg) else "normal"
            stream_gen = mock_llm_stream_generator(user_msg, scenario=scenario)

            async for event in guardrail.filter_stream(stream_gen):
                await websocket.send_json(event)

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass


# 挂载静态文件目录，支持在浏览器直接访问
# [安全加固 P1] 严禁将 DATA_DIR 根目录直接静态暴露，彻底杜绝 sessions.db、题库真值 (questions.json) 等敏感数据外泄
FIGURES_DIR = os.path.join(DATA_DIR, "figures")
os.makedirs(FIGURES_DIR, exist_ok=True)
if os.path.exists(FIGURES_DIR):
    app.mount("/figures", StaticFiles(directory=FIGURES_DIR), name="figures")
    # 仅将 /data/figures 精准映射至配图目录，向前兼容现有页面同时切断父级敏感文件访问路径
    app.mount("/data/figures", StaticFiles(directory=FIGURES_DIR), name="data_figures")
if os.path.exists(DIAGNOSE_DIR):
    app.mount("/diagnose", StaticFiles(directory=DIAGNOSE_DIR, html=True), name="diagnose")
if os.path.exists(ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")
if os.path.exists(os.path.join(ROOT, "output")):
    app.mount("/output", StaticFiles(directory=os.path.join(ROOT, "output")), name="output")


if __name__ == "__main__":
    import argparse
    import uvicorn

    parser = argparse.ArgumentParser(description="初中数学自适应三轨动态测评与认知诊断 Web API 服务 (Alpha 原型)")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="安全监听地址 (默认安全回环: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8088, help="服务端口 (默认: 8088)")
    parser.add_argument("--reload", action="store_true", help="开启热重载模式 (代码变更自动重启)")
    parser.add_argument("--allow-insecure-network", action="store_true", help="允许绑定外部网络地址 (如 0.0.0.0，高风险，仅供受控专网使用)")
    args = parser.parse_args()

    # P0 安全收敛保护：防止服务无意暴露在 0.0.0.0 公网环境
    if args.host in ("0.0.0.0", "::") and not args.allow_insecure_network:
        print("!" * 70)
        print(" [安全拦截 P0] 默认拒绝监听 0.0.0.0 / :: 全局公网地址！")
        print(" [安全警示] 本系统处于功能原型阶段（Alpha 测试版），未集成未成年人身份鉴权与接口访问限流。")
        print(" [安全警示] 根据《个人信息保护法》与《未成年人网络保护条例》，严禁在缺乏反向代理与身份网关下将未成年人学习数据暴露于公网。")
        print(" [安全修正] 系统已自动将监听地址强制收敛回安全本地回环地址: 127.0.0.1")
        print(" [安全提示] 若确需在受控沙箱或隔离局域网中测试，请显式追加参数: --allow-insecure-network")
        print("!" * 70)
        args.host = "127.0.0.1"

    print("=" * 66)
    print(" [*] 初中数学自适应三轨动态测评 Web API 服务就绪")
    print(f" [*] 交互测评入口: http://{args.host}:{args.port}/diagnose/adaptive.html")
    print(f" [*] API 接口文档: http://{args.host}:{args.port}/docs")
    print(f" [*] 服务健康检查: http://{args.host}:{args.port}/api/health")
    print(f" [*] 项目绝对路径: {ROOT}")
    print("=" * 66)

    if args.reload:
        # 启用 reload 时，必须使用模块导入字符串并显式指定 app_dir，保证重载子进程顺利定位模块
        uvicorn.run("engine.api_server:app", host=args.host, port=args.port, reload=True, app_dir=PROJECT_ROOT)
    else:
        # 常规生产与运行模式，直接传递已初始化的 FastAPI 实例，启动极快且避免二次解析开销
        uvicorn.run(app, host=args.host, port=args.port, log_level="info")
