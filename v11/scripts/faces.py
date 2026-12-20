"""Cartoon face decals, drawn per frame from smooth parameters (so every expression change can be animated).
The image covers the front of the head: x right = character's left, y up. Antialiased by drawing at 2x.
Also draws the thermometer's display."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

N = 768
SS = 2
_G = None
def grid():
    global _G
    if _G is None:
        n = N * SS
        v = (np.arange(n) + 0.5) / n * 2 - 1
        X, Y = np.meshgrid(v, -v)      # Y up
        _G = (X.astype(np.float32), Y.astype(np.float32))
    return _G

BASE = dict(look=(0.0, 0.0), open=(1.0, 1.0), lid=(0.0, 0.0), lower=(0.0, 0.0), es=1.0, ps=1.0, happy=0.0,
            brow=(0.0, 0.0), browa=(0.0, 0.0), browalpha=1.0,     # brow height offset, brow angle (+ = angry, inner end down)
            smile=0.0, mopen=0.0, mwidth=1.0, mx=0.0, sweat=0.0, sweat2=0.0, blush=0.0, tears=0.0)

def _seg(X, Y, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0; L2 = dx * dx + dy * dy + 1e-9
    t = np.clip(((X - x0) * dx + (Y - y0) * dy) / L2, 0, 1)
    return np.hypot(X - x0 - t * dx, Y - y0 - t * dy)

def draw(p, style='kid'):
    q = dict(BASE); q.update(p)
    X0, Y0 = grid(); n = X0.shape[0]
    img = np.zeros(X0.shape + (4,), np.float32)
    def box(x0, x1, y0, y1):
        """sub-grid for a feature's bounding box (normalised coords), so each mask is computed only where it can be"""
        c0 = int(max(0, (x0 + 1) / 2 * n)); c1 = int(min(n, (x1 + 1) / 2 * n + 1))
        r0 = int(max(0, (1 - y1) / 2 * n)); r1 = int(min(n, (1 - y0) / 2 * n + 1))
        sl = (slice(r0, r1), slice(c0, c1))
        return X0[sl], Y0[sl], sl
    def paint(mask, col, a=1.0, sl=None):
        m = mask.astype(np.float32) * a
        im = img[sl]
        im[..., :3] = im[..., :3] * (1 - m[..., None]) + np.array(col, np.float32) * m[..., None]
        im[..., 3] = im[..., 3] * (1 - m) + m
    BLACK = (0.02, 0.02, 0.025)
    # ---------------------------------------------------------------- blush
    if q['blush'] > 0.01:
        for side in (1, -1):
            X, Y, sl = box(side * 0.40 - 0.16, side * 0.40 + 0.16, -0.28, -0.12)
            paint(((X - side * 0.40) / 0.15) ** 2 + ((Y + 0.20) / 0.07) ** 2 <= 1, (1.0, 0.35, 0.35), 0.55 * q['blush'], sl)
    # ---------------------------------------------------------------- eyes
    for i, side in enumerate((-1, 1)):          # -1 = image left = character's right eye
        es = q['es']; cx, cy = side * 0.33, 0.08
        rx, ry = 0.19 * es, 0.24 * es; t = 0.05
        X, Y, sl = box(cx - rx - 0.2, cx + rx + 0.2, cy - ry - 0.3, cy + ry + 0.42)
        op = q['open'][i] * (1 - q['happy'])
        up = cy + ry - 1.2 * ry * (1 - op)
        lo = cy - ry + 0.8 * ry * (1 - op) + q['lower'][i] * ry * 0.9
        ang = q['lid'][i]
        lidY = up + np.tan(np.radians(ang)) * (X - cx) * side   # + angle: inner corner lower (angry)
        Eo = ((X - cx) / (rx + t)) ** 2 + ((Y - cy) / (ry + t)) ** 2 <= 1
        Ew = ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2 <= 1
        vis_o = Eo & (Y <= lidY + t) & (Y >= lo - t)
        vis_w = Ew & (Y <= lidY) & (Y >= lo)
        a_lid = 1 - q['happy']
        paint(vis_o, BLACK, a_lid, sl)
        paint(vis_w, (1, 1, 1), a_lid, sl)
        pr = 0.105 * q['ps']
        px = cx + q['look'][0] * rx * 0.5; py = cy + q['look'][1] * ry * 0.45
        paint(((X - px) ** 2 + (Y - py) ** 2 <= pr ** 2) & vis_w, BLACK, a_lid, sl)
        paint(((X - (px - 0.36 * pr)) ** 2 + (Y - (py + 0.36 * pr)) ** 2 <= (0.36 * pr) ** 2) & vis_w, (1, 1, 1), a_lid, sl)
        if q['happy'] > 0.01:
            ax = np.clip((X - cx) / rx, -1, 1)
            arcY = cy - 0.02 + 0.10 * (1 - ax ** 2)
            arc = (np.abs(Y - arcY) < 0.035) & (np.abs(X - cx) < rx * 0.95)
            arc |= ((X - (cx - rx * 0.95)) ** 2 + (Y - (cy - 0.02)) ** 2 < 0.035 ** 2) | ((X - (cx + rx * 0.95)) ** 2 + (Y - (cy - 0.02)) ** 2 < 0.035 ** 2)
            paint(arc, BLACK, q['happy'], sl)
        if style == 'mom':
            d = np.full(X.shape, 9.0, np.float32)
            for a in (30, 55):     # two lashes growing out of the outline, outer upper side
                ar = np.radians(a)
                x0 = cx + side * (rx + t * 0.6) * np.cos(ar); y0 = min(cy + (ry + t * 0.6) * np.sin(ar), up + t * 0.3)
                d = np.minimum(d, _seg(X, Y, x0, y0, x0 + side * 0.08 * np.cos(ar + 0.3), y0 + 0.08 * np.sin(ar + 0.3)))
            paint(d < 0.017, BLACK, a_lid, sl)
        if q['tears'] > 0.01:
            paint(((X - (cx + side * 0.05)) / 0.05) ** 2 + ((Y - (cy - ry - 0.12)) / 0.09) ** 2 <= 1, (0.45, 0.78, 1.0), q['tears'], sl)
        if q['browalpha'] > 0.01:
            bh = cy + 0.24 * es + 0.13 + q['brow'][i]
            ba = np.radians(q['browa'][i])
            hl = 0.15; bx0, bx1 = cx - hl, cx + hl
            inner = -side
            y_in = bh - np.sin(ba) * hl; y_out = bh + np.sin(ba) * hl
            d = _seg(X, Y, bx0, y_in, bx1, y_out) if inner < 0 else _seg(X, Y, bx0, y_out, bx1, y_in)
            paint(d < (0.042 if style == 'kid' else 0.038), BLACK, q['browalpha'], sl)
    # ---------------------------------------------------------------- mouth
    w = 0.20 * q['mwidth']; mx = q['mx']; my = -0.46
    X, Y, sl = box(mx - w - 0.05, mx + w + 0.05, my - 0.45, my + 0.2)
    xs = np.clip((X - mx) / w, -1, 1)
    yu = my + q['smile'] * 0.11 * xs ** 2 - q['smile'] * 0.03
    prof = np.sqrt(np.clip(1 - xs ** 2, 0, 1))
    depth = q['mopen'] * (0.30 + 0.06 * max(q['smile'], 0))
    yl = yu - depth * prof
    inx = np.abs(X - mx) <= w
    th = 0.040
    line = inx & (Y <= yu + th / 2) & (Y >= yl - th / 2)
    ends = ((X - (mx - w)) ** 2 + (Y - (my + q['smile'] * 0.08)) ** 2 < (th / 2) ** 2) | ((X - (mx + w)) ** 2 + (Y - (my + q['smile'] * 0.08)) ** 2 < (th / 2) ** 2)
    lip = (0.55, 0.08, 0.18) if style == 'mom' else BLACK
    paint(line | ends, lip, 1.0, sl)
    if q['mopen'] > 0.02:
        inner = inx & (Y < yu - th / 2) & (Y > yl + th / 2)
        paint(inner, (0.28, 0.04, 0.07), 1.0, sl)
        paint(inner & (Y > yu - th / 2 - 0.055), (1, 1, 1), 1.0, sl)
        paint(inner & (((X - mx) / (w * 0.6)) ** 2 + ((Y - (yl + 0.02)) / max(depth * 0.45, 0.01)) ** 2 <= 1), (0.95, 0.42, 0.48), 1.0, sl)
    # ---------------------------------------------------------------- sweat drops
    for amt, sx, sy in ((q['sweat'], -0.78, 0.18), (q['sweat2'], 0.80, 0.30)):
        if amt < 0.01: continue
        dy = sy - 0.06 * (1 - amt)
        r = 0.075
        X, Y, sl = box(sx - 0.12, sx + 0.12, dy - 0.12, dy + 0.26)
        body = ((X - sx) ** 2 + (Y - dy) ** 2 <= r ** 2) | ((Y > dy) & (Y < dy + 2.2 * r) & (np.abs(X - sx) <= r * (1 - (Y - dy) / (2.2 * r))))
        outl = ((X - sx) ** 2 + (Y - dy) ** 2 <= (r + 0.018) ** 2) | ((Y > dy) & (Y < dy + 2.2 * r + 0.03) & (np.abs(X - sx) <= (r + 0.018) * (1 - (Y - dy) / (2.2 * r + 0.03))))
        paint(outl, (0.05, 0.25, 0.55), amt, sl)
        paint(body, (0.40, 0.78, 1.0), amt, sl)
        paint((X - (sx - 0.025)) ** 2 + (Y - (dy + 0.02)) ** 2 <= 0.022 ** 2, (1, 1, 1), amt, sl)
    out = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), 'RGBA')
    return out.resize((N, N), Image.BOX)

