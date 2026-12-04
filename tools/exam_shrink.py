# 批量缩图裁块：34 张试卷照片 → 每张上/下两半 → 1600px JPEG
import os
from PIL import Image

SRC = r"C:\Users\xuenc\Documents\专升本考试真题和模拟题扫描件"
DST = r"C:\Users\xuenc\Desktop\wokBuddy\outputs\单词复习\exam_ocr\shrunk"
os.makedirs(DST, exist_ok=True)

files = sorted(f for f in os.listdir(SRC) if f.lower().endswith((".jpg", ".jpeg", ".png")))
total = 0
for idx, f in enumerate(files, 1):
    tag = "p%02d" % idx
    out_top = os.path.join(DST, tag + "_top.jpg")
    out_bot = os.path.join(DST, tag + "_bot.jpg")
    if os.path.exists(out_top) and os.path.exists(out_bot):
        continue
    im = Image.open(os.path.join(SRC, f))
    w, h = im.size
    # 上/下两半，带 3% 重叠防切行
    overlap = int(h * 0.03)
    top = im.crop((0, 0, w, int(h * 0.52) + overlap))
    bot = im.crop((0, int(h * 0.48) - overlap, w, h))
    for part, out in ((top, out_top), (bot, out_bot)):
        scale = 1600 / max(part.size)
        part = part.resize((int(part.size[0] * scale), int(part.size[1] * scale))).convert("RGB")
        part.save(out, "JPEG", quality=88)
    total += 2
print("页数:", len(files), "| 本次新裁块:", total)
print("目录总块数:", len([f for f in os.listdir(DST) if f.endswith(".jpg")]))
