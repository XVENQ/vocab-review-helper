const fs = require('fs');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, '..', '..', 'outputs', '单词复习', '背词助手.html'), 'utf8');
const assert = (c, m) => { if (!c) throw new Error('断言失败：' + m); };

// 1. 复习态进入/退出：nextCard 按 !preview 切换 body.is-review；完成页与重考等待屏都要清理
assert(html.includes('document.body.classList.toggle("is-review", !preview);'), 'nextCard 应按非预习态切换 body.is-review');
assert((html.match(/document\.body\.classList\.remove\("is-review"\);/g) || []).length >= 2, 'finishReview 与 retestWait 都应清掉 is-review');
assert(html.includes('document.body.classList.toggle("is-preview", preview);'), '预习态 is-preview 切换保持不变');

// 2. 复习卡占满屏幕的高度链：app 定高 100dvh → 面板/舞台弹性 → 卡片 flex:1 撑满剩余高度
const start = html.indexOf('/* —— 复习卡：占满屏幕');
const css = html.slice(start, html.indexOf('</style>', start));
assert(start > 0 && css.length > 1200, '找不到复习卡占满屏幕样式块');
assert(css.includes('body.is-review .app{height:100vh;height:100dvh;height:var(--rvh,100dvh);display:flex;flex-direction:column;box-sizing:border-box;padding:10px 12px 20px}'),
  '复习态应让 .app 以 100dvh 的弹性列布局占满视口，并接受 --rvh 实测高度兜底，避免整页滚动');
assert(css.includes('body.is-review .panel.on#p-review{flex:1;display:flex;flex-direction:column;min-height:0}'), '复习面板应弹性填满');
assert(css.includes('body.is-review .stage{flex:1;display:flex;flex-direction:column;min-height:0;margin-top:0}'), '舞台应弹性填满');
assert(css.includes('body.is-review .flashcard{flex:1 1 auto;width:100%;min-height:0;padding:20px 18px 22px;border-radius:24px;justify-content:safe center;overflow-y:auto;overflow-x:hidden;overscroll-behavior:contain;scrollbar-width:none}'),
  '卡片应撑满舞台剩余高度、留白放宽，并在极窄小屏时安全居中（内容超出只卡内滚动，不外溢）');
assert(css.includes('body.is-review .flashcard::-webkit-scrollbar{display:none}'), '卡内滚动条应隐藏');
assert(css.includes('body.is-review .flashcard.dense .card-media.on{height:clamp(100px,20dvh,180px)}'),
  '矮屏+重词卡应再降一档图区基准，减少卡内滚动出现');
assert(css.includes('body.is-review .footer{display:none}'), '复习态应隐藏页脚说明');
assert(css.includes('body.is-review .stage .rating{width:100%}'), '桌面端评分栏应撑满卡片等宽');
assert(css.includes('body.is-review .prevword{flex:none;width:100%;max-width:640px;margin:5px auto 0;font-size:12px;line-height:16px;min-height:16px}'),
  '「刚过」提示应保持整行宽度且不再压缩');

// 3. 图区自适应：可收缩（flex-shrink），超高/超宽图都受图区约束，绝不顶出卡片
assert(html.includes('<div class="card-media" id="c-media"><img id="c-img" class="card-img" alt="" style="display:none"></div>'),
  '词图应包在一层自适应图区 .card-media 中');
assert(html.includes('.card-media{display:none}') && html.includes('.card-media.on{display:contents}'),
  '基础样式：图区默认隐藏，.on 时 display:contents（无预览/复习态时按流内排）');
assert(css.includes('body.is-review .flashcard .card-media.on{display:block;position:relative;flex:0 1 auto;width:100%;height:clamp(132px,34dvh,320px);min-height:0;margin:0 0 8px}'),
  '复习态图区应占屏高比例且允许 flex 压缩（min-height:0）');
assert(css.includes('body.is-review .flashcard .card-media .card-img{position:absolute;top:0;right:0;bottom:0;left:0;margin:auto;width:auto;height:auto;'), '图区图片应绝对居中且保持原比例');
assert(css.includes('max-width:100%;max-height:100%;object-fit:contain;object-position:center;border-radius:14px}'),
  '图片最大宽高同时受图区约束、contain 完整展示，超高/超宽图都不会溢出');
assert(html.includes('function setCardImg(on) {'), '应有统一的词图显隐 helper');
assert(html.includes('if (img) img.style.display = on ? "block" : "none";') && html.includes('if (box) box.classList.toggle("on", !!on);'),
  'setCardImg 应同时切换图片与图区');
assert(!/wimg\.style\.display/.test(html), '不应再有绕过图区直接改图片 display 的旧代码');
assert((html.match(/setCardImg\((true|false)\)/g) || []).length >= 5, '加载成功/失败、翻面、换卡等路径都应走 setCardImg');

// 4. 字体与间距回到舒适档（不再像上一版那样全面压小）
assert(css.includes('body.is-review .flashcard .w{flex:none;font-size:clamp(40px,11vw,56px);line-height:1.1}'), '单词字号应回到 40–56px');
assert(css.includes('body.is-review .flashcard .phon{font-size:16px}') && css.includes('body.is-review .flashcard .spk{font-size:20px;padding:6px 10px;border-radius:11px;min-width:42px;min-height:40px}'),
  '音标与发音按钮应回到舒适尺寸');
assert(css.includes('body.is-review .flashcard .m{flex:none;font-size:17px;margin-top:12px;line-height:1.68;max-width:560px}'), '释义字号与行距应更宽松');
assert(css.includes('body.is-review .flashcard .m > div{margin-top:9px !important;font-size:14px !important;line-height:1.55 !important;text-align:left}'),
  '例句/又义块间距与字号应放宽并左对齐');
