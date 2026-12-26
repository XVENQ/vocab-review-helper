#!/usr/bin/env node
/* pickDayPlan（今日清单共享）单元测试：从背词助手.html 里切出函数源码直接 eval
   用法：node tools/test_dayplan.js */
const fs = require("fs");
const html = fs.readFileSync(__dirname + "/../../outputs/单词复习/背词助手.html", "utf8")
  .replace(/\r\n/g, "\n");
const m = html.match(/function pickDayPlan\(localPlan, remotePlan\) \{[\s\S]*?\n\}/);
if (!m) { console.error("pickDayPlan 没找到"); process.exit(1); }
const todayStr = () => "2026-12-26";
eval(m[0]);

let pass = 0, fail = 0;
function eq(name, cond, detail) {
  if (cond) { pass++; console.log("  ✓ " + name); }
  else { fail++; console.log("  ✗ " + name + (detail ? "  " + detail : "")); }
}
const P = (date, ids) => ({ date: date, ids: ids || [] });

// T1 两台设备今日清单不同 → 远端（共享）那份胜，不能被本机旧清单顶掉
(() => {
  const r = pickDayPlan(P("2026-12-26", [1, 2, 3]), P("2026-12-26", [4, 5, 6]));
  eq("T1 远端今日清单优先", JSON.stringify(r.ids) === JSON.stringify([4, 5, 6]));
})();

// T2 本机残留旧日清单 + 远端今日清单 → 用远端
(() => {
  const r = pickDayPlan(P("2026-12-25", [1, 2]), P("2026-12-26", [7, 8]));
  eq("T2 本机旧日清单不压对端今日清单", r.date === "2026-12-26" && r.ids.length === 2);
})();

// T3 远端还是昨天 / 没有 → 用本机今天新建的（随后会被推上去）
(() => {
  const r = pickDayPlan(P("2026-12-26", [1]), P("2026-12-25", [9]));
  eq("T3 对端没今天清单时用本机今日清单", r.date === "2026-12-26" && r.ids[0] === 1);
  const r2 = pickDayPlan(P("2026-12-26", [1]), null);
  eq("T3b 远端 null 时用本机今日清单", r2 && r2.date === "2026-12-26");
})();

// T4 两边都没有今天 → 兜底不抛错（ensureDayPlan 会重建）
(() => {
  const r = pickDayPlan(P("2026-12-25", [1]), P("2026-12-24", [2]));
  eq("T4 都过期时返回一个旧对象（不崩）", !!r && typeof r.date === "string");
  const r2 = pickDayPlan(null, null);
  eq("T4b 两边 null 返回 null", r2 === null);
})();

// T5 本机 null + 远端今日 → 用远端
(() => {
  const r = pickDayPlan(null, P("2026-12-26", [3, 4]));
  eq("T5 本机无清单时采纳远端今日清单", r && r.ids.length === 2);
})();

// T6 静态契约：吸收对端数据时不再删 dayPlan.ids，且会收编对端今日清单
eq("T6 已完成词不再从 dayPlan.ids 摘除（仅删除词分支保留 1 处过滤）", (html.match(/state\.dayPlan\.ids = state\.dayPlan\.ids\.filter\(id => String\(id\) !== String\(lw\.id\)\)/g) || []).length === 1);
eq("T7 吸收时收编对端今日清单", html.indexOf("对端带来了今日清单") >= 0 && html.indexOf("planSwitched = true") >= 0);
eq("T8 三处合并都用 pickDayPlan", (html.match(/dayPlan: pickDayPlan\(/g) || []).length === 3);

console.log("\n" + (fail ? "FAIL" : "PASS") + "  pass=" + pass + " fail=" + fail);
process.exit(fail ? 1 : 0);
