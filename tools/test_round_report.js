const fs = require('fs');
const vm = require('vm');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, '..', '..', 'outputs', '单词复习', '背词助手.html'), 'utf8');
const assert = (c, m) => { if (!c) throw new Error('断言失败：' + m); };

// 1) 抽取本轮统计持久化代码（const ROUND_KEY → roundRestore();）
const a = html.indexOf('const ROUND_KEY');
const b = html.indexOf('// 本轮结算战报', 0) >= 0 ? html.indexOf('roundRestore();', a) + 'roundRestore();'.length : -1;
assert(a > 0 && b > a, '找不到轮次统计持久化代码段');
const roundCode = html.slice(a, b);

// 2) 抽取 renderRoundReport 函数
const ra = html.indexOf('function renderRoundReport() {');
const rb = html.indexOf('function startReview() {', ra);
assert(ra > 0 && rb > ra, '找不到 renderRoundReport');
const reportCode = html.slice(ra, rb);

// 2b) 高频徽标真实助手（renderRoundReport 的掌握词会调用 isHighFreq / freqBadgeHtml）
const ha = html.indexOf('function isHighFreq(');
const hb = html.indexOf('// 派生词回退', ha);
assert(ha > 0 && hb > ha, '找不到 isHighFreq / freqBadgeHtml');
const hfCode = html.slice(ha, hb);
const escFn = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

function makeEnv() {
  const store = new Map();
  const localStorage = {
    getItem(k) { return store.has(k) ? store.get(k) : null; },
    setItem(k, v) { store.set(k, String(v)); },
    removeItem(k) { store.delete(k); }
  };
  let today = '2026-12-18';
  const state = { words: [], totalReviews: 0, streak: { count: 3 }, settings: {} };
  const session = { rr: undefined, masteredNow: undefined, roundBase: undefined, spentMs: 0 };
  const box = { style: { display: 'none' }, innerHTML: '' };
  const ctx = vm.createContext({
    console, Date, JSON, Math, Number, String, Array, Object, RegExp, Set, Map,
    localStorage, state, session, box,
    KEY: 'beici',
    esc: escFn,
    HIGH_FREQ_SET: new Set(['alpha']),   // 测试基准：alpha 视为高频词，其余普通词
    todayStr: () => today,
    setToday: v => { today = v; },
    vocabState: w => w && w.prof >= 75 ? 'mastered' : 'learning',
    $: sel => sel === '#round-report' ? box : null
  });
  vm.runInContext(hfCode + '\n' + roundCode + '\n' + reportCode, ctx);
  return { ctx, store, state, session, box };
}

// 2. 新的一天：roundReset 建立基线并落盘
{
  const { ctx, state, session, store } = makeEnv();
  state.words = [
    { word: 'alpha', prof: 80, meaning: '甲' },
    { word: 'beta', prof: 20, meaning: '乙' },
    { word: 'bstar', prof: 99, meaning: '占位' }
  ];
  state.totalReviews = 120;
  assert(ctx.roundRestore() === false, '无存储时 roundRestore 应返回 false');
  ctx.roundReset();
  assert(JSON.stringify(session.rr) === '[0,0,0,0]', 'roundReset 应清零分布');
  assert(session.roundBase.mastered === 1, '基线已掌握数应排除 bstar，实际=' + session.roundBase.mastered);
  assert(session.roundBase.totalReviews === 120, '基线累计次数应记录');
  assert(store.has('beici_round'), 'roundReset 应写 localStorage');
}

