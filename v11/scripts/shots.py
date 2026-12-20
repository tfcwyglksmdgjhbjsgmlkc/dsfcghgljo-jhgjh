"""Per-frame state of the v11 short: who is where, poses, faces, props, camera. apply(t) sets everything for time t."""
import bpy, math, os, json
from mathutils import Vector, Matrix, Euler
import chars, faces
from chars import pose, show, O
from anim import K, ease, clamp, lerp, noise, breathe, blink, walk, stride

TL = None; SHOTS = []; LINES = {}; ENV = {}; WHO = {}
WORK = None
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'Inter-Black.otf')
CHARS = ['kid', 'kidb', 'mom']

def load(tlp, blend=None):
    global TL, SHOTS, LINES, ENV, WHO, WORK
    TL = json.load(open(tlp)); SHOTS = TL['shots']; LINES = TL['lines']; ENV = TL['env']; WHO = TL['who']
    WORK = os.path.dirname(os.path.abspath(blend or bpy.data.filepath))
    os.makedirs(WORK + '/img', exist_ok=True)
    # every render process draws into its own image files (several processes render side by side)
    for n in CHARS:
        faces.draw({}, 'mom' if n == 'mom' else 'kid').save(_img(f'face_{n}'))
        bpy.data.images[f'{n}_face_img'].filepath = _img(f'face_{n}')
    faces.thermo(98.6, FONT).save(_img('thermo'))
    bpy.data.images['thermo_img'].filepath = _img('thermo')

def _img(name): return f'{WORK}/img/{name}_{os.getpid()}.png'

def _save(im, name, imgname):
    tmp = _img(name) + '.tmp.png'; im.save(tmp); os.replace(tmp, _img(name))
    bi = bpy.data.images[imgname]; bi.reload()
    if not bi.has_data: bi.pixels[0]          # make sure it really loaded now
    if not bi.has_data or bi.size[0] == 0: raise RuntimeError('image did not load: ' + name)

def shot_at(t):
    cur = SHOTS[0]; nxt = None
    for i, s in enumerate(SHOTS):
        if s[1] <= t + 1e-6: cur = s; nxt = SHOTS[i + 1][1] if i + 1 < len(SHOTS) else TL['total']
    return cur[0], cur[1], nxt

def L(k, end=False): return LINES[k][1 if end else 0]

def talk(name, t):
    """mouth opening from the voice loudness of whatever line this character is saying at t"""
    for k, (a, b) in LINES.items():
        if WHO.get(k) == name and a - 0.02 <= t <= b + 0.05:
            e = ENV[k]; i = (t - a) * 100
            def at(j): j = int(clamp(j, 0, len(e) - 1)); return e[j]
            v = (at(i - 3) + 2 * at(i) + at(i + 3)) / 4      # a little smoothing
            return clamp(v * 1.25) ** 0.75
    return 0.0

def yaw_to(a, b): return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))

# ------------------------------------------------------------------ camera
def set_cam(t, pos, target, lens=35, fstop=4.0, focus=None, shake=1.0, key=60.0, up=None):
    c = O('Cam')
    n = Vector((noise(t, 1.0, 0.7), noise(t, 4.0, 0.6), noise(t, 7.0, 0.65))) * 0.006 * shake
    p = Vector(pos) + n
    tg = Vector(target) + Vector((noise(t, 9.0, 0.5), noise(t, 3.0, 0.55), noise(t, 5.0, 0.5))) * 0.006 * shake
    d = tg - p
    c.location = p; c.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if up is not None:      # roll the camera so its up matches 'up' (inserts: the display reads upright)
        z = -d.normalized(); x = Vector(up).cross(z).normalized(); y = z.cross(x)
        c.rotation_euler = Matrix((x, y, z)).transposed().to_euler()
    c.data.lens = lens; c.data.dof.aperture_fstop = fstop
    c.data.dof.focus_distance = focus if focus else d.length
    # soft key light beside the camera, aimed at the subject
    side = d.normalized().cross(Vector((0, 0, 1))).normalized()
    kp = p - side * 0.6 + Vector((0, 0, 0.45)) - d.normalized() * 0.2
    k = O('camkey'); k.location = kp; k.rotation_euler = (tg - kp).to_track_quat('-Z', 'Y').to_euler(); k.data.energy = key * 0.18

