# 修复管线：删除不合格词图 → AI webp 顶替 → 剩余列入智谱补画清单
import os, json, io, shutil

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(BASE, "..", "outputs", "单词复习", "assets", "words")
OUTWORDS = os.path.join(BASE, "..", "outputs", "短文配图工厂", "output_words")
REVIEW = os.path.join(BASE, "tools", "word_image_review.json")
PW = os.path.join(BASE, "..", "outputs", "短文配图工厂", "input", "prompts_words.json")

review = json.loads(io.open(REVIEW, encoding="utf-8").read())
flagged = sorted(w for w, r in review.items() if not r.get("ok", True))
print("不合格词:", len(flagged))

deleted, promoted, zhipu_todo = [], [], []
for w in flagged:
    jpg = os.path.join(ASSETS, w + ".jpg")
    if os.path.exists(jpg):
        os.remove(jpg)
        deleted.append(w)
    webp_dst = os.path.join(ASSETS, w + ".webp")
    webp_src = os.path.join(OUTWORDS, w + ".webp")
    if os.path.exists(webp_dst):
        continue                                  # AI 图已在顶替
    if os.path.exists(webp_src):
        shutil.copyfile(webp_src, webp_dst)
        promoted.append(w)
    else:
        zhipu_todo.append(w)

print("删除坏图:", len(deleted))
print("AI 图顶替:", len(promoted))
print("需智谱补画:", len(zhipu_todo), "→", " ".join(zhipu_todo))

if zhipu_todo:
    src = json.loads(io.open(PW, encoding="utf-8").read())
    want = set(zhipu_todo)
    jobs = [j for j in src["jobs"] if j["id"] in want]
    out = dict(src); out["jobs"] = jobs; out["count"] = len(jobs)
    p = os.path.join(os.path.dirname(PW), "prompts_words_fix.json")
    io.open(p, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    print("补画任务表:", p)
