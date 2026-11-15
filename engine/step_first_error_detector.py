# -*- coding: utf-8 -*-
"""
step_first_error_detector.py
手写步骤与公式识别及自动首错捕获引擎 (Step First Error Detector)。

核心功能：
1. 【多模态步骤链解析】：输入学生手写文本、OCR识别文本块 (TextBlock) 或手写识别草稿；
2. 【因果证明链对齐】：与标准几何因果证明链 (ProofChainDAG) 或标准代数演算步骤逐项智能对齐；
3. 【自动首错与微技能映射】：
   - 自动检测第一处偏离（如：辅助线构造错误、角平分线性质误用、代数去分母漏项、全等判定条件不足等）；
   - 精确映射为初中数学微技能 ID（如 cnm_333, cnm_334, cnm_130, cnm_164, cnm_316）；
   - 输出符合 G6 规范的启发式 H1/H2 引导语，无感打通从“学生步骤草稿”到“自动定位首错微技能”。
"""

import re
import os
import sys
from typing import Dict, List, Optional, Any, Union, Tuple
from dataclasses import dataclass, field

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "engine"))

# 尝试导入 geometry_schema
try:
    from agents.geometry_schema import ProofChainDAG, ProofStep
except ImportError:
    # 动态添加 math-exam-analyzer 路径
    ANALYZER_DIR = os.path.join(os.path.dirname(ROOT), "八上数学期末", "数学试卷", "math-exam-analyzer")
    if os.path.exists(ANALYZER_DIR):
        sys.path.insert(0, ANALYZER_DIR)
        from agents.geometry_schema import ProofChainDAG, ProofStep
    else:
        # 兼容简易定义
        class ProofStep:
            def __init__(self, step_id: int, statement: str, reason: str = "", premises: list = None, skill_id: str = None):
                self.step_id = step_id
                self.statement = statement
                self.reason = reason
                self.premises = premises or []
                self.skill_id = skill_id

        class ProofChainDAG:
            def __init__(self, steps: list = None, target_conclusion: str = ""):
                self.steps = steps or []
                self.target_conclusion = target_conclusion

# ------------------ P1-3: SymPy 符号代数引擎与数学等价判定器 ------------------
try:
    import sympy as sp
    from sympy.parsing.sympy_parser import (
        parse_expr,
        standard_transformations,
        implicit_multiplication_application,
        convert_xor
    )
    SYMPY_TRANSFORMATIONS = standard_transformations + (implicit_multiplication_application, convert_xor)
    SYMPY_AVAILABLE = True
except ImportError:
    sp = None
    SYMPY_TRANSFORMATIONS = None
    SYMPY_AVAILABLE = False


@dataclass
class AlgebraicCheckResult:
    """代数步骤等价与错误诊断结果"""
    is_equivalent: bool
    error_type: Optional[str] = None
    skill_id: Optional[str] = None
    skill_name: Optional[str] = None
    deviation_reason: Optional[str] = None
    scaffolding_hint: Optional[str] = None
    expected_statement: Optional[str] = None
    actual_statement: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_equivalent": self.is_equivalent,
            "error_type": self.error_type,
            "skill_id": self.skill_id,
            "skill_name": self.skill_name,
            "deviation_reason": self.deviation_reason,
            "scaffolding_hint": self.scaffolding_hint,
            "expected_statement": self.expected_statement,
            "actual_statement": self.actual_statement,
            "details": self.details
        }


