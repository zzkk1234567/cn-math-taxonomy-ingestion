# -*- coding: utf-8 -*-
"""
step_dag.py
初中数学步骤级因果推演有向无环图 (StepDAG) 领域模型与拓扑验证器。

核心职责：
1. 定义严密的步骤节点 (StepNode) 与因果图谱 (StepDAG) 数据结构；
2. 提供依赖回溯、前置因果链抽取与拓扑无环检查 (validate_topology)；
3. 定义步骤追问请求与响应契约 (StepInquiryRequest, StepInquiryResponse)。
"""

from enum import Enum
from typing import Dict, List, Optional, Any, Set, Tuple
from pydantic import BaseModel, Field, field_validator


class InquiryType(str, Enum):
    """步骤追问四大典型意图"""
    HOW_DERIVED = "HOW_DERIVED"      # 推导细化：这步是怎么算出来的？跳步太多
    WHY_THEOREM = "WHY_THEOREM"      # 定理依据：这里用了什么定理、公式与核心考点？
    HOW_THINK = "HOW_THINK"          # 思路启发：考试时怎么能想到这么做？题眼是什么？
    WHAT_IF = "WHAT_IF"              # 反事实探究：为什么不能用另一种方法/换一种移项方式？


class StepNode(BaseModel):
    """解题因果图中的单个步骤节点"""
    step_id: str = Field(..., description="步骤唯一标识，如 step_1")
    step_index: int = Field(..., ge=1, description="步骤排版序号")
    statement_latex: str = Field(..., description="核心数学推导 LaTeX 表达式")
    statement_natural: Optional[str] = Field(default="", description="自然语言简述")
    action_type: str = Field(..., description="数学动作谓词，如 SOLVE_INEQUALITY_TRANSPOSE")
    premises: List[str] = Field(default_factory=list, description="前置依赖的步骤 ID 或已知条件节点列表")
    theorem_justification: str = Field(..., description="定理依据，如 不等式基本性质3")
    knowledge_point_id: str = Field(..., description="微技能代号，如 cnm_089")
    knowledge_point_name: str = Field(..., description="微技能中文名")
    exam_point_id: str = Field(..., description="核心考点代号")
    exam_point_name: str = Field(..., description="核心考点中文名")
    pedagogical_model: Optional[str] = Field(default="", description="教学解题模型名（严禁 MOD_ 前缀）")
    score_weight: float = Field(default=0.5, ge=0.0, description="参考分值")
    sub_derivations: List[str] = Field(default_factory=list, description="展开的原子微计算过程，供推导细化展开")
    common_misconceptions: List[str] = Field(default_factory=list, description="该步常见失误陷阱")
    thinking_method: Optional[str] = Field(default="", description="解题心法与启发式指引")
    cas_expression: Optional[str] = Field(default=None, description="供 CAS 核验的符号表达式")

    @field_validator("pedagogical_model")
    @classmethod
    def check_no_mod_prefix(cls, v: Optional[str]) -> Optional[str]:
        if v and ("MOD_" in v or "model_" in v):
            raise ValueError(f"教学模型名称必须纯中文，严禁内部代号泄露: {v}")
        return v


