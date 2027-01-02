#!/usr/bin/env node
/* 双向词典回归测试：静态结构 + 核心搜索算法（从背词助手.html 抽出 DICT-CORE 直接 eval）
   用法：node tools/test_dictionary.js */
const fs = require("fs");
const path = require("path");
const html = fs.readFileSync(path.join(__dirname, "..", "..", "outputs", "单词复习", "背词助手.html"), "utf8")
  .replace(/\r\n/g, "\n");

let pass = 0, fail = 0;
function eq(name, cond, detail) {
  if (cond) { pass++; }
  else { fail++; console.log("  ✗ " + name + (detail ? "  " + detail : "")); }
}

// ---------- 1. 静态结构 ----------
eq("导航含词典标签", /<button data-tab="dict">词典<\/button>/.test(html));
eq("词典面板 #p-dict", html.includes('<section class="panel" id="p-dict">'));
eq("搜索输入框", html.includes('id="dict-q"') && html.includes('enterkeyhint="search"'));
eq("方向切换三档（自动/英→中/中→英）",
  html.includes('data-dir="auto"') && html.includes('data-dir="en"') && html.includes('data-dir="zh"'));
eq("建议容器", html.includes('id="dict-sug"'));
eq("搜索历史区", html.includes('id="dict-hist"') && html.includes('id="dict-hist-clear"'));
eq("收藏区", html.includes('id="dict-fav"') && html.includes('id="dict-fav-count"'));
eq("结果容器", html.includes('id="dict-result"'));
eq("nav 点击进入词典时初始化", html.includes('if (b.dataset.tab === "dict") dictOnShow();'));
eq("数据刷新时词典缓存失效并重算", html.includes('if (typeof dictOnDataChange === "function") dictOnDataChange();'));
eq("词典 CSS 块", html.includes("/* —— 双向词典（英 ⇄ 中） —— */") && html.includes(".dict-body{display:grid;grid-template-columns:232px minmax(0,1fr)"));
eq("移动端单列布局", html.includes("@media (max-width:760px){") && html.includes(".dict-side{position:static;flex-direction:column"));
eq("使用主题变量（浅/深色自适应）", html.includes(".dc-fav.on{color:#d99a1c}") && html.includes("html.dark .dc-fav.on{color:#f0bf5a}") && html.includes(".dc-pos{flex:none;font-size:11px;font-weight:700;color:var(--teal)"));
eq("方向键/回车/Esc 键位处理", html.includes('e.key === "ArrowDown"') && html.includes('e.key === "Enter"') && html.includes('e.key === "Escape"'));
eq("空输入与无结果状态", html.includes("dictShowWelcome") && html.includes("dict-empty") && html.includes("没有找到"));
eq("收藏/历史 localStorage 键", html.includes('cihui_dict_fav_v1') && html.includes('cihui_dict_history_v1') && html.includes('cihui_dict_dir_v1'));
eq("移动端导航 6 标签收紧", html.includes("nav button{padding:8px 5px;font-size:13px;white-space:nowrap;flex:1 1 auto;text-align:center}"));
eq("结果卡渲染词形变化区与样式", html.includes('class="dc-sec dc-forms-sec"') && html.includes("词形变化") && html.includes(".dc-form{") && html.includes(".dc-form.hit"));
eq("点击词形 chip 查询该变形", html.includes('e.target.closest("[data-dform]")') && html.includes("dictRun(fw, true)"));
eq("启动时从 IDB 预热扩展词库（不联网、不闪旧数字）", html.includes("function dictWarmFromIdb()") && html.includes("dictWarmFromIdb();") && html.includes("if (DICT_BIG.status !== \"idle\" || DICT_BIG_WARM) return;"));
eq("加载中/待加载欢迎文案不显示旧词条数", !html.includes("正在加载扩展词库…当前可用") && html.includes("正在加载扩展词库…（首次约 4.5MB，请稍候）") && html.includes('else sub = "正在准备词典…"'));
eq("统一切换面板前先渲染词典内容", html.indexOf('if (b.dataset.tab === "dict") dictOnShow();') < html.indexOf('$("#p-" + b.dataset.tab).classList.add("on");'));

// ---------- 2. 抽取核心 + 数据 ----------
const coreM = html.match(/\/\* ==== DICT-CORE-BEGIN[\s\S]*?\/\* ==== DICT-CORE-END ==== \*\//);
if (!coreM) { console.error("找不到 DICT-CORE 段"); process.exit(1); }
eval(coreM[0]);

const extraM = html.match(/const DICT_EXTRA = (\[[\s\S]*?\n\]);/);
if (!extraM) { console.error("找不到 DICT_EXTRA"); process.exit(1); }
const DICT_EXTRA = eval("(" + extraM[1] + ")");
const vocab = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "data", "vocab.json"), "utf8"));
const COLLOC = { company: [["work for a company", "在公司工作"], ["a large company", "一家大公司"]], care: [["take care of", "照顾"]] };
const HIGH = new Set(["company", "achieve", "environment", "abandon", "improve"]);
const idx = dictBuildIndex(vocab.words, DICT_EXTRA, COLLOC, HIGH);

