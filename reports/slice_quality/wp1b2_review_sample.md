# WP1b 第二批人工抽检单（21 条，每个新模型最多 3 条；随机种子 20261121）

逐条核对：①题目确属所标模型（重点！第二批的题型与模型不是一一对应）；②题干完整、公式与图正确、没有混入答案或讲解；③“仅答案”的条目答案是否对应本题。结论栏填 ✅ / ❌。

## 1. `sliced_rj_12_3b_t4_v4_1` → `model_angle_bisector`

- 来源：12.3 角的平分线的性质【七大题型】（人教版）（教师版）.docx · 角平分线的性质与全等 · 变式4-1
- 解答来源：题型文档内联
- 结论：

**题干**

> （金平区校级月考）已知：如图1，四边形ABCD中，AC平分∠BAD，∠B和∠D都是直角．
> （1）求证：BC＝CD．
> （2）若将原题中的已知条件“∠B和∠D都是直角”放宽为“∠B和∠D互为补角”，其余条件不变，如图2，猜想：BC边和邻边CD的长度是否一定相等？请证明你的结论．
> ![题目配图](../../data/figures/renjiao/12_3b/rId34.png)

**解答（前 1000 字）**

> 【分析】（1）根据角平分线上的点到角的两边的距离相等可得BC＝CD；
> （2）过点C作CE⊥AD于E，作CF⊥AB于F，根据等角的补角相等求出∠D＝∠CBF，根据角平分线上的点到角的两边的距离相等可得CD＝CF，然后利用“角角边”证明△BCF和△DCE全等，根据全等三角形对应边相等证明即可．
> 【解答】（1）证明：∵∠D＝∠B＝90°，
> ∴CD⊥AD，CB⊥AB，
> ∵AC平分∠BAD，
> ∴BC＝CD；
> （2）解：一定相等．
> 证明：如图，过点C作CE⊥AD于E，作CF⊥AB于F，
> ∴∠CBF与∠ABC互补．
> ∵∠B和∠D都是直角，互为补角，
> ∴∠D＝∠CBF，
> 又∵AC是∠BAD的平分线，
> ∴CE＝CF，
> 在Rt△BCF与Rt△DCE中，$\begin{cases}\begin{matrix}\angle D=\angle CBF\\\angle DEC=\angle CFB\\CE=CF\end{matrix}\end{cases}$，
> ∴Rt△BCF≌Rt△DCE（AAS），
> ∴BC＝CD．
> ![题目配图](../../data/figures/renjiao/12_3b/rId35.png)

## 2. `sliced_rj_13_10a_t8_v8_1` → `model_angle_bisector`

- 来源：13.10 轴对称章末十大题型总结（拔尖篇）（人教版）（教师版）.docx · 角平分线的综合应用 · 变式8-1
- 解答来源：题型文档内联
- 结论：

**题干**

> （湖北武汉·八年级校考阶段练习）已知：$\angle AOB=60^{\circ}$，小新在学习了角平分钱的知识后，做了一个夹角为120°（即$\angle DPE=120^{\circ}$）的角尺来作$\angle AOB$的角平分线．
> (1)如图1，他先在边OA和OB上分别取$OD=OE$，再移动角尺使$PD=PE$，然后他就说射线OP是$\angle AOB$的角平分线．试根据小新的做法证明射线OP是$\angle AOB$的角平分线；
> (2)如图2，将角尺绕点P旋转了一定的角度后，$OD\ne OE$，但仍然出现了$PD=PE$，此时OP是$\angle AOB$的角平分线吗？如果是，请说明理由．
> (3)如图3，在（2）的基础上，若角尺旋转后恰好使得$DP\parallel OB$，请判断线段OD与OE的数量关系，并说明理由．
> ![题目配图](../../data/figures/renjiao/13_10a/rId121.png)

**解答（前 1000 字）**

