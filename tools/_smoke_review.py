# 冒烟测试：wide 应判不合格，camel 应判合格
import sys, os, base64, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import review_word_images as R

R.KEY = json.loads(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                     "..", "outputs", "短文配图工厂", "input", "api_keys.json"),
                        encoding="utf-8").read())["ZHIPU_API_KEY"]
IMGDIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                      "outputs", "单词复习", "assets", "words")
for w, meaning in [("wide", "adj. 广泛的，宽的"), ("camel", "n. 骆驼")]:
    p = None
    for ext in (".jpg", ".webp"):
        pp = os.path.join(IMGDIR, w + ext)
        if os.path.exists(pp):
            p = pp
            break
    b64 = base64.b64encode(open(p, "rb").read()).decode()
    print(w, "→", R.ask(w, meaning, b64))
