#!/usr/bin/env node
/* 新增节点冒烟测试：无头 Chrome + CDP（与 scripts/screenshot.js 相同做法，无新依赖）。
 *
 *   node tests/smoke_new_nodes.js
 *
 * 做的事：起 python http.server，启动系统 Chrome（headless），
 *   1) 打开 explore/#cnm_316 … cnm_331 与 explore/#cnm_192 的详情，断言控制台与网络无 error，
 *      且详情标题与 topics.json 中的名称一致；
 *   2) 打开考频着色后，逐个检查新节点：未被标为考点的新节点显示为 cold（淡化，样本未涉及）；
 *   3) 打开 diagnose/?grade=九下（整册）与 diagnose/?target=cnm_192，断言无控制台与网络 error，
 *      且没有错误卡片，目标页能出第一题。
 * 不写入 screenshots/，不修改数据或引擎。
 * 环境变量：CHROME=/path/to/chrome  PORT=8766  DEBUG_PORT=9334
 */
'use strict';
const { spawn } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');

const WebSocket = globalThis.WebSocket || require('undici').WebSocket;
const ROOT = path.join(__dirname, '..');
const PORT = parseInt(process.env.PORT || '8766', 10);
const DEBUG_PORT = parseInt(process.env.DEBUG_PORT || '9334', 10);
const BASE = 'http://127.0.0.1:' + PORT;

const NEW_IDS = [];
for (let n = 316; n <= 331; n++) NEW_IDS.push('cnm_' + n);
const EXPLORE_IDS = NEW_IDS.concat(['cnm_192']);

const topics = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'topics.json'), 'utf8'));
const NAME = {};
topics.forEach((t) => { NAME[t.id] = t.name; });
const heat = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'exam-heat.json'), 'utf8'));

function findChrome() {
  const cands = [process.env.CHROME,
    process.env['ProgramFiles'] && path.join(process.env['ProgramFiles'], 'Google/Chrome/Application/chrome.exe'),
    process.env['ProgramFiles(x86)'] && path.join(process.env['ProgramFiles(x86)'], 'Google/Chrome/Application/chrome.exe'),
    process.env['LOCALAPPDATA'] && path.join(process.env['LOCALAPPDATA'], 'Google/Chrome/Application/chrome.exe'),
    '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].filter(Boolean);
  const hit = cands.find((p) => fs.existsSync(p));
  if (!hit) throw new Error('找不到 Chrome/Chromium，请设置环境变量 CHROME');
  return hit;
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function getText(url) {
  return new Promise((resolve, reject) => {
    http.get(url, (res) => {
      let b = '';
      res.on('data', (c) => { b += c; });
      res.on('end', () => resolve({ status: res.statusCode, body: b }));
    }).on('error', reject);
  });
}
async function waitFor(fn, what, ms) {
  const end = Date.now() + (ms || 15000);
  for (;;) {
    try { const v = await fn(); if (v) return v; } catch (e) { /* 重试 */ }
    if (Date.now() > end) throw new Error('等待超时：' + what);
    await sleep(100);
  }
}

class CDP {
  constructor(ws) {
    this.ws = ws; this.id = 0; this.pending = new Map(); this.handlers = [];
    ws.addEventListener('message', (m) => this.onMessage(m.data));
  }
  static async connect(url) {
    const ws = new WebSocket(url);
    await new Promise((res, rej) => { ws.addEventListener('open', res); ws.addEventListener('error', rej); });
    return new CDP(ws);
  }
  onMessage(data) {
    const msg = JSON.parse(data);
    if (msg.id && this.pending.has(msg.id)) {
      const { resolve, reject } = this.pending.get(msg.id);
      this.pending.delete(msg.id);
      if (msg.error) reject(new Error(msg.error.message)); else resolve(msg.result);
    } else if (msg.method) this.handlers.forEach((h) => h(msg));
  }
  send(method, params) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params: params || {} }));
    return new Promise((resolve, reject) => this.pending.set(id, { resolve, reject }));
  }
  on(fn) { this.handlers.push(fn); }
}

