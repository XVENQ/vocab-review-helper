# -*- coding: utf-8 -*-
"""重建复习界面「高频词」清单并幂等写入页面常量。

定义：历年真题出现次数 ≥ 5 的考纲词（与词库「真题高频」批次的导入阈值 THRESH=5 一致）。
数据源：tools/exam_word_freq.json（历年真题 OCR 词频）+ data/vocab.json（当前词库）。
产出：
  - tools/high_freq_words.json（清单与统计）
  - outputs/单词复习/背词助手.html 中 /* HIGH-FREQ-BEGIN */ … /* HIGH-FREQ-END */ 常量块
用法：python tools/build_high_freq.py
"""
import io
import json
import os
import re
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)  # 背词助手/
HTML = os.path.normpath(os.path.join(ROOT, "..", "outputs", "单词复习", "背词助手.html"))
VOCAB = os.path.join(ROOT, "data", "vocab.json")
FREQ = os.path.join(HERE, "exam_word_freq.json")
OUT = os.path.join(HERE, "high_freq_words.json")
THRESH = 5
BEGIN = "/* HIGH-FREQ-BEGIN */"
END = "/* HIGH-FREQ-END */"


def main():
    data = json.load(io.open(VOCAB, encoding="utf-8"))
    words = [w for w in data.get("words", []) if w.get("word") and w["word"].strip().lower() != "bstar"]
    freq = json.load(io.open(FREQ, encoding="utf-8"))
    high = sorted({w["word"].strip().lower() for w in words if freq.get(w["word"].strip().lower(), 0) >= THRESH})
    by_batch = Counter((w.get("batch") or "未分批") for w in words if w["word"].strip().lower() in set(high))
    payload = {
        "threshold": THRESH,
        "definition": "历年真题出现次数 >= %d 的考纲词（与「真题高频」批次导入阈值一致）" % THRESH,
        "source": ["tools/exam_word_freq.json", "data/vocab.json"],
        "total_words": len({w["word"].strip().lower() for w in words}),
        "count": len(high),
        "words": high,
    }
    json.dump(payload, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    html = io.open(HTML, encoding="utf-8").read()
    block = (BEGIN + "\nconst HIGH_FREQ = " + json.dumps(high, ensure_ascii=False) +
             ";  // 真题出现≥" + str(THRESH) + "次（与「真题高频」批次导入阈值一致）\n"
             "const HIGH_FREQ_SET = new Set(HIGH_FREQ);\n" + END)
    if BEGIN in html and END in html:
        html2 = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END), lambda m: block, html, count=1, flags=re.S)
    else:
        m = re.search(r"(const EXAM_TIERS = \{.*?\};[^\n]*\n)", html, re.S)
        if not m:
            raise SystemExit("找不到 EXAM_TIERS 常量，无法写入 HIGH_FREQ")
        html2 = html[:m.end()] + block + "\n" + html[m.end():]
    if html2 != html:
        io.open(HTML, "w", encoding="utf-8").write(html2)
        print("已写入 HIGH_FREQ 常量：%d 词" % len(high))
    else:
        print("HIGH_FREQ 常量已是最新：%d 词" % len(high))
    print("词库有效词 %d，高频词 %d（%.1f%%）" % (payload["total_words"], len(high),
          len(high) / max(1, payload["total_words"]) * 100))
    print("批次分布 Top8：", by_batch.most_common(8))
    batch_exam = [w["word"].strip().lower() for w in words if w.get("batch") == "真题高频"]
    missing = [w for w in batch_exam if w not in set(high)]
    print("「真题高频」批次 %d 词，未纳入高频 %d 个 %s" % (len(batch_exam), len(missing), missing[:10]))


if __name__ == "__main__":
    main()
