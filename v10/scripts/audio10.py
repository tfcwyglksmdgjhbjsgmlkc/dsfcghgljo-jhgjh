"""Vampire short sound: voices and sound effects only, NO music (music is added later by hand). Mix to -14 LUFS.
usage: python3 audio10.py TIMELINE.json VOICE_DIR EXT OUT.wav
Env: GIANT_PITCH (the vampire's own voice, default 0.8), MOM_PITCH (his copied sweet voice, default 1.0),
MIA_PITCH, THEO_PITCH (default 1.0)."""
import sys, os, json, math, subprocess, re
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timeline import load as load_voice

TLP, VDIR, EXT, OUT = sys.argv[1:5]
GP = float(os.environ.get('GIANT_PITCH') or 0.8)
WP = float(os.environ.get('MOM_PITCH') or 1.0)
MP = float(os.environ.get('MIA_PITCH') or 1.0)
TP = float(os.environ.get('THEO_PITCH') or 1.0)
TL = json.load(open(TLP)); LN = TL['lines']
SR = 44100; DUR = TL['total']; N = int(SR * DUR) + SR // 10
rng = np.random.default_rng(9)
SFX = np.zeros((N, 2)); VOX = np.zeros((N, 2))
SH = {n: s for n, s in TL['shots']}
SHN = [n for n, s in TL['shots']]
def S(name): return SH[name]
def D(name):
    i = SHN.index(name); return (SH[SHN[i + 1]] if i + 1 < len(SHN) else DUR) - SH[name]

def bandpass(x, lo, hi, order=4):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); m = np.ones_like(f)
    if lo: m *= 1 / (1 + (lo / np.maximum(f, 1e-3)) ** order)
    if hi: m *= 1 / (1 + (f / hi) ** order)
    return np.fft.irfft(X * m, len(x))
def add(bus, sig, t0, g=1.0, pan=0.0):
    i = int(round(t0 * SR))
    if sig.ndim == 1:
        gl = g * math.cos((pan + 1) * math.pi / 4) * 1.414; gr = g * math.sin((pan + 1) * math.pi / 4) * 1.414
        sig = np.stack([sig * gl, sig * gr], 1)
    else: sig = sig * g
    if i < 0: sig = sig[-i:]; i = 0
    n = min(len(sig), N - i)
    if n > 0: bus[i:i + n] += sig[:n]
def hz(m): return 440 * 2 ** ((m - 69) / 12)
def noise(sec): return rng.standard_normal(max(1, int(sec * SR)))
def reverb(x, dec=1.8, wet=0.35, pre=0.02):
    n = int(dec * SR); ir = rng.standard_normal(n) * np.exp(-np.arange(n) / SR * 6.9 / dec)
    ir = bandpass(ir, 150, 6000); ir /= np.sqrt(np.sum(ir ** 2))
    L = len(x) + n; X = np.fft.rfft(x, L); y = np.fft.irfft(X * np.fft.rfft(ir, L), L)
    out = np.zeros(L); out[:len(x)] += x * (1 - wet)
    k = int(pre * SR); out[k:] += y[:L - k] * wet * 1.5
    return out

def pitch(a, r):
    """pitch by ratio r, same length (ffmpeg asetrate + atempo)."""
    if abs(r - 1) < 1e-3: return a
    sf.write('/tmp/_p_in.wav', a.astype(np.float32), SR)
    t = 1 / r; chain = []
    while t > 2.0: chain.append('atempo=2.0'); t /= 2
    while t < 0.5: chain.append('atempo=0.5'); t /= 0.5
    chain.append(f'atempo={t:.5f}')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', '/tmp/_p_in.wav', '-af',
                    f'asetrate={int(SR * r)},aresample={SR},' + ','.join(chain), '/tmp/_p_out.wav'], check=True)
    b, _ = sf.read('/tmp/_p_out.wav')
    if b.ndim > 1: b = b.mean(1)
    out = np.zeros(len(a)); n = min(len(a), len(b)); out[:n] = b[:n]
    return out

# ------------------------------------------------------------------ voices
venv = np.zeros(N)
for k, (a, b) in LN.items():
    v = load_voice(f'{VDIR}/{k}.{EXT}').astype(np.float64)
    if k[0] == 'V':                     # the vampire's own voice, out of the boy's mouth: low, doubled, roomy
        v = pitch(v, GP); v = bandpass(v, 60, 9000)
        v = v + bandpass(pitch(v, 0.5) * 0.3, 40, 600)
    elif k[0] == 'W':                   # his copied sweet voice, with a ghost of his real one under it
        v = pitch(v, WP); v = bandpass(v, 120, 11000)
        v = v + bandpass(pitch(v, 0.55) * 0.12, 50, 900)
    elif k[0] in 'MT':
        v = pitch(v, MP if k[0] == 'M' else TP); v = bandpass(v, 120, 12000)
    else:
        v = bandpass(v, 80, 12000)
    v = v / (np.sqrt(np.mean(v ** 2)) + 1e-9) * 0.12
    if k[0] in 'VW':
        w = reverb(v, 2.2 if k[0] == 'V' else 1.4, 0.3, 0.03); add(VOX, w / (np.sqrt(np.mean(w ** 2)) + 1e-9) * 0.12, a, 1.0)
    elif k[0] == 'T':                   # outside, through the glass
        w = bandpass(v, 200, 6000); add(VOX, w / (np.sqrt(np.mean(w ** 2)) + 1e-9) * 0.12, a, 1.0, -0.1)
    else:
        add(VOX, v, a, 1.0, 0.1 if k[0] == 'M' else 0.0)
    i0 = int(a * SR); venv[i0:i0 + len(v)] = 1
