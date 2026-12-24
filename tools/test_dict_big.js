#!/usr/bin/env node
/* 扩展词库（ECDICT 精简 dict_zh.json）回归测试：页面接入 + 核心纯函数 + 数据完整性
   用法：node tools/test_dict_big.js */
const fs = require("fs");
const path = require("path");
const ROOT = path.join(__dirname, "..");
const html = fs.readFileSync(path.join(ROOT, "..", "outputs", "单词复习", "背词助手.html"), "utf8").replace(/\r\n/g, "\n");
const dictFile = path.join(ROOT, "..", "outputs", "单词复习", "assets", "dict", "dict_zh.json");

let pass = 0, fail = 0;
function eq(name, cond, detail) {
  if (cond) { pass++; }
  else { fail++; console.log("  ✗ " + name + (detail ? "  " + detail : "")); }
}

// ---------- 1. 静态结构 ----------
eq("页面接入扩展词库常量", html.includes('const DICT_BIG_URL = "assets/dict/dict_zh.json"') && html.includes("const DICT_BIG_VER = 1"));
eq("懒加载函数与状态", html.includes("function dictEnsureBig()") && html.includes('DICT_BIG.status === "ready"'));
eq("IndexedDB 缓存键", html.includes('const DICT_BIG_IDB = "dict_big_v1"') && html.includes("await idbGet(DICT_BIG_IDB)") && html.includes("await idbSet(DICT_BIG_IDB"));
eq("主索引合并扩展词库（个人词库优先）", html.includes("if (DICT_BIG.status === \"ready\") dictMergeBig(DICT_CACHE, DICT_BIG);"));
const onShowM = html.match(/function dictOnShow\(\) \{[\s\S]*?\n\}/);
eq("进入词典页即触发加载", !!onShowM && onShowM[0].includes("dictEnsureBig();"));
eq("查询时若未加载也触发", html.includes('if (DICT_BIG.status === "idle" || DICT_BIG.status === "error") dictEnsureBig();'));
eq("加载中有占位与提示", html.includes("正在加载扩展词库，马上就好") && html.includes("扩展词库加载中…"));
eq("失败有重试入口", html.includes("data-dretry") && html.includes("扩展词库未加载，点此重试"));
eq("结果卡有扩展词库标与考纲标签", html.includes('<span class="dc-tag big">扩展词库</span>') && html.includes('class="dc-exams"') && html.includes("DICT_TAG_LABEL"));
eq("多词短语不显示单词朗读按钮", html.includes("((e.big && /\\s/.test(e.word)) ? \"\" :"));
eq("SW 模板不缓存扩展词库（由页面 IDB 自行持久化）", fs.readFileSync(path.join(__dirname, "deploy_pages.py"), "utf8").includes('if (p.startsWith("/assets/dict/")) return;'));
eq("词典 CSS 扩展样式", html.includes(".dc-exams b{") && html.includes(".dl-spin{") && html.includes("html.dark .dc-exams b{"));

