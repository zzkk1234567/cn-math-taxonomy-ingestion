# WP6 专题规则表（待人工审阅）

每行是一个专题的标注规则。**fixed**：整个专题用同一个模型（when 条件命中时）或不属于任何模型（null）；**evidence**：逐题看解答中有没有明确的模型证据，唯一明确才标，否则用默认值。
请重点审阅“默认模型”一列：认为不对的，直接在该行写出正确模型。

| 专题 | 题数 | 规则 | 默认模型 / 条件 | 改前分布 | 改后分布 | 说明 |
|---|---|---|---|---|---|---|
| 10yr:16代数综合 | 143 | fixed | null | hand_in_hand 77、linear_function_extremum 55、quadratic_geometric_synthesis 11 | null 143 | 北京第 26 题，二次函数参数与增减性，不属于 19 个几何/函数模型 |
| 10yr:13统计 | 131 | fixed | null | linear_function_extremum 122、hidden_apollonius_circle 9 | null 131 |  |
| 10yr:14选择压轴题 | 110 | evidence | null | linear_function_extremum 60、hand_in_hand 18、midpoint_four 13、hidden_apollonius_circle 11 | null 104、inverse_variation_area 3、midpoint_four 3 |  |
| 10yr:18新定义 | 94 | evidence | null | hand_in_hand 36、linear_function_extremum 30、hidden_apollonius_circle 28 | null 94 | 北京第 28 题，新定义多与圆、旋转有关，逐题判证据 |
| 10yr:15填空压轴题 | 90 | evidence | null | linear_function_extremum 79、hand_in_hand 4、hidden_apollonius_circle 4、midpoint_four 3 | null 90 |  |
| 10yr:01选择考点 | 83 | evidence | null | linear_function_extremum 48、hand_in_hand 35 | null 83 |  |
| 10yr:02填空考点 | 83 | evidence | null | linear_function_extremum 48、hand_in_hand 35 | null 83 |  |
| 10yr:05根的判别式 | 75 | fixed | null | linear_function_extremum 69、quadratic_geometric_synthesis 6 | null 75 |  |
| 10yr:06小代综 | 73 | fixed | 含「反比例|双曲线」→ inverse_variation_area；否则 null | linear_function_extremum 67、quadratic_geometric_synthesis 4、inverse_variation_area 2 | null 57、inverse_variation_area 16 | 北京第 22 题：涉及反比例函数的归反比例模型，纯一次函数的为 null |
| 10yr:08函数实践与探究 | 63 | fixed | null | linear_function_extremum 48、hidden_apollonius_circle 9、hand_in_hand 3、quadratic_geometric_synthesis 3 | null 63 |  |
| 10yr:04方程不等式的解法 | 59 | fixed | null | quadratic_geometric_synthesis 59 | null 59 |  |
| 10yr:11四边形 | 49 | evidence | null | midpoint_four 47、linear_function_extremum 2 | null 43、midpoint_four 6 |  |
| 10yr:02实数运算 | 35 | fixed | null | linear_function_extremum 35 | null 35 |  |
| 10yr:03化简求值 | 33 | fixed | null | linear_function_extremum 33 | null 33 |  |
| 10yr:07应用题 | 32 | fixed | null | linear_function_extremum 31、quadratic_geometric_synthesis 1 | null 32 |  |
| 10yr:17几何综合 | 29 | evidence | null | linear_function_extremum 17、hand_in_hand 12 | null 23、hand_in_hand 6 |  |
| 10yr:12圆综合 | 28 | evidence | null | hidden_apollonius_circle 26、hand_in_hand 2 | null 28 |  |
| 10yr:09尺规作图 | 21 | fixed | null | hand_in_hand 12、hidden_apollonius_circle 9 | null 21 |  |
| hb:* | 123 | evidence | null | junior_standard_archetype 106、quadratic_function_analysis 7、triangle_similarity 3、number_axis_geometry 2 | null 107、midpoint_four 5、inverse_variation_area 3、hand_in_hand 2 |  |
| mt:二次函数压轴题 | 84 | fixed | 含「抛物线|二次函数」→ quadratic_geometric_synthesis；否则 null | quadratic_geometric_synthesis 84 | quadratic_geometric_synthesis 84 |  |
| mt:一次函数的实际应用 | 69 | fixed | null | linear_function_extremum 69 | null 69 |  |
| mt:类比、拓展探究题 | 56 | evidence | null | hand_in_hand 56 | null 38、hand_in_hand 12、hidden_apollonius_circle 4、melon_bean 2 |  |
| mt:反比例函数综合题 | 54 | fixed | 含「反比例|双曲线|y\s*[＝=]\s*\$?\\」→ inverse_variation_area；否则 null | inverse_variation_area 54 | inverse_variation_area 52、null 2 | 该模型的类别即“反比例函数与几何综合”，整个专题归入（按整道题判断，不按单个小问） |
| mt:特殊四边形及圆的相关证明与计算 | 46 | evidence | null | hidden_apollonius_circle 46 | null 46 |  |
| mt:规律探究 | 45 | fixed | null | linear_function_extremum 45 | null 45 |  |
| mt:阴影部分面积的计算 | 44 | evidence | null | inverse_variation_area 44 | null 42、hand_in_hand 2 |  |
| mt:几何图形的折叠与动点问题 | 40 | evidence | null | hand_in_hand 40 | null 40 |  |
| mt:锐角三角函数的实际应用 | 40 | fixed | null | linear_function_extremum 40 | null 40 |  |
| mt:化简与求值 | 36 | fixed | null | linear_function_extremum 36 | null 36 |  |
| mt:平行四边形的存在性问题 | 36 | fixed | 含「抛物线|二次函数」→ quadratic_geometric_synthesis；否则 null | quadratic_geometric_synthesis 36 | quadratic_geometric_synthesis 36 |  |
| mt:二次函数与角问题 | 36 | evidence | 含「抛物线|二次函数」→ quadratic_geometric_synthesis；否则 null | three_equal_angles 36 | quadratic_geometric_synthesis 36 | 抛物线背景归二次函数几何综合；解答明确用一线三等角/K字的归一线三等角 |
| mt:等腰三角形存在性问题 | 34 | fixed | 含「抛物线|二次函数」→ quadratic_geometric_synthesis；否则 null | quadratic_geometric_synthesis 34 | quadratic_geometric_synthesis 28、null 6 |  |
| mt:整体思想应用 | 32 | fixed | null | linear_function_extremum 32 | null 32 |  |
| mt:共顶点模型的破解问题 | 32 | fixed | hand_in_hand | hand_in_hand 32 | hand_in_hand 32 |  |
| mt:函数与面积问题 | 30 | fixed | 含「反比例|双曲线」→ inverse_variation_area；含「抛物线|二次函数」→ quadratic_geometric_synthesis；否则 null | inverse_variation_area 30 | quadratic_geometric_synthesis 24、null 6 | 反比例背景归反比例面积，抛物线背景归二次函数几何综合 |
| mt:二次函数基本性质探究 | 28 | fixed | null | quadratic_geometric_synthesis 28 | null 28 |  |
| mt:特殊平行四边形的存在性问题 | 28 | fixed | 含「抛物线|二次函数」→ quadratic_geometric_synthesis；否则 null | quadratic_geometric_synthesis 28 | quadratic_geometric_synthesis 28 |  |
| mt:一元二次方程的整数根问题 | 24 | fixed | null | quadratic_geometric_synthesis 24 | null 24 |  |
| mt:相似三角形存在性问题 | 24 | fixed | 含「抛物线|二次函数」→ quadratic_geometric_synthesis；否则 null | three_equal_angles 24 | quadratic_geometric_synthesis 24 |  |
| mt:函数图像的分析与判断 | 22 | fixed | null | linear_function_extremum 22 | null 22 |  |
| mt:对角互补模型 | 22 | fixed | opposite_supplementary | opposite_supplementary 22 | opposite_supplementary 22 |  |
| mt:二次函数与方程不等式的关系 | 20 | fixed | null | quadratic_geometric_synthesis 20 | null 20 |  |
| mt:直角三角形存在性问题 | 20 | fixed | 含「抛物线|二次函数」→ quadratic_geometric_synthesis；否则 null | quadratic_geometric_synthesis 20 | quadratic_geometric_synthesis 20 |  |
| mt:函数与线段问题 | 20 | fixed | 含「抛物线|二次函数」→ quadratic_geometric_synthesis；否则 null | quadratic_geometric_synthesis 20 | quadratic_geometric_synthesis 20 |  |
| mt:函数与圆问题 | 20 | evidence | null | hidden_apollonius_circle 20 | null 20 |  |
| mt:二次函数与最短路径问题 | 16 | evidence | linear_function_extremum | linear_function_extremum 16 | linear_function_extremum 16 | 将军饮马为主；PA+kPB、费马点等以证据为准 |
| mt:半角模型 | 16 | fixed | half_angle | half_angle 16 | half_angle 16 |  |
| mt:正多边形中的隐形旋转问题 | 12 | evidence | hand_in_hand | midpoint_four 12 | hand_in_hand 12 |  |

## 模型合并（标签层）

- `model_three_perpendicular` → `model_three_equal_angles`：三垂直即“一线三直角”，是一线三等角的特例。
- `model_midpoint_rotation` → `model_midpoint_four`：“倍长中线”同时出现在两者定义中，中点四大模型是全集。

`models.json` 不改动，下游引擎照常读取；切换下游时再决定是否在 models.json 中删除别名模型。
