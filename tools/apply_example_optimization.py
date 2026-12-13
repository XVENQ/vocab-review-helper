#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""将 example_optimization.json 写回页面内置例句库与两处词库数据。"""
import io
import json
import os
import re
import shutil
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORKSPACE = os.path.dirname(ROOT)
APP = os.path.join(WORKSPACE, "outputs", "单词复习", "背词助手.html")
REPO_DATA = os.path.join(ROOT, "data", "vocab.json")
USER_DATA = r"C:\Users\xuenc\Desktop\英语学习方法\studyEnglish\背词助手数据.json"
RESULT = os.path.join(HERE, "example_optimization.json")
AUDIT = os.path.join(HERE, "example_audit.json")
OVERRIDES = os.path.join(HERE, "example_manual_overrides.json")
VERSION = 2


def read_json(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, obj):
    with io.open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


def backup(path):
    if not os.path.exists(path):
        return
    bdir = os.path.join(ROOT, "backups")
    os.makedirs(bdir, exist_ok=True)
    dst = os.path.join(bdir, os.path.basename(path) + "." + time.strftime("%Y%m%d_%H%M%S") + ".bak")
    shutil.copyfile(path, dst)
    print("备份:", dst)


def main():
    result = read_json(RESULT)
    data = read_json(REPO_DATA)
    words = [w for w in data["words"] if str(w.get("meaning", "")).strip()]
    missing = [w["word"] for w in words if w["word"].lower() not in result]
    if missing:
        raise SystemExit("例句尚未覆盖全部有效词条：%d 个，%s" % (len(missing), " ".join(missing[:30])))
    if not os.path.exists(AUDIT):
        raise SystemExit("缺少终审结果 example_audit.json，请先运行 audit_examples.py")
    audit = read_json(AUDIT)
    missing_audit = [w["word"] for w in words if w["word"].lower() not in audit]
    if missing_audit:
        raise SystemExit("终审尚未覆盖全部有效词条：%d 个，%s" % (len(missing_audit), " ".join(missing_audit[:30])))
    revised = 0
    for k, item in audit.items():
        if k in result and item.get("ok") is False:
            result[k] = {field: item[field] for field in ("word", "form", "sense", "en", "zh")}
            revised += 1
    manual = read_json(OVERRIDES) if os.path.exists(OVERRIDES) else {}
    for k, item in manual.items():
        result[k] = {field: item[field] for field in ("word", "form", "sense", "en", "zh")}
    write_json(RESULT, result)

    raw = io.open(APP, encoding="utf-8").read()
    m = re.search(r"const EXAMPLES = (\{.*?\});\n", raw)
    if not m:
        raise SystemExit("页面中找不到 EXAMPLES")
    examples = json.loads(m.group(1))
    for w in words:
        k = w["word"].lower()
        item = result[k]
        examples[k] = [item["en"], item["zh"]]
    examples = dict(sorted(examples.items()))
    raw = raw[:m.start(1)] + json.dumps(examples, ensure_ascii=False, separators=(",", ":")) + raw[m.end(1):]

    if "const EXAMPLES_VERSION" not in raw:
        raw = raw.replace("const EXAMPLES = ", "const EXAMPLES_VERSION = %d;\nconst EXAMPLES = " % VERSION, 1)
    else:
        raw = re.sub(r"const EXAMPLES_VERSION = \d+;", "const EXAMPLES_VERSION = %d;" % VERSION, raw, count=1)

    old_block = '''    // 例句缺失就从内置默认库补回（自己改过的不会被覆盖）
    // 例句缺失/是兜底模板句/过短（<4 词）→ 用精选库覆盖（自己改过的长句不会被覆盖）
    if (isAutoExample(w.word, w.example) || (w.example && w.example.trim().split(/\\s+/).length < 4)) {          // 空例句或兜底模板句 → 用精选库覆盖
      const e = EXAMPLES[String(w.word).toLowerCase()];
      if (e) { w.example = e[0]; if (e[1]) w.exampleZh = e[1]; }
    }
'''
    new_block = '''    // 例句按版本迁移：核心常用义例句会更新；用户手动改写的句子用 exUser 保留
    applyCuratedExamples(w);
'''
    if old_block not in raw:
        raise SystemExit("applyData 中的旧例句补全块未找到")
    raw = raw.replace(old_block, new_block, 1)

    marker = '''function isAutoExample(word, ex) {
  // 判断例句是否为 autoExample 的兜底模板——是则允许被精选库覆盖
  if (!ex) return true;
  const w = String(word || "").toLowerCase();
  return ex === "I " + w + " it." || ex === "They " + w + " every day." ||
         ex === "It is " + w + "." || ex === "He did it " + w + "." ||
         ex === "The " + w + " is important.";
}
'''
    addition = marker + '''// 内置例句版本化迁移：只覆盖非用户手工编辑的例句，避免更新时抹掉个人内容
function applyCuratedExamples(w) {
  const e = EXAMPLES[String(w.word || "").toLowerCase()];
  if (!e || w.exUser || Number(w.exVer || 0) >= EXAMPLES_VERSION) return false;
  w.example = e[0];
  if (e[1]) w.exampleZh = e[1]; else delete w.exampleZh;
  w.exVer = EXAMPLES_VERSION;
  return true;
}
'''
    if marker not in raw:
        raise SystemExit("isAutoExample 函数未找到")
    raw = raw.replace(marker, addition, 1)

    import_old = '''      state.words = dedupeWords((state.words || []).filter(w => w && w.word).map(w => (w.meaning = cleanMeaning(w.meaning, w.word), w)));
      adoptReplacedState(__prevDeleted, true);'''
    import_new = '''      state.words = dedupeWords((state.words || []).filter(w => w && w.word).map(w => { w.meaning = cleanMeaning(w.meaning, w.word); applyCuratedExamples(w); return w; }));
      adoptReplacedState(__prevDeleted, true);'''
    if import_old not in raw:
        raise SystemExit("导入备份处的词条装载块未找到")
    raw = raw.replace(import_old, import_new, 1)

    snap_old = '''    state.settings = Object.assign({ maxReview: 40 }, state.settings || {});
    adoptReplacedState(__prevDeleted, true);
    save(); renderAll(); startReview();'''
    snap_new = '''    state.settings = Object.assign({ maxReview: 40 }, state.settings || {});
    state.words = dedupeWords((state.words || []).filter(w => w && w.word).map(w => { w.meaning = cleanMeaning(w.meaning, w.word); applyCuratedExamples(w); return w; }));
    adoptReplacedState(__prevDeleted, true);
    save(); renderAll(); startReview();'''
    if snap_old not in raw:
        raise SystemExit("快照恢复处的词条装载块未找到")
    raw = raw.replace(snap_old, snap_new, 1)

    save_old = '''    w.needMean = !w.meaning;
    if (example) w.example = example; else delete w.example;
    if (exampleZh) w.exampleZh = exampleZh; else delete w.exampleZh;
    if (note) w.note = note; else delete w.note;'''
    save_new = '''    w.needMean = !w.meaning;
    if ((w.example || "") !== example || (w.exampleZh || "") !== exampleZh) w.exUser = true;
    if (example) w.example = example; else delete w.example;
    if (exampleZh) w.exampleZh = exampleZh; else delete w.exampleZh;
    if (note) w.note = note; else delete w.note;'''
    if save_old not in raw:
        raise SystemExit("手动编辑保存块未找到")
    raw = raw.replace(save_old, save_new, 1)

    new_old = '''    state.words.push({ id: newId(), word, meaning: meaning || lookupMeaning(word), phonetic: phon || lookupPhonetic(word), example: example || undefined, exampleZh: exampleZh || undefined, note: note || undefined, batch, added: t, step: 0, nextDate: addDays(t, 1), lapse: 0, needMean: !(meaning || lookupMeaning(word)) });'''
    new_new = '''    state.words.push({ id: newId(), word, meaning: meaning || lookupMeaning(word), phonetic: phon || lookupPhonetic(word), example: example || undefined, exampleZh: exampleZh || undefined, exUser: example ? true : undefined, note: note || undefined, batch, added: t, step: 0, nextDate: addDays(t, 1), lapse: 0, needMean: !(meaning || lookupMeaning(word)) });'''
    if new_old not in raw:
        raise SystemExit("新增词条块未找到")
    raw = raw.replace(new_old, new_new, 1)

    now = int(time.time() * 1000)
    changed = 0
    for w in words:
        k = w["word"].lower()
        item = result[k]
        if k in manual and manual[k].get("meaning"):
            w["meaning"] = manual[k]["meaning"]
        if w.get("example") != item["en"] or w.get("exampleZh") != item["zh"]:
            changed += 1
        w["example"] = item["en"]
        w["exampleZh"] = item["zh"]
        w["exVer"] = VERSION
        if w.get("source") == "exam":
            w.pop("source", None)
        w["mt"] = now
    data["updatedAt"] = now

    backup(APP)
    backup(REPO_DATA)
    if os.path.exists(USER_DATA):
        backup(USER_DATA)
    io.open(APP, "w", encoding="utf-8").write(raw)
    write_json(REPO_DATA, data)
    if os.path.exists(USER_DATA):
        write_json(USER_DATA, data)
    print("例句库 %d 词 | 终审修订 %d 词 | 数据实际改写 %d 词 | exVer=%d" % (len(examples), revised, changed, VERSION))


if __name__ == "__main__":
    main()
