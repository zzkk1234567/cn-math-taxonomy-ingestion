# WP8b：SymPy CAS 纯题干独立求解验算报告

- 生成时间：2026-12-07T20:26:09
- 独立求解一致（晋升 `cas_verified`）：**27** 道
- 求解器分布：{'quadratic_discriminant': 6, 'quadratic_range': 3, 'quadratic_nature': 2, 'polygon_each_interior': 1, 'polygon_exterior_sum': 2, 'polygon_interior_sum': 1, 'scientific_notation': 5, 'conditional_eval': 7}
- 独立求解与库内答案矛盾（未放行，已写入 `wp8b_cas_mismatches.json`）：**0** 道

| # | id | 核验记录 |
|---|---|---|
| 1 | `sliced_10yr_p10_q25_single` | SymPy CAS 纯题干独立求解一致 | quadratic_discriminant(Δ=0,A≠0): ax^{2}+2x+1＝0 => a = 1 -> 唯一匹配选项 C |
| 2 | `sliced_10yr_p10_q26_single` | SymPy CAS 纯题干独立求解一致 | quadratic_discriminant(Δ=0,A≠0): x^{2}﹣4x+c＝0 => c = 4 -> 唯一匹配选项 C |
| 3 | `sliced_10yr_p131_q6_single` | SymPy CAS 纯题干独立求解一致 | quadratic_discriminant(Δ=0,A≠0): x^{2}+2x+k＝0 => k = 1 |
| 4 | `sliced_10yr_p146_q6_single` | SymPy CAS 纯题干独立求解一致 | quadratic_range(Interval(-oo, 1)): x^{2}+2x+m＝0 -> B |
| 5 | `sliced_10yr_p151_q5_single` | SymPy CAS 纯题干独立求解一致 | quadratic_discriminant(Δ=0,A≠0): x^{2}+4x﹣m＝0 => m = -4 -> 唯一匹配选项 A |
| 6 | `sliced_10yr_p152_q7_single` | SymPy CAS 纯题干独立求解一致 | quadratic_discriminant(Δ=0,A≠0): x^{2}﹣4x+2m＝0 => m = 2 -> 唯一匹配选项 C |
| 7 | `sliced_10yr_p154_q13_single` | SymPy CAS 纯题干独立求解一致 | quadratic_range(Interval.open(-oo, 1)): x^{2}+2x+m＝0 -> A |
| 8 | `sliced_10yr_p156_q3_single` | SymPy CAS 纯题干独立求解一致 | quadratic_nature(Δ=1): 2x^{2}﹣3x+1＝0 -> B |
| 9 | `sliced_10yr_p156_q4_single` | SymPy CAS 纯题干独立求解一致 | quadratic_discriminant(Δ=0,A≠0): （a+1）x^{2}+（a+1）x+1＝0 => a = 3 |
| 10 | `sliced_10yr_p157_q7_single` | SymPy CAS 纯题干独立求解一致 | quadratic_nature(Δ=28): 3x^{2}﹣4x﹣1＝0 -> B |
| 11 | `sliced_10yr_p158_q9_single` | SymPy CAS 纯题干独立求解一致 | quadratic_range(Interval(-oo, 1)): x^{2}+2x+m＝0 -> B |
| 12 | `sliced_10yr_p23_q11_single` | SymPy CAS 纯题干独立求解一致 | polygon_each_interior(n=6, each=120°) -> C |
| 13 | `sliced_10yr_p23_q12_single` | SymPy CAS 纯题干独立求解一致 | polygon_exterior_sum(360°) -> C |
| 14 | `sliced_10yr_p23_q13_single` | SymPy CAS 纯题干独立求解一致 | polygon_exterior_sum(360°) -> B |
| 15 | `sliced_10yr_p24_q14_single` | SymPy CAS 纯题干独立求解一致 | polygon_interior_sum(n=6, sum=720°) -> C |
| 16 | `sliced_10yr_p2_q3_single` | SymPy CAS 纯题干独立求解一致 | scientific_notation(239000000) -> B |
| 17 | `sliced_10yr_p2_q4_single` | SymPy CAS 纯题干独立求解一致 | scientific_notation(262883000000) -> B |
| 18 | `sliced_10yr_p2_q5_single` | SymPy CAS 纯题干独立求解一致 | scientific_notation(169200000000) -> C |
| 19 | `sliced_10yr_p3_q6_single` | SymPy CAS 纯题干独立求解一致 | scientific_notation(36000) -> C |
| 20 | `sliced_10yr_p3_q7_single` | SymPy CAS 纯题干独立求解一致 | scientific_notation(439000) -> C |
| 21 | `sliced_10yr_p96_q2_single` | SymPy CAS 纯题干独立求解一致 | conditional_eval(groebner): x^{2}﹣x＝3 => （x+1）（x﹣1）+x（x﹣2） = 5 |
| 22 | `sliced_t12_ex12_single` | SymPy CAS 纯题干独立求解一致 | conditional_eval(groebner): a+5＝2b => a^{2}﹣4ab+4b^{2}﹣5 = 20 -> 唯一匹配选项 C |
| 23 | `sliced_t12_ex14_single` | SymPy CAS 纯题干独立求解一致 | conditional_eval(groebner): x﹣3＝2021 => （x﹣3）^{2}﹣2021（x﹣3）+1 = 1 |
| 24 | `sliced_t12_ex7_single` | SymPy CAS 纯题干独立求解一致 | conditional_eval(solve): a^{2}＝b+2 => a^{2}﹣b^{2}﹣2b+2 = 3 -> 唯一匹配选项 D |
| 25 | `sliced_t12_ex8_single` | SymPy CAS 纯题干独立求解一致 | conditional_eval(groebner): a^{2}﹣2a＝1 => 3a^{2}﹣6a﹣4 = -1 -> 唯一匹配选项 A |
| 26 | `sliced_t12_ex9_single` | SymPy CAS 纯题干独立求解一致 | conditional_eval(groebner): 2x^{2}﹣3y﹣5＝0 => 6y﹣4x^{2}﹣6 = -16 -> 唯一匹配选项 D |
| 27 | `sliced_t12_m2_single` | SymPy CAS 纯题干独立求解一致 | conditional_eval(groebner): x^{2}﹣3x﹣12＝0 => ﹣3x^{2}+9x+5 = -31 -> 唯一匹配选项 B |
