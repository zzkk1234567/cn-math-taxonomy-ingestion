# WP1b 人工抽检单（15 条，每个模型 1~2 条；随机种子 20261121）

逐条核对：①题目确属所标模型（看【分析】思路）；②题干完整、公式与图正确、没有混入答案；③选择题的 answer_final 与【答案】一致。结论栏填 ✅ / ❌。

## 1. `sliced_rj_12_3a_t8_v8_1` → `model_angle_bisector`

- 来源：12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx ·【题型8 角平分线模型】变式8-1
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （八年级课时练习）如图，△ABC的外角∠ACD的平分线CP与内角∠ABC平分线BP交于点P，若∠BPC=36°，则∠CAP=      ．
> ![题目配图](../../data/figures/renjiao/12_3a/rId88.png)

**解答（前 1200 字）**

> 【答案】54°
> 【分析】根据外角与内角性质得出∠BAC的度数，再利用角平分线的性质以及直角三角形全等的判定，得出∠CAP=∠FAP，即可得出答案
> 【详解】
> 解：延长BA，作PN⊥BD，PF⊥BA，PM⊥AC，
> 设∠PCD=x，
> ∵CP平分∠ACD，
> ∴∠ACP=∠PCD=x，PM=PN，
> ∵BP平分∠ABC，
> ∴∠ABP=∠PBC，PF=PN，
> ∴PF=PM，
> ∵∠BPC=36°，
> ![题目配图](../../data/figures/renjiao/12_3a/rId89.png)
> ∴∠ABP=∠PBC=∠PCD-∠BPC=（x-36°），
> ∴∠BAC=∠ACD-∠ABC=2x-（x-36°）-（x-36°）=72°，
> ∴∠CAF=108°，
> 在Rt△PFA和Rt△PMA中，
> PA=PA，PF=PM，
> ∴Rt$\triangle PFA≌$ Rt（HL），
> ∴∠FAP=∠PAC=54°．
> 故答案为：54°．
> 【点睛】此题主要考查了角平分线的性质以及三角形外角的性质和直角三角全等的判定等知识，根据角平分线的性质得出PM=PN=PF是解决问题的关键．

## 2. `sliced_rj_13_6a_t10_v10_2` → `model_fermat_point`

- 来源：13.6 轴对称图形中的最值问题十大考点（人教版）（教师版）.docx ·【题型10 费马点】变式10-2
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （浙江·八年级专题练习）如图，已知矩形ABCD，AB＝4，BC＝6，点M为矩形内一点，点E为BC边上任意一点，则MA＋MD＋ME的最小值为      ．
> ![题目配图](../../data/figures/renjiao/13_6a/rId265.png)

**解答（前 1200 字）**

> 【答案】$4+3\sqrt{3}$
> 【分析】将△AMD绕点A逆时针旋转60°得到△AM′D′，则MD＝M′D′，△ADD′和△AMM′均为等边三角形，推出AM＝MM′可得MA＋MD＋ME＝D′M＋MM′＋ME，共线时最短；由于点E也为动点，可得当D′E⊥BC时最短，此时易求得D′E＝DG＋GE的值；
> 【详解】解：将△AMD绕点A逆时针旋转60°得到△AM′D′，
> ![题目配图](../../data/figures/renjiao/13_6a/rId266.png)![题目配图](../../data/figures/renjiao/13_6a/rId267.png)
> 由性质的性质可知：MD＝M′D′，△ADD′和△AMM′均为等边三角形，
> ∴AM＝MM′，
> ∴MA＋MD＋ME＝D′M＋MM′＋ME，
> ∴D′M、MM′、ME共线时最短，
> 由于点E也为动点，
> ∴当D′E⊥BC时最短，此时易求得D′E＝D′G＋GE＝$4+3\sqrt{3}$
> ∴MA＋MD＋ME的最小值为$4+3\sqrt{3}$，
> 故答案为：$4+3\sqrt{3}$
> 【点睛】本题考查轴对称、旋转变换、矩形的性质，等边三角形的判定和性质等知识，解题的关键是添加常用辅助线，构造等边三角形解决问题，用转化的思想思考问题，属于中考填空题中的压轴题．

## 3. `sliced_rj_11_5b_t3_v3_3` → `model_figure8_dart`

- 来源：11.5 角度计算中的经典模型【八大题型】（人教版）（教师版）.docx ·【题型3 8字模型】变式3-3
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （石家庄期中）如图1至图2，在△ABC中，∠BAC＝α°，点D在边AC所在直线上，作DE垂直于直线BC，垂足为点E；BM为△ABC的角平分线，∠ADE的平分线交直线BC于点G．
> 特例感悟：
> （1）如图1，延长AB交DG于点F，若BM∥DG，∠F＝30°．
> 解决问题：
> ①∠ABC＝　　　　°；
> ②求证：AC⊥AB；
> 深入探究；
> （2）如图2，当α＜90，DG与BM反向延长线交于点H，用含α的代数式表示∠BHD＝　　　　；
> 拓展延伸：
> （3）当点D在直线AC上移动时，若射线DG与射线BM相交，设交点为N，直接写出∠BND与α的关系式．
> ![题目配图](../../data/figures/renjiao/11_5b/rId28.png)