def thermo(value, font, w=512, h=256):
    """LCD display of the thermometer: '98.6°' etc."""
    im = Image.new('RGB', (w, h), (150, 190, 165))
    d = ImageDraw.Draw(im)
    txt = (f'{value:.1f}' if value < 100 else f'{value:.0f}') + '°'
    col = (20, 30, 25) if value < 100.5 else (200, 10, 10)
    size = int(h * 0.72); f = ImageFont.truetype(font, size)
    bb = d.textbbox((0, 0), txt, font=f)
    while bb[2] - bb[0] > w * 0.9:
        size = int(size * 0.92); f = ImageFont.truetype(font, size); bb = d.textbbox((0, 0), txt, font=f)
    d.text(((w - (bb[2] - bb[0])) / 2 - bb[0], (h - (bb[3] - bb[1])) / 2 - bb[1]), txt, font=f, fill=col)
    return im

if __name__ == '__main__':
    import sys, time
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/faces.png'
    tests = [
        ('kid', {}), ('kid', dict(look=(0.6, 0.2), smile=0.8, lid=(-10, -10))),
        ('kid', dict(es=1.3, ps=0.55, mopen=0.5, smile=-0.6, sweat=1, browa=(-15, -15), brow=(0.06, 0.06))),
        ('kid', dict(happy=1, smile=1, mopen=0.7, blush=1)), ('kid', dict(open=(0.45, 0.45), smile=-0.8, browa=(-20, -20), lower=(0.1, 0.1))),
        ('mom', {}), ('mom', dict(browa=(25, 25), lid=(20, 20), smile=-0.7, open=(0.8, 0.8))),
        ('mom', dict(open=(0.35, 1.0), browa=(25, -20), brow=(-0.03, 0.08), smile=-0.3, look=(-0.4, 0))),
        ('mom', dict(es=1.3, ps=0.5, mopen=0.9, browa=(-20, -20), brow=(0.1, 0.1))), ('mom', dict(open=(0.5, 0.5), smile=0.7, browa=(-5, -5))),
    ]
    t0 = time.time(); tiles = [draw(p, s).resize((256, 256)) for s, p in tests]
    print('per face', (time.time() - t0) / len(tests))
    sheet = Image.new('RGBA', (256 * 5, 512), (250, 215, 60, 255))
    for i, t in enumerate(tiles):
        bg = Image.new('RGBA', (256, 256), (250, 215, 60, 255) if i < 5 else (235, 190, 150, 255))
        sheet.paste(Image.alpha_composite(bg, t), ((i % 5) * 256, (i // 5) * 256))
    sheet.save(out)
