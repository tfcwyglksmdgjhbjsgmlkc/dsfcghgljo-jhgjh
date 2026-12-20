"""Captions + vignette/grain on rendered frames.
usage: python3 post10.py FRAMES_DIR TIMELINE.json LINES.json FONT OUT_DIR [START END]"""
import sys, os, json, math, re, glob
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FR, TLP, LP, FONT, OUT = sys.argv[1:6]
TL = json.load(open(TLP)); LN = TL['lines']
TEXT = {l['id']: l['text'] for l in json.load(open(LP))['lines']}
KEY = {'town', 'never', 'dark', 'giant', 'vampire', 'knocks', 'voice', 'love', 'mom', 'mia', 'brother', 'window', 'theo', 'bed', 'asleep', 'trick', 'try', 'curtains', 'crying', 'not', 'smiling', 'out', 'locked'}
os.makedirs(OUT, exist_ok=True)

# word timings: weighted by length, inside each line
WORDS = []
order = [k for k in TL['order']]
for i, k in enumerate(order):
    a, b = LN[k]; words = TEXT[k].split()
    w = np.array([len(re.sub(r'\W', '', x)) + 1.5 for x in words]); c = np.concatenate([[0], np.cumsum(w)]) / w.sum()
    span = (b - a) * 0.97
    nxt = LN[order[i + 1]][0] if i + 1 < len(order) else b + 0.5
    for j, x in enumerate(words):
        s = a + c[j] * span; e = a + c[j + 1] * span if j + 1 < len(words) else min(b + 0.25, nxt)
        clean = re.sub(r"[^\w'!?\-]", '', x)
        WORDS.append((s, e, clean, re.sub(r'\W', '', x).lower() in KEY, k))

def word_at(t):
    for s, e, x, key, k in WORDS:
        if s <= t < e: return s, x, key
    return None

VIG = None
def finish(img):
    global VIG
    W, H = img.size
    if VIG is None:
        yy, xx = np.mgrid[0:H, 0:W]; r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        VIG = np.clip(1 - 0.28 * np.clip(r - 0.55, 0, None) ** 1.6, 0.55, 1)[..., None]
    a = np.asarray(img.convert('RGB')).astype(np.float32)
    a = a * VIG
    a += np.random.default_rng().normal(0, 3.0, a.shape[:2])[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def caption(img, t):
    w = word_at(t)
    if not w: return img
    s, x, key = w
    W, H = img.size
    age = t - s; pop = 1.0 + 0.18 * max(0.0, 1 - age / 0.09)
    size = int(W * (0.135 if len(x) < 9 else 0.105) * pop)
    f = ImageFont.truetype(FONT, size)
    txt = x.upper()
    d = ImageDraw.Draw(img)
    bb = d.textbbox((0, 0), txt, font=f, stroke_width=int(size * 0.1))
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    while tw > W * 0.92:
        size = int(size * 0.9); f = ImageFont.truetype(FONT, size)
        bb = d.textbbox((0, 0), txt, font=f, stroke_width=int(size * 0.1)); tw, th = bb[2] - bb[0], bb[3] - bb[1]
    cx, cy = W / 2, H * 0.66
    # soft shadow
    sh = Image.new('RGBA', img.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    sd.text((cx - tw / 2 - bb[0], cy - th / 2 - bb[1] + size * 0.06), txt, font=f, fill=(0, 0, 0, 170), stroke_width=int(size * 0.12), stroke_fill=(0, 0, 0, 170))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(size * 0.08)))
    d = ImageDraw.Draw(img)
    col = (255, 214, 10, 255) if key else (255, 255, 255, 255)
    d.text((cx - tw / 2 - bb[0], cy - th / 2 - bb[1]), txt, font=f, fill=col, stroke_width=int(size * 0.1), stroke_fill=(0, 0, 0, 255))
    return img

files = sorted(glob.glob(f'{FR}/[0-9]*.png'))
if len(sys.argv) > 7:
    s0, e0 = int(sys.argv[6]), int(sys.argv[7]); files = [f for f in files if s0 <= int(os.path.basename(f)[:5]) < e0]
for fp in files:
    tag = os.path.basename(fp)[:-4]
    meta = json.load(open(fp[:-4] + '.json')); t = meta['t']
    img = Image.open(fp).convert('RGBA')
    if meta.get('black'):
        out = Image.new('RGB', img.size, (0, 0, 0))
    else:
        out = finish(img)
        out = caption(out.convert('RGBA'), t).convert('RGB')
    out.save(f'{OUT}/{tag}.jpg', quality=93)
print('post done', len(files))
