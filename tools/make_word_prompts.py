#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成词图任务文件 input/prompts_words.json（供配图工厂 gen.py 使用）。

每词一个 job：id=词名（输出 <word>.webp）。场景优先取 word_scenes.json 显式映射，
否则去掉后缀回退到词根场景，最后兜底抽象表达。画风从 10 种池子里按词序轮换，
避免 AI 画风千篇一律。
"""
import json, io, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = r"C:\Users\xuenc\Desktop\英语学习方法\studyEnglish\背词助手数据.json"
SCENES = os.path.join(HERE, "word_scenes.json")
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "短文配图工厂", "input", "prompts_words.json")

STYLES = [
    "soft watercolor children's book illustration, pastel colors",
    "flat vector illustration, minimal clean shapes",
    "realistic photo, natural light, shallow depth of field",
    "3d clay render, cute, soft studio light",
    "vintage oil painting, textured brushstrokes",
    "hand drawn pencil sketch, monochrome",
    "papercut collage art, layered paper",
    "pixel art, 16-bit",
    "isometric illustration, soft gradients",
    "dreamy anime style painting",
]
NEGATIVE = ("text, letters, words, watermark, signature, nsfw, extra fingers, "
            "deformed hands, distorted face, multiple heads, lowres, jpeg artifacts, blurry, cluttered")

SUFFIXES = ["ization", "fulfillment", "ability", "itive", "ically", "ation", "ition", "ement",
            "fulness", "ously", "ively", "ically", "ingly", "ings", "ness", "ment", "tion",
            "sion", "ance", "ence", "able", "ible", "ical", "ious", "ive", "ful", "less",
            "ing", "ies", "ied", "ers", "est", "er", "ed", "es", "ly", "al", "ic", "ity", "s"]

def stem_candidates(w):
    """派生词回退链：原词 → 去后缀 → 再去一层。"""
    yield w
    for suf in SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            base = w[: len(w) - len(suf)]
            yield base
            yield base + "e"
            yield base[:-1] if base.endswith("i") else base + "i"

def main():
    scenes = json.loads(io.open(SCENES, encoding="utf-8").read())
    data = json.loads(io.open(DATA, encoding="utf-8").read())
    words = sorted({w["word"].strip().lower() for w in data.get("words", []) if w.get("word") and w["word"].strip().lower() != "bstar"})

    jobs, used_scene, fallback = [], set(), []
    for i, w in enumerate(words):
        scene = None
        for cand in stem_candidates(w):
            if cand in scenes:
                scene = scenes[cand]
                break
        if scene is None:
            scene = "an artistic conceptual illustration expressing the idea of '%s', symbolic and thoughtful" % w
            fallback.append(w)
        style = STYLES[i % len(STYLES)]
        prompt = "Kids Book, KidsRedmAF, " + scene + ", " + style + ", simple background, no text"
        jobs.append({
            "id": w, "prompt": prompt, "negative": NEGATIVE,
            "width": 768, "height": 512, "seed": 1000 + i * 7,
            "zh": scene, "style": style.split(",")[0],
        })

    out = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(jobs), "width": 768, "height": 512,
        "output_dir": "assets/words", "naming": "<id>.webp",
        "jobs": jobs,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    io.open(OUT, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    print("任务生成：%d 个词 → %s" % (len(jobs), OUT))
    if fallback:
        print("其中 %d 个用抽象兜底场景：" % len(fallback))
        print("  " + " ".join(fallback))

if __name__ == "__main__":
    import time
    main()
