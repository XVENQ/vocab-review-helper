# -*- coding: utf-8 -*-
"""Build per-sense bilingual examples for the 818 personal vocabulary words.

Input:
  backups/sense_examples_20261228/youdao_cache.json  (cache fetched from Youdao jsonapi)
  data/vocab.json
  tools/sense_example_overrides.json (optional manual fixes keyed by word + sense text)

Output:
  data/sense_examples.json
  backups/sense_examples_20261228/audit.tsv
"""
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "backups", "sense_examples_20261228", "youdao_cache.json")
VOCAB = os.path.join(ROOT, "data", "vocab.json")
OVERRIDES = os.path.join(ROOT, "tools", "sense_example_overrides.json")
OUT = os.path.join(ROOT, "data", "sense_examples.json")
AUDIT = os.path.join(ROOT, "backups", "sense_examples_20261228", "audit.tsv")


def read_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def parse_senses(meaning):
    """Mirror dictParseSenses() in 背词助手.html."""
    out = []
    for raw in re.split(r"[；;]", meaning or ""):
        seg = raw.strip()
        if not seg:
            continue
        note = ""
        m0 = re.match(r"^[（(]([^）)]{1,24})[）)]\s*", seg)
        if m0 and len(m0.group(0)) < len(seg):
            note = m0.group(1)
            seg = seg[len(m0.group(0)):].strip()
        m = re.match(r"^((?:[a-z]{1,5}\.)+\s*)", seg, re.I)
        pos = ""
        if m:
            pos = re.sub(r"\s+", "", m.group(1)).lower()
            seg = seg[len(m.group(0)):].strip()
        if not seg:
            seg, note = note, ""
        terms = [x.strip() for x in re.split(r"[,，、]", seg) if x.strip()]
        out.append({"pos": pos, "text": seg, "terms": terms, "note": note})
    return out


def pgroup(pos):
    p = (pos or "").lower().strip()
    if p in ("vt.", "vt"):
        return "vt"
    if p in ("vi.", "vi"):
        return "vi"
    if p in ("v.", "v", "vt.vi.", "vi.vt."):
        return "v"
    for k, g in (("n", "n"), ("adj", "adj"), ("adv", "adv"), ("prep", "prep"),
                 ("conj", "conj"), ("pron", "pron"), ("num", "num"),
                 ("det", "det"), ("int", "int")):
        if p.startswith(k):
            return g
    return p.rstrip(".")


def cgroup(pos):
    s = (pos or "").upper()
    if any(x in s for x in ("V-T", "V-I", "V-RECIP", "V-ERG", "V-LINK")):
        if ("V-T" in s and "V-I" in s) or any(x in s for x in ("V-RECIP", "V-ERG", "V-LINK")):
            return "v"
        return "vt" if "V-T" in s else "vi"
    if s.startswith("N-"):
        return "n"
    if "ADJ" in s:
        return "adj"
    if "ADV" in s:
        return "adv"
    if s.startswith("PREP"):
        return "prep"
    if s.startswith("CONJ"):
        return "conj"
    if "PRON" in s:
        return "pron"
    if "NUM" in s or s == "ORD":
        return "num"
    if "DET" in s or "QUANT" in s:
        return "det"
    if "EXCLAM" in s or "INTERJ" in s:
        return "int"
    if "PHRASAL VERB" in s:
        return "v"
    if s == "PHRASE":
        return "phrase"
    return s.lower()


def pos_score(p, c):
    a, b = pgroup(p), cgroup(c)
    if not a or not b or b == "phrase":
        return 0
    if a == b:
        return 22
    if a == "v" and b in ("vt", "vi"):
        return 18
    if b == "v" and a in ("vt", "vi"):
        return 18
    if a in ("vt", "vi") and b in ("vt", "vi"):
        return 8
    return -20


def zh_norm(s):
    """Normalize Chinese glosses for matching: drop spaces/brackets/ellipses/punctuation."""
    s = str(s or "")
    s = re.sub(r"[（(【\[].*?[）)】\]]", lambda m: m.group(0)[1:-1], s)
    s = re.sub(r"[\s\u00a0（）()【】\[\]…·•．.。，,；;：:、\"'“”‘’—\-]+", "", s)
    return s