kk = int(0.12 * SR); venv = np.convolve(venv, np.ones(kk) / kk, mode='same')

# ------------------------------------------------------------------ sound effects (no music)
def whoosh(t, dur=0.55, g=0.5, lo=300, hi=4000, pan=0.0):
    n = int(dur * SR); u = np.arange(n) / n
    s = bandpass(noise(dur), lo, hi) * np.sin(np.pi * u ** 0.7) ** 2
    s += 0.25 * np.sin(2 * np.pi * np.cumsum(np.linspace(180, 90, n)) / SR) * np.sin(np.pi * u) ** 2
    add(SFX, s / (np.abs(s).max() + 1e-9), t - dur * 0.55, g, pan)
def boom(t, g=1.0, dur=2.5, f0=55):
    n = int(dur * SR); tt = np.arange(n) / SR
    s = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 0.6 * np.exp(-tt * 6))) / SR) * np.exp(-tt * 2.2)
    s += bandpass(noise(dur), 30, 300) * np.exp(-tt * 3) * 0.6
    add(SFX, np.tanh(s * 1.5) * 0.8, t, g)
def door_knock(t, g=0.8, pan=0.0):
    """a heavy knock on a wooden door"""
    n = int(0.5 * SR); tt = np.arange(n) / SR
    s = (np.sin(2 * np.pi * 110 * tt) + 0.7 * np.sin(2 * np.pi * 173 * tt) + 0.4 * np.sin(2 * np.pi * 291 * tt)) * np.exp(-tt * 22)
    s += bandpass(noise(0.5), 300, 3000) * np.exp(-tt * 60) * 0.8
    add(SFX, reverb(s, 0.9, 0.25), t, g, pan)
def glass_tap(t, g=0.6, pan=0.0):
    """a nail or knuckle on window glass"""
    n = int(0.35 * SR); tt = np.arange(n) / SR
    s = (np.sin(2 * np.pi * 1850 * tt) * 0.5 + np.sin(2 * np.pi * 3120 * tt) * 0.3 + np.sin(2 * np.pi * 260 * tt)) * np.exp(-tt * 28)
    s += bandpass(noise(0.35), 2000, 9000) * np.exp(-tt * 70) * 0.4
    add(SFX, reverb(s, 0.8, 0.2), t, g, pan)
def bang(t, g=0.6, pan=0.0):
    """a small fist on the glass"""
    n = int(0.4 * SR); tt = np.arange(n) / SR
    s = (np.sin(2 * np.pi * 140 * tt) + 0.5 * np.sin(2 * np.pi * 620 * tt) * np.exp(-tt * 40)) * np.exp(-tt * 18)
    s += bandpass(noise(0.4), 800, 6000) * np.exp(-tt * 50) * 0.5
    add(SFX, s, t, g, pan)
