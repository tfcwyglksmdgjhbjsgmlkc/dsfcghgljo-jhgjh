"""Finds hands passing through things, without rendering.
usage: python3.11 clipcheck.py -- BLEND TIMELINE FPS [OUT.json|-] [FIRST LAST]
For every frame: each visible kid's hands and arms (vertices) are tested against the other kids' bodies and
snow lumps, and the giant's hand; the giant's finger (its vertices) is tested against every visible kid.
A vertex deeper than 2 cm inside another closed mesh counts as passing through."""
import bpy, sys, os, json, math
from mathutils import Vector
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
a = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=a[0])
import shots, rig
shots.load(a[1]); fps = float(a[2]); out = a[3] if len(a) > 3 and a[3] != '-' else None
TL = json.load(open(a[1])); n = int(math.ceil(TL['total'] * fps))
F0 = int(a[4]) if len(a) > 4 else 0; F1 = int(a[5]) if len(a) > 5 else n
dg = bpy.context.evaluated_depsgraph_get()
DEPTH = 0.02

def visible_meshes(objs):
    return [o for o in objs if o.type == 'MESH' and not o.hide_render and o.visible_get() is not None]
def verts_world(o, every=1):
    me = o.data; mw = o.matrix_world
    return [mw @ v.co for v in list(me.vertices)[::every]]
def inside(o, p):
    mwi = o.matrix_world.inverted()
    ok, loc, nor, idx = o.closest_point_on_mesh(mwi @ p)
    if not ok: return 0.0
    d = (mwi @ p) - loc
    s = d.dot(nor)
    return -d.length * o.matrix_world.to_scale()[0] if s < 0 else 0.0
def bbox_hit(o, pts, pad=0.05):
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb))) - Vector((pad,) * 3)
    hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb))) + Vector((pad,) * 3)
    return [p for p in pts if lo.x <= p.x <= hi.x and lo.y <= p.y <= hi.y and lo.z <= p.z <= hi.z]

SNOWMEN = [bpy.data.objects[s[0]] for s in rig.META['snowmen'] if s[0] in bpy.data.objects]
def char_meshes(c):
    return [o for o in rig.char_objs(c) if o.type == 'MESH']
GIANT_HAND = [o for o in bpy.data.objects['g_hand'].children_recursive if o.type == 'MESH']
problems = []
for f in range(F0, min(F1, n)):
    t = f / fps
    info = shots.apply(t); bpy.context.view_layer.update()
    if info.get('black'): continue
    vis = [c for c in rig.CHARS if not bpy.data.objects[c + '_head'].hide_render]
    targets_all = [o for o in SNOWMEN if not o.hide_render]
    gh = [o for o in GIANT_HAND if not o.hide_render]
    hits = []
    for c in vis:
        hands = [bpy.data.objects[f'{c}_{part}{s}'] for part in ('hand', 'arm') for s in (1, -1) if f'{c}_{part}{s}' in bpy.data.objects]
        pts = [p for h in hands if not h.hide_render for p in verts_world(h)]
        others = targets_all + gh + [o for c2 in vis if c2 != c for o in char_meshes(c2) if not o.hide_render]
        for o in others:
            near = bbox_hit(o, pts)
            if not near: continue
            dmax = max((-inside(o, p) for p in near), default=0)
            if dmax > DEPTH: hits.append(f'{c} hand in {o.name} ({dmax*100:.0f} cm)')
    if gh:
        gpts = [p for o in gh for p in verts_world(o, 3)]
        for c in vis:
            for o in char_meshes(c):
                if o.hide_render: continue
                near = bbox_hit(o, gpts)
                if not near: continue
                dmax = max((-inside(o, p) for p in near), default=0)
                if dmax > DEPTH: hits.append(f'giant hand in {o.name} ({dmax*100:.0f} cm)')
    if hits:
        problems.append([f, round(t, 2), info.get('shot'), sorted(set(hits))])
        print(f'{f:05d} {t:6.2f} {info.get("shot"):10s}', '; '.join(sorted(set(hits)))[:300], flush=True)
print('frames with hands passing through things:', len(problems))
if out: json.dump(problems, open(out, 'w'), indent=0)
sys.exit(1 if problems else 0)
