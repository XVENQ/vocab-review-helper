#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""批量优化词库例句：核心常用义 + 自然语境 + 中文对照。

输出 example_optimization.json，可按单词断点续跑。只生成，不改词库；
确认质量后由 apply_example_optimization.py 写回页面与数据。
"""
import argparse
import io
import json
import os
import re
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORKSPACE = os.path.dirname(ROOT)
DATA = os.path.join(ROOT, "data", "vocab.json")
KEY_FILE = os.path.join(WORKSPACE, "outputs", "短文配图工厂", "input", "api_keys.json")
RESULT = os.path.join(HERE, "example_optimization.json")

SYSTEM = """你是严谨的英语词汇教材编辑。为给定单词编写或优化例句。
硬性要求：
1. 只使用该词在现代常用英语中最常用、最核心的义项；不要为了炫技使用生僻义、古义、双关或容易歧义的用法。
2. 优先日常学习、校园、工作、生活、科技、自然等常见语境；搭配必须地道。
3. 英文句子自然、完整、易懂，通常 6—16 个词，最多 20 个词；不要生僻词堆叠。
4. 必须让目标词以正确词性自然出现。优先原形；必要时可用常见屈折形式，并在 form 字段写出实际形式。
5. 中文翻译准确、简洁，与英文逐义对应，不要漏译目标词的含义。
6. sense 字段写出例句实际使用的核心中文义项，不超过 10 个字。
7. 只输出严格 JSON 数组，不要 markdown。每项格式：
[{"word":"accept","form":"accept","sense":"接受","en":"I accept your apology.","zh":"我接受你的道歉。"}]
输入中已有例句时，优先判断并修正；合适的可以保留，但中文翻译必须准确。"""


def load_key():
    with io.open(KEY_FILE, encoding="utf-8") as f:
        return json.load(f)["ZHIPU_API_KEY"]


def clean_text(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


IRREGULAR = {
    "dive": {"dived", "dove"}, "bear": {"bore", "born"}, "beat": {"beat"},
    "blow": {"blew", "blown"}, "break": {"broke", "broken"}, "bring": {"brought"},
    "build": {"built"}, "buy": {"bought"}, "catch": {"caught"}, "choose": {"chose", "chosen"},
    "come": {"came"}, "do": {"did", "done"}, "draw": {"drew", "drawn"}, "drink": {"drank", "drunk"},
    "drive": {"drove", "driven"}, "eat": {"ate", "eaten"}, "fall": {"fell", "fallen"},
    "feel": {"felt"}, "find": {"found"}, "fly": {"flew", "flown"}, "forbid": {"forbade", "forbidden"}, "forget": {"forgot", "forgotten"},
    "get": {"got", "gotten"}, "give": {"gave", "given"}, "go": {"went", "gone"}, "grow": {"grew", "grown"},
    "have": {"had", "had"}, "hear": {"heard"}, "hide": {"hid", "hidden"}, "hold": {"held"},
    "keep": {"kept"}, "know": {"knew", "known"}, "lead": {"led"}, "learn": {"learnt", "learned"},
    "leave": {"left"}, "lose": {"lost"}, "make": {"made"}, "meet": {"met"}, "pay": {"paid"},
    "put": {"put"}, "read": {"read"}, "ride": {"rode", "ridden"}, "rise": {"rose", "risen"},
    "begin": {"began", "begun"}, "run": {"ran", "run"}, "say": {"said"}, "see": {"saw", "seen"}, "sell": {"sold"},
    "send": {"sent"}, "sing": {"sang", "sung"}, "sit": {"sat"}, "speak": {"spoke", "spoken"},
    "spend": {"spent"}, "stand": {"stood"}, "swear": {"swore", "sworn"}, "swim": {"swam", "swum"}, "take": {"took", "taken"},
    "teach": {"taught"}, "tell": {"told"}, "think": {"thought"}, "throw": {"threw", "thrown"},
    "undertake": {"undertook", "undertaken"}, "understand": {"understood"}, "wear": {"wore", "worn"}, "win": {"won"}, "write": {"wrote", "written"},
}


def word_forms(word, form):
    bases = {word.lower(), form.lower()} - {""}
    out = set(bases)
    for b in bases:
        out.update(IRREGULAR.get(b, set()))
    for b in list(bases):
        out.update({b + "s", b + "es", b + "ed", b + "d", b + "ing", b + "ly", b + "er", b + "est"})
        if b.endswith("e"):
            out.update({b[:-1] + "ing", b + "d"})
        if b.endswith("y") and len(b) > 1 and b[-2] not in "aeiou":
            out.update({b[:-1] + "ies", b[:-1] + "ied", b[:-1] + "ier", b[:-1] + "iest"})
        if len(b) >= 3 and b[-1] not in "aeiouwxy" and b[-2] in "aeiou" and b[-3] not in "aeiou":
            out.update({b + b[-1] + "ed", b + b[-1] + "ing", b + b[-1] + "er", b + b[-1] + "est"})
    return out


def validate_item(word, item):
    if not isinstance(item, dict):
        return "not-object"
    if str(item.get("word", "")).lower() != word:
        return "wrong-word"
    en, zh = clean_text(item.get("en")), clean_text(item.get("zh"))
    form, sense = clean_text(item.get("form")), clean_text(item.get("sense"))
    if not en or not zh or not form or not sense:
        return "missing-field"
    if len(en.split()) < 4 or len(en.split()) > 24:
        return "length"
    if en[-1] not in ".?!":
        return "punctuation"
    forms = word_forms(word, form)
    if not any(re.search(r"(?<![A-Za-z])" + re.escape(f) + r"(?![A-Za-z])", en, re.I) for f in forms):
        return "form-not-in-sentence"
    if "____" in en or "测试标记" in zh or "TODO" in en.upper():
        return "placeholder"
    if len(zh) > 80 or len(sense) > 12:
        return "zh-length"
    return None


def request_batch(key, batch):
    lines = []
    for w in batch:
        lines.append(json.dumps({
            "word": w["word"],
            "meaning": clean_text(w.get("meaning")),
            "current_example": clean_text(w.get("example")),
            "current_zh": clean_text(w.get("exampleZh")),
        }, ensure_ascii=False))
    body = {
        "model": "glm-4-flash",
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": "请处理以下单词：\n" + "\n".join(lines)},
        ],
        "temperature": 0.2,
    }
    req = urllib.request.Request(
        "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
    )
    with urllib.request.urlopen(req, timeout=150) as r:
        payload = json.loads(r.read().decode("utf-8"))
    text = payload["choices"][0]["message"]["content"].strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        value, _ = json.JSONDecoder().raw_decode(text)
        return value


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="仅处理前 N 个未完成词，便于试跑")
    ap.add_argument("--batch-size", type=int, default=8)
    args = ap.parse_args()

    with io.open(DATA, encoding="utf-8") as f:
        words = [w for w in json.load(f)["words"] if clean_text(w.get("meaning"))]
    done = {}
    if os.path.exists(RESULT):
        with io.open(RESULT, encoding="utf-8") as f:
            done = json.load(f)
    todo = [w for w in words if w["word"].lower() not in done]
    if args.limit:
        todo = todo[:args.limit]
    print("总计 %d | 已完成 %d | 本轮 %d" % (len(words), len(done), len(todo)), flush=True)
    if not todo:
        return

    key = load_key()
    batches = [todo[i:i + args.batch_size] for i in range(0, len(todo), args.batch_size)]

    def process_batch(bi, batch):
        last_err = ""
        for attempt in range(3):
            try:
                items = request_batch(key, batch)
                by_word = {str(x.get("word", "")).lower(): x for x in items if isinstance(x, dict)}
                accepted = {}
                for w in batch:
                    k = w["word"].lower()
                    item = by_word.get(k)
                    err = validate_item(k, item)
                    if err:
                        last_err = "%s:%s" % (k, err)
                        continue
                    accepted[k] = {
                        "word": k,
                        "form": clean_text(item["form"]),
                        "sense": clean_text(item["sense"]),
                        "en": clean_text(item["en"]),
                        "zh": clean_text(item["zh"]),
                    }
                return bi, batch, accepted, last_err, len(accepted) == len(batch)
            except Exception as e:
                last_err = str(e)[:160]
                print("[%d/%d] attempt=%d error=%s" % (bi, len(batches), attempt + 1, last_err), flush=True)
                time.sleep(3 + attempt * 5)
        return bi, batch, {}, last_err, False

    from concurrent.futures import ThreadPoolExecutor, as_completed
    failed = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(process_batch, i, b) for i, b in enumerate(batches, 1)]
        for future in as_completed(futures):
            bi, batch, accepted, last_err, ok = future.result()
            done.update(accepted)
            with io.open(RESULT, "w", encoding="utf-8") as f:
                json.dump(done, f, ensure_ascii=False, indent=1)
            print("[%d/%d] accepted=%d/%d %s" %
                  (bi, len(batches), len(accepted), len(batch), last_err), flush=True)
            if not ok:
                failed.extend(w["word"] for w in batch if w["word"].lower() not in accepted)
    print("完成：结果 %d/%d；未通过词数 %d" % (len(done), len(words), len(failed)), flush=True)
    if failed:
        print("待重试：" + " ".join(failed), flush=True)


if __name__ == "__main__":
    main()
