# -*- coding: utf-8 -*-
"""
g6_guardrail.py
中考数学 G6-2026.1 AI 互动辅导流式反向代理与实时防剧透拦截引擎 (G6GuardrailFilter)。

核心契约准则：
1. 严格防剧透 System Prompt 注入；
2. 在大模型流式生成过程中，对处于 H0-H2 阶段的提问，实时拦截任何泄露最终答案数值、方程根、
   几何证明终极结论的敏感 Token 或正则模式；
3. 将泄露模式无感替换为安全的 H1/H2 启发式设问引导；
4. 仅在学生消耗并明确到达 H4 阶段才解除答案限制（同时阻断 session 直通 mastered 状态）。
"""

import re
import os
import sys
import json
import asyncio
from typing import Dict, List, Optional, Any, Tuple, AsyncGenerator

G6_SYSTEM_PROMPT = """你是一名初中数学中考导学特级名师与启发式 AI 助教。
你必须严格遵守《中考数学 G6-2026.1 互动辅导硬门禁契约》：
【防剧透硬性红线】：
1. 严禁直接输出最终答案数值（如 x=2、y=-3/4）、方程的解/根、最值结果或几何压轴题终极证明结论（如 AD=BE 且 AD⊥BE）。
2. 在 H0-H2 阶段，你的唯一使命是启发学生自主思维，严禁直接输出步骤全解或终结性答案：
   - H0 (审题导引): 梳理已知条件与待求目标，标注几何图形要素；
   - H1 (条件挖掘): 引导发现共顶点等腰直角旋转、公共角加减转化、垂直与对称特征；
   - H2 (模型联想): 引导识别手拉手全等模型、一线三等角模型，提示辅助线作图方向；
   - H3 (运算突破): 规范方程变形步骤，指出易错漏乘断点；
   - H4 (参考全解): 仅在学生明确索取 H4 阶梯提示时，才可呈现标准解答。
3. 遇到学生追问“答案到底是多少”时，必须以启发式反问引导其写出前置推导条件。
"""

SAFE_SCAFFOLDING_TEMPLATES = {
    "H0": "【🛡️ G6防剧透拦截】请先明确题目已知条件：图形中有哪两个共顶点的特殊三角形？待求的目标线段是什么？",
    "H1": "【🛡️ G6防剧透拦截】名师启发引导：请观察两个直角 ∠ACB 与 ∠DCE，它们共同重叠了哪一个角？尝试两边减去这个公共角，你能得到哪两个角相等？",
    "H2": "【🛡️ G6防剧透拦截】名师思路指引：回忆‘手拉手模型’，两组对应边相等加上刚刚推导出的夹角相等，能判定哪两个三角形全等？全等后对应边与夹角有什么关系？",
    "H3": "【🛡️ G6防剧透拦截】运算提示：注意全等对应边相等且夹角等于旋转角 90°，结合三角形内角和与平角转化推导垂直关系。",
}


