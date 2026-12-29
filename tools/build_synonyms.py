#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建词典「其他相关词」中的同义词数据 assets/dict/synonyms.json。

数据来源：
1. WordNet 3.0（wordnet-db npm 包，Princeton WordNet License）：
   - 同一 synset 内的词互为同义词；
   - 形容词额外取 similar-to（&）指向的近似 synset。
2. Thesaurus.com 公开抓取数据集（thesaurus-synonyms-*-data npm 包，Unlicense）：
   - 仅取每组前 2 个同义词组，作为 WordNet 的补充。

筛选与排序：
- 只保留扩展词库 dict_zh.json 中存在的单词（避免点开无词条）；
- 候选与源词必须至少有一个同词性的中文释义重合（防止多义词冷门义项噪声）；
- 排除 thesaurus 数据中标出的反义词；
- 形容词若中文校验后不足 6 个，用 WordNet similar-to 词补齐；
- 最终严格按 dict_zh.json 的 list 下标 rank 升序排序（即使用频率从高到低），每词最多 8 个。

用法：python tools/build_synonyms.py
依赖的原始数据默认放在 %LOCALAPPDATA%\\DoubaoWork\\wordnet_db 下：
  package/dict/data.{noun,verb,adj,adv}
  thesaurus_data/{a..z}/{letter}.json.zip
