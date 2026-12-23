#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""为没有助记的词生成中文助记，断点续跑。只生成，不改页面。"""
import io
import json
import os
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
APP = os.path.join(os.path.dirname(ROOT), "outputs", "单词复习", "背词助手.html")
DATA = os.path.join(ROOT, "data", "vocab.json")
KEY_FILE = os.path.join(os.path.dirname(ROOT), "outputs", "短文配图工厂", "input", "api_keys.json")
RESULT = os.path.join(HERE, "missing_mnemonics.json")

SYSTEM = """给每个单词写一条“搭配型助记”，不是词典解释。
格式：1—2 个最常用、最自然的英文短语 + 中文意思，再用“→”点出核心词义。
示例：
school：go to school 上学；school bag 书包 → 学校
health：good health 身体健康；health care 医疗保健 → 健康
company：work for a company 在公司工作；a large company 一家大公司 → 公司
要求：
- 短语必须真实常用，优先日常、校园、工作语境；
- 不要词根拆解，不要逐字母拆汉字，不要谐音，不要编故事；
- 不要只重复中文释义；
- 每条 20—55 个汉字；
- 只输出严格 JSON 对象，键为小写单词，值必须是字符串（不能是嵌套对象），不要 markdown。"""


def clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def read_json(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def load_key():
    return read_json(KEY_FILE)["ZHIPU_API_KEY"]


def first_sense(meaning):
    s = re.sub(r"^[a-z]{1,6}\.\s*", "", str(meaning or "").strip(), flags=re.I)
    s = re.split(r"[；;,，。（(]", s)[0].strip()
    return s.rstrip("的地")


def flatten(v, meaning):
    """兼容模型按词性返回的嵌套对象，压平成一条搭配型助记。"""
    if isinstance(v, dict):
        parts = [clean(x) for x in v.values() if isinstance(x, str) and clean(x)]
        if not parts:
            return ""
        v = "；".join(parts[:2])
    if not isinstance(v, str):
        return ""
    v = clean(v)
    if v and "→" not in v:
        v += " → " + first_sense(meaning)
    return v


def valid(word, mn):
    if not isinstance(mn, str) or not mn.strip():
        return "not-string"
    mn = clean(mn)
    if len(mn) < 6 or len(mn) > 90:
        return "length"
    if not re.search(r"[\u4e00-\u9fa5]", mn):
        return "no-chinese"
    if not re.search(r"[A-Za-z]{2,}", mn):
        return "no-english-phrase"
    if "\n" in mn or "TODO" in mn.upper() or "测试标记" in mn or "??" in mn:
        return "bad-token"
    if re.search(r"像[‘'\"“]|字母|谐音|如画|如阳光|如影随形|密密麻麻|力量大|情深|赞！", mn):
        return "weak-pattern"
    low = re.sub(r"[\s\-—:：,，。.;；()（）]+", "", mn.lower())
    if low == word.lower():
        return "just-word"
    return None


def request_batch(key, batch):
    lines = []
    for w in batch:
        lines.append("- %s（%s）｜例句：%s" % (
            w["word"].lower(), clean(w.get("meaning")), clean(w.get("example"))))
    user = ("请为下面每个单词各写一条中文助记。逐词处理，不要遗漏；"
            "只返回一个 JSON 对象，键是小写单词，值是助记，不要返回输入内容。\n\n" + "\n".join(lines))
    body = {
        "model": os.environ.get("MN_MODEL", "glm-4-flash"),
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": user}],
        "temperature": 0.35,
    }
    req = urllib.request.Request(
        "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
    )
    with urllib.request.urlopen(req, timeout=240) as r:
        payload = json.loads(r.read().decode("utf-8"))
    text = payload["choices"][0]["message"]["content"].strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        value, _ = json.JSONDecoder().raw_decode(text)
        return value


def main():
    html = io.open(APP, encoding="utf-8").read()
    m = re.search(r"const HINT_MN = (\{.*?\});\n", html, re.S)
    if not m:
        raise SystemExit("找不到 HINT_MN")
    hint = json.loads(m.group(1))
    words = [w for w in read_json(DATA)["words"] if clean(w.get("meaning"))]
    # 以词条自身的 mn 字段为准：空 mn 的词才需要生成（页面 HINT_MN 的旧兜底不算已有助记）
    done = read_json(RESULT) if os.path.exists(RESULT) else {}
    todo = [w for w in words if not clean(w.get("mn")) and w["word"].lower() not in done]
    print("有效词 %d | 词条已有mn %d | 生成档已有 %d | 待生成 %d" %
          (len(words), len([w for w in words if clean(w.get("mn"))]), len(done), len(todo)), flush=True)
    if not todo:
        return
    key = load_key()
    batches = [todo[i:i + 8] for i in range(0, len(todo), 8)]

    def process(bi, batch):
        err = ""
        for attempt in range(4):
            try:
                obj = request_batch(key, batch)
                got = {}
                for w in batch:
                    k = w["word"].lower()
                    v = (obj.get(k) or obj.get(w["word"])) if isinstance(obj, dict) else None
                    v = flatten(v, w.get("meaning"))
                    e = valid(k, v)
                    if e:
                        err = "%s:%s" % (k, e)
                        continue
                    got[k] = v
                return bi, batch, got, err, len(got) == len(batch)
            except Exception as e:
                err = str(e)[:160]
                print("[%d/%d] attempt=%d error=%s" % (bi, len(batches), attempt + 1, err), flush=True)
                time.sleep(6 + attempt * 6)
        return bi, batch, {}, err, False

    failed = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        futs = [pool.submit(process, i, b) for i, b in enumerate(batches, 1)]
        for f in as_completed(futs):
            bi, batch, got, err, ok = f.result()
            done.update(got)
            with io.open(RESULT, "w", encoding="utf-8") as fh:
                json.dump(done, fh, ensure_ascii=False, indent=1)
            print("[%d/%d] got=%d/%d %s" % (bi, len(batches), len(got), len(batch), err), flush=True)
            if not ok:
                failed.extend(w["word"] for w in batch if w["word"].lower() not in got)
    print("完成：%d 条；未通过 %d" % (len(done), len(failed)), flush=True)
    if failed:
        print("待重试：" + " ".join(failed), flush=True)


if __name__ == "__main__":
    main()
