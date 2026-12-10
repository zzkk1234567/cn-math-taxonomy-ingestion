# -*- coding: utf-8 -*-
"""
scripts/build_wp1k_midterm_gap_additions.py
生成声明式增补切片文件 data/slice_additions/wp1k_midterm_gap_cnm344_and_sparse.json（WP1k）：
- 填平九上期中错题暴露的 0 题绝对盲区 cnm_344（坐标系中半角模型结合勾股方程求解，新增 3 道）；
- 补齐稀疏模型技能 cnm_367（构造相似三角形转化阿氏圆线段比例，新增 1 道，叠加 WP6f 库内补标达 ≥5 题 solid）。

每道题均通过 SymPy 确定性符号验算，无“如图”缺失配图依赖，严格满足 slice.schema.json 与
migrate_slices_v3.py::apply_additions() 的安全哈希契约。
"""

import hashlib
import json
import os
import sys
from pathlib import Path

import sympy as sp

ROOT = Path(__file__).resolve().parents[1]
OUT_REL = "data/slice_additions/wp1k_midterm_gap_cnm344_and_sparse.json"
OUT_PATH = ROOT / OUT_REL


def verify_all_math() -> None:
    # Q1: 正方形 O(0,0), A(6,0), B(6,6), C(0,6), E(6,2), F(x,6), ∠EOF = 45°
    x = sp.Symbol("x", positive=True)
    # 半角旋转全等：EF = AE + CF = 2 + x; Rt△EBF 中 EB=4, BF=6-x
    eq1 = sp.Eq((2 + x) ** 2, 4 ** 2 + (6 - x) ** 2)
    sol1 = sp.solve(eq1, x)
    assert sol1 == [3], f"Q1 勾股解异常: {sol1}"
    # 独立正切和角公式验算: tan(∠AOE)=2/6=1/3, tan(∠COF)=3/6=1/2
    t1, t2 = sp.Rational(2, 6), sp.Rational(3, 6)
    tan_sum = sp.simplify((t1 + t2) / (1 - t1 * t2))
    assert tan_sum == 1, f"Q1 夹角非45°: tan={tan_sum}"

    # Q2: 正方形 O(0,0), A(4,0), B(4,4), C(0,4), M(4,1), N(y,4), ∠MON = 45°, 求 MN
    y = sp.Symbol("y", positive=True)
    eq2 = sp.Eq((1 + y) ** 2, 3 ** 2 + (4 - y) ** 2)
    sol2 = sp.solve(eq2, y)
    assert sol2 == [sp.Rational(12, 5)], f"Q2 勾股解异常: {sol2}"
    mn2 = sp.simplify(1 + sol2[0])
    assert mn2 == sp.Rational(17, 5), f"Q2 MN异常: {mn2}"
    # 独立向量点积验算 cos(∠MON) = √2/2
    vM = sp.Matrix([4, 1])
    vN = sp.Matrix([sol2[0], 4])
    cos2 = sp.simplify(vM.dot(vN) / (vM.norm() * vN.norm()))
    assert cos2 == sp.sqrt(2) / 2, f"Q2 夹角非45°: cos={cos2}"

    # Q3: 等腰直角△OAB: O(0,0), A(6,0), B(0,6), AB=6√2. D, E 在斜边 AB 上, ∠DOE=45°, AD=√2, 求 DE
    # 设 BE = z, 则 DE = 6√2 - √2 - z = 5√2 - z, 由半角旋转得 AD^2 + BE^2 = DE^2
    z = sp.Symbol("z", positive=True)
    ab = 6 * sp.sqrt(2)
    ad = sp.sqrt(2)
    eq3 = sp.Eq(ad ** 2 + z ** 2, (ab - ad - z) ** 2)
    sol3 = sp.solve(eq3, z)
    assert len(sol3) == 1, f"Q3 解不唯一: {sol3}"
    be3 = sp.simplify(sol3[0])
    de3 = sp.simplify(ab - ad - be3)
    assert be3 == sp.Rational(12, 5) * sp.sqrt(2), f"Q3 BE={be3}"
    assert de3 == sp.Rational(13, 5) * sp.sqrt(2), f"Q3 DE={de3}"
    # 独立坐标向量验算: D = A + (AD/AB)*(B-A) = (5,1), E = B + (BE/AB)*(A-B) = (12/5, 18/5)
    D = sp.Matrix([5, 1])
    E = sp.Matrix([sp.Rational(12, 5), sp.Rational(18, 5)])
    cos3 = sp.simplify(D.dot(E) / (D.norm() * E.norm()))
    assert cos3 == sp.sqrt(2) / 2, f"Q3 夹角非45°: cos={cos3}"

    # Q4: 阿氏圆母子相似转化: ⊙O 半径 r=2, A(4,0), B(0,3), P 在 ⊙O 上, 求 (1/2)PA + PB 最小值
    # 取 M(1,0), 满足 OM/OP = 1/2 = OP/OA, △OMP ~ △OPA => PM = (1/2)PA
    # 检验对任意 θ, (1/2)PA == PM 恒成立
    th = sp.Symbol("theta", real=True)
    px, py = 2 * sp.cos(th), 2 * sp.sin(th)
    pa_sq = sp.simplify((px - 4) ** 2 + py ** 2)
    pm_sq = sp.simplify((px - 1) ** 2 + py ** 2)
    assert sp.simplify(pa_sq - 4 * pm_sq) == 0, "Q4 母子相似恒等式不成立"
    mb = sp.sqrt((1 - 0) ** 2 + (0 - 3) ** 2)
    assert mb == sp.sqrt(10), f"Q4 最小值异常: {mb}"


