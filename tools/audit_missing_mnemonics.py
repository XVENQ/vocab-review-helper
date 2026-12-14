#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""终审助记：重点查编造词根、只重复释义、谐音跑偏。"""
import argparse
import io
import json
import os
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import gen_missing_mnemonics as gen

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIT = os.path.join(HERE, "missing_mnemonics_audit.json")

SYSTEM = """你是严格的英语教材审稿人。逐条审核“搭配型助记”，只有四项都过才判 ok：
1. 英文短语必须真实、常用、搭配自然，不能生造；
2. 中文翻译必须准确；
3. 箭头后的核心词义必须与单词最常用义一致；
4. 不能只是把中文释义重复一遍，要给出可回忆的语境。
每条应为“英文短语 + 中文 → 词义”。若短语生硬、翻译错误或词义跑偏，判错并给出修订。
输出严格 JSON 数组，每项含 word 与 ok；错误项给修订后的 mn：
[{"word":"school","ok":true},{"word":"tree","ok":false,"mn":"plant a tree 种树；climb a tree 爬树 → 树","reason":"原短语不自然"}]
只输出 JSON，不要 markdown。"""


def read_json(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def request_audit(key, batch):
    result = read_json(gen.RESULT)
    payload = [{"word": w["word"].lower(), "meaning": gen.clean(w.get("meaning")),
                "mnemonic": result[w["word"].lower()]} for w in batch]
    body = {
        "model": "glm-4-flash",
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": "\n".join(json.dumps(x, ensure_ascii=False) for x in payload)}],
        "temperature": 0.1,
    }
    req = urllib.request.Request(
        "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
    )
    with urllib.request.urlopen(req, timeout=150) as r:
        data = json.loads(r.read().decode("utf-8"))
    text = data["choices"][0]["message"]["content"].strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        value, _ = json.JSONDecoder().raw_decode(text)
        return value


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    result = read_json(gen.RESULT)
    data = read_json(gen.DATA)
    words = [w for w in data["words"] if gen.clean(w.get("meaning")) and w["word"].lower() in result]
    done = {} if args.force else (read_json(AUDIT) if os.path.exists(AUDIT) else {})
    todo = [w for w in words if w["word"].lower() not in done]
    print("待审 %d | 已审 %d" % (len(todo), len(done)), flush=True)
    if not todo:
        return
    key = gen.load_key()
    batches = [todo[i:i + 8] for i in range(0, len(todo), 8)]

    def process(bi, batch):
        err = ""
        for attempt in range(3):
            try:
                items = request_audit(key, batch)
                by = {str(x.get("word", "")).lower(): x for x in items if isinstance(x, dict)}
                out = {}
                for w in batch:
                    k = w["word"].lower()
                    x = by.get(k)
                    if not isinstance(x, dict):
                        err = k + ":missing"
                        continue
                    if x.get("ok") is True:
                        out[k] = {"ok": True}
                    elif x.get("ok") is False:
                        e = gen.valid(k, x.get("mn"))
                        if e:
                            err = k + ":" + e
                            continue
                        out[k] = {"ok": False, "word": k, "mn": gen.clean(x["mn"]),
                                  "reason": gen.clean(x.get("reason"))[:100]}
                    else:
                        err = k + ":bad-ok"
                return bi, batch, out, err, len(out) == len(batch)
            except Exception as e:
                err = str(e)[:150]
                print("[audit %d/%d] attempt=%d error=%s" % (bi, len(batches), attempt + 1, err), flush=True)
                time.sleep(3 + attempt * 5)
        return bi, batch, {}, err, False

    failed = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        futs = [pool.submit(process, i, b) for i, b in enumerate(batches, 1)]
        for f in as_completed(futs):
            bi, batch, out, err, ok = f.result()
            done.update(out)
            with io.open(AUDIT, "w", encoding="utf-8") as fh:
                json.dump(done, fh, ensure_ascii=False, indent=1)
            print("[audit %d/%d] got=%d/%d revised=%d %s" %
                  (bi, len(batches), len(out), len(batch), sum(1 for v in out.values() if not v["ok"]), err), flush=True)
            if not ok:
                failed.extend(w["word"] for w in batch if w["word"].lower() not in out)
    print("终审完成：%d 条；待重试 %d" % (len(done), len(failed)), flush=True)
    if failed:
        print("待重试：" + " ".join(failed), flush=True)


if __name__ == "__main__":
    main()
