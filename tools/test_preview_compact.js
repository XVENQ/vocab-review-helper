const fs = require('fs');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, '..', '..', 'outputs', '单词复习', '背词助手.html'), 'utf8');
const assert = (c, m) => { if (!c) throw new Error('断言失败：' + m); };

// 1. 预习态进入/退出：卡片 .preview + body.is-preview 在 nextCard 同步切换，结束/等待/完成时清理
assert(html.includes('$("#card").classList.toggle("preview", preview);'), 'nextCard 应切换卡片 preview 类');
assert(html.includes('document.body.classList.toggle("is-preview", preview);'), 'nextCard 应同步 body.is-preview');
assert((html.match(/document\.body\.classList\.remove\("is-preview"\);/g) || []).length >= 2, 'finishReview 与 retestWait 都应清掉 is-preview');
assert((html.match(/\$\("#card"\)\.classList\.remove\("preview"\);/g) || []).length >= 2, 'finishReview 与 retestWait 都应清掉 preview 类');

// 2. 一屏布局核心：卡片收紧（内边距/无最小高度）、图随视口限高不裁切、字阶与按钮收紧
const css = html.slice(html.indexOf('/* —— 预习卡一屏模式'), html.indexOf('</style>', html.indexOf('/* —— 预习卡一屏模式')));
assert(css.length > 500, '找不到预习一屏样式块');
assert(css.includes('body.is-preview .app{padding-bottom:14px}'), '预习态应减小底部留白（固定评分栏此时不显示）');
assert(css.includes('body.is-preview .flashcard.preview{padding:10px 16px 8px;min-height:0;border-radius:22px}'), '预习卡应收紧内边距并取消 380 最小高度');
assert(css.includes('max-height:clamp(112px,23dvh,185px);margin:0 auto 8px;border-radius:12px}'), '预习卡词图应按 dvh 限高且保持 contain（不裁切）');
assert(css.includes('object-fit:contain') || html.includes('object-fit:contain'), '词图仍保持完整展示');
assert(css.includes('body.is-preview .flashcard.preview .w{font-size:clamp(30px,8.4vw,38px);line-height:1.1}'), '预习词头字号应缩小');
assert(css.includes('body.is-preview .flashcard.preview .spk{'), '发音按钮应缩小');
assert(css.includes('body.is-preview .flashcard.preview .m{font-size:14.5px;margin-top:7px;line-height:1.5}'), '释义区字阶与间距应压缩');
assert(css.includes('body.is-preview .flashcard.preview .m > div{margin-top:4px !important;font-size:12.5px !important;line-height:1.45 !important}'), '释义内例句/又义/备注块应统一收紧');
assert(css.includes('.colloc-box{margin-top:4px !important;padding:5px 8px 6px !important'), '固定搭配框应压缩');
assert(css.includes('.hintbox{margin-top:5px;padding:3px 7px 4px;font-size:11px;line-height:1.45}'), '英释/助记提示框应压缩');
assert(css.includes('.studybar{margin-top:6px;gap:2px}'), '记住了按钮区应压缩');
assert(css.includes('@media (max-height:700px){'), '应有矮屏进一步压缩档位');

// 3. 高频徽标在预习态改为流内小徽标（不再绝对定位压住收紧后的图片/单词）
assert(css.includes('body.is-preview .flashcard.preview .hifreq{position:static;transform:none;left:auto;top:auto;margin:0 0 1px}'), '预习态高频徽标应回到文档流，避免遮挡');
assert(css.includes('body.is-preview .flashcard.preview .hifreq .freq-badge{padding:2px 7px 2px 5px;font-size:10.5px'), '预习态高频徽标应缩小');

// 4. 预习时页脚（技术同步说明）收起，避免把卡片顶出首屏；离开预览即恢复
assert(css.includes('body.is-preview .footer{display:none}'), '预习态应隐藏页脚说明');
// 手机导航紧凑应确实处在 ≤480px 媒体查询块内
const mq480 = html.slice(html.indexOf('@media (max-width:480px){'), html.indexOf('@media (hover:none)'));
assert(mq480.includes('nav{gap:2px;margin:8px 0 8px}') && mq480.includes('nav{flex-wrap:nowrap} nav button{padding:8px 5px;font-size:13px;white-space:nowrap;flex:1 1 auto;text-align:center}'), '导航紧凑规则必须在 ≤480px 媒体查询内');

// 5. 手机导航紧凑为一行（避免换行多占高度），仅在 ≤480px 生效
assert(html.includes('nav{gap:2px;margin:8px 0 8px}') && html.includes('nav{flex-wrap:nowrap} nav button{padding:8px 5px;font-size:13px;white-space:nowrap;flex:1 1 auto;text-align:center}'), '≤480px 导航应单行紧凑');

// 6. 不影响原有预习交互：记住了按钮、空格、点击翻面逻辑仍在
assert(html.includes('$("#c-study-ok").onclick = e => { e.stopPropagation(); studyDone(); };'), '记住了按钮仍应调用 studyDone');
assert(html.includes('$("#c-study").style.display = preview ? "" : "none";'), '预习按钮显隐逻辑不变');
assert(html.includes('$("#card").classList.toggle("revealed", preview);'), '预习卡翻面态逻辑不变');

console.log('通过：预习一屏模式（.preview/.is-preview 同步与清理、图高/字阶/搭配/助记/按钮压缩、徽标流内化、页脚收起、手机导航单行）');
