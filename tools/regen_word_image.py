# 单点重画词图：glm-image（失败退 cogview-4）→ 覆盖 assets/words/<word>.webp
import json, io, os, sys, time, urllib.request, base64

HERE = os.path.dirname(os.path.abspath(__file__))
KEYS = json.loads(io.open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "短文配图工厂", "input", "api_keys.json"), encoding="utf-8").read())
KEY = KEYS["ZHIPU_API_KEY"]
WORD = sys.argv[1] if len(sys.argv) > 1 else "intensive"
PROMPT = sys.argv[2] if len(sys.argv) > 2 else (
    "Children's picture book illustration, soft watercolor style: a hospital intensive care unit. "
    "A young patient lies in a hospital bed connected to a heart monitor, a kind nurse gently checks on them, "
    "medical equipment with soft glowing screens, concentrated and careful medical care, warm hopeful light, "
    "clean and calm atmosphere, no text, no letters.")

def gen(model):
    body = {"model": model, "prompt": PROMPT, "size": "1024x1024"}
    req = urllib.request.Request("https://open.bigmodel.cn/api/paas/v4/images/generations",
        headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"},
        data=json.dumps(body).encode())
    r = json.loads(urllib.request.urlopen(req, timeout=180).read().decode())
    item = r["data"][0]
    return item.get("url") or ("b64:" + item.get("b64_json", ""))

url = None
for model in ("glm-image", "cogview-4"):
    try:
        print("尝试", model, "…")
        url = gen(model)
        if url:
            print("生成成功（%s）" % model)
            break
    except Exception as e:
        print(model, "失败:", str(e)[:120])

if not url:
    print("全部失败"); sys.exit(1)

# 下载并转 webp 768×512（居中裁剪）
import io as _io
from PIL import Image
if url.startswith("b64:"):
    raw = base64.b64decode(url[4:])
else:
    raw = urllib.request.urlopen(urllib.request.Request(url), timeout=120).read()
im = Image.open(_io.BytesIO(raw)).convert("RGB")
w, h = im.size
tw, th = 768, 512
scale = max(tw / w, th / h)
im = im.resize((int(w * scale) + 1, int(h * scale) + 1))
left = (im.width - tw) // 2; top = (im.height - th) // 2
im = im.crop((left, top, left + tw, top + th))
DST = os.path.join(os.path.dirname(os.path.dirname(HERE)), "outputs", "单词复习", "assets", "words", WORD + ".webp")
im.save(DST, "WEBP", quality=82)
print("已覆盖:", DST, os.path.getsize(DST) // 1024, "KB")
