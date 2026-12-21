const fs = require('fs');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, '..', '..', 'outputs', '单词复习', '背词助手.html'), 'utf8');
const assert = (c, m) => { if (!c) throw new Error('断言失败：' + m); };

// 1. 新故事数据：仅 L0，6 篇，符合 L0 难度规格（3–4 个新词、≤90 词、一般现在时、无配图）
const mStories = html.match(/const STORIES = (\[.*?\]);\r?\n/);
assert(mStories, '找不到 STORIES 数据');
const STORIES = JSON.parse(mStories[1]);
assert(STORIES.length === 6, '应填入 6 篇新 L0 故事，当前 ' + STORIES.length);
const slugs = new Set();
for (const st of STORIES) {
  assert(st.level === 0, st.title + ' 应为 L0');
  assert(Array.isArray(st.paras) && st.paras.length >= 3, st.title + ' 应分段（≥3 段）便于连续阅读');
  assert(st.paras.join(' ') === st.text, st.title + ' 的 text 应等于各段拼接');
  const wc = st.text.trim().split(/\s+/).length;
  assert(wc <= 90, st.title + ' 超过 L0 的 90 词上限：' + wc);
  assert(st.words.length >= 3 && st.words.length <= 4, st.title + ' 应有 3–4 个新词');
  assert(!st.scenes || st.scenes.length === 0, st.title + ' 不应再带旧配图场景');
  assert(st.slug && !slugs.has(st.slug), st.title + ' slug 应唯一');
  slugs.add(st.slug);
  for (const w of st.words) {
    const re = new RegExp('\\b' + w + '(s|es|ed|d|ing)?\\b', 'i');
    assert(re.test(st.text), st.title + ' 的目标词未在正文出现：' + w);
  }
}
assert(STORIES[0].title === 'My First Game', '首篇应为个人背景相关的 My First Game');

// 2. 等级体系 / 等级标识 / 等级切换保留
for (const tag of ['L0', 'L0+', 'L1', 'L2', 'L3', 'H']) {
  assert(html.includes('tag: "' + tag + '"'), 'STORY_LV 缺少等级标识 ' + tag);
}
assert(html.includes('const STORY_LV = {'), 'STORY_LV 应存在');
const lvStart = html.indexOf('const STORY_LV = {');
const lvBlock = html.slice(lvStart, html.indexOf('};', lvStart));
const lvLines = lvBlock.split(/\r?\n/);
for (const [k, tag] of [['h', 'H'], ['0', 'L0'], ['0.5', 'L0+'], ['1', 'L1'], ['2', 'L2'], ['3', 'L3']]) {
  const line = lvLines.find(l => l.trim().startsWith(k + ':'));
  assert(line && line.includes('tag: "' + tag + '"'), 'STORY_LV 缺少 ' + k + ' => ' + tag);
}
for (const lv of ['-1', 'h', '0', '0.5', '1', '2', '3']) {
  assert(html.includes('data-lv="' + lv + '"'), '等级切换按钮缺少 data-lv=' + lv);
}
assert(html.includes('function renderStories()') && html.includes('const order = [0, 0.5, 1, 2, 3, "h"]'), 'renderStories 应按顺序保留全部等级分区');
assert(html.includes('class="lvg-empty"') && html.includes('这一级的文章还在准备中'), '空等级应保留占位而不隐藏结构');
assert(html.includes('function renderLvBar()') && html.includes('cnt[v] || 0'), '等级计数应随 STORIES 更新');
assert(html.includes('$("#lv-filter").addEventListener("click"') && html.includes('storyLv = (v === "-1") ? -1'), '等级切换交互应保留');