// ---------- 2. 核心纯函数 ----------
const coreM = html.match(/\/\* ==== DICT-CORE-BEGIN[\s\S]*?\/\* ==== DICT-CORE-END ==== \*\//);
if (!coreM) { console.error("找不到 DICT-CORE 段"); process.exit(1); }
eval(coreM[0]);

const bigList = [
  ["equipment", "ɪˈkwɪpmənt", "n. 设备, 装备；器材", "gk cet4 ky"],
  ["equip", "ɪˈkwɪp", "vt. 装备, 配备；使具备", "cet4 ky"],
  ["equipped", "ɪˈkwɪpt", "v. 装备（equip 的过去式）", ""],
  ["company", "ˈkʌmpəni", "n. 公司；同伴", "cet4"],
  ["blackberry", "'brækbəri", "n. 刺, 黑莓", ""],
  ["bad-entry", "", "", ""],
  ["empty2", "", "  ", ""]
];
const big = dictBuildBigIndex(bigList);
eq("扩展词库仅保留有释义条目", big.entries.length === 5, "got " + big.entries.length);
eq("条目带 big / rank / tags 字段", big.byWord["equipment"].big === true && big.byWord["equipment"].rank === 0 && big.byWord["equipment"].tags === "gk cet4 ky");
eq("释义解析出词性与义项", big.byWord["equipment"].senses[0].pos === "n." && big.byWord["equipment"].senses[0].terms.includes("设备"));
eq("中文换行释义转成分号义项", dictBuildBigIndex([["gear", "", "n. 设备\nv. 装备", ""]]).byWord["gear"].senses.length === 2);
eq("重复词只保留首个（高频靠前）", dictBuildBigIndex([["abandon", "", "v. 放弃", ""], ["abandon", "", "n. 放任", ""]]).entries.length === 1);

const idx = dictBuildIndex([{ word: "company", meaning: "n. 公司", phonetic: "ˈkʌmpəni", example: "e", exampleZh: "例", mn: "company 公司 → 公司" }], [], {}, new Set());
const n0 = idx.entries.length;
dictMergeBig(idx, big);
eq("合并后个人词库词条不被扩展词库覆盖", n0 === 1 && idx.byWord["company"].big === undefined && idx.byWord["company"].example === "e");
eq("合并补入缺失词条", idx.byWord["equipment"] && idx.byWord["equipment"].big === true && idx.entries.length === n0 + 4);

const en = dictSearchEn(idx, "equip");
eq("英→中前缀命中扩展词条", en.words.some(x => x.entry.key === "equipment") && en.words.some(x => x.entry.key === "equip"));
eq("英→中精确命中排在前缀之前", en.words[0].entry.key === "equip", "first=" + (en.words[0] && en.words[0].entry.key));
const rankIdx = dictBuildIndex([], [], {}, new Set());
dictMergeBig(rankIdx, dictBuildBigIndex([["equity", "", "n. 公平", ""], ["equine", "", "a. 马的", ""]]));
eq("英→中同分按词频 rank 排序（equity 更常用）", dictSearchEn(rankIdx, "equi").words[0].entry.key === "equity");
eq("英→中词形还原命中 equipped→equip", dictSearchEn(idx, "equipped").words.some(x => x.entry.key === "equip"));
eq("英→中精确命中扩展词", dictSearchEn(idx, "Equipment").words[0].entry.key === "equipment" && dictSearchEn(idx, "Equipment").words[0].score >= 1000);
const zh = dictSearchZh(idx, "设备");
eq("中→英命中扩展词条义项", zh.words.some(x => x.entry.key === "equipment") && zh.words[0].entry.key === "equipment");
const zh2 = dictSearchZh(idx, "黑莓");
eq("中→英命中扩展词条（黑莓）", zh2.words.some(x => x.entry.key === "blackberry"));
const sg = dictSuggest(idx, "equi", "en");
eq("建议包含扩展词条", sg.some(x => x.label === "equipment" || x.label === "equip"));
eq("扩展词条无搭配/例句字段时不影响结果卡函数所需字段",
  typeof big.byWord["equipment"].colloc === "object" && big.byWord["equipment"].example === "" && big.byWord["equipment"].mn === "");

// ---------- 3. 扩展词库数据文件 ----------
eq("dict_zh.json 存在", fs.existsSync(dictFile));
if (fs.existsSync(dictFile)) {
  const raw = fs.readFileSync(dictFile, "utf8");
  const d = JSON.parse(raw);
  const L = d.list || [];
  const sizeMB = Buffer.byteLength(raw) / 1048576;
  eq("格式：v=1 且 list 为数组", d.v === 1 && Array.isArray(L));
  eq("规模 ≥ 3 万词条", L.length >= 30000, "got " + L.length);
  eq("文件体积合理（≤ 8MB）", sizeMB <= 8, sizeMB.toFixed(2) + "MB");
  const by = new Map(L.map(x => [String(x[0]).toLowerCase(), x]));
  ["equipment", "sightseeing", "schedule", "abandon", "environment", "company", "achieve", "economy", "photograph"].forEach(w => {
    eq("收录常用词：" + w, by.has(w));
  });
  eq("词条字段为 [word, phonetic, translation, tags]", L.every(x => Array.isArray(x) && x.length === 4 && typeof x[0] === "string" && x[0] && typeof x[2] === "string" && x[2]));
  eq("词条释义带词性（抽查 20 个常用词均有词性前缀）",
    ["equipment", "sightseeing", "schedule", "abandon", "environment", "company", "achieve", "economy", "photograph", "increase", "ability", "weather", "decide", "produce", "develop", "because", "between", "quiet", "happy", "quick"]
      .every(w => by.has(w) && /^([a-z]{1,5}\.|\[[^\]]+\])/i.test(by.get(w)[2])));
  const commonNoPos = ["equipment", "sightseeing"].filter(w => { const v = by.get(w); return !v || !/[a-z]{1,5}\./.test(v[2]); });
  eq("equipment / sightseeing 释义含词性标记", commonNoPos.length === 0, commonNoPos.join(","));
  const tagsOk = L.every(x => /^([a-z0-9]+( [a-z0-9]+)*)?$/.test(x[3]));
  eq("tags 字段格式合法", tagsOk);
  const avgLen = L.reduce((s, x) => s + x[2].length, 0) / L.length;
  eq("释义平均长度受控（≤ 45 字）", avgLen <= 45, avgLen.toFixed(1));
}

console.log((fail ? "失败 " + fail + " 项，" : "") + "通过：" + pass + " 项扩展词库断言");
process.exit(fail ? 1 : 0);