// 3. 评分后模拟 PWA 被杀后重开：本轮 rr/masteredNow/spentMs 必须完整恢复
{
  const { ctx, session, store } = makeEnv();
  ctx.roundReset();
  session.rr = [1, 1, 2, 1];                      // 共 5 条评分记录
  session.masteredNow = [{ word: 'alpha', meaning: '甲' }];
  session.spentMs = 65000;
  ctx.roundSave();
  // 重载：内存清空，只读 localStorage
  session.rr = undefined; session.masteredNow = undefined; session.roundBase = undefined; session.spentMs = 0;
  assert(ctx.roundRestore() === true, '同日重载应恢复本轮');
  assert(JSON.stringify(session.rr) === '[1,1,2,1]', '评分分布应恢复，实际=' + JSON.stringify(session.rr));
  assert(session.masteredNow.length === 1 && session.masteredNow[0].word === 'alpha', '本轮新掌握词应恢复');
  assert(session.spentMs === 65000, '本轮用时应恢复');
  assert(session.roundBase && session.roundBase.mastered === 0, '基线应恢复');

  // 渲染战报（5 条评分不再被隐藏）
  const { box, state } = ctx;
  state.words = [{ word: 'alpha', prof: 80, meaning: '甲', lastRated: '2026-12-18' }];
  ctx.renderRoundReport();
  assert(box.style.display === '', '本轮战报应显示');
  assert(box.innerHTML.includes('5 词'), '战报应显示 5 词');
  assert(box.innerHTML.includes('一遍过率 60%'), '战报应显示一遍过率 60%，实际=' + box.innerHTML.slice(0, 200));
  assert(box.innerHTML.includes('本轮 1 个词升级为已掌握'), '战报应显示新掌握里程碑');
  assert(box.innerHTML.includes('freq-badge') && box.innerHTML.includes('高频'), '战报里高频掌握词应带统一高频徽标，实际=' + box.innerHTML.slice(0, 400));
}

// 4. 跨天：旧日期轮次应作废，不脏新一天的战报
{
  const { ctx, session, store, box, state } = makeEnv();
  store.set('beici_round', JSON.stringify({
    date: '2026-12-17', rr: [5, 4, 3, 2], masteredNow: [], roundBase: { mastered: 0, totalReviews: 0 }, spentMs: 99999
  }));
  assert(ctx.roundRestore() === false, '跨天轮次不应恢复');
  assert(!store.has('beici_round'), '跨天旧轮次应清除');
  assert(session.rr === undefined, '跨天不应把旧 rr 带进新一天');
  state.words = [{ word: 'alpha', prof: 80, meaning: '甲', lastRated: '2026-12-18' }];
  ctx.renderRoundReport();
  assert(box.innerHTML.includes('今日已完成'), '无本轮统计时应显示今日兜底正反馈');
  assert(box.innerHTML.includes('1 词'), '兜底应显示今日已评词数');
  assert(!box.innerHTML.includes('16 词'), '兜底不能混入旧轮次次数');
}

// 5. 旧版本/未保存轮次兜底：完成页绝不空白（30 个词今日已评 → 显示正反馈）
{
  const { ctx, state, box } = makeEnv();
  state.words = Array.from({ length: 30 }, (_, i) => ({
    word: 'w' + i, prof: i < 5 ? 80 : 20, meaning: '词' + i, lastRated: '2026-12-18'
  }));
  state.totalReviews = 300;
  ctx.renderRoundReport();
  assert(box.style.display === '', '兜底正反馈应显示');
  assert(box.innerHTML.includes('30 词') && box.innerHTML.includes('今日已完成'), '兜底应显示 30 词/今日已完成');
  assert(box.innerHTML.includes('已掌握 5 / 30'), '兜底应包含词表进度');
}

// 6. 今天完全没学：不显示战报
{
  const { ctx, state, box } = makeEnv();
  state.words = [{ word: 'alpha', prof: 20, meaning: '甲', lastRated: '' }];
  ctx.renderRoundReport();
  assert(box.style.display === 'none', '无任何今日记录时应隐藏战报');
}

// 7. 页面接线与统计口径
assert(html.includes('roundSave();           // 每评一张就落盘本轮战报'), 'answer 未保存轮次战报');
assert(/session\.spentMs \+= spent;\s*roundSave\(\);/.test(html), 'studyDone 未保存本轮用时');
assert(/if \(!session\.rr \|\| !session\.roundBase\) roundReset\(\);/.test(html), 'startReview 应只在无本轮时重置');
assert((html.match(/roundReset\(\);/g) || []).length >= 3, '新年轮与手动轮应调用 roundReset');
assert(html.includes('planIds.has(w.id) && w.nextDate <= t && reviewable(w)'), '完成页待巩固应按今日计划过滤');
assert(!html.includes('还有 753 张待巩固'), '不应残留计划外 753 词文案');

console.log('通过：轮次统计持久化、跨天清零、旧会话兜底正反馈、完成页计划口径');
