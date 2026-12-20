"""Captions and the like prompt on rendered frames (style from the reference: one whole line per shot, ALL CAPS,
small, upper third, white with a black outline and a soft shadow, red for shouted lines; at the end the picture
blurs, a heart outline appears, a cursor clicks it, it fills red and the count goes 0 -> 1).
usage: python3 post11.py FRAMES_DIR TIMELINE.json LINES.json FONT OUT_DIR [START END]"""
import sys, os, json, glob, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FR, TLP, LP, FONT, OUT = sys.argv[1:6]
TL = json.load(open(TLP)); LN = TL['lines']; SH = TL['shots']
LINES = {l['id']: l for l in json.load(open(LP))['lines']}
os.makedirs(OUT, exist_ok=True)
CTA0 = [s for n, s in SH if n == 'cta'][0]

def shot_start(t):
    st = 0.0
    for n, s in SH:
        if s <= t + 1e-6: st = s
    return st

# caption spans: each line from the start of the shot it begins in, until the next line's caption
CAPS = []
for k in TL['order']:
    a = LN[k][0]
    st = 0.0 if k == 'T0' else max(shot_start(a), a - 0.4)
    CAPS.append([st, None, LINES[k]['text'].upper(), bool(LINES[k].get('red')), k == 'T0'])
for i in range(len(CAPS)):
    CAPS[i][1] = CAPS[i + 1][0] if i + 1 < len(CAPS) else CTA0

def cap_at(t):
    for s, e, txt, red, title in CAPS:
        if s <= t < e: return txt, red, title
    return None

_F = {}
def font(sz):
    if sz not in _F: _F[sz] = ImageFont.truetype(FONT, sz)
    return _F[sz]

def caption(img, t):
    c = cap_at(t)
    if not c: return img
    txt, red, title = c
    W, H = img.size
    sz = int(W * 0.05); f = font(sz); sw = max(2, int(sz * 0.14))
    d = ImageDraw.Draw(img)
    bb = d.textbbox((0, 0), txt, font=f, stroke_width=sw)
    while bb[2] - bb[0] > W * 0.86:
        sz = int(sz * 0.94); f = font(sz); sw = max(2, int(sz * 0.14)); bb = d.textbbox((0, 0), txt, font=f, stroke_width=sw)
    tw = bb[2] - bb[0]
    x = (W - tw) / 2 - bb[0] if (title or tw > W * 0.7) else W * 0.13 - bb[0]
    y = H * 0.155 - bb[1]
    sh = Image.new('RGBA', img.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    sd.text((x + sz * 0.05, y + sz * 0.09), txt, font=f, fill=(0, 0, 0, 150), stroke_width=sw, stroke_fill=(0, 0, 0, 150))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(sz * 0.06)))
    d = ImageDraw.Draw(img)
    col = (238, 36, 36, 255) if red else (255, 255, 255, 255)
    d.text((x, y), txt, font=f, fill=col, stroke_width=sw, stroke_fill=(0, 0, 0, 255))
    return img

def ease_back(x):
    x = min(max(x, 0.0), 1.0); c1 = 1.9; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2

def heart_poly(cx, cy, s, n=120):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x = 16 * math.sin(a) ** 3
        y = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
        pts.append((cx + x * s, cy - y * s))
    return pts

def cursor_poly(x, y, s):
    p = [(0, 0), (0, 17), (4.5, 13), (7.5, 20), (10, 19), (7, 12.5), (12.5, 12.5)]
    return [(x + a * s, y + b * s) for a, b in p]

def cta(img, lt):
    """lt: seconds since the like prompt started"""
    W, H = img.size
    r = min(lt / 0.3, 1.0) * W * 0.012
    if r > 0.2: img = img.filter(ImageFilter.GaussianBlur(r))
    img = img.convert('RGBA')
    pop = ease_back(lt / 0.3)
    click = 0.75
    fill = min(max((lt - click) / 0.12, 0), 1)
    s = W * 0.0105 * pop * (1 + 0.12 * math.sin(min(max((lt - click) / 0.25, 0), 1) * math.pi))
    cx, cy = W * 0.5, H * 0.47
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    if pop > 0.01:
        hp = heart_poly(cx, cy, s)
        d.polygon(hp, fill=(0, 0, 0, 60))
        if fill > 0: d.polygon(hp, fill=(232, 28, 36, int(255 * fill)))
        d.line(hp + [hp[0]], fill=(255, 255, 255, 255), width=max(2, int(W * 0.012)), joint='curve')
        n = '1' if lt >= click else '0'
        f = font(max(8, int(W * 0.04)))
        bb = d.textbbox((0, 0), n, font=f, stroke_width=max(1, int(W * 0.004)))
        d.text((cx + W * 0.07 - bb[0], cy + W * 0.17 - bb[1]), n, font=f, fill=(255, 255, 255, 255),
               stroke_width=max(1, int(W * 0.004)), stroke_fill=(0, 0, 0, 255))
    # cursor glides in, clicks, stays
    mv = min(max((lt - 0.2) / 0.5, 0), 1); mv = 1 - (1 - mv) ** 3
    px = cx + W * 0.42 * (1 - mv) + W * 0.07; py = cy + H * 0.18 * (1 - mv) + W * 0.12
    press = 0.85 if click <= lt < click + 0.1 else 1.0
    cp = cursor_poly(px, py, W * 0.0055 * press)
    d.polygon(cp, fill=(255, 255, 255, 255), outline=(0, 0, 0, 255), width=max(1, int(W * 0.003)))
    return Image.alpha_composite(img, lay)

files = sorted(glob.glob(f'{FR}/[0-9]*.png'))
if len(sys.argv) > 7:
    s0, e0 = int(sys.argv[6]), int(sys.argv[7]); files = [f for f in files if s0 <= int(os.path.basename(f)[:5]) < e0]
for fp in files:
    tag = os.path.basename(fp)[:-4]
    meta = json.load(open(fp[:-4] + '.json')); t = meta['t']
    img = Image.open(fp).convert('RGBA')
    if t >= CTA0: out = cta(img.convert('RGB'), t - CTA0)
    else: out = caption(img, t)
    out.convert('RGB').save(f'{OUT}/{tag}.jpg', quality=93)
print('post done', len(files))
