# 顽固失败词逐词兜底：每次请求只求一个词，容错解析
import json, io, os, re, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = json.loads(io.open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "短文配图工厂", "input", "api_keys.json"), encoding="utf-8").read())["ZHIPU_API_KEY"]
left = json.loads(io.open(os.path.join(HERE, "mn_left.json"), encoding="utf-8").read())
RESULT = os.path.join(HERE, "mn_result.json")
done = json.loads(io.open(RESULT, encoding="utf-8").read())
SYS = ("为英语单词写一条中文助记（帮中文母语者记词义）。有词根用拆解式：前缀(含义)+词根(含义)→联想→词义；"
       "无词根用谐音或场景联想，自然不尬。一行不超过40字，只输出这一句助记，不要任何其他文字。")
n_ok = n_err = 0
for i, x in enumerate(left):
    w, meaning = x["word"], x["meaning"]
    ok = False
    for attempt in range(3):
        try:
            body = {"model": "glm-4-flash",
                    "messages": [{"role": "user", "content": SYS + "\n\n单词：" + w + "（" + meaning + "）"}],
                    "temperature": 0.3}
            req = urllib.request.Request("https://open.bigmodel.cn/api/paas/v4/chat/completions",
                headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"},
                data=json.dumps(body).encode())
            r = json.loads(urllib.request.urlopen(req, timeout=90).read().decode())
            t = r["choices"][0]["message"]["content"].strip()
            t = re.sub(r"^[\"\s]+|[\"\s]+$", "", t)
            if 4 <= len(t) <= 90:
                done[w] = t; n_ok += 1; ok = True
                print("[%d/%d] ✓ %s: %s" % (i + 1, len(left), w, t[:40]))
                break
            print("[%d/%d] ! %s 长度异常 %d" % (i + 1, len(left), w, len(t)))
        except Exception as e:
            print("[%d/%d] ! %s: %s" % (i + 1, len(left), w, str(e)[:50]))
            time.sleep(4 + attempt * 6)
    if not ok: n_err += 1
    if (i + 1) % 10 == 0:
        io.open(RESULT, "w", encoding="utf-8").write(json.dumps(done, ensure_ascii=False, indent=0))
    time.sleep(0.6)
io.open(RESULT, "w", encoding="utf-8").write(json.dumps(done, ensure_ascii=False, indent=0))
print("完成：成功 %d 失败 %d | 助记总数 %d" % (n_ok, n_err, len(done)))