# ------------------------------------------------------------------ props
def hold(prop, hand, off=(0, 0, 0), rot=(0, 0, 0)):
    bpy.context.view_layer.update()
    h = O(hand).matrix_world
    O(prop).matrix_world = h @ Matrix.Translation(off) @ Euler([math.radians(a) for a in rot], 'XYZ').to_matrix().to_4x4()

def hold_aim(prop, name, side, face_to, out=0.07):
    """thermometer in a fist: its length continues the arm (tip outward), its display turned toward face_to."""
    bpy.context.view_layer.update()
    hm = O(f'{name}_hand{side}').matrix_world; am = O(f'{name}_arm{side}').matrix_world
    hand = hm.to_translation(); along = (hand - am.to_translation()).normalized()
    x = -along                                  # the tip is at local -x
    c = hand + along * out
    z = Vector(face_to) - c; z = (z - x * z.dot(x)).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4(); m.translation = c
    O(prop).matrix_world = m; O(prop).hide_render = False
    return c

def place(prop, loc, rot=(0, 0, 0)):
    O(prop).matrix_world = Matrix.Translation(loc) @ Euler([math.radians(a) for a in rot], 'XYZ').to_matrix().to_4x4()

def reach(name, side, target, extra=(0, 0)):
    """point an arm at a world target. side 1 = left arm."""
    bpy.context.view_layer.update()
    sp = O(f'{name}_arm{side}')
    par = sp.parent.matrix_world
    shoulder = (par @ Matrix.Translation(sp.location)).to_translation()
    d = par.to_3x3().inverted() @ (Vector(target) - shoulder)
    d.normalize()
    b = math.asin(clamp(d.y, -1, 1)); a = math.atan2(-d.x, -d.z)
    fw = -math.degrees(a) + extra[0]; out = math.degrees(b) * side + extra[1]
    return (fw, out)

THERMO_VAL = [None]
def thermo(v):
    v = round(v, 1)
    if v != THERMO_VAL[0]:
        _save(faces.thermo(v, FONT), 'thermo', 'thermo_img'); THERMO_VAL[0] = v

def set_face(name, p, style):
    _save(faces.draw(p, style), f'face_{name}', f'{name}_face_img')

# ------------------------------------------------------------------ characters' base poses
KID_BED = Vector((-0.78, 1.85, 0.144))
def kid_sit(t, **over):
    p = dict(loc=tuple(KID_BED), yaw=-90.0, legL=90.0, legR=90.0, lean=-6 + breathe(t, 0.3, 1.2),
             armL=(52.0, 10.0), armR=(52.0, 10.0), head=(0.0, 0.0, 0.0))
    p.update(over)
    # hands rest on the blanket, never sink into it: arms forward enough for the lean
    lo = 68 - p['lean'] * 0.85
    for k in ('armL', 'armR'):
        if p[k][0] < lo: p[k] = (lo, p[k][1])
    return p

def door(angle): O('door_hinge').rotation_euler = (0, 0, math.radians(angle))

def hide_all():
    for n in CHARS: show(n, False)

