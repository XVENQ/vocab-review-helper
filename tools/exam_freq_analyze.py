# 真题词频分析：合并转录文本 → 分词统计 → 与词表/690高频表交叉
import json, os, re
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
TEXT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "单词复习", "exam_ocr", "text")
DATA = r"C:\Users\xuenc\Desktop\英语学习方法\studyEnglish\背词助手数据.json"

# 1. 合并文本（排除 pNN 整页版：与 top/bot 重复）
texts = []
for f in sorted(os.listdir(TEXT)):
    if f.endswith(".txt") and not re.match(r"^p\d+\.txt$", f):
        texts.append(open(os.path.join(TEXT, f), encoding="utf-8").read())
full = "\n".join(texts)
print("合并 %d 块，%d 字符" % (len(texts), len(full)))

# 2. 分词 + 停用词过滤
STOP = set("""the of and to a in that is was for it with as on at by this be are or from which
they their has have had he she his her its but not we you i one all can will would could should
may might more most other some such than then them these those there what when where who whom
whose how why if so no nor do does did done been being also into about after before between
during through under over up down out only very just because while both each few any our yours
us him me my mine other another same own s t don now here there's it's per an its' were am
among upon within without toward towards since until unless even ever never always often
something anything everything nothing someone anyone everyone no-one many much little lot
thing things way ways part parts person people man woman year years day days time times
first second third next last new old good bad big small large great high low long short
make made making take took taken take give gave given get got getting go went gone going
come came come say said says tell told told know knew known think thought find found want
wanted use used using work worked working need needed try tried trying put puts ask asked
telling mean means said""".split())
tokens = [t.lower() for t in re.findall(r"[a-zA-Z][a-zA-Z'-]*", full)]
tokens = [t.strip("'-") for t in tokens if len(t) >= 3 and t.lower() not in STOP and not re.match(r"^[a-z]$", t.lower())]
freq = Counter(tokens)
print("总词次:", sum(freq.values()), "| 不同词数:", len(freq))

# 3. 与 456 词表交叉
data = json.loads(open(DATA, encoding="utf-8").read())
mine = {w["word"].strip().lower() for w in data["words"] if w.get("word") and w["word"].strip().lower() != "bstar"}
hits = [(w, c) for w, c in freq.most_common() if w in mine]
print("\n=== 真题命中的学习词（按真题词频排序）TOP 40 ===")
for w, c in hits[:40]:
    print("  %-16s %d 次" % (w, c))
print("  ……")
print("456 词表中真题出现过的:", len(hits), "个 | 真题未出现:", len(mine) - len(hits), "个")

# 4. 与 690 高频表对照
try:
    f690 = set(json.load(open(os.path.join(HERE, "freq690_words.json"), encoding="utf-8")))
    f690_hits = [(w, c) for w, c in freq.most_common() if w in f690]
    print("\n=== 真题命中的 690 高频词 TOP 20 ===")
    for w, c in f690_hits[:20]:
        print("  %-16s %d 次" % (w, c))
    print("690 表被真题命中:", len(f690_hits), "/ 666")
except FileNotFoundError:
    print("freq690_words.json 不存在")

# 5. 输出加权数据：真题词频（完整 Counter）存档
out = {w: c for w, c in freq.most_common()}
json.dump(out, open(os.path.join(HERE, "exam_word_freq.json"), "w"), ensure_ascii=False)
mine_freq = {w: c for w, c in hits}
json.dump(mine_freq, open(os.path.join(HERE, "exam_hits_456.json"), "w"), ensure_ascii=False, indent=1)
print("\n已存档: exam_word_freq.json（全部真题词频 %d 词）、exam_hits_456.json（学习词命中 %d 词）" % (len(out), len(mine_freq)))
