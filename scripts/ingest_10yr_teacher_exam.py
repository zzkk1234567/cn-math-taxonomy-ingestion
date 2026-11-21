# -*- coding: utf-8 -*-
"""
ingest_10yr_teacher_exam.py
2026十年中考三年模拟汇编（教师版18专题总合并761页PDF）真题与大题结构化摄入与微任务切片流水线。

优化与增强特性 (Layout & Topology Enhancement):
1. 自适应 X 轴分栏检测算法 (LayoutColumnDetector)：
   - 分析页面文本块与几何元素 X 轴空间分布，自适应切分左右栏；
   - 解决双栏试卷左右栏阅读流混乱问题，先左栏后右栏流式重排；
2. 基于题号的状态机跨页拓扑树算法 (QuestionTopologyTree)：
   - 跨页大题生命周期追踪：大题跨页未检测到新题号时，严格继承上一题的活跃上下文；
   - 跨页顶部几何辅助线配图精准捕获与召回；
3. 空间-拓扑二维题图绑定算法 (Column-Aware & Vertical Distance Matcher)：
   - 引入栏位一致性（Column Consistency）约束，防止同 Y 轴双栏图片串挂；
   - 兼容全宽跨栏大图与单栏小图；
4. 保持下游 Q 矩阵、微任务 (1)(2)(3) 问切片与数据防篡改一致性。
"""

import os
import re
import json
import fitz
from typing import Dict, List, Optional, Any, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE_ROOT = os.path.dirname(ROOT)
PDF_PATH = os.path.join(
    WORKSPACE_ROOT,
    "2026十年中考三年模拟汇编",
    "教师版合并PDF",
    "2026十年中考三年模拟汇编_教师版_18专题总合并.pdf"
)
FIGURES_DIR = os.path.join(ROOT, "data", "figures", "10yr_exam")
SLICED_JSON_PATH = os.path.join(ROOT, "data", "sliced_mother_questions.json")
TOPICS_PATH = os.path.join(ROOT, "data", "topics.json")
MODELS_PATH = os.path.join(ROOT, "data", "models.json")

# 栏位枚举定义
COLUMN_LEFT = 0
COLUMN_RIGHT = 1
COLUMN_SPAN = 2

# 专题与微技能/模型映射规则
TOPIC_KNOWLEDGE_MAP = [
    (re.compile(r"选择代数|代数式|实数|化简"), "model_linear_function_extremum", ["cnm_032", "cnm_036", "cnm_091"]),
    (re.compile(r"方程|不等式|根的判别式"), "model_quadratic_geometric_synthesis", ["cnm_094", "cnm_095", "cnm_219"]),
    (re.compile(r"一次函数"), "model_linear_function_extremum", ["cnm_201", "cnm_202", "cnm_205"]),
    (re.compile(r"反比例"), "model_inverse_variation_area", ["cnm_237", "cnm_238", "cnm_240"]),
    (re.compile(r"二次函数"), "model_quadratic_geometric_synthesis", ["cnm_229", "cnm_231", "cnm_235"]),
    (re.compile(r"选择几何|全等|三角形"), "model_hand_in_hand", ["cnm_131", "cnm_132", "cnm_164"]),
    (re.compile(r"四边形|平行四边形"), "model_midpoint_rotation", ["cnm_180", "cnm_183", "cnm_250"]),
    (re.compile(r"圆|切线"), "model_hidden_apollonius_circle", ["cnm_252", "cnm_363", "cnm_364"]),
    (re.compile(r"相似"), "model_three_equal_angles", ["cnm_260", "cnm_262", "cnm_318"]),
    (re.compile(r"几何探究|旋转|对称|折叠"), "model_hand_in_hand", ["cnm_165", "cnm_334", "cnm_349"]),
    (re.compile(r"最值|饮马|阿氏圆"), "model_hidden_apollonius_circle", ["cnm_132", "cnm_235", "cnm_334"]),
    (re.compile(r"新定义|阅读理解"), "model_linear_function_extremum", ["cnm_201", "cnm_235", "cnm_349"]),
    (re.compile(r"统计|概率"), "model_linear_function_extremum", ["cnm_050", "cnm_084", "cnm_115"]),
    (re.compile(r"尺规作图"), "model_hand_in_hand", ["cnm_164", "cnm_131", "cnm_250"])
]