# ------------------------------------------------------------------ shots
def s_hook(t, lt, d):
    """lil bro sits up in bed, sneaky, holding the thermometer to the lamp bulb; little grin, glancing at the door."""
    show('kid', True)
    tw = K(lt, [(0, 14), (0.5, 20), (1.2, 18)])
    p = kid_sit(t, twist=tw, side=-4, lean=-2 + breathe(t, 0.3, 1.0), head=(K(lt, [(0, 38), (0.55, 38), (0.75, 12, 'b'), (1.2, 10)]), K(lt, [(0, 10), (0.55, 10), (0.75, 0)]), -6))
    pose('kid', p)
    bulb = Vector((-0.12, 2.18, 0.86))
    p['armL'] = reach('kid', 1, bulb + Vector((0, -0.1, -0.12)))
    p['armR'] = (max(70, 68 - p['lean'] * 0.85), 5); pose('kid', p)
    HOLD[0] = ('kid', 1)
    thermo(98.6)
    look = K(lt, [(0, (0.7, -0.4)), (0.55, (0.7, -0.4)), (0.7, (0.95, 0.1), 'o')])
    set_face('kid', dict(look=look, open=(0.7, 0.7), lid=(-8, -8), lower=(0.18, 0.18), smile=0.75, mwidth=0.9, mx=0.04,
                         browa=(-10, 12), brow=(0.0, 0.05), mopen=talk('kid', t) * 0.0), 'kid')
    cam = K(lt, [(0, (0.25, 1.0, 1.32)), (1.3, (0.15, 1.12, 1.3))])
    set_cam(t, cam, (-0.55, 2.08, 1.1), lens=24, fstop=3.2, key=40)

def s_thermo(t, lt, d):
    """insert, his point of view: the number races up while he holds it to the bulb"""
    show('kid', True)
    p = kid_sit(t, twist=18, side=-4, head=(38, 10, -6)); pose('kid', p)
    bulb = Vector((-0.12, 2.25, 0.92))
    p['armL'] = reach('kid', 1, bulb + Vector((0, -0.1, -0.12))); pose('kid', p)
    v = K(lt, [(0.0, 98.6), (0.12, 98.6), (0.4, 104.0, 'l'), (0.62, 150.0, 'l'), (0.78, 200.0, 'o')])
    thermo(v)
    set_face('kid', dict(look=(0.9, 0.1), open=(0.7, 0.7), smile=0.75), 'kid')
    bpy.context.view_layer.update()
    hold_aim('thermo', 'kid', 1, (0.2, 1.3, 1.45))
    m = O('thermo').matrix_world; ya = (m.to_3x3() @ Vector((0, 1, 0))).normalized(); za = (m.to_3x3() @ Vector((0, 0, 1))).normalized()
    eye = m @ Vector((0.005, 0, 0.0095)) + za * K(lt, [(0, 0.34), (d, 0.28)])
    set_cam(t, eye, m @ Vector((0.005, 0, 0.0095)), lens=40, fstop=2.2, shake=0.4, key=20, up=ya)

MOM_DOOR = Vector((3.25, 0.4, 0.0))
def s_door(t, lt, d):
    """the door bursts open; mom in the doorway, hands on hips, leaning in: Why aren't you ready for school?!"""
    show('mom', True); show('kid', False)
    door(K(lt, [(0, 0), (0.12, 0), (0.32, 102, 'o'), (0.75, 96, 'e')]))
    pos = K(lt, [(0, (3.55, 0.4, 0)), (0.3, (3.55, 0.4, 0)), (0.75, tuple(MOM_DOOR), 'o')])
    ph = lt * 2.2; w = K(lt, [(0.25, 0), (0.35, 1), (0.7, 1), (0.8, 0)])
    st = stride(ph, w)
    sp = talk('mom', t)
    lean = K(lt, [(0, 0), (0.75, 0), (1.0, 14, 'b'), (2.0, 10)])
    p = dict(loc=pos, yaw=180.0, lean=lean + breathe(t, 1.0, 1.0), legL=st['legL'], legR=st['legR'], hipz=st['hipz'],
             armL=K(lt, [(0.6, st['armL']), (0.95, (12, 24), 'b')]), armR=K(lt, [(0.6, st['armR']), (0.95, (12, 24), 'b')]),
             armLt=K(lt, [(0.6, 0), (0.95, 30)]), armRt=K(lt, [(0.6, 0), (0.95, 30)]),
             head=(0, K(lt, [(0.8, 0), (1.1, 8, 'b'), (1.6, 4)]) + sp * 4, K(lt, [(1.0, 0), (1.3, 6), (1.8, -4)])))
    pose('mom', p)
    set_face('mom', dict(browa=(26, 26), brow=(-0.02, -0.02), lid=(14, 14), smile=-0.5, mopen=sp * 0.95, mwidth=1.1,
                         open=(blink(lt, [1.7]),) * 2, look=(0, -0.1)), 'mom')
    cam = K(lt, [(0, (1.55, 0.15, 0.72)), (d, (1.85, 0.25, 0.78))])
    set_cam(t, cam, (3.1, 0.62, 1.42), lens=26, fstop=4.0, key=80)

