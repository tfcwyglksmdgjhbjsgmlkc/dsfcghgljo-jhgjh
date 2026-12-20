"""v11 sound: voices and cartoon sound effects only, NO music (music is added later by hand). Mix to -14 LUFS.
usage: python3 audio11.py TIMELINE.json VOICE_DIR EXT OUT.wav
Env: KID_PITCH (lil bro, default 1.25), MOM_PITCH (mom, default 1.0), NARR_PITCH (title line, default 1.0)."""
import sys, os, json, math, subprocess, re
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timeline import load as load_voice

TLP, VDIR, EXT, OUT = sys.argv[1:5]
KP = float(os.environ.get('KID_PITCH') or 1.25)
MP = float(os.environ.get('MOM_PITCH') or 1.0)
NP = float(os.environ.get('NARR_PITCH') or 1.0)
TL = json.load(open(TLP)); LN = TL['lines']; WHO = TL['who']
SR = 44100; DUR = TL['total']; N = int(SR * DUR) + SR // 10
rng = np.random.default_rng(11)
SFX = np.zeros((N, 2)); VOX = np.zeros((N, 2))
SH = {n: s for n, s in TL['shots']}
def S(name): return SH[name]
def L(k, end=False): return LN[k][1 if end else 0]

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
def noise(sec): return rng.standard_normal(max(1, int(sec * SR)))
def tt_(sec): return np.arange(int(sec * SR)) / SR
def reverb(x, dec=0.6, wet=0.2):
    n = int(dec * SR); ir = rng.standard_normal(n) * np.exp(-np.arange(n) / SR * 6.9 / dec)
    ir = bandpass(ir, 200, 7000); ir /= np.sqrt(np.sum(ir ** 2))
    L_ = len(x) + n; y = np.fft.irfft(np.fft.rfft(x, L_) * np.fft.rfft(ir, L_), L_)
    out = np.zeros(L_); out[:len(x)] += x * (1 - wet); out += y * wet * 1.2
    return out
def pitch(a, r):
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

# ------------------------------------------------------------------ voices (a little room on them, like a bedroom)
venv = np.zeros(N)
for k, (a, b) in LN.items():
    v = load_voice(f'{VDIR}/{k}.{EXT}').astype(np.float64)
    who = WHO[k]
    v = pitch(v, {'kid': KP, 'kidb': KP, 'mom': MP}.get(who, NP))
    v = bandpass(v, 90, 12000)
    v = v / (np.sqrt(np.mean(v ** 2)) + 1e-9) * 0.12
    if who != 'narrator': v = reverb(v, 0.35, 0.1)
    add(VOX, v, a, 1.0, {'mom': 0.08, 'kid': -0.05}.get(who, 0.0))
    i0 = int(a * SR); venv[i0:i0 + len(v)] = 1
kk = int(0.1 * SR); venv = np.convolve(venv, np.ones(kk) / kk, mode='same')

# ------------------------------------------------------------------ cartoon sound effects
def env_ad(sec, att=0.005, dec=10.0):
    t = tt_(sec); return np.minimum(t / att, 1) * np.exp(-t * dec)
def swish(t, dur=0.3, g=0.4, lo=800, hi=7000, pan=0.0):
    n = int(dur * SR); u = np.arange(n) / n
    s = bandpass(noise(dur), lo, hi) * np.sin(np.pi * u ** 0.6) ** 2
    add(SFX, s / (np.abs(s).max() + 1e-9), t, g, pan)
def beep(t, f, dur=0.07, g=0.3):
    tt = tt_(dur); s = np.sign(np.sin(2 * np.pi * f * tt)) * 0.4 + np.sin(2 * np.pi * f * tt) * 0.6
    s *= np.minimum(1, np.minimum(tt / 0.003, (dur - tt) / 0.003))
    add(SFX, bandpass(s, 300, 9000), t, g, 0.1)
def slam(t, g=1.0):
    tt = tt_(1.0)
    s = (np.sin(2 * np.pi * 70 * tt) + 0.6 * np.sin(2 * np.pi * 118 * tt) + 0.3 * np.sin(2 * np.pi * 205 * tt)) * np.exp(-tt * 9)
    s += bandpass(noise(1.0), 200, 5000) * np.exp(-tt * 25) * 0.9
    s += bandpass(noise(1.0), 2000, 8000) * np.exp(-((tt - 0.12) / 0.06) ** 2) * 0.25   # the frame rattles
    add(SFX, reverb(np.tanh(s * 1.4), 0.7, 0.25), t, g, 0.3)
