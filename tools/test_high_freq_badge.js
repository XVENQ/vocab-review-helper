const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..', '..');
const htmlPath = path.join(root, 'outputs', '单词复习', '背词助手.html');
const html = fs.readFileSync(htmlPath, 'utf8');
const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, 'high_freq_words.json'), 'utf8'));
const assert = (c, m) => { if (!c) throw new Error('断言失败：' + m); };

// 1. 数据：HIGH_FREQ 与清单一致（真题≥5次），覆盖「真题高频」批次但不误纳低频词
const arrM = html.match(/const HIGH_FREQ = (\[.*?\]);/s);
assert(arrM, '页面缺少 HIGH_FREQ 常量');
const list = JSON.parse(arrM[1]);
assert(list.length === manifest.count && manifest.threshold === 5, 'HIGH_FREQ 与 high_freq_words.json 不一致');
assert(list.length === 359, '高频词数量应为 359，实际=' + list.length);
assert(new Set(list).size === list.length, 'HIGH_FREQ 有重复');
assert(list.every(w => w === w.toLowerCase()), 'HIGH_FREQ 应全部小写');
assert(['stand', 'able', 'company', 'available', 'apartment', 'ancient'].every(w => list.includes(w)), '高频词应包含真题≥5次代表词');
assert(!['bstar', 'spite', 'abandon', 'acquaintance', 'gloom'].some(w => list.includes(w)), '低频词不应进入高频集合');
assert(html.includes('const HIGH_FREQ_SET = new Set(HIGH_FREQ);'), '应建立 HIGH_FREQ_SET 去重查询表');

// 2. 运行时函数实测：isHighFreq 大小写 / 对象 / 空值；freqBadgeHtml 统一输出
const fnStart = html.indexOf('function isHighFreq(');
const fnEnd = html.indexOf('// 派生词回退', fnStart);
assert(fnStart > 0 && fnEnd > fnStart, '缺少 isHighFreq/freqBadgeHtml 定义');
const helpers = html.slice(fnStart, fnEnd);
const api = new Function('const HIGH_FREQ = ' + arrM[1] + ';\nconst HIGH_FREQ_SET = new Set(HIGH_FREQ);\n' + helpers +
  '\nreturn { isHighFreq, freqBadgeHtml };')();