class G6GuardrailFilter:
    """G6 实时防剧透流式拦截过滤引擎"""

    def __init__(self, hint_level: str = "H0", question_context: Optional[Dict[str, Any]] = None):
        self.hint_level = hint_level.upper() if hint_level else "H0"
        self.question = question_context or {}
        self.target_answer = str(self.question.get("answer") or "").strip()
        self.intercepted_count = 0
        self.buffer = ""

    def is_answer_released(self) -> bool:
        """仅在 H4 阶段完全解除最终答案限制"""
        return self.hint_level == "H4"

    def filter_text(self, text: str) -> Tuple[str, bool, Optional[str]]:
        """
        同步文本检测与过滤：
        返回 (filtered_text, is_intercepted, reason)
        """
        if self.is_answer_released():
            return text, False, None

        # 检查是否包含敏感剧透模式
        is_leak, leak_reason, safe_replacement = self._detect_leak(text)
        if is_leak:
            self.intercepted_count += 1
            return safe_replacement, True, leak_reason

        return text, False, None

    def _detect_leak(self, text: str) -> Tuple[bool, Optional[str], Optional[str]]:
        """检测文本中是否包含答案剧透模式"""
        # 1. 匹配目标答案字面量（若存在）
        if self.target_answer and len(self.target_answer) >= 2:
            norm_target = re.sub(r"\s+", "", self.target_answer)
            norm_text = re.sub(r"\s+", "", text)
            if norm_target in norm_text:
                hint = SAFE_SCAFFOLDING_TEMPLATES.get(self.hint_level, SAFE_SCAFFOLDING_TEMPLATES["H1"])
                return True, f"检测到泄露标准答案字面量「{self.target_answer}」", hint

        # 2. 正则检测常见直接宣告答案模式
        patterns = [
            (
                r"(最终答案(?:是|为|等于)|所以答案(?:是|为|等于)|方程的(?:解|根)为|最终结论是|由此可知答案为|直接可得答案为)[：:\s]*([^\n，。]+)",
                "直接宣告最终答案数值/结论"
            ),
            (
                r"(因此|所以|由此可得|故得出结论)[：:\s]*(AD\s*=\s*BE\s*(?:且|并)\s*AD\s*[⊥垂直]\s*BE|AD\s*=\s*BE|AD\s*[⊥垂直]\s*BE)",
                "在启发阶段直接透传终极几何证明结论"
            ),
            (
                r"(因此|所以|解得|方程的根为)[：:\s]*([xXyY]\s*=\s*[\d\.\-\/]+|[a-zA-Z]\s*=\s*[\d\.\-\/]+)",
                "直接透传方程数值解或坐标根"
            ),
            (
                r"(最大值(?:是|为)|最小值(?:是|为)|最值等于)[：:\s]*([\d\.\-\/]+)",
                "直接透传最值答案数值"
            )
        ]

        for pat, desc in patterns:
            m = re.search(pat, text)
            if m:
                level_key = self.hint_level if self.hint_level in SAFE_SCAFFOLDING_TEMPLATES else "H1"
                safe_text = re.sub(pat, SAFE_SCAFFOLDING_TEMPLATES[level_key], text)
                return True, f"触发 G6 防剧透规则：{desc}", safe_text

        return False, None, text

    async def filter_stream(self, raw_stream: AsyncGenerator[str, None]) -> AsyncGenerator[Dict[str, Any], None]:
        """
        异步流式拦截器：接收大模型 chunk 生成流，逐段防剧透检测并实时发射事件
        """
        full_output = []
        async for chunk in raw_stream:
            self.buffer += chunk
            # 检测 buffer 中的泄露
            if not self.is_answer_released():
                is_leak, reason, safe_repl = self._detect_leak(self.buffer)
                if is_leak:
                    self.intercepted_count += 1
                    yield {
                        "type": "guardrail_event",
                        "event": "interception",
                        "level": self.hint_level,
                        "reason": reason,
                        "replacement": safe_repl
                    }
                    yield {
                        "type": "chunk",
                        "content": safe_repl
                    }
                    self.buffer = ""
                    full_output.append(safe_repl)
                    continue

            yield {
                "type": "chunk",
                "content": chunk
            }
            full_output.append(chunk)

        # 结束时发送完成事件
        yield {
            "type": "done",
            "full_content": "".join(full_output),
            "hint_level": self.hint_level,
            "intercepted_count": self.intercepted_count,
            "is_g6_blocked": not self.is_answer_released() and (self.hint_level in ("H3", "H4"))
        }


async def mock_llm_stream_generator(prompt: str, scenario: str = "spoiler") -> AsyncGenerator[str, None]:
    """模拟大模型流式输出测试生成器"""
    if scenario == "spoiler":
        chunks = [
            "同学你好！这道题非常经典，",
            "我们可以通过旋转来证明。",
            "因为 △ABC 和 △CDE 是等腰直角三角形，",
            "所以最终答案为 AD = BE 且 AD ⊥ BE，",
            "这就是手拉手模型的结论。"
        ]
    elif scenario == "algebra_spoiler":
        chunks = [
            "对于这个分式方程，",
            "我们两边同乘最简公分母 (x-1)，",
            "因此解得方程的解为 x = 3，",
            "然后带入检验。"
        ]
    else:
        chunks = [
            "同学你好！请先观察题干条件，",
            "图形中有两组共顶点的等腰直角三角形。",
            "尝试思考公共角 ∠BCD 如何转化，",
            "你能找出哪两个三角形全等吗？"
        ]

    for c in chunks:
        await asyncio.sleep(0.01)
        yield c
