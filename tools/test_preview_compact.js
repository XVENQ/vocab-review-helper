const fs = require('fs');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, '..', '..', 'outputs', '单词复习', '背词助手.html'), 'utf8');
const assert = (c, m) => { if (!c) throw new Error('断言失败：' + m); };

// 1. 预习态进入/退出：卡片 .preview + body.is-preview 在 nextCard 同步切换，结束/等待/完成时清理
assert(html.includes('$("#card").classList.toggle("preview", preview);'), 'nextCard 应切换卡片 preview 类');
assert(html.includes('document.body.classList.toggle("is-preview", preview);'), 'nextCard 应同步 body.is-preview');
assert((html.match(/document\.body\.classList\.remove\("is-preview"\);/g) || []).length >= 2, 'finishReview 与 retestWait 都应清掉 is-preview');
assert((html.match(/\$\("#card"\)\.classList\.remove\("preview"\);/g) || []).length >= 2, 'finishReview 与 retestWait 都应清掉 preview 类');

// 2. 预习卡「占满全屏但不溢出」：视口高度弹性列布局 + 卡片撑满 + 图区可伸可缩 + contain 居中
const css = html.slice(html.indexOf('/* —— 预习卡：占满屏幕的沉浸布局'), html.indexOf('/* —— 复习卡：占满屏幕的沉浸布局'));
assert(css.length > 800, '找不到预习占满屏幕样式块');
assert(css.includes('body.is-preview .app{height:100vh;height:100dvh;height:var(--rvh,100dvh);display:flex;flex-direction:column;box-sizing:border-box;padding:10px 12px 14px;'),
  '预习态应让 .app 以视口高度的弹性列布局占满全屏（含 --rvh 实测兜底）');
assert(css.includes('body.is-preview .panel.on#p-review{flex:1;display:flex;flex-direction:column;min-height:0}'), '预习面板应拉伸占满剩余高度');
assert(css.includes('body.is-preview .stage{flex:1;display:flex;flex-direction:column;min-height:0;margin-top:0}'), '舞台应拉伸为弹性列');
assert(css.includes('body.is-preview .flashcard.preview{flex:1 1 auto;width:100%;min-height:0;padding:14px 18px 16px;border-radius:24px;justify-content:safe center;'),
  '预习卡应撑满剩余高度（取消 380 最小高度），内容居中且安全');
assert(css.includes('overflow-y:auto;overflow-x:hidden;overscroll-behavior:contain;scrollbar-width:none}'), '预习卡极端情况只允许卡内纵向滚动兜底，不许横向溢出');
assert(css.includes('body.is-preview .flashcard.preview .card-media.on{display:block;position:relative;flex:1 1 auto;width:100%;height:clamp(128px,30dvh,280px);min-height:clamp(88px,16dvh,140px);margin:0 0 10px}'),
  '预习图区应是可伸可缩的弹性块（有空间长大、内容多被压缩但有保底最小高度，图不会缩没）');
