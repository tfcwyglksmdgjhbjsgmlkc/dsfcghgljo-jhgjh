"""Build the edit timeline from voice files.
usage: python3 timeline.py VOICE_DIR EXT OUT.json
Lays the lines out with short gaps, computes per-line loudness envelopes (100 Hz) for lip sync, and the shot start times."""
import sys, json, subprocess
import numpy as np

ORDER = ['N1', 'N2', 'N3', 'W1', 'N4', 'T1', 'N5', 'M1', 'N6', 'T2', 'N7', 'N8', 'V1']
GAP = {'N1': 0.15, 'N2': 0.15, 'N3': 0.12, 'W1': 0.2, 'N4': 0.3, 'T1': 0.15, 'N5': 0.2, 'M1': 0.15, 'N6': 0.2, 'T2': 0.15,
       'N7': 0.25, 'N8': 0.3, 'V1': 0.35}
TAIL = 2.6          # the outside shot and the black after the last line
SR = 44100

def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32).copy()
    th = 0.02 * np.abs(a).max()
    idx = np.where(np.abs(a) > th)[0]
    if len(idx): a = a[max(0, idx[0] - int(0.03 * SR)): idx[-1] + int(0.06 * SR)]
    return a

# shot anchors: (shot name, line, fraction of that line's duration)
SHOTS = [
    ('eyes', None, 0.0),        # hook: behind the roofs, under a red moon, two huge red eyes snap open
    ('knock', 'N1', 0.42),      # a long black nail knocks on a front door: knock, knock, knock
    ('walk', 'N2', 0.0),        # wide: the giant vampire glides above the roofs, bats around him
    ('tapwin', 'N3', 0.0),      # the nail taps on a lit window
    ('mom', 'N3', 0.42),        # from beside the lit window: his face right outside, looking in
    ('lips', 'W1', -0.08),      # close on his grin: "Sweetie, it's Mom. Let me in."
    ('wake', 'N4', 0.0),        # her dark bedroom: Mia sits up in bed, tap tap on the glass
    ('window', 'N4', 0.62),     # through the window: her little brother, banging on the glass
    ('bang', 'T1', 0.0),        # close: his face at the glass, "Let me in!"
    ('sleep', 'N5', 0.36),      # but there he is, asleep in the bed beside hers
    ('nicetry', 'M1', -0.15),   # Mia, smug: "Nice try."
    ('curtains', 'N6', 0.0),    # she pulls the curtains shut on his face
    ('crying', 'N6', 0.55),     # outside: he sinks down on the porch roof, crying
    ('cry2', 'T2', -0.05),      # close through the glass: "That's not me in the bed!"
    ('turn', 'N7', -0.1),       # Mia turns around slowly
    ('situp', 'N8', 0.0),       # the boy in the bed sits up; a vampire shadow rises on the wall
    ('reveal', 'V1', -0.2),     # red eyes, fangs: "Thanks for keeping him out."
    ('outside', 'V1', 1.0),     # outside: the real brother at the dark window, red eyes between the curtains
    ('black', 'V1', 1.0),       # (start moved by TAIL_SHOT seconds after the line)
]
def main(vdir, ext, out):
    t = 0.0; lines = {}; env = {}
    for k in ORDER:
        t += GAP[k]
        a = load(f'{vdir}/{k}.{ext}')
        d = len(a) / SR
        lines[k] = [round(t, 4), round(t + d, 4)]
        hop = SR // 100
        n = len(a) // hop
        r = np.sqrt(np.mean(a[:n * hop].reshape(n, hop) ** 2, 1)) if n else np.zeros(1)
        env[k] = [round(float(x), 4) for x in (r / (r.max() + 1e-9))]
        t += d
    total = t + TAIL
    shots = []
    for name, ln, fr in SHOTS:
        if ln is None: st = 0.0
        else:
            a, b = lines[ln]; st = a + fr * (b - a)
        if name == 'outside': st = b + 0.25
        if name == 'black': st = b + 1.85
        shots.append([name, round(st, 4)])
    json.dump(dict(lines=lines, env=env, shots=shots, total=round(total, 4), order=ORDER), open(out, 'w'), indent=1)
    print('total', round(total, 2), 's;', len(shots), 'shots')
    for i, (n, s) in enumerate(shots):
        e = shots[i + 1][1] if i + 1 < len(shots) else total
        print(f'  {n:11s} {s:6.2f} {e - s:5.2f}')

if __name__ == '__main__':
    main(*sys.argv[1:4])
