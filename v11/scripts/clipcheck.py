"""Finds arms and hands passing through things, without rendering.
usage: python3.11 clipcheck.py -- BLEND TIMELINE FPS [OUT.json|-] [FIRST LAST]
Every frame: points spread over each visible character's arm and hand blocks are tested against the furniture,
the door, the TV, the other character, and the character's own head and torso.
A point deeper than 2 cm inside another closed mesh counts as passing through."""
import bpy, sys, os, json, math
from mathutils import Vector
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
a = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=a[0])
import shots
shots.load(a[1], a[0]); fps = float(a[2]); out = a[3] if len(a) > 3 and a[3] != '-' else None
TL = json.load(open(a[1])); n = int(math.ceil(TL['total'] * fps))
F0 = int(a[4]) if len(a) > 4 else 0; F1 = int(a[5]) if len(a) > 5 else n
DEPTH = 0.02
shots.set_face = lambda *x, **k: None          # faces don't matter here (faster)
shots.thermo = lambda *x, **k: None
O = bpy.data.objects
SET = [O[x] for x in ('bed_frame', 'bed_head', 'bed_foot', 'mattress', 'pillow', 'pillow2', 'blanket', 'stand', 'lamp_base',
                      'lamp_stem', 'lamp_shade', 'tv', 'tv_stand', 'console', 'door', 'desk')]

def pts_box(o, k=3):
    bb = [Vector(c) for c in o.bound_box]
    lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    mw = o.matrix_world; out = []
    for i in range(k):
        for j in range(k):
            for l in range(k):
                f = Vector((i / (k - 1), j / (k - 1), l / (k - 1)))
                out.append(mw @ Vector((lo.x + (hi.x - lo.x) * f.x, lo.y + (hi.y - lo.y) * f.y, lo.z + (hi.z - lo.z) * f.z)))
    return out
def depth_in(o, p):
    mwi = o.matrix_world.inverted()
    ok, loc, nor, idx = o.closest_point_on_mesh(mwi @ p)
    if not ok: return 0.0
    d = (mwi @ p) - loc
    return (o.matrix_world.to_3x3() @ d).length if d.dot(nor) < 0 else 0.0
def near(o, pts, pad=0.05):
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb))) - Vector((pad,) * 3)
    hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb))) + Vector((pad,) * 3)
    return [p for p in pts if lo.x <= p.x <= hi.x and lo.y <= p.y <= hi.y and lo.z <= p.z <= hi.z]
def meshes(c):
    out = []; st = [O[c]]
    while st:
        o = st.pop(); st.extend(o.children)
        if o.type == 'MESH': out.append(o)
    return out

problems = []
for f in range(F0, min(F1, n)):
    t = f / fps
    info = shots.apply(t); bpy.context.view_layer.update()
    vis = [c for c in shots.CHARS if not O[c + '_head'].hide_render]
    hits = []
    for c in vis:
        limbs = [O[f'{c}_{p}{s}'] for p in ('armm', 'handm') for s in (1, -1)]
        pts = [p for o in limbs for p in pts_box(o)]
        hpts = [p for s in (1, -1) for p in pts_box(O[f'{c}_handm{s}'])]
        own = [O[c + '_head'], O[c + '_torso']]
        others = [o for o in SET if not o.hide_render] + own + [o for c2 in vis if c2 != c for o in meshes(c2) if not o.hide_render]
        for o in others:
            # against its own torso only the hands count: R6 shoulder blocks always overlap the torso a little
            pp = near(o, hpts if o.name == c + '_torso' else pts)
            if not pp: continue
            dm = max((depth_in(o, p) for p in pp), default=0)
            if dm > DEPTH: hits.append(f'{c} arm in {o.name} ({dm * 100:.0f} cm)')
    if hits:
        problems.append([f, round(t, 2), info.get('shot'), sorted(set(hits))])
        print(f'{f:05d} {t:6.2f} {info.get("shot"):8s}', '; '.join(sorted(set(hits)))[:300], flush=True)
print('frames with arms passing through things:', len(problems))
if out: json.dump(problems, open(out, 'w'), indent=0)
sys.exit(1 if problems else 0)
