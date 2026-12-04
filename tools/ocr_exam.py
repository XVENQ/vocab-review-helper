# 批量转录：glm-4v-flash 逐块转录试卷照片（断点续跑：已有 txt 跳过）
import base64, json, os, time, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = json.loads(open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "短文配图工厂", "input", "api_keys.json"), encoding="utf-8").read())["ZHIPU_API_KEY"]

SHRUNK = os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "单词复习", "exam_ocr", "shrunk")
TEXT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "单词复习", "exam_ocr", "text")
os.makedirs(TEXT, exist_ok=True)
PROMPT = ("Transcribe ALL English text on this exam paper photo verbatim, word for word "
          "(passage sentences, questions, options A/B/C/D). Ignore Chinese. Output only the English transcription.")
URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"

blocks = sorted(f for f in os.listdir(SHRUNK) if f.endswith(".jpg"))
todo = [b for b in blocks if not os.path.exists(os.path.join(TEXT, b[:-4] + ".txt"))]
print("总块数 %d，已完成 %d，待转录 %d" % (len(blocks), len(blocks) - len(todo), len(todo)))

n_ok = n_err = 0
for i, b in enumerate(todo):
    img = base64.b64encode(open(os.path.join(SHRUNK, b), "rb").read()).decode()
    body = {"model": "glm-4v-flash", "messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + img}},
        {"type": "text", "text": PROMPT}]}], "temperature": 0.1}
    ok = False
    for attempt in range(3):
        try:
            req = urllib.request.Request(URL, headers={"Authorization": "Bearer " + KEY,
                "Content-Type": "application/json"}, data=json.dumps(body).encode())
            r = json.loads(urllib.request.urlopen(req, timeout=180).read().decode())
            t = r["choices"][0]["message"]["content"].strip()
            open(os.path.join(TEXT, b[:-4] + ".txt"), "w", encoding="utf-8").write(t)
            n_ok += 1
            ok = True
            print("[%d/%d] ✓ %s (%d 字符)" % (i + 1, len(todo), b[:-4], len(t)))
            break
        except Exception as e:
            print("[%d/%d] ! %s: %s" % (i + 1, len(todo), b[:-4], str(e)[:70]))
            time.sleep(5 + attempt * 8)
    if not ok:
        n_err += 1
    time.sleep(1.0)
print("完成：成功 %d，失败 %d（重跑自动续）" % (n_ok, n_err))
