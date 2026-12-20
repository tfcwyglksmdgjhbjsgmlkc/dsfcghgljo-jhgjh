# Painted textures for the v10 short: wallpaper, patchwork quilt, bunting.
# usage: python3 textures.py OUT_DIR
import sys, os, random
from PIL import Image, ImageDraw, ImageFilter
OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/user/work9/tex'
os.makedirs(OUT, exist_ok=True)
r = random.Random(5)
# wallpaper: deep green with small white pine trees (like a cosy kid's room)
W = 1024; im = Image.new('RGB', (W, W), (46, 112, 84)); d = ImageDraw.Draw(im)
for row in range(8):
    for col in range(8):
        cx = col * W / 8 + (W / 16 if row % 2 else 0) + W / 16; cy = row * W / 8 + W / 16
        for k, (wd, y0) in enumerate(((26, -30), (34, -14), (42, 4))):
            d.polygon([(cx, cy + y0 - 14), (cx - wd / 2, cy + y0 + 12), (cx + wd / 2, cy + y0 + 12)], fill=(222, 236, 226))
        d.rectangle([cx - 4, cy + 16, cx + 4, cy + 24], fill=(222, 236, 226))
im = im.filter(ImageFilter.GaussianBlur(0.8)); im.save(f'{OUT}/wallpaper.png')
# patchwork quilt
im = Image.new('RGB', (W, W)); d = ImageDraw.Draw(im)
cols = [(214, 58, 52), (240, 190, 50), (60, 140, 210), (70, 170, 90), (230, 120, 40), (150, 80, 170), (240, 230, 210), (40, 110, 160)]
n = 8
for i in range(n):
    for j in range(n):
        c = r.choice(cols); x0, y0 = i * W / n, j * W / n
        d.rectangle([x0, y0, x0 + W / n, y0 + W / n], fill=c)
        if r.random() < 0.35:
            c2 = r.choice(cols)
            for k in range(0, int(W / n), 16): d.rectangle([x0 + k, y0, x0 + k + 7, y0 + W / n], fill=c2)
        d.rectangle([x0, y0, x0 + W / n, y0 + W / n], outline=(250, 245, 235), width=5)
im.save(f'{OUT}/quilt.png')
# candy-stripe (pyjamas / curtains)
im = Image.new('RGB', (256, 256), (245, 240, 232)); d = ImageDraw.Draw(im)
for k in range(0, 256, 64): d.rectangle([k, 0, k + 30, 256], fill=(206, 50, 46))
im.save(f'{OUT}/stripe.png')
print('textures in', OUT)
