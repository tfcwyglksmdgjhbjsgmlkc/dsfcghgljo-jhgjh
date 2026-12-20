# Per-frame state helpers: environment presets, camera, characters, giant, snow.
import bpy, math, json, os
import numpy as np
from mathutils import Vector, Euler, Matrix

def O(n): return bpy.data.objects[n]
GROUPS = ['Night', 'NG0', 'NG1', 'NG2', 'NG3', 'NTree', 'NRoom']
ENV = {
    # sky horizon, zenith, sun (red moon rim), moon (cold key), fog density, fog colour, fog height, stars, world strength
    'night': dict(hor=(0.16, 0.05, 0.10), zen=(0.012, 0.018, 0.06), sun=0.7, moon=2.4, fog=0.008, fcol=(0.10, 0.06, 0.13), fh=50, stars=0.8, ws=1.4, lights=1.0),
    # inside her dark bedroom: only the moon through the window and a small lamp
    'room':  dict(hor=(0.16, 0.05, 0.10), zen=(0.012, 0.018, 0.06), sun=0.5, moon=1.6, fog=0.002, fcol=(0.10, 0.06, 0.13), fh=50, stars=0.8, ws=1.0, lights=1.0),
}
def set_env(name, groups=None, mix=None, **over):
    """mix=(other_env, k) blends towards another preset"""
    e = dict(ENV[name])
    if mix:
        o, k = ENV[mix[0]], mix[1]
        for kk, vv in e.items():
            if isinstance(vv, tuple): e[kk] = tuple(a + (b - a) * k for a, b in zip(vv, o[kk]))
            else: e[kk] = vv + (o[kk] - vv) * k
    e.update(over)
    w = bpy.context.scene.world.node_tree.nodes
    rmp = w['skyramp'].color_ramp
    rmp.elements[0].color = (*e['hor'], 1); rmp.elements[1].color = (*e['zen'], 1)
    w['stars'].outputs[0].default_value = e['stars']
    w['Background'].inputs['Strength'].default_value = e['ws']
    O('sun').data.energy = e['sun']; O('moon').data.energy = e['moon']
    O('sun').data.color = (1.0, 0.25, 0.18)
    fg = bpy.data.node_groups['Fog'].nodes
    fg['fog_density'].outputs[0].default_value = e['fog']
    fg['fog_color'].outputs[0].default_value = (*e['fcol'], 1)
    fg['fog_height'].outputs[0].default_value = e['fh']
    g = {k: e['lights'] for k in GROUPS}; g['NRoom'] = 0.0
    if groups: g.update(groups)
    for k, v in g.items(): bpy.data.node_groups[k].nodes['night'].outputs[0].default_value = v
    for i in range(6): O(f'lamp_light{i}').data.energy = 300.0 * g['Night']
    O('room_light').data.energy = 60.0 * g['NRoom']
    O('room_fill').data.energy = 0.0; O('keylight').data.energy = 0.0; O('rimlight').data.energy = 0.0
    return e

def look_at(cam_pos, target, roll=0.0):
    cam_pos = Vector(cam_pos); d = Vector(target) - cam_pos
    m = d.to_track_quat('-Z', 'Y').to_matrix().to_4x4()
    if roll: m = m @ Matrix.Rotation(math.radians(roll), 4, 'Z')
    return m.to_euler()
def set_cam(pos, target, lens=35, fstop=8.0, focus=None, roll=0.0, shake=(0, 0, 0)):
    c = O('Cam'); c.location = Vector(pos) + Vector(shake)
    c.rotation_euler = look_at(c.location, target, roll)
    c.data.lens = lens; c.data.dof.aperture_fstop = fstop
    c.data.dof.focus_distance = focus if focus else (Vector(target) - Vector(pos)).length
def area(name, pos, target, energy, size=2.0, color=None):
    o = O(name); o.location = pos; o.rotation_euler = look_at(pos, target); o.data.energy = energy; o.data.size = size
    if color: o.data.color = color

# ---------------------------------------------------------------- characters
META = {}
def load_meta(blend):
    global META
    p = os.path.splitext(blend)[0] + '_meta.json'
    if os.path.exists(p): META = json.load(open(p))
