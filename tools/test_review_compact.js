const fs = require('fs');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, '..', '..', 'outputs', '单词复习', '背词助手.html'), 'utf8');
const assert = (c, m) => { if (!c) throw new Error('断言失败：' + m); };

// 1. 复习态进入/退出：nextCard 按 !preview 切换 body.is-review；完成页与重考等待屏都要清理
assert(html.includes('document.body.classList.toggle("is-review", !preview);'), 'nextCard 应按非预习态切换 body.is-review');
assert((html.match(/document\.body\.classList\.remove\("is-review"\);/g) || []).length >= 2, 'finishReview 与 retestWait 都应清掉 is-review');
assert(html.includes('document.body.classList.toggle("is-preview", preview);'), '预习态 is-preview 切换保持不变');

// 2. 一屏布局核心：正反面统一收紧
const start = html.indexOf('/* —— 复习卡一屏模式');
const css = html.slice(start, html.indexOf('</style>', start));
assert(css.length > 800, '找不到复习一屏样式块');
assert(css.includes('body.is-review .app{padding-bottom:8px}'), '复习态应减小默认底部留白');
assert(css.includes('body.is-review nav{margin-bottom:6px}'), '复习态应收紧导航与进度条之间的间距');
assert(css.includes('body.is-review .rev-top{margin:0 0 6px}'), '复习态进度条应贴紧导航');
assert(css.includes('body.is-review .stage .hint{margin-bottom:4px;font-size:12.5px}'), '复习态顶部提示应缩小并收紧');
assert(css.includes('body.is-review .flashcard{padding:8px 16px 8px;min-height:clamp(240px,44dvh,360px);border-radius:22px}'), '复习卡应取消 380 固定最小高度、内边距收紧且正反面同高自适应');
assert(css.includes('body.is-review .flashcard .w{font-size:clamp(32px,9vw,40px);line-height:1.05}'), '复习卡词头字号应收紧');
assert(css.includes('body.is-review .flashcard .phonline{margin-top:2px;gap:5px}'), '音标行间距应收紧');
assert(css.includes('body.is-review .flashcard .phon{font-size:14px}'), '音标字号应收紧');
assert(css.includes('body.is-review .flashcard .spk{font-size:18px;padding:3px 8px;border-radius:9px;min-width:34px;min-height:28px}'), '发音按钮应收紧');
assert(css.includes('body.is-review .flashcard .hardtag{font-size:11.5px;margin-top:1px}'), '顽固词标签应收紧');
assert(css.includes('body.is-review .flashcard .tap{font-size:12px;margin-top:10px}'), '翻面提示应收紧');
assert(css.includes('body.is-review .flashcard .card-sent{font-size:15px;line-height:1.65;padding:2px 4px;margin-bottom:8px}'), '句子卡题干应收紧');
assert(css.includes('body.is-review .flashcard .card-sent .sent-zh{font-size:12px;margin-top:3px}'), '句子卡译文应收紧');
assert(css.includes('body.is-review .flashcard .m{font-size:14.5px;margin-top:4px;line-height:1.45}'), '释义区字阶与间距应压缩');
assert(css.includes('body.is-review .flashcard .m > div{margin-top:3px !important;font-size:12.5px !important;line-height:1.4 !important;text-align:left}'), '释义内例句/又义/备注块应统一收紧并左对齐');
assert(css.includes('body.is-review .flashcard .m > div[style] > div{margin-top:1px !important;font-size:11px !important;line-height:1.38 !important}'), '例句中文译文应同步缩小');
assert(css.includes('body.is-review .flashcard .colloc-box{margin-top:3px !important;padding:4px 8px 5px !important;border-radius:9px}'), '固定搭配框应压缩');
assert(css.includes('body.is-review .flashcard .colloc-en{font-size:12px}') && css.includes('body.is-review .flashcard .colloc-zh{font-size:11px}'), '搭配中英字号应压缩');
assert(css.includes('body.is-review .prevword{margin-top:3px;font-size:11.5px;line-height:15px;min-height:15px}'), '刚过提示应压缩');

// 3. 词图仍完整展示：仅按 dvh 限高，保持 contain 不裁切
assert(css.includes('body.is-review .flashcard .card-img{max-width:min(100%,320px);max-height:clamp(88px,18dvh,160px);margin:0 auto 5px;border-radius:12px}'), '复习卡词图应按 dvh 限高');
assert(html.includes('object-fit:contain'), '词图仍保持完整展示（object-fit:contain）');
assert(css.includes('@media (max-height:700px){') && css.includes('body.is-review .flashcard .card-img{max-height:clamp(76px,15dvh,120px)}'), '矮屏应有更紧一档的图高与间距');

// 4. 高频徽标回到文档流（正反面都不压住收紧后的图片/单词）
assert(css.includes('body.is-review .flashcard .hifreq{position:static;transform:none;left:auto;top:auto;margin:0 0 2px}'), '复习态高频徽标应回到文档流');
assert(css.includes('body.is-review .flashcard .hifreq .freq-badge{padding:2px 7px 2px 5px;font-size:10.5px'), '复习态高频徽标应缩小');

// 5. 固定评分栏留白：手机端 app 底部留白等于评分栏高度，内容刚好收在栏上方时零滚动；超长时也能滚到栏上方
const mq480Start = css.indexOf('@media (max-width:480px){');
assert(mq480Start > 0, '复习紧凑块内应有 ≤480px 媒体查询');
const mq480 = css.slice(mq480Start, css.indexOf('@media (max-height:700px){', mq480Start));
assert(mq480.includes('body.is-review .app{padding-bottom:calc(74px + env(safe-area-inset-bottom))}'), '手机端复习态底部留白应等于固定评分栏高度');
assert(html.includes('.rating{position:fixed'), '评分栏仍固定屏幕底部，翻面可见');
assert(html.includes('#show-answer{position:fixed'), '未翻面时「显示答案」仍固定屏幕底部');

// 6. 页脚技术说明在复习时收起，离开复习（完成/等待/预习）恢复
assert(css.includes('body.is-review .footer{display:none}'), '复习态应隐藏页脚说明');

// 7. 原有交互不变：翻面/评分/预习按钮逻辑仍在
assert(html.includes('$("#card").classList.toggle("revealed", preview);'), '预习卡翻面逻辑不变');
assert(html.includes('$("#card").classList.add("revealed");'), '复习卡点击翻面逻辑不变');
assert(html.includes('$("#c-mean").style.display = "";'), '翻面显示释义逻辑不变');
assert(html.includes('$("#rating").style.display = "grid";'), '翻面显示评分栏逻辑不变');
assert(html.includes('$("#c-study").style.display = preview ? "" : "none";'), '预习按钮显隐逻辑不变');
assert(html.includes('$("#card").classList.toggle("preview", preview);'), '预习态预览类切换不变');

console.log('通过：复习卡一屏模式（is-review 同步与清理、正反面字阶/图高/搭配/例句/提示压缩、徽标流内化、页脚收起、固定评分栏留白、交互不变）');