class StepDAG(BaseModel):
    """完整题目的步骤因果有向无环图"""
    question_id: str = Field(..., description="题目代号，如 T06, T20, T24")
    model_name: str = Field(..., description="纯中文教学解题模型名称")
    standard_solution_latex: str = Field(..., description="完整题解 LaTeX 全文")
    root_premises: List[str] = Field(default_factory=list, description="题干初始已知条件节点")
    final_conclusion_step_id: str = Field(..., description="终结结论步骤 ID")
    steps: List[StepNode] = Field(..., description="按推导拓扑顺序排列的步骤列表")

    @field_validator("model_name")
    @classmethod
    def check_no_mod_model(cls, v: str) -> str:
        if "MOD_" in v or "model_" in v:
            raise ValueError(f"模型名称必须纯中文，严禁包含 MOD_ 或 model_: {v}")
        return v

    def get_step(self, step_id: str) -> Optional[StepNode]:
        """根据 step_id 获取节点"""
        for s in self.steps:
            if s.step_id == step_id:
                return s
        return None

    def get_ancestors(self, step_id: str) -> List[StepNode]:
        """递归获取指定步骤的所有前置因果依赖节点（逆拓扑序）"""
        visited: Set[str] = set()
        ancestors: List[StepNode] = []

        def dfs(curr_id: str):
            curr_node = self.get_step(curr_id)
            if not curr_node:
                return
            for p in curr_node.premises:
                if p not in visited and not p.startswith("premise_"):
                    visited.add(p)
                    p_node = self.get_step(p)
                    if p_node:
                        ancestors.append(p_node)
                        dfs(p)

        dfs(step_id)
        # 按 step_index 正向排序
        ancestors.sort(key=lambda x: x.step_index)
        return ancestors

    def validate_topology(self) -> Tuple[bool, Optional[str]]:
        """
        校验因果图拓扑自洽性：
        1. 验证终结步骤必须存在；
        2. 验证所有前置依赖在定义或已知条件中存在；
        3. 验证依赖关系无环 (DAG 判定)；
        4. 验证依赖步骤的 index 严格小于当前步骤（推导时间单调性）。
        """
        step_ids = {s.step_id for s in self.steps}
        if self.final_conclusion_step_id not in step_ids:
            return False, f"终结结论步骤 ID '{self.final_conclusion_step_id}' 不在步骤列表中"

        step_map = {s.step_id: s for s in self.steps}
        known_premises = set(self.root_premises)

        for s in self.steps:
            for p in s.premises:
                if p in known_premises:
                    continue
                if p not in step_map:
                    return False, f"步骤 {s.step_id} 依赖了不存在的前置节点 '{p}'"
                p_node = step_map[p]
                if p_node.step_index >= s.step_index:
                    return False, f"步骤 {s.step_id} (序号 {s.step_index}) 依赖了未来步骤 {p} (序号 {p_node.step_index})，违背因果单调性"

        # 检测有向环
        visited: Dict[str, int] = {}  # 0: 未访问, 1: 访问中, 2: 已完成

        def has_cycle(u: str) -> bool:
            visited[u] = 1
            node = step_map[u]
            for v in node.premises:
                if v not in step_map:
                    continue
                if visited.get(v, 0) == 1:
                    return True
                if visited.get(v, 0) == 0 and has_cycle(v):
                    return True
            visited[u] = 2
            return False

        for sid in step_ids:
            if visited.get(sid, 0) == 0:
                if has_cycle(sid):
                    return False, f"StepDAG 存在因果循环依赖环，违背有向无环图 (DAG) 约束"

        return True, None


class StepInquiryRequest(BaseModel):
    """步骤追问请求载荷"""
    session_id: Optional[str] = Field(default=None, description="测评会话 ID")
    question_id: str = Field(..., description="题目代号，如 T06, T20, T24")
    step_id: str = Field(..., description="追问的步骤 ID，如 step_5")
    inquiry_type: InquiryType = Field(default=InquiryType.HOW_DERIVED, description="追问意图分类")
    user_message: Optional[str] = Field(default="", description="学生自由追问内容")
    handler_mode: Optional[str] = Field(default=None, description="处理后端: 'rule' (默认) 或 'grounded_llm'")


class StepInquiryResponse(BaseModel):
    """步骤追问结构化响应"""
    success: bool = True
    question_id: str
    step_id: str
    inquiry_type: str
    step_statement: str
    explanation: str
    scaffolding_question: str
    sub_derivations: List[str]
    knowledge_point: Dict[str, str]
    exam_point: Dict[str, str]
    theorem_justification: str
    cas_verification: Optional[Dict[str, Any]] = None
    counter_example: Optional[Dict[str, Any]] = None
    geometric_model_recommendation: Optional[Dict[str, Any]] = Field(default=None, description="几何特征模型与辅助线推荐策略载荷")
    handler_mode: Optional[str] = Field(default="rule", description="实际执行的处理后端")
    grounding_status: Optional[str] = Field(default="grounded_cas", description="事实底座绑定状态")
    syllabus_passed: bool = Field(default=True, description="初中课标超纲审查通过与否")
