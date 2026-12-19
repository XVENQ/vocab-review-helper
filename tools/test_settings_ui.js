const fs = require('fs');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, '..', '..', 'outputs', '单词复习', '背词助手.html'), 'utf8');
const assert = (c, m) => { if (!c) throw new Error('断言失败：' + m); };

const a = html.indexOf('<div class="card2 settings-card">');
const b = html.indexOf('<h3>自动备份', a);
assert(a > 0 && b > a, '找不到设置卡片范围');
const card = html.slice(a, html.lastIndexOf('<div class="card2">', b));

// 1. 说明全部收起为感叹号：6 个可展开项，初始全部 hidden
const infoCount = (card.match(/class="set-info"/g) || []).length;
const tipHidden = (card.match(/class="set-tip" hidden/g) || []).length;
const tipCount = (card.match(/class="set-tip"/g) || []).length;
assert(infoCount === 6, '应有 6 个说明感叹号，实际=' + infoCount);
assert(tipCount === 6 && tipHidden === 6, '6 条说明应初始全部收起，实际 tip=' + tipCount + ' hidden=' + tipHidden);
assert(!/class="muted"/.test(card), '设置区不应再直接堆放 .muted 说明段');
assert(!/<p[^>]*>/.test(card), '设置区不应再有常驻说明段落');
assert((card.match(/class="set-group"/g) || []).length === 3, '设置应分为 3 个整洁分组');

// 2. 常驻控件与状态都在：功能不因折叠而丢失
for (const id of ['set-max', 'set-save', 'set-msg', 'set-preview', 'set-sentcard', 'theme-seg',
  'acc-seg', 'spk-test', 'spk-uk', 'spk-us', 'spk-msg', 'cloud-token', 'cloud-token-save', 'cloud-state']) {
  assert(card.includes('id="' + id + '"'), '设置区缺少必需控件 #' + id);
}
assert(/id="cloud-state"[^>]*>[^<]+</.test(card), '云端同步状态应常驻可见');
assert(card.includes('id="set-preview"') && card.includes('option value="hard"') && card.includes('option value="all"') && card.includes('option value="off"'), '生词预习三个选项值应保留');
assert(card.includes('<input id="set-sentcard" type="checkbox">'), '句子卡开关应保留');

// 3. 交互：点感叹号展开对应说明；再点或点别的会收起其余项
assert(html.includes('const btn = e.target.closest(".set-info");'), '缺少感叹号点击绑定');
assert(html.includes('card.querySelectorAll(".set-tip").forEach(t => { t.hidden = true; });'), '展开前应先收起其他说明');
assert(html.includes('if (opening) {') && html.includes('tip.hidden = false;'), '点击后应展开对应说明');
assert(html.includes('btn.setAttribute("aria-expanded", "true");'), '展开态应同步 aria-expanded');

// 4. 状态文案精简与样式：无横向溢出风险，浅/深色变量适配
assert(html.includes('.set-info{') && html.includes('.set-tip{') && html.includes('.cloud-state{'), '缺少新增样式');
assert((html.match(/var\(--ink/g) || []).length > 0 && html.includes('html.dark .set-info'), '深色模式应有适配');
assert(html.includes('已配置（') && html.includes('未配置 · 仅拉取云端'), '云端状态应有紧凑文案');
assert(html.includes('el.classList.toggle("on", !!tok);'), '云端状态应有已配置高亮');

// 5. 新模板没有误删旧设置回调所依赖的容器
assert(html.includes('$("#acc-seg").addEventListener("click"'), '旧发音监听仍引用 #acc-seg');
assert(html.includes('$("#theme-seg").addEventListener("click"'), '旧主题监听仍引用 #theme-seg');
assert(html.includes('$("#set-save").onclick = applySettings;'), '保存设置回调应保留');
assert(html.includes('$("#cloud-token-save")') || html.includes('document.getElementById("cloud-token-save")'), '云端 token 保存回调应保留');

console.log('通过：设置区 3 组布局、6 条说明折叠、控件完整、云端状态常驻、深浅色适配');