async function main() {
  const chromePath = findChrome();
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'cnm-smoke-'));
  const server = spawn('python', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: ROOT, stdio: 'ignore' });
  const chrome = spawn(chromePath, [
    '--headless=new', '--remote-debugging-port=' + DEBUG_PORT, '--user-data-dir=' + profile,
    '--window-size=1280,900', '--no-first-run', '--no-default-browser-check',
    '--disable-gpu', '--no-sandbox', '--disable-dev-shm-usage',
    '--disable-background-networking', '--disable-sync', '--disable-default-apps', '--disable-extensions',
    '--disable-component-update', '--metrics-recording-only', '--no-pings',
    '--safebrowsing-disable-auto-update',
    '--disable-features=Translate,OptimizationHints,MediaRouter,DialMediaRouteProvider',
    'about:blank'
  ], { stdio: 'ignore' });

  let errors = [];
  const results = [];
  const check = (ok, msg) => {
    results.push({ ok: !!ok, msg });
    console.log((ok ? '  ok   ' : '  FAIL ') + msg);
  };
  let fatal = null;

  try {
    await waitFor(async () => (await getText(BASE + '/diagnose/engine.js')).status === 200, 'http.server');
    const page = await waitFor(async () => {
      const r = await getText('http://127.0.0.1:' + DEBUG_PORT + '/json/list');
      return JSON.parse(r.body).find((t) => t.type === 'page');
    }, 'Chrome 调试端口');
    const cdp = await CDP.connect(page.webSocketDebuggerUrl);

    cdp.on((m) => {
      if (m.method === 'Runtime.exceptionThrown') {
        const d = m.params.exceptionDetails;
        errors.push('exception: ' + ((d.exception && d.exception.description) || d.text));
      }
      if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') {
        errors.push('console.error: ' + m.params.args.map((a) => a.value || a.description).join(' '));
      }
      if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') {
        errors.push('log: ' + m.params.entry.text + ' ' + (m.params.entry.url || ''));
      }
      if (m.method === 'Network.responseReceived' && m.params.response.status >= 400) {
        const url = m.params.response.url;
        if (!/\/favicon\.ico(?:$|\?)/.test(url)) errors.push('http ' + m.params.response.status + ' ' + url);
      }
      if (m.method === 'Network.loadingFailed' && !m.params.canceled) {
        errors.push('network: ' + m.params.errorText);
      }
    });
    await Promise.all(['Runtime', 'Log', 'Page', 'Network'].map((d) => cdp.send(d + '.enable')));
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

    const evalJs = async (expr) => {
      const r = await cdp.send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
      if (r.exceptionDetails) throw new Error('evaluate 失败：' + JSON.stringify(r.exceptionDetails.exception && r.exceptionDetails.exception.description));
      return r.result.value;
    };
    // 每次导航前清空错误；加查询串强制整页重载（避免仅 hash 变化时沿用旧页面状态）
    let seq = 0;
    const goto = async (urlPath, readyExpr, what) => {
      errors = [];
      const sep = urlPath.indexOf('?') >= 0 ? '&' : '?';
      const hashAt = urlPath.indexOf('#');
      const url = hashAt >= 0
        ? urlPath.slice(0, hashAt) + sep + 'smoke=' + (++seq) + urlPath.slice(hashAt)
        : urlPath + sep + 'smoke=' + (++seq);
      await cdp.send('Page.navigate', { url: BASE + url });
      await waitFor(() => evalJs('document.readyState === "complete"'), 'load ' + what);
      await waitFor(() => evalJs(readyExpr), 'ready ' + what, 20000);
      await sleep(600); // 留出异步脚本与 fetch 的时间
    };
    const errorText = () => errors.slice(0, 5).join(' | ');

    console.log('探索页：新节点详情');
    for (const id of EXPLORE_IDS) {
      await goto('/explore/#' + id,
        '!!(window.__cy && window.__cy.nodes().length > 0 && document.querySelector(".detail-title") && document.querySelector(".detail-title").textContent.trim())',
        'explore/#' + id);
      check(errors.length === 0, 'explore/#' + id + ' 无控制台与网络 error' + (errors.length ? '：' + errorText() : ''));
      const title = await evalJs('document.querySelector(".detail-title").textContent');
      check(String(title).includes(NAME[id]), 'explore/#' + id + ' 详情标题为「' + NAME[id] + '」');
    }

    console.log('探索页：考频着色');
    await goto('/explore/', 'document.readyState === "complete" && !!document.getElementById("heat-toggle")', 'explore 首页');
    await waitFor(() => evalJs('(() => { const b = document.getElementById("heat-toggle"); return !!b && !b.hidden; })()'), 'heat-toggle 显示', 20000);
    const heatOn = await evalJs('document.getElementById("heat-toggle").classList.contains("on")');
    if (!heatOn) await evalJs('document.getElementById("heat-toggle").click()');
    check(await evalJs('document.getElementById("heat-toggle").classList.contains("on")'), '考频开关已打开');
    check(String(await evalJs('document.getElementById("heat-legend-text").textContent')).includes('样本未涉及'), '图例说明包含「样本未涉及」');

    const inHeat = new Set(Object.keys(heat.topics));
    const notInHeat = NEW_IDS.filter((id) => !inHeat.has(id));
    check(notInHeat.length === NEW_IDS.length, '新节点均不在考频数据中（' + notInHeat.length + ' / ' + NEW_IDS.length + '）');

    const coldProblems = [];
    let coldChecked = 0;
    for (const id of NEW_IDS) {
      await goto('/explore/#' + id,
        '!!(window.__cy && window.__cy.nodes().length > 0 && document.querySelector(".detail-title"))',
        'explore/#' + id + '（考频开）');
      check(errors.length === 0, 'explore/#' + id + '（考频开）无控制台与网络 error' + (errors.length ? '：' + errorText() : ''));
      // 视图里所有新节点（作为邻居出现，而不是当前选中节点）都应淡化
      const seen = await evalJs(`(() => {
        const cy = window.__cy;
        const ids = ${JSON.stringify(NEW_IDS)};
        return ids.map((nid) => {
          const n = cy.getElementById(nid);
          if (!n || n.empty()) return null;
          return { id: nid, current: n.hasClass('current'), cold: n.hasClass('cold'), opacity: n.numericStyle('opacity') };
        }).filter(Boolean);
      })()`);
      for (const info of seen) {
        if (info.current) continue; // 当前选中节点不淡化
        coldChecked++;
        if (!info.cold || Math.abs(info.opacity - 0.5) > 0.01) coldProblems.push(info.id + '(cold=' + info.cold + ', opacity=' + info.opacity + ')');
      }
    }
    check(coldChecked > 0, '至少有一个新节点在某个详情的图里被检查（' + coldChecked + ' 次）');
    check(coldProblems.length === 0, '图中出现的新节点都淡化为「样本未涉及」' + (coldProblems.length ? '：' + coldProblems.join('；') : ''));

    console.log('诊断页');
    const diagReady = '!!(document.querySelector(".err") || document.querySelector(".q-text") || document.querySelector("#target-list") || document.querySelector("#summary"))';
    await goto('/diagnose/?grade=九下', diagReady, 'diagnose 九下整册');
    check(errors.length === 0, 'diagnose/?grade=九下 无控制台与网络 error' + (errors.length ? '：' + errorText() : ''));
    check(!(await evalJs('!!document.querySelector(".err")')), 'diagnose/?grade=九下 没有错误卡片');

    await goto('/diagnose/?target=cnm_192', diagReady, 'diagnose target cnm_192');
    check(errors.length === 0, 'diagnose/?target=cnm_192 无控制台与网络 error' + (errors.length ? '：' + errorText() : ''));
    check(!(await evalJs('!!document.querySelector(".err")')), 'diagnose/?target=cnm_192 没有错误卡片');
    check(await evalJs('!!document.querySelector(".q-text")'), 'diagnose/?target=cnm_192 出了第一题');
  } catch (e) {
    fatal = e;
  } finally {
    try { chrome.kill(); } catch (e) { /* 忽略 */ }
    try { server.kill(); } catch (e) { /* 忽略 */ }
    await sleep(500);
    try { fs.rmSync(profile, { recursive: true, force: true }); } catch (e) { /* Chrome 可能仍占用，忽略 */ }
  }

  const failed = results.filter((r) => !r.ok);
  if (fatal) {
    console.log('致命错误：' + (fatal && fatal.message));
    process.exitCode = 2;
    return;
  }
  console.log('');
  console.log('共 ' + results.length + ' 项，通过 ' + (results.length - failed.length) + '，失败 ' + failed.length);
  process.exitCode = failed.length ? 1 : 0;
}

main().catch((e) => { console.error(e); process.exitCode = 2; });
