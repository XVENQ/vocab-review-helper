#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把缺失助记合并进页面 HINT_MN（不修改学习数据）。"""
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
RESULT = os.path.join(HERE, "missing_mnemonics.json")
AUDIT = os.path.join(HERE, "missing_mnemonics_audit.json")
OVERRIDES = os.path.join(HERE, "mnemonic_manual_overrides.json")


def read_json(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    html = io.open(APP, encoding="utf-8").read()
    m = re.search(r"const HINT_MN = (\{.*?\});\n", html, re.S)
    if not m:
        raise SystemExit("找不到 HINT_MN")
    hint = json.loads(m.group(1))
    data = read_json(DATA)
    words = [w for w in data["words"] if str(w.get("meaning", "")).strip()]
    need = [w["word"].lower() for w in words if w["word"].lower() not in hint]
    result = read_json(RESULT)
    audit = read_json(AUDIT)
    missing = [k for k in need if k not in result]
    if missing:
        raise SystemExit("助记尚未覆盖：%d 个，%s" % (len(missing), " ".join(missing[:30])))
    unaudited = [k for k in need if k not in audit]
    if unaudited:
        raise SystemExit("助记尚未终审：%d 个，%s" % (len(unaudited), " ".join(unaudited[:30])))
    revised = 0
    for k in need:
        if audit[k].get("ok") is False:
            result[k] = audit[k]["mn"]
            revised += 1
    manual = read_json(OVERRIDES) if os.path.exists(OVERRIDES) else {}
    for k, v in manual.items():
        if k in need:
            result[k] = v
    for k in need:
        hint[k] = result[k]
    hint = dict(sorted(hint.items()))
    line = "const HINT_MN = " + json.dumps(hint, ensure_ascii=False, separators=(",", ":")) + ";\n"
    html = html[:m.start()] + line + html[m.end():]
    bdir = os.path.join(ROOT, "backups")
    os.makedirs(bdir, exist_ok=True)
    shutil.copyfile(APP, os.path.join(bdir, "背词助手.html." + time.strftime("%Y%m%d_%H%M%S") + ".mn.bak"))
    io.open(APP, "w", encoding="utf-8").write(html)
    print("HINT_MN %d 条 | 新增 %d | 终审修订 %d | 人工覆盖 %d" %
          (len(hint), len(need), revised, len([k for k in manual if k in need])))


if __name__ == "__main__":
    main()
