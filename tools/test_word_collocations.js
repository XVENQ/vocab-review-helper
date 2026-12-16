const fs = require('fs');
const vm = require('vm');
const path = require('path');

const htmlPath = path.join(__dirname, '..', '..', 'outputs', '单词复习', '背词助手.html');
const html = fs.readFileSync(htmlPath, 'utf8');
const assert = (cond, msg) => { if (!cond) throw new Error('断言失败：' + msg); };

const cm = html.match(/const COLLOC = (\{.*?\});\s*\/\* ==== WORD-COLLOC-END ==== \*\//s);
assert(cm, '找不到 COLLOC 常量');
const colloc = JSON.parse(cm[1]);
const fnStart = html.indexOf('function collocHtml(word)');
const fnEnd = html.indexOf('function startHint(w)', fnStart);
assert(fnStart >= 0 && fnEnd > fnStart, '找不到 collocHtml 函数');
const fnCode = html.slice(fnStart, fnEnd);

const ctx = vm.createContext({
  COLLOC: colloc,
  esc: s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])),
});
vm.runInContext(fnCode, ctx);

const keys = Object.keys(colloc);
assert(keys.length === 61, '搭配词数应为 61，实际 ' + keys.length);
assert(keys.reduce((n, k) => n + colloc[k].length, 0) === 83, '搭配条数应为 83');
const wordForms = k => {
  const stem = /y$/.test(k) ? k.slice(0, -1) : k;
  const fs = [k, k + 's', k + 'es', k + 'ed', k + 'ing', stem + 'ied', stem + 'ies', stem + 'ing'];
  if (/e$/.test(k)) { fs.push(k + 'd'); fs.push(k.slice(0, -1) + 'ing'); }
  return fs;
};
for (const [k, list] of Object.entries(colloc)) {
  assert(list.length >= 1 && list.length <= 2, k + ' 应只有 1–2 条搭配');
  for (const it of list) {
    assert(Array.isArray(it) && it.length === 2 && it[0] && it[1], k + ' 搭配格式错误');
    const forms = wordForms(k).map(x => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|');
    assert(new RegExp('\\b(?:' + forms + ')\\b', 'i').test(it[0]), k + ' 的搭配必须出现该词或其词形：' + it[0]);
  }
}

const hand = ctx.collocHtml('hand');
assert(hand.includes('common') === false && hand.includes('at hand') && hand.includes('by hand'), 'hand 应渲染两条搭配');
assert((hand.match(/colloc-item/g) || []).length === 2, 'hand 应只有两条 DOM');
assert(ctx.collocHtml('apple') === '', '无搭配词必须返回空字符串，不产生任何 DOM');
assert(ctx.collocHtml('') === '', '空词必须返回空字符串');
assert(ctx.collocHtml('FOCUS').includes('focus on'), '查询应大小写不敏感');

// 页面接线：释义后插入搭配，再接例句；无搭配时字符串为空不占位
assert(/\$\("#c-mean"\)\.innerHTML = meanTxt \+\s*collocHtml\(w\.word\) \+\s*\(ex \?/.test(html), 'c-mean 未按“释义 → 搭配 → 例句”接线');
assert(html.includes('.colloc-box{width:100%;'), '缺少搭配区块样式');
assert(html.includes('html.dark{'), '缺少深色模式主题');

console.log('通过：61 词 / 83 条搭配、最大 2 条、无搭配零 DOM、大小写与页面接线');