def wind(t0, t1, g):
    n = int((t1 - t0) * SR)
    if n <= 0: return
    tt = np.arange(n) / SR
    s = bandpass(noise(t1 - t0), 250, 1400) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.17 * tt + 1) * np.sin(2 * np.pi * 0.07 * tt))
    e = np.ones(n); k = min(n // 3, int(0.4 * SR)); e[:k] = np.linspace(0, 1, k); e[-k:] = np.linspace(1, 0, k)
    s2 = np.stack([s * e, np.roll(s, 3000) * e], 1)
    add(SFX, s2 / (np.sqrt(np.mean(s2 ** 2)) + 1e-9) * 0.08, t0, g)
def flaps(t0, t1, g=0.12):
    """bats: leathery wing flaps and tiny squeaks"""
    t = t0
    while t < t1:
        n = int(0.08 * SR); tt = np.arange(n) / SR
        s = bandpass(rng.standard_normal(n), 200, 1800) * np.exp(-tt * 40)
        add(SFX, s, t, g * rng.uniform(0.4, 1), rng.uniform(-0.8, 0.8)); t += rng.uniform(0.06, 0.14)
        if rng.random() < 0.08:
            n = int(0.06 * SR); tt = np.arange(n) / SR
            add(SFX, np.sin(2 * np.pi * np.cumsum(np.linspace(7000, 5200, n)) / SR) * np.exp(-tt * 50) * 0.25, t, g, rng.uniform(-0.8, 0.8))
def heartbeat(t0, t1, bpm=88, g=0.5):
    t = t0
    while t < t1:
        for off, a_ in ((0, 1.0), (0.17, 0.7)):
            n = int(0.25 * SR); tt = np.arange(n) / SR
            add(SFX, np.sin(2 * np.pi * np.cumsum(48 + 30 * np.exp(-tt * 25)) / SR) * np.exp(-tt * 16) * a_, t + off, g)
        t += 60 / bpm; bpm += 6
def creak(t, dur=0.9, g=0.4):
    n = int(dur * SR); tt = np.arange(n) / SR
    s = bandpass(np.sign(np.sin(2 * np.pi * np.cumsum(70 + 35 * np.sin(2 * np.pi * 1.7 * tt)) / SR)), 200, 2500)
    add(SFX, s * np.sin(np.pi * tt / dur) * 0.25, t, g)
def swish(t, dur=0.7, g=0.4):   # curtain rings sliding + cloth
    n = int(dur * SR); tt = np.arange(n) / SR
    s = bandpass(noise(dur), 1500, 8000) * np.sin(np.pi * tt / dur) * 0.5
    s += sum(np.sin(2 * np.pi * f * tt) * np.exp(-((tt - c) / 0.02) ** 2) for f, c in ((3400, 0.1), (3900, 0.25), (3600, 0.42))) * 0.3
    add(SFX, s, t, g, -0.2)
def stinger(t, g=0.7):   # a sharp, dry impact (sound design, not music)
    n = int(1.5 * SR); tt = np.arange(n) / SR
    s = bandpass(noise(1.5), 60, 5000) * np.exp(-tt * 7) + np.sin(2 * np.pi * 42 * tt) * np.exp(-tt * 3)
    add(SFX, reverb(s, 1.8, 0.35), t, g)

wind(0, DUR - 0.5, 0.9)
for nm in SHN:
    if nm in ('black', 'bang', 'cry2', 'nicetry', 'turn'): continue
    whoosh(S(nm), 0.45, 0.25, pan=rng.uniform(-0.4, 0.4))
# the eyes open
stinger(S('eyes') + 0.22, 0.8); flaps(0.0, S('knock'), 0.1)
# knock knock knock on the door
for t0 in (0.22, 0.52, 0.82): door_knock(S('knock') + t0, 0.95, -0.1)
flaps(S('walk'), S('tapwin'), 0.14); boom(S('walk') + 0.1, 0.5, 2.5, 40)
for t0 in (0.18, 0.5): glass_tap(S('tapwin') + t0, 0.8, 0.2)
# tap tap on her window, then he bangs
for t0 in (0.25, 0.5, 0.75): glass_tap(S('wake') + t0, 0.7, -0.3)
t = S('window')
while t < S('sleep') - 0.2:
    bang(t, 0.5 + 0.2 * rng.random(), -0.2); t += math.pi / 15 * 2   # his fists hit the glass twice per arm swing
for t0 in (0.15, 0.45): bang(S('sleep') + t0, 0.25, -0.5)
swish(S('curtains') + 0.25, 0.85, 0.6)
heartbeat(S('turn'), S('reveal') + 0.3, 80, 0.45)
creak(S('situp') + 0.1, 1.2, 0.55)
stinger(S('reveal') + 0.05, 0.9)
boom(S('reveal') + 0.05, 0.6, 2.5, 38)
for t0 in (0.5, 0.9): bang(S('outside') + t0, 0.3, 0.0)

# ------------------------------------------------------------------ mix
def lufs(x):
    sf.write('/tmp/_m.wav', x.astype(np.float32), SR)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', '/tmp/_m.wav', '-af', 'ebur128', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r)[-1])
v_l = lufs(VOX); s_l = lufs(SFX)
SFX *= 10 ** ((v_l - 8 - s_l) / 20)       # effects 8 dB under the voices
mix = VOX + SFX * (1 - 0.3 * np.clip(venv, 0, 1))[:, None]
e0 = int(S('black') * SR) + int(0.5 * SR)     # fade out in the black
if e0 < N: mix[e0:] *= np.linspace(1, 0, N - e0)[:, None] ** 2
fl = int(0.05 * SR); mix[:fl] *= np.linspace(0, 1, fl)[:, None]
for it in range(3):
    g = 10 ** ((-14 - lufs(mix)) / 20); mix *= g
    pk = np.abs(mix).max()
    if pk > 0.89:
        thr = 0.7; a = np.abs(mix); m = a > thr
        mix[m] = np.sign(mix[m]) * (thr + (0.89 - thr) * np.tanh((a[m] - thr) / (0.89 - thr)))
print('voice-effects gap dB', round(lufs(VOX) - lufs(SFX), 1), 'final LUFS', round(lufs(mix), 2), 'peak', round(float(np.abs(mix).max()), 3), '(no music)')
sf.write(OUT, mix.astype(np.float32), SR, subtype='PCM_24')
