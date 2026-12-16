#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把整理后的固定搭配表合并进页面 COLLOC 常量（只改页面数据，不改词库进度）。"""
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
SRC = os.path.join(HERE, "word_collocations.json")
BEGIN = "/* ==== WORD-COLLOC-BEGIN ==== */"
END = "/* ==== WORD-COLLOC-END ==== */"


def main():
    colloc = json.load(io.open(SRC, encoding="utf-8"))
    vocab = {w["word"].lower() for w in json.load(io.open(DATA, encoding="utf-8"))["words"]
             if str(w.get("meaning", "")).strip()}
    extra = sorted(set(colloc) - vocab)
    if extra:
        raise SystemExit("搭配表含词库外单词：" + " ".join(extra))
    for k, items in colloc.items():
        if not (1 <= len(items) <= 2) or not all(isinstance(x, list) and len(x) == 2 and x[0] and x[1] for x in items):
            raise SystemExit("搭配格式错误：" + k)
    html = io.open(APP, encoding="utf-8").read()
    m = re.search(r"const HINT_MN = \{.*?\};\n", html, re.S)
    if not m:
        raise SystemExit("找不到 HINT_MN")
    block = (BEGIN + " const COLLOC = " +
             json.dumps(dict(sorted(colloc.items())), ensure_ascii=False, separators=(",", ":")) +
             "; " + END + "\n")
    # 幂等：已有块则替换，否则插在 HINT_MN 行之后
    old = re.search(r"/\* ==== WORD-COLLOC-BEGIN ==== \*/.*?/\* ==== WORD-COLLOC-END ==== \*/\n", html, re.S)
    if old:
        html = html[:old.start()] + block + html[old.end():]
    else:
        pos = m.end()
        html = html[:pos] + block + html[pos:]
    bdir = os.path.join(ROOT, "backups")
    os.makedirs(bdir, exist_ok=True)
    shutil.copyfile(APP, os.path.join(bdir, "背词助手.html." + time.strftime("%Y%m%d_%H%M%S") + ".colloc.bak"))
    io.open(APP, "w", encoding="utf-8").write(html)
    print("COLLOC %d 词 / %d 条搭配" % (len(colloc), sum(len(v) for v in colloc.values())))


if __name__ == "__main__":
    main()