def step(t, g=0.35, heavy=1.0, pan=0.0):
    tt = tt_(0.18)
    s = np.sin(2 * np.pi * np.cumsum(90 * heavy + 60 * np.exp(-tt * 40)) / SR) * np.exp(-tt * 30)
    s += bandpass(rng.standard_normal(len(tt)), 400, 4000) * np.exp(-tt * 60) * 0.3
    add(SFX, s, t, g, pan)
def plop(t, g=0.6):   # flopping onto pillows / blanket
    tt = tt_(0.5)
    s = bandpass(noise(0.5), 80, 1500) * np.exp(-tt * 12) + np.sin(2 * np.pi * np.cumsum(140 * np.exp(-tt * 4) + 50) / SR) * np.exp(-tt * 10) * 0.6
    add(SFX, s, t, g)
def slide(t, f0, f1, dur=0.35, g=0.35, wob=0.0):   # cartoon slide whistle / boing
    tt = tt_(dur); f = np.geomspace(f0, f1, len(tt)) * (1 + wob * np.sin(2 * np.pi * 18 * tt))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / dur) ** 0.5
    add(SFX, s, t, g)
def boing(t, g=0.4):
    tt = tt_(0.5); f = 180 + 260 * np.exp(-tt * 8)
    s = np.sin(2 * np.pi * np.cumsum(f * (1 + 0.25 * np.sin(2 * np.pi * 22 * tt))) / SR) * np.exp(-tt * 6)
    add(SFX, s, t, g)
def drip(t, g=0.35):   # sweat drop: a short rising water 'plip'
    tt = tt_(0.12); s = np.sin(2 * np.pi * np.cumsum(np.geomspace(700, 1900, len(tt))) / SR) * np.exp(-tt * 30)
    add(SFX, s, t, g, -0.3)
def gulp(t, g=0.4):
    tt = tt_(0.22); s = bandpass(noise(0.22), 150, 900) * np.exp(-((tt - 0.08) / 0.04) ** 2)
    s += np.sin(2 * np.pi * np.cumsum(np.geomspace(320, 160, len(tt))) / SR) * np.exp(-((tt - 0.1) / 0.05) ** 2) * 0.6
    add(SFX, s, t, g)
def pop(t, g=0.4, f=600):
    tt = tt_(0.08); s = np.sin(2 * np.pi * np.cumsum(np.geomspace(f, f * 2.5, len(tt))) / SR) * np.exp(-tt * 45)
    add(SFX, s, t, g)
def unplug(t, g=0.5):
    tt = tt_(0.2); s = bandpass(noise(0.2), 1500, 9000) * np.exp(-tt * 70) + np.sin(2 * np.pi * 900 * tt) * np.exp(-tt * 50) * 0.4
    add(SFX, s, t, g, -0.2)
def scratch(t, g=0.55):   # record scratch
    tt = tt_(0.45); f = 300 + 900 * np.abs(np.sin(2 * np.pi * 3.2 * tt)) * np.exp(-tt * 3)
    s = bandpass(noise(0.45), 500, 6000) * 0.5 + np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.3
    add(SFX, bandpass(s, 300, 7000) * np.exp(-tt * 3.5), t, g)
def click(t, g=0.5):
    tt = tt_(0.05); s = bandpass(noise(0.05), 2000, 9000) * np.exp(-tt * 200); add(SFX, s, t, g)
def chirps(t0, t1, g=0.05):   # birds outside, very quiet
    t = t0 + rng.uniform(0.2, 1.0)
    while t < t1:
        for j in range(rng.integers(2, 4)):
            tt = tt_(0.07); f0 = rng.uniform(3200, 4200)
            s = np.sin(2 * np.pi * np.cumsum(f0 + 1400 * np.sin(np.pi * tt / 0.07)) / SR) * np.sin(np.pi * tt / 0.07)
            add(SFX, s, t + j * 0.09, g, rng.uniform(-0.8, 0.8))
        t += rng.uniform(1.0, 2.6)