def s_sick(t, lt, d):
    """he flops back on the pillows, back of his hand on his forehead: Ugh... I'm so sick, Mom."""
    show('kid', True); show('mom', False)
    sp = talk('kid', t)
    lean = K(lt, [(0, -4), (0.25, -32, 'b'), (d, -30)])
    p = kid_sit(t, lean=lean + breathe(t, 0.5, 1.5), head=(K(lt, [(0, 30), (0.3, 8)]), K(lt, [(0, 0), (0.3, -8)]), K(lt, [(0.3, 0), (0.9, 10)])),
                armL=(25, 10))
    pose('kid', p)
    bpy.context.view_layer.update()
    head = O('kid_head').matrix_world.to_translation()
    fwd = Vector((0, -1, 0))
    p['armR'] = K(lt, [(0, (75, 12)), (0.35, reach('kid', -1, head + fwd * 0.2 + Vector((0, 0, 0.42)) + Vector((-0.2, 0, 0))), 'o')])
    p['armRt'] = 70
    pose('kid', p)
    HOLD[0] = ('kid', 1)
    thermo(200)
    set_face('kid', dict(open=(0.45, 0.45), lower=(0.1, 0.1), browa=(-22, -22), brow=(0.03, 0.03), smile=-0.8, mopen=sp * 0.75,
                         look=(0.2, 0.3), mwidth=0.9), 'kid')
    cam = K(lt, [(0, (-0.58, 0.72, 1.85)), (d, (-0.62, 0.86, 1.8))])
    set_cam(t, cam, (-0.76, 1.95, 1.2), lens=32, fstop=3.2, key=35)

MOM_IN = Vector((1.25, 0.95, 0.0))
def s_see(t, lt, d):
    """mom walks in, one brow up, squinting, hand out: Hmm. Let me see that."""
    show('mom', True); show('kid', True)
    door(96)
    pos, ph, w = walk(lt, -0.2, 0.75, (2.4, 0.7, 0.0), tuple(MOM_IN), cadence=2.2)
    st = stride(ph, w)
    sp = talk('mom', t)
    yaw = yaw_to(MOM_IN, KID_BED)
    p = dict(loc=pos, yaw=yaw, legL=st['legL'], legR=st['legR'], hipz=st['hipz'], twist=st['twist'],
             lean=K(lt, [(0.7, 3), (1.0, 10, 'b')]) + breathe(t, 1.0, 1.0),
             armL=K(lt, [(0.7, st['armL']), (1.0, (40, 28), 'b')]), armR=K(lt, [(0.75, st['armR']), (1.05, (70, 6), 'b')]),
             armLt=K(lt, [(0.7, 0), (1.0, 40)]),
             head=(0, K(lt, [(0.7, 0), (1.0, 6)]), K(lt, [(0.6, 0), (1.0, -10, 'b')])))
    pose('mom', p)
    set_face('mom', dict(open=(0.42, 1.0), browa=(22, -18), brow=(-0.03, 0.09), lid=(10, 0), smile=-0.25, mopen=sp * 0.85,
                         look=(-0.35, 0), mx=0.04), 'mom')
    pk = kid_sit(t, lean=-26, head=(-20, -4, 0), armL=(40, 10), armR=(30, 8)); pose('kid', pk)
    hold('thermo', 'kid_hand1', off=(0.03, 0, -0.02), rot=(0, -60, 0)); thermo(200)
    set_face('kid', dict(open=(0.8, 0.8), browa=(-15, -15), smile=-0.5, look=(1, 0), sweat=K(lt, [(0.6, 0), (1.0, 1)])), 'kid')
    cam = K(lt, [(0, (-0.15, 1.25, 0.62)), (d, (0.0, 1.2, 0.66))])
    set_cam(t, cam, lerp(tuple(pos), tuple(MOM_IN), 0.5)[:2] + (1.5,), lens=28, fstop=4.0, key=80)