assert(css.includes('body.is-preview .flashcard.preview .card-media .card-img{position:absolute;top:0;right:0;bottom:0;left:0;margin:auto;width:auto;height:auto;'), '预习词图应绝对定位在弹性图区内居中');
assert(css.includes('max-width:100%;max-height:100%;object-fit:contain;object-position:center;border-radius:14px}'), '任何比例（含超长竖图）都应 contain 完整收进框内，不裁切也不冲出卡片');
assert(css.includes('body.is-preview .flashcard.preview .w{flex:none;font-size:clamp(34px,10vw,48px);line-height:1.1}'), '预习词头应使用舒展字阶（填满屏幕后不再压到 30px）');
assert(css.includes('body.is-preview .flashcard.preview .m{flex:none;font-size:16px;margin-top:9px;line-height:1.55;max-width:560px}'), '释义区字阶与间距应舒展');
assert(css.includes('body.is-preview .flashcard.preview .m > div{margin-top:6px !important;font-size:14px !important;line-height:1.5 !important;text-align:left}'), '例句/备注块应同步舒展');
assert(css.includes('.colloc-box{margin-top:7px !important;padding:6px 10px 7px !important;border-radius:11px}'), '搭配框间距应舒展');
assert(css.includes('.hintbox{flex:none;margin-top:8px;padding:5px 9px 6px;font-size:12px;line-height:1.5}'), '提示框应舒展且不被压缩');
assert(css.includes('.studybar{flex:none;margin-top:10px;gap:4px}'), '「记住了」按钮区应舒展且不被压缩');
assert(css.includes('body.is-preview .flashcard.preview.dense .card-media.on{height:clamp(112px,22dvh,220px);min-height:clamp(72px,12dvh,112px);margin-bottom:8px}'), '重词卡（dense）应把图区上限收一档，把空间让给内容');
assert(css.includes('@media (max-height:700px){'), '应有矮屏进一步收缩档位');
assert(css.includes('body.is-preview .flashcard.preview .card-media.on{height:clamp(104px,24dvh,180px);min-height:clamp(72px,14dvh,110px);margin-bottom:8px}'), '矮屏图区上限应下调');
assert(css.includes('body.is-preview .flashcard.preview .m{font-size:14.5px;margin-top:6px;line-height:1.45}'), '矮屏释义字阶应再收一档');
assert(css.includes('body.is-preview .prevword{flex:none;width:100%;max-width:640px;margin:5px auto 0;font-size:12px;line-height:16px;min-height:16px}'), '「刚过」行应固定占位不被压缩');
assert(!/env\(safe-area-inset-[a-z]+\s*\)/.test(html), 'env() 均应带 0px 兜底，避免整条 padding 失效');
assert(html.includes('syncReviewViewport();'), 'nextCard/reveal 仍应调用 syncReviewViewport 同步 --rvh/--rbh');
assert(html.includes('root.style.setProperty("--rvh", Math.ceil(hpx) + "px")'), '--rvh 应按实测可视高度写入');

// 3. 高频徽标在预习态为流内小徽标（不再绝对定位压住图片/单词）
assert(css.includes('body.is-preview .flashcard.preview .hifreq{position:static;transform:none;left:auto;top:auto;flex:none;margin:0 0 4px}'), '预习态高频徽标应回到文档流，避免遮挡');
assert(css.includes('body.is-preview .flashcard.preview .hifreq .freq-badge{padding:3px 9px 3px 7px;font-size:11px'), '预习态高频徽标应有适中尺寸');

// 4. 预习时页脚（技术同步说明）收起，避免把卡片顶出首屏；离开预览即恢复
assert(css.includes('body.is-preview .footer{display:none}'), '预习态应隐藏页脚说明');
const mq480 = html.slice(html.indexOf('@media (max-width:480px){'), html.indexOf('@media (hover:none)'));
assert(mq480.includes('nav{gap:2px;margin:8px 0 8px}') && mq480.includes('nav{flex-wrap:nowrap} nav button{padding:8px 5px;font-size:13px;white-space:nowrap;flex:1 1 auto;text-align:center}'), '导航紧凑规则必须在 ≤480px 媒体查询内');

// 5. 手机导航紧凑为一行（避免换行多占高度），仅在 ≤480px 生效
assert(html.includes('nav{gap:2px;margin:8px 0 8px}') && html.includes('nav{flex-wrap:nowrap} nav button{padding:8px 5px;font-size:13px;white-space:nowrap;flex:1 1 auto;text-align:center}'), '≤480px 导航应单行紧凑');

// 6. 不影响原有预习交互：记住了按钮、空格、点击翻面逻辑仍在
assert(html.includes('$("#c-study-ok").onclick = e => { e.stopPropagation(); studyDone(); };'), '记住了按钮仍应调用 studyDone');
assert(html.includes('$("#c-study").style.display = preview ? "" : "none";'), '预习按钮显隐逻辑不变');
assert(html.includes('$("#card").classList.toggle("revealed", preview);'), '预习卡翻面态逻辑不变');
assert(html.includes('function setCardImg(on) {'), '图片显隐仍统一由 setCardImg 控制（.card-media.on + img）');

console.log('通过：预习卡占满全屏布局（弹性列 + 卡片撑满 + 图区可伸可缩/contain 不溢出 + 重词卡与矮屏档 + 徽标流内化 + 页脚收起 + 交互不变）');