def make_item(
    qid: str,
    title: str,
    prompt: str,
    solution: str,
    answer_final: str,
    answer_type: str,
    difficulty: str,
    model_id: str,
    skills: list,
    hints: dict,
    chapter: str,
) -> dict:
    sha = hashlib.sha256((prompt + "\x00" + solution).encode("utf-8")).hexdigest()[:16]
    return {
        "id": qid,
        "status": "usable",
        "issues": [],
        "title": title,
        "prompt": prompt,
        "options": None,
        "answer_type": answer_type,
        "answer_final": answer_final,
        "answer_raw": answer_final,
        "gradable": True,
        "solution": solution,
        "figures": [],
        "solution_figures": [],
        "needs_figure": False,
        "difficulty": difficulty,
        "variation_type": "integrated",
        "hints": hints,
        "labels": {
            "model_id": model_id,
            "skills": skills,
            "label_source": "curated",
            "skill_source": "curated",
            "locked": True,
        },
        "provenance": {
            "extractor": "curated_gap_fill",
            "source_file": "wp1k_midterm_gap_cnm344_and_sparse",
            "source_name": "WP1k 期中错题覆盖盲区与稀疏模型定向补强题库",
            "source_type": "curated_gap_fill",
            "mother_source": None,
            "topic_number": None,
            "topic_name": chapter,
            "chapter": chapter,
            "page": None,
            "mother_index": None,
            "sub_index": None,
            "sub_title": None,
            "exam_score": None,
            "exam_score_source": None,
        },
        "dedup": {
            "stem_hash": "",
            "group_size": 1,
            "canonical_id": None,
        },
        "verify": {
            "method": None,
            "result": None,
            "at": None,
            "note": None,
        },
        "legacy": {
            "added_by": OUT_REL,
            "requires_content_sha16": sha,
            "sympy_verified": True,
        },
        "decisions": [],
        "patches": [],
    }


