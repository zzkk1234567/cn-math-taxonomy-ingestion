# 中考数学三轨自适应认知诊断与动态干预对压轴题迁移能力影响的小规模随机对照试验预注册方案
## Pre-registered Randomized Controlled Trial (RCT) Protocol: Evaluating the Impact of Trio-Track Adaptive Cognitive Diagnosis on Mathematics High-Stakes Transfer Problem-Solving

> **预注册对标规范 (Pre-registration Standard)**: OSF Preregistration Template / AsPredicted Standard  
> **研究领域**: 教育测量与学习分析 (Educational Measurement & Learning Analytics)  
> **干预技术**: 混合动力自适应诊断引擎 (NetworkX DAG + DINA 贝叶斯后验 + 三轨排程 50%补弱/30%覆盖/20%防遗忘)  
> **状态**: 预注册阶段 (Pre-registration / Stage 1 Protocol)  
> **发布日期**: 2026-11-10  

---

### 一、研究基本信息 (Study Information)

1. **研究标题 (Title)**:  
   三轨自适应认知诊断与变式训练对初中生中考数学压轴题迁移解题能力与知识保持率影响的集群分层随机对照试验。  
   *A Cluster-Stratified Randomized Controlled Trial on the Effects of Trio-Track Adaptive Cognitive Diagnosis on Transfer Problem Solving and Long-Term Retention in Junior High Mathematics.*

2. **研究主要假设 (Hypotheses)**:
   - **核心主效应假设 (H1: Immediate Transfer Effect)**:  
     在经历 4~6 周干预后，使用三轨自适应认知诊断系统（干预组）的初中三年级学生，在中考数学几何/函数压轴题综合迁移即时后测中的成绩，显著优于采用传统固定章节分块刷题的对照组学生。预先设定的标准化效应量（Hedges' $g$）预期落在 **$g \approx 0.15 \sim 0.25$** 区间（符合教育真实场景中高阶综合大题干预的稳健效应标准，具备高度教育实际意义）。
   - **防遗忘保持效应假设 (H2: Long-term Retention Effect)**:  
     在干预结束 4 周后的无干预延迟后测（4-Week Delayed Post-test）中，干预组凭借 20% 艾宾浩斯间隔复测排程机制，其知识与微技能保持率（Retention Rate）显著高于对照组，遗忘率相对下降 $\ge 15\%$ ($p < 0.05$)。
   - **顽固错误消除假设 (H3: High-Confidence Misconception Correction)**:  
     干预组针对“高信心错误”（High-Confidence Errors / 顽固错误图式）施加 2.0 倍补弱排程权重后，学生在同构变式题中的二次失误率降低超过 30%。

---

### 二、被试准入与样本量规划 (Participants & Power Analysis)

1. **目标群体与环境 (Target Population)**:  
   中国初中三年级（九年级）在校学生，处于中考一轮/二轮总复习备考阶段。

2. **样本量与统计功效 (Sample Size & Statistical Power)**:
   - 显著性水准 $\alpha = 0.05$（双尾检验），统计检验力 $1 - \beta = 0.80$；
   - 预期效应量 $g = 0.20$；
   - 考虑到真实教学场景中的平行班级集群效应（Cluster Design），设定班级内相关系数 $\text{ICC} \approx 0.05$；
   - 规划纳入 **2~4 个公立中学初三年级平行班**，每班约 35 人，总样本量 $N = 120 \sim 150$ 人；
   - 按照基线前测成绩进行班内分层随机分配（Stratified Randomization within Class），保证每个班级内部干预组与对照组样本量 1:1 对等（干预组 $n \approx 70$，对照组 $n \approx 70$），最大限度消除班级授课教师主效应与教学进度的混杂偏倚。

3. **被试准入标准 (Inclusion Criteria)**:
   - 注册在籍的初三年级学生；
   - 具备基本的计算机/平板或移动端日常学习设备访问条件；
   - 获得学生法定监护人签署的《未成年人监护人知情同意与数据授权书》（遵循《个人信息保护法》第31条）。

4. **排除与剔除标准 (Exclusion & Drop-out Criteria)**:
   - 严重缺考基线前测或后测的学生；
   - 干预期间累计练习时长不足预定方案 50% 的极低依从性样本（在符合方案集 PP 中剔除，但仍纳入意向性分析 ITT）。

---

### 三、实验设计与干预条件 (Design & Intervention Conditions)

1. **实验设计架构 (Experimental Design)**:  
   单盲、班内分层随机对照试验（Pretest-Posttest-Delayed Posttest Randomized Controlled Design）。

```
        ┌────────────────────────────────────────────────────────┐
        │  基线前测 (Pre-test, 100分) + 监护人隐私知情同意授权   │
        └───────────────────────────┬────────────────────────────┘
                                    │ 分层随机化 (Stratified by Baseline Score)
                 ┌──────────────────┴──────────────────┐
                 ▼                                     ▼
   ┌───────────────────────────┐         ┌───────────────────────────┐
   │    干预组 (Treatment)     │         │     对照组 (Control)      │
   │  三轨自适应认知诊断系统   │         │    传统章节分块刷题组     │
   │ 50%补弱/30%覆盖/20%防遗忘 │         │ 固定顺序题单 + 静态全解   │
   │  G6启发式支架 + 首错归因  │         │ (无三轨/无贝叶斯更新)     │
   │    每周 3 次 × 20 分钟    │         │    每周 3 次 × 20 分钟    │
   └─────────────┬─────────────┘         └─────────────┬─────────────┘
                 │            持续 4~6 周              │
                 └──────────────────┬──────────────────┘
                                    ▼
        ┌────────────────────────────────────────────────────────┐
        │ 综合迁移即时后测 (Post-test, 100分, 压轴几何/函数变式) │
        └───────────────────────────┬────────────────────────────┘
                                    │ 间隔 4 周无干预
                                    ▼
        ┌────────────────────────────────────────────────────────┐
        │ 4 周延迟后测 (4-Week Delayed Post-test, 检验抗遗忘率)  │
        └────────────────────────────────────────────────────────┘
```