// 3. 页面级全屏阅读器（不再是卡片内折叠组件）
const oldAccordion = ['.story.open .story-body', '<div class="story-head"', 'class="story-body"', 'bindStoryImages', 'sfig-img'];
for (const s of oldAccordion) assert(!html.includes(s), '旧嵌入式折叠故事组件应移除：' + s);
assert(!html.includes('assets/stories/') && !html.includes('.sfig{'), '旧故事配图引用与样式应移除');
assert(html.includes('<div class="reader" id="story-reader"'), '应有全屏阅读器容器');
for (const id of ['rd-back', 'rd-bartag', 'rd-bartitle', 'rd-font', 'rd-progress-fill', 'rd-scroll', 'rd-title', 'rd-meta', 'rd-body', 'rd-words', 'rd-next', 'rd-done']) {
  assert(html.includes('id="' + id + '"'), '阅读器缺少元素 #' + id);
}
assert(/\.reader\{display:none;position:fixed;inset:0;z-index:80;/.test(html), '阅读器应为 fixed 全屏页面（盖住 app 与导航）');
assert(html.includes('.reader.open{display:flex;flex-direction:column}'), '阅读器打开应为纵向 flex 布局');
assert(html.includes('.rd-article{max-width:680px;margin:0 auto;padding:34px 26px'), '正文应为 680px 居中长文列');
assert(html.includes('.rd-body{font-family:Georgia,"Times New Roman",serif;font-size:var(--rd-fs);line-height:2'), '正文应有适合长文阅读的字号/行高/衬线排版');
assert(html.includes('html.reader-open, html.reader-open body{overflow:hidden}'), '打开阅读器应锁定背景滚动');
assert(html.includes('.rd-progress i{') && html.includes('id="rd-progress-fill"'), '应有阅读进度条');
assert(html.includes('.reader.fs-1{--rd-fs:21.5px}') && html.includes('.reader.fs-2{--rd-fs:24px}'), '应有三档正文字号');
assert(html.includes('.rd-title{font-family:Georgia') && html.includes('.rd-meta{'), '应有标题与词数/新词/时长元信息');
assert(html.includes('class="rd-end"') && html.includes('id="rd-next"') && html.includes('id="rd-done"'), '应有下一篇与读完返回入口');
assert(html.includes('function openStory(i)') && html.includes('function closeStoryReader()'), '应有阅读器打开/关闭函数');
assert(html.includes('$("#story-list").addEventListener("click"') && html.includes('e.target.closest(".story-card")'), '点击书架篇目应进入阅读器');
assert(html.includes('document.documentElement.classList.add("reader-open")') && html.includes('classList.remove("reader-open")'), '阅读器开关应同步页面锁定类');
assert(html.includes('function updateReaderProgress()') && html.includes('$("#rd-scroll").addEventListener("scroll", updateReaderProgress'), '滚动应更新进度条');
assert(html.includes('function nextStoryIndex(i)') && html.includes('nxt.dataset.i = String(ni)'), '应有同等级下一篇流转');

// 4. 点词查询：保留并扩展到新文章/新布局
assert(html.includes('function storyHtml(st) {'), '应有故事正文分词函数');
assert(html.includes("'<span class=\"wd' + (base ? \" tw\" : \"\") + '\" data-w=\"'"), '正文每个词应包成可点 .wd，新词加 .tw 高亮');
assert(html.includes('.rd-body .wd{cursor:pointer;') && html.includes('.rd-body .wd.tw{'), '新词高亮与词点击样式应存在');
assert(html.includes('function openWordSheet(word, el)') && html.includes('function closeWordSheet()'), '应有点词查词卡片逻辑');
assert(html.includes('id="wd-mask"') && html.includes('id="wd-word"') && html.includes('id="wd-phon"') && html.includes('id="wd-mean"') && html.includes('id="wd-tag"') && html.includes('id="wd-spk"'), '点词查询卡片 DOM 应完整');
for (const id of ['wd-mask', 'wd-word', 'wd-phon', 'wd-mean', 'wd-tag', 'wd-spk', 'wd-close']) {
  assert(html.includes('id="' + id + '"'), '查词卡片缺少 #' + id);
}
assert(html.includes('const wd = e.target.closest(".wd");') && html.includes('openWordSheet(wd.dataset.w, wd)'), '点击正文任意英文词应触发查词');
assert(html.includes('const chip = e.target.closest(".rd-chip");') && html.includes('openWordSheet(chip.dataset.w, null)'), '点击本课新词 chip 应触发查词');
assert(html.includes('STORY_GLOSS') && html.includes('lookupMeaning(k)') && html.includes('lookupPhonetic(k)'), '查词应使用语境释义并有词典/音标回退');
assert(html.includes('speak(info.word, curAccent(), am || undefined)') && html.includes('$("#wd-audio-msg")'), '查词应可发音且状态不弹 toast 盖正文');
assert(html.includes('if (e.key !== "Escape") return;') && html.includes('closeWordSheet(); return;'), 'ESC 应先关单词卡再关阅读器');

// 5. 深色模式：阅读器与单词卡全部走主题变量，无写死浅色背景
const readerCss = html.slice(html.indexOf('/* ===== 阅读器'), html.indexOf('/* ===== 点词查询'));
assert(readerCss.includes('background:var(--bg-grad)') && readerCss.includes('background:var(--card)'), '阅读器应使用主题变量（深色模式自动适配）');
assert(!/#fff\b|#FAF9F6|#ffffff/i.test(readerCss.replace(/color:#fff/g, '')), '阅读器不应写死浅色背景');
assert(html.includes('html.dark .rd-end .primary:hover'), '深色主按钮应有对比度处理');

console.log('通过：故事页移除旧文旧图、保留分级体系、6 篇 L0 新文、全屏阅读器、点词查询与交互');
