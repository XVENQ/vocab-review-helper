#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""对已生成例句做独立终审；只接受通过结构校验的修订。"""
import argparse
import io
import json
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import optimize_examples as opt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUDIT = os.path.join(HERE, "example_audit.json")

SYSTEM = """你是严格的英语教材终审编辑。逐词审核给定例句，只有全部满足才判 ok：
1. 目标词词形与词性正确，确实出现在句子中；
2. 使用的是该词最常用、最核心的义项，不用生僻义、古义、双关或歧义用法；
3. 英文搭配自然、语境常见、语义准确，适合中国英语初学者；
4. 中文翻译与英文准确对应，尤其检查固定搭配不能按字面误译；
5. 句子通常 6—16 词，表达简洁。
请逐词对照，不要默认通过；只要有一个义项或搭配不自然就修订。常见陷阱：
- It is a shame that... 是“遗憾的是”，不是“羞耻的是”；
- cash a check/paycheck 是“兑现支票/工资”，不是“现金”；
- 多义词必须选最常见义项，不能用词库中靠后的生僻义；
- 中文不能只按英文单词字面直译，必须符合整句语境。
输出严格 JSON 数组，每项必须包含 word 和 ok。无误：
[{"word":"accept","ok":true}]
需要修订：
[{"word":"shame","ok":false,"form":"shame","sense":"遗憾","en":"It is a shame that you cannot come to the party.","zh":"你不能来参加聚会，真是遗憾。","reason":"原句固定搭配译法不准"}]
只输出 JSON，不要 markdown。"""


def clean(s):
    return opt.clean_text(s)


def read_json(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def request_audit(key, batch):
    generated = read_json(opt.RESULT)
    lines = []
    for w in batch:
        k = w["word"].lower()
        x = generated[k]
        lines.append(json.dumps({
            "word": k, "meaning": clean(w.get("meaning")),
            "sense": x["sense"], "en": x["en"], "zh": x["zh"],
        }, ensure_ascii=False))
    body = {
        "model": "glm-4-flash",
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": "\n".join(lines)}],
        "temperature": 0.1,
    }
    req = urllib.request.Request(
        "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
    )
    with urllib.request.urlopen(req, timeout=150) as r:
        payload = json.loads(r.read().decode("utf-8"))
    text = payload["choices"][0]["message"]["content"].strip()
    import re
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
    return json.loads(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="忽略已有终审结果，重新审核")
    args = ap.parse_args()
    data = read_json(opt.DATA)
    generated = read_json(opt.RESULT)
    words = [w for w in data["words"] if clean(w.get("meaning")) and w["word"].lower() in generated]
    done = {} if args.force else (read_json(AUDIT) if os.path.exists(AUDIT) else {})
    todo = [w for w in words if w["word"].lower() not in done]
    print("可审核 %d | 已审核 %d | 待审核 %d" % (len(words), len(done), len(todo)), flush=True)
    if not todo:
        return
    key = opt.load_key()
    batches = [todo[i:i + 6] for i in range(0, len(todo), 6)]

    def process(bi, batch):
        last = ""
        for attempt in range(3):
            try:
                items = request_audit(key, batch)
                by_word = {str(x.get("word", "")).lower(): x for x in items if isinstance(x, dict)}
                out = {}
                for w in batch:
                    k = w["word"].lower()
                    x = by_word.get(k)
                    if not isinstance(x, dict):
                        last = k + ":missing"
                        continue
                    if x.get("ok") is True:
                        out[k] = {"ok": True}
                    elif x.get("ok") is False:
                        err = opt.validate_item(k, x)
                        if err:
                            last = k + ":" + err
                            continue
                        out[k] = {"ok": False, "word": k, "form": clean(x["form"]),
                                  "sense": clean(x["sense"]), "en": clean(x["en"]),
                                  "zh": clean(x["zh"]), "reason": clean(x.get("reason"))[:120]}
                    else:
                        last = k + ":bad-ok"
                return bi, batch, out, last, len(out) == len(batch)
            except Exception as e:
                last = str(e)[:160]
                print("[audit %d/%d] attempt=%d error=%s" % (bi, len(batches), attempt + 1, last), flush=True)
                time.sleep(3 + attempt * 5)
        return bi, batch, {}, last, False

    failed = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(process, i, b) for i, b in enumerate(batches, 1)]
        for future in as_completed(futures):
            bi, batch, out, last, ok = future.result()
            done.update(out)
            with io.open(AUDIT, "w", encoding="utf-8") as f:
                json.dump(done, f, ensure_ascii=False, indent=1)
            print("[audit %d/%d] accepted=%d/%d revised=%d %s" %
                  (bi, len(batches), len(out), len(batch), sum(1 for x in out.values() if not x["ok"]), last), flush=True)
            if not ok:
                failed.extend(w["word"] for w in batch if w["word"].lower() not in out)
    print("终审完成：已审 %d/%d，待重试 %d" % (len(done), len(words), len(failed)), flush=True)
    if failed:
        print("待重试：" + " ".join(failed), flush=True)


if __name__ == "__main__":
    main()