def get_topic_mapping(section_title: str, text: str) -> Tuple[str, List[str]]:
    combined = f"{section_title} {text}"
    for pat, mid, sks in TOPIC_KNOWLEDGE_MAP:
        if pat.search(combined):
            return mid, sks
    return "model_linear_function_extremum", ["cnm_201", "cnm_202"]


def clean_str(s: str) -> str:
    if not s:
        return ""
    s = s.replace("\r", "\n").replace("\u3000", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n+", "\n", s)
    return s.strip()


class LayoutColumnDetector:
    """自适应 X 轴分栏检测与页面文本阅读顺序重排"""

    @staticmethod
    def detect_and_sort_page_blocks(
        page_width: float,
        blocks: List[Dict[str, Any]],
        split_ratio: float = 0.5
    ) -> Tuple[List[Dict[str, Any]], bool, float]:
        """
        基于 X 轴分布密度自适应切分左右栏并重排阅读顺序。
        返回: (sorted_blocks, is_two_col, split_x)
        """
        if not blocks:
            return [], False, page_width * split_ratio

        default_split_x = page_width * split_ratio

        left_blocks = []
        right_blocks = []
        span_blocks = []

        for b in blocks:
            w = b["x1"] - b["x0"]
            if w >= page_width * 0.62 or (b["x0"] < default_split_x - 35 and b["x1"] > default_split_x + 35):
                span_blocks.append(b)
            elif b["x1"] <= default_split_x + 20:
                left_blocks.append(b)
            elif b["x0"] >= default_split_x - 20:
                right_blocks.append(b)
            else:
                mid_x = (b["x0"] + b["x1"]) / 2.0
                if mid_x < default_split_x:
                    left_blocks.append(b)
                else:
                    right_blocks.append(b)

        # 判定是否为双栏：左右两栏均有若干独立文本块
        is_two_col = (len(left_blocks) >= 2 and len(right_blocks) >= 2)

        if not is_two_col:
            # 单栏页面
            sorted_blocks = sorted(blocks, key=lambda x: (round(x["y0"], 1), x["x0"]))
            for b in sorted_blocks:
                b["col_idx"] = COLUMN_SPAN
            return sorted_blocks, False, default_split_x

        # 双栏页面：计算最佳分栏中线 split_x
        max_left_x1 = max([b["x1"] for b in left_blocks]) if left_blocks else default_split_x - 20
        min_right_x0 = min([b["x0"] for b in right_blocks]) if right_blocks else default_split_x + 20
        split_x = (max_left_x1 + min_right_x0) / 2.0 if max_left_x1 < min_right_x0 else default_split_x

        min_content_y = min([b["y0"] for b in (left_blocks + right_blocks)]) if (left_blocks + right_blocks) else 0
        max_content_y = max([b["y1"] for b in (left_blocks + right_blocks)]) if (left_blocks + right_blocks) else page_width

        top_span = [b for b in span_blocks if b["y1"] <= min_content_y + 15]
        bot_span = [b for b in span_blocks if b["y0"] >= max_content_y - 15]
        mid_span = [b for b in span_blocks if b not in top_span and b not in bot_span]

        top_span = sorted(top_span, key=lambda x: x["y0"])
        for b in top_span:
            b["col_idx"] = COLUMN_SPAN

        left_blocks = sorted(left_blocks, key=lambda x: x["y0"])
        for b in left_blocks:
            b["col_idx"] = COLUMN_LEFT

        right_blocks = sorted(right_blocks, key=lambda x: x["y0"])
        for b in right_blocks:
            b["col_idx"] = COLUMN_RIGHT

        bot_span = sorted(bot_span, key=lambda x: x["y0"])
        for b in bot_span:
            b["col_idx"] = COLUMN_SPAN

        mid_span = sorted(mid_span, key=lambda x: x["y0"])
        for b in mid_span:
            b["col_idx"] = COLUMN_SPAN

        # 排序：顶部跨栏 -> 左栏 -> 右栏 -> 中间跨栏 -> 底部跨栏
        return top_span + left_blocks + right_blocks + mid_span + bot_span, True, split_x


def classify_image_column(img: Dict[str, Any], page_width: float, split_x: float, is_two_col: bool) -> int:
    """计算图片所属栏位"""
    if not is_two_col:
        return COLUMN_SPAN
    rect = img["rect"]
    if rect.width >= page_width * 0.6 or (rect.x0 < split_x - 30 and rect.x1 > split_x + 30):
        return COLUMN_SPAN
    if rect.x1 <= split_x + 20:
        return COLUMN_LEFT
    if rect.x0 >= split_x - 20:
        return COLUMN_RIGHT
    mid_x = (rect.x0 + rect.x1) / 2.0
    return COLUMN_LEFT if mid_x < split_x else COLUMN_RIGHT


def extract_all_images(doc: fitz.Document) -> Dict[int, List[Dict[str, Any]]]:
    """
    遍历提取 PDF 中所有有效配图，存储到 data/figures/10yr_exam/ 并记录页面位置
    """
    os.makedirs(FIGURES_DIR, exist_ok=True)
    page_images: Dict[int, List[Dict[str, Any]]] = {}
    saved_xrefs = {}

    print(f"正在全量扫描提取 761 页 PDF 配图...")
    for pno in range(len(doc)):
        page = doc[pno]
        imgs = page.get_images()
        if not imgs:
            continue

        p_list = []
        for img in imgs:
            xref = img[0]
            rects = page.get_image_rects(xref)
            if not rects:
                continue
            rect = rects[0]

            # 过滤细线或微型图标
            if rect.width < 25 or rect.height < 25 or (rect.width / max(1.0, rect.height) > 25):
                continue

            if xref in saved_xrefs:
                rel_path = saved_xrefs[xref]
            else:
                try:
                    img_data = doc.extract_image(xref)
                    ext = img_data.get("ext", "png")
                    fname = f"p{pno+1}_x{xref}.{ext}"
                    fpath = os.path.join(FIGURES_DIR, fname)
                    with open(fpath, "wb") as f:
                        f.write(img_data["image"])
                    rel_path = f"figures/10yr_exam/{fname}"
                    saved_xrefs[xref] = rel_path
                except Exception:
                    continue

            p_list.append({
                "xref": xref,
                "rect": rect,
                "x0": rect.x0,
                "x1": rect.x1,
                "y0": rect.y0,
                "y1": rect.y1,
                "path": rel_path
            })

        if p_list:
            page_images[pno + 1] = p_list

    total_imgs = sum(len(v) for v in page_images.values())
    print(f"配图提取完毕：共提取到 {total_imgs} 处图片定位，保存无损图片文件 {len(saved_xrefs)} 个。")
    return page_images


class QuestionTopologyTree:
    """基于题号的状态机跨页拓扑树"""

    def __init__(self):
        self.questions: List[Dict[str, Any]] = []
        self.cur_q: Optional[Dict[str, Any]] = None
        self.cur_section: str = "北京十年中考真题精选"
        self.q_re = re.compile(r"^\s*(\d+)[\.．、]\s*(.*)", re.DOTALL)

    def process_block(self, b: Dict[str, Any]):
        txt = b["text"]
        lines = txt.split("\n")
        first_line = lines[0].strip()

        # 检查是否为专题标题
        if any(k in first_line for k in ["北京十年中考", "分类汇编", "中考数学分类", "模拟汇编", "选择代数", "选择几何", "选择压轴"]) and len(first_line) < 45:
            self.cur_section = first_line

        # 识别题号
        m = self.q_re.match(txt)
        is_q_start = False
        if m:
            if "题号" not in first_line and "答案" not in first_line and "共" not in first_line[:8]:
                if any(k in first_line for k in ["（", "(", "北京", "已知", "如图", "计算", "求", "解", "在"]):
                    is_q_start = True

        if is_q_start:
            if self.cur_q and len(self.cur_q["prompt_lines"]) > 0:
                self.questions.append(self.cur_q)
            self.cur_q = {
                "qnum": int(m.group(1)),
                "section": self.cur_section,
                "start_pno": b["pno"],
                "pno_span": [b["pno"], b["pno"]],
                "prompt_lines": [txt],
                "analysis_lines": [],
                "solution_lines": [],
                "comment_lines": [],
                "prompt_ranges": [(b["pno"], b.get("col_idx", COLUMN_SPAN), b["y0"], b["y1"], b["x0"], b["x1"])],
                "analysis_ranges": [],
                "sol_ranges": [],
                "comment_ranges": [],
                "state": "PROMPT"
            }
        elif self.cur_q:
            # 跨页拓扑继承：未见新题号前，严格继承上一题
            self.cur_q["pno_span"][1] = max(self.cur_q["pno_span"][1], b["pno"])
            col = b.get("col_idx", COLUMN_SPAN)
            b_range = (b["pno"], col, b["y0"], b["y1"], b["x0"], b["x1"])

            if "【分析】" in txt:
                self.cur_q["state"] = "ANALYSIS"
                self.cur_q["analysis_lines"].append(txt)
                self.cur_q["analysis_ranges"].append(b_range)
            elif "【解答】" in txt:
                self.cur_q["state"] = "SOLUTION"
                self.cur_q["solution_lines"].append(txt)
                self.cur_q["sol_ranges"].append(b_range)
            elif "【点评】" in txt:
                self.cur_q["state"] = "COMMENT"
                self.cur_q["comment_lines"].append(txt)
                self.cur_q["comment_ranges"].append(b_range)
            else:
                if self.cur_q["state"] == "PROMPT":
                    self.cur_q["prompt_lines"].append(txt)
                    self.cur_q["prompt_ranges"].append(b_range)
                elif self.cur_q["state"] == "ANALYSIS":
                    self.cur_q["analysis_lines"].append(txt)
                    self.cur_q["analysis_ranges"].append(b_range)
                elif self.cur_q["state"] == "SOLUTION":
                    self.cur_q["solution_lines"].append(txt)
                    self.cur_q["sol_ranges"].append(b_range)
                elif self.cur_q["state"] == "COMMENT":
                    self.cur_q["comment_lines"].append(txt)
                    self.cur_q["comment_ranges"].append(b_range)

    def finish(self) -> List[Dict[str, Any]]:
        if self.cur_q and len(self.cur_q["prompt_lines"]) > 0:
            self.questions.append(self.cur_q)
        return self.questions


def bind_figures_to_questions(
    questions: List[Dict[str, Any]],
    page_images: Dict[int, List[Dict[str, Any]]],
    page_layout_info: Dict[int, Tuple[bool, float, float]]
) -> List[Dict[str, Any]]:
    """
    自适应空间-拓扑二维题图精准绑定：
    1. 栏位一致性：左栏题目绑定左栏配图，右栏题目绑定右栏配图，跨栏图按拓扑顺序归属；
    2. 跨页状态机继承：跨页大题在下一页顶部的配图准确挂接到上一题；
    3. 垂直距离与覆盖度综合评分。
    """
    processed_questions = []

    for q in questions:
        prompt_raw = clean_str("\n".join(q["prompt_lines"]))
        analysis_raw = clean_str("\n".join(q["analysis_lines"])).replace("【分析】", "").strip()
        solution_raw = clean_str("\n".join(q["solution_lines"])).replace("【解答】", "").strip()
        comment_raw = clean_str("\n".join(q["comment_lines"])).replace("【点评】", "").strip()

        if len(prompt_raw) < 10:
            continue

        p_figs = []
        s_figs = []

        for pno in range(q["pno_span"][0], q["pno_span"][1] + 1):
            if pno not in page_images:
                continue

            is_two_col, split_x, page_w = page_layout_info.get(pno, (False, 297.0, 595.3))
            p_ranges = [r for r in q["prompt_ranges"] if r[0] == pno]
            s_ranges = [r for r in q["sol_ranges"] if r[0] == pno]

            for img in page_images[pno]:
                img_col = classify_image_column(img, page_w, split_x, is_two_col)

                # 1. 题干配图判定
                if p_ranges:
                    # 栏位过滤：若图片为单栏，且题干在当前页也有明确栏位，必须栏位匹配或为跨栏
                    p_cols = {r[1] for r in p_ranges}
                    col_match = (
                        (img_col == COLUMN_SPAN) or
                        (COLUMN_SPAN in p_cols) or
                        (img_col in p_cols)
                    )
                    if col_match:
                        # 挑选同栏的文本块范围
                        relevant_ranges = [r for r in p_ranges if r[1] == img_col or img_col == COLUMN_SPAN or r[1] == COLUMN_SPAN]
                        if not relevant_ranges:
                            relevant_ranges = p_ranges
                        min_y = min(r[2] for r in relevant_ranges)
                        max_y = max(r[3] for r in relevant_ranges)

                        if (img["y0"] >= min_y - 35 and img["y1"] <= max_y + 85) or (img["y0"] >= min_y and img["y0"] <= max_y):
                            if img["path"] not in p_figs:
                                p_figs.append(img["path"])
                            continue

                # 2. 解答配图判定
                if s_ranges:
                    s_cols = {r[1] for r in s_ranges}
                    col_match = (
                        (img_col == COLUMN_SPAN) or
                        (COLUMN_SPAN in s_cols) or
                        (img_col in s_cols)
                    )
                    if col_match:
                        relevant_ranges = [r for r in s_ranges if r[1] == img_col or img_col == COLUMN_SPAN or r[1] == COLUMN_SPAN]
                        if not relevant_ranges:
                            relevant_ranges = s_ranges
                        min_y = min(r[2] for r in relevant_ranges)
                        max_y = max(r[3] for r in relevant_ranges)

                        # 解答区域内，或跨页顶部在解答文字上方
                        if (img["y0"] >= min_y - 30 and img["y1"] <= max_y + 60) or (pno > q["start_pno"] and img["y1"] <= min_y + 10 and img["y0"] >= 50):
                            if img["path"] not in s_figs and img["path"] not in p_figs:
                                s_figs.append(img["path"])
                            continue

                # 3. 跨页大题顶部延续捕获 (Cross-page Header Figure)
                # 当大题跨页延续到 pno，且 pno 页顶部的图片在解答或题干文字开始之前，拓扑树判定归属于当前题目
                if pno > q["start_pno"] and (p_ranges or s_ranges):
                    first_y = min([r[2] for r in (p_ranges + s_ranges)])
                    if img["y1"] <= first_y + 15 and img["y0"] >= 50:
                        target_list = s_figs if s_ranges else p_figs
                        if img["path"] not in target_list and img["path"] not in p_figs:
                            target_list.append(img["path"])

        m_src = re.search(r"（(\d{4}[^）]+)）", prompt_raw[:60])
        source = m_src.group(1) if m_src else "北京中考十年真题汇编"

        processed_questions.append({
            "qnum": q["qnum"],
            "section": q["section"],
            "source": source,
            "start_pno": q["start_pno"],
            "prompt": prompt_raw,
            "analysis": analysis_raw,
            "solution": solution_raw,
            "comment": comment_raw,
            "prompt_figures": p_figs,
            "solution_figures": s_figs
        })

    return processed_questions


def parse_pdf_questions(doc: fitz.Document, page_images: Dict[int, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """
    基于 X 轴自适应分栏与题号跨页拓扑树结构化提取真题大题
    """
    print("正在基于 X 轴分栏检测与阅读流重排提取全量文本块...")
    page_layout_info: Dict[int, Tuple[bool, float, float]] = {}
    ordered_blocks = []

    for pno in range(len(doc)):
        page = doc[pno]
        page_w = page.rect.width
        raw_blocks = page.get_text("blocks")
        valid_blocks = []

        for b in raw_blocks:
            if b[6] == 0:  # text
                txt = b[4].strip()
                if not txt:
                    continue
                # 过滤页眉页脚
                if "第" in txt and "页（共" in txt and (b[1] < 60 or b[1] > 760):
                    continue
                valid_blocks.append({
                    "pno": pno + 1,
                    "y0": b[1],
                    "y1": b[3],
                    "x0": b[0],
                    "x1": b[2],
                    "text": txt
                })

        # 自适应分栏检测并排序
        sorted_p_blocks, is_two_col, split_x = LayoutColumnDetector.detect_and_sort_page_blocks(page_w, valid_blocks)
        page_layout_info[pno + 1] = (is_two_col, split_x, page_w)
        ordered_blocks.extend(sorted_p_blocks)

    two_col_count = sum(1 for v in page_layout_info.values() if v[0])
    print(f"有效文本块总计: {len(ordered_blocks)}，检测到双栏排版页面: {two_col_count} 页。")

    # 拓扑树状态机摄入
    tree = QuestionTopologyTree()
    for b in ordered_blocks:
        tree.process_block(b)

    raw_questions = tree.finish()
    print(f"初步识别结构化题目: {len(raw_questions)} 道")

    # 题图空间-拓扑二维绑定
    processed_questions = bind_figures_to_questions(raw_questions, page_images, page_layout_info)
    print(f"清洗并完成题图精准绑定的大题数量: {len(processed_questions)} 道")
    return processed_questions


def slice_into_micro_tasks(questions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    将大题按 (1)(2)(3) 问切分为多级微任务，标注微技能Q矩阵、顾泠沅变式分类与H0-H4认知阶梯
    """
    sliced_items = []

    sub_pats = [
        (1, re.compile(r"(?:[（\(]1[）\)]|①)\s*(.*?)(?=(?:[（\(][2-9][）\)]|②|③)|$)", re.DOTALL)),
        (2, re.compile(r"(?:[（\(]2[）\)]|②)\s*(.*?)(?=(?:[（\(][3-9][）\)]|③)|$)", re.DOTALL)),
        (3, re.compile(r"(?:[（\(]3[）\)]|③)\s*(.*?)(?=(?:[（\(][4-9][）\)]|④)|$)", re.DOTALL)),
    ]

    for q_idx, q in enumerate(questions, 1):
        prompt = q["prompt"]
        sol = q["solution"] or q["analysis"] or "详见中考真题标准答案与推导步骤。"
        sec = q["section"]
        model_id, base_skills = get_topic_mapping(sec, prompt)

        # 提取公共题干
        m_first = re.search(r"(?:[（\(]1[）\)]|①)", prompt)
        intro = prompt[:m_first.start()].strip() if m_first else prompt.strip()

        # 拆解小问
        sub_questions = []
        if m_first:
            for idx, pat in sub_pats:
                m_sub = pat.search(prompt)
                if m_sub:
                    sub_text = m_sub.group(1).strip()
                    if sub_text:
                        sub_questions.append((idx, sub_text))

        # 拆解答案
        sub_sols = {}
        if m_first and sol:
            for idx, pat in sub_pats:
                m_s = pat.search(sol)
                if m_s:
                    sub_sols[idx] = m_s.group(1).strip()

        # 生成配图 Markdown
        fig_md = ""
        if q["prompt_figures"]:
            fig_md = "\n\n" + "\n".join([f"![真题配图]({f})" for f in q["prompt_figures"]])

        # 综合大题（2问及以上）：切分为三级微任务
        if len(sub_questions) >= 2:
            for s_idx, s_text in sub_questions:
                s_sol = sub_sols.get(s_idx, sol[:350])
                if s_idx == 1:
                    var_type = "conceptual"
                    diff = "basic"
                    sub_title = "第(1)问基础铺垫"
                    h0 = f"【H0 审题与概念】围绕专题「{sec}」，明确第(1)问的已知几何条件与代数初值。"
                    h1 = "【H1 条件挖掘】提炼关键垂直、平行、中点或已知点坐标，识别基本全等或代入法。"
                    h2 = "【H2 思路转化】利用定义或基础几何判定，建立一元一次/一元二次方程或直接求证。"
                    h3 = "【H3 关键运算】规范书写逻辑证明步骤或完成代数化简计算。"
                    h4 = f"【H4 参考答案要点】{s_sol[:150]}"
                    skill_pick = [base_skills[0]]
                elif s_idx == 2:
                    var_type = "procedural"
                    diff = "standard"
                    sub_title = "第(2)问变式探究"
                    h0 = f"【H0 审题与概念】承接第(1)问结论，注意图形在运动、旋转、翻折或变量改变后的新状态。"
                    h1 = "【H1 条件挖掘】寻找保持不变的几何特征（如角相等、线段比、对称轴或定点）。"
                    h2 = "【H2 模型联想】联想中考典型模型（如手拉手、一线三等角、将军饮马或面积割补），构造关键辅助线。"
                    h3 = "【H3 关键运算】列出相似线段比例式或待定系数方程组，注意分情况讨论或排除增根。"
                    h4 = f"【H4 参考答案要点】{s_sol[:150]}"
                    skill_pick = [base_skills[min(1, len(base_skills)-1)]]
                else:
                    var_type = "integrated"
                    diff = "advanced"
                    sub_title = "第(3)问综合拓展"
                    h0 = f"【H0 审题与概念】本问为「{sec}」高阶压轴拓展，涉及多动点轨迹、极值最值或存在性探究。"
                    h1 = "【H1 条件挖掘】引入参数设未知坐标或角度，挖掘隐形轨迹（圆/抛物线/直线），确定参数定义域。"
                    h2 = "【H2 策略构思】建立目标几何关系或目标极值函数（如二次函数配方求最值、阿氏圆、或对角互补）。"
                    h3 = "【H3 综合突破】严格分类讨论分类顶点与几何位置，联立高次方程并严格验算取值范围。"
                    h4 = f"【H4 参考答案要点】{s_sol[:150]}"
                    skill_pick = [base_skills[-1]]

                qid = f"sliced_10yr_p{q['start_pno']}_q{q['qnum']}_sub{s_idx}"
                full_prompt = f"{intro}\n\n【{sub_title}】{s_text}{fig_md}"

                sliced_items.append({
                    "id": qid,
                    "source_file": "2026十年中考三年模拟汇编_教师版_18专题总合并.pdf",
                    "topic_number": f"10yr_s{q['start_pno']}",
                    "topic_name": sec,
                    "mother_index": q["qnum"],
                    "mother_source": q["source"],
                    "sub_index": s_idx,
                    "sub_title": sub_title,
                    "prompt": full_prompt,
                    "answer": s_sol[:300] if s_sol else "详见试题标准解析与推导",
                    "explanation": s_sol if s_sol else "结合题给几何关系与解析式逐步求解。",
                    "difficulty": diff,
                    "variation_type": var_type,
                    "type": "short",
                    "skills": skill_pick,
                    "model_id": model_id,
                    "hints": {"H0": h0, "H1": h1, "H2": h2, "H3": h3, "H4": h4},
                    "figures": q["prompt_figures"]
                })
        else:
            # 单问大题或选择题
            is_choice = bool(re.search(r"[A-D][\.、\s]", prompt))
            diff = "basic" if is_choice else "standard"
            var_type = "conceptual" if is_choice else "procedural"
            qid = f"sliced_10yr_p{q['start_pno']}_q{q['qnum']}_single"
            sub_title = "真题选择辨析" if is_choice else "真题标准解析"

            h0 = f"【H0 审题与概念】审视「{sec}」核心概念，锁定考查本质。"
            h1 = "【H1 条件挖掘】提取题设关键数据、图形特征与定义域限制。"
            h2 = "【H2 思路转化】转化几何关系为代数方程，或利用排除法、数形结合快速分析。"
            h3 = "【H3 关键运算】规范列式求解，核验结果的实际意义。"
            h4 = f"【H4 参考答案要点】{sol[:150]}"

            sliced_items.append({
                "id": qid,
                "source_file": "2026十年中考三年模拟汇编_教师版_18专题总合并.pdf",
                "topic_number": f"10yr_s{q['start_pno']}",
                "topic_name": sec,
                "mother_index": q["qnum"],
                "mother_source": q["source"],
                "sub_index": 1,
                "sub_title": sub_title,
                "prompt": f"{prompt}{fig_md}",
                "answer": sol[:300] if sol else "详见试题标准解析",
                "explanation": sol if sol else "根据中考考点定理逐步推导得出。",
                "difficulty": diff,
                "variation_type": var_type,
                "type": "choice" if is_choice else "short",
                "skills": [base_skills[0]],
                "model_id": model_id,
                "hints": {"H0": h0, "H1": h1, "H2": h2, "H3": h3, "H4": h4},
                "figures": q["prompt_figures"]
            })

    print(f"微任务切片生成完毕：共生成 {len(sliced_items)} 道高价值切片！")
    return sliced_items


def merge_and_save_slices(new_slices: List[Dict[str, Any]]):
    """
    将生成的微任务切片合并写入 data/sliced_mother_questions.json
    """
    if os.path.exists(SLICED_JSON_PATH):
        with open(SLICED_JSON_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {"version": "2.0.0", "description": "中考数学母题源切片题库", "items": []}

    existing_items = data.get("items", [])
    item_dict = {it["id"]: it for it in existing_items}
    before_count = len(item_dict)

    for it in new_slices:
        item_dict[it["id"]] = it

    all_items = list(item_dict.values())
    data["items"] = all_items
    data["total_sliced"] = len(all_items)
    data["total_slices"] = len(all_items)
    data["version"] = "2.1.0"

    with open(SLICED_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"\n==========================================")
    print(f"切片合并写入成功！")
    print(f"原有切片数量: {before_count}")
    print(f"新摄入切片量: {len(new_slices)}")
    print(f"当前题库总切片数: {len(all_items)}")
    print(f"目标文件: {SLICED_JSON_PATH}")
    print(f"==========================================\n")


def run():
    if not os.path.exists(PDF_PATH):
        print(f"错误: 找不到目标 PDF: {PDF_PATH}")
        return

    doc = fitz.open(PDF_PATH)
    page_images = extract_all_images(doc)
    questions = parse_pdf_questions(doc, page_images)
    new_slices = slice_into_micro_tasks(questions)
    merge_and_save_slices(new_slices)


if __name__ == "__main__":
    run()