CHARS = ['miap', 'theo', 'theop']
def char_objs(name):
    out = []; stack = [O(name)]
    while stack:
        o = stack.pop(); out.append(o); stack.extend(o.children)
    return out
_cache = {}
def show_char(name, vis):
    if name not in _cache: _cache[name] = char_objs(name)
    for o in _cache[name]: o.hide_render = not vis
    if not vis: O(name).location = (0, 0, -500)
def pose(name, loc, yaw=0.0, walk=0.0, phase=0.0, arms=None, head=(0, 0), mouth=0.0, smile=0.0, eyes=(0, 0), brows=0.0,
         lean=0.0, hips_z=0.0, legs=None, roll=0.0, tilt=0.0, spin=0.0, blink=0.0, fang=0.0, red=0.0, cry=0.0):
    """yaw in degrees (0 = facing +x). walk 0..1, phase in cycles. arms: (l_pitch, r_pitch, l_roll, r_roll) deg.
    head: (yaw, pitch) deg. roll: whole body roll about its facing axis. fang/red: vampire fangs and red eyes (0/1). cry: 0..1"""
    show_char(name, True)
    r = O(name); r.location = loc; r.rotation_euler = Euler((math.radians(roll), math.radians(tilt), math.radians(yaw)), 'ZXY')
    r.rotation_euler = (Matrix.Rotation(math.radians(yaw), 3, 'Z') @ Matrix.Rotation(math.radians(spin), 3, 'X') @ Matrix.Rotation(math.radians(tilt), 3, 'Y') @ Matrix.Rotation(math.radians(roll), 3, 'X')).to_euler()
    s = math.sin(phase * 2 * math.pi) * walk
    hip = O(name + '_hip'); hip.location = (0, 0, 0.9 + abs(math.cos(phase * 2 * math.pi)) * walk * 0.08 + hips_z)
    hip.rotation_euler = (0, math.radians(lean), 0)
    lg = legs if legs is not None else (-s * 40, s * 40)
    O(name + '_legp1').rotation_euler = (0, math.radians(lg[0]), 0)
    O(name + '_legp-1').rotation_euler = (0, math.radians(lg[1]), 0)
    a = arms if arms is not None else (s * 40, -s * 40, 0, 0)
    O(name + '_armp1').rotation_euler = (math.radians(-a[2]), -math.radians(a[0]), 0)
    O(name + '_armp-1').rotation_euler = (math.radians(a[3]), -math.radians(a[1]), 0)
    O(name + '_neck').rotation_euler = (0, math.radians(head[1]), math.radians(head[0]))
    face(name, mouth, smile, eyes, brows, blink, fang, red, cry)