def s_read(t, lt, d):
    """insert, her point of view: the thermometer in her hand reads 200"""
    show('mom', True); show('kid', False)
    yaw = yaw_to(MOM_IN, KID_BED)
    p = dict(loc=tuple(MOM_IN), yaw=yaw, lean=6, armR=(80, -10), armRt=-20, armL=(10, 8), head=(0, 18, 0))
    pose('mom', p)
    thermo(200)
    set_face('mom', dict(look=(0, -0.6), open=(0.8, 0.8)), 'mom')
    bpy.context.view_layer.update()
    hold_aim('thermo', 'mom', -1, Vector((0.2, 1.6, 1.5)))
    m = O('thermo').matrix_world; ya = (m.to_3x3() @ Vector((0, 1, 0))).normalized(); za = (m.to_3x3() @ Vector((0, 0, 1))).normalized()
    eye = m @ Vector((0.005, 0, 0.0095)) + za * K(lt, [(0, 0.33), (d, 0.27)])
    set_cam(t, eye, m @ Vector((0.005, 0, 0.0095)), lens=40, fstop=2.2, shake=0.6, key=20, up=ya)

def s_shock(t, lt, d):
    """mom close-up, eyes huge, thermometer up by her face: Two hundred degrees?!"""
    show('mom', True); show('kid', False)
    yaw = yaw_to(MOM_IN, KID_BED)
    sp = talk('mom', t)
    p = dict(loc=tuple(MOM_IN), yaw=yaw, lean=K(lt, [(0, 6), (0.18, -10, 'b'), (d, -8)]) + breathe(t, 2, 1),
             armR=K(lt, [(0, (95, 12)), (0.2, (150, 22), 'b')]), armRt=-20, armL=K(lt, [(0, (10, 8)), (0.25, (45, 40), 'b')]),
             armLt=40, head=(0, K(lt, [(0, 10), (0.2, -10, 'b')]), K(lt, [(0.4, 0), (0.9, 6)])))
    pose('mom', p)
    HOLD[0] = ('mom', -1)
    thermo(200)
    es = K(lt, [(0, 1.0), (0.18, 1.32, 'b')])
    set_face('mom', dict(es=es, ps=K(lt, [(0, 1.0), (0.18, 0.5)]), browa=(-20, -20), brow=(0.1, 0.1), mopen=max(sp, 0.25) * 0.95,
                         smile=-0.2, look=(0.0, 0.0)), 'mom')
    bpy.context.view_layer.update()
    hd = O('mom_head').matrix_world.to_translation()
    fwd = Vector((math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0))
    rgt = Vector((fwd.y, -fwd.x, 0))
    cam = hd + fwd * K(lt, [(0, 1.15), (d, 0.95)]) + rgt * 0.12 + Vector((0, 0, -0.12))
    set_cam(t, cam, hd + Vector((0, 0, 0.07)) + rgt * 0.05, lens=30, fstop=2.8, key=70)