def zh_score(terms, gloss):
    best = 0
    gloss = zh_norm(gloss)
    for t in terms:
        variants = {t, t.rstrip("的地儿"), re.sub(r"[（(][^）)]*[）)]", "", t)}
        for variant in variants:
            variant = zh_norm(variant)
            if len(variant) < 1:
                continue
            if len(variant) == 1:
                if variant in gloss and re.search(r"[\u4e00-\u9fff]", gloss):
                    best = max(best, 12)
                continue
            if variant in gloss:
                sc = 14 + min(10, len(variant) * 2) + (2 if len(variant) == len(t) else 0)
                best = max(best, sc)
            else:
                longest = 0
                for i in range(len(variant)):
                    for j in range(i + 2, len(variant) + 1):
                        if variant[i:j] in gloss:
                            longest = max(longest, j - i)
                if longest >= 2:
                    best = max(best, 3 + longest * 1.5)
                shared = sum(1 for ch in set(variant) if ch in gloss and "\u4e00" <= ch <= "\u9fff")
                best = max(best, min(3, shared * 0.7))
    return best


def norm_key(s):
    return re.sub(r"\s+", "", str(s or "")).lower()


def collect_cands(data):
    cands = []
    for s in data.get("collins", []):
        for ex in s.get("exs", []):
            cands.append({"pos": s["pos"], "gloss": s["gloss"], "en": ex[0], "zh": ex[1], "src": "collins"})
    return cands


def blng_cands(data):
    return [{"pos": "", "gloss": "", "en": ex[0], "zh": ex[1], "src": "blng"} for ex in data.get("blng", [])]


