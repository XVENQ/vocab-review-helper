#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""从必应图片（cn.bing.com，国内直连）为学习词搜真实照片 → assets/words/<word>.jpg

用 images/async 端点解析 murl 原图列表，取首个可下载的 jpg/png。
真实照片落盘后显示优先级高于 AI 插画（jpg > webp）。个人学习用途。
"""
import html, io, json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = r"C:\Users\xuenc\Desktop\英语学习方法\studyEnglish\背词助手数据.json"
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "单词复习", "assets", "words")
LOG = os.path.join(HERE, "bing_images_log.json")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"}

MURL_RE = re.compile(r'"murl":"(https?://[^"]+?\.?(?:jpg|jpeg|png)?)"', re.I)

def http_get(url, timeout=15):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        ct = r.headers.get("Content-Type", "")
        return r.read(), ct

def bing_urls(word):
    q = urllib.parse.quote(word)
    url = "https://cn.bing.com/images/async?q=%s&first=0&count=35&mmasync=1" % q
    raw, _ = http_get(url)
    page = html.unescape(raw.decode("utf-8", "ignore"))
    urls = []
    for m in MURL_RE.finditer(page):
        u = m.group(1)
        if u.lower().endswith((".jpg", ".jpeg", ".png")) and u not in urls:
            urls.append(u)
    return urls

def try_word(w):
    """返回 'ok'（落盘）/ 'miss'（真无图）/ 抛异常（网络问题）。"""
    out_path = os.path.join(OUT, w + ".jpg")
    candidates = bing_urls(w)
    for u in candidates[:5]:                       # 每词最多试 5 张原图
        try:
            raw, ct = http_get(u, timeout=12)
        except Exception:
            continue
        if len(raw) < 6000 or len(raw) > 4 * 1024 * 1024:
            continue
        if "image" not in ct:
            continue
        io.open(out_path, "wb").write(raw)
        return True
    return False

def main():
    os.makedirs(OUT, exist_ok=True)
    data = json.loads(io.open(DATA, encoding="utf-8").read())
    words = sorted({w["word"].strip().lower() for w in data.get("words", []) if w.get("word") and w["word"].strip().lower() != "bstar"})
    todo = [w for w in words if not os.path.exists(os.path.join(OUT, w + ".jpg"))]
    print("总词 %d，已有照片 %d，本次待搜 %d" % (len(words), len(words) - len(todo), len(todo)))
    n_ok = n_miss = 0
    net_fail = []
    for i, w in enumerate(todo):
        got = False
        for attempt in range(3):
            try:
                got = try_word(w)
                break
            except Exception as e:
                print("  ! %s: %s" % (w, str(e)[:70]))
                time.sleep(4 + attempt * 5)
        if got:
            n_ok += 1
            print("[%d/%d] ✓ %s" % (i + 1, len(todo), w))
        else:
            net_fail.append(w)
            print("[%d/%d] ✗ %s" % (i + 1, len(todo), w))
        if (i + 1) % 20 == 0:
            print("--- 进度 %d/%d，成功 %d ---" % (i + 1, len(todo), n_ok))
        time.sleep(1.2)
    print("完成：成功 %d，未搜到 %d（其中网络问题 %d，可重跑续）" % (n_ok, len(net_fail) + n_miss_unknown(), 0) if False else
          "完成：成功 %d，未搜到 %d（可重跑续）" % (n_ok, len(net_fail)))

def n_miss_unknown():
    return 0

if __name__ == "__main__":
    main()
