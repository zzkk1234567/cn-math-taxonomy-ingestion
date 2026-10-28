#!/usr/bin/env node
/* 新增节点（draft-nodes-ingestion）的册次、整册与脚本化诊断断言：node tests/test_new_nodes.js （无依赖，仅用 assert） */
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const E = require('../diagnose/engine.js');

let passed = 0;
let failed = 0;
function test(name, fn) {
  try { fn(); passed++; console.log('  ok   ' + name); }
  catch (e) { failed++; console.log('  FAIL ' + name + '\n       ' + (e && e.stack || e).split('\n').slice(0, 4).join('\n       ')); }
}

/* ------------------------------------------------------------ 真实数据 */
const dataDir = path.join(__dirname, '..', 'data');
const topics = JSON.parse(fs.readFileSync(path.join(dataDir, 'topics.json'), 'utf8'));
const deps = JSON.parse(fs.readFileSync(path.join(dataDir, 'dependencies.json'), 'utf8'));
const questions = JSON.parse(fs.readFileSync(path.join(dataDir, 'questions.json'), 'utf8'));
const G = E.buildGraph(topics, deps, questions);

const NEW_IDS = [];
for (let i = 316; i <= 331; i++) NEW_IDS.push('cnm_' + i);
const NEW = new Set(NEW_IDS);
const NEW_HARD_PRE_OF_192 = ['cnm_319', 'cnm_320', 'cnm_322', 'cnm_329'];
const OLD_HARD_PRE_OF_192 = ['cnm_176', 'cnm_191'];
const GRADE_CN = ['七', '八', '九']; // grade 7..9

/** 节点的册次（如 "九下"），由 grade + semester 得到 */
const volumeOfNode = (t) => GRADE_CN[t.grade - 7] + t.semester;
/** 章节串解析出的册 */
const volumeOfChapter = (t) => E.parseChapter(t.chapter).volume;

