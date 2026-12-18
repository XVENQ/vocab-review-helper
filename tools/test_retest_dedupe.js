const fs = require('fs');
const vm = require('vm');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, '..', '..', 'outputs', '单词复习', '背词助手.html'), 'utf8');
const assert = (cond, msg) => { if (!cond) throw new Error('断言失败：' + msg); };

// 抽取页面真实的“重考池”函数（retestSave / retestRestore / retestPrune / retestDrop / queueWithoutRetest）
const a = html.indexOf('const RETEST_KEY');
const b = html.indexOf('function focusRunning', a);
if (a < 0 || b < 0) throw new Error('找不到重考池函数段');
const poolCode = html.slice(a, b);

const PRELUDE = `
let __store = new Map();
const localStorage = {
  getItem(k) { return __store.has(k) ? __store.get(k) : null; },
  setItem(k, v) { __store.set(String(k), String(v)); },
  removeItem(k) { __store.delete(k); }
};
function todayStr() { return '2026-12-16'; }
function reviewable(w) { return !!(w.meaning || '').trim(); }
let state = { words: [] };
let session = { retest: [] };
const assert = (c, m) => { if (!c) throw new Error(m); };
`;

const TESTS = `
const A = { id: 1, word: 'display', meaning: '展示', nextDate: '2026-12-16' };
const B = { id: 2, word: 'apple', meaning: '苹果', nextDate: '2026-12-16' };
const C = { id: 3, word: 'spite', meaning: '恶意', nextDate: '2026-12-16' };
state.words = [A, B, C];

// 1. 重开恢复：池里 A 未到期，主队列 buildQueue 同时含 A/B/C —— A 必须从主队列剔除，不能再双份
localStorage.setItem(RETEST_KEY, JSON.stringify({ date: todayStr(), items: [{ id: 1, dueAt: Date.now() + 80000 }] }));
session.retest = [];
retestRestore();
retestPrune();
const initial = queueWithoutRetest([A, B, C]);
assert(session.retest.length === 1 && session.retest[0].w.id === 1, '应恢复出 A 的重考条目');
assert(initial.map(w => w.id).join(',') === '2,3', '初始主队列不应再包含池中的 A，实际=' + initial.map(w => w.id));

// 2. A 在队列里被评“良好”后 nextDate 到未来，旧池条目必须被剔除
A.nextDate = '2026-12-18';
const removed = retestDrop(A);
if (removed) retestSave();                    // answer() 中 hadOldRetest 时执行
assert(removed === true && session.retest.length === 0, 'retestDrop 应清掉 A 的旧池条目');
retestPrune();
const saved = JSON.parse(localStorage.getItem(RETEST_KEY));
assert(saved.items.length === 0, '清掉的条目应同步写入持久层，避免下次恢复回来');

// 3. 旧版本重复条目/已排未来条目：prune 去重并保留最早到期
A.nextDate = '2026-12-16';                    // A 当日重考
session.retest = [
  { w: A, dueAt: Date.now() + 90000 },
  { w: A, dueAt: Date.now() + 30000 },
  { w: B, dueAt: Date.now() + 20000 }
];
B.nextDate = '2026-12-19';
retestPrune();
assert(session.retest.length === 1 && session.retest[0].w.id === A.id, '应删掉已评到未来的 B，并保留 A 一条');
assert(session.retest[0].dueAt < Date.now() + 40000, 'A 应保留最早到期的那条');

// 3b. 正常会话队列硬约束：剔除重复 id、把引用挂回 state 活词；已排未来的词绝不留在普通队列
A.nextDate = '2026-12-20';
B.nextDate = '2026-12-16';
const staleA = { id: 1, word: 'display', meaning: '展示', nextDate: '2026-12-16' };
session.queue = [staleA, A, B, { id: 2, word: 'apple', meaning: '苹果', nextDate: '2026-12-18' }];
pruneSessionQueue(false);
assert(session.queue.length === 1 && session.queue[0].id === 2, '普通模式应只保留仍在到期的 B 一条活词');
assert(session.queue[0] === B, '存活词引用应挂回 state.words');
A.nextDate = '2026-12-16';
session.queue = [A, { id: 1, word: 'display', meaning: '展示', nextDate: '2026-12-20' }];
pruneSessionQueue(true);
assert(session.queue.length === 1 && session.queue[0] === A, '手动顽固词模式允许保留一条未到期词，但必须去重');

// 3c. 队尾压缩：队列空了、池中词还要等 1–5 分钟时，压到 10 秒短停顿，不能让人干等；已快到期的不延长
const NOW = Date.now();
session.retest = [
  { w: A, dueAt: NOW + 180000 },
  { w: B, dueAt: NOW + 5000 }
];
const clamped = retestTailDue(NOW);
assert(clamped === true, '长于 10 秒的池中词应被压缩');
assert(session.retest[0].dueAt === NOW + RETEST_TAIL_GAP, '最晚只等到 10 秒，实际=' + (session.retest[0].dueAt - NOW));
assert(session.retest[1].dueAt === NOW + 5000, '本来就快到期（5 秒）的不应被延长');
const savedTail = JSON.parse(localStorage.getItem(RETEST_KEY));
assert(Math.max(...savedTail.items.map(x => x.dueAt)) <= NOW + RETEST_TAIL_GAP, '压缩后的到期时间应持久化');
session.retest = [{ w: A, dueAt: NOW + 3000 }];
assert(retestTailDue(NOW) === false && session.retest[0].dueAt === NOW + 3000, '全部已在 10 秒内时不应改写');

// 4. 页面调用点接线检查：启动/手动会话都先剔除池中词，nextCard 先 prune，answer/studyDone 会 drop
const must = [
  ['startReview', /retestPrune\\(\\);[\\s\\S]{0,180}queueWithoutRetest\\(b\\.queue\\)/],
  ['startHardReview', /retestPrune\\(\\);[\\s\\S]{0,180}queueWithoutRetest\\(shuffle\\(hard\\)\\)/],
  ['startBatch', /retestPrune\\(\\);[\\s\\S]{0,180}queueWithoutRetest\\(shuffle\\(pool\\)\\)/],
  ['nextCard', /function nextCard\\(\\) \\{\\s*retestPrune\\(\\);[^\\n]*\\n\\s*pruneSessionQueue\\(!!session\\.allowFuture\\)/],
  ['answer', /const hadOldRetest = retestDrop\\(cur\\);/],
  ['answer-queue-clean', /session\\.queue = \\(session\\.queue \\|\\| \\[\\]\\)\\.filter\\(w => String\\(w\\.id\\) !== String\\(cur\\.id\\)\\)/],
  ['studyDone', /cur\\.previewAt = todayStr\\(\\);[\\s\\S]{0,120}retestDrop\\(cur\\);/],
  ['retest-examNow1', /dueNow\\.forEach\\(x => session\\.examIds\\.add\\(String\\(x\\.w\\.id\\)\\)\\)/],
  ['retest-examNow2', /due\\.forEach\\(w => session\\.examIds\\.add\\(String\\(w\\.id\\)\\)\\)/],
  ['no-repreview', /const forcedExam = !!\\(session\\.examIds && session\\.examIds\\.has\\(String\\(w\\.id\\)\\)\\);[\\s\\S]{0,160}const preview = !forcedExam && shouldPreview\\(w\\)/],
  ['hard-mode-flag', /session\\.examIds = new Set\\(\\); session\\.allowFuture = true;/]
];
for (const [name, re] of must) assert(re.test(__FULL), name + ' 缺少去重防护接线');
assert(__FULL.includes('retestTailDue(Date.now()); return retestWait();'), 'nextCard 队尾分支缺少压缩调用');
assert(__FULL.includes('<button id="retest-now" type="button" style="display:none">现在开始重考</button>'), '缺少现在开始重考按钮');
assert(__FULL.includes('rn.onclick = retestNow;'), '现在开始重考按钮未绑定');
assert(__FULL.includes('const rnBtn = $("#retest-now"); if (rnBtn) rnBtn.style.display = "none";'), '完成页应隐藏重考按钮');
assert(__FULL.includes('const erEl = $("#empty-review"); if (erEl) erEl.style.display = "none";'), '出卡时应关闭等待屏');
assert(__FULL.includes('const fcEl = $("#stage .flashcard"); if (fcEl) fcEl.style.display = "flex";'), '等待结束后应恢复卡片显示');

console.log('通过：恢复不双份、评后清池、队列去重/未来词过滤、重考不重复预习、队尾等待压缩及全部调用点接线');
`;

const ctx = vm.createContext({ console, Date, JSON, Map, Set, String, Number, Array, Object, Math, RegExp, __FULL: html });
vm.runInContext(PRELUDE + '\n' + poolCode + '\n' + TESTS, ctx, { filename: 'retest-dedupe-test.js' });
