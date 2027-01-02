#!/usr/bin/env node
/* 同义词数据与词典页面同义词展示逻辑的回归检查。用法：node tools/test_synonyms.js */
const fs = require("fs");
const path = require("path");
const ROOT = path.resolve(__dirname, "..");
const SRC = "C:/Users/xuenc/Desktop/wokBuddy/outputs/单词复习/背词助手.html";
const INDEX = path.join(ROOT, "index.html");
const SW = path.join(ROOT, "sw.js");
const DICT = path.join(ROOT, "assets", "dict", "dict_zh.json");
const SYN = path.join(ROOT, "assets", "dict", "synonyms.json");

let pass = 0;
function ok(cond, msg) {
  if (!cond) throw new Error("FAIL: " + msg);
  pass++;
}

const d = JSON.parse(fs.readFileSync(DICT, "utf8"));
const rank = Object.create(null);
d.list.forEach((it, i) => {
  if (!it || !it[0]) return;
  const k = String(it[0]).trim().toLowerCase();
  if (k && !(k in rank)) rank[k] = i;
});
const syn = JSON.parse(fs.readFileSync(SYN, "utf8"));
ok(syn && syn.v === 1 && syn.words && typeof syn.words === "object", "synonyms.json 结构");
const keys = Object.keys(syn.words);
ok(keys.length > 30000, "同义词覆盖词数 > 30000，实际 " + keys.length);
let total = 0;
for (const w of keys) {
  ok(w in rank, "词条键在扩展词库中：" + w);
  const arr = syn.words[w];
  ok(Array.isArray(arr) && arr.length > 0 && arr.length <= 8, "同义词数量 1~8：" + w);
  let last = -1;
  const seen = new Set();
  for (const x of arr) {
    total++;
    ok(x !== w, "不含自身：" + w);
    ok(x in rank, "同义词在词库中：" + w + " -> " + x);
    ok(!seen.has(x), "不重复：" + w + " -> " + x);
    seen.add(x);
    ok(rank[x] >= last, "按使用频率从高到低（rank 递增）：" + w + " -> " + x);
    last = rank[x];
  }
}
ok(total > 100000, "同义词总条数 > 100000，实际 " + total);

const samples = {
  good: ["well", "great", "fine", "nice"],
  beautiful: ["pretty", "fair", "lovely"],
  big: ["great", "large", "huge"],
  show: ["display", "exhibit", "present", "demonstrate"],
  happy: ["glad", "pleased", "delighted"],
  eat: ["feed", "consume", "bite"],
  important: ["significant", "major", "key"],
  surprised: ["amazed", "astonished", "stunned"],
  forth: ["forward", "onward"],
  still: ["yet", "quiet", "calm"],
};
for (const [w, expected] of Object.entries(samples)) {
  ok(syn.words[w], "有同义词：" + w);
  for (const x of expected) ok(syn.words[w].includes(x), w + " 同义词包含 " + x);
}
ok(!syn.words.good.includes("bad"), "good 的反义词 bad 被排除");
ok(!("the" in syn.words) && !("of" in syn.words), "纯虚词不生成同义词");

