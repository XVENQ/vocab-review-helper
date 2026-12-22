const fs = require('fs');
const path = require('path');

const htmlPath = path.join(__dirname, '..', '..', 'outputs', '单词复习', '背词助手.html');
const html = fs.readFileSync(htmlPath, 'utf8');
const assert = (cond, msg) => { if (!cond) throw new Error('断言失败：' + msg); };

// 只取当前卡的 .card-img 规则，避免误匹配故事图 .sfig-img
const m = html.match(/(^|\n)\s*\.card-img\{([^}]*)\}/);
assert(m, '找不到 .card-img 样式规则');
const rule = m[2].replace(/\s+/g, ' ');
assert(/width:\s*auto/.test(rule), '图片宽度不应固定，应随原始比例缩放');
assert(/height:\s*auto/.test(rule), '图片高度不应固定为 150px');
assert(/object-fit:\s*contain/.test(rule), '图片应 contain 完整展示，不能 cover 裁切');
assert(/max-width:\s*min\(100%,\s*440px\)/.test(rule), '缺少最大宽度约束');
assert(/max-height:\s*min\(46vh,\s*360px\)/.test(rule), '缺少最大高度约束');
assert(!/height:\s*150px/.test(rule), '仍残留 150px 固定高度裁切');
assert(!/object-fit:\s*cover/.test(rule), '.card-img 仍为 cover 裁切');

// 无图时隐藏、加载失败隐藏、有图显示的原交互保留
assert(html.includes('wimg.onerror = function ()'), '缺少图片加载失败兜底');
assert(html.includes('wimg.onload = showIfVisible'), '缺少图片加载成功后按翻面状态显示');
assert(html.includes('else { wimg.onerror = null; setCardImg(false); wimg.removeAttribute("src"); }'), '缺图失败隐藏逻辑丢失');
assert(html.includes('function setCardImg(on) {') && html.includes('<div class="card-media" id="c-media">'), '词图应经 setCardImg 同步自适应图区');

console.log('通过：卡片图片按原比例完整展示（contain / auto / 最大宽高约束），无固定裁切');
