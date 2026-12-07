# WP6 第二阶段附带：可疑模型标签（50 道）

这些题有 model_id，但题干和解答中都找不到该模型的结构线索（见 wp6b_relabel_skills.py 的 MODEL_CUE），因此**没有追加模型子技能**；model_id 本身未改动（属 WP6 第一阶段，改动需人工确认）。结论栏填：保留 / 改为某模型 / 置空。

| # | id | 当前模型 | 标签来源 | 题干开头 | 结论 |
|---|---|---|---|---|---|
| 1 | `mother_hb_p204` | model_midpoint_four | evidence_rule | 【考试原型题】(北师版九下7、习题5改编)如图.在 AABC中.ADIBC.BE=AE=AC=1O-COS C 日码学髓题 tan B=   | |
| 2 | `sliced_10yr_p166_q8_sub2` | model_inverse_variation_area | topic_rule | 8．（2022•门头沟区一模）如图，在平面直角坐标系xOy 中，点A（1，4），B（3，m）． [图]  【第(2)问变式探究】如果点A、B | |
| 3 | `sliced_10yr_p409_q1_sub1` | model_inverse_variation_area | evidence_rule | 1．（2025•北京）如图，在平面直角坐标系xOy 中，A，B 分别是横、纵轴正半轴上的动点，四边形OACB 是矩形，函数y[图]（x＞0） | |
| 4 | `sliced_10yr_p409_q1_sub3` | model_inverse_variation_area | evidence_rule | 1．（2025•北京）如图，在平面直角坐标系xOy 中，A，B 分别是横、纵轴正半轴上的动点，四边形OACB 是矩形，函数y[图]（x＞0） | |
| 5 | `sliced_bjmid_dc_hw_q28` | model_hidden_apollonius_circle | curated | [图] [图]  【北京名校原题】在平面直角坐标系 中， 的半径为1，点A在 上，点P在 内，给出如下定义：过点P作x轴的垂线交 与点B（点 | |
| 6 | `sliced_bjmid_hd_bdfz_q28` | model_hidden_apollonius_circle | curated | [图]  【北京名校原题】在平面直角坐标系 中，点 ，点 为定点，对于点作如下变换，将点绕点 逆时针旋转 得到点 ，再 28. 将点 绕点  | |
| 7 | `sliced_bjmid_hd_zgc_q28` | model_hidden_apollonius_circle | curated | [图] [图]  【北京名校原题】定义：在平面直角坐标系 中，对于 内的一点，若在 外存在点 ，使得 ，则称点为 的“内半 点”． （1 ） | |
| 8 | `sliced_bjzk_2017_q24` | model_hidden_apollonius_circle | curated | （5分）如图，AB是⊙O的一条弦，E是AB的中点，过点E作EC⊥OA于点C，过点B作⊙O的切线交CE的延长线于点D． （1）求证：DB=DE | |
| 9 | `sliced_bjzk_2018_q22` | model_hidden_apollonius_circle | curated | 如图，[图]是[图]的直径，过[图]外一点[图]作[图]的两条切线[图]，[图]，切点分别为[图]，[图]，连接[图]，[图]． （1）求证 | |
| 10 | `sliced_bjzk_2019_q22` | model_hidden_apollonius_circle | curated | 在平面内，给定不在同一直线上的点A，B，C，如图所示.点O到点A，B，C的距离均等于a（a为常数），到点O的距离等于a的所有点组成图形G，[ | |
| 11 | `sliced_bjzk_2019_q28` | model_hidden_apollonius_circle | curated | 在[图]中，[图]，[图]分别是[图]两边的中点，如果[图]上的所有点都在[图]的内部或边上，则称[图]为△ABC的中内弧．例如，下图中[图 | |
| 12 | `sliced_bjzk_2022_q24` | model_hidden_apollonius_circle | curated | 如图，[图]是[图]的直径，[图]是[图]的一条弦，[图]连接[图] [图] （1）求证：[图] （2）连接[图],过点[图]作[图]交[图 | |
| 13 | `sliced_bjzk_2023_q24` | model_hidden_apollonius_circle | curated | 如图，圆内接四边形[图]的对角线[图]，[图]交于点[图]，[图]平分[图]，[图]． [图] （1）求证[图]平分[图]，并求[图]的大小 | |
| 14 | `sliced_bjzk_2024_q24` | model_hidden_apollonius_circle | curated | 如图，[图]是[图]的直径，点[图]，[图]在[图]上，[图]平分[图]. [图] （1）求证：[图]； （2）延长[图]交[图]于点[图] | |
| 15 | `sliced_micro_algebra_01` | model_quadratic_geometric_synthesis | curated | 【限时 60 秒最优解法辨析】对于方程 $(2x-3)^2 = 5(2x-3)$，请在 1 分钟内指出求解该方程的最优解法，并写出选择该法的 | |
| 16 | `sliced_micro_algebra_02` | model_quadratic_geometric_synthesis | curated | 【限时 60 秒最优解法辨析】对于方程 $3(x-1)^2 - 12 = 0$，请在 1 分钟内选择最优解法并简述触发特征词（不要求解出最终 | |
| 17 | `sliced_micro_algebra_03` | model_quadratic_geometric_synthesis | curated | 【限时 60 秒最优解法辨析】对于方程 $x^2 - 7x + 12 = 0$，请在 1 分钟内指出耗时最短的解法，写出其因式分解的常数拆分 | |
| 18 | `sliced_micro_algebra_04` | model_quadratic_geometric_synthesis | curated | 【限时 60 秒最优解法辨析】对于方程 $x^2 - 6x - 1 = 0$，若常数项不能通过有理数十字相乘拆分，请在 1 分钟内指出最佳有 | |
| 19 | `sliced_micro_algebra_05` | model_quadratic_geometric_synthesis | curated | 【限时 60 秒最优解法辨析】对于方程 $2x^2 + 5x - 4 = 0$，请在 1 分钟内判断最优解法，并说明为何不宜选用配方法和十字 | |
| 20 | `sliced_micro_algebra_06` | model_quadratic_geometric_synthesis | curated | 【限时 60 秒最优解法辨析】对于方程 $(3x+1)^2 = (x-2)^2$，请在 1 分钟内选择能够完全避免二次展开的最优解法，写出其 | |
| 21 | `sliced_q20_step1_expand_sign_error` | model_quadratic_geometric_synthesis | curated | 【限时 60 秒代数符号运算纠偏】 在计算关于 $x$ 的一元二次方程 $x^2 - (2m+1)x + (m^2 + 2m) = 0$ 的 | |
| 22 | `sliced_q20_step2_discriminant_identity` | model_quadratic_geometric_synthesis | curated | 已知关于 $x$ 的一元二次方程 $x^2 - (2m-1)x + m^2 - m - 2 = 0$。 (1) 求证：无论 $m$ 取何实数 | |
| 23 | `sliced_q20_step3_discriminant_complete_square` | model_quadratic_geometric_synthesis | curated | 已知关于 $x$ 的一元二次方程 $x^2 - (m+2)x + 2m - 1 = 0$。 (1) 求该方程根的判别式 $\Delta$（用 | |
| 24 | `sliced_q20_step4_vieta_negative_roots_system` | model_quadratic_geometric_synthesis | curated | 已知关于 $x$ 的一元二次方程 $x^2 - 2(m-1)x + m^2 - 2m - 3 = 0$ 有两个不相等的实数根 $x_1, x | |
| 25 | `sliced_rj_11_6a_t4_e4` | model_figure8_dart | curated | （江苏镇江·八年级统考期中）在社会实践手工课上，小茗同学设计了一个形状如图所示的零件，如果$\angle A=52^{\circ},\ang | |
| 26 | `sliced_rj_11_6a_t4_v4_2` | model_figure8_dart | curated | （全国·八年级假期作业）如图所示，已知四边形$ABDC$，求证$\angle BDC=\angle A+\angle B+\angle C$ | |
| 27 | `sliced_rj_12_3a_t6_v6_1` | model_intercept_extend | curated | （江苏·八年级假期作业）如图，△ABC中，∠B=2∠A，∠ACB的平分线CD交AB于点D，已知AC=16，BC=9，则BD的长为（　　　）  | |
| 28 | `sliced_rj_12_3a_t9_e9` | model_half_angle | curated | （四川达州·八年级统考期末）（1）如图①，在四边形$ABCD$中，$AB=AD，\angle B=\angle D=90^{\circ}$， | |
| 29 | `sliced_rj_12_3a_t9_v9_1` | model_half_angle | curated | （浙江·八年级假期作业）如图，在$Rt\triangle ABC$中，$AB=AC$，$\angle ABC=\angle ACB=45^{ | |
| 30 | `sliced_rj_16_3b_t8_e8` | model_midpoint_four | curated | （江苏·泰州市姜堰区第四中学八年级）已知：如图△ABC中，AB=AC，AD和BE是高，它们交于点H，且AE=BE．求证： [图] (1)△A | |
| 31 | `sliced_rj_16_3b_t8_v8_1` | model_midpoint_four | curated | （全国·八年级专题练习）如图，△ABC中，AD是∠BAC的平分线，DE⊥AB，DF⊥AC，E、F为垂足，连接EF交AD于G，试判断AD与EF | |
| 32 | `sliced_rj_16_3b_t8_v8_2` | model_midpoint_four | curated | （北京·垂杨柳中学八年级期中）如图，在△ABC中，AB＝AC，其中AD，BE都是△ABC的高．求证：∠BAD＝∠CAD＝∠EBC． [图] | |
| 33 | `sliced_rj_27_8a_t7_v7_2` | model_hand_in_hand | curated | （炎陵县期末）如图，以[图]的两边[图]、[图]分别向外作等边[图]和等边[图]，[图]与[图]交于点[图]，已知[图]，[图]，[图]．  | |
| 34 | `sliced_rj_27_8a_t7_v7_3` | model_hand_in_hand | curated | （栖霞市期末）如图，正方形ABCD，对角线AC，BD相交于O，Q为线段DB上的一点，[图]，点M、N分别在直线BC、DC上． [图] （1） | |
| 35 | `sliced_rj_27_8a_t8_v8_3` | model_three_equal_angles | curated | （椒江区校级月考）【推理】 如图1，在正方形ABCD中，点E是CD上一动点，将正方形沿着BE折叠，点C落在点F处，连结BE，CF，延长CF交 | |
| 36 | `sliced_t10_ex17_sub1` | model_hidden_apollonius_circle | evidence_rule | 8．（重庆模拟）如图，正方形ABCD的对角线AC，BD交于点O，以正方形的边长BC为斜边在正方形内作Rt△BEC，∠BEC＝90°． [图] | |
| 37 | `sliced_t16_ex5_sub1` | model_linear_function_extremum | topic_rule | 1．（湖北南漳县模拟）在平面直角坐标系xOy中，矩形OABC的顶点A，C的坐标分别为（0，3），（2，0），顶点为M的抛物线y＝﹣x^{2} | |
| 38 | `sliced_t16_ex5_sub3` | model_linear_function_extremum | topic_rule | 1．（湖北南漳县模拟）在平面直角坐标系xOy中，矩形OABC的顶点A，C的坐标分别为（0，3），（2，0），顶点为M的抛物线y＝﹣x^{2} | |
| 39 | `sliced_t16_ex6_sub1` | model_linear_function_extremum | topic_rule | 2. （江苏省江阴市模拟）如图，菱形ABCD的对角线AC，BD交于点O，AB＝4．BD＝5．点P是线段AO上一动点（不与A，O重合）．点E与 | |
| 40 | `sliced_t16_m274_sub1` | model_linear_function_extremum | topic_rule | 如图，抛物线y$=−\frac{1}{2}$x^{2}+bx+c与x轴交于A、B两点，与y轴交于点C，直线y$=−\frac{1}{2}$x | |
| 41 | `sliced_t16_m274_sub2` | model_linear_function_extremum | topic_rule | 如图，抛物线y$=−\frac{1}{2}$x^{2}+bx+c与x轴交于A、B两点，与y轴交于点C，直线y$=−\frac{1}{2}$x | |
| 42 | `sliced_t17_ex2_single` | model_hand_in_hand | topic_rule | 1．（广东省连州市模拟）如图，在正方形ABCD中，点E是BC上的一点，点F是CD延长线上的一点，且BE＝DF，连接AE、AF、EF．求证：△ | |
| 43 | `sliced_t17_ex3_single` | model_hand_in_hand | topic_rule | 2. （福建泉州模拟）如图，在正方形ABCD中，E是AB上一点，F是AD延长线上一点，且FD＝BE，连接CE，CF．求证：CE＝CF． [图 | |
| 44 | `sliced_t17_m279_sub2` | model_hand_in_hand | topic_rule | 如图，在正方形ABCD外取一点E，连接DE，AE，CE，过点D作DE的垂线交AE于点P，若DE＝DP＝1，PC$=\sqrt{6}$．下列结 | |
| 45 | `sliced_t17_m279_sub3` | model_hand_in_hand | topic_rule | 如图，在正方形ABCD外取一点E，连接DE，AE，CE，过点D作DE的垂线交AE于点P，若DE＝DP＝1，PC$=\sqrt{6}$．下列结 | |
| 46 | `sliced_t19_ex2_sub3` | model_opposite_supplementary | topic_rule | 1．（浙江稠州二模）特例感知  【第(3)问综合拓展】如图3，已知在△ABC中，∠BAC＝120°，AB＝AC＝4，取BC边上中点D，连接A | |
| 47 | `sliced_t19_ex4_sub3` | model_opposite_supplementary | topic_rule | 3．（四川成都模拟）如图，矩形ABCD中，AB＝4，BC＝6，E为线段AD上一动点，连接CE，过点B作BF⊥CE，交射线CD于点F，垂足为P | |
| 48 | `sliced_t19_ex5_sub1` | model_opposite_supplementary | topic_rule | 4．（山东济宁三模）我们定义：有一组邻角相等的凸四边形叫做“等邻角四边形”  【第(1)问基础铺垫】概念理解： [图] 请你根据上述定义举一 | |
| 49 | `sliced_t19_ex5_sub2` | model_opposite_supplementary | topic_rule | 4．（山东济宁三模）我们定义：有一组邻角相等的凸四边形叫做“等邻角四边形” [图]  【第(2)问变式探究】问题探究； 如图1，在等邻角四边 | |
| 50 | `sliced_t19_ex5_sub3` | model_opposite_supplementary | topic_rule | 4．（山东济宁三模）我们定义：有一组邻角相等的凸四边形叫做“等邻角四边形”  【第(3)问综合拓展】应用拓展； 如图2，在Rt△ABC与Rt | |