class AlgebraicEquivalenceChecker:
    """
    初中代数步骤等价性与核心失误智能归因器 (基于 SymPy 符号表达式树):
    1. 支持分式方程去分母、一元一次/二次方程移项变号、整式加减去括号、因式分解与配方法;
    2. 基于 SymPy 表达式树解析与零点化简差，数学级精准判定两步推导是否等价;
    3. 精准归因三大核心代数失误：
       - 去分母漏乘常数项 (cnm_130)
       - 移项未变号 (cnm_089)
       - 去括号负号分配错误 (cnm_088)
    """

    SKILL_MAP = {
        "cnm_130": "分式方程去分母防漏项与增根检验",
        "cnm_089": "一元一次/二次方程移项变号法则",
        "cnm_088": "整式加减去括号法则与负号分配律",
        "cnm_092": "整式乘法与因式分解恒等变形",
        "cnm_223": "一元二次方程因式分解与十字相乘",
        "cnm_229": "二次函数与一元二次方程配方法与转化",
        "cnm_058": "平行线的性质与同旁内角互补定理",
        "cnm_318": "相似三角形的性质与对应边成比例定理"
    }

    def __init__(self, skills_taxonomy: Optional[Dict[str, str]] = None):
        self.skills_map = dict(self.SKILL_MAP)
        if skills_taxonomy:
            self.skills_map.update(skills_taxonomy)

    @classmethod
    def is_geometry_text(cls, text: str) -> bool:
        """识别是否为几何因果推导步骤（避免代数引擎误判几何证明语句）"""
        if not text:
            return False
        geom_symbols = {"∠", "△", "≌", "⊥", "≅", "°", "∥", "∽"}
        if any(sym in text for sym in geom_symbols):
            return True
        if re.search(r"(全等|角平分线|垂直|平行|平分|中点|线段|公理|定理|证明|三角形|手拉手|相似|同旁内角|内错角|同位角)", text):
            return True
        return False

    @classmethod
    def clean_math_text(cls, text: str) -> str:
        """数学代数文本规范化：清理中文标点、连接前缀并转换 LaTeX 表达式"""
        if not text:
            return ""
        s = text.strip()
        # 清除步骤前缀与标点 (仅匹配明确序号前缀，杜绝误删常数数字如 '1')
        s = re.sub(r"^(?:[\(（][0-9一二三四①②③④⑤⑥]+[\)）]|[0-9]+[\.、:：]|[①②③④⑤⑥])\s*", "", s)
        s = re.sub(r"^[∵∴因所为以解证明得\s]+", "", s)
        s = re.sub(r"^(去分母得|去括号得|移项得|两边同乘.*得|化简得|整理得|配方得|因式分解得|分解因式得)[\s:：]*", "", s)
        # 全角标点替换
        s = s.replace("（", "(").replace("）", ")").replace("【", "[").replace("】", "]")
        s = s.replace("＋", "+").replace("－", "-").replace("＝", "=").replace("×", "*").replace("÷", "/")
        # LaTeX \frac{A}{B} 替换为 ((A)/(B))
        frac_pattern = r"\\frac\{([^{}]+)\}\{([^{}]+)\}"
        while re.search(frac_pattern, s):
            s = re.sub(frac_pattern, r"((\1)/(\2))", s)
        # LaTeX 乘方
        s = s.replace("^", "**")
        return s.strip()

    def parse_expr_safe(self, expr_str: str) -> Optional[Any]:
        """安全解析代数表达式为 SymPy 符号对象"""
        if not SYMPY_AVAILABLE or not expr_str:
            return None
        cleaned = self.clean_math_text(expr_str)
        try:
            return parse_expr(cleaned, transformations=SYMPY_TRANSFORMATIONS)
        except Exception:
            # 容错：尝试去除首尾多余括号
            try:
                cleaned_alt = re.sub(r"^\((.*)\)$", r"\1", cleaned)
                return parse_expr(cleaned_alt, transformations=SYMPY_TRANSFORMATIONS)
            except Exception:
                return None

    def is_equation(self, text: str) -> bool:
        """判定是否为等式/方程"""
        cleaned = self.clean_math_text(text)
        return "=" in cleaned and cleaned.count("=") == 1

    def split_equation(self, text: str) -> Tuple[str, str]:
        """拆分方程为左边与右边"""
        cleaned = self.clean_math_text(text)
        parts = cleaned.split("=")
        return parts[0].strip(), parts[1].strip()

    def check_steps(self, step1_raw: str, step2_raw: str) -> AlgebraicCheckResult:
        """
        核心推导判定：分析 step1 与 step2 是否数学等价；若不等价，智能归因失误模式
        """
        if not SYMPY_AVAILABLE:
            return AlgebraicCheckResult(
                is_equivalent=True,
                details={"warning": "SymPy 库未就绪，跳过符号推导严格检验"}
            )

        # 几何证明上下文过滤：严禁将几何推导语句误送入纯代数等价判定
        if self.is_geometry_text(step1_raw) or self.is_geometry_text(step2_raw):
            return AlgebraicCheckResult(
                is_equivalent=True,
                details={"notice": "几何证明步骤，交给几何因果证明链处理"}
            )

        c1 = self.clean_math_text(step1_raw)
        c2 = self.clean_math_text(step2_raw)

        # 1. 双方均为方程
        if self.is_equation(c1) and self.is_equation(c2):
            return self._check_equation_transition(step1_raw, step2_raw, c1, c2)

        # 2. 双方均为代数式（化简变形）
        if not self.is_equation(c1) and not self.is_equation(c2):
            return self._check_expression_transition(step1_raw, step2_raw, c1, c2)

        # 3. 一方为方程而另一方为表达式，形式不匹配
        return AlgebraicCheckResult(
            is_equivalent=False,
            error_type="EQUATION_EXPRESSION_MISMATCH",
            deviation_reason="推导步骤结构不匹配：一方为代数方程而另一方为非方程代数式",
            expected_statement=step1_raw,
            actual_statement=step2_raw
        )

    def _check_equation_transition(
        self, step1_raw: str, step2_raw: str, c1: str, c2: str
    ) -> AlgebraicCheckResult:
        """核验方程变形：分式去分母、移项、配方等"""
        l1_str, r1_str = self.split_equation(c1)
        l2_str, r2_str = self.split_equation(c2)

        l1 = self.parse_expr_safe(l1_str)
        r1 = self.parse_expr_safe(r1_str)
        l2 = self.parse_expr_safe(l2_str)
        r2 = self.parse_expr_safe(r2_str)

        if any(x is None for x in [l1, r1, l2, r2]):
            # 符号解析失败，回退
            return AlgebraicCheckResult(
                is_equivalent=True,
                details={"warning": "方程符号语法解析未完全识别，跳过代数报错"}
            )

        diff1 = sp.simplify(l1 - r1)
        diff2 = sp.simplify(l2 - r2)

        # 检查是否完全等价 (即两方程之差为 0 或成比例倍数)
        if sp.simplify(diff1 - diff2) == 0:
            return AlgebraicCheckResult(is_equivalent=True, actual_statement=step2_raw)

        # 判断是否存在同解比例倍数 (如两边同乘常数 k)
        ratio = sp.simplify(diff2 / diff1) if diff1 != 0 else None
        if ratio is not None and ratio.is_constant() and ratio != 0:
            return AlgebraicCheckResult(is_equivalent=True, actual_statement=step2_raw)

        # 判断是否存在公分母同乘关系 (分式方程正确去分母变形: 两边同乘最简公分母)
        denoms = []
        for t in sp.Add.make_args(l1) + sp.Add.make_args(r1):
            _, d = sp.fraction(t)
            if d != 1 and len(d.free_symbols) > 0 and d not in denoms:
                denoms.append(d)
        if denoms:
            common_den = denoms[0]
            for d in denoms[1:]:
                common_den = sp.lcm(common_den, d)
            raw_diff = l1 - r1
            if sp.simplify(diff2 - common_den * raw_diff) == 0 or sp.simplify(diff2 + common_den * raw_diff) == 0:
                return AlgebraicCheckResult(is_equivalent=True, actual_statement=step2_raw)
            mult_ratio = sp.simplify(diff2 / (common_den * raw_diff)) if raw_diff != 0 else None
            if mult_ratio is not None and mult_ratio.is_constant() and mult_ratio != 0:
                return AlgebraicCheckResult(is_equivalent=True, actual_statement=step2_raw)

        # ---------------- 归因诊断 1：分式方程去分母漏乘常数项 ----------------
        leak_res = self._detect_fraction_denominator_leak(l1, r1, l2, r2, step1_raw, step2_raw)
        if leak_res:
            return leak_res

        # ---------------- 归因诊断 2：一元二次方程配方法（两边未同时加常数项平方或符号错误） ----------------
        sq_res = self._detect_completing_the_square_error(l1, r1, l2, r2, step1_raw, step2_raw)
        if sq_res:
            return sq_res

        # ---------------- 归因诊断 3：一元二次方程因式分解（十字相乘展开失误） ----------------
        fact_res = self._detect_factorization_cross_product_error(l1, r1, l2, r2, step1_raw, step2_raw)
        if fact_res:
            return fact_res

        # ---------------- 归因诊断 4：方程移项未变号 ----------------
        trans_res = self._detect_transposition_sign_error(l1, r1, l2, r2, step1_raw, step2_raw)
        if trans_res:
            return trans_res

        # ---------------- 归因诊断 5：去括号符号分配错误 ----------------
        paren_res = self._detect_equation_parenthesis_error(l1, r1, l2, r2, step1_raw, step2_raw)
        if paren_res:
            return paren_res

        # ---------------- 通用代数不等价 ----------------
        return AlgebraicCheckResult(
            is_equivalent=False,
            error_type="ALGEBRAIC_INEQUIVALENT",
            skill_id="cnm_089",
            skill_name=self.skills_map.get("cnm_089", "代数方程运算与恒等变形"),
            deviation_reason="代数变形后方程与前一步不具备数学等价性，存在计算或移项误差。",
            scaffolding_hint="【H1审题引导】请仔细检查当前变形步骤中各项系数、符号与运算过程。",
            expected_statement=step1_raw,
            actual_statement=step2_raw,
            details={"diff1": str(diff1), "diff2": str(diff2)}
        )

    def _detect_fraction_denominator_leak(
        self, l1: Any, r1: Any, l2: Any, r2: Any, step1_raw: str, step2_raw: str
    ) -> Optional[AlgebraicCheckResult]:
        """检测分式方程去分母漏乘常数项（如 x/(x-1) - 2 = 1/(x-1) => x - 2 = 1）"""
        diff1 = l1 - r1
        terms = sp.Add.make_args(diff1)
        denoms = []
        for t in terms:
            _, d = sp.fraction(t)
            if d != 1 and len(d.free_symbols) > 0:
                denoms.append(d)

        if not denoms:
            # 原方程不包含含变量的分母，非分式方程去分母场景
            return None

        # 计算最简公分母
        common_den = denoms[0]
        for d in denoms[1:]:
            common_den = sp.lcm(common_den, d)

        # 构造“漏乘常数项”模拟方程差值
        leak_terms = []
        correct_terms = []
        has_constant_or_poly = False

        for t in terms:
            num, den = sp.fraction(t)
            if den == 1 or len(den.free_symbols) == 0:
                # 独立常数项或整式项
                has_constant_or_poly = True
                leak_terms.append(t)  # 漏乘常数项！
                correct_terms.append(t * common_den)  # 正确应乘以公分母
            else:
                mult = sp.cancel(common_den / den)
                leak_terms.append(num * mult)
                correct_terms.append(num * mult)

        if not has_constant_or_poly:
            return None

        sim_leak_diff = sp.simplify(sp.Add(*leak_terms))
        sim_correct_diff = sp.simplify(sp.Add(*correct_terms))
        s_diff = sp.simplify(l2 - r2)

        # 检查学生步骤是否严格匹配“漏乘常数项”方程
        is_leak_match = (sp.simplify(s_diff - sim_leak_diff) == 0)
        # 或者比值成常数
        if not is_leak_match and sim_leak_diff != 0 and s_diff != 0:
            r = sp.simplify(s_diff / sim_leak_diff)
            if r.is_constant() and r != 0:
                is_leak_match = True

        if is_leak_match:
            correct_eq_repr = f"去分母标准整式: {sim_correct_diff} = 0"
            return AlgebraicCheckResult(
                is_equivalent=False,
                error_type="ALGEBRAIC_CLEAR_DENOMINATOR_LEAK",
                skill_id="cnm_130",
                skill_name=self.skills_map.get("cnm_130", "分式方程去分母防漏项与增根检验"),
                deviation_reason=(
                    f"分式方程去分母错误：两边同乘最简公分母 ({common_den}) 时，"
                    "未含分母的独立常数项或整式项漏乘了公分母，产生整式断点。"
                ),
                scaffolding_hint=(
                    f"【H1提示】解分式方程两边同乘最简公分母 ({common_den}) 时，"
                    "务必确保方程两边的‘每一项’（尤其是常数项）都乘以公分母，切勿漏乘！"
                ),
                expected_statement=correct_eq_repr,
                actual_statement=step2_raw,
                details={"common_denominator": str(common_den), "sim_leak": str(sim_leak_diff)}
            )

        return None

    def _detect_transposition_sign_error(
        self, l1: Any, r1: Any, l2: Any, r2: Any, step1_raw: str, step2_raw: str
    ) -> Optional[AlgebraicCheckResult]:
        """检测移项未变号（如 3x - 5 = x + 1 => 3x + x = 1 + 5）"""
        diff1 = sp.simplify(l1 - r1)
        diff2 = sp.simplify(l2 - r2)
        delta = sp.simplify(diff2 - diff1)

        # 移项符号翻转数学特征：差值为某移动项的 2 倍 (即 +/- 2 * term)
        cand_term = sp.simplify(delta / 2)
        if cand_term == 0:
            return None

        # 检查 cand_term 是否存在于原方程的项中
        orig_terms = sp.Add.make_args(l1) + sp.Add.make_args(r1) + sp.Add.make_args(diff1)
        term_matched = False
        matched_name = str(cand_term)

        for t in orig_terms:
            if sp.simplify(t - cand_term) == 0 or sp.simplify(t + cand_term) == 0:
                term_matched = True
                matched_name = str(t)
                break

        if term_matched:
            return AlgebraicCheckResult(
                is_equivalent=False,
                error_type="ALGEBRAIC_TRANSPOSITION_SIGN_ERROR",
                skill_id="cnm_089",
                skill_name=self.skills_map.get("cnm_089", "一元一次/二次方程移项变号法则"),
                deviation_reason=(
                    f"方程移项未变号：项 ‘{matched_name}’ 跨越等号由一边移至另一边时未改变正负符号。"
                ),
                scaffolding_hint="【H1审题引导】方程移项基本法则：‘移项要变号’。项从等号一边移到另一边时，正负号必须反转！",
                expected_statement="移项并变号得规范方程",
                actual_statement=step2_raw,
                details={"error_term": matched_name, "delta": str(delta)}
            )

        return None

    def _detect_equation_parenthesis_error(
        self, l1: Any, r1: Any, l2: Any, r2: Any, step1_raw: str, step2_raw: str
    ) -> Optional[AlgebraicCheckResult]:
        """检测方程中的去括号负号分配错误"""
        diff1 = sp.simplify(l1 - r1)
        diff2 = sp.simplify(l2 - r2)
        delta = sp.simplify(diff2 - diff1)

        if "-" in step1_raw and "(" in step1_raw:
            # 存在负号括号结构
            # 若常数差为非零偶数或单项的 2 倍
            if delta != 0:
                return AlgebraicCheckResult(
                    is_equivalent=False,
                    error_type="ALGEBRAIC_PARENTHESIS_SIGN_ERROR",
                    skill_id="cnm_088",
                    skill_name=self.skills_map.get("cnm_088", "整式加减去括号法则与负号分配律"),
                    deviation_reason="去括号符号分配错误：括号前为负号时，未能将负号正确分配到括号内部的每一项（漏变号）。",
                    scaffolding_hint="【H1审题引导】去括号法则：括号前是‘-’号，去掉括号和它前面的‘-’号，括号里各项都必须改变符号！",
                    expected_statement="去括号正确变号后的方程",
                    actual_statement=step2_raw,
                    details={"delta": str(delta)}
                )
        return None

    def _detect_factorization_cross_product_error(
        self, l1: Any, r1: Any, l2: Any, r2: Any, step1_raw: str, step2_raw: str
    ) -> Optional[AlgebraicCheckResult]:
        """
        检测一元二次方程因式分解（十字相乘展开失误）:
        例如 x^2 - 5x + 6 = 0 因式分解误写为 (x - 1)(x - 6) = 0
        常数项乘积虽然均为 6，但展开后一次项为 -7x，未能配出一项系数 -5x。
        """
        diff1 = sp.simplify(l1 - r1)
        diff2 = sp.simplify(l2 - r2)

        free_syms = list(diff1.free_symbols | diff2.free_symbols)
        if len(free_syms) != 1:
            return None
        sym = free_syms[0]

        c2 = self.clean_math_text(step2_raw)
        has_factored_pattern = bool(re.search(r"\([^\)]+\)\s*\*?\s*\([^\)]+\)", c2)) or isinstance(l2, sp.Mul) or (r2 == 0 and isinstance(diff2, sp.Mul))

        try:
            poly1 = sp.Poly(diff1, sym)
            poly2 = sp.Poly(sp.expand(diff2), sym)
        except Exception:
            return None

        if poly1.degree() == 2 and poly2.degree() == 2:
            A, B, C = poly1.all_coeffs()
            A2, B2, C2 = poly2.all_coeffs()

            if has_factored_pattern:
                # 情况 1: 二次项与常数项积相等，但一次项交叉相乘失误 (典型十字相乘失误)
                if sp.simplify(A - A2) == 0 and sp.simplify(C - C2) == 0 and sp.simplify(B - B2) != 0:
                    return AlgebraicCheckResult(
                        is_equivalent=False,
                        error_type="FACTORIZATION_CROSS_PRODUCT_ERROR",
                        skill_id="cnm_092",
                        skill_name=self.skills_map.get("cnm_092", "一元二次方程因式分解与十字相乘"),
                        deviation_reason=(
                            f"一元二次方程十字相乘因式分解失误：分解式展开后一次项为 ({B2}){sym}，"
                            f"与原方程一次项 ({B}){sym} 不符（常数项乘积虽然均为 {C}，但交叉相乘未能凑出一项系数）。"
                        ),
                        scaffolding_hint=(
                            f"【H1提示】十字相乘法则：因式分解为 (x+p)(x+q)=0 时，常数项乘积 pq 必须等于 {C}，"
                            f"且一次项系数 p+q 必须严格等于 {B}。请重新检验因数符号与拆分搭配！"
                        ),
                        expected_statement=f"正确因式分解为: {sp.factor(diff1)} = 0",
                        actual_statement=step2_raw,
                        details={"expected_B": str(B), "actual_B": str(B2), "constant_C": str(C)}
                    )
                # 情况 2: 一次项相同但常数项乘积符号或数值失误
                elif sp.simplify(A - A2) == 0 and sp.simplify(B - B2) == 0 and sp.simplify(C - C2) != 0:
                    return AlgebraicCheckResult(
                        is_equivalent=False,
                        error_type="FACTORIZATION_CONSTANT_TERM_ERROR",
                        skill_id="cnm_092",
                        skill_name=self.skills_map.get("cnm_092", "一元二次方程因式分解与十字相乘"),
                        deviation_reason=(
                            f"一元二次方程因式分解常数项失误：分解式展开后常数项为 {C2}，"
                            f"与原方程常数项 {C} 不符（一次项虽然均为 ({B}){sym}，但因式常数项符号或数值错误）。"
                        ),
                        scaffolding_hint=(
                            f"【H1提示】十字相乘法则：因式分解常数项乘积必须等于 {C}，请检查两个因式中的常数项正负号分配！"
                        ),
                        expected_statement=f"正确因式分解为: {sp.factor(diff1)} = 0",
                        actual_statement=step2_raw,
                        details={"expected_C": str(C), "actual_C": str(C2)}
                    )
                # 情况 3: 整体交叉相乘失误 (系数不匹配但明确书写了分解乘积)
                elif sp.simplify(A - A2) == 0 and (sp.simplify(B - B2) != 0 or sp.simplify(C - C2) != 0):
                    return AlgebraicCheckResult(
                        is_equivalent=False,
                        error_type="FACTORIZATION_CROSS_PRODUCT_ERROR",
                        skill_id="cnm_092",
                        skill_name=self.skills_map.get("cnm_092", "一元二次方程因式分解与十字相乘"),
                        deviation_reason=(
                            f"一元二次方程因式分解展开不成立：分解式展开为 {poly2.as_expr()}，"
                            f"与原方程多项式 {poly1.as_expr()} 不等价。"
                        ),
                        scaffolding_hint="【H1提示】请将分解后的两个一次因式在草稿纸上展开相乘，核验展开后的二次项、一次项和常数项是否与原方程完全一致！",
                        expected_statement=f"正确因式分解为: {sp.factor(diff1)} = 0",
                        actual_statement=step2_raw,
                        details={"expanded": str(poly2.as_expr()), "original": str(poly1.as_expr())}
                    )
        return None

    def _detect_completing_the_square_error(
        self, l1: Any, r1: Any, l2: Any, r2: Any, step1_raw: str, step2_raw: str
    ) -> Optional[AlgebraicCheckResult]:
        """
        检测一元二次方程配方法错误：
        1. 两边未同时加常数项平方（右边漏加，如 x^2 + 6x = 7 => (x + 3)^2 = 7）
        2. 配方法符号错误（如 x^2 - 4x = 5 => (x + 2)^2 = 9，中间负号误写为正号）
        """
        c2 = self.clean_math_text(step2_raw)
        free_syms = list((l1 - r1).free_symbols | (l2 - r2).free_symbols)
        if len(free_syms) != 1:
            return None
        sym = free_syms[0]

        # 检查 l2 或 diff2 中是否包含完全平方结构 (sym + k)**2
        sq_term = None
        mult_coeff = 1
        if isinstance(l2, sp.Pow) and l2.exp == 2:
            sq_term = l2
        elif isinstance(l2, sp.Mul):
            for arg in l2.args:
                if isinstance(arg, sp.Pow) and arg.exp == 2:
                    sq_term = arg
                    mult_coeff = l2 / arg
                    break

        if sq_term is None:
            for t in sp.Add.make_args(l2):
                if isinstance(t, sp.Pow) and t.exp == 2:
                    sq_term = t
                    break

        if sq_term is None:
            return None

        base = sq_term.base
        try:
            poly_base = sp.Poly(base, sym)
        except Exception:
            return None

        if poly_base.degree() != 1:
            return None

        base_coeffs = poly_base.all_coeffs()  # [m, k] where base = m*sym + k
        if len(base_coeffs) != 2:
            return None
        m_lead, k_const = base_coeffs

        try:
            poly1 = sp.Poly(sp.expand(l1 - r1), sym)
        except Exception:
            return None

        if poly1.degree() != 2:
            return None

        A, B, C = poly1.all_coeffs()

        half_b = sp.simplify(B / (2 * A)) if A != 0 else None
        if half_b is None:
            return None

        # 1. 检查配方符号错误：原方程一次项为负 (B < 0)，但配方误写为加号 (k_const > 0 且 k_const == -half_b)
        if sp.simplify(k_const + half_b) == 0 and sp.simplify(half_b) != 0:
            correct_sign = "+" if half_b > 0 else "-"
            wrong_sign = "+" if k_const > 0 else "-"
            return AlgebraicCheckResult(
                is_equivalent=False,
                error_type="COMPLETING_SQUARE_SIGN_ERROR",
                skill_id="cnm_229",
                skill_name=self.skills_map.get("cnm_229", "一元二次方程配方法与转化"),
                deviation_reason=(
                    f"一元二次方程配方法符号错误：原方程一次项为 ({B}){sym}，"
                    f"完全平方式中间符号应与一次项同号（应写为 ({sym} {correct_sign} {abs(half_b)})²），"
                    f"误将符号写反为 ({sym} {wrong_sign} {abs(k_const)})²。"
                ),
                scaffolding_hint=(
                    f"【H1提示】完全平方公式：(a ± b)² = a² ± 2ab + b²。"
                    f"当一次项为 ({B}){sym} 时，配方括号内符号必须为 '{correct_sign}'，切勿弄错符号！"
                ),
                expected_statement=f"({sym} {correct_sign} {abs(half_b)})² 形式",
                actual_statement=step2_raw,
                details={"expected_k": str(half_b), "actual_k": str(k_const)}
            )

        # 2. 检查右边漏加常数项平方：左边加上了 k_const^2，但右边未加 (如 (x + 3)^2 = 7，正确应为 7 + 9 = 16) 或仅加了 k 未平方
        if sp.simplify(k_const - half_b) == 0:
            square_added = sp.simplify(mult_coeff * (k_const ** 2))
            diff_rhs = sp.simplify(r2 - r1) if hasattr(r1, "is_constant") and r1.is_constant() else None
            is_rhs_leaked = (
                (diff_rhs == 0)
                or (diff_rhs is not None and sp.simplify(diff_rhs - k_const) == 0)
                or (sp.simplify(sp.expand(l2 - r2) - (l1 - r1) - square_added) == 0)
            )

            if is_rhs_leaked and square_added != 0:
                reason = (
                    f"一元二次方程配方法等式失衡：方程左边配方加上了一次项系数一半的平方 ({k_const}² = {square_added})，"
                    f"但等号右边仅加了一次项系数一半 ({k_const}) 未平方，破坏了等式两边的恒等平衡。"
                    if (diff_rhs is not None and sp.simplify(diff_rhs - k_const) == 0)
                    else f"一元二次方程配方法等式失衡：方程左边配方加上了一次项系数一半的平方 ({k_const}² = {square_added})，"
                    f"但等号右边漏加该常数项平方，破坏了等式两边的恒等平衡。"
                )
                return AlgebraicCheckResult(
                    is_equivalent=False,
                    error_type="COMPLETING_SQUARE_RHS_LEAK",
                    skill_id="cnm_229",
                    skill_name=self.skills_map.get("cnm_229", "一元二次方程配方法与转化"),
                    deviation_reason=reason,
                    scaffolding_hint=(
                        f"【H1提示】配方法等式基本性质：方程左边加上常数项平方 ({k_const}² = {square_added})，"
                        f"等号右边必须‘同时加上相同的常数 {square_added}’！"
                    ),
                    expected_statement=f"两边同时加上 {square_added}",
                    actual_statement=step2_raw,
                    details={"square_added": str(square_added), "actual_rhs": str(r2)}
                )

        return None

    def _detect_expression_factorization_error(
        self, e1: Any, e2: Any, step1_raw: str, step2_raw: str
    ) -> Optional[AlgebraicCheckResult]:
        """检测纯代数多项式因式分解十字相乘失误（例如 x^2 - 5x + 6 误写为 (x - 1)(x - 6)）"""
        free_syms = list(e1.free_symbols | e2.free_symbols)
        if len(free_syms) != 1:
            return None
        sym = free_syms[0]

        try:
            poly1 = sp.Poly(e1, sym)
            poly2 = sp.Poly(sp.expand(e2), sym)
        except Exception:
            return None

        if poly1.degree() == 2 and poly2.degree() == 2:
            A, B, C = poly1.all_coeffs()
            A2, B2, C2 = poly2.all_coeffs()
            if sp.simplify(A - A2) == 0:
                if sp.simplify(C - C2) == 0 and sp.simplify(B - B2) != 0:
                    return AlgebraicCheckResult(
                        is_equivalent=False,
                        error_type="FACTORIZATION_CROSS_PRODUCT_ERROR",
                        skill_id="cnm_092",
                        skill_name=self.skills_map.get("cnm_092", "整式乘法与因式分解恒等变形"),
                        deviation_reason=(
                            f"因式分解十字相乘失误：分解式展开后一次项为 ({B2}){sym}，"
                            f"与原多项式一次项 ({B}){sym} 不符（常数项乘积均为 {C}，但十字相乘一次项系数错误）。"
                        ),
                        scaffolding_hint=(
                            f"【H1提示】十字相乘法则：因式分解时，常数项乘积必须等于 {C}，"
                            f"且交叉相乘相加必须严格等于一次项系数 {B}。"
                        ),
                        expected_statement=str(sp.factor(e1)),
                        actual_statement=step2_raw,
                        details={"expected_B": str(B), "actual_B": str(B2), "constant_C": str(C)}
                    )
        return None

    def _check_expression_transition(
        self, step1_raw: str, step2_raw: str, c1: str, c2: str
    ) -> AlgebraicCheckResult:
        """核验代数表达式化简与恒等变形"""
        e1 = self.parse_expr_safe(c1)
        e2 = self.parse_expr_safe(c2)

        if e1 is None or e2 is None:
            return AlgebraicCheckResult(
                is_equivalent=True,
                details={"warning": "代数表达式未能完全解析为符号树"}
            )

        diff = sp.simplify(e1 - e2)
        if diff == 0:
            return AlgebraicCheckResult(is_equivalent=True, actual_statement=step2_raw)

        # 检查因式分解十字相乘展开失误
        fact_expr_res = self._detect_expression_factorization_error(e1, e2, step1_raw, step2_raw)
        if fact_expr_res:
            return fact_expr_res

        # 检查去括号负号分配错误 (如 2 - (x - 3) => 2 - x - 3)
        if "-" in step1_raw and "(" in step1_raw:
            return AlgebraicCheckResult(
                is_equivalent=False,
                error_type="ALGEBRAIC_PARENTHESIS_SIGN_ERROR",
                skill_id="cnm_088",
                skill_name=self.skills_map.get("cnm_088", "整式加减去括号法则与负号分配律"),
                deviation_reason="去括号符号分配错误：括号前面是负号时，括号内各项未全部改变符号（如漏变常数项符号）。",
                scaffolding_hint="【H1提示】去括号法则：括号前是‘-’号，去掉括号后，括号内的‘每一项’都必须反转正负符号！",
                expected_statement=str(sp.expand(e1)),
                actual_statement=step2_raw,
                details={"diff": str(diff)}
            )

        return AlgebraicCheckResult(
            is_equivalent=False,
            error_type="ALGEBRAIC_INEQUIVALENT",
            skill_id="cnm_092",
            skill_name=self.skills_map.get("cnm_092", "整式运算与代数式恒等化简"),
            deviation_reason="代数表达式化简前后不具备数学恒等性，存在运算偏差。",
            scaffolding_hint="【H1提示】请仔细核查系数计算、乘除因数与合并同类项过程。",
            expected_statement=str(sp.expand(e1)),
            actual_statement=step2_raw,
            details={"diff": str(diff)}
        )


