#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把「同义词」注入词典页面的源 HTML 与构建 HTML。可重复运行（幂等）。"""
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = r"C:\Users\xuenc\Desktop\wokBuddy\outputs\单词复习\背词助手.html"
BUILD = os.path.join(ROOT, "index.html")
BACKUP_DIR = os.path.join(os.path.dirname(ROOT), "backups", "synonyms_20261229")
NEW_VER = "v20261229_2355"

CSS_ADD = r'''
/* 同义词标签（复用 dr-tag 样式，稍作区分） */
.dr-tag.syn{color:var(--teal);background:color-mix(in srgb,var(--teal) 12%,transparent)}
'''

GLOBALS_OLD = 'const DICT_BIG_IDB = "dict_big_v1";'
GLOBALS_NEW = '''const DICT_BIG_IDB = "dict_big_v1";
const DICT_SYN_URL = "assets/dict/synonyms.json";   // 同义词数据（懒加载 + IndexedDB 缓存）
const DICT_SYN_VER = 1;
const DICT_SYN_IDB = "dict_syn_v1";
let DICT_SYN = null;
let DICT_SYN_P = null;'''

SYN_FUNCS_ADD = '''
function dictSynApplyText(txt) {
  const obj = JSON.parse(txt);
  if (!obj || !obj.words || typeof obj.words !== "object") throw new Error("同义词数据为空");
  DICT_SYN = obj.words;
}
function dictEnsureSyn() {
  if (DICT_SYN) return Promise.resolve(DICT_SYN);
  if (DICT_SYN_P) return DICT_SYN_P;
  DICT_SYN_P = (async () => {
    let txt = "";
    try { const c = await idbGet(DICT_SYN_IDB); if (c && c.v === DICT_SYN_VER && c.text) txt = c.text; } catch (e) {}
    if (!txt) {
      const r = await fetch(DICT_SYN_URL + "?v=" + DICT_SYN_VER, { cache: "no-cache" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      txt = await r.text();
      try { await idbSet(DICT_SYN_IDB, { v: DICT_SYN_VER, text: txt }); } catch (e) {}
    }
    dictSynApplyText(txt);
    if (dictLast && dictLast.q && !dictLast.detailKey) dictRenderResult();
  })().catch(() => {}).finally(() => { DICT_SYN_P = null; });
  return DICT_SYN_P;
}
function dictSynEntries(idx, key) {
  const m = DICT_SYN && DICT_SYN[key];
  if (!Array.isArray(m)) return [];
  const out = [];
  m.forEach(k => { const e = idx && idx.byWord && idx.byWord[k]; if (e && e.key !== key) out.push(e); });
  return out;
}
'''

ROW_OLD = '''function dictEnRowHtml(e) {
  const fav = dictIsFav(e.key);
  const phon = e.phonetic || "";
  const high = (typeof freqBadgeHtml === "function") ? (freqBadgeHtml(e.word) || "") : "";
  return '<div class="dr-row" data-dopen="' + dictEsc(e.key) + '" role="button" tabindex="0">' +
    '<div class="dr-row-main"><div class="dr-row-top"><span class="dr-row-word">' + dictEsc(e.word) + "</span>" +
    (phon ? '<span class="dr-row-ph">/' + dictEsc(phon) + "/</span>" : "") + high + "</div>" +'''

ROW_NEW = '''function dictEnRowHtml(e, opts) {
  const fav = dictIsFav(e.key);
  const phon = e.phonetic || "";
  const high = (typeof freqBadgeHtml === "function") ? (freqBadgeHtml(e.word) || "") : "";
  const tag = (opts && opts.tag) ? '<span class="dr-tag syn">' + dictEsc(opts.tag) + "</span>" : "";
  return '<div class="dr-row" data-dopen="' + dictEsc(e.key) + '" role="button" tabindex="0">' +
    '<div class="dr-row-main"><div class="dr-row-top"><span class="dr-row-word">' + dictEsc(e.word) + "</span>" +
    (phon ? '<span class="dr-row-ph">/' + dictEsc(phon) + "/</span>" : "") + high + tag + "</div>" +'''

RENDER_OLD = '''      const rest = words.slice(1);
      if (rest.length) {
        html += '<div class="dr-sec-title">其他相关词（' + rest.length + "）</div>";
        html += '<div class="dr-list">' + rest.slice(0, 20).map(it => dictEnRowHtml(it.entry)).join("") + "</div>";
      }'''