def s_lie(t, lt, d):
    """high angle on him: sweat drops, nervous smile, eyes darting: I'm... very sick!"""
    show('kid', True); show('mom', False)
    sp = talk('kid', t)
    p = kid_sit(t, lean=-22 + K(lt, [(0, 0), (0.25, 5, 'b'), (0.6, 0)]), head=(K(lt, [(0, -6), (0.6, 6), (1.2, -4)]), -10, K(lt, [(0.3, 0), (0.7, 8)])),
                armL=(55, -12), armR=(55, -12), armLt=-30, armRt=-30)
    pose('kid', p)
    HOLD[0] = ('kid', 1)
    thermo(200)
    look = K(lt, [(0, (0.6, 0.5)), (0.35, (-0.6, 0.5), 'o'), (0.8, (0.6, 0.5), 'o'), (1.2, (0.0, 0.6), 'o')])
    set_face('kid', dict(look=look, es=1.12, ps=0.8, browa=(-18, -18), brow=(0.06, 0.06), smile=K(lt, [(0, -0.3), (0.3, 0.55)]),
                         mopen=sp * 0.7, sweat=1.0, sweat2=K(lt, [(0.2, 0), (0.5, 1)]), mwidth=1.15), 'kid')
    cam = K(lt, [(0, (-0.68, 1.0, 1.95)), (d, (-0.72, 1.2, 1.82))])
    set_cam(t, cam, (-0.78, 1.97, 1.26), lens=32, fstop=3.0, key=35)

def s_okay(t, lt, d):
    """mom, arms crossed, calm little smile, head tilt: Okay. No school today."""
    show('mom', True); show('kid', False)
    yaw = yaw_to(MOM_IN, KID_BED)
    sp = talk('mom', t)
    p = dict(loc=tuple(MOM_IN), yaw=yaw, lean=2 + breathe(t, 1.5, 1.0),
             armL=K(lt, [(0, (15, 8)), (0.3, (48, 30), 'b'), (d, (44, 28))]), armR=K(lt, [(0, (15, 8)), (0.35, (48, 30), 'b'), (d, (44, 28))]),
             armLt=K(lt, [(0, 0), (0.3, 60)]), armRt=K(lt, [(0, 0), (0.35, 60)]),
             head=(K(lt, [(0, 0), (0.6, -6)]), 4, K(lt, [(0, 0), (0.4, 9, 'b')])))
    pose('mom', p)
    set_face('mom', dict(open=(0.55, 0.55), lower=(0.12, 0.12), browa=(-4, -4), smile=0.55, mopen=sp * 0.7,
                         look=(0.15, 0), lid=(-6, -6)), 'mom')
    bpy.context.view_layer.update()
    hd = O('mom_head').matrix_world.to_translation()
    fwd = Vector((math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)); rgt = Vector((fwd.y, -fwd.x, 0))
    cam = hd + fwd * K(lt, [(0, 2.1), (d, 1.9)]) - rgt * 0.25 + Vector((0, 0, -0.25))
    set_cam(t, cam, hd + Vector((0, 0, -0.28)), lens=30, fstop=3.5, key=60)

def s_yes(t, lt, d):
    """he throws both fists up, happy ^^ eyes: Yes!"""
    show('kid', True); show('mom', False)
    sp = talk('kid', t)
    up = K(lt, [(0, 0), (0.18, 1, 'b')])
    p = kid_sit(t, lean=K(lt, [(0, -20), (0.18, 4, 'b')]), hipz=K(lt, [(0, 0), (0.12, 0.06, 'o'), (0.3, 0.0, 'i'), (0.42, 0.03, 'o'), (0.55, 0, 'i')]),
                armL=lerp((40, 10), (165, 18), up), armR=lerp((40, 10), (165, 18), up), head=(0, -10 * up, 0))
    pose('kid', p)
    HOLD[0] = ('kid', 1)
    set_face('kid', dict(happy=K(lt, [(0, 0), (0.12, 1)]), smile=1.0, mopen=max(sp, 0.55 * up), blush=up, mwidth=1.2), 'kid')
    set_cam(t, K(lt, [(0, (-0.73, 0.2, 1.38)), (d, (-0.74, 0.32, 1.38))]), (-0.78, 1.9, 1.32), lens=28, fstop=3.2, key=35)