// ---------- 3. 数据与索引 ----------
eq("索引含词库有效词", idx.entries.length >= 816, "got " + idx.entries.length);
eq("补充词典条目已合并", idx.byWord["hello"] && idx.byWord["hello"].extra === true && idx.byWord["thank you"]);
eq("补充条目无空释义", DICT_EXTRA.length >= 35 && DICT_EXTRA.every(x => x.word && x.meaning));
eq("补充条目与词库同名词不重复入索引（词库优先）", Object.keys(idx.byWord).length === idx.entries.length && idx.byWord["time"] && idx.byWord["time"].extra === false);
eq("短语索引含搭配与 mn 搭配", idx.phrases.some(p => p.en === "work for a company" && p.word === "company") && idx.phrases.length > 40, "got " + idx.phrases.length);
eq("索引按小写键去重", Object.keys(idx.byWord).every(k => k === k.toLowerCase()));

// ---------- 4. 释义解析 ----------
const ss = dictParseSenses("v. 猛冲, 猛撞；n. 破折号, 猛冲");
eq("按；切分多词性释义", ss.length === 2 && ss[0].pos === "v." && ss[0].terms.join("/") === "猛冲/猛撞" && ss[1].pos === "n.");
const sp = dictParseSenses("（fulfill 的现在分词）v. 实现, 满足");
eq("括号备注后仍解析词性", sp.length === 1 && sp[0].pos === "v." && sp[0].terms.includes("实现"));
eq("短语词性 phr.", dictParseSenses("phr. 谢谢；感谢")[0].pos === "phr.");
eq("dictPosLabel 转中文标签", dictPosLabel("phr.") === "短语" && dictPosLabel("n.") === "n.");

// ---------- 5. 词形与模糊 ----------
eq("词形还原 studies→study", dictStems("studies").includes("study"));
eq("词形还原 improved→improve", dictStems("improved").includes("improve"));
eq("词形还原 running→run", dictStems("running").includes("run") && dictStems("running").includes("runn"));
eq("编辑距离", dictEditDist("achive", "achieve") === 1 && dictEditDist("cat", "dog") > 2);
eq("词形变化解析与展示标签", (() => { const f = dictParseExchange("p:went,d:gone,i:going,3:goes"); return f && f.p === "went" && f.d === "gone" && f["3"] === "goes" && dictFormPairs(f).length === 4 && dictFormPairs(f)[0].label === "过去式"; })());
eq("无词形变化返回 null / 空数组", dictParseExchange("") === null && dictParseExchange("0:go/1:i") === null && dictFormPairs(null).length === 0);

// ---------- 6. 英 → 中 查询与排序 ----------
const r1 = dictSearchEn(idx, "Company");
eq("大小写不敏感精确命中排第一", r1.words[0] && r1.words[0].entry.key === "company" && r1.words[0].score >= 1000);
const r2 = dictSearchEn(idx, "comp");
eq("前缀匹配命中公司/同伴等", r2.words.some(x => x.entry.key === "company") && r2.words.some(x => x.entry.key === "companion"));
eq("前缀结果中高频词优先", r2.words[0].entry.key === "company", "first=" + (r2.words[0] && r2.words[0].entry.key));
eq("结果按分值降序", r2.words.every((x, i) => i === 0 || r2.words[i - 1].score >= x.score));
const r3 = dictSearchEn(idx, "achive");
eq("拼写差 1 的近似词命中 achieve", r3.words.length > 0 && r3.words[0].entry.key === "achieve", "first=" + (r3.words[0] && r3.words[0].entry.key));
const r4 = dictSearchEn(idx, "studies");
eq("变形词 studies 命中 study", r4.words.length > 0 && r4.words[0].entry.key === "study");
const fIdx = dictBuildIndex([{ word: "blow", meaning: "v. 吹, 风吹", phonetic: "bləu", example: "The wind blew.", exampleZh: "风吹着。" }], [], null, new Set());
const fBig = dictBuildBigIndex([["blow", "bləu", "v. 吹, 风吹", "zk gk", "p:blew,d:blown,i:blowing,3:blows"]]);
dictMergeBig(fIdx, fBig);
const fr = dictSearchEn(fIdx, "blew");
eq("变形词 blew 优先反查原形 blow 并给 800 分", fr.words[0] && fr.words[0].entry.key === "blow" && fr.words[0].score === 800, "first=" + (fr.words[0] && fr.words[0].entry.key) + " score=" + (fr.words[0] && fr.words[0].score));
const roots = dictFormRoots(fIdx, "blew");
eq("变形反查原形给出原词与变化类型", roots.length === 1 && roots[0].word === "blow" && roots[0].labels.includes("过去式"), JSON.stringify(roots));
eq("结果卡提供可点击的原形入口", html.includes("function dictFormRoots(") && html.includes("dc-root-note") && html.includes("原形："));
const r5 = dictSearchEn(idx, "thank you");
eq("英文短语精确命中补充条目", r5.words[0] && r5.words[0].entry.key === "thank you" && r5.words[0].score >= 1000);
const r6 = dictSearchEn(idx, "work for");
eq("英文短语模糊命中搭配短语", r6.phrases.some(x => x.phrase.en === "work for a company"));
eq("空输入返回空", dictSearchEn(idx, "   ").words.length === 0 && dictSearchZh(idx, "").words.length === 0);
const r7 = dictSearchEn(idx, "zzzqqq");
eq("无匹配返回空", r7.words.length === 0 && r7.phrases.length === 0);
const r8 = dictSearchEn(idx, "company");
eq("精确命中同时给出相关短语", r8.words[0].entry.key === "company" && r8.phrases.some(p => p.phrase.en === "work for a company"));