RENDER_NEW = '''      const rest = words.slice(1);
      const seen = Object.create(null);
      const related = [];
      const synList = dictSynEntries(idx, exact.key).filter(e => e && e.key !== exact.key).slice(0, 8);
      const restLimit = Math.max(12, 20 - synList.length);
      rest.slice(0, restLimit).forEach(it => { if (it && it.entry && !seen[it.entry.key]) { seen[it.entry.key] = 1; related.push({ e: it.entry, syn: false }); } });
      synList.forEach(e => { if (!seen[e.key]) { seen[e.key] = 1; related.push({ e: e, syn: true }); } });
      // 其他相关词统一按使用频率从高到低（rank 越小越常用）；无 rank 的排在后
      related.sort((a, b) => {
        const ra = dictRankOf(a.e), rb = dictRankOf(b.e);
        const va = ra < 0 ? 1e9 : ra, vb = rb < 0 ? 1e9 : rb;
        return va - vb || (a.e.key < b.e.key ? -1 : 1);
      });
      if (related.length) {
        html += '<div class="dr-sec-title">其他相关词（' + related.length + "）</div>";
        html += '<div class="dr-list">' + related.slice(0, 20).map(r => dictEnRowHtml(r.e, r.syn ? { tag: "同义词" } : null)).join("") + "</div>";
      }'''

SHOW_OLD = '''function dictOnShow() {
  dictInited = true;
  dictEnsureBig();                     // 先把状态置为 loading，再渲染（避免先闪一下旧词条数）'''
SHOW_NEW = '''function dictOnShow() {
  dictInited = true;
  dictEnsureBig();                     // 先把状态置为 loading，再渲染（避免先闪一下旧词条数）
  dictEnsureSyn();                     // 同义词数据懒加载，加载完成后自动重绘当前结果'''

RUN_OLD = '''  if (DICT_BIG.status === "idle" || DICT_BIG.status === "error") dictEnsureBig();
  if (input && input.value !== q) input.value = q;'''
RUN_NEW = '''  if (DICT_BIG.status === "idle" || DICT_BIG.status === "error") dictEnsureBig();
  dictEnsureSyn();
  if (input && input.value !== q) input.value = q;'''

BIG_LOADED_OLD = '''function dictOnBigLoaded() {
  renderDictSide();'''
BIG_LOADED_NEW = '''function dictOnBigLoaded() {
  dictEnsureSyn();
  renderDictSide();'''


def patch(path, is_build):
    with open(path, encoding="utf-8") as f:
        s = f.read()
    if "function dictEnsureSyn(" in s:
        print("已包含同义词逻辑，跳过：", path)
        return False
    orig = s
    def rep(old, new, label):
        nonlocal s
        if old not in s:
            raise SystemExit("找不到片段：%s (%s)" % (label, path))
        if s.count(old) != 1:
            raise SystemExit("片段不唯一：%s (%s)" % (label, path))
        s = s.replace(old, new, 1)

    rep(".dr-tag{font-size:10.5px;font-weight:600;color:var(--blue);background:var(--bluebg);border-radius:4px;padding:1px 5px}",
        ".dr-tag{font-size:10.5px;font-weight:600;color:var(--blue);background:var(--bluebg);border-radius:4px;padding:1px 5px}" + CSS_ADD, "css")
    rep(GLOBALS_OLD, GLOBALS_NEW, "globals")
    rep("function dictBigApplyText(txt) {", SYN_FUNCS_ADD + "function dictBigApplyText(txt) {", "syn funcs")
    rep(ROW_OLD, ROW_NEW, "row")
    rep(RENDER_OLD, RENDER_NEW, "render")
    rep(SHOW_OLD, SHOW_NEW, "show")
    rep(RUN_OLD, RUN_NEW, "run")
    rep(BIG_LOADED_OLD, BIG_LOADED_NEW, "big loaded")
    if is_build:
        if "v20261229_1220" not in s:
            raise SystemExit("构建页找不到旧版本号")
        s = s.replace("v20261229_1220", NEW_VER)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
    print("已更新：", path, len(orig), "->", len(s))
    return True


def main():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    for p, name in ((SRC, "src_before.html"), (BUILD, "index_before.html")):
        dst = os.path.join(BACKUP_DIR, name)
        if not os.path.exists(dst):
            shutil.copy2(p, dst)
    patch(SRC, False)
    patch(BUILD, True)


if __name__ == "__main__":
    main()