MOM_TV = Vector((-0.4, -1.6, 0.0))
def s_grab(t, lt, d):
    """at the TV she pulls the controller (cable pops out), turns and holds it up: And no games. Sick kids sleep."""
    show('mom', True); show('kid', False)
    sp = talk('mom', t)
    turn = K(lt, [(0, 0), (0.55, 0), (0.95, 1, 'b')])
    yaw = lerp(-90, 75, turn)
    bend = K(lt, [(0, 18), (0.35, 22), (0.6, 0, 'o')])
    p = dict(loc=tuple(MOM_TV), yaw=yaw, lean=bend + breathe(t, 1, 1), head=(0, K(lt, [(0, 20), (0.6, 0)]), 0),
             armL=K(lt, [(0.5, (20, 10)), (0.9, (20, 30), 'b')]), armLt=0)
    pose('mom', p)
    grabbed = lt >= 0.32
    if not grabbed:
        p['armR'] = reach('mom', -1, (-1.05, -2.12, 0.56)); pose('mom', p)
        place('controller', (-1.05, -2.12, 0.52))
    else:
        raise_ = K(lt, [(0.32, 0.0), (1.05, 1.0, 'b')])
        r0 = reach('mom', -1, (-1.05, -2.12, 0.56))
        # pull it back toward her first (away from the TV), then up as she turns
        p['armR'] = K(lt, [(0.32, r0), (0.58, (22.0, 16.0), 'o'), (1.05, (150.0, 15.0), 'b')])
        p['armRt'] = 90 * raise_
        pose('mom', p)
        hold('controller', 'mom_hand-1', off=(0.0, 0, -0.06), rot=(0, 90, 0))
    O('ctl_cable').hide_render = grabbed and lt > 0.45
    set_face('mom', dict(open=(0.6, 0.6), browa=(12, 12), smile=K(lt, [(0.6, 0), (1.0, 0.45)]), mopen=sp * 0.8, lid=(8, 8),
                         look=(0, 0)), 'mom')
    cam = K(lt, [(0, (0.75, 0.75, 1.0)), (d, (0.6, 0.55, 1.02))])
    set_cam(t, cam, (-0.4, -1.6, 1.4), lens=26, fstop=4.0, key=80)

def s_wait(t, lt, d):
    """he shoots upright, shocked: Wait, what?!"""
    show('kid', True); show('mom', False)
    sp = talk('kid', t)
    k = K(lt, [(0, 0), (0.16, 1, 'b')])
    p = kid_sit(t, lean=lerp(-22, 10, k), head=(0, lerp(-6, -6, k), 0), armL=lerp((40, 10), (60, 55), k), armR=lerp((40, 10), (60, 55), k),
                armLt=-40 * k, armRt=-40 * k, hipz=K(lt, [(0, 0), (0.1, 0.05, 'o'), (0.3, 0, 'i')]))
    pose('kid', p)
    WAIT_HIDE[0] = True
    set_face('kid', dict(es=lerp(1.0, 1.38, k), ps=lerp(1.0, 0.42, k), browa=(-22, -22), brow=(0.12 * k, 0.12 * k), mopen=max(sp, 0.35 * k),
                         smile=-0.4, sweat=0.8 * k, mwidth=1.05), 'kid')
    cam = K(lt, [(0, (-0.74, 0.8, 1.3)), (d, (-0.76, 1.05, 1.3))])
    set_cam(t, cam, (-0.78, 1.9, 1.34), lens=30, fstop=3.0, key=35)

