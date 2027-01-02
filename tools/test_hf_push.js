#!/usr/bin/env node
/* 新增高频词「每日清单加权入选」规则单测：直接 eval 源码里的 hfWeight / ensureDayPlan / quotaSort / pickDayPlan
   口径（2027-01-02 二次确认）：按 12 套卷出现次数分档加权，确定性排序：
   ≥100 次=4、50–99 次=3、20–49 次=2、10–19 次=1；普通到期词=0；同档内沿用原 quotaSort。 */
const fs = require("fs");
const html = fs.readFileSync(__dirname + "/../../outputs/单词复习/背词助手.html", "utf8").replace(/\r\n/g, "\n");
function grab(re, name) {
  const m = html.match(re);
  if (!m) { console.error("没找到 " + name); process.exit(1); }
  return m[0];
}
const quotaSortSrc = grab(/function quotaSort\(due\) \{[\s\S]*?\n\}/, "quotaSort");
const planBlock = grab(/function reviewable\(w\)[\s\S]*?\nfunction ensureDayPlan\(\) \{[\s\S]*?\n\}/, "ensureDayPlan");
const pickSrc = grab(/function pickDayPlan\(localPlan, remotePlan\) \{[\s\S]*?\n\}/, "pickDayPlan");

const TODAY = "2027-01-03";
let state, saved;
const todayStr = () => TODAY;
const save = () => { saved++; };
eval(quotaSortSrc);
eval(planBlock);
eval(pickSrc);

let pass = 0, fail = 0;
function ok(name, cond, detail) { if (cond) { pass++; console.log("  ✓ " + name); } else { fail++; console.log("  ✗ " + name + (detail ? " " + detail : "")); } }
const W = (id, o) => Object.assign({ id, word: "w" + id, meaning: "释义" + id, nextDate: "2026-12-01", step: 0, prof: 20 }, o);
function reset(words, lim) { state = { words, settings: { maxReview: lim || 30 }, dayPlan: null }; saved = 0; }

// T0 分档边界与权重来源
(() => {
  reset([]);
  const hf = (id, f, extra) => W(id, Object.assign({ hfNew: true, examFreq: f }, extra || {}));
  const cases = [[9, 0], [10, 1], [19, 1], [20, 2], [49, 2], [50, 3], [99, 3], [100, 4], [158, 4], [468, 4], [0, 0]];
  const got = cases.map(([f]) => hfWeight(hf(1, f)));
  ok("T0 分档边界 10/20/50/100 次 → 1/2/3/4 档（<10 或缺失=0）", JSON.stringify(got) === JSON.stringify(cases.map(c => c[1])), got.join(","));
  ok("T0 普通词即使有频次也不算加权（权重 0）", hfWeight(W(1, { examFreq: 400 })) === 0);
  ok("T0 已评分/无释义的新词权重归 0", hfWeight(hf(1, 400, { lastRated: TODAY })) === 0 && hfWeight(W(2, { hfNew: true, examFreq: 400, meaning: "" })) === 0);
})();

// T1 未评分新增高频词按档位权重从高到低确定性占满当日 30 个名额；同档按原到期顺序（同日起、id 升序）
(() => {
  const normals = Array.from({ length: 50 }, (_, i) => W(i + 1, { nextDate: "2026-11-01", prof: 10 }));
  const hfs = Array.from({ length: 40 }, (_, i) => W(101 + i, { hfNew: true, examFreq: 10 + i, nextDate: TODAY }));
  reset(normals.concat(hfs));
  const plan = ensureDayPlan();
  ok("T1 名额=30", plan.ids.length === 30, "len=" + plan.ids.length);
  ok("T1 全部为新增高频词", plan.ids.every(id => id >= 101 && id <= 140), JSON.stringify(plan.ids.slice(0, 5)));
  // 10–19 次共 10 个为 1 档，20–49 次共 30 个为 2 档 → 2 档全取，同档同日起按 id 升序 = 111..140
  ok("T1 权重 2 档（20–49 次）先于 1 档，30 个按 id 升序取满", JSON.stringify(plan.ids) === JSON.stringify(Array.from({ length: 30 }, (_, i) => 111 + i)), JSON.stringify(plan.ids.slice(0, 6)) + " ... " + JSON.stringify(plan.ids.slice(-3)));
  ok("T1 写入 hfRev", plan.hfRev === 1);
})();

