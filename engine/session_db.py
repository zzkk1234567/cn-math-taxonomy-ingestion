# -*- coding: utf-8 -*-
"""
session_db.py
基于 Python 标准库 sqlite3 构建的轻量级自适应诊断测评会话持久化管理器 (SessionDBManager)。
数据库默认路径：cn-math-taxonomy/data/sessions.db

表结构设计严格契约：
- session_id: 会话唯一主键 (TEXT PRIMARY KEY)
- target_topic_id: 目标微技能/知识点ID，多个用逗号隔开 (TEXT)
- mode: 测评模式 (TEXT)
- exam_profile: 考卷规格配置 ID (TEXT, 如 beijing_100, national_120, provinces_150)
- status_json: 节点掌握状态、拓扑栈、候选探索记录及题项上限元数据 (TEXT)
- answers_json: 答题流水、重试记录与已作答微任务详情列表 (TEXT)
- bayesian_skills_json: DINA 贝叶斯后验分布、先验置信度、高信心错误与首错步骤归因 (TEXT)
- created_at: 创建时间 (TEXT)
- updated_at: 更新时间 (TEXT)
"""

import os
import sys
import json
import sqlite3
import datetime
from typing import Dict, List, Optional, Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
ENGINE_DIR = os.path.join(ROOT, "engine")
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

try:
    from engine.diagnostic_engine import Session
except ImportError:
    from diagnostic_engine import Session

DEFAULT_DB_PATH = os.path.join(ROOT, "data", "sessions.db")