HEAD_R, HC = 0.36, 0.36
def _fx(y, off=0.0): return math.sqrt(max(HEAD_R ** 2 - y * y, 0.0)) + off
def _sstep(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
def face(name, mouth=0.0, smile=0.0, eyes=(0, 0), brows=0.0, blink=0.0, fang=0.0, red=0.0, cry=0.0):
    """Painted toy face. brows > 0.45 = scared (big white eyes, small pupils); brows < 0 frowns; mouth opens."""
    shock = _sstep((brows - 0.45) / 0.25)
    for side in (1, -1):
        y = side * 0.13 + eyes[0] * 0.3
        e = O(name + f'_eyep{side}'); e.location = (_fx(y), y, HC + 0.05 + eyes[1] * 0.3)
        e.rotation_euler = (0, 0, math.atan2(y, _fx(y)))
        k = 0.25 + 0.75 * shock
        bz = max(0.06, 1.0 - blink)
        O(name + f'_eyew{side}').scale = (0.006, 0.075 * k, 0.085 * k * bz)
        O(name + f'_eyeo{side}').scale = (0.006, 0.085 * k, 0.095 * k * bz)
        for part in ('_eyew', '_eyeo'): O(name + f'{part}{side}').hide_render = shock < 0.02
        O(name + f'_eye{side}').scale = (0.006, 0.034 - 0.008 * shock, (0.058 - 0.026 * shock) * bz)
        # pupils look around inside the white eye (eyes[0] > 0 looks to the character's left)
        O(name + f'_eye{side}').location = (0.012, eyes[0] * 0.045 * shock - side * 0.012 * shock * (abs(eyes[0]) < 0.1), eyes[1] * 0.04 * shock)
        by = side * 0.13 + eyes[0] * 0.15
        b = O(name + f'_browp{side}')
        b.location = (_fx(by, 0.004), by, HC + 0.17 + max(brows, 0) * 0.05 + 0.03 * shock - min(brows, 0) * -0.012)
        b.rotation_euler = (math.radians(side * brows * -14), 0, math.atan2(by, _fx(by)))
    talk = max(mouth, 0.0)
    mo = O(name + '_mouthp'); sm = O(name + '_smile')
    if talk > 0.04 or shock > 0.5:
        sm.hide_render = True
        for n_ in ('_mouth', '_teeth', '_tongue'): O(name + n_).hide_render = False
        op = max(talk, 0.18 * shock)
        mo.scale = (1, 0.85 + 0.2 * smile - 0.2 * shock, 0.35 + 1.9 * op)
        O(name + '_teeth').hide_render = op < 0.12
    elif brows < -0.3:
        sm.hide_render = True
        O(name + '_mouth').hide_render = False
        for n_ in ('_teeth', '_tongue'): O(name + n_).hide_render = True
        mo.scale = (1, 0.7, 0.2)
    else:
        sm.hide_render = False
        for n_ in ('_mouth', '_teeth', '_tongue'): O(name + n_).hide_render = True
    mo.location = (_fx(0), 0, HC - 0.135)
    for side in (1, -1):
        O(name + f'_fang{side}').hide_render = fang < 0.5
        O(name + f'_eyered{side}').hide_render = red < 0.5
        if red >= 0.5:   # red glowing eyes: the painted pupils hide under them
            O(name + f'_eyered{side}').scale = (0.006, 0.03 + 0.02 * red, (0.03 + 0.02 * red) * max(0.06, 1.0 - blink))
    for side in (1, -1): O(name + f'_tear{side}').hide_render = cry < 0.5
    # crying: inner brow ends up, eyes squeezed a little
    if cry > 0:
        for side in (1, -1):
            b = O(name + f'_browp{side}'); r_ = b.rotation_euler; b.rotation_euler = (math.radians(side * 22 * cry), r_[1], r_[2])
def hide_all_chars():
    for c in CHARS: show_char(c, False)

# ---------------------------------------------------------------- giant
MOUTH_PARTS = ('gm_mouth', 'gm_teethu', 'gm_teethl', 'gm_fang3', 'gm_fang11')
def giant(pos=None, rot=(0, 0, 0), talk=0.0, flat=0.0, wide=0.0, brows=0.0, look=None, blink=0.0, glow=0.0, show=True):
    """pos: head centre (world). rot: degrees (pitch, roll, yaw). talk/flat/wide: 0..1 mouth shapes from the basis grin.
    brows: -1 angry .. +1 raised. look: world point the eyes look at. blink 0..1. glow: eye shine in the dark."""
    hp = O('head_pivot')
    hp.location = pos if pos is not None else (0.0, 46.0, 24.0)
    hp.rotation_euler = tuple(math.radians(v) for v in rot)
    for ch in [hp] + list(hp.children_recursive): ch.hide_render = not show
    for n in MOUTH_PARTS:
        kb = O(n).data.shape_keys.key_blocks
        kb['open'].value = talk; kb['flat'].value = flat; kb['wide'].value = wide
    for sx in (-1, 1):
        kb = O(f'gm_brow{sx}').data.shape_keys.key_blocks
        kb['up'].value = max(brows, 0.0); kb['down'].value = max(-brows, 0.0)
    bpy.context.view_layer.update()
    for sx in (-1, 1):
        ep = O(f'g_eyep{sx}'); O(f'g_lid{sx}').hide_render = True
        if look is not None:
            pw = hp.matrix_world.inverted() @ Vector(look)
            d = (pw - ep.location)
            # limit how far the eyes can swing
            d.normalize(); d.y = min(d.y, -0.45); d.normalize()
            q = d.to_track_quat('-Y', 'Z'); ep.rotation_euler = q.to_euler()
        else:
            ep.rotation_euler = (0, 0, 0)
        ep.scale = (1, 1, max(0.04, 1.0 - blink))
    O('g_eye1').active_material.node_tree.nodes['EYEBSDF'].inputs['Emission Strength'].default_value = glow
def hand(tip=None, direction=(0, 0, -1), roll=0.0, show=True):
    """index fingertip at tip (world), finger pointing along direction"""
    h = O('g_hand')
    if tip is None or not show:
        h.location = (0, 0, -300)
        for ch in h.children_recursive: ch.hide_render = True
        return
    for ch in h.children_recursive: ch.hide_render = False
    d = Vector(direction).normalized()
    q = d.to_track_quat('-Y', 'Z')
    m = q.to_matrix()
    if roll: m = m @ Matrix.Rotation(math.radians(roll), 3, 'Y')
    h.matrix_world = Matrix.Translation(Vector(tip)) @ m.to_4x4()
def puff(name, loc, k, size=1.0):
    """k 0..1: burst of snow balls (hidden outside 0..1)"""
    o = O(name)
    if k <= 0 or k >= 1 or loc is None: o.location = (0, 0, -60); o.hide_render = True; return
    o.hide_render = False; o.location = Vector(loc) - Vector((0, 0, 0.6 * size * k * k))
    s = size * (0.3 + 1.2 * (1 - (1 - k) ** 3)); o.scale = (s, s, s * (1 - 0.3 * k))

# ---------------------------------------------------------------- falling snow kept round the camera
_FLK = None; _TPL = None
def flakes(t, box=24.0, size=0.035, fall=1.1, show=True, center=None, near=0.0):
    global _FLK, _TPL
    me = O('flakes').data
    if _FLK is None:
        _FLK = np.load(os.path.splitext(bpy.data.filepath)[0] + '_flakes.npy')
        n = len(me.vertices); co = np.empty(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        per = n // len(_FLK); _TPL = co[:per] / 0.5
    o = O('flakes'); o.hide_render = not show
    if not show: return
    c = Vector(center) if center is not None else O('Cam').location
    rng = _FLK
    base = (rng + np.array([1, 0, 1])) * np.array([0.5, 1, 0.5])            # 0..1 cube
    p = base * box
    p[:, 2] = p[:, 2] - t * fall                                            # falling
    p[:, 0] = p[:, 0] + 0.25 * np.sin(t * 0.9 + rng[:, 1] * 12)              # drifting
    p[:, 1] = p[:, 1] + 0.25 * np.cos(t * 0.7 + rng[:, 0] * 9)
    off = np.array([c.x, c.y, c.z]) - box / 2
    p = np.mod(p - off, box) + off
    if near > 0:
        dd = np.linalg.norm(p - np.array([c.x, c.y, c.z]), axis=1)
        p[dd < near, 2] -= 40.0
    sz = size * (0.6 + 0.8 * rng[:, 1:2])
    co = (p[:, None, :] + _TPL[None, :, :] * sz[:, :, None]).reshape(-1, 3)
    me.vertices.foreach_set('co', co.ravel()); me.update()
    o.location = (0, 0, 0)

# ---------------------------------------------------------------- bats circling (flat wings flapping)
def bats(t, center=None, radius=8.0, n=8, size=1.0, height=3.0, speed=1.0, show=True):
    for i in range(14):
        o = O(f'bat{i}')
        if not show or i >= n or center is None:
            o.location = (0, 0, -100); o.hide_render = True; continue
        o.hide_render = False
        ph = i * 2.399 + t * speed * (0.8 + 0.07 * (i % 5))
        r = radius * (0.6 + 0.4 * ((i * 0.618) % 1.0))
        c = Vector(center)
        p = c + Vector((math.cos(ph) * r, math.sin(ph) * r * 0.7, height * math.sin(ph * 1.7 + i) * 0.5 + (i % 3) * height * 0.3))
        o.location = p
        flap = math.sin(t * 22 + i * 1.3)
        o.scale = (size * (0.45 + 0.55 * abs(flap)), size, size)
        o.rotation_euler = (math.radians(15 * flap), 0, ph + math.pi / 2 + math.pi / 2)