**解答（前 1200 字）**

> 【分析】（1）①根据平行线的性质和角平分线的定义可得答案；②根据平行线的性质得∠DGC＝∠CBM＝30°，再根据垂直的定义和角平分线的定义可得结论；
> （2）由八字模型可得，△BHG和△DEG中，∠BHD＝∠EDG+90°﹣∠HBG，再整理可得答案；
> （3）分情况讨论，分别画出对应图形，再整理即可．
> 【解答】解：（1）①∵BM∥DG，
> ∴∠ABM＝∠F＝30°，
> ∵BM为△ABC的角平分线，
> ∴∠ABC＝2∠ABM＝60°，
> 故答案为：60°；
> ②证明：由①得，∠CBM＝∠ABM＝30°，
> ∵BM∥DG，
> ∴∠DGC＝∠CBM＝30°，
> ∵DE⊥BC，
> ∴∠EDG＝60°，
> ∵DG平分∠ADE，
> ∴∠ADF＝60°，
> ∴∠A＝180°﹣30°﹣60°＝90°，
> ∴AC⊥AB；
> （2）由八字模型可得，△BHG和△DEG中，
> ∠BHD＝∠EDG+90°﹣∠HBG$=\frac{1}{2}$∠ADE+90°﹣（180°$-\frac{1}{2}\angle$ABC）$=\frac{1}{2}$（∠ADE+∠ABC）﹣90°＝45°$-\frac{1}{2}\alpha$．
> 故答案为：45°$-\frac{1}{2}\alpha$；
> （3）①如图，
> ![题目配图](../../data/figures/renjiao/11_5b/rId29.png)
> 由八字模型可得，△ABM和△NMD中，
> ∠BND＝∠ABN+∠A﹣∠MDN$=\frac{1}{2}$∠ABC+α$-\frac{1}{2}$（90°﹣∠ACB）$=\frac{1}{2}$（∠ABC+∠ACB）+α﹣45°＝45°$+\frac{1}{2}\alpha$；
> ②如图，
> ![题目配图](../../data/figures/renjiao/11_5b/rId30.png)
> 由四边形的内角和得，
> ∠BND＝360°﹣90°$-\frac{1}{2}\angle$ABC$-\frac{1}{2}\angle$ADE＝270°$-\frac{1}{2}$（270°﹣α）＝135°$+\frac{1}{2}\alpha$；
> ③如图，
> ![题目配图](../../data/figures/renjiao/11_5b/rId31.png)
> 由八字模型可得，∠BND+∠ABM＝∠ADG+∠DAB，
> ∴∠BND$=\frac{1}{2}$∠ADE+（180°﹣α）$-\frac{1}{2}$∠ABC$=\frac{1}{2}$（90°﹣∠ACB）+（180°﹣α）$-\frac{1}{2}\angle$ABC＝135°$-\frac{1}{2}\alpha$；
> 综上，∠BND＝45°$+\frac{1}{2}\alpha$或135°±$\frac{1}{2}\alpha$．

## 4. `sliced_rj_11_5b_t4_e4` → `model_figure8_dart`

- 来源：11.5 角度计算中的经典模型【八大题型】（人教版）（教师版）.docx ·【题型4 飞镖模型】例4
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （三明期末）探究与思考：
> （1）如图①，∠BPC是△ABP的一个外角，则有结论：∠BPC＝∠A+∠B成立．若点P沿着线段PB向点B运动（不与点B重合），连接PC形成图形②，我们称之为“飞镖”图形，那么请你猜想“飞镖”图形中∠BPC与∠A、∠B、∠C之间存在的数量关系？并证明你的猜想；
> （2）利用（1）的结论，请你求出五角星（如图③）中∠A+∠B+∠C+∠D+∠E的值，说明你的理由；
> （3）若五角星中的点B向右运动，形成如图④⑤形状，（2）中的结论还成立吗？请从图④⑤中任选一个图形说明理由．
> ![题目配图](../../data/figures/renjiao/11_5b/rId33.png)

**解答（前 1200 字）**

> 【分析】（1）连接AP并延长至F，将“飞镖”图形转化为两个三角形，再根据三角形的外角的性质进行解答；
> （2）两次运用三角形外角的性质得到∠C+∠E＝∠1，∠B+∠D＝∠2，相加即可得到∠A+∠B+∠C+∠D+∠E＝180°；
> （3）根据三角形外角的性质可知，在△ACG中，∠AGE＝∠A+∠C，在△BDF中，∠DFE＝∠DBF+∠D，所以，∠A+∠C+∠DBF+∠D+∠E＝180°．
> 【解答】解：（1）如图②，∠BPC＝∠A+∠B+∠C，
> 连接AP并延长至F，
> 则有∠B+∠BAP＝∠BPF，∠C+∠CAP＝∠CPF，
> 所以∠B+∠C+∠CAP+∠BAP＝∠BPF+∠CPF＝∠BPC，
> 即∠B+∠C+∠A＝∠BPC，
> （2）如图③，∠C+∠E＝∠1，∠B+∠D＝∠2，
> 则∠A+∠B+∠C+∠D+∠E＝∠A+∠1+∠2＝180°．
> （3）如图④，在△ACG中，∠AGE＝∠A+∠C，
> 在△BDF中，∠DFE＝∠DBF+∠D，
> 所以，∠A+∠C+∠DBF+∠D+∠E＝∠AGE+∠DFE+∠E＝180°．
> ![题目配图](../../data/figures/renjiao/11_5b/rId34.png)![题目配图](../../data/figures/renjiao/11_5b/rId35.png)![题目配图](../../data/figures/renjiao/11_5b/rId36.png)

