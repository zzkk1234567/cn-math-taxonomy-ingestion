# -*- coding: utf-8 -*-
"""
test_layout_and_cross_page.py
行动 1 单元测试：双栏自适应分栏与基于题号的状态机跨页拓扑树算法验证

测试矩阵：
1. test_single_column_detection: 单栏页面自适应识别与 Y 轴流式排序
2. test_two_column_detection_and_ordering: 双栏自适应检测与“左栏优先->右栏流转”阅读流重排
3. test_column_aware_figure_binding: 同 Y 轴双栏试卷图片隔离性（右栏图片绝不串挂给左栏题目）
4. test_cross_page_topology_tree_inheritance: 跨页大题状态机拓扑树上下文继承（Page N+1 无新题号继承 Page N）
5. test_cross_page_header_figure_recall: 跨页顶部辅助线配图精准召回与绑定
"""

import sys
import os
import unittest
from typing import Dict, Any, List

# 将 cn-math-taxonomy 加入导入路径
TAXONOMY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(TAXONOMY_ROOT, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from ingest_10yr_teacher_exam import (
    LayoutColumnDetector,
    QuestionTopologyTree,
    bind_figures_to_questions,
    classify_image_column,
    COLUMN_LEFT,
    COLUMN_RIGHT,
    COLUMN_SPAN
)


class TestLayoutAndCrossPage(unittest.TestCase):
    def setUp(self):
        self.page_w = 600.0
        self.page_h = 800.0

    def test_single_column_detection(self):
        """测试 1: 单栏页面自适应识别与 Y 轴排序"""
        blocks = [
            {"pno": 1, "x0": 50.0, "x1": 550.0, "y0": 200.0, "y1": 250.0, "text": "第2段内容"},
            {"pno": 1, "x0": 50.0, "x1": 550.0, "y0": 100.0, "y1": 150.0, "text": "第1段内容"},
            {"pno": 1, "x0": 50.0, "x1": 550.0, "y0": 300.0, "y1": 350.0, "text": "第3段内容"},
        ]
        sorted_b, is_two_col, split_x = LayoutColumnDetector.detect_and_sort_page_blocks(self.page_w, blocks)
        self.assertFalse(is_two_col, "全宽段落应正确判定为单栏页面")
        self.assertEqual(len(sorted_b), 3)
        self.assertEqual(sorted_b[0]["text"], "第1段内容")
        self.assertEqual(sorted_b[1]["text"], "第2段内容")
        self.assertEqual(sorted_b[2]["text"], "第3段内容")
        for b in sorted_b:
            self.assertEqual(b["col_idx"], COLUMN_SPAN)

    def test_two_column_detection_and_ordering(self):
        """测试 2: 双栏自适应检测与阅读流重排（左栏先排，右栏后排）"""
        blocks = [
            # 顶部跨栏大标题
            {"pno": 1, "x0": 50.0, "x1": 550.0, "y0": 60.0, "y1": 80.0, "text": "专题一 选择代数真题汇编"},
            # 右栏文本块（y 较小，但在右栏）
            {"pno": 1, "x0": 320.0, "x1": 550.0, "y0": 100.0, "y1": 150.0, "text": "2. （2023北京）右栏第2题题干"},
            {"pno": 1, "x0": 320.0, "x1": 550.0, "y0": 160.0, "y1": 200.0, "text": "【解答】右栏第2题解答"},
            # 左栏文本块（y 较大，但在左栏）
            {"pno": 1, "x0": 50.0, "x1": 280.0, "y0": 120.0, "y1": 170.0, "text": "1. （2022北京）左栏第1题题干"},
            {"pno": 1, "x0": 50.0, "x1": 280.0, "y0": 180.0, "y1": 220.0, "text": "【解答】左栏第1题解答"},
        ]
        sorted_b, is_two_col, split_x = LayoutColumnDetector.detect_and_sort_page_blocks(self.page_w, blocks)
        self.assertTrue(is_two_col, "包含明显左右分块时自适应判定为双栏页面")
        self.assertAlmostEqual(split_x, 300.0, delta=25.0)

        # 检查排序顺序：顶部标题 -> 左栏题干 -> 左栏解答 -> 右栏题干 -> 右栏解答
        texts = [b["text"] for b in sorted_b]
        self.assertEqual(texts[0], "专题一 选择代数真题汇编")
        self.assertIn("左栏第1题题干", texts[1])
        self.assertIn("左栏第1题解答", texts[2])
        self.assertIn("右栏第2题题干", texts[3])
        self.assertIn("右栏第2题解答", texts[4])

    def test_column_aware_figure_binding(self):
        """测试 3: 空间栏位一致性防串挂（右栏图片绝不绑定左栏相同 Y 区间题目）"""
        # 构建两道处于相同 Y 区间 [100, 300] 的题目，一道在左栏，一道在右栏
        q_left = {
            "qnum": 1,
            "section": "几何选择",
            "start_pno": 1,
            "pno_span": [1, 1],
            "prompt_lines": ["1. （2023北京）已知在左栏直角三角形ABC中..."],
            "analysis_lines": [],
            "solution_lines": ["【解答】左栏解答计算过程..."],
            "comment_lines": [],
            "prompt_ranges": [(1, COLUMN_LEFT, 100.0, 180.0, 50.0, 280.0)],
            "sol_ranges": [(1, COLUMN_LEFT, 190.0, 260.0, 50.0, 280.0)],
        }
        q_right = {
            "qnum": 2,
            "section": "几何选择",
            "start_pno": 1,
            "pno_span": [1, 1],
            "prompt_lines": ["2. （2023北京）如图，右栏四边形ABCD为平行四边形..."],
            "analysis_lines": [],
            "solution_lines": ["【解答】右栏解答证明过程..."],
            "comment_lines": [],
            "prompt_ranges": [(1, COLUMN_RIGHT, 100.0, 180.0, 320.0, 550.0)],
            "sol_ranges": [(1, COLUMN_RIGHT, 190.0, 260.0, 320.0, 550.0)],
        }

        # 构造一张仅位于右栏的图片（x0=330, x1=500, y0=110, y1=170）
        class FakeRect:
            def __init__(self, x0, y0, x1, y1):
                self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
                self.width = x1 - x0
                self.height = y1 - y0

        right_img = {
            "xref": 101,
            "rect": FakeRect(330.0, 110.0, 500.0, 170.0),
            "x0": 330.0, "x1": 500.0, "y0": 110.0, "y1": 170.0,
            "path": "figures/10yr_exam/p1_right_fig.png"
        }
        page_images = {1: [right_img]}
        page_layout_info = {1: (True, 300.0, 600.0)}

        processed = bind_figures_to_questions([q_left, q_right], page_images, page_layout_info)
        self.assertEqual(len(processed), 2)

        # 验证：左栏题目配图为空，右栏题目成功挂接该配图
        res_left = [q for q in processed if q["qnum"] == 1][0]
        res_right = [q for q in processed if q["qnum"] == 2][0]

        self.assertEqual(res_left["prompt_figures"], [], "左栏题目不应串挂同 Y 轴的右栏图片")
        self.assertEqual(res_right["prompt_figures"], ["figures/10yr_exam/p1_right_fig.png"], "右栏题目应准确绑定右栏图片")

    def test_cross_page_topology_tree_inheritance(self):
        """测试 4: 跨页大题状态机拓扑树（Page 1 跨到 Page 2，未见新题号继承上下文）"""
        tree = QuestionTopologyTree()
        # Page 1 题干与小问(1)
        tree.process_block({
            "pno": 1, "col_idx": COLUMN_SPAN, "y0": 600.0, "y1": 700.0, "x0": 50.0, "x1": 550.0,
            "text": "28. （2022北京）在平面直角坐标系中，抛物线 y=ax^2+bx+c 经过点 A(1, 0)..."
        })
        tree.process_block({
            "pno": 1, "col_idx": COLUMN_SPAN, "y0": 710.0, "y1": 750.0, "x0": 50.0, "x1": 550.0,
            "text": "【分析】(1) 待定系数法求抛物线解析式；"
        })
        # Page 2 跨页继续解答小问(2)与点评，无新大题题号
        tree.process_block({
            "pno": 2, "col_idx": COLUMN_SPAN, "y0": 70.0, "y1": 250.0, "x0": 50.0, "x1": 550.0,
            "text": "【解答】(2) 由题意设直线解析式，联立方程组可得..."
        })
        tree.process_block({
            "pno": 2, "col_idx": COLUMN_SPAN, "y0": 260.0, "y1": 300.0, "x0": 50.0, "x1": 550.0,
            "text": "【点评】本题考查了二次函数综合题与动态存在性..."
        })

        questions = tree.finish()
        self.assertEqual(len(questions), 1, "跨页大题应合并为同一大题")
        q = questions[0]
        self.assertEqual(q["qnum"], 28)
        self.assertEqual(q["start_pno"], 1)
        self.assertEqual(q["pno_span"], [1, 2], "大题跨页范围应覆盖 Page 1 至 Page 2")
        self.assertTrue(any("【解答】(2)" in s for s in q["solution_lines"]), "Page 2 的解答内容应成功归属大题 28")

    def test_cross_page_header_figure_recall(self):
        """测试 5: 跨页顶部辅助线配图精准召回与绑定"""
        class FakeRect:
            def __init__(self, x0, y0, x1, y1):
                self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
                self.width = x1 - x0
                self.height = y1 - y0

        # 大题在 Page 1 开始，Page 2 解答文字在 y0=220 开始
        q = {
            "qnum": 25,
            "section": "几何综合",
            "start_pno": 1,
            "pno_span": [1, 2],
            "prompt_lines": ["25. （2021北京）如图，在四边形ABCD中，AB=AD..."],
            "analysis_lines": [],
            "solution_lines": ["【解答】证明：如图2所示，延长AD交BC于点E..."],
            "comment_lines": [],
            "prompt_ranges": [(1, COLUMN_SPAN, 600.0, 750.0, 50.0, 550.0)],
            "sol_ranges": [(2, COLUMN_SPAN, 220.0, 400.0, 50.0, 550.0)],
        }
        # Page 2 顶部的辅助线示意图 (y0=70, y1=200，先于解答正文)
        header_img = {
            "xref": 205,
            "rect": FakeRect(150.0, 70.0, 450.0, 200.0),
            "x0": 150.0, "x1": 450.0, "y0": 70.0, "y1": 200.0,
            "path": "figures/10yr_exam/p2_sol_fig.png"
        }
        page_images = {2: [header_img]}
        page_layout_info = {1: (False, 300.0, 600.0), 2: (False, 300.0, 600.0)}

        processed = bind_figures_to_questions([q], page_images, page_layout_info)
        self.assertEqual(len(processed), 1)
        res_q = processed[0]
        # 验证该跨页顶部图被精准召回并归属为解答配图
        self.assertIn("figures/10yr_exam/p2_sol_fig.png", res_q["solution_figures"], "跨页顶部图片应成功召回为解答辅助线图")


if __name__ == "__main__":
    unittest.main()
