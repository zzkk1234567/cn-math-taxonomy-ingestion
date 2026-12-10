# ADR-001：主库两级稳态架构、正交元数据治理与多源 RCC-5 溯源对齐规范

- **状态**：已采纳（Accepted）
- **决策日期**：2026-12-09
- **适用范围**：`cn-math-taxonomy` 切片题库、标注管线、覆盖度门禁与教学报告视图层

---

## 一、背景与实盘基线

在评估“是否应将考点（EP）新增为独立第三级分类层级”的过程中，结合教育数据挖掘（EDM）实证文献与本仓 2026-12 实盘体检数据，确认以下核心事实：

1. **最新实盘基线**（详见 [coverage_webb_kpn_report.md](../reports/slice_quality/coverage_webb_kpn_report.md)）：
   - 题库总量 **5,077** 题，活跃池（`usable` + `verified`）**2,928** 题；
   - 九上圆章节 30 个初中主干知识点经 WP1g/WP1h 与同步卷补库后，Webb Range 已达 **90.0%（27/30）**（≥5 题占 **76.7%**）；
   - 但全初中 369 个正式知识点（`cnm_001`–`cnm_369`）整体 Webb Range 仅 **64.5%（238/369）**（处于 Webb「可接受」边缘），≥5 题扎实覆盖仅 **45.5%（168/369）**，存在 **131 个零题盲区**与 **0.7537** 的高基尼分布失衡。
2. **方法论核心风险**：
   - 在底层题库强行新增概念边界模糊的第三级“考点”分类，会引发标注一致性（Kappa）下降、长尾样本稀疏化与跨地区考纲维护成本飙升；
   - 纯规则+IDF 标注在“已有模型 × 已有知识点的新组合”（Compositional Generalization）上存在准确率断崖；
   - 仅依赖随机 60 题抽检单只能验证标注精度（Precision），无法检测章节覆盖缺口（Range）与分布失衡（Balance）。

---

## 二、核心架构决策

### 决策 1：主库坚持“宏观模型 + 微观技能（KC）”两级稳态，拒绝新增第三级强制“考点”字段
- [slice.schema.json](../schemas/slice.schema.json) 的 `labels` 严格维持 `model_id`（19 个宏观解题模型）+ `skills`（369 个初中课标微技能 KC）两级结构；
- **禁止**在主库 `labels` 中新增强制必填的 `exam_point_id` 分类层级，确保标注信度与诊断引擎 Q 矩阵的统计稳定性。

### 决策 2：正交元数据与只读教学视图解耦（禁止动词正则自动打 Bloom 层级）
- **考频、分值权重与大纲地位下沉为知识点正交元数据**：由 [build_topic_exam_meta.py](../scripts/build_topic_exam_meta.py) 确定性生成 [topic_exam_meta.json](../data/topic_exam_meta.json)，为全部 369 个初中知识点提供 `syllabus_tier`、`beijing_exam_frequency`、`score_weight_proxy` 与 `coverage_health`，与 [topics.json](../data/topics.json) 100% 向后兼容；
- **EP（Exam Point）严格限定为教学呈现与诊断聚合的只读视图（View）**：[label_bank.json](../data/label_bank.json) 保持既有 12 个期中 EP 契约不动，扩展教学视图统一收口于 [ep_teaching_views.json](../data/ep_teaching_views.json)，不再散落硬编码于业务报告脚本中；
- **硬性禁令**：依据 Bloom 实证研究（超半数考题不含动作动词且知识类型与认知过程非正交），**严禁编写基于题干动词关键词的正则规则去自动生成 Bloom 认知层级标签**。

### 决策 3：标注缺口三类分流与向量语义协同治理
- [wp6b_relabel_skills.py](../scripts/wp6b_relabel_skills.py) 引入逐题置信度与 margin 门控，并通过 `--triage` 对接向量检索库自动输出 [wp6b_triage_review.md](../reports/slice_quality/wp6b_triage_review.md)，将待审题明确分流为三类：
  1. **Type 1 · 表述漂移（Concept Drift）**：文本完整且向量近邻相似度 `≥ 0.72` → 扩充 `wp6b` 的 `LEX` 同义词表正则，**不扩 taxonomy**；
  2. **Type 2 · 组合新颖性（Compositional Novelty）**：文本完整且向量近邻相似度在 `[0.45, 0.72)` → 采纳 Top-3 语义近邻推荐人工核验，**不扩 taxonomy**；
  3. **Type 3 · 真正新类别 / 纯图缺字（Novel Class / Visual-Only）**：纯图缺字（`3a_visual_only`）走视觉补标；低相似度（`< 0.45`，`3b_novel_candidate`）纳入季度专家评审池，仅在形成稳定新语义聚类时才评审扩展 taxonomy。

### 决策 4：常态化覆盖度双维门禁（Webb Range + Balance + KPN）与建设定位诚实分层
- 由 [audit_coverage_webb_kpn.py](../scripts/audit_coverage_webb_kpn.py) 常态化产出按年级、领域、章节的 Webb Range（红线 `<50%`、可接受 `50–66%`、良好 `≥67%`）、Gini 均衡度与 KPN 共现拓扑指标；
- 正式区分题库双层定位：**九上核心章节与北京中考/名校实战提分池（高覆盖强项）** vs **全学段教材同步覆盖池（当前 64.5% Range，后续按“先填 0 题盲区 → 再补 <5 题稀疏区 → 最后补 KPN 孤立节点联动题”顺序定向投放）**。

### 决策 5：多源教辅子题型合并的 RCC-5 五态无损溯源对齐规范
当融合多套教辅或名校讲义（如人教同步 `rj`、北京期末 `wp1g`、专题讲义 `wp1h`、期中卷 `wp1i`）且各来源子题型边界互相重叠时：
1. **无损溯源**：每道切片的 `provenance` 字段永久保留原始来源的章节与子题型路径，严禁覆写销毁；
2. **RCC-5 五态显式映射**：外部来源子题型与本库 `cnm_xxx` / `model_id` 对齐时，不得强行做“等价覆盖”，须采用五种互斥关系标注：
   - `EQ`（恰好相等 / Congruence）
   - `IN`（外部子题型包含于本库概念 / Inclusion）
   - `INV_IN`（外部子题型包含多个本库概念 / Inverse Inclusion）
   - `OVERLAP`（部分重叠，须在映射中显式注明交集与各自独有范围）
   - `DISJOINT`（互斥，记录为覆盖缺口待评审）
3. **标准映射 JSON 模板**（未来接入新教辅对齐表时遵循）：
```json
{
  "source_name": "示例教辅_九上第24章圆",
  "source_subtype": "垂径定理与折叠综合",
  "rcc5_relation": "OVERLAP",
  "target_skills": ["cnm_251", "cnm_319"],
  "target_model_id": null,
  "overlap_note": "同时涵盖垂径定理与翻折勾股，原教辅未单独拆分纯垂径计算"
}
```