// T2 已评分的新增高频词不再优先；普通逾期词递补剩余名额；不误伤未评分普通词
(() => {
  const hfs = [W(101, { hfNew: true, examFreq: 50 }), W(102, { hfNew: true, examFreq: 40, lastRated: TODAY, nextDate: "2027-01-08" })];
  const normals = Array.from({ length: 40 }, (_, i) => W(i + 1, { nextDate: "2026-11-01", prof: i }));
  reset(hfs.concat(normals));
  const plan = ensureDayPlan();
  const ids = plan.ids;
  ok("T2 已评分新词不占优先名额（当日配额 30-1=29）", ids[0] === 101 && ids.length === 29 && !ids.includes(102), JSON.stringify(ids.slice(0, 4)) + " len=" + ids.length);
  ok("T2 普通词按 quotaSort 递补（逾期早、低熟练）", ids[1] === 1 && ids[2] === 2, JSON.stringify(ids.slice(0, 5)));
})();

// T3 旧词即使未评分也没有 hfNew 标记，不享受加权
(() => {
  reset(Array.from({ length: 35 }, (_, i) => W(i + 1, { examFreq: 200 - i })));
  const plan = ensureDayPlan();
  ok("T3 无 hfNew 不参与频率加权（按原 quotaSort）", plan.ids[0] === 1 && plan.ids.length === 30);
})();

// T4 历史遗留的今日清单（无 hfRev）升级：非空保留原名单，空清单才重建
(() => {
  const hfs = [W(101, { hfNew: true, examFreq: 50 }), W(102, { hfNew: true, examFreq: 40 })];
  const normals = Array.from({ length: 40 }, (_, i) => W(i + 1, { nextDate: "2026-11-01" }));
  reset(hfs.concat(normals));
  state.dayPlan = { date: TODAY, ids: [1, 2, 3] };   // 旧版生成的清单
  const p1 = ensureDayPlan();
  ok("T4 旧非空清单保留原名单、只补 hfRev（不把重考词又塞回已完成清单）", p1.hfRev === 1 && JSON.stringify(p1.ids) === JSON.stringify([1, 2, 3]), JSON.stringify(p1.ids));
  state.words.push(W(103, { hfNew: true, examFreq: 99 }));   // 清单固定后再加入词
  const p2 = ensureDayPlan();
  ok("T4 升级只发生一次，后续固定", JSON.stringify(p2.ids) === JSON.stringify([1, 2, 3]), JSON.stringify(p2.ids));
  // 旧空清单则重建： 50/99 次=3 档（101、103 同档按 id 升序），40 次=2 档（102），再普通词
  state.dayPlan = { date: TODAY, ids: [] };
  const p3 = ensureDayPlan();
  ok("T4 旧空清单重建并按档位加权纳入新增词（3 档 101,103 → 2 档 102）", p3.hfRev === 1 && JSON.stringify(p3.ids.slice(0, 3)) === JSON.stringify([101, 103, 102]) && p3.ids.length === 30, JSON.stringify(p3.ids.slice(0, 5)));
})();

// T5 已用名额抵扣：今天已评 5 个 + 1 个重考 → 新增高频词只拿 24 个，重考词豁免
(() => {
  const done = Array.from({ length: 5 }, (_, i) => W(500 + i, { lastRated: TODAY, nextDate: "2027-01-09" }));
  const redo = W(600, { lastRated: TODAY, nextDate: TODAY, prof: 10 });
  const hfs = Array.from({ length: 40 }, (_, i) => W(101 + i, { hfNew: true, examFreq: 10 + i, nextDate: TODAY }));
  const normals = Array.from({ length: 20 }, (_, i) => W(i + 1, { nextDate: "2026-11-01" }));
  reset(done.concat([redo], hfs, normals));
  const plan = ensureDayPlan();
  const hfIds = plan.ids.filter(id => id >= 101 && id < 141);
  ok("T5 名额抵扣（5个已评+1个重考）后取 24 个新增高频词", hfIds.length === 24, "hf=" + hfIds.length);
  ok("T5 权重 2 档（20–49 次）按 id 升序取前 24 个（111..134）", JSON.stringify(hfIds) === JSON.stringify(Array.from({ length: 24 }, (_, i) => 111 + i)), JSON.stringify(hfIds.slice(0, 4)) + " ... " + JSON.stringify(hfIds.slice(-3)));
  ok("T5 redo 词保留在清单末尾", plan.ids[plan.ids.length - 1] === 600 && plan.ids.length === 25, JSON.stringify(plan.ids.slice(-3)));
})();