## 5. `sliced_rj_12_3a_t9_e9` → `model_half_angle`

- 来源：12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx ·【题型9 半角全等模型】例9
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （四川达州·八年级统考期末）（1）如图①，在四边形$ABCD$中，$AB=AD，\angle B=\angle D=90^{\circ}$，E，F分别是边$BC，CD$上的点，且$\angle EAF=\frac{1}{2}\angle BAD$．请直接写出线段$EF，BE，FD$之间的数量关系： ；
> （2）如图②，在四边形$ABCD$中，$AB=AD，\angle B+\angle D=180^{\circ}$，E，F分别是边$BC，CD$上的点，且$\angle EAF=\frac{1}{2}\angle BAD$，（1）中的结论是否仍然成立？请写出证明过程；
> （3）在四边形$ABCD$中，$AB=AD，\angle B+\angle D=180^{\circ}$，E，F分别是边$BC，CD$所在直线上的点，且$\angle EAF=\frac{1}{2}\angle BAD$．请直接写出线段$EF，BE，FD$之间的数量关系： ．
> ![题目配图](../../data/figures/renjiao/12_3a/rId96.png)

**解答（前 1200 字）**

> 【答案】（1）$EF=BE+FD$；（2）（1）中的结论$EF=BE+FD$仍然成立，理由见解析；（3）$EF=BE+DF$ 或$EF=BE-DF$ 或$EF=DF-BE$
> 【分析】（1）如图1，延长$EB$到G，使$BG=DF$，连接$AG$，即可证明$\triangle ABG≌\triangle ADF$，可得$AF=AG$，再证明$\triangle AEF≌\triangle AEG$，可得$EF=EG$，即可解题；
> （2）如图2，同理可得：$EF=BE+DF$；
> （3）如图3，作辅助线，构建$\triangle ABG$，同理证明$\triangle ABG≌\triangle ADF$和$\triangle AEG≌\triangle AEF$．可得新的结论：$EF=BE-DF$；如图4，作辅助线$\triangle ADH$，同理证明$\triangle ABE≌\triangle ADH$和$\triangle FAH≌\triangle FAE$，可得新结论$EF=DF-BE$；
> 【详解】解：（1）如图1，延长$EB$到G，使$BG=DF$，连接$AG$．
> 在$\triangle ABG$与$\triangle ADF$中，
> $\left\{ \begin{array}{l}AB=AD\\\angle ABG=\angle ADF=90^{\circ}\\BG=DF\end{array}\right$，
> ∴$\triangle ABG≌\triangle ADF\left( SAS\right)$．
> ∴$AG=AF，\angle 1=\angle 2$，
> ∴$\angle 1+\angle 3=\angle 2+\angle 3=\frac{1}{2}\angle BAD=\angle EAF$．
> ∴$\angle GAE=\angle EAF$．
> 又∵$AE=AE$，
> ∴$\triangle AEG≌\triangle AEF\left( SAS\right)$．
> ∴$EG=EF$．
> ∵$EG=BE+BG$．
> ∴$EF=BE+FD$；
> ![题目配图](../../data/figures/renjiao/12_3a/rId97.png)
> （2）（1）中的结论$EF=BE+FD$仍然成立．
> 理由如下：如图2，延长$EB$到G，使$BG=DF$，连接$AG$．
> ∵$\angle ABC+\angle D=180^{\circ}，\angle ABG+\angle ABC=180^{\circ}$，
> ∴$\angle ABG=\angle D$，
> 在$\triangle ABG$与$\triangle ADF$中，
> $\left\{ \begin{array}{l}AB=AD\\\angle ABG=\angle ADF\\BG=DF\end

## 6. `sliced_rj_27_8a_t7_v7_1` → `model_hand_in_hand`

- 来源：27.8 相似三角形的常见模型【八大题型】（人教版）（教师版）.docx ·【题型7 手拉手型】变式7-1
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （岳阳县期中）在△ABC中，AB＝AC，∠BAC＝α，点P为线段CA延长线上一动点，连接PB，将线段PB绕点P逆时针旋转，旋转角为α，得到线段PD，连接DB，DC．
> （1）如图1，当α＝60°时，求证：PA＝DC；
> （2）如图2，当α＝120°时，猜想PA和DC的数量关系并说明理由．
> （3）当α＝120°时，若AB＝6，BP＝![公式](../../data/figures/renjiao/27_8a/rId1116.png)，请直接写出点D到CP的距离．
> ![题目配图](../../data/figures/renjiao/27_8a/rId1118.png)

**解答（前 1200 字）**

> 【答案】（1）见解析；（2）![公式](../../data/figures/renjiao/27_8a/rId1119.png)；（3）![公式](../../data/figures/renjiao/27_8a/rId1121.png)或![公式](../../data/figures/renjiao/27_8a/rId1123.png)
> 【详解】解：（1）当α＝60°时，∵AB＝AC
> ∴△ABC为等边三角形，∴![公式](../../data/figures/renjiao/27_8a/rId1125.png)，![公式](../../data/figures/renjiao/27_8a/rId380.png)
> 由旋转的性质可得：![公式](../../data/figures/renjiao/27_8a/rId1128.png)，![公式](../../data/figures/renjiao/27_8a/rId1130.png)
> ∴△PBD为等边三角形，∴![公式](../../data/figures/renjiao/27_8a/rId1132.png)，![公式](../../data/figures/renjiao/27_8a/rId1134.png)
> ∴![公式](../../data/figures/renjiao/27_8a/rId1136.png)
> 在![公式](../../data/figures/renjiao/27_8a/rId1138.png)和![公式](../../data/figures/renjiao/27_8a/rId1140.png)中，![题目配图](../../data/figures/renjiao/27_8a/rId1142.png)
> ∴![公式](../../data/figures/renjiao/27_8a/rId1144.png)，∴![公式](../../data/figures/renjiao/27_8a/rId1146.png)
> （2）过点![公式](../../data/figures/renjiao/27_8a/rId29.png)作![公式](../../data/figures/renjiao/27_8a/rId1149.png)，如下图：
> ![题目配图](../../data/figures/renjiao/27_8a/rId1151.png)
> ∵当α＝120°时，![公式](../../data/figures/renjiao/27_8a/rId1152.png)，∴![公式](../../data/figures/renjiao/27_8a/rId1154.png)，![公式](../../data/figures/renjiao/27_8a/rId1156.png)，∴![公式

## 7. `sliced_rj_12_3a_t7_e7` → `model_hand_in_hand`

- 来源：12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx ·【题型7 手拉手模型】例7
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （江苏·八年级假期作业）如图，$\triangle ABC$是一个锐角三角形，分别以$AB$、$AC$为边向外作等边三角形$\triangle ABD$、$\triangle ACE$，连接$BE$、$CD$交于点$F$，连接$AF$．
> ![题目配图](../../data/figures/renjiao/12_3a/rId72.png)
> (1)求证：$\triangle ABE$≌$\triangle ADC$；
> (2)求$\angle EFC$的度数；
> (3)求证：$AF$平分$\angle DFE$．

**解答（前 1200 字）**

> 【答案】(1)见解析
> (2)$60^{\circ}$
> (3)见解析
> 【分析】（1）由$\triangle ABD$、$\triangle ACE$是等边三角形，易证$\angle DAC=\angle BAE$，继而可证$\triangle ABE≌\triangle ADC$；
> （2）由$\triangle ABE$≌$\triangle ADC$，得到$\angle AEB=\angle ACD$，进一步得到$\angle CEF+\angle ECF=\angle AEC+\angle ACE=120^{\circ}$，由三角形内角和得到答案；
> （3）作$AH\perp DC$于点$H，AN\perp BE$于点$N$，证明$AH=AN$，由$AH\perp DC，AN\perp BE$，即可得到结论．
> 【详解】（1）证明：$\because \triangle ABD$、$\triangle ACE$是等边三角形，
> $\therefore DA=AB，AC=AE，\angle DAB=\angle EAC=60^{\circ}$，
> $\therefore \angle DAB+\angle BAC=\angle EAC+\angle BAC$，
> 即$\angle DAC=\angle BAE$，
> $\therefore \triangle ABE$≌$\triangle ADC\left( SAS\right)$；
> （2）解：$\because \triangle ABE$≌$\triangle ADC$，
> $\therefore \angle AEB=\angle ACD$，
> $\because \angle AEB+\angle CAE=\angle ACD+\angle EFC$，
> $\therefore \angle EFC=\angle CAE=60^{\circ}$；
> （3）证明：如图，作$AH\perp DC$于点$H，AN\perp BE$于点$N$，
> ![题目配图](../../data/figures/renjiao/12_3a/rId73.png)
> $\because \triangle ABE≌\triangle ADC$，
> $\therefore \angle ADC=\angle ABE$，
> $\because \angle AHD=\angle ANB=90^{\circ}$，$AD=AB$，
> $\therefore \triangle AHD≌\triangle ANB(AAS)$，
> $\therefore AH=AN$，
> $\because AH\perp DC，AN\perp BE$，
> $\therefore AF$平分$\angle DFE$．
> 【点睛】此题考查了全等三角形的判定和性质、等边三角形的判定和性质、角

## 8. `sliced_rj_12_3a_t6_e6` → `model_intercept_extend`

- 来源：12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx ·【题型6 截长补短模型】例6
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （浙江·八年级假期作业）如图①，$\triangle ABC$和$\triangle BDC$是等腰三角形，且$AB=AC$，$BD=CD$，$\angle BAC=80^{\circ}$，$\angle BDC=100^{\circ}$，以$D$为顶点作一个$50^{\circ}$角，角的两边分别交边$AB$，$AC$于点$E$、$F$，连接$EF$．
> ![题目配图](../../data/figures/renjiao/12_3a/rId59.png)
> （1）探究$BE$、$EF$、$FC$之间的关系，并说明理由；
> （2）若点$E$、$F$分别在$AB$、CA延长线上，其他条件不变，如图②所示，则$BE$、$EF$、$FC$之间存在什么样的关系？并说明理由．

**解答（前 1200 字）**

> 【答案】（1）EF=BE+FC；（2）EF=FC-BE．
> 【分析】（1）由等腰三角形的性质，解得$\angle ABC=\angle ACB=50^{\circ}$，$\angle DBC=\angle DCB=40^{\circ}$，延长AB至G，使得BG=CF，连接DG，进而证明$\triangle GBD$ $\cong \triangle FCD(SAS)$，再根据全等三角形对应边相等的性质解得$DG=FD$，再结合等腰三角形的性质可证明$\triangle DEF$ $\cong \triangle DGE(SAS)$，最后根据全等三角形的性质解题即可；
> （2）在CA上截取CG=BE,连接DG，由等腰三角形的性质，可得$\angle ABC=\angle ACB=50^{\circ}$，$\angle DBC=\angle DCB=40^{\circ}$，进而证明$\triangle BED\cong$ $\triangle CGD(SAS)$得到$DG=DE$，据此方法再证明$\triangle EDF\cong$ $\triangle GDF(SAS)$，最后根据全等三角形的性质解题即可．
> 【详解】（1）$\because \triangle ABC$和$\triangle BDC$是等腰三角形，
> $\therefore \angle ABC=\angle ACB$
> $\therefore \angle DBC=\angle DCB$
> $\because \angle BAC=80^{\circ}，AB=AC$
> $\therefore \angle ABC=\angle ACB=50^{\circ}$
> $\because \angle BDC=100^{\circ}，BD=CD$
> $\therefore \angle DBC=\angle DCB=40^{\circ}$
> $\therefore \angle ABD=\angle ACD=90^{\circ}=\angle DCF$
> 延长AB至G，使得BG=CF，连接DG
> ![题目配图](../../data/figures/renjiao/12_3a/rId60.png)
> $\angle GBD=180^{\circ}-\angle ABD=90^{\circ}$
> 在$\triangle GBD$和$\triangle FCD$中，
> $\because$BG=CF，$\angle GBD=\angle DCF，BD=FD$
> $\therefore$ $\triangle GBD$ $\cong \triangle FCD(SAS)$，
> $\therefore DG=FD$
> $\therefore \angle BDG=\angle CDF$
> $\therefore \angle EDF=50^

## 9. `sliced_rj_12_3a_t6_v6_1` → `model_intercept_extend`

- 来源：12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx ·【题型6 截长补短模型】变式6-1
- 题型：choice；answer_final：B
- 结论：

**题干**

> （江苏·八年级假期作业）如图，△ABC中，∠B=2∠A，∠ACB的平分线CD交AB于点D，已知AC=16，BC=9，则BD的长为（　　　）
> ![题目配图](../../data/figures/renjiao/12_3a/rId62.png)
> A．6 B．7 C．8 D．9

**解答（前 1200 字）**

> 【答案】B
> 【分析】如图，在$CA$上截取$CN=CB,$ 连接$DN,$证明$\triangle CBD≌\triangle CND,$利用全等三角形的性质证明$BD=ND,$ 求解$CN=9,AN=7,$ 再证明$DN=AN,$ 从而可得答案．
> 【详解】解：如图，在$CA$上截取$CN=CB,$ 连接$DN,$
> $\because CD$平分$\angle ACB,$
> $\therefore \angle BCD=\angle NCD,$
> $\because CD=CD,$
> $\therefore \triangle CBD≌\triangle CND(SAS),$
> $\therefore BD=ND,\angle B=\angle CND,CB=CN,$
> ![题目配图](../../data/figures/renjiao/12_3a/rId63.png)
> $\because BC=9,AC=16,$
> $\therefore CN=9,AN=AC-CN=7,$
> $\because \angle CND=\angle NDA+\angle A,$
> $\therefore \angle B=\angle NDA+\angle A,$
> $\because \angle B=2\angle A,$
> $\therefore \angle A=\angle NDA,$
> $\therefore ND=NA,$
> $\therefore BD=AN=7.$
> 故选：$B.$
> 【点睛】本题考查的是全等三角形的判定与性质，等腰三角形的判定，掌握以上知识是解题的关键．

## 10. `sliced_rj_26_1a_t5_v5_2` → `model_inverse_variation_area`

- 来源：26.1 反比例函数【十大题型】（人教版）（教师版）.docx ·【题型5 反比例函数中k的几何意义（面积）】变式5-2
- 题型：choice；answer_final：D
- 结论：

**题干**

> （秦淮区期末）如图，点A是函数$y=\frac{2}{x}$图象上的任意一点，点B、C在反比例函数$y=\frac{k}{x}$的图象上．若AB∥x轴，AC∥y轴，阴影部分的面积为4，则k的值是（　　）
> ![题目配图](../../data/figures/renjiao/26_1a/rId67.png)
> A．2 B．3 C．4 D．6

**解答（前 1200 字）**

> 【分析】由反比例函数系数k的几何意义可得S_{阴影部分}＝S_{矩形ABMN}＝4，利用反比例函数图象上点的坐标特征，设点A的横坐标为a，用代数式表示MN、AM，列方程求解即可．
> 【解答】解：如图，延长CA交x轴于点N，过点B作BM⊥x轴，垂足为M，
> ∵S_{阴影部分}＝S_{△CON}+S_{矩形ABMN}﹣S_{△BOM}，而S_{△CON}＝S_{△BOM}$=\frac{1}{2}$|k|，
> ∴S_{阴影部分}＝S_{矩形ABMN}＝4，
> 设ON＝a，
> ∵点A在反比例函数y$=\frac{2}{x}$的图象上，
> ∴AN$=\frac{2}{a}=$BM，
> 又∵点B在反比例函数y$=\frac{k}{x}$的图象上，
> ∴OM$=\frac{ak}{2}$，
> ∴MN$=\frac{ak}{2}-$a，
> 由S_{阴影部分}＝S_{矩形ABMN}＝4得，
> （$\frac{ak}{2}-$a）$\times \frac{2}{a}=$4，
> 即k﹣2＝4，
> ∴k＝6，
> 故选：D．

## 11. `sliced_rj_26_1a_t6_v6_1` → `model_inverse_variation_area`

- 来源：26.1 反比例函数【十大题型】（人教版）（教师版）.docx ·【题型6 反比例函数系数k的几何意义（规律题）】变式6-1
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （路南区二模）如图，平面直角坐标系中，边长为1的正方形OAP_{1}B的顶点A、B分别在x轴、y轴上，点P_{1}在反比例函数$y=\frac{k}{x}(x＞0)$的图象上，过P_{1}A的中点B_{1}作矩形B_{1}AA_{1}P_{2}，使顶点P_{2}落在反比例函数的图象上，再过P_{2}A_{1}的中点B_{2}作矩形B_{2}A_{1}A_{2}P_{3}，使顶点P_{3}落在反比例函数的图象上，…，依此规律可得：
> ![题目配图](../../data/figures/renjiao/26_1a/rId71.png)
> （1）点P_{2}的坐标为 　　　　；
> （2）作出矩形B_{18}A_{17}A_{18}P_{19}时，落在反比例函数图象上的顶点P_{19}的坐标为 　　　　．

**解答（前 1200 字）**

> 【分析】（1）利用正方形的性质得到P_{1}（1，1），则可确定反比例函数的解析式为y$=\frac{1}{x}$，再利用点B_{1}的纵坐标为$\frac{1}{2}$，根据反比例函数图象上点的坐标特征得到点P_{2}的纵坐标为$\frac{1}{2}$，则点P_{2}横坐标为2；
> （2）同样方法得到点P_{3}的纵坐标为$\frac{1}{{2}^{2}}$，点P_{3}的横坐标为2^{2}，利用2的指数与P点的序号数的关系可得到点P_{19}的坐标．
> 【解答】解：（1）∵正方形OAP_{1}B的边长为1，
> ∴P_{1}（1，1），
> 把P_{1}（1，1）代入$y=\frac{k}{x}(x＞0)$的得到k＝1×1＝1，
> ∴反比例函数的解析式为y$=\frac{1}{x}$，
> ∵点B_{1}为P_{1}A的中点，
> ∴点B_{1}的纵坐标为$\frac{1}{2}$，
> ∵四边形B_{1}AA_{1}P_{2}为矩形，
> ∴点P_{2}的纵坐标为$\frac{1}{2}$，
> ∵点P_{2}在y$=\frac{1}{x}$的图象上，
> ∴点P_{2}横坐标为（2，$\frac{1}{2}$）；
> （2）∵点P_{2}横坐标为（2，$\frac{1}{2}$），点B_{2}为P_{2}A_{1}的中点，
> ∴点B_{2}的纵坐标为$\frac{1}{2}\times \frac{1}{2}=\frac{1}{{2}^{2}}$，
> ∵四边形B_{2}A_{1}A_{2}P_{3}为矩形，
> ∴点P_{3}的纵坐标为$\frac{1}{{2}^{2}}$，
> ∵点P_{3}在y$=\frac{1}{x}$的图象上，
> ∴点P_{3}的横坐标为2^{2}，
> •••，
> ∴点P_{19}的纵坐标为$\frac{1}{{2}^{18}}$，
> ∴点P_{19}的横坐标为2^{18}，
> 即P_{19}（2^{18}，$\frac{1}{{2}^{18}}$）．
> 故答案为：（2^{18}，$\frac{1}{{2}^{18}}$）．

## 12. `sliced_rj_12_4b_t5_v5_1` → `model_midpoint_rotation`

- 来源：12.4 全等三角形中的经典模型【六大题型】（人教版）（教师版）.docx ·【题型5 倍长中线模型】变式5-1
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （涪城区校级月考）如图，在△ABC中，D是BC边的中点，E是AD上一点，BE＝AC，BE的延长线交AC于F，求证：∠AEF＝∠EAF．
> ![题目配图](../../data/figures/renjiao/12_4b/rId45.png)

**解答（前 1200 字）**

> 【分析】延长AD到G使DG＝AD，连接BG，通过△ACD≌△GBD，根据全等三角形的性质得到∠CAD＝∠G，AC＝BG，等量代换得到BE＝BG，由等腰三角形的性质得到∠G＝∠BEG，即可得到结论．
> 【解答】解：如图，延长AD到G使DG＝AD，连接BG，
> 在△ACD与△GBD中，
> $\begin{cases}\begin{matrix}CD=BD\\\angle ADC=\angle BDG\\AD=DG\end{matrix}\end{cases}$，
> ∴△ACD≌△GBD，
> ∴∠CAD＝∠G，AC＝BG，
> ∵BE＝AC，
> ∴BE＝BG，
> ∴∠G＝∠BEG，
> ∵∠BEG＝∠AEF，
> ∴∠AEF＝∠EAF．
> ![题目配图](../../data/figures/renjiao/12_4b/rId46.png)

## 13. `sliced_rj_12_3a_t5_v5_1` → `model_midpoint_rotation`

- 来源：12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx ·【题型5 倍长中线模型】变式5-1
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （黑龙江哈尔滨·八年级哈尔滨风华中学校考期中）如图，$\triangle ABC$中，点D在$AC$上，$AD=3,AB+AC=10$，点E是$BD$的中点，连接$CE,\angle ACB=\angle ABC+2\angle BCE$，则$CD=$              ．
> ![题目配图](../../data/figures/renjiao/12_3a/rId51.png)

**解答（前 1200 字）**

> 【答案】$\frac{4}{3}$
> 【分析】如图，延长$CE$至F，使得$EF=CE$，交$AB$于点G，通过“边角边”证明$\triangle BEF≌\triangle DEC$，则$\angle F=\angle DCE,BF=DC$，根据题意与三角形的外角性质可得$\angle AGC=\angle DCE$，进而可得$AG=AC,BF=BG=CD$，设$BF=BG=CD=x$，根据题意得到关于x的方程，然后求解方程即可．
> 【详解】解：如图，延长$CE$至F，使得$EF=CE$，交$AB$于点G，
> ![题目配图](../../data/figures/renjiao/12_3a/rId52.png)
> ∵点E是$BD$的中点，
> ∴$BE=DE$，
> 在$\triangle BEF$与$\triangle DEC$中，
> $\left\{ \begin{array}{l}BE=DE\\\angle BEF=\angle DEC\\EF=EC\end{array}\right$，
> ∴$\triangle BEF≌\triangle DEC$，
> ∴$\angle F=\angle DCE,BF=DC$，
> ∵$\angle ACB=\angle ABC+2\angle BCE$，
> ∴$\angle DCE=\angle ACB-\angle BCE=\angle ABC+\angle BCE$，
> ∵$\angle AGC=\angle ABC+\angle BCE$，
> ∴$\angle AGC=\angle DCE$，
> ∴$\angle F=\angle DCE=\angle AGC=\angle BGF,AG=AC$，
> ∴$BF=BG=CD$，
> 设$BF=BG=CD=x$，
> ∵$AD=3,AB+AC=10$，
> ∴$\frac{10-x}{2}-3=x$，
> 解得$x=\frac{4}{3}$，
> 即$CD=\frac{4}{3}$．
> 故答案为：$\frac{4}{3}$
> 【点睛】本题主要考查全等三角形的判定与性质，等腰三角形的判定，三角形的外角性质，解此题的关键在于熟练掌握其知识点，根据中点作出适当的辅助线．

## 14. `sliced_rj_12_3a_t4_v4_2` → `model_three_equal_angles`

- 来源：12.3 全等三角形的九大经典模型【九大题型】（人教版）（教师版）.docx ·【题型4 一线三等角模型】变式4-2
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （上海·八年级专题练习）通过对数学模型“K字”模型或“一线三等角”模型的研究学习，解决下列问题：
> ![题目配图](../../data/figures/renjiao/12_3a/rId41.png)
> [模型呈现]如图1，$\angle BAD=90^{\circ}$，$AB=AD$，过点B作$BC\perp AC$于点C，过点D作$DE\perp AC$于点E．求证：$BC=AE$．
> [模型应用]如图2，$AE\perp AB$且$AE=AB$，$BC\perp CD$且$BC=CD$，请按照图中所标注的数据，计算图中实线所围成的图形的面积为________________．
> [深入探究]如图3，$\angle BAD=\angle CAE=90^{\circ}$，$AB=AD$，$AC=AE$，连接$BC$，$DE$，且$BC\perp AF$于点F，$DE$与直线$AF$交于点G．若$BC=21$，$AF=12$，则$\triangle ADG$的面积为_____________．

**解答（前 1200 字）**

> 【答案】[模型呈现]见解析；[模型应用]50；[深入探究]63
> 【分析】[模型呈现]证明$\triangle ABC≌\triangle DAE$，根据全等三角形的对应边相等得到$BC=AE$；
> [模型应用]根据全等三角形的性质得到$AP=BG=3$，$AG=EP=6,CG=DH=4$，$CG=BG=3$，根据梯形的面积公式计算，得到答案；
> [深入探究]过点D作$DP\perp AG$于P，过点E作$EQ\perp AG$交$AG$的延长线于Q，根据全等三角形的性质得到$DP=AF=12,EQ=AF=12,AP=BF,AQ=CF$，证明$\triangle DPG≌\triangle EQG$，得到$PG=GQ.$，进而求出$AG$，根据三角形的面积公式计算即可．
> 【详解】[模型呈现]证明：∵$\angle BAD=90^{\circ}$，
> ∴$\angle BAC+\angle DAE=90^{\circ}$，
> ∵$BC\perp AC,DE\perp AC$，
> ∴$\angle ACB=\angle DEA=90^{\circ}$，
> ∴$\angle BAC+\angle ABC=90^{\circ}$，
> ∴$\angle ABC=\angle DAE$，
> 在$\triangle ABC$和$\triangle DAE$中，
> $\left\{ \begin{array}{l}\angle ABC=\angle DAE\\\angle ACB=\angle DAE\\BA=AD\end{array}\right$，
> ∴$\triangle ABC≌\triangle DAE(AAS)$，
> ∴$BC=AE$；
> [模型应用]解：由[模型呈现]可知，$\triangle AEP≌\triangle BAG,\triangle CBG≌\triangle DCH$，
> ∴$AP=BG=3,AG=EP=6,CG=DH=4,CG=BG=3$，
> 则${S}_{实线围成的图形}=\frac{1}{2}(4+6)\times (3+6+4+3)-\frac{1}{2}\times 3\times 6-\frac{1}{2}\times 3\times 6-\frac{1}{2}\times 3\times 4-\frac{1}{2}\times 3\times 4=50$，
> ![题目配图](../../data/figures/renjiao/12_3a/rId42.png)
> 故答案为：50；
> [深入探究]过点D作$DP\perp AG$于P，过点E作$EQ\perp AG$交AG的延长线于Q，
> 由[模型呈现]可知，$\triangle AFB≌\triangle DPA,\triangle AFC≌\triangle EQA$，
> ∴$DP=AF=12,EQ=AF=12,AP

## 15. `sliced_rj_27_8a_t8_v8_1` → `model_three_equal_angles`

- 来源：27.8 相似三角形的常见模型【八大题型】（人教版）（教师版）.docx ·【题型8 一线三角型】变式8-1
- 题型：unknown；answer_final：None
- 结论：

**题干**

> （雨城区校级开学）如图，在等边△ABC中，P为BC上一点，D为AC上一点，且∠APD＝60°，2BP＝3CD，BP＝1．
> （1）求证△ABP∽△PCD；
> （2）求△ABC的边长．
> ![题目配图](../../data/figures/renjiao/27_8a/rId1432.png)

**解答（前 1200 字）**

> 【答案】（1）证明见解析；（2）3．
> 【详解】证明：（1）∵△ABC是等边三角形，
> ∴AB＝BC＝AC，∠B＝∠C＝60°，
> ∵∠BPA＋∠APD＋∠DPC＝180°且∠APD＝60°，
> ∴∠BPA＋∠DPC＝120°
> ∵∠DPC＋∠C＋∠PDC＝180°，
> ∴∠DPC＋∠PDC＝120°，
> ∴∠BPA＝∠PDC，∴△ABP∽△PCD ；
> ∵2BP＝3CD，且BP＝1，
> ∴![公式](../../data/figures/renjiao/27_8a/rId1433.png)，
> ∵△ABP∽△PCD
> ![公式](../../data/figures/renjiao/27_8a/rId1435.png)，
> 设![公式](../../data/figures/renjiao/27_8a/rId1437.png)，则![公式](../../data/figures/renjiao/27_8a/rId1439.png)，
> ![题目配图](../../data/figures/renjiao/27_8a/rId1441.png)
> ∴![公式](../../data/figures/renjiao/27_8a/rId1443.png)![公式](../../data/figures/renjiao/27_8a/rId1445.png)
> 经检验：![公式](../../data/figures/renjiao/27_8a/rId1447.png)是原方程的解，
> 所以三角形![公式](../../data/figures/renjiao/27_8a/rId1449.png)的边长为：3．

