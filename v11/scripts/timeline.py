"""Build the edit timeline from the voice files.
usage: python3 timeline.py VOICE_DIR EXT OUT.json
Lays the lines out with acting gaps, keeps a loudness envelope per line (100 Hz) for lip sync, and places the shots.
Rhythm from the reference: one line per shot, about 2-2.4 s per dialogue shot, faster cuts at the start."""
import sys, json, subprocess
import numpy as np

ORDER = ['T0', 'M1', 'K1', 'M2', 'M3', 'K2', 'M4', 'K3', 'M5', 'K4', 'K5']
WHO = {'T0': 'narrator', 'M1': 'mom', 'K1': 'kid', 'M2': 'mom', 'M3': 'mom', 'K2': 'kid', 'M4': 'mom', 'K3': 'kid', 'M5': 'mom', 'K4': 'kid', 'K5': 'kidb'}
GAP = {'T0': 0.2, 'M1': 0.8, 'K1': 0.8, 'M2': 0.75, 'M3': 1.05, 'K2': 0.8, 'M4': 0.8, 'K3': 0.5, 'M5': 0.8, 'K4': 0.6, 'K5': 1.0}
TAIL = 0.55          # after the last line, before the like prompt
CTA = 1.7            # blur + heart
SR = 44100

def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32).copy()
    th = 0.02 * np.abs(a).max()
    idx = np.where(np.abs(a) > th)[0]
    if len(idx): a = a[max(0, idx[0] - int(0.03 * SR)): idx[-1] + int(0.06 * SR)]
    return a

# (shot, line, seconds from that line's start; 'end' = from its end)
SHOTS = [
    ('hook', None, 0.0),        # lil bro in bed, sneaky, holds the thermometer to the lamp bulb (title caption)
    ('thermo', 'T0', 1.05),     # insert: the number races 98.6 -> 200
    ('door', 'M1', -0.6),       # the door bursts open: mom, hands on hips, "Why aren't you ready for school?!"
    ('sick', 'K1', -0.3),       # he flops back on the pillows, hand on his forehead
    ('see', 'M2', -0.35),       # mom walks in, squinting, hand out
    ('read', ('M2', 'end'), 0.2),  # insert: the thermometer in her hand reads 200
    ('shock', 'M3', -0.2),      # mom close-up, huge eyes
    ('lie', 'K2', -0.3),        # high angle on him: sweat drops, nervous smile
    ('okay', 'M4', -0.3),       # mom, arms crossed, calm little smile
    ('yes', 'K3', -0.2),        # he throws both fists up
    ('grab', 'M5', -0.55),      # at the TV she pulls the controller out and holds it up
    ('wait', 'K4', -0.25),      # he shoots upright, shocked
    ('bye', 'K5', -0.55),       # dressed, backpack on, in the doorway: "I feel great! Bye!" and he runs
    ('cta', ('K5', 'end'), TAIL),  # blur + like heart (added in post over the last shot)
]

def main(vdir, ext, out):
    t = 0.0; lines = {}; env = {}
    for k in ORDER:
        t += GAP[k]
        a = load(f'{vdir}/{k}.{ext}')
        d = len(a) / SR
        lines[k] = [round(t, 4), round(t + d, 4)]
        hop = SR // 100; n = len(a) // hop
        r = np.sqrt(np.mean(a[:n * hop].reshape(n, hop) ** 2, 1)) if n else np.zeros(1)
        env[k] = [round(float(x), 4) for x in (r / (r.max() + 1e-9))]
        t += d
    total = lines[ORDER[-1]][1] + TAIL + CTA
    shots = []
    for name, ln, off in SHOTS:
        if ln is None: st = 0.0
        elif isinstance(ln, tuple): st = lines[ln[0]][1] + off
        else: st = lines[ln][0] + off
        shots.append([name, round(st, 4)])
    json.dump(dict(lines=lines, env=env, shots=shots, total=round(total, 4), order=ORDER, who=WHO), open(out, 'w'), indent=1)
    print('total', round(total, 2), 's;', len(shots), 'shots')
    for i, (n, s) in enumerate(shots):
        e = shots[i + 1][1] if i + 1 < len(shots) else total
        print(f'  {n:8s} {s:6.2f} {e - s:5.2f}')

if __name__ == '__main__':
    main(*sys.argv[1:4])