// T6 配额 0（已评满）时只保留重考词，不再追加新词
(() => {
  const done = Array.from({ length: 30 }, (_, i) => W(500 + i, { lastRated: TODAY, nextDate: "2027-01-09" }));
  const redo = W(600, { lastRated: TODAY, nextDate: TODAY });
  const hfs = Array.from({ length: 5 }, (_, i) => W(101 + i, { hfNew: true, examFreq: 99 }));
  reset(done.concat([redo], hfs));
  const plan = ensureDayPlan();
  ok("T6 名额用完后只保留 redo", JSON.stringify(plan.ids) === JSON.stringify([600]), JSON.stringify(plan.ids));
})();

// T8 多档混合：4 档 → 3 档 → 2 档 → 1 档，档内按 quotaSort（id），与普通到期词先后明确
(() => {
  const normals = [W(1, { nextDate: "2026-10-01", prof: 1 }), W(2, { nextDate: "2026-10-01", prof: 1 })];
  const hfs = [
    W(201, { hfNew: true, examFreq: 10 }),   // 1 档
    W(202, { hfNew: true, examFreq: 100 }),  // 4 档
    W(203, { hfNew: true, examFreq: 50 }),   // 3 档
    W(204, { hfNew: true, examFreq: 20 }),   // 2 档
    W(205, { hfNew: true, examFreq: 120 }),  // 4 档
    W(206, { hfNew: true, examFreq: 468 }),  // 4 档
    W(207, { hfNew: true, examFreq: 49 }),   // 2 档
    W(208, { hfNew: true, examFreq: 99 }),   // 3 档
  ];
  reset(normals.concat(hfs), 7);
  const plan = ensureDayPlan();
  ok("T8 7 个名额：3 个 4 档(202,205,206) → 2 个 3 档(203,208) → 2 个 2 档(204,207)，1 档和普通词顺延",
    JSON.stringify(plan.ids) === JSON.stringify([202, 205, 206, 203, 208, 204, 207]), JSON.stringify(plan.ids));
  reset(normals.concat(hfs), 9);
  const p2 = ensureDayPlan();
  ok("T8 9 个名额：第 8 位为 1 档(201)，最后才轮到普通词(1)", JSON.stringify(p2.ids) === JSON.stringify([202, 205, 206, 203, 208, 204, 207, 201, 1]), JSON.stringify(p2.ids));
})();

// T7 pickDayPlan：同一天两份清单，hfRev 更高的新清单优先，不被旧设备旧清单压回去
(() => {
  const legacy = { date: "2027-01-03", ids: [1, 2] };
  const upgraded = { date: "2027-01-03", ids: [1, 2], hfRev: 1 };
  ok("T7 本机 hfRev=1 胜过远端旧清单", pickDayPlan(upgraded, legacy) === upgraded);
  ok("T7 远端 hfRev=1 胜过本机旧清单", pickDayPlan(legacy, upgraded) === upgraded);
  const l2 = { date: "2027-01-03", ids: [1], hfRev: 0 }, r2 = { date: "2027-01-03", ids: [9], hfRev: 0 };
  ok("T7 同 hfRev 时仍沿用远端优先（原契约）", pickDayPlan(l2, r2) === r2);
})();

console.log("\n" + (fail ? "FAIL" : "PASS") + "  pass=" + pass + " fail=" + fail);
process.exit(fail ? 1 : 0);