assert(api.isHighFreq('stand') === true && api.isHighFreq('STAND') === true, 'isHighFreq 应忽略大小写');
assert(api.isHighFreq({ word: 'company' }) === true, 'isHighFreq 应支持词对象');
assert(api.isHighFreq('spite') === false && api.isHighFreq('') === false && api.isHighFreq(null) === false, '非高频/空值应为 false');
const badge = api.freqBadgeHtml('stand');
assert(badge.includes('class="freq-badge"') && badge.includes('高频') && badge.includes('<svg'), '高频徽标应含统一类名、文字与星标图标');
assert(badge.includes('title="真题高频词'), '徽标应有说明性 title');
assert(badge.includes('aria-hidden="true"'), '装饰图标应 aria-hidden');
assert(api.freqBadgeHtml('stand', 'mini').includes('class="freq-badge mini"'), '应支持 mini 变体');
assert(api.freqBadgeHtml('spite') === '', '普通词不应产出任何徽标 HTML');
// 全页面只允许 freqBadgeHtml 一处生成 class="freq-badge（其余位置调用同一函数，保证视觉一致）
assert((html.match(/class="freq-badge/g) || []).length === 1, 'freq-badge 模板应只在 freqBadgeHtml 中定义一次');

// 3. 复习卡片：顶部独立占位，不遮挡单词；句子卡提问面隐藏、答案面显示
const cardA = html.indexOf('id="c-hf"'), cardW = html.indexOf('id="c-word"');
assert(cardA > 0 && cardW > 0 && cardA < cardW, '高频徽标元素应位于卡片内、单词之前');
assert(html.includes('.hifreq{position:absolute;top:15px;left:50%;transform:translateX(-50%)'), '卡片徽标应绝对定位于顶部居中，不挤压内容');
assert(html.includes('pointer-events:none'), '徽标不应拦截点击/评分');
assert(html.includes('hfEl.innerHTML = freqBadgeHtml(w);'), '每张卡出卡应写入高频徽标');
assert(html.includes('hfEl.style.display = (isHighFreq(w) && !isSent) ? "" : "none";'), '句子卡提问面应隐藏高频徽标，其他卡显示');
assert(html.includes('if (isHighFreq(cur)) { const hfEl = $("#c-hf"); if (hfEl) hfEl.style.display = ""; }'), '句子卡揭晓答案后应补显高频徽标');
assert(/function wordFormInSent\(sent, word\) \{[^\n]*\n\s*const w = String\(word\)\.toLowerCase\(\);/.test(html), 'wordFormInSent 的 w 声明必须在有效代码行（防止被行注释吞掉导致句子卡异常）');

// 4. 刚过提示 / 战报掌握词：同样带 mini 高频标识
assert(html.includes('pv.innerHTML = lastDoneWord'), '刚过提示应改用 innerHTML 以承载徽标');
assert(html.includes('(isHighFreq(lastDoneWord) ? " " + freqBadgeHtml(lastDoneWord, "mini") : "")'), '刚过的高频词应带标识');
assert(!html.includes('pv.textContent = lastDoneWord ? "刚过 · " + lastDoneWord : ""'), '旧纯文本刚过提示应替换');
assert(html.includes('session.masteredNow.slice(0, 5).map(x => esc(x.word) + (isHighFreq(x) ? " " + freqBadgeHtml(x, "mini") : ""))'), '战报掌握词的高频词应带标识');
assert(html.includes('names = session.masteredNow.slice(0, 5).map(x => esc(x.word)'), '战报词名应转义');

// 5. 词表 / 词库：同一徽标，高频优先于旧重点徽标，T1/T2 保留
assert(html.includes('const tierBadge = w => isHighFreq(w) ? freqBadgeHtml(w, "mini")'), '词表徽标应复用统一高频组件');
assert(html.includes("t1.has(w.word.toLowerCase()) ? '<span class=\"vbadge t1\">真题重点</span>'"), '非高频 T1 仍保留真题重点徽标');
assert(html.includes("t2.has(w.word.toLowerCase()) ? '<span class=\"vbadge exam\">真题次重点</span>'"), 'T2 仍保留真题次重点徽标');
assert(html.includes("'<div class=\"vrow-top\"><span class=\"vw\">' + esc(w.word) + '</span>' + tierBadge(w) +"), '词表高频徽标应紧跟单词');
assert(html.includes('(isHighFreq(w) ? " " + freqBadgeHtml(w, "mini") : "") + \'</span>\' + p2 + m2'), '词库单词行应带统一高频徽标');

// 6. 样式：浅色/深色、mini 尺寸、星标 SVG 继承文字色
assert(html.includes('.freq-badge{display:inline-flex;align-items:center;gap:4px'), '缺少 .freq-badge 基础样式');
assert(html.includes('.freq-badge svg{display:block;width:11px;height:11px;fill:currentColor;flex:none}'), '徽标图标应继承文字色');
assert(html.includes('.freq-badge.mini{padding:2px 7px 2px 5px;gap:2px;font-size:10.5px'), '缺少 mini 变体样式');
assert(html.includes('html.dark .freq-badge{color:#cdbcff;background:rgba(139,108,246,.2)'), '缺少深色模式适配');
assert(html.includes("FREQ_STAR_SVG + '高频</span>'"), '徽标文案应固定为“高频”');

console.log('通过：高频词集合 359、统一徽标组件、复习卡片/句子卡/刚过/战报/词表/词库位置一致、深浅色样式');