for (const file of [SRC, INDEX]) {
  const h = fs.readFileSync(file, "utf8");
  ok(h.includes('const DICT_SYN_URL = "assets/dict/synonyms.json"'), "页面含同义词数据 URL：" + file);
  ok(h.includes("function dictEnsureSyn()"), "页面含 dictEnsureSyn：" + file);
  ok(h.includes("function dictSynEntries("), "页面含 dictSynEntries：" + file);
  ok(h.includes('class="dr-tag syn"'), "页面含同义词标签样式类：" + file);
  ok(h.includes('tag: "同义词"'), "页面渲染同义词标签：" + file);
  ok(h.includes("dictSynEntries(idx, exact.key)"), "精确卡片接入同义词：" + file);
  ok(h.includes("va - vb ||"), "其他相关词按 rank 排序：" + file);
  ok(h.includes('id="cloud-token" type="text"'), "云端 token 不再使用 password 类型：" + file);
  ok(h.includes('role="searchbox"') && h.includes('data-lpignore="true"'), "词典搜索框具备防密码管理器自动填充标记：" + file);
  ok(h.includes("function looksLikeGitHubSecret(") && h.includes("function dictGuardSecretAutofill("), "页面含密钥自动填充拦截逻辑：" + file);
  ok(h.includes('检测到浏览器自动填入的 GitHub 密钥'), "查询前兜底清除密钥并提示：" + file);
  ok(h.includes('const STILL_CURATED_MEANING = "adv. 仍然, 还, 依旧";'), "still 只保留最常用释义：" + file);
  ok(h.includes('const STILL_BAD_MEANINGS = [\n  "adv. 仍然, 还, 依旧；更, 还要；静止地；'), "旧版 still 释义纳入迁移清单：" + file);
  const pm = h.match(/const PHONETIC = (\{.*?\});/);
  const ph = pm ? JSON.parse(pm[1]) : {};
  ok(ph.october === "ɒkˈtəʊbə" && ph.september === "sepˈtembə", "october/september 已补齐音标：" + file);
  ok(h.includes('https://xvenq.github.io/vocab-review-helper/data/vocab.json'), "桌面端优先走可达的云端地址：" + file);
  ok(h.includes("先吸收进本机 state") && h.includes("if (_cloudChanged)") && h.includes("const _absorbed = absorbServerWords(merged)"), "云端更新会吸收到本机状态：" + file);
  ok(h.includes("局域网服务器只有电脑本地文件") && h.includes("cloudPull().then(ok => {"), "局域网模式启动会补拉云端：" + file);
  ok(h.includes("let DICT_SPK_STATE = null;") && h.includes("function dictRestoreSpkMsg()"), "词典发音提示在卡片重绘后保留：" + file);
  ok(h.includes("directTimer = setTimeout(playDirect, 1800);") && h.includes("auEl.src = TTS_URL + encodeURIComponent(w)"), "音频包较慢时 1.8 秒切换有道在线发音：" + file);
  ok(h.includes("function dictNetData(") && h.includes("function dictNetLayout(") && h.includes("function wnBuildScene(") && h.includes("function wnFrame("), "页面含词汇关系网的数据/布局/渲染：" + file);
  ok(h.includes("function dictNetFamilyWords(") && h.includes("function dictNetNearWords("), "关系网含同根派生与形近词识别：" + file);
  ok(h.includes('class="dc-net-entry"') && h.includes('data-wnet="') && h.includes("dictNetEntryHtml(e, dictIndex())"), "词典词条卡只放关系网入口：" + file);
  ok(!h.includes('class="dc-sec dc-net-sec"') && !h.includes("function dictNetHtml("), "词典词条卡不再内嵌关系图：" + file);
  ok(h.includes('class="wnet" id="wnet"') && h.includes('class="wnet-viewport" id="wnet-viewport"') && h.includes('class="wnet-layers" id="wnet-layers"') && h.includes('layer.className = "wnet-layer"'), "独立全屏词汇关系网视图与双场景层：" + file);
  ok(h.includes("function wnOpen(") && h.includes("function wnSwitchWord(") && h.includes("function wnSelectForm(") && h.includes("function wnSetScene("), "关系网支持打开/切换单词/选中词形：" + file);
  ok(h.includes('class="wn-card-gloss"') && h.includes("dictNetGloss(c,") && h.includes('class="wni-senses" id="wni-senses"'), "关系网节点显示简短词义、面板显示选中词完整释义：" + file);
  ok(h.includes("const WNET_FOCAL =") && h.includes("const WNET_KIND_Z =") && h.includes("it.worldX = it.ox / it.persp"), "伪3D透视投影与景深布局：" + file);
  ok(h.includes("sc.pan = { t0: t0, dur: dur") && h.includes("nsc.pan = { t0: t0, dur: dur") && h.includes("sc.camX = p.fromX + (p.toX - p.fromX) * e") && h.includes('classList.add("wn-target")'), "切换时新旧两层镜头同步缓动：" + file);
  ok(h.includes("sx = cx + unit * (wx - sc.camX) * persp * sc.zoom") && !h.includes("sx = cx; sy = cy;"), "平移时旧中心词固定在世界中、屏幕朝镜头反方向移动：" + file);
  ok(h.includes(".wn-card.wn-target") && h.includes("@keyframes wnAura") && h.includes("@keyframes wnDust") && h.includes("ampZ ="), "透视近大远小、目标高亮与漂浮/呼吸动效：" + file);
  ok(h.includes("function wnCrossfadeTo(") && h.includes("wnCrossfadeTo(e.key, {})") && h.includes("opacity .56s cubic-bezier(.37,0,.63,1)") && h.includes("layerFade: true"), "无镜头平移的切换保持整层交叉淡入淡出：" + file);
  ok(h.includes("nsc.outgoing = sc") && h.includes("if (sc.outgoing) wnDrawScene(sc.outgoing, now)") && h.includes("wnBuildScene(e.key, { quiet: true, crossIn: true, layerFade: true })"), "旧关系网渐隐、新关系网渐显与镜头移动同时开始：" + file);
  ok(h.includes('oldCenter.el.classList.add("wn-yield")') && h.includes('target.el.classList.add("wn-target")') && h.includes("nsc.nodes[0].panBoost = -0.24") && h.includes("centerFrom: -0.24") && h.includes(".wn-card.wn-center.wn-yield") && h.includes("transition:background .5s cubic-bezier(.4,0,.2,1)"), "旧中心词转浅、新中心词转深且同步于平移：" + file);
  ok(h.includes("function wnPickGatherAnchor(") && h.includes("const anchor = wnPickGatherAnchor(sc, target)") && h.includes("gather: { ax: anchor.x, ay: anchor.y, spread0: spread0 }") && h.includes("sx = gatherCX + unit * wx * persp * sc.zoom * gatherSpread"), "新关系网先在空白落点渐显再向中心聚拢：" + file);
  ok(h.includes("const spread0 = 1.14 + Math.min(0.36, Math.max(0, cnt - 4) * 0.028)") && h.includes('nsc.layer.style.transition = "opacity .5s cubic-bezier(.4,0,.2,1)"') && h.includes('if (centerEl) centerEl.classList.remove("wn-center-prep")'), "词多时新图初始散开到屏幕外并提前渐显：" + file);
  ok(h.includes("sc.busy = true;") && h.includes("WNET_FADE_TIMER = setTimeout(") && h.includes("prevLayer.remove()") && h.includes("dur + 80"), "转场期间锁定交互并在同一时长结束后清理旧层：" + file);
  // 语法检查：把主脚本抽出来交给 Node 编译，不执行
  const m = h.match(/<script>([\s\S]*?)<\/script>/);
  ok(!!m, "找到主脚本：" + file);
  try { new Function(m[1]); } catch (e) { throw new Error("主脚本语法错误：" + file + " -> " + e.message); }
  ok(pass > 0, "compiled");
}
const idx = fs.readFileSync(INDEX, "utf8");
ok(idx.includes("v20270102_2205"), "构建页版本号已更新");
ok(fs.readFileSync(SW, "utf8").includes("beici-v20270102_2205"), "sw.js 缓存版本已更新");

console.log("通过：" + pass + " 项同义词断言（" + keys.length + " 词 / " + total + " 条同义词）");