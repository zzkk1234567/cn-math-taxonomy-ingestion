# -*- coding: utf-8 -*-
"""
ingest_mother_handbook_ocr.py
针对《初中母题大全数学 正文(OCR).pdf》（254页）进行全量结构化解析与母题切片入库：
1. 识别并抽取所有【考试原型题】及对应配图（抽取至 data/figures/mother_handbook/）；
2. 提取每个原型题自带的四步精讲：【一 识别】、【二 审题】、【三 解】、【四 通法】；
3. 将其映射为系统微任务切片规范：
   - content: 题干（含图引用）
   - prompt: 题干（含图引用）
   - hints: H0（【一 识别】题眼模型）、H1（【二 审题】条件转化）、H2（【四 通法】解题口诀）、H3（关键求解步骤）、H4（【三 解】完整分步答案）
   - skills: 智能关联知识图谱微技能 (cnm_...) 与模型 model_id
4. 合并注入 data/sliced_mother_questions.json，并确保幂等执行。
"""

import os
import sys
import re
import json
from typing import List, Dict, Any, Optional, Tuple

import fitz  # PyMuPDF

# 路径探测
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPTS_DIR)
WORKSPACE_ROOT = os.path.dirname(PROJECT_ROOT)

DATA_DIR = os.path.join(PROJECT_ROOT, "data")
TOPICS_PATH = os.path.join(DATA_DIR, "topics.json")
SLICED_PATH = os.path.join(DATA_DIR, "sliced_mother_questions.json")
FIGURES_DIR = os.path.join(DATA_DIR, "figures")
HB_FIGURES_DIR = os.path.join(FIGURES_DIR, "mother_handbook")

PDF_PATH_CANDIDATES = [
    os.path.join(WORKSPACE_ROOT, "八下数学", "初中母题大全数学 正文(OCR).pdf"),
    r"D:\朱雨辰\八下数学\初中母题大全数学 正文(OCR).pdf",
    os.path.join(PROJECT_ROOT, "八下数学", "初中母题大全数学 正文(OCR).pdf"),
]


def find_pdf_path() -> str:
    for cand in PDF_PATH_CANDIDATES:
        if os.path.isfile(cand):
            return cand
    raise FileNotFoundError(f"未找到母题大全 PDF 文件，候选路径: {PDF_PATH_CANDIDATES}")