class SessionDBManager:
    """自适应测评会话 SQLite 持久化管理器"""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DEFAULT_DB_PATH
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        # 启用 WAL 模式提高读写并发
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_db(self):
        """初始化表结构与必要索引"""
        conn = self._get_connection()
        try:
            with conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS assessment_sessions (
                        session_id TEXT PRIMARY KEY,
                        target_topic_id TEXT,
                        mode TEXT,
                        exam_profile TEXT,
                        status_json TEXT,
                        answers_json TEXT,
                        bayesian_skills_json TEXT,
                        created_at TEXT,
                        updated_at TEXT
                    );
                """)
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_sessions_updated_at 
                    ON assessment_sessions(updated_at DESC);
                """)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS privacy_consents (
                        consent_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        client_id TEXT,
                        session_id TEXT,
                        guardian_name TEXT,
                        agreed_terms_version TEXT,
                        is_guardian_confirmed INTEGER,
                        timestamp TEXT,
                        ip_anonymized TEXT,
                        status TEXT
                    );
                """)
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_consents_client 
                    ON privacy_consents(client_id);
                """)
        finally:
            conn.close()

    def save_session(self, session_id: str, session_data: Dict[str, Any]) -> bool:
        """
        同步将会话写入 SQLite 数据库。
        session_data 需包含 "session" (Session 对象或字典), "targets", "mode", "limit", 等字段。
        """
        sess_obj = session_data.get("session")
        if sess_obj is None:
            return False

        if isinstance(sess_obj, Session):
            sess_dict = sess_obj.to_dict()
        elif isinstance(sess_obj, dict):
            sess_dict = sess_obj
        else:
            return False

        targets = session_data.get("targets") or sess_dict.get("targets", [])
        target_str = ",".join(targets) if isinstance(targets, list) else str(targets)
        mode = session_data.get("mode") or sess_dict.get("mode", "target")
        exam_profile = session_data.get("exam_profile", "beijing_100")
        created_at = session_data.get("created_at") or datetime.datetime.now().isoformat()
        updated_at = datetime.datetime.now().isoformat()

        # 分类序列化三部分 JSON
        status_payload = {
            "status": sess_dict.get("status", {}),
            "limit": sess_dict.get("limit", session_data.get("limit", 15)),
            "order": sess_dict.get("order", []),
            "stack": sess_dict.get("stack", []),
            "scope": sess_dict.get("scope"),
            "seed": sess_dict.get("seed", "default"),
            "avoid": sess_dict.get("avoid", []),
            "targets": targets,
            "track_history": sess_dict.get("track_history", []),
            "last_recommended": session_data.get("last_recommended")
        }

        answers_payload = {
            "answers": sess_dict.get("answers", []),
            "attempts": sess_dict.get("attempts", {}),
            "answered_items": session_data.get("answered_items", [])
        }

        bayesian_payload = {
            "skills_posterior": sess_dict.get("skills_posterior", {}),
            "ancestor_confidence": sess_dict.get("ancestor_confidence", {}),
            "first_error_steps": sess_dict.get("first_error_steps", {}),
            "high_confidence_errors": sess_dict.get("high_confidence_errors", []),
            "skill_weight_multipliers": sess_dict.get("skill_weight_multipliers", {}),
            "duration_records": sess_dict.get("duration_records", {}),
            "confidence_records": sess_dict.get("confidence_records", {})
        }

        status_json = json.dumps(status_payload, ensure_ascii=False)
        answers_json = json.dumps(answers_payload, ensure_ascii=False)
        bayesian_json = json.dumps(bayesian_payload, ensure_ascii=False)

        conn = self._get_connection()
        try:
            with conn:
                conn.execute("""
                    INSERT OR REPLACE INTO assessment_sessions (
                        session_id,
                        target_topic_id,
                        mode,
                        exam_profile,
                        status_json,
                        answers_json,
                        bayesian_skills_json,
                        created_at,
                        updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    session_id,
                    target_str,
                    mode,
                    exam_profile,
                    status_json,
                    answers_json,
                    bayesian_json,
                    created_at,
                    updated_at
                ))
            return True
        except Exception as e:
            print(f"[SessionDBManager Error] save_session failed: {e}", file=sys.stderr)
            return False
        finally:
            conn.close()

    def load_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        从 SQLite 检索并重构会话对象，支持服务重启后自动从持久化层恢复。
        """
        row = None
        conn = self._get_connection()
        try:
            cur = conn.execute("""
                SELECT session_id, target_topic_id, mode, exam_profile,
                       status_json, answers_json, bayesian_skills_json,
                       created_at, updated_at
                FROM assessment_sessions
                WHERE session_id = ?;
            """, (session_id,))
            row = cur.fetchone()
        except Exception as e:
            print(f"[SessionDBManager Error] load_session failed: {e}", file=sys.stderr)
            return None
        finally:
            conn.close()

        if not row:
            return None

        try:
            status_payload = json.loads(row["status_json"])
            answers_payload = json.loads(row["answers_json"])
            bayesian_payload = json.loads(row["bayesian_skills_json"])

            targets_list = status_payload.get("targets")
            if not targets_list and row["target_topic_id"]:
                targets_list = [t.strip() for t in row["target_topic_id"].split(",") if t.strip()]

            # 重新拼装完整 Session 构造字典
            full_session_data = {
                "targets": targets_list,
                "limit": status_payload.get("limit", 15),
                "order": status_payload.get("order", []),
                "stack": status_payload.get("stack", []),
                "status": status_payload.get("status", {}),
                "answers": answers_payload.get("answers", []),
                "attempts": answers_payload.get("attempts", {}),
                "mode": row["mode"] or "target",
                "scope": status_payload.get("scope"),
                "seed": status_payload.get("seed", "default"),
                "avoid": status_payload.get("avoid", []),
                "skills_posterior": bayesian_payload.get("skills_posterior", {}),
                "ancestor_confidence": bayesian_payload.get("ancestor_confidence", {}),
                "track_history": status_payload.get("track_history", []),
                "first_error_steps": bayesian_payload.get("first_error_steps", {}),
                "high_confidence_errors": bayesian_payload.get("high_confidence_errors", []),
                "skill_weight_multipliers": bayesian_payload.get("skill_weight_multipliers", {}),
                "duration_records": bayesian_payload.get("duration_records", {}),
                "confidence_records": bayesian_payload.get("confidence_records", {})
            }

            sess_obj = Session.from_dict(full_session_data)

            return {
                "session": sess_obj,
                "targets": targets_list,
                "limit": status_payload.get("limit", 15),
                "mode": row["mode"],
                "exam_profile": row["exam_profile"] or "beijing_100",
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "answered_items": answers_payload.get("answered_items", []),
                "last_recommended": status_payload.get("last_recommended")
            }
        except Exception as e:
            print(f"[SessionDBManager Error] load_session parse failed: {e}", file=sys.stderr)
            return None

    def list_sessions(self, limit: int = 50) -> List[Dict[str, Any]]:
        """获取所有已持久化存储的会话概览"""
        conn = self._get_connection()
        try:
            cur = conn.execute("""
                SELECT session_id, target_topic_id, mode, exam_profile,
                       created_at, updated_at
                FROM assessment_sessions
                ORDER BY updated_at DESC
                LIMIT ?;
            """, (limit,))
            rows = cur.fetchall()
            return [dict(r) for r in rows]
        except Exception as e:
            print(f"[SessionDBManager Error] list_sessions failed: {e}", file=sys.stderr)
            return []
        finally:
            conn.close()

    def delete_session(self, session_id: str) -> bool:
        """删除指定会话记录"""
        conn = self._get_connection()
        try:
            with conn:
                conn.execute("DELETE FROM assessment_sessions WHERE session_id = ?;", (session_id,))
            return True
        except Exception as e:
            print(f"[SessionDBManager Error] delete_session failed: {e}", file=sys.stderr)
            return False
        finally:
            conn.close()

    def record_consent(self, consent_data: Dict[str, Any]) -> bool:
        """记录监护人知情同意与数据授权记录"""
        conn = self._get_connection()
        try:
            with conn:
                conn.execute("""
                    INSERT INTO privacy_consents (
                        client_id, session_id, guardian_name,
                        agreed_terms_version, is_guardian_confirmed,
                        timestamp, ip_anonymized, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    consent_data.get("client_id"),
                    consent_data.get("session_id"),
                    consent_data.get("guardian_name", "法定监护人"),
                    consent_data.get("agreed_terms_version", "2026.1"),
                    1 if consent_data.get("is_guardian_confirmed") else 0,
                    consent_data.get("timestamp") or datetime.datetime.now().isoformat(),
                    consent_data.get("ip_anonymized", "127.0.0.1"),
                    consent_data.get("status", "consented")
                ))
            return True
        except Exception as e:
            print(f"[SessionDBManager Error] record_consent failed: {e}", file=sys.stderr)
            return False
        finally:
            conn.close()

    def get_latest_consent(self, client_id: Optional[str] = None, session_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """获取最新的监护人知情同意记录"""
        conn = self._get_connection()
        try:
            query = "SELECT * FROM privacy_consents WHERE 1=1"
            params = []
            if client_id:
                query += " AND client_id = ?"
                params.append(client_id)
            if session_id:
                query += " AND session_id = ?"
                params.append(session_id)
            query += " ORDER BY consent_id DESC LIMIT 1;"
            cur = conn.execute(query, tuple(params))
            row = cur.fetchone()
            return dict(row) if row else None
        except Exception as e:
            print(f"[SessionDBManager Error] get_latest_consent failed: {e}", file=sys.stderr)
            return None
        finally:
            conn.close()