def main() -> int:
    verify_all_math()

    items = [
        make_item(
            qid="sliced_wp1k_cnm344_q01",
            title="坐标系正方形半角45°模型结合勾股方程求坐标",
            prompt=(
                "在平面直角坐标系 xOy 中，正方形 OABC 的顶点坐标分别为 O(0,0)、A(6,0)、B(6,6)、C(0,6)。"
                "点 E 在边 AB 上且坐标为 (6,2)，点 F 在边 BC 上，且满足 ∠EOF = 45°。求点 F 的坐标。"
            ),
            solution=(
                "【答案】(3,6)\n"
                "【解析】因为四边形 OABC 是边长为 6 的正方形，OA = OC = 6，∠AOC = 90°。\n"
                "将 △OAE 绕点 O 逆时针旋转 90° 得到 △OCG，使 OA 与 OC 重合，则点 G 在 BC 的延长线上，"
                "且 CG = AE = 2，OG = OE，∠COG = ∠AOE。\n"
                "因为 ∠EOF = 45°，所以 ∠AOE + ∠COF = 45°，从而 ∠GOF = ∠COG + ∠COF = 45° = ∠EOF。\n"
                "又因为 OF = OF，OE = OG，所以 △OEF ≌ △OGF（SAS），故 EF = GF = CF + CG = CF + 2。\n"
                "设点 F 的横坐标为 x（0 < x < 6），即 CF = x，则 BF = 6 - x，BE = 6 - 2 = 4，EF = x + 2。\n"
                "在 Rt△EBF 中，由勾股定理得 BE^2 + BF^2 = EF^2，即 4^2 + (6 - x)^2 = (x + 2)^2。\n"
                "展开得 16 + 36 - 12x + x^2 = x^2 + 4x + 4，化简得 16x = 48，解得 x = 3。\n"
                "因此点 F 的坐标为 (3,6)。"
            ),
            answer_final="(3,6)",
            answer_type="expression",
            difficulty="standard",
            model_id="model_half_angle",
            skills=["cnm_344", "cnm_342", "cnm_191", "cnm_174"],
            hints={
                "H0": "先在草稿纸上标出正方形 OABC 四个顶点坐标及点 E(6,2) 的位置，明确目标是求边 BC 上点 F 的横坐标。",
                "H1": "本题是典型的 90° 夹 45° 半角模型，核心转化思路是利用绕原点 O 旋转 90° 将分散的两条直角边拼到一起。",
                "H2": "把 △OAE 绕点 O 逆时针旋转 90° 至 △OCG，用 SAS 证明 △OEF ≌ △OGF，得出关键线段关系 EF = AE + CF。",
                "H3": "设 CF = x，则 BF = 6 - x、BE = 4、EF = x + 2，在 Rt△EBF 中直接列勾股方程 4^2 + (6 - x)^2 = (x + 2)^2。",
                "H4": "展开方程消去二次项 x^2，解得 16x = 48 即 x = 3，结合 F 在直线 y = 6 上写出坐标 (3,6)。",
            },
            chapter="九上 第二十八章 旋转",
        ),
        make_item(
            qid="sliced_wp1k_cnm344_q02",
            title="坐标系正方形半角45°模型结合勾股方程求斜线段长",
            prompt=(
                "在平面直角坐标系 xOy 中，正方形 OABC 的顶点分别为 O(0,0)、A(4,0)、B(4,4)、C(0,4)。"
                "点 M 在边 AB 上且坐标为 (4,1)，点 N 在边 BC 上，满足 ∠MON = 45°。求线段 MN 的长度。"
            ),
            solution=(
                "【答案】17/5\n"
                "【解析】由正方形 OABC 边长为 4，OA = OC = 4，∠AOC = 90°，且点 M(4,1) 得 AM = 1，BM = 3。\n"
                "将 △OAM 绕点 O 逆时针旋转 90° 至 △OCP，使 OA 与 OC 重合，则点 P 在 BC 延长线上，"
                "CP = AM = 1，OP = OM，∠COP = ∠AOM。\n"
                "由 ∠MON = 45° 得 ∠PON = ∠COP + ∠CON = ∠AOM + ∠CON = 45° = ∠MON。\n"
                "在 △OMN 与 △OPN 中，OM = OP，∠MON = ∠PON，ON = ON，故 △OMN ≌ △OPN（SAS），\n"
                "因此 MN = PN = CN + CP = CN + 1。\n"
                "设 CN = y（0 < y < 4），则 BN = 4 - y，MN = y + 1。\n"
                "在 Rt△MBN 中，由勾股定理得 BM^2 + BN^2 = MN^2，即 3^2 + (4 - y)^2 = (y + 1)^2。\n"
                "展开得 9 + 16 - 8y + y^2 = y^2 + 2y + 1，化简得 10y = 24，解得 y = 12/5。\n"
                "故 MN = y + 1 = 17/5。"
            ),
            answer_final="17/5",
            answer_type="numeric",
            difficulty="standard",
            model_id="model_half_angle",
            skills=["cnm_344", "cnm_340", "cnm_191", "cnm_174"],
            hints={
                "H0": "先由坐标读取正方形边长为 4，AM = 1、BM = 3，明确目标是求斜线段 MN 的长。",
                "H1": "遇到顶点在原点的 90° 夹 45° 半角条件，优先考虑旋转 90° 拼出全等三角形。",
                "H2": "将 △OAM 绕原点 O 逆时针旋转 90° 到 △OCP，证 △OMN ≌ △OPN（SAS）得到 MN = AM + CN = 1 + CN。",
                "H3": "设 CN = y，将 Rt△MBN 的三边统一用 y 表示为 3、4 - y、y + 1，列勾股方程 9 + (4 - y)^2 = (y + 1)^2。",
                "H4": "解方程得 y = 12/5，不要忘记最终所求是 MN = y + 1 = 17/5。",
            },
            chapter="九上 第二十八章 旋转",
        ),
        make_item(
            qid="sliced_wp1k_cnm344_q03",
            title="坐标系等腰直角三角形斜边半角45°与勾股方程求解",
            prompt=(
                "在平面直角坐标系 xOy 中，已知点 O(0,0)、A(6,0)、B(0,6)，点 D、E 均在线段 AB 上"
                "（点 D 靠近点 A，点 E 靠近点 B），且 ∠DOE = 45°。若 AD = √2，求线段 DE 的长度。"
            ),
            solution=(
                "【答案】13√2/5\n"
                "【解析】由 A(6,0)、B(0,6) 可知 △OAB 是等腰直角三角形，OA = OB = 6，∠AOB = 90°，∠OAB = ∠OBA = 45°，"
                "斜边 AB = 6√2。\n"
                "将 △OAD 绕点 O 逆时针旋转 90° 得到 △OBP，使 OA 与 OB 重合，则 BP = AD = √2，OP = OD，"
                "∠OBP = ∠OAD = 45°，∠BOP = ∠AOD。\n"
                "于是 ∠EBP = ∠OBA + ∠OBP = 45° + 45° = 90°，即 △EBP 是直角三角形。\n"
                "又因为 ∠DOE = 45°，所以 ∠POE = ∠BOP + ∠BOE = ∠AOD + ∠BOE = 45° = ∠DOE。\n"
                "在 △ODE 与 △OPE 中，OD = OP，∠DOE = ∠POE，OE = OE，故 △ODE ≌ △OPE（SAS），得 DE = PE。\n"
                "在 Rt△EBP 中，由勾股定理得 AD^2 + BE^2 = BP^2 + BE^2 = PE^2 = DE^2。\n"
                "设 BE = z，则 DE = AB - AD - BE = 5√2 - z，代入得 (√2)^2 + z^2 = (5√2 - z)^2。\n"
                "展开得 2 + z^2 = 50 - 10√2 z + z^2，解得 z = 12√2/5。\n"
                "因此 DE = 5√2 - 12√2/5 = 13√2/5。"
            ),
            answer_final="13√2/5",
            answer_type="expression",
            difficulty="advanced",
            model_id="model_half_angle",
            skills=["cnm_344", "cnm_340", "cnm_174", "cnm_137"],
            hints={
                "H0": "先由坐标判定 △OAB 为等腰直角三角形，算出斜边 AB = 6√2，并注意两底角均为 45°。",
                "H1": "等腰直角三角形斜边上的 45° 半角模型，旋转 90° 后两个 45° 角恰好拼成 90° 直角。",
                "H2": "把 △OAD 绕点 O 逆时针旋转 90° 至 △OBP，证 △ODE ≌ △OPE 得 DE = PE，且 ∠EBP = 90°。",
                "H3": "由 Rt△EBP 得核心结论 AD^2 + BE^2 = DE^2；设 BE = z，则 DE = 5√2 - z，列出方程 2 + z^2 = (5√2 - z)^2。",
                "H4": "消去 z^2 解得 BE = 12√2/5，再回代 DE = 5√2 - BE 得到 13√2/5。",
            },
            chapter="九上 第二十八章 旋转",
        ),
        make_item(
            qid="sliced_wp1k_cnm367_q01",
            title="坐标系阿氏圆构造母子相似转化带系数线段和最小值",
            prompt=(
                "在平面直角坐标系 xOy 中，以原点 O 为圆心、半径为 2 的圆记为 ⊙O，定点 A 的坐标为 (4,0)，"
                "定点 B 的坐标为 (0,3)。若点 P 是 ⊙O 上的一个动点，求 (1/2)PA + PB 的最小值。"
            ),
            solution=(
                "【答案】√10\n"
                "【解析】已知 ⊙O 的半径 r = 2，定点 A(4,0) 满足 OA = 4，因此 r / OA = 2 / 4 = 1/2，恰好等于 PA 前的系数 1/2。\n"
                "在线段 OA 上取定点 M(1,0)，使 OM = 1，则 OM / OP = 1 / 2 = OP / OA。\n"
                "又因为 ∠MOP = ∠POA（公共角），所以 △OMP ∽ △OPA（两边成比例且夹角相等）。\n"
                "由相似三角形对应边成比例得 PM / PA = OM / OP = 1/2，即 PM = (1/2)PA。\n"
                "因此原式转化为 (1/2)PA + PB = PM + PB。\n"
                "根据两点之间线段最短，当点 P 运动到线段 MB 与 ⊙O 的交点处时，PM + PB 取得最小值，等于线段 MB 的长度。\n"
                "由 M(1,0)、B(0,3) 及勾股定理得 MB = √((1 - 0)^2 + (0 - 3)^2) = √10。\n"
                "故 (1/2)PA + PB 的最小值为 √10。"
            ),
            answer_final="√10",
            answer_type="expression",
            difficulty="standard",
            model_id="model_apollonius_circle",
            skills=["cnm_367", "cnm_366", "cnm_328", "cnm_271"],
            hints={
                "H0": "先比较圆半径 r = 2 与定点距离 OA = 4 的比值，发现 r / OA = 1/2 正好与所求式子中的系数一致。",
                "H1": "带系数 k·PA + PB 且动点 P 在定圆上的最值问题，核心是用阿氏圆母子相似把 k·PA 转化为定长点到 P 的无系数线段。",
                "H2": "在半径所在射线 OA 上截取点 M，使 OM / r = r / OA = 1/2，算出 OM = 1 即 M(1,0)。",
                "H3": "利用公共角 ∠MOP = ∠POA 证 △OMP ∽ △OPA，将 (1/2)PA + PB 等价转化为 PM + PB。",
                "H4": "由两点之间线段最短，最小值即定点 M(1,0) 到 B(0,3) 的距离 MB = √(1^2 + 3^2) = √10。",
            },
            chapter="九上 第三十章 直线与圆的位置关系",
        ),
    ]

    doc = {
        "wp": "WP1k",
        "title": "期中错题覆盖盲区（cnm_344）与阿氏圆稀疏模型（cnm_367）定向补强增补包（SymPy硬验算）",
        "generated_by": "scripts/build_wp1k_midterm_gap_additions.py",
        "summary": {
            "items": len(items),
            "by_target_skill": {"cnm_344": 3, "cnm_367": 1},
            "sympy_verified": len(items),
        },
        "items": items,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"[PASS] SymPy 验算通过，写入 {OUT_PATH}（{len(items)} 题）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
