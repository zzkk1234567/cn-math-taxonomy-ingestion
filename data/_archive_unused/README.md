# 本目录内容说明（2026-12-05 归档）

## slice_ep_map.json

**来源**：由 `scripts/wp6c_relabel_models_and_ep.py` 在 2026-11-27 06:18 生成，原本放在
`data/mappings/slice_ep_map.json`。当时用户完全不知情，是一次绕过了本工程既定标准流程
（`migrate_slices_v3.py` 的补丁/标签/决策重放机制）的旁路改动，事后在 2026-12-05 核实
"重放阻断问题"时才发现。

**内容**：为当时活跃池 1844 道题目，按正则+关键词规则打上了一套自制的 12 个粗粒度"考点"
（`EP.QUAD_FUNC.AXIS_DISTANCE_EXTREMA` 等）标签。

**为什么挪出 `data/mappings/`，而不是留在原处**：`data/mappings/` 目录是专门给"教材版本
对照表"用的（详见 `docs/edition-mappings.md`），`validate.py` 的 `check_mapping_files()`
会用教材对照的格式规则（必须有 `edition`/`label`/`status`/`entries[].topicId` 等字段）去
检查这个目录下的每个文件。`slice_ep_map.json` 的内容和教材版本对照毫无关系，只是被放错了
目录，导致每次跑 `validate.py` 都报 4 条格式错误。

**为什么不直接删除**：
1. 没有任何代码读取这个文件——搜索了整个仓库（`scripts/`、`engine/`、`diagnose/`），
   只有生成它的脚本提到它，题库引擎、导出脚本、学生用的自适应练习前端都不依赖它。
2. 但它的内容本身不是垃圾（1844 条规则打分结果），万一以后想复用这套"考点"概念，直接
   删除会造成不可逆的信息丢失，所以原样保留、只是挪出会触发错误校验的目录。
3. 需要特别说明：项目里还有一套**独立的、更细粒度、按解题步骤生成的考点体系**
   （`data/step_dags.json` 驱动，前端 `diagnose/adaptive.html` 在用，例如
   `EP.INEQUALITY.SOLVE`"解一元一次不等式"），和这份文件里的 12 个粗粒度考点编号
   **是两套完全不同、互不兼容的分类，只是巧合都叫"EP"前缀**。本文件归档后，
   **不要**把它和 `step_dags.json` 那套体系混用或合并。

**处置**：原样移动到 `data/_archive_unused/slice_ep_map.json`（本文件所在位置），不删除、
不修改内容。生成脚本 `scripts/wp6c_relabel_models_and_ep.py` 保留在 `scripts/` 目录，
作为该脚本曾经做过什么的记录。
