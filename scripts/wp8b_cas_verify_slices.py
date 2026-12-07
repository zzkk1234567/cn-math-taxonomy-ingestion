# -*- coding: utf-8 -*-
"""
wp8b_cas_verify_slices.py
真正的 SymPy CAS 独立符号求解验算器（严禁偷看 solution / answer_raw）。

核心纪律：
1. 仅读取 prompt（先剥离题干末尾可能残留的解析版填空答案）与 options；
2. 通过受控 SymPy 表达式解析器将中文/LaTeX 代数式与方程转为符号对象；
3. 独立求解 4 类高频初中代数/方程/计算题：
   - conditional_eval：条件代数式求值 / 整体代入（solve + groebner 约化）
   - quadratic_discriminant：一元二次方程实根判别式求参（自动施加二次项系数 A ≠ 0 约束）
   - equation_or_arithmetic：直接方程求解 / 纯算式 / 绝对值 / 相反数 / 倒数 / 科学记数法
   - choice_option_match：选择题将独立求得符号值与 A/B/C/D 选项逐一做 simplify(got - opt) == 0 唯一匹配
4. 仅当独立算出唯一确定答案且与 answer_final 严格数学等价时，生成声明式核验补丁
   data/slice_verify/wp_verify_01_cas.json（method="cas_verified", result="agree"）；
   若独立算出唯一结果却与库内 answer_final 矛盾，如实记入 reports/slice_quality/wp8b_cas_mismatches.json。
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import migrate_slices_v3 as mig

ROOT = mig.ROOT
OUT_REL = "data/slice_verify/wp_verify_01_cas.json"
OUT_PATH = os.path.join(ROOT, *OUT_REL.split("/"))
MISMATCH_PATH = os.path.join(ROOT, "reports", "slice_quality", "wp8b_cas_mismatches.json")
REPORT_PATH = os.path.join(ROOT, "reports", "slice_quality", "wp8b_cas_verify_report.md")

TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)

# 防泄漏：剥离解析版填空题干末尾可能外露的答案（如 "＝ 5 ．" / "的值为 3 ．"）
TRAILING_BLANK_ANS_RE = re.compile(
    r"(的值为|的值是|为|是|＝|=)\s*[+-]?(?:\d+(?:\.\d+)?|\d+/\d+)\s*[．.。]\s*$"
)
IMG_MD = re.compile(r"!\[[^\]]*\]\([^)]*\)")
PREFIX_META_RE = re.compile(r"^\s*\d+\s*[．.、]\s*(?:[（(][^）)]{1,24}[）)])?\s*")


def strip_leaked_blank(prompt: str) -> str:
    """移除配图标记、题号前缀以及题干末尾可能残留的填空数字，确保求解器零作弊。"""
    s = IMG_MD.sub(" ", prompt or "")
    s = PREFIX_META_RE.sub("", s).strip()
    s = TRAILING_BLANK_ANS_RE.sub(r"\1 ____．", s)
    return s


def _replace_latex_frac(s: str) -> str:
    # 迭代替换嵌套或单层 \frac{a}{b} -> ((a)/(b))
    pat = re.compile(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}")
    for _ in range(5):
        ns = pat.sub(r"((\1)/(\2))", s)
        if ns == s:
            break
        s = ns
    return s


def _replace_latex_sqrt(s: str) -> str:
    s = re.sub(r"\\sqrt\s*\[3\]\s*\{([^{}]+)\}", r"cbrt(\1)", s)
    pat = re.compile(r"\\sqrt\s*\{([^{}]+)\}")
    for _ in range(5):
        ns = pat.sub(r"sqrt(\1)", s)
        if ns == s:
            break
        s = ns
    s = re.sub(r"√\s*(\d+)", r"sqrt(\1)", s)
    return s


def normalize_math_expr(raw: str) -> str:
    """将中文/LaTeX 数学表达式规范化为 SymPy 可解析字符串。"""
    s = (raw or "").strip()
    s = s.replace("$", "")
    s = s.replace("\\left", "").replace("\\right", "")
    s = s.replace("\\times", "*").replace("\\cdot", "*").replace("\\div", "/")
    s = _replace_latex_frac(s)
    s = _replace_latex_sqrt(s)
    # 绝对值 |expr| -> Abs(expr)
    s = re.sub(r"\|([^|]+)\|", r"Abs(\1)", s)
    # 上标 ^{...} -> **(...)
    s = re.sub(r"\^\s*\{([^{}]+)\}", r"**(\1)", s)
    s = re.sub(r"\^\s*([+-]?\d+)", r"**(\1)", s)
    # 去掉无害下标如 x_{1} -> x1
    s = re.sub(r"([a-zA-Z])_\{([a-zA-Z0-9]+)\}", r"\1\2", s)
    # 全角符号替换
    trans = str.maketrans(
        {
            "﹣": "-",
            "−": "-",
            "－": "-",
            "＋": "+",
            "×": "*",
            "•": "*",
            "·": "*",
            "÷": "/",
            "＝": "=",
            "（": "(",
            "）": ")",
            "【": "(",
            "】": ")",
            "　": " ",
        }
    )
    s = s.translate(trans)
    # 把连续两个字母变量拆成显式乘法（如 4ab -> 4*a*b, m**2n -> m**2*n, 2mn -> 2*m*n），避开已知函数名
    protected = ("sqrt", "cbrt", "Abs", "sin", "cos", "tan", "pi")
    for idx, fn in enumerate(protected):
        s = s.replace(fn, f"__FN{idx}__")
    # 如 )x -> )*x, 2a -> 2*a, ab -> a*b
    s = re.sub(r"(\)|\d)\s*([a-zA-Z])", r"\1*\2", s)
    s = re.sub(r"([a-zA-Z])\s*\(", r"\1*(", s)
    s = re.sub(r"\)\s*\(", r")*(", s)
    # 单字母变量连写拆开（例如 ab -> a*b, xy -> x*y）
    def split_vars(m):
        w = m.group(0)
        if w.startswith("__FN"):
            return w
        return "*".join(list(w))

    s = re.sub(r"(?<!__FN)\b[a-zA-Z]{2,4}\b", split_vars, s)
    for idx, fn in enumerate(protected):
        s = s.replace(f"__FN{idx}__", fn)
    return s.strip()


def safe_parse_expr(raw: str) -> Optional[sp.Expr]:
    s = normalize_math_expr(raw)
    if not s or len(s) > 160 or re.search(r"[\u4e00-\u9fff;；，,。？?]", s):
        return None
    if "=" in s:
        return None
    local_dict = {
        "sqrt": sp.sqrt,
        "cbrt": lambda v: sp.real_root(v, 3),
        "Abs": sp.Abs,
        "pi": sp.pi,
    }
    # 单字母符号默认按实数符号解析
    for ch in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ":
        if ch not in local_dict:
            local_dict[ch] = sp.Symbol(ch, real=True)
    try:
        expr = parse_expr(s, local_dict=local_dict, transformations=TRANSFORMS, evaluate=True)
        return expr
    except Exception:
        return None


def safe_parse_eq(raw: str) -> Optional[sp.Expr]:
    """将 'lhs = rhs' 解析为多项式/代数表达式 lhs - rhs == 0。"""
    s = normalize_math_expr(raw)
    if s.count("=") != 1:
        return None
    lhs_s, rhs_s = s.split("=", 1)
    lhs = safe_parse_expr(lhs_s)
    rhs = safe_parse_expr(rhs_s)
    if lhs is None or rhs is None:
        return None
    return sp.simplify(lhs - rhs)


def solve_conditional_eval(clean_prompt: str) -> Optional[Tuple[sp.Expr, str]]:
    """
    求解器 1：条件代数式求值 / 整体代入
    例：已知 x^2 - 3x - 12 = 0，则代数式 -3x^2 + 9x + 5 的值是...
    """
    m = re.search(
        r"(?:已知|若)[，,\s]*([^，,。；;]{3,60}?[=＝][^，,。；;]{1,40}?)"
        r"(?:[，,\s]*(?:且\s*)?([^，,。；;]{3,60}?[=＝][^，,。；;]{1,40}?))?"
        r"(?:[，,\s]*(?:[（(][^）)]{1,16}[）)]))?"
        r"[，,\s]*(?:则|那么)\s*(?:代数式|式子)?\s*([^，,。；;？?\s]{2,80}?)\s*(?:的值|＝|=)",
        clean_prompt,
    )
    if not m:
        return None
    eq1_s, eq2_s, target_s = m.group(1), m.group(2), m.group(3)
    eq1 = safe_parse_eq(eq1_s)
    target = safe_parse_expr(target_s)
    if eq1 is None or target is None:
        return None

    eqs = [eq1]
    if eq2_s:
        eq2 = safe_parse_eq(eq2_s)
        if eq2 is None:
            return None
        eqs.append(eq2)

    all_syms = sorted(list(set().union(*(e.free_symbols for e in eqs)) | target.free_symbols), key=lambda x: x.name)
    if not all_syms or len(all_syms) > 4:
        return None

    # 方法 1A：Groebner 基多项式约化（极速、无需展开复杂根式）
    try:
        if all(e.is_polynomial(*all_syms) for e in eqs) and target.is_polynomial(*all_syms):
            G = sp.groebner(eqs, *all_syms, order="lex")
            _, rem = G.reduce(target)
            rem_s = sp.simplify(rem)
            if rem_s.is_number and rem_s.is_real:
                return rem_s, f"conditional_eval(groebner): {eq1_s} => {target_s} = {rem_s}"
    except Exception:
        pass

    # 方法 1B：符号求解消元（处理 a != b 等附加约束或分式方程）
    try:
        sols = sp.solve(eqs, all_syms[: len(eqs)], dict=True)
        if not sols:
            return None
        neq_m = re.search(r"([a-zA-Z])\s*[≠!=]\s*([a-zA-Z0-9]+)", clean_prompt)
        vals = []
        for sol in sols:
            if neq_m:
                v1 = sp.Symbol(neq_m.group(1), real=True)
                v2_expr = safe_parse_expr(neq_m.group(2))
                if v2_expr is not None:
                    diff = sp.simplify(v1.subs(sol) - v2_expr.subs(sol))
                    if diff == 0:
                        continue
            ev = sp.simplify(target.subs(sol))
            if ev.is_number and ev.is_real:
                vals.append(ev)
            else:
                return None
        if vals and all(sp.simplify(v - vals[0]) == 0 for v in vals[1:]):
            return vals[0], f"conditional_eval(solve): {eq1_s} => {target_s} = {vals[0]}"
    except Exception:
        pass
    return None


def solve_quadratic_discriminant(clean_prompt: str) -> Optional[Tuple[sp.Expr, str]]:
    """
    求解器 2：一元二次方程有两个相等实数根求参数值（自动施加二次项系数 A ≠ 0）
    """
    if "两个相等的实数根" not in clean_prompt:
        return None
    m = re.search(
        r"关于\s*([a-zA-Z])\s*的(?:一元二次)?方程\s*([^，,。；;]{4,80}?[=＝][^，,。；;]{1,30}?)\s*有两个相等的实数根"
        r"[^，,。；;]*[，,]\s*(?:则|那么)?\s*(?:实数)?\s*([a-zA-Z])\s*的值",
        clean_prompt,
    )
    if not m:
        return None
    var_name, eq_s, param_name = m.group(1), m.group(2), m.group(3)
    eq_expr = safe_parse_eq(eq_s)
    if eq_expr is None:
        return None

    x = sp.Symbol(var_name, real=True)
    p = sp.Symbol(param_name, real=True)
    try:
        poly = sp.Poly(sp.expand(eq_expr), x)
    except Exception:
        return None
    if poly.degree() != 2:
        return None

    A, B, C = poly.all_coeffs()
    disc = sp.simplify(B**2 - 4 * A * C)
    if p not in disc.free_symbols:
        return None
    try:
        sols = sp.solve(sp.Eq(disc, 0), p)
        valid = []
        for s in sols:
            if not (s.is_number and s.is_real):
                continue
            # 二次项系数 A 必须非零
            if sp.simplify(A.subs(p, s)) != 0:
                valid.append(sp.simplify(s))
        if len(valid) == 1:
            return valid[0], f"quadratic_discriminant(Δ=0,A≠0): {eq_s} => {param_name} = {valid[0]}"
    except Exception:
        pass
    return None


def solve_basic_number_property(clean_prompt: str) -> Optional[Tuple[sp.Expr, str]]:
    """
    求解器 3：实数基础运算（相反数 / 绝对值 / 倒数 / 算术平方根 / 立方根 / 纯算式求值）
    """
    # 相反数 / 绝对值 / 倒数
    m = re.search(
        r"^([^，,。；;]{1,30}?)\s*的\s*(相反数|绝对值|倒数|算术平方根|立方根)\s*(?:是|为)",
        clean_prompt,
    )
    if m:
        val = safe_parse_expr(m.group(1))
        prop = m.group(2)
        if val is not None and val.is_number and val.is_real:
            if prop == "相反数":
                r = sp.simplify(-val)
            elif prop == "绝对值":
                r = sp.simplify(sp.Abs(val))
            elif prop == "倒数" and val != 0:
                r = sp.simplify(sp.Integer(1) / val)
            elif prop == "算术平方根" and val >= 0:
                r = sp.simplify(sp.sqrt(val))
            elif prop == "立方根":
                r = sp.simplify(sp.real_root(val, 3))
            else:
                return None
            if r.is_number and r.is_real:
                return r, f"basic_property({prop}): {m.group(1)} => {r}"

    # 计算：expr = ...
    m2 = re.search(r"计算[：:]\s*([^，,。；;？?\n]{3,60}?)\s*(?:的值|＝|=|的结果)", clean_prompt)
    if m2:
        val = safe_parse_expr(m2.group(1))
        if val is not None and val.is_number and val.is_real:
            r = sp.simplify(val)
            return r, f"arithmetic_eval: {m2.group(1)} = {r}"

    # 简单一元一次方程：方程 ax+b=c 的解为/是
    m3 = re.search(r"方程\s*([^，,。；;]{3,50}?[=＝][^，,。；;]{1,30}?)\s*的解(?:是|为)", clean_prompt)
    if m3:
        eq = safe_parse_eq(m3.group(1))
        if eq is not None and len(eq.free_symbols) == 1:
            sym = next(iter(eq.free_symbols))
            sols = sp.solve(sp.Eq(eq, 0), sym)
            reals = [sp.simplify(s) for s in sols if s.is_number and s.is_real]
            if len(reals) == 1:
                return reals[0], f"single_equation_solve: {m3.group(1)} => {sym} = {reals[0]}"

    return None


def solve_quadratic_root_nature_or_range(
    clean_prompt: str, options: Optional[List[Dict[str, str]]]
) -> Optional[Tuple[str, str]]:
    """
    求解器 4：一元二次方程根的情况判定 & 含参取值范围（选择题精确符号集合比对）
    """
    if not options:
        return None
    # 4A：无参二次方程判根情况
    m_nat = re.search(r"(?:一元二次)?方程\s*([^，,。；;]{4,60}?[=＝]\s*0)\s*的?根的情况", clean_prompt)
    if m_nat:
        eq_expr = safe_parse_eq(m_nat.group(1))
        if eq_expr is not None and len(eq_expr.free_symbols) == 1:
            x = next(iter(eq_expr.free_symbols))
            try:
                poly = sp.Poly(sp.expand(eq_expr), x)
                if poly.degree() == 2:
                    A, B, C = poly.all_coeffs()
                    disc = sp.simplify(B**2 - 4 * A * C)
                    if disc.is_number and disc.is_real:
                        if disc > 0:
                            pat = re.compile(r"两个不相等")
                        elif disc == 0:
                            pat = re.compile(r"两个相等")
                        else:
                            pat = re.compile(r"无实数根|没有实数根")
                        hits = [o["key"] for o in options if pat.search(o.get("text") or "")]
                        if len(hits) == 1:
                            return hits[0], f"quadratic_nature(Δ={disc}): {m_nat.group(1)} -> {hits[0]}"
            except Exception:
                pass

    # 4B：含参一元二次方程求参数取值范围
    m_rng = re.search(
        r"关于\s*([a-zA-Z])\s*的一元二次方程\s*([^，,。；;]{4,80}?[=＝][^，,。；;]{1,20}?)\s*"
        r"(有两个不相等的实数根|有两个实数根|有实数根|没有实数根|无实数根)"
        r"[^，,。；;]*[，,]\s*(?:则|那么)?\s*(?:实数)?\s*([a-zA-Z])\s*的取值\s*范围",
        clean_prompt,
    )
    if m_rng:
        var_name, eq_s, cond_txt, param_name = m_rng.groups()
        eq_expr = safe_parse_eq(eq_s)
        if eq_expr is not None:
            x = sp.Symbol(var_name, real=True)
            p = sp.Symbol(param_name, real=True)
            try:
                poly = sp.Poly(sp.expand(eq_expr), x)
                if poly.degree() == 2:
                    A, B, C = poly.all_coeffs()
                    disc = sp.simplify(B**2 - 4 * A * C)
                    if cond_txt == "有两个不相等的实数根":
                        cond_set = sp.solveset(disc > 0, p, domain=sp.S.Reals)
                    elif cond_txt in ("有两个实数根", "有实数根"):
                        cond_set = sp.solveset(disc >= 0, p, domain=sp.S.Reals)
                    else:
                        cond_set = sp.solveset(disc < 0, p, domain=sp.S.Reals)
                    # 一元二次方程隐式约束 A != 0
                    if p in A.free_symbols:
                        zero_a = sp.solveset(sp.Eq(A, 0), p, domain=sp.S.Reals)
                        cond_set = sp.Complement(cond_set, zero_a)
                    matched = []
                    for o in options:
                        oset = _parse_option_interval_set(o.get("text") or "", p)
                        if oset is not None and oset == cond_set:
                            matched.append(o["key"])
                    if len(matched) == 1:
                        return matched[0], f"quadratic_range({cond_set}): {eq_s} -> {matched[0]}"
            except Exception:
                pass
    return None


def _parse_option_interval_set(opt_text: str, p: sp.Symbol):
    """解析形如 'k＜1 且k≠0' / 'm≤1' 的选项为 SymPy 实数集。"""
    s = (opt_text or "").strip().translate(
        str.maketrans({"＜": "<", "＞": ">", "≤": "<=", "≥": ">=", "≠": "!=", "﹣": "-", "−": "-", "－": "-"})
    )
    parts = re.split(r"\s*且\s*", s)
    cur = sp.S.Reals
    for part in parts:
        m = re.match(rf"^\s*{re.escape(p.name)}\s*(<=|>=|<|>|!=)\s*([+-]?(?:\d+(?:\.\d+)?|\d+/\d+))\s*$", part)
        if not m:
            return None
        op, num_s = m.groups()
        val = sp.nsimplify(num_s)
        if op == "<":
            sub = sp.Interval.open(-sp.oo, val)
        elif op == "<=":
            sub = sp.Interval.Lopen(-sp.oo, val)
        elif op == ">":
            sub = sp.Interval.open(val, sp.oo)
        elif op == ">=":
            sub = sp.Interval.Ropen(val, sp.oo)
        elif op == "!=":
            sub = sp.Complement(sp.S.Reals, sp.FiniteSet(val))
        else:
            return None
        cur = sp.Intersection(cur, sub)
    return cur


def solve_scientific_notation_and_polygon(
    clean_prompt: str, options: Optional[List[Dict[str, str]]]
) -> Optional[Tuple[str, str]]:
    """
    求解器 5：科学记数法规范表示 (1<=|a|<10) & 正多边形内外角定理
    """
    if not options:
        return None
    # 5A：将 N 用科学记数法表示
    m_sci = re.search(r"将\s*([+-]?\d+(?:\.\d+)?)\s*用科学记数法表示", clean_prompt)
    if m_sci:
        target = sp.Rational(m_sci.group(1))
        hits = []
        for o in options:
            txt = (o.get("text") or "").strip()
            m_o = re.match(
                r"^\s*([+-]?\d+(?:\.\d+)?)\s*[×xX\*]\s*10\^\s*\{?\s*([+-]?\d+)\s*\}?\s*(?:[a-zA-Z\^0-9{}/]+)?\s*$",
                txt.replace("﹣", "-").replace("−", "-"),
            )
            if not m_o:
                continue
            a = sp.Rational(m_o.group(1))
            exp = int(m_o.group(2))
            if 1 <= abs(a) < 10 and a * (sp.Integer(10) ** exp) == target:
                hits.append(o["key"])
        if len(hits) == 1:
            return hits[0], f"scientific_notation({target}) -> {hits[0]}"

    # 5B：正多边形外角和恒为 360°
    if re.search(r"正[一二三四五六七八九十\d]+边形的外角和", clean_prompt):
        hits = [o["key"] for o in options if re.match(r"^\s*360\s*°?\s*$", o.get("text") or "")]
        if len(hits) == 1:
            return hits[0], f"polygon_exterior_sum(360°) -> {hits[0]}"

    # 5C：正多边形一个外角为 θ° 求内角和
    m_ext = re.search(r"正多边形的一个外角是\s*(\d+)\s*°[，,]\s*则该正多边形的内角和", clean_prompt)
    if m_ext:
        ext_ang = int(m_ext.group(1))
        if ext_ang > 0 and 360 % ext_ang == 0:
            n = 360 // ext_ang
            interior_sum = (n - 2) * 180
            hits = [o["key"] for o in options if re.match(rf"^\s*{interior_sum}\s*°?\s*$", o.get("text") or "")]
            if len(hits) == 1:
                return hits[0], f"polygon_interior_sum(n={n}, sum={interior_sum}°) -> {hits[0]}"

    # 5D：正/等角 n 边形每个内角为 x°
    cn_num = {"三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10, "十二": 12}
    m_each = re.search(r"([三四五六七八九十]+)边形的每个内角都是\s*[a-zA-Z]\s*°", clean_prompt)
    if m_each and m_each.group(1) in cn_num:
        n = cn_num[m_each.group(1)]
        each = sp.Rational((n - 2) * 180, n)
        if each.is_integer:
            hits = [o["key"] for o in options if re.match(rf"^\s*{int(each)}\s*°?\s*$", o.get("text") or "")]
            if len(hits) == 1:
                return hits[0], f"polygon_each_interior(n={n}, each={int(each)}°) -> {hits[0]}"
    return None


def solve_prompt_independently(prompt: str, options: Optional[List[Dict[str, str]]] = None, answer_type: str = "numeric") -> Optional[Tuple[str, str]]:
    """
    纯题干独立求解入口（不接受 solution 或 answer_final）。
    返回 (predicted_answer_str, solver_note) 或 None。
    """
    clean_p = strip_leaked_blank(prompt)

    if answer_type == "choice":
        direct_choice = (
            solve_quadratic_root_nature_or_range(clean_p, options)
            or solve_scientific_notation_and_polygon(clean_p, options)
        )
        if direct_choice is not None:
            return direct_choice

    res = (
        solve_conditional_eval(clean_p)
        or solve_quadratic_discriminant(clean_p)
        or solve_basic_number_property(clean_p)
    )
    if res is None:
        return None
    computed_val, note = res

    if answer_type == "choice":
        if not options:
            return None
        matched_keys = []
        for opt in options:
            key = opt.get("key")
            txt = (opt.get("text") or "").strip()
            # 处理 "x = 2" 形式选项
            if "=" in txt and not txt.startswith("="):
                txt = txt.split("=", 1)[1].strip()
            opt_val = safe_parse_expr(txt)
            if opt_val is None or not opt_val.is_number:
                continue
            try:
                if sp.simplify(computed_val - opt_val) == 0:
                    matched_keys.append(key)
            except Exception:
                continue
        if len(matched_keys) == 1:
            return matched_keys[0], f"{note} -> 唯一匹配选项 {matched_keys[0]}"
        return None

    return str(computed_val), note


def answers_equal(pred: str, expected: str, answer_type: str) -> bool:
    if answer_type == "choice":
        return pred.strip().upper() == expected.strip().upper()
    p_expr = safe_parse_expr(pred)
    e_expr = safe_parse_expr(expected)
    if p_expr is None or e_expr is None:
        return False
    try:
        return sp.simplify(p_expr - e_expr) == 0
    except Exception:
        return False


def content_sha16(x: dict) -> str:
    basis = (x.get("prompt") or "") + "\x00" + (x.get("solution") or "") + "\x00" + (x.get("answer_final") or "")
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:16]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="WP8b: 基于纯题干的 SymPy CAS 独立求解验算器")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="仅统计并打印报告，不写盘")
    g.add_argument("--write", action="store_true", help="写出 data/slice_verify/wp_verify_01_cas.json 与审计报告")
    args = ap.parse_args(argv)

    items, _ = mig.build_state(exclude=(OUT_REL,))
    now_iso = datetime.datetime.now().isoformat(timespec="seconds")

    verifications = []
    mismatches = []
    solvers_hit = Counter()

    for x in sorted(items, key=lambda y: y["id"]):
        if x["status"] not in ("usable", "verified"):
            continue
        if not x.get("gradable") or not x.get("answer_final"):
            continue
        if x.get("figures") or "![" in (x.get("prompt") or ""):
            continue
        ans_type = x.get("answer_type")
        if ans_type not in ("choice", "numeric"):
            continue

        solved = solve_prompt_independently(x.get("prompt") or "", x.get("options"), ans_type)
        if solved is None:
            continue
        pred, note = solved
        expected = str(x["answer_final"]).strip()

        if answers_equal(pred, expected, ans_type):
            verifications.append(
                {
                    "id": x["id"],
                    "requires_content_sha16_before": content_sha16(x),
                    "set": {
                        "verify": {
                            "method": "cas_verified",
                            "result": "agree",
                            "at": now_iso,
                            "note": f"SymPy CAS 纯题干独立求解一致 | {note}",
                        }
                    },
                }
            )
            family = note.split("(")[0].split(":")[0].strip()
            solvers_hit[family] += 1
        else:
            mismatches.append(
                {
                    "id": x["id"],
                    "answer_type": ans_type,
                    "expected_in_db": expected,
                    "cas_predicted": pred,
                    "note": note,
                    "prompt_head": (x.get("prompt") or "")[:120],
                }
            )

    print(
        f"[WP8b-CAS] 纯题干独立验算通过: {len(verifications)} 条 {dict(solvers_hit)} | "
        f"发现矛盾(待人工裁决): {len(mismatches)} 条"
    )
    if not args.write:
        return 0

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    doc = {
        "wp": "WP8b",
        "title": "SymPy CAS 纯题干独立符号求解验算补丁（严禁偷看解答）",
        "generated_by": "scripts/wp8b_cas_verify_slices.py",
        "generated_at": now_iso,
        "summary": {
            "cas_verified_count": len(verifications),
            "by_solver_family": dict(solvers_hit),
            "mismatches_count": len(mismatches),
        },
        "verifications": verifications,
    }
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, OUT_PATH)
    print(f"[写入] {OUT_PATH}")

    os.makedirs(os.path.dirname(MISMATCH_PATH), exist_ok=True)
    with open(MISMATCH_PATH, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(mismatches, fh, ensure_ascii=False, indent=1)
        fh.write("\n")

    lines = [
        "# WP8b：SymPy CAS 纯题干独立求解验算报告",
        "",
        f"- 生成时间：{now_iso}",
        f"- 独立求解一致（晋升 `cas_verified`）：**{len(verifications)}** 道",
        f"- 求解器分布：{dict(solvers_hit)}",
        f"- 独立求解与库内答案矛盾（未放行，已写入 `wp8b_cas_mismatches.json`）：**{len(mismatches)}** 道",
        "",
        "| # | id | 核验记录 |",
        "|---|---|---|",
    ]
    for idx, v in enumerate(verifications, 1):
        lines.append(f"| {idx} | `{v['id']}` | {v['set']['verify']['note']} |")
    with open(REPORT_PATH, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"[写入] {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
