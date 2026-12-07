# 导入真题高频词（>=5次）：BUILTIN 释义 + 音标 + 真题原句做例句
import json, io, os, re, time

HERE = os.path.dirname(os.path.abspath(__file__))
HTML = r"C:\Users\xuenc\Desktop\wokBuddy\outputs\单词复习\背词助手.html"
DATA = r"C:\Users\xuenc\Desktop\英语学习方法\studyEnglish\背词助手数据.json"
REPO_DATA = r"C:\Users\xuenc\Desktop\wokBuddy\背词助手\data\vocab.json"
TEXT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "单词复习", "exam_ocr", "text")
THRESH = 5

# 1. 候选：真题新词候选中 freq >= THRESH
neww = json.loads(io.open(os.path.join(HERE, "exam_new_words.json"), encoding="utf-8").read())
freq_all = json.loads(io.open(os.path.join(HERE, "exam_word_freq.json"), encoding="utf-8").read())
cands = [(w, c) for w, c in neww if c >= THRESH]
print("候选（>=5次、不在456表、已滤结构词）:", len(cands))

# 2. BUILTIN / PHONETIC 提取
raw = io.open(HTML, encoding="utf-8").read()
def grab_const(name):
    m = re.search(r"const " + name + r"\s*=\s*(\{.*?\});\n", raw, re.S)
    return json.loads(m.group(1)) if m else {}
BUILTIN = grab_const("BUILTIN")
PHONETIC = grab_const("PHONETIC")
print("BUILTIN", len(BUILTIN), "条 | PHONETIC", len(PHONETIC), "条")

# 3. 真题原句索引：合并转录文本 → 分句
texts = []
for f in sorted(os.listdir(TEXT)):
    if f.endswith(".txt") and not re.match(r"^p\d+\.txt$", f):
        texts.append(io.open(os.path.join(TEXT, f), encoding="utf-8").read())
full = " ".join(texts).replace("\n", " ")
sents = [s.strip() for s in re.split(r"(?<=[.?!])\s+", full) if len(s) >= 25 and s.count(" ") >= 4]

def find_sent(word):
    for c in (word, word + "s", word + "es", word + "ed", word + "d", word + "ing"):
        pat = re.compile(r"\b" + re.escape(c) + r"\b", re.I)
        for s in sents:
            if pat.search(s):
                return s.strip()
    return None

# 4. 生成词条
data = json.loads(io.open(DATA, encoding="utf-8").read())
existing = {w.get("word", "").strip().lower() for w in data["words"]}
max_id = max([w.get("id", 0) for w in data["words"] if isinstance(w.get("id"), int)] or [0])
deleted_ids = [t.get("id", 0) for t in (data.get("deleted") or []) if isinstance(t.get("id"), int)]
nid = max([max_id] + deleted_ids + [0])
today = time.strftime("%Y-%m-%d")
mt = int(time.time() * 1000)

added, skipped_nobuiltin = [], []
for w, c in cands:
    if w in existing:
        continue
    meaning = BUILTIN.get(w)
    if not meaning:
        skipped_nobuiltin.append(w)
        continue
    nid += 1
    entry = {
        "id": nid, "word": w, "meaning": meaning,
        "phonetic": PHONETIC.get(w, ""),
        "batch": "真题高频", "added": today,
        "step": 0, "nextDate": today, "lapse": 0,
        "needMean": False, "timeMs": 0, "mt": mt,
    }
    sent = find_sent(w)
    if sent:
        entry["example"] = sent
        entry["source"] = "exam"          # 标记例句来自真题原文
    data["words"].append(entry)
    added.append((w, c, bool(sent)))

print("实际导入:", len(added), "| 无释义跳过:", len(skipped_nobuiltin), skipped_nobuiltin[:10])
print("带真题原句例句:", sum(1 for _, _, s in added if s))

# 5. 写回两处数据文件
payload = json.dumps(data, ensure_ascii=False)
io.open(DATA, "w", encoding="utf-8").write(payload)
io.open(REPO_DATA, "w", encoding="utf-8").write(payload)
print("已写回: 背词助手数据.json + repo data/vocab.json | 总词条:", len(data["words"]))
print("导入清单:", " ".join("%s(%d)" % (w, c) for w, c, s in added))
