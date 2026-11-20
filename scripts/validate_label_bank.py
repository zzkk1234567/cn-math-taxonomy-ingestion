# -*- coding: utf-8 -*-
"""
validate_label_bank.py
数据校验脚本：验证 cn-math-taxonomy/data/label_bank.json 结构规范与严密性
- 版本规范 v1.3.0
- 七类实体 (KP, EP, SK, MOD, Method, Misconception, Competency) 完备性与 ID 唯一性
- 19 类核心模型 100% 覆盖且全部配备结构化 negative_cases
- 跨实体引用完整性
"""

import json
import os
import sys

def validate_label_bank():
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    label_bank_path = os.path.join(root_dir, 'cn-math-taxonomy', 'data', 'label_bank.json')

    print(f"正在校验标签库本体文件: {label_bank_path}")
    if not os.path.exists(label_bank_path):
        print(f"[FAIL] 文件不存在: {label_bank_path}")
        return False

    with open(label_bank_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # 1. 检查版本与元数据
    assert data.get('version') == '1.3.0', f"版本不匹配: {data.get('version')}"
    metadata = data.get('metadata', {})
    assert 'counts' in metadata, "缺少 metadata.counts"

    # 2. 检查七类实体完整性
    required_types = ["KP", "EP", "SK", "MOD", "Method", "Misconception", "Competency"]
    entities = data.get('entities', {})
    for entity_type in required_types:
        assert entity_type in entities, f"缺少实体分类: {entity_type}"
        assert len(entities[entity_type]) > 0, f"实体分类为空: {entity_type}"

    # 3. 检查 ID 唯一性
    all_ids = set()
    for entity_type, item_list in entities.items():
        for item in item_list:
            item_id = item.get('id')
            assert item_id, f"实体缺少 id 属性: {item}"
            assert item_id not in all_ids, f"实体 id 重复: {item_id}"
            all_ids.add(item_id)
            assert item.get('entity_type') == entity_type, f"实体类型标识不一致: {item}"

    # 4. 深度核查 19 类核心模型 MOD 与 negative_cases
    mod_items = entities.get('MOD', [])
    assert len(mod_items) == 19, f"MOD 数量期望为 19，实际为 {len(mod_items)}"
    mod_ids = {m['id'] for m in mod_items}

    for mod in mod_items:
        m_id = mod.get('id')
        m_name = mod.get('name')
        neg_cases = mod.get('negative_cases', [])
        assert len(neg_cases) >= 1, f"模型 {m_id} ({m_name}) 缺少 negative_cases 反例定义卡片！"
        for idx, nc in enumerate(neg_cases):
            assert 'confusing_model' in nc, f"模型 {m_id} 反例 #{idx} 缺少 confusing_model"
            assert 'discrimination_dimension' in nc, f"模型 {m_id} 反例 #{idx} 缺少 discrimination_dimension"
            assert 'positive_features' in nc, f"模型 {m_id} 反例 #{idx} 缺少 positive_features"
            assert 'negative_features' in nc, f"模型 {m_id} 反例 #{idx} 缺少 negative_features"
            assert 'decision_rule' in nc, f"模型 {m_id} 反例 #{idx} 缺少 decision_rule"

    # 5. 检查 EP 关联的 model_id 引用完整性
    for ep in entities.get('EP', []):
        m_ref = ep.get('model_id')
        if m_ref:
            assert m_ref in mod_ids, f"EP {ep.get('id')} 引用了未知的模型 ID: {m_ref}"

    print(f"[PASS] 版本校验通过: v{data['version']}")
    print(f"[PASS] 七大实体类完备性核查 100% 通过 (共 {len(all_ids)} 个实体唯一 ID)")
    print(f"[PASS] 19 类核心模型 MOD 与结构化 negative_cases 反例卡片 100% 覆盖且字段健全！")
    print(f"[PASS] 跨实体引用关系自洽性 100% 通过！")
    return True

if __name__ == '__main__':
    ok = validate_label_bank()
    if ok:
        print("【Label Bank 数据质量门禁校验全部 PASS！】")
        sys.exit(0)
    else:
        print("【Label Bank 校验失败！】")
        sys.exit(1)
