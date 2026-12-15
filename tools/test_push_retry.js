const fs = require('fs');
const vm = require('vm');
const path = require('path');

const htmlPath = path.join(__dirname, '..', '..', 'outputs', '单词复习', '背词助手.html');
const html = fs.readFileSync(htmlPath, 'utf8');
const start = html.indexOf('/* ==== 同步客户端');
const end = html.indexOf('$("#btn-offlinecopy").onclick');
if (start < 0 || end < 0) throw new Error('找不到同步客户端代码段');
const clientCode = html.slice(start, end);

const PRELUDE = `
const assert = (cond, msg) => { if (!cond) throw new Error('断言失败：' + msg); };
let __now = 1700000000000, __seq = 1;
const __timers = new Map();
function setTimeout(fn, ms) { const id = __seq++; __timers.set(id, { at: __now + Math.max(0, Number(ms) || 0), fn }); return id; }
function clearTimeout(id) { __timers.delete(id); }
function setInterval() { return 0; }
async function __flush() { for (let i = 0; i < 30; i++) await Promise.resolve(); }
async function __advance(ms) {
  const target = __now + ms;
  while (true) {
    let pick = null;
    for (const [id, t] of __timers) if (t.at <= target && (!pick || t.at < pick.t.at)) pick = { id, t };
    if (!pick) break;
    __timers.delete(pick.id);
    __now = Math.max(__now, pick.t.at);
    pick.t.fn();
    await __flush();
  }
  __now = target;
  await __flush();
}
class FakeDate extends Date {
  constructor(...a) { if (a.length === 0) super(__now); else super(...a); }
  static now() { return __now; }
}
Date = FakeDate;
const __ls = new Map();
const localStorage = {
  getItem(k) { return __ls.has(k) ? __ls.get(k) : null; },
  setItem(k, v) { __ls.set(String(k), String(v)); },
  removeItem(k) { __ls.delete(k); }
};
const location = { protocol: 'https:', hostname: 'xvenq.github.io', href: 'https://xvenq.github.io/vocab-review-helper/' };
const document = { visibilityState: 'visible', hidden: false, addEventListener() {} };
const window = { addEventListener() {} };
const navigator = { onLine: true };
let __status = '', __absorbed = 0;
let KEY = 'cihui_v1';
let state = { words: [], deleted: [], settings: { maxReview: 40 }, updatedAt: 1 };
let session = { queue: [], retry: [], retest: [] };
let cur = null;
function todayStr() { return '2026-12-15'; }
function pickTodayTime(a, b) { return a || b; }
function mergeWords(localWords, serverWords, localTomb, serverTomb) {
  return { words: (localWords || []).map(w => Object.assign({}, w)), deleted: (localTomb || []).slice() };
}
function rebuildSyncSnapshot() {}
function wordRecency(w) { return Number(w.mt) || 0; }
function canonOf(w) { return JSON.stringify(w); }
function mergeDeleted(a, b) { return (a || []).concat(b || []); }
function retestSave() {}
function applyData() {}
function setFileStatus(m) { __status = m; }
function renderStats() {}
let __fetchHandlers = [];
async function fetch(url, opts) {
  if (!__fetchHandlers.length) { console.log('unexpected fetch now=', __now, 'timers=', [...__timers.values()].map(t => t.at)); throw new Error('没有配置 fetch 响应：' + url); }
  const h = __fetchHandlers.shift();
  return await h(url, opts || {});
}
function okJson(obj) { return { ok: true, status: 200, json: async () => obj }; }
`;

