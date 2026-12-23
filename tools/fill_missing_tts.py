# -*- coding: utf-8 -*-
"""补齐 tts/<acc>/<word>.mp3 与 .tts_cache：只为词库里「还没有音频」的词拉有道语音。
用法：python tools/fill_missing_tts.py [--dry]
与 deploy_pages.py 的 build_tts 同一缓存键（sha1(acc|word)[:24]）与 URL 规则（type=2 us / 1 uk）。
"""
import hashlib
import io
import json
import os
import ssl
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TTS_CACHE = os.path.join(ROOT, ".tts_cache")
VOCAB = os.path.join(ROOT, "data", "vocab.json")
CTX = ssl._create_unverified_context()
DRY = "--dry" in sys.argv


def fetch(w, acc):
    url = "https://dict.youdao.com/dictvoice?audio=" + w + "&type=" + ("2" if acc == "us" else "1")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25, context=CTX) as r:
        return r.read()


def main():
    words = [x["word"].strip().lower() for x in json.load(io.open(VOCAB, encoding="utf-8"))["words"]]
    todo = []
    for acc in ("uk", "us"):
        d = os.path.join(ROOT, "tts", acc)
        os.makedirs(d, exist_ok=True)
        for w in words:
            if not os.path.exists(os.path.join(d, w + ".mp3")):
                todo.append((acc, w))
    print("待补", len(todo), "个", flush=True)
    if DRY:
        print(todo[:30])
        return
    ok = copied = 0
    fail = []
    for i, (acc, w) in enumerate(todo, 1):
        dst = os.path.join(ROOT, "tts", acc, w + ".mp3")
        key = hashlib.sha1((acc + "|" + w).encode("utf-8")).hexdigest()[:24]
        cp = os.path.join(TTS_CACHE, key + ".mp3")
        try:
            if os.path.exists(cp) and os.path.getsize(cp) > 500:
                with open(cp, "rb") as f:
                    data = f.read()
                copied += 1
            else:
                data = None
                for attempt in range(3):
                    try:
                        data = fetch(w, acc)
                        break
                    except Exception as e:
                        last = e
                        time.sleep(1.0 + attempt)
                if data is None:
                    raise last
                if len(data) <= 500:
                    raise RuntimeError("音频过小 %d B" % len(data))
                with open(cp, "wb") as f:
                    f.write(data)
                ok += 1
                time.sleep(0.12)
            with open(dst, "wb") as f:
                f.write(data)
        except Exception as e:
            fail.append("%s/%s: %s" % (acc, w, str(e)[:80]))
            print("  失败", acc, w, str(e)[:80], flush=True)
        if i % 50 == 0:
            print("  %d/%d 新拉 %d 缓存 %d 失败 %d" % (i, len(todo), ok, copied, len(fail)), flush=True)
    print("完成：新拉 %d，缓存复制 %d，失败 %d" % (ok, copied, len(fail)), flush=True)
    if fail:
        print("失败清单：")
        for x in fail:
            print(" ", x)


if __name__ == "__main__":
    main()
