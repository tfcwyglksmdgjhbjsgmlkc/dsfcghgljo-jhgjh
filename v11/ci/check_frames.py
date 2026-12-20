"""Glitch check on every finished frame: all frames present, no white or empty frames,
no black frames outside the planned black ending, no sudden full-frame flashes (a planned cut to a brighter or darker shot is fine).
usage: python3 check_frames.py POST_DIR TIMELINE.json FPS"""
import sys, os, json, math
import numpy as np
from PIL import Image
d, tlp, fps = sys.argv[1], sys.argv[2], float(sys.argv[3])
n = int(math.ceil(json.load(open(tlp))['total'] * fps))
missing = [f for f in range(n) if not os.path.exists(f'{d}/{f:05d}.jpg')]
if missing: sys.exit(f'{len(missing)} frames are missing, first: {missing[:10]}')
bad = []
metas = [json.load(open(f'{d}/{f:05d}.json')) for f in range(n)]
means = []
for f in range(n):
    meta = metas[f]
    a = np.asarray(Image.open(f'{d}/{f:05d}.jpg').convert('L').resize((90, 160)), np.float32)
    m, sd = a.mean(), a.std(); means.append(m)
    if meta.get('black'):
        if m > 3: bad.append((f, 'planned black frame is not black'))
    else:
        if m > 235: bad.append((f, f'white frame (mean {m:.0f})'))
        if m < 0.6: bad.append((f, f'black frame (mean {m:.1f})'))
        if sd < 0.5: bad.append((f, f'flat frame (std {sd:.1f})'))
for f in range(1, n):
    if metas[f].get('black') or abs(means[f] - means[f - 1]) <= 90: continue
    # a planned cut (night to morning) is fine when the new shot keeps that brightness; a one-frame flash is not
    cut = metas[f].get('shot') != metas[f - 1].get('shot')
    holds = f + 1 < n and metas[f + 1].get('shot') == metas[f].get('shot') and abs(means[f + 1] - means[f]) < 40
    if not (cut and holds): bad.append((f, f'flash: brightness jump {means[f - 1]:.0f} -> {means[f]:.0f}'))
if True:
    first = np.asarray(Image.open(f'{d}/00000.jpg').convert('L'), np.float32).mean()
    if first > 200: bad.append((0, 'first frame is white'))
for b in bad: print('PROBLEM frame', b[0], b[1])
if bad: sys.exit(f'{len(bad)} frames failed the glitch check')
print('all', n, 'frames passed the glitch check')
