# -*- coding: utf-8 -*-
"""给扩展词库里的「高频/考纲词」补齐静态美式发音（tts/us/<word>.mp3）。

范围：ECDICT 扩展词库中带 中考(gk/zk)、高考、四级(cet4)、六级(cet6)、考研(ky) 任一标签的词，
    且当前 tts/us 里还没有的词；只生成美式（应用只用美式），Youdao dictvoice type=2。
用法：python tools/fill_extra_tts.py [--dry]
"""
import concurrent.futures as cf
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                      # 背词助手/
DICT = os.path.normpath(os.path.join(ROOT, "..", "outputs", "单词复习", "assets", "dict", "dict_zh.json"))
OUT_DIR = os.path.join(ROOT, "tts", "us")
LOG_DIR = os.path.join(ROOT, "backups", "extra_hf_tts_20261227")
TAGS = {"zk", "gk", "cet4", "cet6", "ky"}
WORD_RE = re.compile(r"^[a-z][a-z'\-]{0,39}$")


def fetch(word):
    url = "https://dict.youdao.com/dictvoice?audio=" + urllib.parse.quote(word) + "&type=2"
    last = ""
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                "Referer": "https://dict.youdao.com/"})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = r.read()
                ct = r.headers.get("Content-Type", "")
            # 少数高频词有道美音直接回 WAV（RIFF/WAVE，约 100KB）；浏览器 <audio> 可按内容识别播放，一并收下
            ok_magic = (data[:3] == b"ID3" or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")
                        or (data[:4] == b"RIFF" and data[8:12] == b"WAVE"))
            if len(data) > 800 and ok_magic and "audio" in ct:
                return data
            last = "bad(%d %s)" % (len(data), ct[:20])
        except Exception as e:
            last = str(e)[:80]
        time.sleep(0.4 + attempt * 0.6)
    raise RuntimeError("fail %s: %s" % (word, last))


def main():
    dry = "--dry" in sys.argv
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(LOG_DIR, exist_ok=True)
    d = json.load(io.open(DICT, encoding="utf-8"))
    lst = d["list"]
    have = set(os.path.splitext(f)[0] for f in os.listdir(OUT_DIR) if f.endswith(".mp3"))
    todo, skipped = [], 0
    seen = set()
    for it in lst:
        w = str(it[0]).strip().lower()
        tags = set((it[3] if len(it) > 3 else "" or "").split())
        if not (tags & TAGS):
            continue
        if not WORD_RE.match(w):
            skipped += 1
            continue
        if w in have or w in seen:
            continue
        seen.add(w)
        todo.append((w, " ".join(sorted(tags & TAGS))))
    print("candidates", len(todo), "invalid/dup skipped", skipped, "have", len(have), flush=True)
    if dry:
        print("first 30:", [w for w, _ in todo[:30]])
        return

    t0 = time.time()
    added, failed = [], []

    def work(item):
        w, tg = item
        try:
            data = fetch(w)
            with open(os.path.join(OUT_DIR, w + ".mp3"), "wb") as f:
                f.write(data)
            return (w, tg, len(data))
        except Exception as e:
            return (w, tg, -1, str(e))

    done = 0
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(work, it) for it in todo]
        for fut in cf.as_completed(futs):
            r = fut.result()
            done += 1
            if r[2] > 0:
                added.append((r[0], r[1], r[2]))
            else:
                failed.append((r[0], r[1], r[3]))
            if done % 250 == 0 or done == len(todo):
                print("progress %d/%d ok=%d fail=%d %.0fs" % (done, len(todo), len(added), len(failed), time.time() - t0), flush=True)

    added.sort()
    report = {"generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"), "total": len(added), "failed": failed,
              "bytes": sum(x[2] for x in added), "words": [[w, tg] for w, tg, _ in added]}
    io.open(os.path.join(LOG_DIR, "added.json"), "w", encoding="utf-8").write(json.dumps(report, ensure_ascii=False, indent=1))
    print("DONE added=%d failed=%d bytes=%d (%.1f MB) in %.0fs" % (
        len(added), len(failed), report["bytes"], report["bytes"] / 1048576.0, time.time() - t0), flush=True)
    if failed:
        print("failed sample:", [x[0] for x in failed[:30]], flush=True)


if __name__ == "__main__":
    main()