def roomtone(g=0.012):
    s = bandpass(noise(DUR), 80, 900); add(SFX, np.stack([s, np.roll(s, 4000)], 1), 0, g)

CTA = S('cta')
roomtone(); chirps(0, CTA)
# hook: sneaky eye dart
pop(S('hook') + 0.62, 0.3, 900); swish(S('hook') + 0.6, 0.18, 0.15)
# the thermometer races up: beeps rising, a long beep at 200
t0 = S('thermo')
for i, dt in enumerate(np.arange(0.12, 0.78, 0.06)): beep(t0 + dt, 1400 + i * 120, 0.035, 0.22)
beep(t0 + 0.8, 2600, 0.35, 0.3)
# the door bursts open
slam(S('door') + 0.2, 1.0); swish(S('door') + 0.1, 0.25, 0.4, 300, 3000, 0.3)
for i, dt in enumerate((0.38, 0.62)): step(S('door') + dt, 0.45, 1.0, 0.3)
# he flops back on the pillows
plop(S('sick') + 0.18, 0.7); swish(S('sick') + 0.05, 0.25, 0.25)
# mom walks in (heavy steps) and puts her hand out
for i in range(4): step(S('see') + 0.02 + i * 0.23, 0.45, 1.0, 0.2)
swish(S('see') + 0.85, 0.22, 0.25)
# insert: a beep as she reads it
beep(S('read') + 0.12, 2600, 0.25, 0.25)
# mom's shock: eyes pop, slide whistle up
pop(S('shock') + 0.12, 0.5, 500); slide(S('shock') + 0.1, 500, 1600, 0.35, 0.3)
# he lies: gulp + sweat drops
gulp(S('lie') + 0.15, 0.45); drip(S('lie') + 0.35); drip(S('lie') + 0.62, 0.3)
# mom shrugs
swish(S('okay') + 0.15, 0.25, 0.25)
# YES: boing + pop
boing(S('yes') + 0.05, 0.4); pop(S('yes') + 0.12, 0.35, 800); plop(S('yes') + 0.45, 0.35)
# she pulls the controller out and raises it
step(S('grab') + 0.1, 0.3); unplug(S('grab') + 0.42, 0.55); swish(S('grab') + 0.7, 0.3, 0.4)
# Wait, what?! record scratch
scratch(S('wait') + 0.02, 0.6); plop(S('wait') + 0.12, 0.3)
# bye: he runs off
run = L('K5', True) + 0.15
for i in range(6): step(run + 0.1 + i * 0.12, 0.35 * (1 - i / 7), 1.4, 0.4)
swish(run + 0.05, 0.35, 0.5, 400, 5000, 0.5)
# like prompt: cursor click + pop as the heart fills
click(CTA + 0.75, 0.6); pop(CTA + 0.76, 0.45, 700)

# ------------------------------------------------------------------ mix
def lufs(x):
    sf.write('/tmp/_m.wav', x.astype(np.float32), SR)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', '/tmp/_m.wav', '-af', 'ebur128', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r)[-1])
v_l = lufs(VOX); s_l = lufs(SFX)
SFX *= 10 ** ((v_l - 7 - s_l) / 20)       # effects 7 dB under the voices
mix = VOX + SFX * (1 - 0.25 * np.clip(venv, 0, 1))[:, None]
fl = int(0.03 * SR); mix[:fl] *= np.linspace(0, 1, fl)[:, None]
fo = int(0.3 * SR); mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
for it in range(3):
    g = 10 ** ((-14 - lufs(mix)) / 20); mix *= g
    pk = np.abs(mix).max()
    if pk > 0.89:
        thr = 0.7; a = np.abs(mix); m = a > thr
        mix[m] = np.sign(mix[m]) * (thr + (0.89 - thr) * np.tanh((a[m] - thr) / (0.89 - thr)))
print('voice-effects gap dB', round(lufs(VOX) - lufs(SFX), 1), 'final LUFS', round(lufs(mix), 2), 'peak', round(float(np.abs(mix).max()), 3), '(no music)')
sf.write(OUT, mix.astype(np.float32), SR, subtype='PCM_24')
