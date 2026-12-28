# -*- coding: utf-8 -*-
"""Patch the dictionary UI to render one dedicated bilingual example under each common sense.
Idempotent: re-running replaces the data block and leaves already-patched UI unchanged.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(os.path.dirname(ROOT), "outputs", "单词复习", "背词助手.html")
BUILT = os.path.join(ROOT, "index.html")
DATA = os.path.join(ROOT, "data", "sense_examples.json")
BUILD = "v20261228_2232"


def compact_data():
    obj = json.load(open(DATA, encoding="utf-8"))
    out = {}
    for w, arr in obj["words"].items():
        rows = []
        for it in arr:
            rows.append([it.get("pos", ""), it.get("text", ""), it.get("en", ""), it.get("zh", "")])
        out[w] = rows
    return json.dumps(out, ensure_ascii=False, separators=(",", ":"))


CSS_OLD = """.dc-senses{margin:12px 0 0;display:flex;flex-direction:column;gap:7px}
.dc-sense{display:flex;gap:8px;align-items:flex-start;font-size:15px;line-height:1.65;color:var(--ink)}
.dc-pos{flex:none;font-size:11px;font-weight:700;color:var(--teal);background:var(--tealbg);border-radius:5px;padding:1px 6px;margin-top:3px;letter-spacing:.02em;white-space:nowrap}
.dc-zh{min-width:0;overflow-wrap:anywhere}"""

CSS_NEW = """.dc-senses{margin:12px 0 0;display:flex;flex-direction:column;gap:0}
.dc-sense{display:flex;gap:8px;align-items:flex-start;font-size:15px;line-height:1.65;color:var(--ink);padding:8px 0;border-top:1px solid var(--line2)}
.dc-sense:first-child{border-top:0;padding-top:2px}
.dc-sense:last-child{padding-bottom:2px}
.dc-pos{flex:none;font-size:11px;font-weight:700;color:var(--teal);background:var(--tealbg);border-radius:5px;padding:1px 6px;margin-top:3px;letter-spacing:.02em;white-space:nowrap}
.dc-zh{flex:1;min-width:0;overflow-wrap:anywhere}
.dc-sense-ex{margin-top:5px;padding:5px 8px 5px 9px;border-left:3px solid var(--teal);background:var(--tealbg);border-radius:0 7px 7px 0}
.dc-sense-ex-en{font-size:13.5px;line-height:1.6;color:var(--ink);overflow-wrap:anywhere}
.dc-sense-ex-zh{font-size:12.5px;line-height:1.55;color:var(--ink2);margin-top:1px;overflow-wrap:anywhere}"""

CORE_OLD = """    byWord[k] = e; entries.push(e);
  }
  (words || []).forEach(w => addEntry(w, false));"""
CORE_NEW = """    byWord[k] = e; entries.push(e);
    // 为个人的每个常用词性义项匹配一条专属双语例句（冷门义项留空，不拿其他义项的例句凑数）
    if (typeof SENSE_EXAMPLES !== "undefined" && SENSE_EXAMPLES[k]) {
      const exMap = Object.create(null);
      SENSE_EXAMPLES[k].forEach(it => {
        if (it && it[2] && it[3]) exMap[(it[0] || "") + "|" + dictNorm(it[1])] = it;
      });
      senses.forEach(s => {
        const hit = exMap[(s.pos || "") + "|" + dictNorm(s.text)];
        if (hit) { s.example = hit[2]; s.exampleZh = hit[3]; }
      });
    }
  }
  (words || []).forEach(w => addEntry(w, false));"""

CARD_OLD = """  h += '<div class="dc-senses">';
  e.senses.forEach(s => {
    h += '<div class="dc-sense">' + (s.pos ? '<span class="dc-pos">' + dictEsc(dictPosLabel(s.pos)) + "</span>" : "") +
      '<span class="dc-zh">' + dictEsc(s.text) + "</span></div>";
  });
  h += "</div>";"""

CARD_NEW = """  h += '<div class="dc-senses">';
  e.senses.forEach(s => {
    h += '<div class="dc-sense">' + (s.pos ? '<span class="dc-pos">' + dictEsc(dictPosLabel(s.pos)) + "</span>" : "") +
      '<div class="dc-zh">' + dictEsc(s.text);
    if (s.example && s.exampleZh) {
      h += '<div class="dc-sense-ex"><div class="dc-sense-ex-en">' + dictEsc(s.example) +
        '</div><div class="dc-sense-ex-zh">' + dictEsc(s.exampleZh) + "</div></div>";
    }
    h += "</div></div>";
  });
  h += "</div>";"""

BOTTOM_OLD = """  if (e.example) {
    h += '<div class="dc-sec"><div class="dc-sec-title">例句</div><div class="dc-ex">' + dictEsc(e.example) + "</div>" +
      (e.exampleZh ? '<div class="dc-ex-zh">' + dictEsc(e.exampleZh) + "</div>" : "") + "</div>";
  }"""
BOTTOM_NEW = """  const hasSenseExamples = e.senses.some(s => s.example && s.exampleZh);
  if (e.example && !hasSenseExamples) {
    h += '<div class="dc-sec"><div class="dc-sec-title">例句</div><div class="dc-ex">' + dictEsc(e.example) + "</div>" +
      (e.exampleZh ? '<div class="dc-ex-zh">' + dictEsc(e.exampleZh) + "</div>" : "") + "</div>";
  }"""


def patch(path, data_js):
    s = open(path, encoding="utf-8").read()
    orig = s
    # 1) CSS
    if CSS_OLD in s:
        s = s.replace(CSS_OLD, CSS_NEW, 1)
    elif ".dc-sense-ex{" not in s:
        raise RuntimeError("CSS anchor not found in " + path)
    # 2) data const
    line = "const SENSE_EXAMPLES = " + data_js + "; // 818词逐义例句：词 -> [词性,释义,英文例句,中文翻译]（冷门义省略）"
    if re.search(r"^const SENSE_EXAMPLES = .*?; // 818词逐义例句.*$", s, re.M):
        s = re.sub(r"^const SENSE_EXAMPLES = .*?; // 818词逐义例句.*$", lambda m: line, s, count=1, flags=re.M)
    else:
        anchor = "/* ==== DICT-CORE-BEGIN 双向词典纯逻辑（tools/test_dictionary.js 单测） ==== */"
        if anchor not in s:
            raise RuntimeError("DICT-CORE anchor not found")
        s = s.replace(anchor, line + "\n" + anchor, 1)
    # 3) core attach
    if CORE_OLD in s:
        s = s.replace(CORE_OLD, CORE_NEW, 1)
    elif "SENSE_EXAMPLES[k]" not in s:
        raise RuntimeError("core anchor not found in " + path)
    # 4) card rendering
    if CARD_OLD in s:
        s = s.replace(CARD_OLD, CARD_NEW, 1)
    elif "dc-sense-ex-en" not in s or "hasSenseExamples" not in s:
        raise RuntimeError("card anchor not found in " + path)
    # 5) bottom fallback example only when no per-sense examples exist
    if BOTTOM_OLD in s:
        s = s.replace(BOTTOM_OLD, BOTTOM_NEW, 1)
    elif "const hasSenseExamples" not in s:
        raise RuntimeError("bottom example anchor not found in " + path)
    # 6) build tag / version
    s = s.replace("v20261228_2129", BUILD)
    s = s.replace("v__BUILD__", "v__BUILD__")  # leave source placeholder intact
    if path == BUILT:
        s = s.replace("v__BUILD__", BUILD)
    if s != orig:
        open(path, "w", encoding="utf-8").write(s)
    return s


def main():
    data_js = compact_data()
    for p in (SRC, BUILT):
        s = patch(p, data_js)
        print("patched", p, len(s), "bytes")
    # sw cache version
    sw = os.path.join(ROOT, "sw.js")
    t = open(sw, encoding="utf-8").read()
    t2 = re.sub(r'const CACHE = "beici-v[^"]+";', 'const CACHE = "beici-%s";' % BUILD, t, count=1)
    if t2 != t:
        open(sw, "w", encoding="utf-8").write(t2)
    print("sw", BUILD, "data", len(data_js), "bytes")


if __name__ == "__main__":
    main()