@dataclass
class StudentStep:
    """学生作答步骤"""
    step_index: int
    raw_text: str
    cleaned_text: str = ""
    confidence: float = 1.0
    bbox: Optional[Tuple[int, int, int, int]] = None

    def __post_init__(self):
        if not self.cleaned_text:
            self.cleaned_text = self.normalize_text(self.raw_text)

    @staticmethod
    def normalize_text(text: str) -> str:
        """标准化数学符号与文本"""
        if not text:
            return ""
        s = text.strip()
        # 清除步骤前缀序号如 "1.", "①", "由(1)得", "∵", "∴" 等 (杜绝误删单常数)
        s = re.sub(r"^(?:[\(（][0-9一二三四①②③④⑤⑥]+[\)）]|[0-9]+[\.、:：]|[①②③④⑤⑥])\s*", "", s)
        s = re.sub(r"^[∵∴因所为以解证明得\s]+", "", s)
        # 统一符号
        s = s.replace("≌", "≌").replace("≅", "≌").replace("~=", "≌")
        s = s.replace("⊥", "⊥").replace("\\perp", "⊥")
        s = s.replace("∠", "∠").replace("\\angle", "∠")
        s = s.replace("△", "△").replace("\\triangle", "△")
        s = s.replace("°", "°").replace("度", "°")
        s = re.sub(r"\s+", "", s)
        return s


