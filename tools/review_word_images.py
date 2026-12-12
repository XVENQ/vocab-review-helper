#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""用智谱 glm-4v-flash（免费视觉模型）逐张评估词图与单词的语义适配度。

输出 tools/word_image_review.json：{word: {fit: 0-100, ok: bool, reason: str}}
支持断点续跑；网络/API 失败的词标 error 不写结果，重跑自动补。
"""
import base64, io, json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = r"C:\Users\xuenc\Desktop\英语学习方法\studyEnglish\背词助手数据.json"
IMGDIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "单词复习", "assets", "words")
LOG = os.path.join(HERE, "word_image_review.json")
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
        "这是一张英语单词记忆卡的配图。单词是「%s」，释义「%s」。"
        "请判断这张图是否能帮助中国学习者联想并记住这个单词的常见含义。"
        "注意：如果图片里主要是文字/截图/文件列表而非直观画面，判不合格；"
        "如果图片表达的是该词的其他无关含义（多义词错配），判不合格。"
        "只输出 JSON，不要其他内容：{\"fit\": 适配度0到100的整数, \"ok\": true或false, \"reason\": \"不超过20字的中文原因\"}"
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
    words = sorted(meanings)
    words = [w for w in words if w != "bstar"]
    log = {}
    if os.path.exists(LOG):
        log = json.loads(io.open(LOG, encoding="utf-8").read())
    todo = [w for w in words if w not in log]
    print("总词 %d，已评 %d，本次待评 %d" % (len(words), len(log), len(todo)))
    n_pass = n_bad = n_err = 0
    for i, w in enumerate(todo):
        path = None
        for ext in (".webp", ".jpg"):   # webp 优先：新版 AI 图，旧 jpg 是必应抓图时代的产物
            p = os.path.join(IMGDIR, w + ext)
            if os.path.exists(p):
                path = p
                break
        if not path:
            log[w] = {"fit": 0, "ok": False, "reason": "无图"}
            n_bad += 1
            continue
        try:
            raw = io.open(path, "rb").read()
            b64 = base64.b64encode(raw).decode()
            r = ask(w, meanings[w], b64)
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
    bad = [w for w in todo if w in log and not log[w]["ok"]]
    print("完成：合格 %d，不合格 %d，调用失败 %d（重跑自动补）" % (n_pass, n_bad, n_err))
    print("不合格清单：")
    print(" ".join(sorted(bad)))

import re

if __name__ == "__main__":
    main()
