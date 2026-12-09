# 批量生成助记：glm-4-flash，每批 8 词，断点续跑 → mn_result.json
import json, io, os, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = json.loads(io.open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "短文配图工厂", "input", "api_keys.json"), encoding="utf-8").read())["ZHIPU_API_KEY"]
todo = json.loads(io.open(os.path.join(HERE, "mn_todo.json"), encoding="utf-8").read())
RESULT = os.path.join(HERE, "mn_result.json")

done = {}
if os.path.exists(RESULT):
    try: done = json.loads(io.open(RESULT, encoding="utf-8").read())
    except Exception: done = {}
todo = [x for x in todo if x["word"] not in done]
print("待生成:", len(todo), "| 已完成:", len(done))

STYLE = '{"absolute": "ab-(脱离) + solute(解开束缚) → 不受任何限制 → 绝对的", "ambulance": "发音近似「俺不能死」→ 救护车来了不能死 → 救护车"}'
SYS = ("你是词汇记忆助教。为每个英语单词写一条中文助记，帮助中文母语者记住词义。规则："
       "1)有词根词缀的用拆解式：前缀(含义) + 词根(含义) → 联想 → 词义；"
       "2)无词根的用谐音或场景联想，自然不尬，落到词义上；"
       "3)一行，不超过40个字；4)只输出严格 JSON（{\"单词\":\"助记\"}），不要 markdown 围栏和任何其他文字。"
       "风格示例：" + STYLE)

BATCH = 8
n_ok = n_err = 0
pairs = [(todo[i:i+BATCH]) for i in range(0, len(todo), BATCH)]
for bi, batch in enumerate(pairs):
    words = "\n".join("- %s（%s）" % (x["word"], x["meaning"]) for x in batch)
    body = {"model": "glm-4-flash",
            "messages": [{"role": "user", "content": SYS + "\n\n词表：\n" + words}],
            "temperature": 0.3}
    ok = False
    for attempt in range(3):
        try:
            req = urllib.request.Request("https://open.bigmodel.cn/api/paas/v4/chat/completions",
                headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"},
                data=json.dumps(body).encode())
            r = json.loads(urllib.request.urlopen(req, timeout=120).read().decode())
            t = r["choices"][0]["message"]["content"].strip()
            t = re.sub(r"^```(json)?|```$", "", t.strip(), flags=re.M).strip() if (re := __import__("re")) else t
            obj = json.loads(t)
            got = 0
            for x in batch:
                w = x["word"]
                if w in obj and obj[w] and len(str(obj[w])) <= 80:
                    done[w] = str(obj[w]); got += 1
            n_ok += 1
            io.open(RESULT, "w", encoding="utf-8").write(json.dumps(done, ensure_ascii=False, indent=0))
            print("[%d/%d] ✓ %d/%d 词（%s）" % (bi + 1, len(pairs), got, len(batch), batch[0]["word"]))
            ok = True
            break
        except Exception as e:
            print("[%d/%d] ! %s: %s" % (bi + 1, len(pairs), batch[0]["word"] if batch else "?", str(e)[:60]))
            time.sleep(5 + attempt * 8)
    if not ok: n_err += 1
    time.sleep(0.8)
print("完成：批次成功 %d 失败 %d | 助记总数 %d" % (n_ok, n_err, len(done)))