class SkillMapper:
    """智能微技能映射器：基于章节、母题标题与关键词将原型题映射至 cnm_ 微技能"""

    def __init__(self, topics_path: str):
        self.topics = []
        if os.path.isfile(topics_path):
            with open(topics_path, "r", encoding="utf-8") as f:
                all_topics = json.load(f)
                # 过滤出初中数学正式知识点
                self.topics = [
                    t for t in all_topics
                    if t.get("id", "").startswith("cnm_")
                    and not t["id"].startswith(("cnm_p", "cnm_h"))
                ]

        # 预设章节关键词到微技能 ID 的高置信度映射表
        self.chapter_fallbacks = {
            "有理数": ["cnm_001", "cnm_002", "cnm_003", "cnm_005"],
            "整式": ["cnm_016", "cnm_017", "cnm_018"],
            "一元一次方程": ["cnm_024", "cnm_025", "cnm_026"],
            "几何图形": ["cnm_060", "cnm_061", "cnm_062"],
            "相交线与平行线": ["cnm_068", "cnm_069", "cnm_070"],
            "实数": ["cnm_075", "cnm_076", "cnm_077"],
            "平面直角坐标系": ["cnm_081", "cnm_082", "cnm_083"],
            "二元一次方程组": ["cnm_086", "cnm_087", "cnm_088"],
            "不等式": ["cnm_091", "cnm_092", "cnm_093"],
            "三角形": ["cnm_102", "cnm_103", "cnm_104"],
            "全等三角形": ["cnm_111", "cnm_112", "cnm_113"],
            "轴对称": ["cnm_120", "cnm_121", "cnm_122"],
            "分式": ["cnm_130", "cnm_131", "cnm_132"],
            "勾股定理": ["cnm_150", "cnm_151", "cnm_152"],
            "四边形": ["cnm_160", "cnm_161", "cnm_162", "cnm_164"],
            "一次函数": ["cnm_170", "cnm_171", "cnm_172"],
            "一元二次方程": ["cnm_180", "cnm_181", "cnm_182"],
            "二次函数": ["cnm_190", "cnm_191", "cnm_192", "cnm_193"],
            "旋转": ["cnm_201", "cnm_202"],
            "圆": ["cnm_210", "cnm_211", "cnm_212"],
            "反比例函数": ["cnm_220", "cnm_221"],
            "相似": ["cnm_228", "cnm_229", "cnm_235"],
            "锐角三角函数": ["cnm_240", "cnm_241"],
            "投影与视图": ["cnm_245", "cnm_246"],
            "压轴": ["cnm_250", "cnm_229", "cnm_193"],
        }

    def match_skills(self, chapter_title: str, topic_title: str, q_text: str) -> List[str]:
        matched = []
        combined_text = f"{chapter_title} {topic_title} {q_text}"

        # 1. 尝试在 topics 库中精确比对名称或关键词
        best_topic_id = None
        best_score = 0
        for t in self.topics:
            t_name = t.get("name", "")
            if not t_name:
                continue
            # 计算关键词匹配分
            score = 0
            if t_name in combined_text:
                score += 5
            for kw in re.findall(r"[\u4e00-\u9fa5]{2,4}", t_name):
                if kw in combined_text:
                    score += 1
            if score > best_score:
                best_score = score
                best_topic_id = t["id"]

        if best_topic_id and best_score >= 2:
            matched.append(best_topic_id)

        # 2. 结合预设高置信度映射表匹配 1-2 个微技能
        for kw, skill_list in self.chapter_fallbacks.items():
            if kw in chapter_title or kw in topic_title:
                for s in skill_list:
                    if s not in matched:
                        matched.append(s)
                    if len(matched) >= 3:
                        break
            if len(matched) >= 3:
                break

        # 3. 兜底保障：若未匹配到，提供通用初中数学微技能
        if not matched:
            matched = ["cnm_001", "cnm_002"]

        return matched[:3]

    def infer_model_id(self, chapter_title: str, topic_title: str) -> str:
        """根据题型特征推断几何/函数/代数模型 ID"""
        c = f"{chapter_title} {topic_title}"
        if "一线三等角" in c:
            return "model_three_equal_angles"
        if "手拉手" in c or "王拉王" in c:
            return "model_hand_in_hand"
        if "将军饮马" in c:
            return "model_general_drinking_horse"
        if "胡不归" in c:
            return "model_hu_bu_gui"
        if "阿氏圆" in c:
            return "model_apollonius_circle"
        if "十字相乘" in c:
            return "model_cross_multiplication"
        if "动点" in c or "动态" in c:
            return "model_moving_point_locus"
        if "存在性" in c:
            return "model_existence_problem"
        if "函数" in c or "抛物线" in c:
            return "model_quadratic_function_analysis"
        if "相似" in c:
            return "model_triangle_similarity"
        if "全等" in c:
            return "model_triangle_congruence"
        if "数轴" in c or "绝对值" in c:
            return "model_number_axis_geometry"
        return "model_junior_standard_archetype"


def clean_text(text: str) -> str:
    """清理 OCR 产生的杂乱符号与多余空行"""
    if not text:
        return ""
    # 去除常见的扫描水印和无用标记
    text = re.sub(r"扫[码学]+学?解?[题圈]+", "", text)
    text = re.sub(r"初中数学\s*母题大全", "", text)
    text = re.sub(r"母题大全\s*初中数学", "", text)
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    return "\n".join(lines)