/* 脚本化答题者：固定种子的 mulberry32，按调用顺序给出 correct / wrong，同一种子永远得到同一序列 */
function scripted(seed) {
  let a = seed >>> 0;
  const rand = function () {
    a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  return function (correctRate) { return rand() < correctRate ? 'correct' : 'wrong'; };
}

/** 按 answerOf(topicId, attempt) 的结果跑完一次诊断，返回会话与出题的 qid 序列 */
function runSession(targets, opts, answerOf) {
  let s = E.createSession(G, targets, opts);
  const asked = [];
  for (let guard = 0; guard < 500; guard++) {
    const it = E.nextItem(G, s);
    if (!it) break;
    asked.push({ topicId: it.topicId, attempt: it.attempt, qid: it.question.id });
    s = E.applyAnswer(G, s, it.topicId, answerOf(it.topicId, it.attempt));
  }
  return { s: s, asked: asked };
}

/* ------------------------------------------------------------ 册次与章节串（Requirement 9.2） */
console.log('册次与章节串');

test('章节串解析出的册与节点 grade、semester 一致：16 个新节点与 cnm_192', () => {
  NEW_IDS.concat(['cnm_192']).forEach((id) => {
    const t = G.byId[id];
    assert.ok(t, id + ' 不存在');
    const pc = E.parseChapter(t.chapter);
    assert.strictEqual(pc.volume, volumeOfNode(t), id + ' 章节册 ' + pc.volume + '，grade/semester 对应 ' + volumeOfNode(t));
    assert.ok(pc.chapterNo && pc.chapterName, id + ' 章节号或章名为空');
  });
});

/* ------------------------------------------------------------ 九下整册（Requirement 9.7） */
console.log('九下整册');

test('gradeTargets(\'九下\') 恰为 37 个，含 cnm_192 / 329 / 330 / 331', () => {
  const g = E.gradeTargets(G, '九下');
  assert.ok(g, '九下 应能解析');
  assert.strictEqual(g.ids.length, 37);
  ['cnm_192', 'cnm_329', 'cnm_330', 'cnm_331'].forEach((id) => assert.ok(g.ids.includes(id), '缺少 ' + id));
});

test('gradeTargets(\'九下\') 与真实数据中章节册为九下的数学正式知识点逐个相等', () => {
  const want = topics
    .filter((t) => !t.external && String(t.id).startsWith('cnm_') && volumeOfChapter(t) === '九下')
    .map((t) => t.id);
  const got = E.gradeTargets(G, '九下').ids;
  assert.deepStrictEqual(got.slice().sort(), want.slice().sort());
});

test('九下整册不含 grade、semester 不为九下的新节点', () => {
  const ids = E.gradeTargets(G, '九下').ids;
  ids.filter((id) => NEW.has(id)).forEach((id) => {
    const t = G.byId[id];
    assert.ok(t.grade === 9 && t.semester === '下', id + ' 不应在九下：grade ' + t.grade + ' semester ' + t.semester);
  });
  const newInVol = NEW_IDS.filter((id) => G.byId[id].grade === 9 && G.byId[id].semester === '下');
  assert.deepStrictEqual(ids.filter((id) => NEW.has(id)).sort(), newInVol.slice().sort());
});

test('八下整册不再含 cnm_192', () => {
  assert.ok(!E.gradeTargets(G, '八下').ids.includes('cnm_192'));
});

/* ------------------------------------------------------------ 穷举 16 个真实节点（Property 24） */
console.log('新节点的图性质与单点脚本化诊断');

NEW_IDS.forEach((id, i) => {
  test(id + '：先修子图以自身结尾，子图每条边的先修在后继之前', () => {
    const sub = E.subgraph(G, [id]);
    assert.strictEqual(sub.nodes[sub.nodes.length - 1], id);
    const pos = new Map(sub.nodes.map((x, k) => [x, k]));
    sub.nodes.forEach((x) => {
      G.prereqs[x].forEach((p) => {
        if (pos.has(p.id)) assert.ok(pos.get(p.id) < pos.get(x), x + ' 的先修 ' + p.id + ' 不在它前面');
      });
    });
  });

  test(id + '：固定种子脚本化答题，不抛异常、题目标识不重复、E.isTestable 为真', () => {
    assert.ok(E.isTestable(G, id), id + ' 不可测');
    const answerOf = scripted(1000 + i);
    const { s, asked } = runSession([id], { limit: 16, seed: 'node-' + id }, () => answerOf(0.4));
    assert.ok(asked.length > 0 && asked.length <= 16, id + ' 题量 ' + asked.length);
    const qids = asked.map((a) => a.qid);
    assert.strictEqual(new Set(qids).size, qids.length, id + ' 出现重复题目标识');
    asked.forEach((a, k) => {
      assert.strictEqual(s.answers[k].qid, a.qid);
      assert.ok(G.bank[a.topicId].some((q) => q.id === a.qid), a.qid + ' 不属于 ' + a.topicId);
    });
  });
});

/* ------------------------------------------------------------ cnm_192 回溯（Requirement 9.6，D5 口径） */
console.log('cnm_192 回溯');

test('cnm_192 的硬先修恰为 176、191 与四个新节点（319、320、322、329）', () => {
  const hard = G.prereqs['cnm_192'].filter((p) => p.strength === 'hard').map((p) => p.id).sort();
  assert.deepStrictEqual(hard, OLD_HARD_PRE_OF_192.concat(NEW_HARD_PRE_OF_192).sort());
  assert.strictEqual(G.prereqs['cnm_192'].length, 6);
});

test('cnm_192 两次答错后，下一题取自它的硬先修', () => {
  let s = E.createSession(G, ['cnm_192'], { limit: 16, seed: 'd5-first' });
  let it = E.nextItem(G, s);
  assert.strictEqual(it.topicId, 'cnm_192');
  assert.strictEqual(it.attempt, 1);
  s = E.applyAnswer(G, s, 'cnm_192', 'wrong');
  it = E.nextItem(G, s);
  assert.strictEqual(it.topicId, 'cnm_192');
  assert.strictEqual(it.attempt, 2);
  s = E.applyAnswer(G, s, 'cnm_192', 'wrong');
  assert.strictEqual(E.statusOf(s, 'cnm_192'), 'weak');
  it = E.nextItem(G, s);
  assert.ok(it, '两次答错后应有下一题');
  const hardPre = G.prereqs['cnm_192'].filter((p) => p.strength === 'hard').map((p) => p.id);
  assert.ok(hardPre.includes(it.topicId), '下一题 ' + it.topicId + ' 不是 cnm_192 的硬先修');
});

test('旧先修答对、新先修答错：四个新节点都被问到并判定，题量 16 内不重复出题', () => {
  // 脚本：cnm_192 与四个新先修答错，其余（含 176、191 与它们的先修）答对
  const wrongSet = new Set(['cnm_192'].concat(NEW_HARD_PRE_OF_192));
  const { s, asked } = runSession(['cnm_192'], { limit: 16, seed: 'd5-scripted' },
    (topicId) => (wrongSet.has(topicId) ? 'wrong' : 'correct'));

  assert.ok(asked.length <= 16, '题量 ' + asked.length);
  const qids = asked.map((a) => a.qid);
  assert.strictEqual(new Set(qids).size, qids.length, '出现重复题目标识');

  assert.strictEqual(E.statusOf(s, 'cnm_192'), 'weak');
  NEW_HARD_PRE_OF_192.forEach((id) => {
    assert.ok(asked.some((a) => a.topicId === id), id + ' 未被问到');
    assert.strictEqual(s.status[id] && s.status[id].src, 'direct', id + ' 未被判定');
    assert.strictEqual(E.statusOf(s, id), 'weak', id + ' 应判为薄弱');
  });
  OLD_HARD_PRE_OF_192.forEach((id) => {
    assert.strictEqual(E.statusOf(s, id), 'mastered', id + ' 应判为掌握');
  });
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