def s_bye(t, lt, d):
    """dressed, backpack on, in the doorway: I feel great! Bye! -- then he runs off down the hall. Mom in front, controller in hand."""
    show('kidb', True); show('kid', False)
    O('thermo').hide_render = True
    door(96)
    sp = talk('kidb', t)
    run = (L('K5', True) - SHOT_T0[0]) + 0.15
    if lt < run:
        wave = math.sin(lt * 2 * math.pi * 2.6)
        pk = dict(loc=(2.75, 0.65, 0.0), yaw=180.0, lean=K(lt, [(0, 0), (0.25, -6, 'b')]) + breathe(t, 0, 1.5),
                  hipz=abs(math.sin(lt * 2 * math.pi * 1.3)) * 0.02,
                  armL=(160, 25 + 10 * wave), armLt=0, armR=(15, 8), head=(0, 0, 8 * wave))
        pose('kidb', pk)
        set_face('kidb', dict(happy=0.0, smile=1.0, mopen=max(sp, 0.25), open=(1, 1), lower=(0.15, 0.15), browa=(-8, -8),
                              brow=(0.05, 0.05), mwidth=1.2), 'kid')
    else:
        rt = lt - run
        yaw = K(rt, [(0, 180), (0.2, 0, 'o')])
        pos, ph, w = walk(rt, 0.1, 0.9, (2.75, 0.65, 0.0), (5.0, 0.65, 0.0), cadence=4.0, ramp=0.1)
        st = stride(ph, w, amp=55, arm=50)
        pk = dict(loc=pos, yaw=yaw, lean=12 * w, legL=st['legL'], legR=st['legR'], armL=st['armL'], armR=st['armR'], hipz=st['hipz'])
        pose('kidb', pk)
        set_face('kidb', dict(happy=1.0, smile=1.0, mopen=0.4), 'kid')
    O('controller').hide_render = True
    set_cam(t, K(lt, [(0, (0.0, 1.95, 1.28)), (d, (0.2, 1.85, 1.25))]), (2.7, 0.72, 0.95), lens=30, fstop=5.0, key=50)

SHOT_T0 = [0.0]
HOLD = [None]
WAIT_HIDE = [False]
FN = dict(hook=s_hook, thermo=s_thermo, door=s_door, sick=s_sick, see=s_see, read=s_read, shock=s_shock, lie=s_lie,
          okay=s_okay, yes=s_yes, grab=s_grab, wait=s_wait, bye=s_bye)

def reset():
    hide_all()
    O('thermo').hide_render = True        # shown only by a shot that uses it
    for o in O('thermo').children: o.hide_render = False
    for o in O('controller').children: o.hide_render = False
    place('controller', (-1.05, -2.12, 0.52)); O('ctl_cable').hide_render = False
    door(0)

def apply(t):
    name, t0, t1 = shot_at(t)
    info = {'shot': name}
    if name == 'cta':                       # freeze the last frame of the previous shot; post blurs it and draws the heart
        prev = [s for s in SHOTS if s[0] != 'cta'][-1]
        name, t0 = prev[0], prev[1]
        t = SHOTS[-1][1] - 1e-3; info['cta'] = True
    SHOT_T0[0] = t0
    HOLD[0] = None; WAIT_HIDE[0] = False
    reset()
    FN[name](t, t - t0, (t1 if not info.get('cta') else SHOTS[-1][1]) - t0)
    if HOLD[0] and not WAIT_HIDE[0]:
        bpy.context.view_layer.update()
        hold_aim('thermo', HOLD[0][0], HOLD[0][1], O('Cam').matrix_world.to_translation())
    th = O('thermo').hide_render
    for o in O('thermo').children: o.hide_render = th
    cab = O('ctl_cable').hide_render
    for o in O('controller').children: o.hide_render = O('controller').hide_render
    O('ctl_cable').hide_render = cab
    return info