def extract_archetypes_from_pdf(pdf_path: str, output_img_dir: str) -> List[Dict[str, Any]]:
    """从母题大全 PDF 全书提取所有原型题及四步精讲与配图"""
    doc = fitz.open(pdf_path)
    os.makedirs(output_img_dir, exist_ok=True)
    skill_mapper = SkillMapper(TOPICS_PATH)

    current_chapter = "第一章 有理数及其运算"
    extracted_items = []
    
    print(f"[*] 开始解析母题大全 PDF，总页数: {len(doc)} 页...")

    for page_idx in range(len(doc)):
        page = doc[page_idx]
        page_num = page_idx + 1
        raw_text = page.get_text()

        # 1. 章节跟踪
        chap_m = re.search(r"第[一二三四五六七八九十百]+章[^\n]*", raw_text)
        if chap_m:
            current_chapter = chap_m.group(0).strip()

        # 2. 判断是否为原型题精讲页（排除子题精练页）
        # 子题精练页通常以“子题精练”或“子题”作为显著标题，且不含“【一 识别】/识别”
        is_sub_practice = ("子题精练" in raw_text or "子题" in raw_text) and not any(k in raw_text for k in ["识别", "识引"])
        if is_sub_practice:
            continue

        # 检查是否包含原型题或母题精讲标志
        has_archetype_mark = bool(
            re.search(r"(?:【?考试原型[题顾馈顼]】?|1考试原型[题顾馈顼]1|母题攻略)", raw_text)
            or (("母题" in raw_text or "母是" in raw_text) and any(k in raw_text for k in ["识别", "识引", "四 通法", "通法"]))
        )

        if not has_archetype_mark:
            continue

        # 3. 提取母题小专题名称
        m_topic = re.search(r"母[题是页]\s*(\d+|[一二三四五六七八九十]+)?\s*([^\n]+)", raw_text)
        topic_title = m_topic.group(2).strip() if m_topic else "母题典例"
        # 过滤考情标记
        topic_title = re.sub(r"\[?\d+年\d+考\]?", "", topic_title).strip()
        if not topic_title or len(topic_title) < 2:
            topic_title = f"{current_chapter}核心母题"

        # 4. 基于关键词与坐标进行四步精讲切分
        # 题干区域
        m_q = re.search(
            r"(?:【?考试原型[题顾馈顼]】?|1考试原型[题顾馈顼]1|母题攻略)(.*?)(?:(?:\n|\s)*(?:[一1]|\(一\))?\s*[识识]引?|(?:扫码学解[题圈]))",
            raw_text,
            re.S
        )
        q_text = clean_text(m_q.group(1)) if m_q else ""

        # 若 regex 没匹配到题干，从“母题”后截取到“识别”前
        if not q_text or len(q_text) < 10:
            m_fallback_q = re.search(r"(?:母[题是页][^\n]*\n)(.*?)(?:(?:\n|\s)*(?:[一1]|\(一\))?\s*[识识]引?)", raw_text, re.S)
            if m_fallback_q:
                q_text = clean_text(m_fallback_q.group(1))

        # 【一 识别】：题眼模型
        m_h0 = re.search(r"(?:[一1]|\(一\))?\s*[识识]引?(.*?)(?:(?:\n|\s)*(?:[二2]|\(二\))?\s*[审申][题顾]?|三\s*解|解)", raw_text, re.S)
        h0_text = clean_text(m_h0.group(1)) if m_h0 else "审清已知条件，观察图形特征，识别对应数学模型。"

        # 【二 审题】：条件转化
        m_h1 = re.search(r"(?:[二2]|\(二\))?\s*[审申][题顾]?(.*?)(?:(?:\n|\s)*(?:[三3]|\(三\))?\s*解|解|三解)", raw_text, re.S)
        h1_text = clean_text(m_h1.group(1)) if m_h1 else "挖掘题目隐含信息，转化线段与角关系，建立方程或几何等量关系。"

        # 【三 解】：完整分步答案
        m_h4 = re.search(r"(?:[三3]|\(三\))?\s*(?:解|三解)(.*?)(?:(?:\n|\s)*(?:[四4]|\(四\))?\s*通[法]|四\s*通法|\Z)", raw_text, re.S)
        h4_text = clean_text(m_h4.group(1)) if m_h4 else ""

        # 【四 通法】：解题口诀
        m_h2 = re.search(r"(?:[四4]|\(四\))?\s*通[法]?(.*)", raw_text, re.S)
        h2_text = clean_text(m_h2.group(1)) if m_h2 else "掌握通性通法，通过分类讨论、数形结合与方程思想归纳解题规律。"

        # 【关键求解步骤】H3：从 H4 中提取第一步或核心步骤
        h3_text = ""
        if h4_text:
            step_m = re.search(r"(第[一1]步[^\n]*\n[^\n]*)", h4_text)
            if step_m:
                h3_text = step_m.group(1).strip()
            else:
                lines = [l for l in h4_text.split("\n") if l.strip()]
                h3_text = "\n".join(lines[:3]) if lines else "结合条件列出关键方程并求解未知量。"
        else:
            h3_text = "结合条件列出关键方程并求解未知量。"
            h4_text = "根据题目逻辑与几何代数法则逐步求解，详见解析推导。"

        # 若题干依然为空，则跳过
        if not q_text or len(q_text) < 5:
            continue

        # 5. 配图高清裁剪与提取
        fig_rel_path = None
        sol_rel_path = None

        # 检查题干是否包含图形需求
        has_fig = any(k in q_text for k in ["如图", "图1", "数轴", "点A", "点B", "抛物线", "直角坐标系", "展开图", "表"]) or len(page.get_drawings()) > 50
        
        # 裁剪题干配图：一般在页面顶部至中间区域 (y=160 到 y=360)
        q_img_filename = f"hb_p{page_num:03d}_q.png"
        q_img_full_path = os.path.join(output_img_dir, q_img_filename)

        # 渲染高清晰度题目切片图 (dpi=200)
        # 精确定位题目区域：从 y=150 到 y=360
        crop_rect = fitz.Rect(40, 150, 570, 360)
        pix = page.get_pixmap(clip=crop_rect, dpi=200)
        pix.save(q_img_full_path)
        fig_rel_path = f"figures/mother_handbook/{q_img_filename}"

        # 若解答中提到“简图”或“如图”，提取解答辅助线区域 (y=360 到 y=540)
        if any(k in h4_text for k in ["简图", "如图", "辅助线", "连结", "延长"]):
            sol_img_filename = f"hb_p{page_num:03d}_sol.png"
            sol_img_full_path = os.path.join(output_img_dir, sol_img_filename)
            sol_rect = fitz.Rect(40, 360, 570, 550)
            pix_sol = page.get_pixmap(clip=sol_rect, dpi=200)
            pix_sol.save(sol_img_full_path)
            sol_rel_path = f"figures/mother_handbook/{sol_img_filename}"

        # 6. 构建标准微任务切片对象
        skills = skill_mapper.match_skills(current_chapter, topic_title, q_text)
        model_id = skill_mapper.infer_model_id(current_chapter, topic_title)
        
        # 判断难度与变式类型
        diff = "standard"
        if any(k in current_chapter for k in ["压轴", "综合", "存在性", "极值"]):
            diff = "advanced"

        var_type = "procedural"
        if "概念" in topic_title or "定义" in topic_title or "识别" in topic_title:
            var_type = "conceptual"
        elif "逆" in topic_title or "还原" in topic_title:
            var_type = "inverse"
        elif "综合" in topic_title or "探究" in topic_title:
            var_type = "integrated"

        full_prompt = f"【考试原型题】{q_text}\n\n![题目配图]({fig_rel_path})"

        item = {
            "id": f"mother_hb_p{page_num:03d}",
            "source_file": "初中母题大全数学 正文(OCR).pdf",
            "page": page_num,
            "chapter": current_chapter,
            "topic_name": topic_title,
            "content": full_prompt,
            "prompt": full_prompt,
            "answer": h4_text[:120] if len(h4_text) > 120 else h4_text,
            "explanation": h4_text,
            "difficulty": diff,
            "variation_type": var_type,
            "type": "short",
            "skills": skills,
            "model_id": model_id,
            "hints": {
                "H0": f"【题眼模型】{h0_text}",
                "H1": f"【条件转化】{h1_text}",
                "H2": f"【解题口诀】{h2_text}",
                "H3": f"【关键步骤】{h3_text}",
                "H4": f"【分步全解】{h4_text}"
            },
            "figure": fig_rel_path,
            "figures": [fig_rel_path] + ([sol_rel_path] if sol_rel_path else [])
        }
        if sol_rel_path:
            item["solution_figure"] = sol_rel_path

        extracted_items.append(item)

    print(f"[*] 成功从 PDF 中提取并生成 {len(extracted_items)} 道考试原型精讲切片！")
    return extracted_items