assert(css.includes('body.is-review .flashcard .colloc-box{margin-top:10px !important;padding:8px 11px 9px !important;border-radius:11px}'), '搭配框应恢复舒适内边距');
assert(css.includes('body.is-review .flashcard .colloc-en{font-size:13.5px}') && css.includes('body.is-review .flashcard .colloc-zh{font-size:12.5px}'), '搭配中英字号应恢复');
assert(css.includes('body.is-review .flashcard .tap{flex:none;font-size:13px;margin-top:14px}'), '翻面提示间距应恢复');
assert(css.includes('body.is-review .flashcard .card-sent{flex:none;font-size:16px;line-height:1.7;padding:2px 4px;margin-bottom:12px}'), '句子卡题干应恢复');
assert(css.includes('body.is-review .flashcard .hifreq{position:static;transform:none;left:auto;top:auto;flex:none;margin:0 0 8px}'), '高频徽标保持文档流内不遮挡');
assert(css.includes('body.is-review .flashcard .hifreq .freq-badge{padding:3px 9px 3px 7px;font-size:11.5px;letter-spacing:.04em;gap:4px}'), '高频徽标应恢复可见尺寸');

// 5. 重词卡（多义/多搭配/长例句）自动收一档，避免把图区挤没
assert(html.includes('$("#card").classList.toggle("dense", blocks >= 2);'), '应按释义块数量为重词卡打 dense 类');
assert(css.includes('body.is-review .flashcard.dense .m{font-size:15px;margin-top:8px;line-height:1.55}'), '重词卡字阶应略收一档');
assert(css.includes('body.is-review .flashcard.dense .card-media.on{height:clamp(112px,24dvh,220px);margin-bottom:6px}'), '重词卡图区基准高度应收低（但弹性收缩仍生效）');

// 6. 固定底栏留白 + 矮屏降档
const mq480 = css.slice(css.indexOf('@media (max-width:480px){'));
assert(mq480.includes('body.is-review .app{padding:10px 12px calc(var(--rbh, 84px) + 8px)}'),
  '手机端底部留白应跟随 JS 实测的固定底栏高度（--rbh），不再依赖 env() 在 calc 里的兼容性');
assert(html.includes('function syncReviewViewport()'), '应有实测底栏与可视高度的 syncReviewViewport');
assert(html.includes('["rating", "show-answer"].forEach'), 'syncReviewViewport 应同时量评分栏与显示答案按钮');
assert(html.includes('root.style.setProperty("--rbh", Math.ceil(bh) + "px")'), '应按底栏实测高度写 --rbh');
assert(html.includes('root.style.setProperty("--rvh", Math.ceil(hpx) + "px")'), '应按可视高度写 --rvh');
assert((html.match(/syncReviewViewport\(\);/g) || []).length >= 2, 'nextCard 与 reveal 都应刷新底栏高度');
assert(html.includes('window.addEventListener("resize", syncReviewViewport)'), 'resize 时应重新量底栏高度');
assert(!/env\(safe-area-inset-bottom\)/.test(html), 'env() 均应带 0px 兜底，避免整条 padding 失效');
assert(html.includes('.rating{position:fixed') && html.includes('#show-answer{position:fixed'), '评分栏与显示答案仍固定在屏幕底部');
assert(css.includes('@media (max-height:700px){') && css.includes('body.is-review .flashcard .card-media.on{height:clamp(120px,30dvh,250px)}'),
  '矮屏应有图区降档');
assert(css.includes('body.is-review .flashcard.dense .card-media.on{height:clamp(100px,20dvh,180px)}'), '矮屏+重词卡应再降一档图区基准');

// 7. 预习态有自己的占满屏幕块（与复习块彼此独立、互不污染）
assert(html.includes('/* —— 预习卡：占满屏幕的沉浸布局'), '预习卡占满屏幕样式块应存在');
const pvStart = html.indexOf('/* —— 预习卡：占满屏幕的沉浸布局');
const pvBlock = html.slice(pvStart, start);
assert(pvStart > 0 && pvBlock.length > 800, '预习样式块应位于复习块之前且完整');
assert(pvBlock.includes('body.is-preview .flashcard.preview{flex:1 1 auto;width:100%;min-height:0;'), '预习卡应独立撑满剩余高度');
assert(pvBlock.includes('body.is-preview .flashcard.preview .card-media.on{display:block;position:relative;flex:1 1 auto;'), '预习图区应独立弹性伸缩');
assert(!pvBlock.includes('body.is-review'), '预习块不应包含 is-review 规则（避免串样式）');

// 8. 原有交互不变：翻面/评分/预习按钮逻辑仍在
assert(html.includes('$("#card").classList.toggle("revealed", preview);'), '预习卡翻面逻辑不变');
assert(html.includes('$("#card").classList.add("revealed");'), '复习卡点击翻面逻辑不变');
assert(html.includes('$("#c-mean").style.display = "";'), '翻面显示释义逻辑不变');
assert(html.includes('$("#rating").style.display = "grid";'), '翻面显示评分栏逻辑不变');
assert(html.includes('$("#c-study").style.display = preview ? "" : "none";'), '预习按钮显隐逻辑不变');
assert(html.includes('$("#card").classList.toggle("preview", preview);'), '预习态预览类切换不变');

console.log('通过：复习卡占满屏幕布局（100dvh 弹性高度链、图区自适应收缩、超高/超宽图 contain 不溢出、舒适字阶、重词卡降档、底栏留白、预习态不受影响、交互不变）');