def build():
    cache = read_json(CACHE, {})
    vocab = read_json(VOCAB, {})
    overrides = read_json(OVERRIDES, {})
    out_words = {}
    audit_rows = []
    stats = Counter()

    for w in vocab.get("words", []):
        word = w["word"]
        senses = parse_senses(w.get("meaning", ""))
        data = cache.get(word, {})
        collins = collect_cands(data)
        blng = blng_cands(data)
        used = set()
        picks = [None] * len(senses)
        meta = [None] * len(senses)

        # Pass 1: Collins bilingual sense-matched examples, solved as a global assignment
        # (not greedily) so an earlier sense cannot steal the only matching example of a later sense.
        # Match Chinese against both the Collins sense gloss and the example's Chinese translation.
        eligible = []
        matrix = {}
        for i, s in enumerate(senses):
            opts = []
            for j, c in enumerate(collins):
                zh = max(zh_score(s["terms"], c["gloss"]), zh_score(s["terms"], c["zh"]))
                ps = pos_score(s["pos"], c["pos"])
                sc = zh + ps if zh > 0 else ps - 8
                if zh >= 6 and sc >= 24:
                    opts.append((sc, j, zh, ps))
            opts.sort(reverse=True)
            for sc, j, zh, ps in opts[:10]:
                matrix[(i, j)] = (sc, zh, ps)
            eligible.append([j for _, j, _, _ in opts[:10]])

        if len(senses) <= 4:
            best_total = [-1e9]
            best_assign = [None]
            chosen = [None] * len(senses)

            def dfs(i, used, total):
                if i == len(senses):
                    if total > best_total[0]:
                        best_total[0] = total
                        best_assign[0] = chosen[:]
                    return
                # skipping is allowed; every eligible score is positive
                chosen[i] = None
                dfs(i + 1, used, total)
                for j in eligible[i]:
                    if j in used:
                        continue
                    chosen[i] = j
                    dfs(i + 1, used | {j}, total + matrix[(i, j)][0])

            dfs(0, set(), 0)
            for i, j in enumerate(best_assign[0]):
                if j is None:
                    continue
                used.add(j)
                sc, zh, ps = matrix[(i, j)]
                picks[i] = {"en": collins[j]["en"], "zh": collins[j]["zh"], "src": "collins"}
                meta[i] = (round(sc, 1), round(zh, 1), ps, collins[j]["gloss"][-50:])
        else:
            # Very high-polysemy words (e.g. still) are handled by manual overrides below;
            # use greedy only as a starting point for the audit log.
            for i, s in enumerate(senses):
                best = None
                for j in eligible[i]:
                    if j in used:
                        continue
                    sc, zh, ps = matrix[(i, j)]
                    if best is None or sc > best[0]:
                        best = (sc, j, zh, ps)
                if best:
                    sc, j, zh, ps = best
                    used.add(j)
                    picks[i] = {"en": collins[j]["en"], "zh": collins[j]["zh"], "src": "collins"}
                    meta[i] = (round(sc, 1), round(zh, 1), ps, collins[j]["gloss"][-50:])

        # Pass 2: for a single-sense word where dictionary wording did not match, any Collins
        # example of the same part of speech is still dedicated to its only meaning; if there
        # is no Collins entry at all, use the first Youdao bilingual sentence pair.
        if len(senses) == 1 and picks[0] is None:
            best = (-1e9, None)
            for j, c in enumerate(collins):
                if j in used:
                    continue
                zh = zh_score(senses[0]["terms"], c["gloss"])
                ps = pos_score(senses[0]["pos"], c["pos"])
                sc = ps * 10 + zh
                if ps >= 18 and sc > best[0]:
                    best = (sc, j)
            if best[1] is not None:
                j = best[1]
                used.add(j)
                picks[0] = {"en": collins[j]["en"], "zh": collins[j]["zh"], "src": "collins"}
                meta[0] = ("POS", 0, 22, collins[j]["gloss"][-50:])
            elif blng:
                j = 0
                picks[0] = {"en": blng[j]["en"], "zh": blng[j]["zh"], "src": "blng"}
                meta[0] = ("FALLBACK", 0, 0, "(blng)")
        # For multi-sense words we intentionally do NOT guess from ungrouped sentence pairs:
        # such pairs are not tagged by POS/sense and frequently illustrate the wrong sense.
        # Any common sense not covered by Collins is filled by manual overrides below.

        # Manual overrides keyed by word -> list of objects with pos/text or index.
        ov = overrides.get(word)
        if ov:
            for item in ov:
                idx = item.get("index")
                if idx is None and not item.get("text") and len(senses) == 1:
                    idx = 0
                if idx is None:
                    for i, s in enumerate(senses):
                        if norm_key(s["text"]) == norm_key(item.get("text", "")) and (not item.get("pos") or s["pos"] == item["pos"]):
                            idx = i
                            break
                if idx is not None and 0 <= idx < len(senses):
                    st = item.get("state")
                    if st == "omit":
                        picks[idx] = None
                        meta[idx] = ("OVERRIDE", 0, 0, "omitted")
                    elif item.get("en") and item.get("zh"):
                        picks[idx] = {"en": item["en"], "zh": item["zh"], "src": "manual"}
                        meta[idx] = ("OVERRIDE", 99, 99, "manual")

        arr = []
        for i, s in enumerate(senses):
            p = picks[i]
            if p:
                en = re.sub(r"\s+", " ", p["en"]).strip()
                zh = re.sub(r"[。]{2,}", "。", re.sub(r"\s+", " ", p["zh"]).strip())
                arr.append({"pos": s["pos"], "text": s["text"], "en": en, "zh": zh, "src": p["src"]})
                stats[p["src"]] += 1
            else:
                stats["omit"] += 1
            sc, zh, ps, gl = meta[i] if meta[i] else (0, 0, 0, "")
            audit_rows.append(("\t".join([
                word, str(len(senses)), s["pos"], s["text"].replace("\t", " "),
                (p["src"] if p else "-"), str(sc), str(zh), str(ps),
                (p["en"] if p else ""), (p["zh"] if p else ""), gl
            ])))
        if arr:
            out_words[word] = arr

    result = {
        "version": 1,
        "scope": "personal_vocab_818",
        "note": "Each entry is aligned to the sense list in data/vocab.json; rare senses are intentionally omitted.",
        "words": out_words,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
    with open(AUDIT, "w", encoding="utf-8") as f:
        f.write("word\tn\tpos\ttext\tsrc\tscore\tzh_score\tpos_score\texample\texample_zh\tcollins_gloss_tail\n")
        f.write("\n".join(audit_rows) + "\n")
    print("words", len(out_words), "senses", len(audit_rows), "stats", dict(stats))
    low = [r for r in audit_rows if r.split("\t")[4] in ("-", "blng")]
    print("unmatched/fallback", len(low))
    return result


if __name__ == "__main__":
    build()