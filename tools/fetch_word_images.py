#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""从 Wikimedia Commons 为学习词抓取配图 → assets/words/<word>.jpg

策略：Commons File 命名空间搜索词本身，选第一张合规图（位图、≥500px、比例正常），
下载 640px 缩略图，PIL 统一压到 ≤480px 宽的 jpg。抽象词命中率低是预期行为，
缺失部分留给 AI 补充管线。礼貌限速 0.4s/词。
"""
import io, json, os, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = r"C:\Users\xuenc\Desktop\英语学习方法\studyEnglish\背词助手数据.json"
OUT = os.path.join(os.path.dirname(ROOT), "outputs", "单词复习", "assets", "words")
LOG = os.path.join(ROOT, "tools", "word_images_log.json")
UA = {"User-Agent": "VocabReviewHelper/1.0 (personal vocabulary study; contact xuencjs@outlook.com)"}

def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def api_search(word):
    """Commons File 命名空间搜索，返回合规缩略图 URL 或 None。"""
    params = {
        "action": "query", "generator": "search",
        "gsrsearch": "filetype:bitmap " + word,
        "gsrnamespace": "6", "gsrlimit": "6",
        "prop": "imageinfo", "iiprop": "url|size|mime",
        "iiurlwidth": "640", "format": "json",
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    try:
        j = json.loads(http_get(url).decode("utf-8"))
    except Exception as e:
        print("  api err:", e)
        return None
    pages = (j.get("query") or {}).get("pages") or {}
    items = sorted(pages.values(), key=lambda p: p.get("index", 99))
    for p in items:
        infos = p.get("imageinfo") or []
        if not infos:
            continue
        ii = infos[0]
        if ii.get("mime") != "image/jpeg":        # 只要 jpg：缩略图本身就是已缩放的 jpg，无需本地处理
            continue
        w = ii.get("width") or 0
        h = ii.get("height") or 0
        if w < 500 or h < 300:
            continue
        if h and not (0.45 <= w / h <= 2.6):      # 比例异常（长图/条图）跳过
            continue
        return ii.get("thumburl") or ii.get("url")
    return None

def main():
    os.makedirs(OUT, exist_ok=True)
    data = json.loads(io.open(DATA, encoding="utf-8").read())
    words = sorted({w["word"].strip().lower() for w in data.get("words", []) if w.get("word")})
    words = [w for w in words if w != "bstar"]
    log = {"done": {}, "ok": [], "miss": []}
    if os.path.exists(LOG):
        log = json.loads(io.open(LOG, encoding="utf-8").read())
    done = set(log.get("done", {}))
    todo = [w for w in words if w not in done]
    print("总词 %d，已处理 %d，本次待抓 %d" % (len(words), len(done), len(todo)))
    n_ok = n_miss = 0
    for i, w in enumerate(todo):
        out_path = os.path.join(OUT, w + ".jpg")
        try:
            url = api_search(w)
            if url:
                raw = http_get(url, timeout=30)
                io.open(out_path, "wb").write(raw)
                log["done"][w] = "commons"
                log["ok"].append(w)
                n_ok += 1
                print("[%d/%d] ✓ %s" % (i + 1, len(todo), w))
            else:
                log["done"][w] = "miss"
                log["miss"].append(w)
                n_miss += 1
                print("[%d/%d] ✗ %s (无合规图)" % (i + 1, len(todo), w))
        except Exception as e:
            print("[%d/%d] ! %s: %s" % (i + 1, len(todo), w, e))
            time.sleep(2)
        if (i + 1) % 20 == 0:
            io.open(LOG, "w", encoding="utf-8").write(json.dumps(log, ensure_ascii=False, indent=1))
        time.sleep(0.4)
    io.open(LOG, "w", encoding="utf-8").write(json.dumps(log, ensure_ascii=False, indent=1))
    print("完成：成功 %d，未命中 %d" % (n_ok, n_miss))

if __name__ == "__main__":
    main()