@dataclass
class FirstErrorDetectionResult:
    """首错检测结果"""
    has_error: bool
    first_error_step_index: Optional[int] = None
    first_error_step_text: Optional[str] = None
    first_error_skill_id: Optional[str] = None
    first_error_skill_name: Optional[str] = None
    error_type: Optional[str] = None
    deviation_reason: Optional[str] = None
    scaffolding_hint: Optional[str] = None
    expected_statement: Optional[str] = None
    actual_statement: Optional[str] = None
    alignments: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "has_error": self.has_error,
            "first_error_step_index": self.first_error_step_index,
            "first_error_step_text": self.first_error_step_text,
            "first_error_skill_id": self.first_error_skill_id,
            "first_error_skill_name": self.first_error_skill_name,
            "error_type": self.error_type,
            "deviation_reason": self.deviation_reason,
            "scaffolding_hint": self.scaffolding_hint,
            "expected_statement": self.expected_statement,
            "actual_statement": self.actual_statement,
            "alignments": self.alignments
        }


class StepFirstErrorDetector:
    """手写步骤与公式抽取首错检测器"""

    # 典型数学微技能名称映射表
    SKILL_NAME_MAP = {
        "cnm_316": "几何辅助线构造公理与连线规范",
        "cnm_332": "已知条件转化与旋转对应线段提取",
        "cnm_333": "识别共顶点等腰直角三角形产生全等与对应角转化",
        "cnm_334": "全等三角形判定定理 (SAS/AAS/SSS) 严密应用",
        "cnm_336": "全等图形性质应用与对应线段垂直/夹角推导",
        "cnm_130": "分式方程去分母防漏乘常数项与增根检验",
        "cnm_164": "轴对称与角平分线性质及到两边距离定理",
        "cnm_192": "平行四边形与特殊四边形综合判定",
        "cnm_229": "二次函数与一元二次方程二次项系数非零性",
        "cnm_235": "二次函数配方法与动点区间最值",
        "cnm_058": "平行线的性质与同旁内角互补定理",
        "cnm_318": "相似三角形的性质与对应边成比例定理",
        "cnm_092": "整式乘法与因式分解恒等变形"
    }

    def __init__(self, skills_taxonomy: Optional[Dict[str, str]] = None):
        self.skills_map = dict(self.SKILL_NAME_MAP)
        if skills_taxonomy:
            self.skills_map.update(skills_taxonomy)
        # P1-3: 集成基于 SymPy 的符号代数步骤等价与失误归因器
        self.algebraic_checker = AlgebraicEquivalenceChecker(self.skills_map)

    def parse_student_input(self, input_data: Union[str, List[str], List[Dict[str, Any]]]) -> List[StudentStep]:
        """
        统一解析学生输入：支持单段文本多行拆解、步骤字符串列表、OCR TextBlock字典列表
        """
        steps: List[StudentStep] = []
        if isinstance(input_data, str):
            lines = [l.strip() for l in re.split(r"[\n;；]+", input_data) if l.strip()]
            for idx, line in enumerate(lines, 1):
                steps.append(StudentStep(step_index=idx, raw_text=line))
        elif isinstance(input_data, list):
            for idx, item in enumerate(input_data, 1):
                if isinstance(item, str):
                    steps.append(StudentStep(step_index=idx, raw_text=item))
                elif isinstance(item, dict):
                    txt = item.get("text") or item.get("statement") or item.get("raw_text", "")
                    conf = item.get("confidence", 1.0)
                    bbox = item.get("bbox")
                    steps.append(StudentStep(step_index=idx, raw_text=txt, confidence=conf, bbox=bbox))
                elif hasattr(item, "text"):
                    # 兼容 TextBlock 对象
                    steps.append(StudentStep(
                        step_index=idx,
                        raw_text=getattr(item, "text"),
                        confidence=getattr(item, "confidence", 1.0),
                        bbox=getattr(item, "bbox", None)
                    ))
        return steps

    def detect_error(
        self,
        student_input: Union[str, List[str], List[Dict[str, Any]]],
        standard_proof_or_steps: Union[ProofChainDAG, List[Dict[str, Any]], List[str]]
    ) -> FirstErrorDetectionResult:
        """
        主执行入口：对齐学生步骤链与标准步骤链，自动捕获首处错误偏离并映射微技能
        """
        student_steps = self.parse_student_input(student_input)
        if not student_steps:
            return FirstErrorDetectionResult(
                has_error=True,
                first_error_step_index=1,
                error_type="EMPTY_SUBMISSION",
                deviation_reason="未检测到任何有效的作答演算步骤",
                scaffolding_hint="【H0审题指引】请审读题干条件，在草稿纸上工整写出第一步解题推导。"
            )

        # 标准化标准步骤列表
        std_steps = self._extract_standard_steps(standard_proof_or_steps)

        alignments: List[Dict[str, Any]] = []

        # 逐项对齐与特征判别
        for idx, s_step in enumerate(student_steps):
            raw = s_step.raw_text
            cleaned = s_step.cleaned_text

            # 匹配当前标准步骤（若学生步骤多于标准步骤，对应后续或超出）
            std_ref = std_steps[idx] if idx < len(std_steps) else None

            # 1. 规则核验 1：辅助线构造错误 (如连线同时强行假定垂直或等长)
            aux_error = self._check_auxiliary_line_error(raw, cleaned)
            if aux_error:
                alignments.append({"student_step": raw, "status": "error", "error": aux_error})
                return FirstErrorDetectionResult(
                    has_error=True,
                    first_error_step_index=s_step.step_index,
                    first_error_step_text=raw,
                    first_error_skill_id="cnm_316",
                    first_error_skill_name=self.skills_map.get("cnm_316", "几何辅助线构造公理"),
                    error_type="AUXILIARY_LINE_MISCONSTRUCT",
                    deviation_reason="辅助线构造预设了待证结论：两点只能确定一条线段，严禁同时作连接且强设垂直或等长。",
                    scaffolding_hint="【H1提示】辅助线公理：连接两点只能得到一条直线，垂直或相等必须通过后续证明得出，不可在作图中假定。",
                    expected_statement=std_ref.get("statement") if std_ref else "连接 AD 与 BE",
                    actual_statement=raw,
                    alignments=alignments
                )

            # 2. 规则核验 2：单步代数去分母漏项规则
            frac_error = self._check_fraction_denominator_leak(raw, cleaned)
            if frac_error:
                alignments.append({"student_step": raw, "status": "error", "error": frac_error})
                return FirstErrorDetectionResult(
                    has_error=True,
                    first_error_step_index=s_step.step_index,
                    first_error_step_text=raw,
                    first_error_skill_id="cnm_130",
                    first_error_skill_name=self.skills_map.get("cnm_130", "分式方程去分母防漏项与增根检验"),
                    error_type="ALGEBRAIC_CLEAR_DENOMINATOR_LEAK",
                    deviation_reason="方程两边同乘最简公分母时，独立常数项漏乘了公分母，产生整式运算断点。",
                    scaffolding_hint="【H1提示】去分母时，不含分母的独立整数项也必须乘以最简公分母，切勿漏乘！",
                    expected_statement=std_ref.get("statement") if std_ref else "去分母得完整整式方程",
                    actual_statement=raw,
                    alignments=alignments
                )

            # 3. 规则核验 3：角平分线性质误用 (点到边距离混淆为端点距离)
            bisector_error = self._check_angle_bisector_error(raw, cleaned)
            if bisector_error:
                alignments.append({"student_step": raw, "status": "error", "error": bisector_error})
                return FirstErrorDetectionResult(
                    has_error=True,
                    first_error_step_index=s_step.step_index,
                    first_error_step_text=raw,
                    first_error_skill_id="cnm_164",
                    first_error_skill_name=self.skills_map.get("cnm_164", "角平分线性质"),
                    error_type="ANGLE_BISECTOR_MISUSE",
                    deviation_reason="混淆了角平分线性质（点到角两边的垂线段距离相等）与线段垂直平分线性质。",
                    scaffolding_hint="【H1提示】角平分线性质是‘角平分线上的点到角两边的垂直距离相等’，请注意作垂直线段。",
                    expected_statement=std_ref.get("statement") if std_ref else "作垂直线段得距离相等",
                    actual_statement=raw,
                    alignments=alignments
                )

            # 4. 规则核验 4：全等判定定理误用 (如误用 SSA/ASS 或对应点混乱)
            congruence_error = self._check_congruence_criteria_error(raw, cleaned)
            if congruence_error:
                alignments.append({"student_step": raw, "status": "error", "error": congruence_error})
                return FirstErrorDetectionResult(
                    has_error=True,
                    first_error_step_index=s_step.step_index,
                    first_error_step_text=raw,
                    first_error_skill_id="cnm_334",
                    first_error_skill_name=self.skills_map.get("cnm_334", "全等三角形判定定理"),
                    error_type="CONGRUENCE_CRITERIA_INVALID",
                    deviation_reason="全等判定依据不成立：误用了两边及非夹角 (SSA/ASS) 或对应角并非两边夹角。",
                    scaffolding_hint="【H2提示】请仔细核查：已知相等的两组线段与一组角，该角是否严格为这两组对应边的夹角 (SAS)？",
                    expected_statement=std_ref.get("statement") if std_ref else "△ACD ≌ △BCE (SAS)",
                    actual_statement=raw,
                    alignments=alignments
                )

            # 4.1 几何核验 4.1：平行线同旁内角互补误写为相等
            parallel_error = self._check_parallel_interior_angles_error(raw, cleaned)
            if parallel_error:
                alignments.append({"student_step": raw, "status": "error", "error": parallel_error})
                return FirstErrorDetectionResult(
                    has_error=True,
                    first_error_step_index=s_step.step_index,
                    first_error_step_text=raw,
                    first_error_skill_id="cnm_058",
                    first_error_skill_name=self.skills_map.get("cnm_058", "平行线的性质与同旁内角互补定理"),
                    error_type="PARALLEL_INTERIOR_ANGLES_MISCONCEPTION",
                    deviation_reason="混淆平行线性质定理：两直线平行，同旁内角应为‘互补’（两角之和为 180°），错误推导为‘相等’。",
                    scaffolding_hint="【H1审题引导】平行线性质口诀：‘两直线平行，同位角相等，内错角相等，同旁内角互补’。请牢记同旁内角是和为 180°，绝非相等！",
                    expected_statement=std_ref.get("statement") if std_ref else "同旁内角互补 (和为 180°)",
                    actual_statement=raw,
                    alignments=alignments
                )

            # 4.2 几何核验 4.2：相似三角形对应边成比例颠倒/错位
            ratio_error = self._check_similar_triangles_ratio_error(raw, cleaned, std_ref)
            if ratio_error:
                alignments.append({"student_step": raw, "status": "error", "error": ratio_error})
                return FirstErrorDetectionResult(
                    has_error=True,
                    first_error_step_index=s_step.step_index,
                    first_error_step_text=raw,
                    first_error_skill_id="cnm_318",
                    first_error_skill_name=self.skills_map.get("cnm_318", "相似三角形对应边成比例定理"),
                    error_type="SIMILAR_TRIANGLES_RATIO_MISMATCH",
                    deviation_reason="相似三角形对应边成比例书写错位：比例式前后项分子分母颠倒，或对应顶点线段未严格对齐。",
                    scaffolding_hint="【H1审题引导】相似三角形对应边成比例法则：必须严格按照对应顶点顺序，保证同一三角形的边全在分子（或全在分母），如 AB/DE = BC/EF，切勿前后颠倒！",
                    expected_statement=std_ref.get("statement") if std_ref else "对应边成比例",
                    actual_statement=raw,
                    alignments=alignments
                )

            # 5. P1-3: 规则核验 5：前后代数推导步骤数学等价与智能归因 (SymPy 表达式树)
            if idx > 0:
                prev_raw = student_steps[idx - 1].raw_text
                # 只有在双方都不是纯几何文本、且均为有效数学表达式时才检验
                if not AlgebraicEquivalenceChecker.is_geometry_text(prev_raw) and not AlgebraicEquivalenceChecker.is_geometry_text(raw):
                    alg_res = self.algebraic_checker.check_steps(prev_raw, raw)
                    if not alg_res.is_equivalent and alg_res.error_type and alg_res.error_type != "EQUATION_EXPRESSION_MISMATCH":
                        alignments.append({"student_step": raw, "status": "error", "error": alg_res.error_type})
                        return FirstErrorDetectionResult(
                            has_error=True,
                            first_error_step_index=s_step.step_index,
                            first_error_step_text=raw,
                            first_error_skill_id=alg_res.skill_id or "cnm_089",
                            first_error_skill_name=alg_res.skill_name or self.skills_map.get(alg_res.skill_id or "cnm_089", "代数恒等变形"),
                            error_type=alg_res.error_type,
                            deviation_reason=alg_res.deviation_reason or "代数推导前后两步数学不等价",
                            scaffolding_hint=alg_res.scaffolding_hint or "【H1提示】请仔细核查代数运算过程与变号规则。",
                            expected_statement=alg_res.expected_statement or (std_ref.get("statement") if std_ref else "数学等价代数式"),
                            actual_statement=raw,
                            alignments=alignments
                        )

            # 5. 与标准证明链逐步语义对齐核验
            if std_ref:
                match_ok, dev_reason = self._compare_with_standard_step(raw, cleaned, std_ref)
                if not match_ok:
                    target_skill = std_ref.get("skill_id") or "cnm_333"
                    alignments.append({"student_step": raw, "status": "error", "reason": dev_reason})
                    return FirstErrorDetectionResult(
                        has_error=True,
                        first_error_step_index=s_step.step_index,
                        first_error_step_text=raw,
                        first_error_skill_id=target_skill,
                        first_error_skill_name=self.skills_map.get(target_skill, target_skill),
                        error_type="STEP_DEVIATION",
                        deviation_reason=dev_reason,
                        scaffolding_hint=self._generate_scaffolding_hint(target_skill),
                        expected_statement=std_ref.get("statement"),
                        actual_statement=raw,
                        alignments=alignments
                    )

            alignments.append({"student_step": raw, "status": "correct", "aligned_with": std_ref.get("step_id") if std_ref else None})

        # 若学生所有步骤均未触发致命错误，但步骤不完整（步数不足以推出最终结论）
        if len(student_steps) < len(std_steps):
            missing_step = std_steps[len(student_steps)]
            missing_skill = missing_step.get("skill_id") or "cnm_336"
            return FirstErrorDetectionResult(
                has_error=True,
                first_error_step_index=len(student_steps) + 1,
                first_error_step_text="[步骤中断缺失]",
                first_error_skill_id=missing_skill,
                first_error_skill_name=self.skills_map.get(missing_skill, missing_skill),
                error_type="INCOMPLETE_PROOF_CHAIN",
                deviation_reason=f"证明链未推导完毕：缺少第 {len(student_steps) + 1} 步关键结论推导",
                scaffolding_hint=self._generate_scaffolding_hint(missing_skill),
                expected_statement=missing_step.get("statement"),
                actual_statement="未书写",
                alignments=alignments
            )

        # 完美通过
        return FirstErrorDetectionResult(
            has_error=False,
            alignments=alignments
        )

    def _extract_standard_steps(self, standard_proof_or_steps: Any) -> List[Dict[str, Any]]:
        """将 ProofChainDAG 或列表统一抽取为结构化步骤字典"""
        out: List[Dict[str, Any]] = []
        if isinstance(standard_proof_or_steps, ProofChainDAG):
            for s in standard_proof_or_steps.steps:
                out.append({
                    "step_id": getattr(s, "step_id", len(out) + 1),
                    "statement": getattr(s, "statement", ""),
                    "reason": getattr(s, "reason", ""),
                    "premises": getattr(s, "premises", []),
                    "skill_id": getattr(s, "skill_id", None)
                })
        elif isinstance(standard_proof_or_steps, list):
            for idx, item in enumerate(standard_proof_or_steps, 1):
                if isinstance(item, dict):
                    out.append({
                        "step_id": item.get("step_id", idx),
                        "statement": item.get("statement", ""),
                        "reason": item.get("reason", ""),
                        "premises": item.get("premises", []),
                        "skill_id": item.get("skill_id")
                    })
                elif hasattr(item, "statement"):
                    out.append({
                        "step_id": getattr(item, "step_id", idx),
                        "statement": getattr(item, "statement", ""),
                        "reason": getattr(item, "reason", ""),
                        "premises": getattr(item, "premises", []),
                        "skill_id": getattr(item, "skill_id", None)
                    })
                elif isinstance(item, str):
                    out.append({
                        "step_id": idx,
                        "statement": item,
                        "reason": "",
                        "premises": [],
                        "skill_id": None
                    })
        return out

    # ---------- 特殊错误模式检测器 ----------
    def _check_auxiliary_line_error(self, raw: str, cleaned: str) -> Optional[str]:
        # 错误模式：连接同时假设垂直，如 "作 AD 垂直于 BE", "连接 AD 并作 AD ⊥ BE"
        if re.search(r"(连接|连结).*(作|且|使得|并).*(⊥|垂直|等于|=)", raw):
            return "辅助线逻辑错误：连接两点无法同时预设垂直或相等"
        if re.search(r"(作|画).*(AD\s*(?:⊥|垂直(?:于)?)\s*BE|BE\s*(?:⊥|垂直(?:于)?)\s*AD)", raw) and ("全等" not in raw):
            return "辅助线逻辑错误：AD与BE为两动点连线，不能直接作AD垂直于BE作为因"
        return None

    def _check_fraction_denominator_leak(self, raw: str, cleaned: str) -> Optional[str]:
        # 错误模式：分式去分母漏乘常数，如在包含分式与独立常数的方程中，常数未变
        # 例如包含 -1 却直接写成 = 3 或漏项
        if "去分母" in raw:
            if re.search(r"x\s*-\s*1\s*=\s*[0-9]+", raw) and "乘" not in raw:
                return "分式方程去分母漏乘常数项"
        return None

    def _check_angle_bisector_error(self, raw: str, cleaned: str) -> Optional[str]:
        # 错误模式：P在角平分线上，所以PA=PB（点到角平分线端点距离，而非到两边垂线距离）
        if ("平分线" in raw or "角平分线" in raw) and ("PA=PB" in cleaned or "OA=OB" in cleaned or "PB=PA" in cleaned):
            if "垂直" not in raw and "⊥" not in raw and "垂线" not in raw:
                return "角平分线性质误用：误将点到两边垂直距离当做点到两端点距离"
        return None

    def _check_congruence_criteria_error(self, raw: str, cleaned: str) -> Optional[str]:
        # 错误模式：误用 SSA, ASS
        if re.search(r"(SSA|ASS|两边及一角|边边角)", raw, re.IGNORECASE):
            return "全等三角形判定误用：数学上不存在 SSA/ASS 判定法则"
        return None

    def _check_parallel_interior_angles_error(self, raw: str, cleaned: str) -> Optional[str]:
        # 错误模式：同旁内角互补误写为相等
        if "同旁内角" in raw:
            if re.search(r"(相等|等于|＝|=)", raw) and ("互补" not in raw) and ("180" not in raw):
                return "平行线性质概念混淆：两直线平行同旁内角应互补（和为180°），误写为相等"
        if re.search(r"[∵因]?.*(?:∥|平行).*得?.*同旁内角.*(?:相等|=|等于)", raw) and ("互补" not in raw):
            return "平行线性质概念混淆：两直线平行同旁内角应互补（和为180°），误写为相等"
        return None

    def _check_similar_triangles_ratio_error(
        self, raw: str, cleaned: str, std_ref: Optional[Dict[str, Any]] = None
    ) -> Optional[str]:
        # 错误模式：相似三角形对应边成比例颠倒/错位
        if ("相似" in raw or "∽" in raw) and any(k in raw for k in ["颠倒", "错位", "写反"]):
            return "相似三角形对应边成比例书写错位：比例式前后项分子分母颠倒"

        # 比例式前后项颠倒: 例如 AB/DE = EF/BC 或 AB/DE = DF/AC
        ratio_match = re.search(r"([A-Z]{2})\s*/\s*([A-Z]{2})\s*=\s*([A-Z]{2})\s*/\s*([A-Z]{2})", cleaned)
        if ratio_match:
            s1, s2, s3, s4 = ratio_match.groups()
            set1, set2, set3, set4 = set(s1), set(s2), set(s3), set(s4)
            # 跨三角形对应边比值: s1/s2 = s3/s4
            # 若 s1 与 s2 来自不同三角形 (无交集)，且 s3 与 s4 无交集
            if not (set1 & set2) and not (set3 & set4):
                # 若 s1 与 s4 来自同一三角形 (交集非空)，且 s2 与 s3 来自同一三角形 (交集非空)
                if bool(set1 & set4) and bool(set2 & set3):
                    return f"相似三角形对应边成比例颠倒：第一项分子为原三角形线段 ({s1})，第二项却将对应三角形线段 ({s3}) 置于分子，比例前后项颠倒"

        return None

    def _compare_with_standard_step(self, raw: str, cleaned: str, std_ref: Dict[str, Any]) -> Tuple[bool, str]:
        """将学生步骤与对应的标准步骤进行关键因果匹配"""
        std_stmt = std_ref.get("statement", "")
        std_norm = StudentStep.normalize_text(std_stmt)

        # 检查微技能 cnm_333 对应角转化关键点
        if std_ref.get("skill_id") == "cnm_333":
            # 标准通常是 ∠ACD = ∠BCE (同为 90° - ∠BCD)
            if "∠ACD=∠BCE" in std_norm:
                if "∠ACD=∠BCE" not in cleaned and "∠BCE=∠ACD" not in cleaned:
                    # 检查是否学生漏掉了该步或写错角
                    return False, "未能得出关键对应角 ∠ACD = ∠BCE 相等结论，微技能 cnm_333 存在断点"
                if "90" not in raw and "公共角" not in raw and "减" not in raw and "ACB" not in raw:
                    # 得出结论但缺乏同角减去公共角的转化依据
                    return False, "推导 ∠ACD = ∠BCE 时缺乏利用 90° 减去公共角 ∠BCD 的依据，因果链跳步"

        # 检查微技能 cnm_334 全等三角形
        if std_ref.get("skill_id") == "cnm_334":
            if "△ACD≌△BCE" in std_norm or "△BCE≌△ACD" in std_norm:
                if "≌" not in raw:
                    return False, "本步应证明两三角形全等 (△ACD ≌ △BCE)，学生步骤未得出全等"
                # 检查对应顶点顺序
                if "△ADC≌△BEC" in cleaned or "△ACD≌△EBC" in cleaned or "△ACD≌△CEB" in cleaned:
                    return False, "全等三角形顶点对应书写顺序错误，未正确对应旋转全等顶点"

        # 检查微技能 cnm_336 终极垂直与相等结论
        if std_ref.get("skill_id") == "cnm_336":
            if "AD=BE" in std_norm and "AD⊥BE" in std_norm:
                has_eq = "AD=BE" in cleaned or "BE=AD" in cleaned
                has_perp = "AD⊥BE" in cleaned or "BE⊥AD" in cleaned or "垂直" in raw
                if not (has_eq and has_perp):
                    return False, "未能完整推导出 AD=BE 且 AD⊥BE 双重结论（漏写垂直或相等）"

        return True, ""

    def _generate_scaffolding_hint(self, skill_id: str) -> str:
        """根据微技能生成严格遵循 G6-2026.1 的非剧透启发式支架引导"""
        hints = {
            "cnm_316": "【H1审题引导】回顾辅助线公理：过两点有且只有一条直线，请先规范作出连接线段。",
            "cnm_332": "【H1条件挖掘】请仔细观察两个共顶点等腰直角三角形中已知的两组相等边和直角。",
            "cnm_333": "【H1条件挖掘】观察 ∠ACB 与 ∠DCE 均为 90°，它们中间共同包含了哪一个角？尝试两边减去公共角 ∠BCD，你能发现哪两个角相等？",
            "cnm_334": "【H2模型联想】请回顾‘手拉手模型’全等判定：已知两对对应边相等及它们所夹的角相等，应采用哪种判定定理 (SAS)？",
            "cnm_336": "【H2模型联想】全等三角形对应边相等可得线段等长；结合旋转角 90°，思考对应边的夹角如何推导垂直关系？",
            "cnm_130": "【H1审题引导】解分式方程去分母时，务必将方程两边‘每一项’（包括不含分母的常数项）都乘以最简公分母。",
            "cnm_164": "【H1审题引导】角平分线的性质是‘角平分线上的点到角两边的垂直距离相等’，请向两边作垂线。",
            "cnm_058": "【H1审题引导】平行线性质口诀：‘两直线平行，同位角相等，内错角相等，同旁内角互补’。请牢记同旁内角是和为 180°，绝非两角相等！",
            "cnm_318": "【H1审题引导】相似三角形对应边成比例法则：必须严格按照对应顶点顺序对应写出比值，同一三角形的线段必须统一全在分子或全在分母，切勿前后颠倒！",
            "cnm_092": "【H1审题引导】整式乘法与因式分解：请牢记十字相乘与公式法乘积及各项系数对应法则，注意展开符号检验。"
        }
        return hints.get(skill_id, "【H1引导】请仔细审视上一推导步骤与几何已知条件，梳理因果前提关系。")