2. **干预组条件 (Treatment Condition: Trio-Track Adaptive)**:
   - 系统支持：运行初中数学自适应三轨动态测评系统（`api_server.py` + `adaptive.html`）；
   - 动态排程：每轮测评严格执行 **50% 靶向补弱（追踪薄弱微技能） + 30% 盲区覆盖（探索未测母题拓扑） + 20% 间隔防遗忘（艾宾浩斯复测）**；
   - 认知诊断：做错题目强制触发第一错误微技能归因（首错诊断），DINA 贝叶斯模型实时更新微技能后验概率；
   - 认知阶梯支架：提供 H0~H2 启发式提问，严格遵循 G6 硬门禁协议，严禁直接泄露最终全解答案。

3. **对照组条件 (Control Condition: Blocked Practice)**:
   - 题库同源：采用完全相同的初中数学中考母题切片题库；
   - 练习方式：采用传统教学主流的“按章节知识点分块固定顺序刷题”（Blocked Practice）；
   - 反馈机制：做题后直接提供标准文本全解与答案，不具备三轨自适应算法、不执行贝叶斯后验追踪、不安排艾宾浩斯复测队列。

---

### 四、测评工具与变量测量 (Instruments & Measurement)

1. **基线前测 (Pre-test)**:  
   初三期末数学综合试卷（100分制），涵盖数与代数、图形与几何核心概念，测量学生初始能力协变量。

2. **综合迁移即时后测 (Post-test)**:  
   压轴题综合变式试卷（100分制），重点考查压轴第 27 题几何手拉手模型/旋转全等综合探究、第 28 题二次函数与动点最值综合。试卷分为：
   - 近迁移题（Near Transfer）：题干情境微调，结构同构；
   - 远迁移题（Far Transfer）：深层数学思想迁移（如共顶点等腰直角三角形旋转至钝角变式）。

3. **4 周延迟后测 (Delayed Post-test)**:  
   在干预终止 4 周后实施，试卷难度、题型结构与即时后测严格等价，用于计算长期技能保留率。

---

### 五、统计分析方案预注册 (Pre-registered Statistical Analysis Plan)

1. **基线协变量平衡检验 (Baseline Balance Check)**:  
   采用独立样本 $t$ 检验与标准化均值差（SMD）核查干预组与对照组在前测基线上的平衡性。若 $|SMD| < 0.10$ 且 $p > 0.05$，确认协变量平衡达成。

2. **主假设检验模型：协方差分析 (ANCOVA Model)**:  
   为有效控制学生个体基线差异、提高检验统计功效，预先确定以 **ANCOVA（协方差分析模型）** 作为主要假设检验模型：
   $$Y_{post} = \beta_0 + \beta_1 \cdot \text{Treatment} + \beta_2 \cdot Y_{pre} + \epsilon$$
   - 因变量 $Y_{post}$：即时后测综合得分；
   - 自变量 $\text{Treatment}$：虚拟变量（干预组=1，对照组=0）；
   - 协变量 $Y_{pre}$：基线前测得分（必须通过方差齐性与回归斜率同质性检验）；
   - 统计量报告：报告干预主效应回归系数 $\beta_1$、标准误 $SE$、协方差分析 $F$ 值、$p$ 值及偏 $\eta^2$。

3. **效应量度量：小样本无偏校正 Hedges' $g$**:  
   计算经过小样本偏差校正的 Hedges' $g$ 及其 95% 置信区间：
   $$g = \frac{\bar{X}_T - \bar{X}_C}{s_{pooled}^*} \times \left(1 - \frac{3}{4(N - 2) - 1}\right)$$
   其中 $s_{pooled}^* = \sqrt{\frac{(n_T - 1)s_T^2 + (n_C - 1)s_C^2}{n_T + n_C - 2}}$。

4. **延迟后测保持率分析 (Retention Analysis)**:  
   定义个体技能保持率为 $\text{Retention} = \frac{Y_{delayed}}{Y_{post}} \times 100\%$，采用 ANCOVA 检验两组保持率的统计显著性差异。

5. **缺失值与敏感性分析 (Missing Data & Sensitivity Analysis)**:  
   - 意向性分析原则（ITT: Intention-To-Treat）：所有被随机分配的学生均纳入主分析；
   - 符合方案集（PP: Per-Protocol）：仅纳入完成 $\ge 80\%$ 课时练习的学生进行敏感性校验。

---

### 六、伦理与数据安全规范 (Ethics & Compliance)

1. 遵循《中华人民共和国个人信息保护法》不满 14 周岁未成年人个人信息处理专门要求；
2. 实验全程不记录学生身份证号、人脸及真实姓名，采用本地匿名客户端 ID；
3. 支持监护人一键物理行使被遗忘权（通过 `/api/privacy/erase` 接口），任何中途撤回同意的被试数据将被物理彻底擦除。
