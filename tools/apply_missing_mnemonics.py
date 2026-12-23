#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把助记终审结果合并进页面 HINT_MN，并写入词库 data/vocab.json 的词条 mn 字段（不动学习进度）。"""
import io
import json
import os
import re
import shutil
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
APP = os.path.join(os.path.dirname(ROOT), "outputs", "单词复习", "背词助手.html")
DATA = os.path.join(ROOT, "data", "vocab.json")
REPO = ROOT
RESULT = os.path.join(HERE, "missing_mnemonics.json")
AUDIT = os.path.join(HERE, "missing_mnemonics_audit.json")
OVERRIDES = os.path.join(HERE, "mnemonic_manual_overrides.json")


def read_json(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, obj):
    """与仓库现有排版一致：indent=1、utf-8、LF。"""
    tmp = path + ".tmp"
    with io.open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)


def main():
    html = io.open(APP, encoding="utf-8").read()
    m = re.search(r"const HINT_MN = (\{.*?\});\r?\n", html, re.S)
    if not m:
        raise SystemExit("找不到 HINT_MN")
    hint = json.loads(m.group(1))
    data = read_json(DATA)
    words = [w for w in data["words"] if str(w.get("meaning", "")).strip()]
    need = [w["word"].lower() for w in words]
    result = read_json(RESULT)
    audit = read_json(AUDIT)
    manual = read_json(OVERRIDES) if os.path.exists(OVERRIDES) else {}

    missing = [k for k in need if k not in result and k not in hint]
    if missing:
        raise SystemExit("助记尚未覆盖：%d 个，%s" % (len(missing), " ".join(missing[:30])))
    unaudited = [k for k in need if k in result and k not in audit]
    if unaudited:
        raise SystemExit("助记尚未终审：%d 个，%s" % (len(unaudited), " ".join(unaudited[:30])))

    final = {}
    revised = over = 0
    for k in need:
        v = result.get(k) or hint.get(k)
        a = audit.get(k) or {}
        if a.get("ok") is False and not a.get("manual"):
            v = a["mn"]
            revised += 1
        if k in manual:
            v = manual[k]
            over += 1
        if not v or not str(v).strip():
            raise SystemExit("空助记：" + k)
        final[k] = str(v).strip()

    # 1) 页面 HINT_MN（兜底库）
    new_hint = dict(sorted(final.items()))
    line = "const HINT_MN = " + json.dumps(new_hint, ensure_ascii=False, separators=(",", ":")) + ";\n"
    bdir = os.path.join(ROOT, "backups")
    os.makedirs(bdir, exist_ok=True)
    shutil.copyfile(APP, os.path.join(bdir, "背词助手.html." + time.strftime("%Y%m%d_%H%M%S") + ".mn.bak"))
    io.open(APP, "w", encoding="utf-8", newline="").write(html[:m.start()] + line + html[m.end():])

    # 2) 词条 mn 字段（只写有效词；其余字段原样）
    added = 0
    changed = 0
    for w in data["words"]:
        k = str(w.get("word", "")).lower()
        if k not in final:
            continue
        old = (w.get("mn") or "").strip()
        if old == final[k]:
            continue
        if old:
            changed += 1
        else:
            added += 1
        w["mn"] = final[k]
    write_json(DATA, data)

    print("HINT_MN %d 条 | 终审修订 %d | 人工覆盖 %d | 词条mn 新增 %d 改写 %d" %
          (len(new_hint), revised, over, added, changed))


if __name__ == "__main__":
    main()