const TESTS = `
(async () => {
  // 1) 局域网：两次断网失败后按退避自动重试成功，并清除待推标记
  SERVER_MODE = true; syncRev = 1; syncBlocked = false; syncRetryAt = 0; syncFails = 0;
  state = { words: [{ id: 1, word: 'apple', step: 0, mt: 1 }], deleted: [], settings: { maxReview: 40 }, updatedAt: 1 };
  __ls.clear(); syncMarkPending(true);
  let lanCalls = 0, lastPayload = null;
  __fetchHandlers = [
    async () => { lanCalls++; throw new Error('offline-1'); },
    async () => { lanCalls++; throw new Error('offline-2'); },
    async (url, opts) => { lanCalls++; lastPayload = JSON.parse(opts.body); return okJson({ rev: 2, data: { words: state.words, deleted: [] } }); }
  ];
  scheduleSync(0);
  await __advance(0);
  assert(lanCalls === 1 && syncHasPending(), 'LAN 首次失败后应保留待推');
  assert(__status.includes('第 1 次') && __status.includes('自动重试'), 'LAN 失败状态应提示重试');
  await __advance(1999); assert(lanCalls === 1, 'LAN 未到退避时间不应重试');
  await __advance(1); assert(lanCalls === 2, 'LAN 第一次退避后应重试');
  await __advance(3999); assert(lanCalls === 2, 'LAN 第二次退避应为 4 秒');
  await __advance(1); assert(lanCalls === 3, 'LAN 第三次请求应成功');
  assert(!syncHasPending(), 'LAN 成功后应清除持久化待推标记');
  assert(syncRev === 2 && syncFails === 0 && !__status.includes('重试'), 'LAN 成功后版本/失败计数/状态应复位');
  assert(lastPayload.rev === 1 && lastPayload.data.words[0].word === 'apple', 'LAN payload 应正常');

  // 2) 局域网：推送在途时再次保存，本轮结束后必须补推最新 state
  syncRev = 2; syncDirty = false; __ls.clear();
  let releaseLan;
  const lanPending = new Promise(res => { releaseLan = res; });
  let lanCount2 = 0, secondBody = null;
  __fetchHandlers = [
    async () => { lanCount2++; return await lanPending; },
    async (url, opts) => { lanCount2++; secondBody = JSON.parse(opts.body); return okJson({ rev: 4, data: { words: state.words, deleted: [] } }); }
  ];
  syncMarkPending(true); scheduleSync(0); await __advance(0);
  assert(lanCount2 === 1 && syncInFlight, 'LAN 第一单应处于在途');
  state.words[0].step = 1; state.words[0].mt = 10; syncMarkPending(true); scheduleSync();
  assert(syncDirty, '在途期间 scheduleSync 应置 syncDirty');
  releaseLan(okJson({ rev: 3, data: { words: [{ id: 1, word: 'apple', step: 0, mt: 1 }], deleted: [] } }));
  await __flush();
  assert(!syncInFlight && syncHasPending(), '第一单完成时若还有新改动，待推标记不能被清除');
  await __advance(0);
  assert(lanCount2 === 2, 'in-flight 完成后应自动补推第二次');
  assert(secondBody.data.words[0].step === 1 && secondBody.rev === 3, '补推应携带最新评分与最新 rev');
  assert(!syncHasPending() && syncRev === 4, '补推成功后才清除待推并更新 rev');

  // 3) 云通道：GET 连续网络失败后自动退避重试，最终 GET+PUT 成功
  location.protocol = 'https:'; location.hostname = 'xvenq.github.io';
  __ls.clear(); __ls.set('cihui_github_token', 'x'); cloudInFlight = false; cloudBlocked = false; cloudRetryAt = 0; cloudFails = 0;
  syncRev = 0;
  let cloudCalls = 0;
  const metaOk = () => okJson({ sha: 'sha1', content: btoa('{}') });
  __fetchHandlers = [
    async () => { cloudCalls++; throw new Error('net-1'); },
    async () => { cloudCalls++; throw new Error('net-2'); },
    async () => { cloudCalls++; return metaOk(); },
    async () => { cloudCalls++; return okJson({ content: { sha: 'sha2' } }); }
  ];
  cloudMarkPending(true); scheduleCloud(0);
  await __advance(0);
  assert(cloudCalls === 1 && cloudHasPending() && __status.includes('第 1 次'), '云端首次失败应保留待推并提示');
  await __advance(2999); assert(cloudCalls === 1, '云端 3 秒退避未到不应重试');
  await __advance(1); assert(cloudCalls === 2, '云端 3 秒后应第一次重试');
  await __advance(6000); assert(cloudCalls === 4, '云端 6 秒退避后应 GET+PUT 成功');
  assert(!cloudHasPending() && cloudInFlight === false, '云端成功后应清除待推并释放在途锁');
  assert(cloudRetryAt === 0 && cloudFails === 0 && __status.includes('已推送'), '云端成功后重试状态应复位');

  // 4) 云通道：在途期间再次保存，PUT 完成后必须补推最新内容
  __ls.clear(); __ls.set('cihui_github_token', 'x'); cloudMarkPending(true);
  let releaseGet;
  const getPending = new Promise(res => { releaseGet = res; });
  let cloudCount2 = 0, putBodies = [];
  __fetchHandlers = [
    async () => { cloudCount2++; return await getPending; },
    async (url, opts) => { cloudCount2++; putBodies.push(JSON.parse(opts.body)); return okJson({ content: { sha: 's1' } }); },
    async () => { cloudCount2++; return okJson({ sha: 's2', content: btoa(JSON.stringify({ words: [], deleted: [] })) }); },
    async (url, opts) => { cloudCount2++; putBodies.push(JSON.parse(opts.body)); return okJson({ content: { sha: 's3' } }); }
  ];
  state.words[0].step = 2; state.words[0].mt = 20;
  scheduleCloud(0); await __advance(0);
  assert(cloudCount2 === 1 && cloudInFlight, '云端第一单应处于 GET 在途');
  state.words[0].step = 3; state.words[0].mt = 30; cloudMarkPending(true); scheduleCloud();
  assert(cloudDirty, '云在途期间再 scheduleCloud 应置 cloudDirty');
  releaseGet(metaOk());
  await __flush();
  assert(cloudCount2 === 2, 'GET 释放后应完成第一单 PUT');
  await __advance(0);
  assert(cloudCount2 === 4, '第一单完成后应自动执行第二轮 GET+PUT');
  assert(putBodies.length === 2, '应有两次 PUT');
  const secondJson = JSON.parse(Buffer.from(putBodies[1].content, 'base64').toString('utf8'));
  assert(secondJson.words[0].step === 3 && secondJson.words[0].mt === 30, '补推应包含在途期间的新评分');
  assert(!cloudHasPending() && !cloudDirty && cloudInFlight === false, '补推完成后才清除待推/在途状态');

  console.log('通过 4 组：LAN 失败退避重试、LAN 在途补推、云端失败退避重试、云端在途补推');
})().catch(e => { console.error(e.stack || e); process.exitCode = 1; });
`;

const ctx = vm.createContext({ console, process, Buffer, AbortController, URL, btoa, atob, encodeURIComponent, decodeURIComponent, unescape, Promise, Map, Set, JSON, Math, Number, String, Object, Array, Error, RegExp });
vm.runInContext(PRELUDE + '\n' + clientCode + '\n' + TESTS, ctx, { filename: 'sync-client-test.js' });