> 【答案】(1)见解析
> (2)是，理由见解析
> (3)$OE=2OD$，理由见解析
> 【分析】（1）根据$SSS$证明$ΔOPD\cong ΔOPE(SSS)$，可得结论．
> （2）过点$P$作$PH\perp OA$于$H$，$PK\perp OB$于$K$．证明$ΔDPH\cong ΔEPK(AAS)$，可得结论．
> （3）结论：$OE=2OD$． $OB$上取一点$T$，使得$OT=OD$，连接$PT$．想办法证明$PT=OT$，$PT=TE$，可得结论．
> 【详解】（1）解：证明：如图1中，
> ![题目配图](../../data/figures/renjiao/13_10a/rId122.png)
> 在$ΔOPD$和$ΔOPE$中，
> $\left\{ \begin{array}{l}OD=OE\\PD=PE\\OP=OP\end{array}\right$，
> $\therefore ΔOPD\cong ΔOPE(SSS)$，
> $\therefore \angle POD=\angle POE$．
> （2）解：结论正确．
> 理由：如图2中，过点$P$作$PH\perp OA$于$H$，$PK\perp OB$于$K$．
> ![题目配图](../../data/figures/renjiao/13_10a/rId123.png)
> $\because \angle PHO=\angle PKB=90^{\circ}$，$\angle AOB=60^{\circ}$，
> $\therefore \angle HPK=120^{\circ}$，
> $\because \angle DPE=\angle HPK=120^{\circ}$，
> $\therefore \angle DPH=\angle EPK$，
> 在$ΔOPH$和$ΔOPK$中，
> $\left\{ \begin{array}{l}\angle PHO=\angle PKB=90^{\circ}\\\angle DPH=\angle EPK\\PD=PE\end{array}\right$，
> $\therefore ΔDPH\cong ΔEPK(AAS)$，
> $\therefore PH=PK$，
> 则$OP$是$\angle AOB$的角平分线；
> （3）解：结论：$OE=2OD$．
> 理由：如图3中，在$OB$上取一点$T$，使得$O

## 3. `sliced_rj_13_5a_t3_e3` → `model_angle_bisector`

- 来源：13.5 角平分线的判定与性质【八大题型】（人教版）（教师版）.docx · 利用角平分线的性质证明 · 例3
- 解答来源：题型文档内联
- 结论：

**题干**

> （四川绵阳·八年级校考期中）如图，已知$\angle C=60^{\circ}$，$AE,BD$是$\triangle ABC$的角平分线，且交于点P．
> (1)直接写出$\angle DPE=$___________°；
> ![题目配图](../../data/figures/renjiao/13_5a/rId23.png)
> (2)求证：$PD=PE$；
> (3)探究$AB、AD、BE$的数量关系．

**解答（前 1000 字）**

> 【答案】(1)$120$
> (2)见解析
> (3)$AB=AD+BE$
> 【分析】（1）根据角平分线平分线以及三角形的内角和定理，求出$\angle APB$的度数，对顶角相等，即可得到$\angle DPE$的度数；
> （2）过点$P$作$PF\perp AB,PG\perp AC,PH\perp BC$，证明$\triangle PGD$≌$\triangle PHE$，即可得证；
> （3）在$AB$上截取$BM=BE$，证明$\triangle BPM$≌$\triangle BPE$，$\triangle APM$≌$\triangle APD$即可得出结论．
> 【详解】（1）解：∵$\angle C=60^{\circ}$，
> ∴$\angle ABC+\angle CAB=180^{\circ}-\angle C=120^{\circ}$，
> ∵$AE,BD$是$\triangle ABC$的角平分线，
> ∴$\angle PAB=\frac{1}{2}\angle CAB,\angle PBA=\frac{1}{2}\angle CBA$，
> ∴$\angle PAB+\angle PBA=\frac{1}{2}\angle CAB+\frac{1}{2}\angle CBA=60^{\circ}$，
> ∴$\angle APB=180^{\circ}-\left( \angle PAB+\angle PBA\right)=120^{\circ}$，
> ∴$\angle DPE=\angle APB=120^{\circ}$；
> 故答案为：$120$；
> （2）证明：过点$P$作$PF\perp AB,PG\perp AC,PH\perp BC$，
> ![题目配图](../../data/figures/renjiao/13_5a/rId24.png)
> 则：$\angle PGD=\angle PGC=\angle PHE=90^{\circ}$，
> ∵$AE,BD$是$\triangle ABC$的角平分线，且交于点P，
> ∴$PG=PF=PH$，
> ∵$\angle C+\angle PGC+\angle PHC+\angle GPH=180^{\circ}$，
> ∴$\angle GPH=120^{\circ}$，
> ∵$\angle DPE=120^{\circ}$，
> ∴$\angl

## 4. `sliced_mc_hbg_v3_1` → `model_apollonius_circle`

- 来源：胡不归-阿氏圆问题-5.31.docx · 阿氏圆问题 · 变式训练3-1
- 解答来源：answer_key
- 结论：

**题干**

> 如图1，抛物线y=ax^{2}﹣6ax+6（a≠0）与x轴交于点A（8，0），与y轴交于点B，在x轴上有一动点E（m，0）（0＜m＜8），过点E作x轴的垂线交直线AB于点N，交抛物线于点P，过点P作PM⊥AB于点M．
> ![题目配图](../../data/figures/mcoll/hbg/rId146.png)
> （1）分别求出直线AB和抛物线的函数表达式．
> （2）设△PMN的面积为S_{1}，△AEN的面积为S_{2}，若S_{1}：S_{2}=36：25，求m的值．
> （3）如图2，在（2）条件下，将线段OE绕点O逆时针旋转得到OE′，旋转角为α（0°＜α＜90°），连接E′A、E′B．
> ①在x轴上找一点Q，使△OQE′∽△OE′A，求出Q点坐标．②求BE′+![公式](../../data/figures/mcoll/hbg/rId147.png)AE′的最小值.

**解答（前 1000 字）**

> 【答案】解：（1）把点A（8，0）代入抛物线y=ax^{2}﹣6ax+6，得64a﹣48a+6=0，∴a=﹣![公式](../../data/figures/mcoll/hbg/rId215.png)，      ∴y=﹣![公式](../../data/figures/mcoll/hbg/rId215.png)x^{2}+![公式](../../data/figures/mcoll/hbg/rId218.png)x+6与y轴交点，令x=0，得y=6，∴B（0，6）．设AB为y=kx+b，将A（8，0），B（0，6）代入得，              ∴![公式](../../data/figures/mcoll/hbg/rId220.png)，解得：![公式](../../data/figures/mcoll/hbg/rId222.png)，∴直线AB的解析式为y=﹣![公式](../../data/figures/mcoll/hbg/rId224.png)x+6，              （2）∵E（m，0），∴N（m，﹣![公式](../../data/figures/mcoll/hbg/rId224.png)m+6），    P（m，﹣![公式](../../data/figures/mcoll/hbg/rId215.png)m^{2}+![公式](../../data/figures/mcoll/hbg/rId228.png)m+6）．∵PE∥OB，         ∴△ANE∽△ABO，∴![公式](../../data/figures/mcoll/hbg/rId230.png)，           ∴![公式](../../data/figures/mcoll/hbg/rId232.png)，解得：AN=![公式](../../data/figures/mcoll/hbg/rId234.png)，       ∵PM⊥AB，∴∠PMN=∠NEA=90°．又∵∠PNM=∠ANE，∴△NMP∽△NEA．∵![公式](../../data/figures/mcoll/hbg/rId236.png)，     ∴![公式](../../data/figures/mcoll/hbg/rId238.png)，∴PM=![公式](../../data/figur

## 5. `sliced_mc_hbg_e3_1` → `model_apollonius_circle`

- 来源：胡不归-阿氏圆问题-5.31.docx · 阿氏圆问题 · 典型例题3-1
- 解答来源：inline
- 结论：

**题干**

> 如图，Rt△ABC中，∠ACB=90°，AC=3，BC=4，D为直角边AC上一
> 点，且CD=2，将CD绕着点C顺时针旋转α（0＜α＜90°），D'为
> 点D的对应点，连接AD'和BD'，则AD'+![公式](../../data/figures/mcoll/hbg/rId125.png)BD'的最小值是________.
> ![题目配图](../../data/figures/mcoll/hbg/rId126.png)

**解答（前 1000 字）**

> 【分析】D'在以C为圆心，半径为2的圆弧上运动，△CD'B中，CD'=![公式](../../data/figures/mcoll/hbg/rId128.png)BC，据此在CB上截取CF=![公式](../../data/figures/mcoll/hbg/rId128.png)CD'=1，构造△CFD'∽△CD'B，将![公式](../../data/figures/mcoll/hbg/rId125.png)BD'转化为D'F，即求AD'+D'F的最小值，A、D'、F共线时其值最小，由勾股定理易求该值.
> 【解答】在线段CB上截取CF=![公式](../../data/figures/mcoll/hbg/rId128.png)CD'=1，∴![公式](../../data/figures/mcoll/hbg/rId133.png)，又
> ∵∠FCD'=∠D'CB，
> ∴△CFD'∽△CD'B，∴![公式](../../data/figures/mcoll/hbg/rId135.png),即D'F=![公式](../../data/figures/mcoll/hbg/rId125.png)BD'，要使
> AD'+![公式](../../data/figures/mcoll/hbg/rId125.png)BD'最小，则需AD'+D'F最小，此时A、D'、F
> 三点共线，AD'+D'F的最小值即为AF长，在Rt△ACF中，
> AF=![公式](../../data/figures/mcoll/hbg/rId139.png)=![公式](../../data/figures/mcoll/hbg/rId141.png)=![公式](../../data/figures/mcoll/hbg/rId143.png)，
> 即AD'+![公式](../../data/figures/mcoll/hbg/rId125.png)BD'的最小值是![公式](../../data/figures/mcoll/hbg/rId143.png).

## 6. `sliced_mc_hbg_v3_2` → `model_apollonius_circle`

- 来源：胡不归-阿氏圆问题-5.31.docx · 阿氏圆问题 · 变式训练3-2
- 解答来源：answer_key
- 结论：

**题干**

> 在平面直角坐标系中，A（2，0），B（4，0），C（0，4），D（3，2），P是△AOC外部的第一象限内一动点，且∠CPA﹦135°，则2PD﹢PB的最小值是           ．
> ![题目配图](../../data/figures/mcoll/hbg/rId148.png)

**解答（前 1000 字）**

> 【答案】4![公式](../../data/figures/mcoll/hbg/rId267.png).提示：2PD﹢PB=2（PD +![公式](../../data/figures/mcoll/hbg/rId269.png)PB），即求PD +![公式](../../data/figures/mcoll/hbg/rId269.png)PB的最小值； 如图，由∠CPA﹦135°知，点P在以O为圆心，OA长为半径的劣弧AC上运动，取OA的中点M，易知△OMP∽△OPB，则PM=![公式](../../data/figures/mcoll/hbg/rId269.png)PB，则PD +![公式](../../data/figures/mcoll/hbg/rId269.png)PB =PD +PM，当点P为DM与弧AC的交点时，PD+PM取得最小值，即为DM长，由两点之间距离公式易得DM=2![公式](../../data/figures/mcoll/hbg/rId267.png).

## 7. `sliced_rj_24_1a_t9_v9_1` → `model_arrow_heart`

- 来源：24.1 圆的基本认识【九大题型】（人教版）（教师版）.docx · 求一点到圆上点的距离的最值 · 变式9-1
- 解答来源：题型文档内联
- 结论：

**题干**

> （河南新乡·九年级统考期末）如图，在$Rt\triangle ABC$中，$\angle ACB=90^{\circ}$，$AC=BC=2\sqrt{2}$，点$D$为$AB$的中点，点$P$在$AC$上，且$CP=1$，将$CP$绕点$C$在平面内旋转，点$P$的对应点为点$Q$，连接$DQ$．则$DQ$的长度的取值范围是           ．
> ![题目配图](../../data/figures/renjiao/24_1a/rId41.png)

**解答（前 1000 字）**

> 【答案】$1\le DQ\le 3$
> 【分析】以点$C$为圆心，$CP$为半径作圆，连接$CD$并延长，交$⊙C$于点${Q}^{'}$和$Q$，根据题意可得$AB=4$，$CD\perp AB$，$CD=AD=2$，根据分析图中$DQ$为最大值，$D{Q}^{'}$为最小值．
> 【详解】解：如图，以点$C$为圆心，$CP$为半径作圆，连接$CD$并延长，交$⊙C$于点${Q}^{'}$和$Q$，
> ∵$\angle ACB=90^{\circ}$，$AC=BC=2\sqrt{2}$，
> ∴$AB=\sqrt{A{C}^{2}+B{C}^{2}}=\sqrt{{\left( 2\sqrt{2}\right)}^{2}+{\left( 2\sqrt{2}\right)}^{2}}=4$，
> ∵点$D$为$AB$的中点，
> ∴$CD\perp AB$，$CD=AD=\frac{1}{2}AB=2$，
> ∵将$CP$绕点$C$在平面内旋转，点$P$的对应点为点$Q$，$CP=1$，
> ∴点$Q$在以点$C$为圆心，$CP$为半径的圆上，
> ∵$\angle CDA=90^{\circ}$，
> ∴点$C$、$D$、$Q$三点共线，
> 由图可知，$Q$可能在线段$CD$上，
> 此时，$DQ$取得最小值：$D{Q}^{'}=CD-C{Q}^{'}=CD-CP=2-1=1$，
> 也可能在$CD$延长线上，
> 此时，$DQ$取得最大值：$DQ=CD+CQ=CD+CP=2+1=3$，
> ∴$DQ$的长度的取值范围是$1\le DQ\le 3$．
> 故答案：$1\le DQ\le 3$．
> ![题目配图](../../data/figures/renjiao/24_1a/rId42.png)
> 【点睛】本题考查勾股定理、旋转的性质、等腰三角形三线合一的性质．分析出当$\angle CDA=90^{\circ}$时，点$Q$有两种情况并找出$DQ$的最大值与最小值是解题的关键．

## 8. `sliced_rj_24_1a_t9_e9` → `model_arrow_heart`

- 来源：24.1 圆的基本认识【九大题型】（人教版）（教师版）.docx · 求一点到圆上点的距离的最值 · 例9
- 解答来源：题型文档内联
- 结论：

**题干**

> （山东泰安·九年级校考期末）如图，$⊙M$的半径为4，圆心$M$的坐标为$(6，8)$，点P是$⊙M$上的任意一点，$PA\perp PB$，且$PA$、$PB$与$x$轴分别交于$A$、$B$两点，若点$A$、点$B$关于原点$O$对称，则$AB$的最大值为（　　）
> ![题目配图](../../data/figures/renjiao/24_1a/rId39.png)
> A．13 B．14 C．12 D．28

**解答（前 1000 字）**

> 【答案】D
> 【分析】由$Rt\triangle APB$中$AB=2OP$知要使$AB$取得最大值，则$PO$需取得最大值，连接$OM$，并延长交$⊙M$于点${P}^{'}$，当点$P$位于${P}^{'}$位置时，$O{P}^{'}$取得最大值，据此求解可得．
> 【详解】解：连接$PO$，
> ∵$PA\perp PB$，
> ∴$\angle APB=90^{\circ}$，
> ∵点 $A$、点$B$关于原点$O$对称，
> ∴$AO=BO$，
> ∴$AB=2PO$，
> 若要使$AB$取得最大值，则$PO$需取得最大值，
> 连接$OM$，并延长交$⊙M$于点${P}^{'}$，当点$P$位于${P}^{'}$位置时，$O{P}^{'}$取得最大值，
> 过点$M$作$MQ\perp x$轴于点$Q$，
> ![题目配图](../../data/figures/renjiao/24_1a/rId40.png)
> 则$OQ=6$、$MQ=8$，
> ∴$OM=10$，
> 又∵$M{P}^{'}=r=4$，
> ∴$O{P}^{'}=MO+M{P}^{'}=10+4=14$，
> ∴$AB=2O{P}^{'}=2\times 14=28$；
> 故选：D．
> 【点睛】本题主要考查点与圆的位置关系，解题的关键是根据直角三角形斜边上的中线等于斜边的一半得出$AB$取得最小值时点$P$的位置．

## 9. `sliced_rj_24_14a_t4_v4_3` → `model_arrow_heart`

- 来源：24.14 圆章末十大题型总结（拔尖篇）（人教版）（教师版）.docx · 由点与圆的位置关系求求最值 · 变式4-3
- 解答来源：题型文档内联
- 结论：

**题干**

> （河南驻马店·九年级平舆县第二初级中学校考期末）如图，$Rt\triangle ABC$中，$AB\perp BC,AB=6,BC=4,P$是$\triangle ABC$内部的一个动点，且满足$\angle PAB=\angle PBC,$则线段$CP$的最小值为                       ．
> ![题目配图](../../data/figures/renjiao/24_14a/rId39.png)

**解答（前 1000 字）**

> 【答案】2
> 【分析】首先证明点P在以AB为直径的⊙O上，当O、P、C共线时PC最小，利用勾股定理求出OC即可解决问题．
> 【详解】解：
> ![题目配图](../../data/figures/renjiao/24_14a/rId40.png)
> ∵AB⊥BC，
> ∴∠ABP＋∠PBC＝90°，
> ∵∠PAB＝∠PBC
> ∴∠BAP＋∠ABP＝90°，
> ∴∠APB＝90°，
> ∴点P在以AB为直径的⊙O上，当O、P、C共线时PC最小，
> 在Rt△BCO中，AB＝6，BC＝4，
> ∴OB＝$\frac{1}{2}$AB＝3，
> ∴OC＝$\sqrt{O{B}^{2}+B{C}^{2}}=5$，
> ∴PC＝OC−OP＝5−3＝2．
> ∴PC最小值为2．
> 故答案为2．
> 【点睛】本题考查点与圆位置关系、圆周角定理、最短问题等知识，解题的关键是确定点P位置，学会求圆外一点到圆的最小、最大距离，属于中考常考题型．

## 10. `sliced_mc_hbg_v1_2` → `model_hu_bu_gui`

- 来源：胡不归-阿氏圆问题-5.31.docx · 胡不归问题 · 变式训练1-2
- 解答来源：answer_key
- 结论：

**题干**

> 如图，菱形ABCD的对角线AC上有一动点P，BC＝6，∠ABC＝150°，则线段
> AP＋BP＋PD的最小值为___________
> ![题目配图](../../data/figures/mcoll/hbg/rId97.png)

**解答（前 1000 字）**

> 【答案】6$\sqrt{2}$.提示：PA+PB+PD=PA+2PB=2($\frac{1}{2}$PA+PB)

## 11. `sliced_mc_hbg_z1` → `model_hu_bu_gui`

- 来源：胡不归-阿氏圆问题-5.31.docx · 中考真题 · 中考真题1
- 解答来源：answer_key
- 结论：

**题干**

> 如图，AB为⊙O的直径，点C是⊙O上的一点，AB=8cm，∠A=30°，点D是弦AC上的一点，动点P从点C沿CA以2cm/s的速度向点D运动，再沿DO以1cm/s的速度向点O运动，设点P在整个运动过程中的时间为t，则t的最小值是　   　s．
> ![题目配图](../../data/figures/mcoll/hbg/rId149.png)

**解答（前 1000 字）**

> 【答案】2![公式](../../data/figures/mcoll/hbg/rId275.png).解：当DO⊥AB时，2OD+CD有最小值，即t有最小值，∵AB为⊙O的直径，∴∠C=90°，
> ∵∠A=30°，AB=8cm，∴AC=4![公式](../../data/figures/mcoll/hbg/rId275.png)cm，在     Rt△AOD中，AD=2OD，                    ∴t=![公式](../../data/figures/mcoll/hbg/rId278.png)，即  t的最小值是2![公式](../../data/figures/mcoll/hbg/rId275.png)s．

## 12. `sliced_mc_hbg_z5` → `model_hu_bu_gui`

- 来源：胡不归-阿氏圆问题-5.31.docx · 中考真题 · 中考真题5
- 解答来源：answer_key
- 结论：

**题干**

> 如图1，平面直角坐标系中，直线l与x轴、y轴分别交于点B（4，0）、C（0，3），点A为x轴负半轴上一点，AM⊥BC于点M交y轴于点N，满足4CN=5ON．已知抛物线y=ax^{2}+bx+c经过点A、B、C．
> （1）求抛物线的函数关系式；
> （2）连接AC，点D在线段BC上方的抛物线上，连接DC、DB，若△BCD和△ABC面积满足S_{△BCD}=$\frac{3}{5}$S_{△ABC}，求点D的坐标；
> （3）如图2，E为OB中点，设F为线段BC上一点（不含端点），连接EF．一动点P从E出发，沿线段EF以每秒1个单位的速度运动到F，再沿着线段FC以每秒$\frac{5}{3}$个单位的速度运动到C后停止．若点P在整个运动过程中用时最少，请直接写出最少时间和此时点F的坐标．
> ![题目配图](../../data/figures/mcoll/hbg/rId164.png)

**解答（前 1000 字）**

> 【答案】解：（1）∵C（0，3），∴OC=3，∵4CN=5ON，∴ON=$\frac{4}{3}$，∵∠OAN=∠NCM，∴△AON∽△COB， ∴$\frac{OA}{OC}$=$\frac{ON}{OB}$，即$\frac{OA}{3}$=$\frac{\frac{4}{3}}{4}$，解得OA=1，∴A（﹣1，0） 设抛物线解析式为y=a（x+1）（x﹣4），把C（0，3）代入得a•1•（﹣4）=3，解得a=﹣$\frac{3}{4}$，∴抛物线解析式为y=﹣$\frac{3}{4}$（x+1）（x﹣4）     =﹣$\frac{3}{4}$x^{2}+$\frac{9}{4}$x+3；
> （2）设直线BC的解析式为y=mx+n，把        C（0，3），B（4，0）代入得![公式](../../data/figures/mcoll/hbg/rId398.png)，解得![公式](../../data/figures/mcoll/hbg/rId400.png)，∴直线BC的解析式为      y=﹣$\frac{3}{4}$x+3，作PQ∥y轴交BC于Q，如图1，设  P（x，﹣$\frac{3}{4}$ x^{2}+$\frac{9}{4}$x+3），则Q（x，﹣$\frac{3}{4}$ x+3），DQ=﹣$\frac{3}{4}$x^{2}+$\frac{9}{4}$x+3﹣（﹣$\frac{3}{4}$x+3）=﹣$\frac{3}{4}$x^{2}+3x，∴S_{△BCD}= S_{△CDQ}+S_{△BDQ}=$\frac{1}{2}$×4×（﹣$\frac{3}{4}$x^{2}+3x）=﹣$\frac{3}{2}$x^{2}+6x，    ∵S_{△BCD}=$\frac{3}{5}$S_{△ABC}，∴﹣$\frac{3}{2}$x^{2}+6x=$\frac{3}{5}$×$\frac{1}{2}$×（4+1）×3，整理得x^{2}﹣4x+3=0，解得x_{1}=1，x_{2}=3，∴D点坐标为（1，$\frac{9}{2}$）或（3，3）；
> （3）点P在整个运动过程中所用的最少时间为3秒，此时点F的坐标为（2，$\frac{3}{2}$）．提示：即使得EF+$\frac{3}{5}$CF最小，过点C作CG∥AB，过点E作EH⊥CG于

## 13. `sliced_mc_gd_e3_1` → `model_melon_bean`

- 来源：瓜豆原理.docx · 种圆得圆（主动点与从动点的轨迹都是圆或圆弧） · 典型例题3-1
- 解答来源：inline
- 结论：

**题干**

> ![题目配图](../../data/figures/mcoll/gd/rId104.png)
> 如图，在Rt△ABC中，∠ACB=90°，AC=8，BC=6，点D是以点A为圆心4为半径的圆上一动点，连接BD，点M为BD中点，线段CM长度的最大值为________．

**解答（前 1000 字）**

> 【分析】方法一：关联三角形法，取AB的中点E，连接EC、EM和AD，放到△CEM中求解CM的范围，三点共线时取最大值；
> 方法二：辅助圆法，从动点相关的线段优先转化为主动点相关的线段，将线段BC加倍延长，借助中位线构造出2CM，即求2CM的最大值；
> 方法三：符合瓜豆原理基本模型，确定从动点M的轨迹圆，进而求CM的最大值.
> 【解答】方法一：如图1，取AB的中点E，连接EC、EM和AD，∵M为BD的中点，∴EM为△BAD的中位线，∴EM=![公式](../../data/figures/mcoll/gd/rId106.png)AD=2；∵∠ACB=90°，∴CE=![公式](../../data/figures/mcoll/gd/rId106.png)AB=5，CM≤CE+EM，即CM≤7，当且仅当C、E、M共线时（如图2），CM取得最大值7.
> ![题目配图](../../data/figures/mcoll/gd/rId108.png)![题目配图](../../data/figures/mcoll/gd/rId109.png)
> 图1
> ![题目配图](../../data/figures/mcoll/gd/rId110.png)方法二：如图3，延长BC至点F，使CF=BC，则F为定点，连接DF，则CM为△BDF的中位线，∴FD=2CM，当FD最大时，CM最大；如图4，连接FA并延长，与⊙A交于点D，此时FD最大，易知AF=AB=10，则此时FD=14，对应CM的最大值即为7.
> ![题目配图](../../data/figures/mcoll/gd/rId111.png)
> 图3
> 方法三：主动点D、从动点M与定点B符合“定角（0°）、定比”特征，因而点M的轨迹为圆；如图5，连接AD，∵M为BD的中点，∴取AB得中点E，连接EM，可知E为定点且EM=![公式](../../data/figures/mcoll/gd/rId113.png)AD=2，根据圆的定义知，点M的轨迹为以E为圆心，2为半径的圆；如图6，∵C为⊙E外一定点，∴连接CE并延长，与⊙E交于点M，此时CM最大，此时CM=CE+EM=7.
> ![题目配图](../../data/figures/mcoll/gd/rId114.png)![题目配图](../../data/figures/mcoll/gd/rId11

## 14. `sliced_rj_23_1b_t9_v9_2` → `model_melon_bean`

- 来源：23.1 旋转【十大题型】（人教版）（教师版）.docx · 旋转中的最值问题 · 变式9-2
- 解答来源：题型文档内联
- 结论：

**题干**

> （龙岗区期末）如图，点E是等边三角形△ABC边AC的中点，点D是直线BC上一动点，连接ED，并绕点E逆时针旋转90°，得到线段EF，连接DF．若运动过程中AF的最小值为$\sqrt{3}+1$，则AB的值为（　　）
> ![题目配图](../../data/figures/renjiao/23_1b/rId57.png)
> A．2 B．$4\sqrt{3}$ C．$2\sqrt{3}$ D．4

**解答（前 1000 字）**

> 【分析】由“SAS”可证△BDE≌△NFE，可得∠N＝∠CBE＝30°，则点N在与AN成30°的直线上运动，当AF'⊥F'N时，AF'有最小值，即可求解．
> 【解答】解：如图，连接BE，延长AC至N，使EN＝BE，连接FN，
> ![题目配图](../../data/figures/renjiao/23_1b/rId58.png)
> ∵△ABC是等边三角形，E是AC的中点，
> ∴AE＝EC，∠ABE＝∠CBE＝30°，BE⊥AC，
> ∴∠BEN＝∠DEF＝90°，BE$=\sqrt{3}$AE，
> ∴∠BED＝∠CEF，
> 在△BDE和△NFE中，
> $\begin{cases}\begin{matrix}BE=EN\\\angle BED=\angle NEF\\DE=EF\end{matrix}\end{cases}$，
> ∴△BDE≌△NFE（SAS），
> ∴∠N＝∠CBE＝30°，
> ∴点N在与AN成30°的直线上运动，
> ∴当AF'⊥F'N时，AF'有最小值，
> ∴AF'$=\frac{1}{2}$AN，
> ∴$\sqrt{3}+$1$=\frac{1}{2}$（AE$+\sqrt{3}$AE），
> ∴AE＝2，
> ∴AC＝4，
> 故选：D．

## 15. `sliced_mc_gd_z2` → `model_melon_bean`

- 来源：瓜豆原理.docx · 中考真题 · 中考真题2
- 解答来源：answer_key_brief（仅答案，无过程）
- 结论：

**题干**

> 如图，抛物线y＝![公式](../../data/figures/mcoll/gd/rId151.png)x^{2}﹣4与x轴交于A、B两点，P是以点C（0，3）为圆心，2为半径的圆上的动点，Q是线段PA的中点，连结OQ．则线段OQ的最大值是（　　）
> ![题目配图](../../data/figures/mcoll/gd/rId152.png)
> A．3 B．![公式](../../data/figures/mcoll/gd/rId153.png) C．![公式](../../data/figures/mcoll/gd/rId154.png) D．4

**解答（前 1000 字）**

> 【答案】C

## 16. `sliced_rj_18_4a_t9_v9_2` → `model_midpoint_four`

- 来源：18.4 矩形的性质与判定【九大题型】（人教版）（教师版）.docx · 直角三角形斜边的中线 · 变式9-2
- 解答来源：题型文档内联
- 结论：

**题干**

> （浦东新区期末）如图（1），已知锐角△ABC中，CD、BE分别是AB、AC边上的高，M、N分别是线段BC、DE的中点．
> （1）求证：MN⊥DE．
> （2）连接DM，ME，猜想∠A与∠DME之间的关系，并证明猜想．
> （3）当∠A变为钝角时，如图（2），上述（1）（2）中的结论是否都成立，若结论成立，直接回答，不需证明；若结论不成立，说明理由．
> ![题目配图](../../data/figures/renjiao/18_4a/rId62.png)

**解答（前 1000 字）**

> 【分析】（1）连接DM，ME，根据直角三角形的性质得到DM$=\frac{1}{2}$BC，ME$=\frac{1}{2}$BC，得到DM＝ME，根据等腰直角三角形的性质证明；
> （2）根据三角形内角和定理、等腰三角形的性质计算；
> （3）仿照（2）的计算过程解答．
> 【解答】（1）证明：如图（1），连接DM，ME，
> ∵CD、BE分别是AB、AC边上的高，M是BC的中点，
> ∴DM$=\frac{1}{2}$BC，ME$=\frac{1}{2}$BC，
> ∴DM＝ME，
> 又∵N为DE中点，
> ∴MN⊥DE；
> （2）在△ABC中，∠ABC+∠ACB＝180°﹣∠A，
> ∵DM＝ME＝BM＝MC，
> ∴∠BMD+∠CME＝（180°﹣2∠ABC）+（180°﹣2∠ACB），
> ＝360°﹣2（∠ABC+∠ACB），
> ＝360°﹣2（180°﹣∠A），
> ＝2∠A，
> ∴∠DME＝180°﹣2∠A；
> （3）结论（1）成立，结论（2）不成立，
> 理由如下：连接DM，ME，
> 在△ABC中，∠ABC+∠ACB＝180°﹣∠BAC，
> ∵DM＝ME＝BM＝MC，
> ∴∠BME+∠CMD＝2∠ACB+2∠ABC，
> ＝2（180°﹣∠BAC），
> ＝360°﹣2∠BAC，
> ∴∠DME＝180°﹣（360°﹣2∠BAC），
> ＝2∠BAC﹣180°．
> ![题目配图](../../data/figures/renjiao/18_4a/rId63.png)
> ![题目配图](../../data/figures/renjiao/18_4a/rId64.png)

## 17. `sliced_rj_18_4a_t9_v9_1` → `model_midpoint_four`

- 来源：18.4 矩形的性质与判定【九大题型】（人教版）（教师版）.docx · 直角三角形斜边的中线 · 变式9-1
- 解答来源：题型文档内联
- 结论：

**题干**

> （河南期末）如图，在△ABC中，点D在边AC上，DB＝BC，E是CD的中点，F是AB的中点．
> （1）直接写出AB与EF的数量关系：　　　　；
> （2）若AD＝3，BD＝2，∠C＝60°，求EF的长．
> ![题目配图](../../data/figures/renjiao/18_4a/rId60.png)

**解答（前 1000 字）**

> 【分析】（1）连接BE，根据等腰三角形三线合一的性质可得BE⊥AC，再根据直角三角形斜边上的中线等于斜边的一半证明．
> （2）连接BE．首先证明△BCD是等边三角形，解直角三角形求出AB，再利用直角三角形斜边中线定理即可解决问题；
> 【解答】（1）解：结论：EF$=\frac{1}{2}$AB
> 理由：如图，连接BE，
> ∵在△BCD中，DB＝BC，E是CD的中点，
> ∴BE⊥CD，
> ∵F是AB的中点，
> ∴在Rt△ABE中，EF是斜边AB上的中线，
> ∴EF$=\frac{1}{2}$AB．
> 故答案为EF$=\frac{1}{2}$AB．
> （2）解：连接BE．
> ![题目配图](../../data/figures/renjiao/18_4a/rId61.png)
> ∵BD＝BC，∠C＝60°，
> ∴△CBD是等边三角形，
> ∴CD＝BD＝BC＝2，
> ∵E是BC中点，
> ∴DE$=\frac{1}{2}$CD＝1，
> 在Rt△BED中，∵BE$=\sqrt{B{D}^{2}-D{E}^{2}}=\sqrt{{2}^{2}-{1}^{2}}=\sqrt{3}$，
> 在Rt△AEB中，AE＝AD+DE＝3+1＝4，
> ∴AB$=\sqrt{A{E}^{2}+B{E}^{2}}=\sqrt{19}$，
> ∵F是AB中点，
> ∴EF$=\frac{1}{2}$AB$=\frac{\sqrt{19}}{2}$．

## 18. `sliced_rj_18_6a_t9_v9_1` → `model_midpoint_four`

- 来源：18.6 三角形的中位线【九大题型】（人教版）（教师版）.docx · 与三角形中位线有关的证明 · 变式9-1
- 解答来源：题型文档内联
- 结论：

**题干**

> （吉林长春·九年级统考期末）【教材呈现】
> 如图是华师版九年级上册数学教材第80页的第3题，请完成这道题的证明．
> ![题目配图](../../data/figures/renjiao/18_6a/rId68.png)
> 【结论应用】
> （1）如图②，在上边题目的条件下，延长图①中的线段$AD$的延长线交$NM$的延长线于点E，延长线段$BC$交$NM$的延长线于点F．求证：$\angle AEN=\angle F$．
> （2）若（1）中的$\angle A+\angle ABC=122^{\circ}$，则$\angle F$的大小为　   　．

**解答（前 1000 字）**

> 【答案】教材呈现：证明见解析；结论应用：（1）见解析；（2）29°
> 【分析】教材呈现：根据三角形中位线定理得到$PM=\frac{1}{2}BC$，$PN=\frac{1}{2}AD$ ，再由$AD=BC$，得到$PM=PN$，则$\angle PMN=\angle PNM$；
> 结论应用（1）：根据三角形中位线定理得到$PM\parallel BC$，则$\angle PMN=\angle F$，同理$\angle PNM=\angle AEN$，再由（1）的结论即可证明$\angle AEN=\angle F$；
> （2）先由三角形中位线定理得到$PN\parallel AD$，则$\angle PNB=\angle A$，由三角形外角的性质得到$\angle DPN=\angle A+\angle ABD$，再由$PM\parallel BC$，得到$\angle MPD=\angle DBC$，即可推出$\angle MPN=\angle A+\angle ABC=122^{\circ}$，据此求解即可．
> 【详解】教材呈现证明：∵P是$BD$的中点，M是$DC$ 的中点，
> ∴$PM$是$\triangle BCD$的中位线，
> ∴$PM=\frac{1}{2}BC$，
> 同理，$PN=\frac{1}{2}AD$ ，
> ∵$AD=BC$，
> ∴$PM=PN$，
> ∴$\angle PMN=\angle PNM$；
> 结论应用（1）证明：∵P是$BD$的中点，M是$DC$ 的中点，
> ∴$PM$是$\triangle BCD$的中位线，
> ∴$PM\parallel BC$，
> ∴$\angle PMN=\angle F$，
> 同理$\angle PNM=\angle AEN$，
> ∵$\angle PMN=\angle PNM$，
> ∴$\angle AEN=\angle F$；
> （2）∵$PN\parallel AD$，
> ∴$\angle PNB=\angle A$，
> ∴$\angle DPN=\angle PNB+\angle ABD=\angle A+\angle ABD$，
> ∵$PM\parallel BC$，
> ∴$\angle MPD=\angle DBC$，
> ∴$\angle MPN=\angle DPN+\angle MPD=\angle A+\angle ABD+\an

## 19. `sliced_rj_24_11a_t3_q1` → `model_opposite_supplementary`

- 来源：24.11 圆的常用辅助线及作法四大题型（人教版）（教师版）.docx · 利用四边形的对角互补，作辅助圆 · 第1题
- 解答来源：题型文档内联
- 结论：

**题干**

> （浙江温州·九年级期末）如图，点$D$，$E$，$F$分别在$\triangle ABC$的三边上，$AB=AC$，$\angle A=\angle EDF=90^{\circ}$，$\angle EFD=30^{\circ}$，$AB=1$，下列结论正确的是（    ）
> ![题目配图](../../data/figures/renjiao/24_11a/rId39.png)
> A．$BD$可求，$BE$不可求 B．$BD$不可求，$BE$可求
> C．$BD$，$BE$均可求 D．$BD$，$BE$均不可求

**解答（前 1000 字）**

> 【答案】A
> 【分析】连接$AD$，根据如果一个四边形的对角互补，那么这个四边形的四个顶点共圆，得出$AEDF$四点共圆，再根据在同圆或等圆中，同弧或等弧所对的圆周角相等，得出$\angle BAD=\angle EFD=30^{\circ}$，进而得出点$D$固定，即$BD$可求；当$\triangle DEF$绕点$D$旋转时，保持$\angle EDF=90^{\circ}$不变，根据如果一个四边形的对角互补，那么这个四边形的四个顶点共圆，得出$AEDF$四点共圆，再根据在同圆或等圆中，同弧或等弧所对的圆周角相等，得出$\angle BAD=\angle EFD=30^{\circ}$，进而得出点$E$可以在$AB$上任何地方，即可得出答案．
> 【详解】解：连接$AD$，
> ∵$\angle A=\angle EDF=90^{\circ}$，
> ∴$\angle A+\angle EDF=180^{\circ}$，
> ∴$AEDF$四点共圆，
> ∴$\angle BAD=\angle EFD=30^{\circ}$，
> ∴点$D$固定，即$BD$可求；
> 当$\triangle DEF$绕点$D$旋转时，保持$\angle EDF=90^{\circ}$不变，则$AEDF$四点共圆，
> ∴$\angle BAD=\angle EFD=30^{\circ}$依旧不变，即点$E$可以在$AB$上任何地方，
> ∴$BE$不可求，
> 综上可得：$BD$可求，$BE$不可求．
> ![题目配图](../../data/figures/renjiao/24_11a/rId40.png)
> 故选：A．
> 【点睛】本题考查了内接四边形的判定定理、圆周角定理、旋转的性质，解本题的关键在得出$AEDF$四点共圆．

## 20. `sliced_rj_24_11a_t3_q2` → `model_opposite_supplementary`

- 来源：24.11 圆的常用辅助线及作法四大题型（人教版）（教师版）.docx · 利用四边形的对角互补，作辅助圆 · 第2题
- 解答来源：题型文档内联
- 结论：

**题干**

> （广东梅州·九年级校考开学考试）在平面直角坐标系中，已知点$A\left( -1,0\right)$和直线m的函数表达式为$y=x$，动点$B\left( x,0\right)$在A点的右边，过点B作x轴的垂线交直线m于点C，过点B作直线m的平行线交y轴于点D，当$\angle CAD=45^{\circ}$时，则x的值为   ．
> ![题目配图](../../data/figures/renjiao/24_11a/rId41.png)

**解答（前 1000 字）**

> 【答案】$\frac{1}{2}$或$-\frac{1}{3}$
> 【分析】先根据题意画出图形，分两种情况：①当点B在原点右边时，证明A、C、B、D四点共圆，再根据同弧或等弧所对的圆周角相等从而得到$\triangle ACD$是直角三角形，分别在$Rt\triangle ABC$和$Rt\triangle ACD$中用x表示出$AC$，构造方程求解x值；②如图2，当B点在A点右边，O点左边时，可得A、C、O、D四点共圆，根据同弧或等弧所对的圆周角相等从而得到$\angle ACD=90^{\circ}$，分别在$Rt\triangle AOD$和$Rt\triangle ACD$中用x表示出$AD$，构造方程求解x值．
> 【详解】解：分两种情况：
> ①如图，当点B在原点右边时，$B\left( x,0\right)$中$x>0$，
> ![题目配图](../../data/figures/renjiao/24_11a/rId42.png)
> ∴$BC=OB=OD=x$，$AB=1+x$，
> ∴$\angle CBA=90^{\circ}$，$\angle ABD=45^{\circ}$，
> ∴在$Rt\triangle ABC$中，根据勾股定理得$A{C}^{2}={x}^{2}+{\left( 1+x\right)}^{2}$．
> ∵$\angle CAD=45^{\circ}$，$\angle CBD=\angle CBA+\angle ABD=135^{\circ}$，
> ∴$\angle CAD+\angle CBD=180^{\circ}$．
> ∴A、C、B、D四点共圆．
> 连接$CD$，则$\angle ADC=\angle ABC=90^{\circ}$，又$\angle CAD=45^{\circ}$，
> ∴$AD=CD$．
> 在$Rt\triangle ADO$中，利用勾股定理可得$A{D}^{2}=1+{x}^{2}$，
> ∴在$Rt\triangle ACD$中，$A{C}^{2}=2A{D}^{2}=2（1+{x}^{2}）$，
> ∴${x}^{2}+（1+x{）}^{2}=2（1+{x}^{2}）$，
> 解得$x=\frac{1}{2}$．
> 如图，当B点在A点右边，O点左边时，此时$OB=\left| x\right|$．
> ![题目配图](../../data/figur

## 21. `sliced_rj_24_11a_t3_q4` → `model_opposite_supplementary`

- 来源：24.11 圆的常用辅助线及作法四大题型（人教版）（教师版）.docx · 利用四边形的对角互补，作辅助圆 · 第4题
- 解答来源：题型文档内联
- 结论：

**题干**

> （浙江嘉兴·九年级校考期中）如图，△ABC是等腰直角三角形，AB＝AC＝4，点D是斜边BC的中点，将△ABC绕点D旋转得到△GEF，直线AG、FC相交于点Q，连接BQ，线段BQ长的最大值是    ．
> ![题目配图](../../data/figures/renjiao/24_11a/rId46.png)

**解答（前 1000 字）**

> 【答案】$2\sqrt{5}+2$
> 【分析】连结DG，根据将△ABC绕点D旋转得到△GEF，可得△ABC≌△GEF，可得AD=GD，CD=FD，由△ABC是等腰直角三角形，点D是斜边BC的中点，AD=GD=CD=FD，由旋转角相等可得∠ADG=∠CDF，可证∠DAQ=∠DCF，可知四点A、D、C、Q共圆如图，由AD⊥DC，AC为四点A、D、C、Q共圆的直径，当BQ过圆心O时，BQ最大，然后利用勾股定理求出BO即可．
> 【详解】解：连结DG，
> ∵将△ABC绕点D旋转得到△GEF，
> ∴△ABC≌△GEF，
> ∴AD=GD，CD=FD，
> ∵△ABC是等腰直角三角形，点D是斜边BC的中点，
> ∴AD=GD=CD=FD，
> ∵∠ADG=∠CDF，
> ∴∠DAG=∠DGA=$\frac{180^{\circ}-\angle ADG}{2}=\frac{180^{\circ}-\angle CDF}{2}=\angle DCF=\angle DFC$，
> ∴∠DAQ=∠DCF，
> ∴四点A、D、C、Q共圆如图，
> ∵AD⊥DC，
> ∴AC为四点A、D、C、Q共圆的直径，
> 当BQ过圆心O时，BQ最大，
> ∵AB＝AC＝4，点O为AC中点，
> ∴AO=CO=OQ=2，
> 在Rt△ABO中，BO=$\sqrt{A{B}^{2}+A{O}^{2}}=\sqrt{{4}^{2}+{2}^{2}}=2\sqrt{5}$，
> ∴BQ的最大值=BO+OQ=$2\sqrt{5}+2$．
> 故答案为$2\sqrt{5}+2$．
> ![题目配图](../../data/figures/renjiao/24_11a/rId47.png)
> 【点睛】本题考查图形的性质，等腰直角三角形的性质，四点共圆，勾股定理，点到圆的最大距离，正确添加辅助线、证明四点共圆是解题关键．

