# -*- coding: utf-8 -*-
"""把高频考纲词的静态美式音频打成一个可分片 Range 读取的包：tts_pack/idx.json + tts_pack/hfN.bin

背景：6,600+ 个小 mp3 逐个文件不便于经 GitHub API 发布；打包成 1 个索引 + 5 个 ~19MB 分片，
页面按 idx 里的 [shard, offset, len] 用 Range 请求取单个词的音频（GitHub Pages 支持 206），
拿到后仍写入 IndexedDB 缓存，之后离线可播。词表 = dict_zh.json 里带 zk/gk/cet4/cet6/ky 标签且 tts/us 有文件者。
用法：python tools/pack_hf_tts.py
"""
import io
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DICT = os.path.normpath(os.path.join(ROOT, "..", "outputs", "单词复习", "assets", "dict", "dict_zh.json"))
OUT = os.path.join(ROOT, "tts_pack")
TTS_US = os.path.join(ROOT, "tts", "us")
TAGS = {"zk", "gk", "cet4", "cet6", "ky"}
WORD_RE = re.compile(r"^[a-z][a-z'\-]{0,39}$")
SHARD_MAX = 20 * 1024 * 1024


def main():
    os.makedirs(OUT, exist_ok=True)
    d = json.load(io.open(DICT, encoding="utf-8"))
    words = []
    seen = set()
    for it in d["list"]:
        w = str(it[0]).strip().lower()
        tags = set((it[3] if len(it) > 3 and it[3] else "").split())
        if not (tags & TAGS) or not WORD_RE.match(w) or w in seen:
            continue
        if not os.path.exists(os.path.join(TTS_US, w + ".mp3")):
            continue
        seen.add(w)
        words.append(w)
    words.sort()
    print("pack words:", len(words))

    shards = []
    buf = bytearray()
    index = {}
    shard_i = 0

    def flush():
        nonlocal buf, shard_i
        if not buf:
            return
        name = "tts_pack/hf%d.bin" % shard_i
        with io.open(os.path.join(OUT, "hf%d.bin" % shard_i), "wb") as f:
            f.write(buf)
        shards.append(name)
        print("  shard %d: %.2f MB" % (shard_i, len(buf) / 1048576.0), flush=True)
        shard_i += 1
        buf = bytearray()

    for w in words:
        data = open(os.path.join(TTS_US, w + ".mp3"), "rb").read()
        if len(buf) + len(data) > SHARD_MAX:
            flush()
        index[w] = [shard_i, len(buf), len(data)]
        buf += data
    flush()

    idx = {"v": 1, "shards": shards, "w": index}
    txt = json.dumps(idx, ensure_ascii=False, separators=(",", ":"))
    io.open(os.path.join(OUT, "idx.json"), "w", encoding="utf-8", newline="").write(txt)
    total = sum(v[2] for v in index.values())
    print("idx.json %.0f KB, shards=%d, audio=%.2f MB, words=%d" % (
        len(txt.encode("utf-8")) / 1024.0, len(shards), total / 1048576.0, len(index)))


if __name__ == "__main__":
    main()