可用环境变量 WORDNET_DIR / THESAURUS_DIR 覆盖。
"""
import collections
import json
import os
import re
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DICT_PATH = os.path.join(ROOT, "assets", "dict", "dict_zh.json")
OUT_PATH = os.path.join(ROOT, "assets", "dict", "synonyms.json")
LOCAL = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
WN_DIR = os.environ.get("WORDNET_DIR") or os.path.join(LOCAL, "DoubaoWork", "wordnet_db", "package", "dict")
TH_DIR = os.environ.get("THESAURUS_DIR") or os.path.join(LOCAL, "DoubaoWork", "wordnet_db", "thesaurus_data")

POSMAP = {"n": "n", "v": "v", "vt": "v", "vi": "v", "aux": "v", "a": "a", "adj": "a", "ad": "r", "adv": "r"}
TP = {"adj": "a", "adjective": "a", "noun": "n", "verb": "v", "adv": "r", "adverb": "r"}
WHITE = set("好坏大小多少快慢高低长短新旧美丑爱恨看听说做吃喝买卖给拿开关来去想真要真假对错强弱硬软冷热干湿亮暗早晚远近深浅厚薄宽窄")

# 纯虚词/代词/介词等无需在「其他相关词」里塞同义词
NO_SYN = set("""
a an the i me my mine you your yours he him his she her hers it its we us our ours they them their theirs
am is are was were be been being have has had do does did will would shall should can could may might must
of in on at to for with by from into onto over under about above below between among through during before after against along across behind beyond within without upon per via
and or but nor so yet for if then than because although though while whereas whether either neither
this that these those who whom whose which what where when why how there here
not no none any some all both each every few more most other others such own same very too also only just
""".split())

# 高频常用词人工精选（仍按 dict_zh.json 的 rank 排序；只保留词库中存在的词）
OVERRIDES = {
    "good": "fine nice well excellent great wonderful beneficial helpful",
    "happy": "glad pleased delighted cheerful joyful joyous merry content",
    "beautiful": "pretty lovely fair handsome gorgeous stunning attractive charming",
    "eat": "consume feed bite chew swallow devour dine snack",
    "love": "like enjoy adore dear passion affection beloved darling",
    "look": "see watch glance gaze stare view appear seem",
    "think": "consider believe suppose reckon imagine reflect conceive anticipate",
    "answer": "reply response respond solution resolution result",
    "begin": "start commence initiate launch open proceed undertake",
    "start": "begin commence initiate launch open depart",
    "finish": "end complete conclude close terminate accomplish",
    "run": "go operate work race move flow manage",
    "make": "do create produce build cause form manufacture prepare",
    "get": "obtain receive gain acquire become reach fetch catch",
    "take": "get have hold accept carry grab require",
    "give": "provide offer hand present deliver award grant donate",
    "help": "assist aid support serve facilitate assistance helper benefit",
    "use": "employ utilize apply exercise practice usage handle operate",
    "change": "alter vary modify shift switch convert transform turn",
    "important": "significant major key crucial vital essential principal central",
    "quick": "fast rapid swift prompt speedy agile nimble hasty",
    "easy": "simple effortless light relaxed comfortable plain smooth",
    "difficult": "hard tough challenging demanding tricky complex rough arduous",
    "small": "little tiny minor slight miniature petite short",
    "little": "small tiny minor slight short brief young",
    "sad": "sorry unhappy upset gloomy sorrowful miserable melancholy depressed",
    "angry": "mad furious annoyed cross outraged indignant irritated rage",
    "fast": "quick rapid swift speedy hasty prompt fleet",
    "smart": "clever bright intelligent wise sharp cute stylish keen",
    "clever": "smart intelligent bright sharp wise apt skilled ingenious",
    "many": "numerous various countless plentiful multiple multitude abundant myriad",
    "much": "considerable great substantial plenty significant abundant ample",
    "show": "display exhibit present demonstrate reveal indicate prove express",
    "big": "great large huge major important massive enormous substantial",
    "delicious": "tasty yummy delightful palatable luscious delectable scrumptious appetizing",
    "surprised": "amazed astonished stunned startled astounded shocked flabbergasted",
    "funny": "amusing humorous comic comical hilarious laughable entertaining strange",
    "brave": "bold courageous fearless heroic gallant hardy daring valiant",
    "calm": "quiet still peaceful cool serene tranquil composed placid",
    "still": "yet quiet silent standing nonetheless calm static motionless",
    "forth": "out away forward onward",
    "cent": "penny farthing",
}


def norm_term(t):
    t = re.sub(r"[（(][^）)]*[）)]", "", t).strip()
    t = re.sub(r"(的|地|得)$", "", t)
    return t.strip()


def parse_terms(translation):
    out = {}
    for seg in re.split(r"[；;]", translation or ""):
        seg = seg.strip()
        m = re.match(r"^([a-z]+)\.\s*", seg, re.I)
        if not m:
            continue
        pos = POSMAP.get(m.group(1).lower())
        if not pos:
            continue
        for t in re.split(r"[,，、/]", seg[m.end():]):
            nt = norm_term(t.strip())
            if nt and len(nt) <= 10:
                out.setdefault(pos, set()).add(nt)
    return out


def overlap(t1, t2):
    for a in t1:
        if not a:
            continue
        for b in t2:
            if not b:
                continue
            if a == b:
                return True
            if len(a) >= 2 and a in b:
                return True
            if len(b) >= 2 and b in a:
                return True
            if len(a) == 1 and a in WHITE and a in b:
                return True
            if len(b) == 1 and b in WHITE and b in a:
                return True
    return False


def load_dict():
    with open(DICT_PATH, encoding="utf-8") as f:
        d = json.load(f)
    items, rank = {}, {}
    for i, x in enumerate(d.get("list") or []):
        if not x or not x[0]:
            continue
        k = str(x[0]).strip().lower()
        if k and k not in items:
            items[k] = x
            rank[k] = i
    return items, rank


def load_wordnet(rank):
    wn_all = collections.defaultdict(set)
    wn_pos = {}
    adj_sets, adj_sim = {}, {}
    for pf, pos in (("noun", "n"), ("verb", "v"), ("adj", "a"), ("adv", "r")):
        path = os.path.join(WN_DIR, "data." + pf)
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if not re.match(r"^\d{8} \d{2} [a-z] ", line):
                    continue
                head = line.split(" | ", 1)[0].split()
                off = head[0]
                try:
                    wc = int(head[3], 16)
                except ValueError:
                    continue
                ws = []
                for j in range(wc):
                    if 4 + 2 * j >= len(head):
                        break
                    w = re.sub(r"\((a|p|ip)\)$", "", head[4 + 2 * j].strip().lower())
                    if re.fullmatch(r"[a-z][a-z-]*", w) and w in rank and w not in ws:
                        ws.append(w)
                if pos == "a":
                    adj_sets[off] = ws
                if len(ws) >= 2:
                    for w in ws:
                        wn_all[w].update(v for v in ws if v != w)
                        wn_pos.setdefault(w, {}).setdefault(pos, set()).update(v for v in ws if v != w)
                if pos == "a":
                    i = 4 + 2 * wc
                    try:
                        pc = int(head[i], 16)
                    except (IndexError, ValueError):
                        pc = 0
                    i += 1
                    sims = []
                    for _ in range(pc):
                        if i + 3 >= len(head):
                            break
                        sym, toff = head[i], head[i + 1]
                        i += 4
                        if sym == "&":
                            sims.append(toff)
                    if sims:
                        adj_sim[off] = sims
    adj_extra = collections.defaultdict(set)
    for off, targets in adj_sim.items():
        for toff in targets:
            for w in adj_sets.get(off, []):
                for v in adj_sets.get(toff, []):
                    if v != w:
                        wn_all[w].add(v)
                        wn_pos.setdefault(w, {}).setdefault("a", set()).add(v)
                        adj_extra[w].add(v)
    return wn_all, wn_pos, adj_extra


def load_thesaurus(rank):
    """扫描 26 个字母的 thesaurus JSONL 压缩包，只解析 dict_zh 里存在的词。"""
    raw = {}
    letters = "abcdefghijklmnopqrstuvwxyz"
    t0 = time.time()
    for letter in letters:
        zp = os.path.join(TH_DIR, letter, letter + ".json.zip")
        if not os.path.exists(zp):
            raise SystemExit("缺少 thesaurus 数据：" + zp)
        with zipfile.ZipFile(zp) as z, z.open(letter + ".json") as f:
            for line in f:
                if not line.startswith(b'{"key": "'):
                    continue
                j = line.find(b'", "datetime"', 9)
                if j < 0:
                    continue
                key = line[9:j].decode("utf-8", errors="replace")
                if key not in rank or key in raw:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                data = obj.get("data") or {}
                if isinstance(data, str):
                    continue
                raw[key] = data
        print("  %s: matched=%d total=%d (%.1fs)" % (letter, len(raw), len(rank), time.time() - t0), flush=True)
    return raw


def texts_of(obj):
    out = []

    def rec(x):
        if isinstance(x, dict):
            for key in ("text", "word"):
                if key in x and isinstance(x[key], str):
                    out.append(x[key])
            for v in x.values():
                rec(v)
        elif isinstance(x, list):
            for v in x:
                rec(v)

    rec(obj)
    return out


def thes_parts(data):
    syns = data.get("synonyms") or []
    ant = set(t.strip().lower() for t in texts_of(data.get("antonyms") or [])
              if re.fullmatch(r"[a-z][a-z-]*", t.strip().lower()))
    grp = []
    for g in syns[:2]:
        p = TP.get(str(g.get("txt", "")).lower())
        t = [(x.get("text") or "").strip().lower() for x in g.get("words") or []]
        grp.append((p, t))
    return grp, ant


def main():
    print("加载 dict_zh.json ...")
    items, rank = load_dict()
    with open(DICT_PATH, encoding="utf-8") as f:
        _ = json.load(f)
    src_terms = {}
    for w, it in items.items():
        src_terms[w] = parse_terms(it[2] if len(it) > 2 else "")

    print("加载 WordNet 3.0 ...")
    wn_all, wn_pos, adj_extra = load_wordnet(rank)
    wn_good = {}
    for w, bypos in wn_pos.items():
        picked = set()
        st_all = src_terms.get(w, {})
        for p, cands in bypos.items():
            st = st_all.get(p, set())
            if not st:
                continue
            for c in cands:
                ct = src_terms.get(c, {}).get(p, set())
                if ct and overlap(st, ct):
                    picked.add(c)
        if picked:
            wn_good[w] = picked
    print("  WordNet 校验后可用词：%d" % len(wn_good))

    print("扫描 thesaurus.com 数据集 ...")
    raw = load_thesaurus(rank)
    print("  thesaurus 覆盖词：%d" % len(raw))

    out = {}
    for w in items:
        if w in NO_SYN:
            continue
        if w in OVERRIDES:
            picked = set(x for x in OVERRIDES[w].split() if x in rank and x != w)
            arr = sorted(picked, key=lambda x: (rank[x], len(x), x))[:8]
            if arr:
                out[w] = arr
            continue
        picked = set(wn_good.get(w, set()))
        grp, ant = thes_parts(raw.get(w) or {})
        loose = []
        st_all = src_terms.get(w, {})
        for p, tlist in grp:
            for c in tlist:
                if not re.fullmatch(r"[a-z][a-z-]*", c) or c == w or c in ant or c not in rank:
                    continue
                loose.append(c)
                ct_all = src_terms.get(c, {})
                poses = [p] if p else list(st_all.keys())
                ok = False
                for pp in poses:
                    if pp and pp in st_all and pp in ct_all and overlap(st_all[pp], ct_all[pp]):
                        ok = True
                        break
                if ok:
                    picked.add(c)
        # 形容词 WordNet similar-to 补充（如 beautiful 只有直接的 fair 经中文校验命中）
        if len(picked) < 6 and adj_extra.get(w):
            for c in sorted(adj_extra[w], key=lambda x: (rank.get(x, 999999), len(x), x)):
                picked.add(c)
                if len(picked) >= 6:
                    break
        # 没有任何词通过校验时，退回到 thesaurus 前几个候选；再没有则退 WordNet 候选
        if not picked:
            picked = set(loose[:4])
        if not picked and w in wn_all:
            picked = set(sorted(wn_all[w], key=lambda x: (rank.get(x, 999999), len(x), x))[:4])
        picked.discard(w)
        arr = sorted((v for v in picked if v in rank), key=lambda x: (rank[x], len(x), x))[:8]
        if arr:
            out[w] = arr

    obj = {"v": 1, "words": out}
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(text)
    print("写入 %s：%d 词，%d 字节，平均 %.2f 个/词" % (OUT_PATH, len(out), len(text.encode("utf-8")),
                                                       sum(len(v) for v in out.values()) / max(1, len(out))))


if __name__ == "__main__":
    main()