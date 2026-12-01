#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""第二轮词图质检（r2）：只查 AI 插画（webp 显示）的词，双项检查：
1) 语义适配；2) 图内是否出现文字/汉字/字母/数字（答案泄露）。
输出 word_image_review_r2.json。断点续跑。
"""
import base64, io, json, os, re, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = r"C:\Users\xuenc\Desktop\英语学习方法\studyEnglish\背词助手数据.json"
IMGDIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "单词复习", "assets", "words")
LOG = os.path.join(HERE, "word_image_review_r2.json")
KEYS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "短文配图工厂", "input", "api_keys.json")
URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
MODEL = "glm-4v-flash"
KEY = ""

def http_post(url, body, timeout=60):
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + KEY,
        "Content-Type": "application/json",
    }, data=json.dumps(body).encode("utf-8"), method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def ask(word, meaning, img_b64):
    prompt = (
        "这是一张英语单词记忆卡的 AI 配图。单词是「%s」，释义「%s」。"
        "请严格检查两点："
        "1) 图片是否直观表达了该单词的常见含义（如果画面抽象无关、只是文字截图、或表达的是其他含义，判不合格）；"
        "2) 图片中是否出现任何文字、汉字、字母、数字、水印或标识（出现任何文字即判不合格——会泄露答案干扰记忆）。"
        "只输出 JSON，不要其他内容：{\"fit\": 适配度0到100整数, \"ok\": true或false, \"reason\": \"不超过20字中文原因\"}"
    ) % (word, meaning[:40])
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + img_b64}},
            {"type": "text", "text": prompt},
        ]}],
        "temperature": 0.1,
    }
    resp = http_post(URL, body)
    text = resp["choices"][0]["message"]["content"]
    m = re.search(r"\{[^}]*\}", text, re.S)
    if not m:
        raise ValueError("无法解析回答: " + text[:80])
    d = json.loads(m.group(0))
    return {"fit": int(d.get("fit", 0)), "ok": bool(d.get("ok")), "reason": str(d.get("reason", ""))[:40]}

def main():
    global KEY
    KEY = json.loads(io.open(KEYS, encoding="utf-8").read())["ZHIPU_API_KEY"]
    data = json.loads(io.open(DATA, encoding="utf-8").read())
    meanings = {}
    for w in data["words"]:
        if w.get("word"):
            meanings[w["word"].strip().lower()] = (w.get("meaning") or "").strip()
    words = [w for w in sorted(meanings) if w != "bstar"
             and os.path.exists(os.path.join(IMGDIR, w + ".webp"))]   # 只查 AI 插画词
    log = {}
    if os.path.exists(LOG):
        log = json.loads(io.open(LOG, encoding="utf-8").read())
    todo = [w for w in words if w not in log]
    print("AI 插画词 %d，已评 %d，本次待评 %d" % (len(words), len(log), len(todo)))
    n_pass = n_bad = n_err = 0
    for i, w in enumerate(todo):
        try:
            raw = io.open(os.path.join(IMGDIR, w + ".webp"), "rb").read()
            r = ask(w, meanings[w], base64.b64encode(raw).decode())
            log[w] = r
            if r["ok"]:
                n_pass += 1
            else:
                n_bad += 1
                print("[%d/%d] ✗ %s (%d) %s" % (i + 1, len(todo), w, r["fit"], r["reason"]))
        except Exception as e:
            n_err += 1
            print("[%d/%d] ! %s: %s" % (i + 1, len(todo), w, str(e)[:70]))
            time.sleep(3)
        if (i + 1) % 15 == 0:
            io.open(LOG, "w", encoding="utf-8").write(json.dumps(log, ensure_ascii=False, indent=1))
            print("--- 进度 %d/%d 合格 %d 不合格 %d 失败 %d ---" % (i + 1, len(todo), n_pass, n_bad, n_err))
        time.sleep(1.0)
    io.open(LOG, "w", encoding="utf-8").write(json.dumps(log, ensure_ascii=False, indent=1))
    bad = sorted(w for w in todo if w in log and not log[w]["ok"])
    print("完成：合格 %d，不合格 %d，失败 %d（重跑自动补）" % (n_pass, n_bad, n_err))
    print("不合格清单：")
    print(" ".join(bad))

if __name__ == "__main__":
    main()