// ---------- 7. 中 → 英 查询与排序 ----------
const z1 = dictSearchZh(idx, "公司");
eq("中文精确义项命中 company 且排第一", z1.words[0] && z1.words[0].entry.key === "company" && z1.words[0].hits.includes("公司"));
eq("中文结果按分值降序", z1.words.every((x, i) => i === 0 || z1.words[i - 1].score >= x.score));
const z2 = dictSearchZh(idx, "环境");
eq("中文命中环境 → environment", z2.words.some(x => x.entry.key === "environment"));
const z3 = dictSearchZh(idx, "你好");
eq("补充词 hello 支持中→英（你好）", z3.words.some(x => x.entry.key === "hello"));
const z4 = dictSearchZh(idx, "照顾");
eq("中文命中搭配短语 take care of", z4.phrases.some(x => x.phrase.en === "take care of" && x.phrase.word === "care"));
const z5 = dictSearchZh(idx, "根本不存在的中文词xyz");
eq("中文无匹配返回空", z5.words.length === 0 && z5.phrases.length === 0);
const z6 = dictSearchZh(idx, "瞬间");
eq("中文多字词在义项中模糊命中", z6.words.length > 0);

// ---------- 8. 自动语言识别 ----------
eq("自动识别：中文→zh", dictResolveDir("公司", "auto") === "zh" && dictResolveDir("你好吗", "auto") === "zh");
eq("自动识别：英文→en", dictResolveDir("company", "auto") === "en" && dictResolveDir("thank you", "auto") === "en");
eq("手动方向覆盖自动识别", dictResolveDir("公司", "en") === "en" && dictResolveDir("company", "zh") === "zh");

// ---------- 9. 搜索建议 ----------
const s1 = dictSuggest(idx, "comp", "en");
eq("英文建议含 company 且带中文简义", s1.length > 0 && s1.some(x => x.label === "company") && s1[0].sub.length > 0);
eq("英文建议上限 10 条", s1.length <= 10);
const s2 = dictSuggest(idx, "公", "zh");
eq("中文建议给出中文词条", s2.length > 0 && s2.some(x => x.label.includes("公") && x.query.length > 0));
const s3 = dictSuggest(idx, "achive", "en");
eq("拼错时建议含 achieve", s3.some(x => x.label === "achieve"));
const s4 = dictSuggest(idx, "zzzqqq", "en");
eq("无建议时返回空", s4.length === 0);
eq("空输入无建议", dictSuggest(idx, "", "en").length === 0);

// ---------- 10. 高亮与转义 ----------
eq("高亮中文匹配", dictHl("公司, 商号", "公司") === '<mark class="dh">公司</mark>, 商号');
eq("高亮大小写不敏感且转义 HTML", dictHl("a<b & A", "a").startsWith('<mark class="dh">a</mark>&lt;b'));

// ---------- 11. 明细字段完整性（供结果卡渲染） ----------
function props(k) {
  const e = idx.byWord[k];
  if (!e) return false;
  const phon = e.phonetic || "";
  return e.senses.length > 0 && e.example.length > 0 && e.exampleZh.length > 0 && phon.length > 0 && (e.extra ? !!e.colloc : true);
}
eq("结果字段齐备（释义/音标/例句/助记）：company", props("company"));
eq("结果字段齐备：achieve", props("achieve"));
eq("补充条目字段齐备：hello", props("hello") && idx.byWord["hello"].colloc.length > 0);
eq("搭配可回退 mn 解析", dictMnPairs("work for a company 在公司工作；a large company 一家大公司 → 公司").length === 2);

console.log((fail ? "失败 " + fail + " 项，" : "") + "通过：" + pass + " 项词典断言（数据 " + idx.entries.length + " 词条 / " + idx.phrases.length + " 短语）");
process.exit(fail ? 1 : 0);