def merge_into_sliced_questions(new_items: List[Dict[str, Any]], sliced_path: str):
    """将新提取的母题原型切片幂等注入 sliced_mother_questions.json"""
    if os.path.isfile(sliced_path):
        with open(sliced_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {
            "version": "2.3.0",
            "total_sliced": 0,
            "description": "中考数学静态高价值题库三级微任务自动化切片题库",
            "items": []
        }

    existing_items = data.get("items", [])
    # 移除老版本中已有的 mother_hb_ 前缀题目，确保幂等更新
    filtered_items = [it for it in existing_items if not str(it.get("id", "")).startswith("mother_hb_")]
    
    # 追加新题目
    merged_items = filtered_items + new_items
    data["items"] = merged_items
    data["total_sliced"] = len(merged_items)
    data["version"] = "2.3.0"

    with open(sliced_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"[*] 已成功将 {len(new_items)} 道母题原型切片合并入库，总切片题目数更新为: {len(merged_items)}")


def main():
    pdf_path = find_pdf_path()
    print(f"[*] 定位到母题大全 PDF 路径: {pdf_path}")
    new_items = extract_archetypes_from_pdf(pdf_path, HB_FIGURES_DIR)
    merge_into_sliced_questions(new_items, SLICED_PATH)
    print("[*] 母题大全原型精讲题专项结构化入库流程完成！")


if __name__ == "__main__":
    main()
