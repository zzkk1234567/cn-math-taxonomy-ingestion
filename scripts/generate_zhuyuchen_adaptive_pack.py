# -*- coding: utf-8 -*-
"""
生成朱雨辰同学期中试卷靶向 35 分钟变式自适应训练三件套
重点靶向：判别式展开与负根分布、二次函数区间最值、旋转线段勾股计算、中点几何模型
"""
import os
import sys
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "engine"))

from engine.export_adaptive_packs import export_from_exam_analyzer, OUTPUT_DIR

EXAM_POINTS_FILE = os.path.join(ROOT, "data", "zhuyuchen_exam_points.json")
OUTPUT_PACK_DIR = os.path.join(ROOT, "output", "zhuyuchen_midterm_targeted_pack_35m")

if not os.path.exists(OUTPUT_PACK_DIR):
    os.makedirs(OUTPUT_PACK_DIR, exist_ok=True)

print(f"正在加载考点文件: {EXAM_POINTS_FILE}")
print(f"输出目标路径: {OUTPUT_PACK_DIR}")

result = export_from_exam_analyzer(
    exam_points_path=EXAM_POINTS_FILE,
    output_dir=OUTPUT_PACK_DIR,
    profile="beijing_100",
    mock_mode=True,
    days_to_exam=10
)

print("\n=== 导出执行结果 ===")
print("Status:", result["status"])
print("Message:", result["message"])
print("Exam points count:", result["exam_points_count"])
print("\n[靶向攻坚考点 Top 5]")
for wp in result["weak_points_targeted"]:
    print(f" - {wp['name']} (章节: {wp['chapter']})")

print("\n[精选 35 分钟五段式自适应试题]")
for i, q in enumerate(result["selected_questions"]):
    print(f" {i+1}. [{q['difficulty']}/{q['variation_type']}] ID: {q['id']} - {q['name']} (模型: {q['model_id']})")

print("\n[生成的自适应试卷三件套文件清单]")
for k, v in result["files"].items():
    print(f" - {k}: {v}")

# 输出简要 JSON 结果以便上层读取
summary_path = os.path.join(OUTPUT_PACK_DIR, "generation_summary.json")
with open(summary_path, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print(f"\n全部生成完毕，摘要已写入: {summary_path}")
