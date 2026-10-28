#!/usr/bin/env python3
"""draft-nodes-ingestion 的配图共用辅助（任务 7.1）。只放共用函数，不放任何具体题目的图形。

约定（写给 ing_q1.py–ing_q4.py 的作者）：
1. 图形只作辅助。题干必须靠文字就能解：第二遍盲解的解题者看不到图。
2. 每个节点最多 1–2 张图；全批（64 题）不超过 16 张。budget_problems() 可检查这两条。
3. 图形用 figure() / build() 生成，满足 scripts/check_figures.py 与 ing_lib.figure_extra_problems 的规则：
   - 以 <svg 开头，含 viewBox，描边或填充使用 currentColor；
   - 整串（小写比较）不含 href、src、url(、<image、<script、foreignObject，也不含 http:// 或 https://；
   - xmlns 只能是双引号形式 xmlns="http://www.w3.org/2000/svg"。
   fig_draw 的输出已满足这些条件，build() 仍会逐张检查，不通过就 SystemExit。
4. 每张图都要用 expect(...) 对图中的数值与题干做断言（照 scripts/add_figures.py），
   例如折叠图里 F 到 A 的距离等于 AB。断言不成立时直接 SystemExit，不生成图。
5. 具体图形的构造放在对应的 ing_qN.py 里。本文件不含 QUESTIONS，ing_build.py 加载题目模块时跳过它。

用法示例（在 ing_qN.py 里）：
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from ing_figs import build, line, circ, expect, near
"""
import sys
import os

sys.dont_write_bytecode = True  # 在 import 任何其他模块之前设置：不在 scripts/ 下留下 __pycache__

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import fig_draw as D  # noqa: E402  —— 图元：svg/line/poly/circ/text/right_mark/angle_arc 等
import check_figures as CF  # noqa: E402  —— figure_problems(svg, where)
import ing_lib as L  # noqa: E402  —— figure_extra_problems(svg)

MAX_FIGURES_PER_NODE = 2
MAX_FIGURES_BATCH = 16


# ---------------------------------------------------------------- 数值断言（照 add_figures.py）
def expect(cond, msg):
    """图和题目数值不一致时直接退出，错误信息写清是哪一条断言。"""
    if not cond:
        raise SystemExit("图和题目不一致：" + msg)


def near(got, want, eps, msg):
    """got 与 want 的差不超过 eps，否则报出得到值与应有值。"""
    expect(abs(got - want) <= eps, "%s：得到 %.3f，应为 %.3f" % (msg, got, want))


# ---------------------------------------------------------------- 图形检查
def problems(svg, where="figure"):
    """返回这张图的全部问题（check_figures 的检查 + ing_lib 的 B11 额外检查）。空列表 = 通过。"""
    if not isinstance(svg, str) or not svg.strip():
        return ["%s 的图是空的" % where]
    out = list(CF.figure_problems(svg, where))
    out.extend("%s：%s" % (where, m) for m in L.figure_extra_problems(svg))
    return out


def figure(svg, where="figure"):
    """检查通过则原样返回 svg 字符串；否则 SystemExit 并列出全部问题。"""
    errs = problems(svg, where)
    if errs:
        raise SystemExit("配图不符合规则：\n  " + "\n  ".join(errs))
    return svg


def build(w, h, parts, where="figure"):
    """用 fig_draw.svg 生成外层 <svg>（双引号 xmlns、viewBox），再交给 figure() 检查。

    parts 可以是一段字符串，也可以是字符串列表（按顺序拼接）。"""
    body = "".join(parts) if isinstance(parts, (list, tuple)) else str(parts)
    return figure(D.svg(w, h, body), where)


def budget_problems(figs_by_node):
    """figs_by_node: {节点 draft_id 或 id: 该节点的图数}。返回超出 1–2 张/节点、16 张/批的说明列表。"""
    out = []
    for node, k in sorted(figs_by_node.items()):
        if k > MAX_FIGURES_PER_NODE:
            out.append("节点 %s 有 %d 张图，超过每节点上限 %d" % (node, k, MAX_FIGURES_PER_NODE))
    total = sum(figs_by_node.values())
    if total > MAX_FIGURES_BATCH:
        out.append("全批共 %d 张图，超过上限 %d" % (total, MAX_FIGURES_BATCH))
    return out


# ---------------------------------------------------------------- 图元直通（来自 fig_draw）
n = D.n
edge = D.edge
hidden = D.hidden
thin = D.thin
face = D.face
line = D.line
poly = D.poly
circ = D.circ
text = D.text
tick = D.tick
right_mark = D.right_mark
angle_arc = D.angle_arc
angle_deg = D.angle_deg
unit = D.unit
defs_arrow = D.defs_arrow
