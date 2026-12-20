# Per-frame scene state for the vampire short. apply(t) sets everything for time t (seconds).
import bpy, math, json
from mathutils import Vector, Matrix
import rig
from rig import O, set_env, set_cam, pose, giant, hand, puff, flakes, hide_all_chars, area, bats
from world import *

TL = None
def load(path):
    global TL; TL = json.load(open(path))
    rig.load_meta(bpy.data.filepath)
    _pick()

def L(k): return TL['lines'][k]
def env_at(k, t):
    a, b = L(k)
    if t < a or t > b: return 0.0
    e = TL['env'][k]; i = int((t - a) * 100)
    return e[min(i, len(e) - 1)]
def mouth(k, t, gain=1.5):
    return min(1.0, env_at(k, t) * gain)
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(x):
    x = clamp(x); return x * x * (3 - 2 * x)
def eout(x):
    x = clamp(x); return 1 - (1 - x) ** 3
def ein(x):
    x = clamp(x); return x ** 3
def lerp(a, b, x):
    if isinstance(a, (tuple, list, Vector)):
        out = tuple(lerp(p, q, x) for p, q in zip(a, b))
        return Vector(out) if len(out) == 3 else out
    return a + (b - a) * x
def shake(t, amp, freq=11.0, seed=0):
    return tuple(amp * (math.sin(t * freq * (1.3 + 0.37 * i) + seed * 2.1 + i * 1.7) * 0.6 +
                        math.sin(t * freq * 2.7 * (1 + 0.21 * i) + i) * 0.4) for i in range(3))
def blinkf(t, at, dur=0.22):
    u = (t - at) / dur
    return 0.0 if u <= 0 or u >= 1 else math.sin(math.pi * u) ** 0.6

# ------------------------------------------------------------------ the giant vampire stands across the street (south), facing the north houses
GN = Vector((0.0, -44.0, 24.0)); GROT = (0, 0, 180)
NAIL = 0.5          # the nail reaches this far past the fingertip
def nail_at(contact, direction):
    """put the finger so the nail tip touches contact, finger pointing along direction"""
    d = Vector(direction).normalized(); hand(Vector(contact) - d * NAIL, d)
def keyface(energy=6000, side=1, head=GN):
    area('keylight', (head[0] + side * 14, head[1] + 22, head[2] + 10), head, energy, 10, (0.75, 0.85, 1.0))
def rimlight(pos, target, energy, size=4.0, color=(1.0, 0.25, 0.18)):
    area('rimlight', pos, target, energy, size, color)
def fill(pos, target, energy, size=3.0, color=(0.6, 0.72, 1.0)):
    area('room_fill', pos, target, energy, size, color)

HOUSES = []
def _pick():
    global HOUSES, DOOR_H, WIN_H_
    HOUSES = [h for h in rig.META['houses'] if abs(h['y']) < 20 and h['root'] != 'miahouse']
    north = [h for h in HOUSES if h['side'] > 0]
    DOOR_H = min(north, key=lambda h: abs(h['x'] + 14))
    WIN_H_ = min(north, key=lambda h: abs(h['x'] - 12))

def head_pos(name):
    bpy.context.view_layer.update()
    return O(name + '_neck').matrix_world @ Vector((0.0, 0.0, 0.36))
def facecam(name, yaw, dist, up=-0.05, side=0.0, push=0.0, lens=40, fstop=2.8, aimz=0.0):
    h = head_pos(name); f = Vector((math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0))
    r = Vector((-f.y, f.x, 0))
    c = h + f * (dist - push) + r * side + Vector((0, 0, up))
    set_cam(c, h + Vector((0, 0, aimz)), lens, fstop, focus=(h - c).length)
    return h, c

# ------------------------------------------------------------------ her room and the porch roof outside her window
FZ = FLOOR2
TOUT = Vector((-0.5, 11.40, FLOOR2 - 0.45))    # her brother outside, standing on the porch roof under her window
MIA_BED = Vector((3.55, 13.65, FLOOR2 - 0.15))  # Mia sitting up in her bed (root), facing the middle of the room
MIA_WIN = Vector((0.0, 13.15, FLOOR2))          # Mia standing at the window
CUR_OPEN, CUR_SHUT = 1.4, 0.7                   # curtain centres (|x|); shut, the gap sits at x = GAPX
GAPX = 0.45
def curtains(k):
    """0 open .. 1 shut (a narrow gap stays in the middle)"""
    for sx in (-1, 1):
        o = O(f'rm_curt{sx}'); inner = lerp(sx * (CUR_OPEN - 0.225), GAPX + sx * 0.12, k)    # inner edge
        outer = sx * (CUR_OPEN + 0.225); w = abs(outer - inner)
        o.location.x = (outer + inner) / 2; o.scale.x = w / 0.45
def theo_bed(up=0.0, turn=0.0, red=0.0, fang=0.0, m=0.0, smile=0.0, eyes_closed=1.0, head=(0, 0)):
    """the boy in the other bed. up 0 lying .. 1 sitting. turn 0 facing the foot of the bed .. 1 facing Mia"""
    b2 = Vector(rig.META['bed2'])
    hip = Vector((b2.x, b2.y + 0.95, FZ + 0.95))
    root = hip - Vector((0, 0, 0.9 * 0.74))
    yaw = 90 - 95 * ease(turn)
    pose('theop', root, yaw, legs=(-88, -88), lean=-80 * (1 - up), arms=(8 + 14 * up, 8 + 14 * up, 0, 0), head=head,
         blink=eyes_closed, red=red, fang=fang, mouth=m, smile=smile, brows=0.0 if not red else -0.5)
    q = O('bed2_quiltp'); q.scale = (1, lerp(1.25, 0.78, ease(up)), lerp(1.0, 0.8, ease(up)))
def outside_theo(lt, mode='bang', m=0.0, look=0.0, cry=0.0, x=None, y=None):
    p = TOUT.copy()
    if x is not None: p.x = x
    if y is not None: p.y = y
    if mode == 'bang':
        k = math.sin(lt * 15)
        pose('theo', p, 90, arms=(100 + 7 * k, 100 - 7 * k, -48, -48), lean=3 + 3 * abs(k), brows=0.85, mouth=m, head=(look, 6), cry=cry)
    else:   # hands flat on the glass, crying
        pose('theo', p, 90, arms=(100, 100, -48, -48), lean=6, brows=0.9, mouth=m, head=(look, -6 + 4 * math.sin(lt * 9)), cry=cry, eyes=(0, -0.2))
def room_light(lamp=0.35, moon=1.0):
    fill((0.0, 10.4, 6.4), (0.5, 15.5, 4.6), 1400 * moon, 2.2, (0.62, 0.66, 1.0))       # cold moonlight in through the window
    rimlight((0.0, 19.8, 7.2), (0.0, 14.0, 5.0), 260 * moon, 3.0, (1.0, 0.3, 0.22))     # a red bounce from the back of the room
    O('room_light').data.energy = 900 * lamp
def porch_light(energy=160):
    area('keylight', (1.6, 8.6, 7.2), TOUT + Vector((0, 0, 1.4)), energy, 2.5, (0.7, 0.78, 1.0))

def reset():
    hide_all_chars()
    giant(GN, GROT, show=False)
    hand(None)
    puff('puff', None, 0); puff('puff2', None, 0)
    O('bigflake').location = (0, 0, -50)
    O('mia_door').rotation_euler = (0, 0, 0)
    flakes(T, show=False)
    bats(T, show=False)
    curtains(0.0)
    O('bed2_quiltp').scale = (1, 1.25, 1)
    O('wallshadow').scale = (1, 0.001, 0.001); O('wallshadow').hide_render = True
    for sx in (-1, 1): O(f'gap_eye{sx}').hide_render = True

T = 0.0
INFO = {}

# ------------------------------------------------------------------ shots (lt local time, d duration)
def s_eyes(lt, d):
    # hook: behind the roofs, under the red moon, two huge red eyes snap open
    set_env('night')
    k = eout(lt / d)
    hp = GN + Vector((0, 0, lerp(-3.0, 0.0, eout(lt / 0.9))))
    op = ease((lt - 0.22) / 0.14)
    giant(hp, (6, 0, 180), wide=0.55 * ease((lt - 0.5) / 0.5), brows=-0.8, look=O('Cam').location, blink=1.0 - op, glow=0.1 + 0.5 * op)
    keyface(4500, 1, hp)
    c = lerp(Vector((3.0, 7.0, 1.3)), Vector((2.4, 4.4, 1.7)), k)
    set_cam(c, hp + Vector((0, 0, 1.0)), 42, 8, shake=shake(lt, 0.02 * (0.22 < lt < 0.5)))
    giant(hp, (6, 0, 180), wide=0.55 * ease((lt - 0.5) / 0.5), brows=-0.8, look=c, blink=1.0 - op, glow=0.1 + 0.5 * op)
    bats(T, hp + Vector((0, 10, 2)), 16, 9, 1.4, 6, 1.6)

def s_knock(lt, d):
    # a long black nail knocks on a front door
    set_env('night')
    h = DOOR_H
    door = Vector((h['x'] + 0.25, FRONT - 0.14, 1.95))
    dr = Vector((0.05, 1.0, -0.28))
    back = 0.0
    for t0 in (0.22, 0.52, 0.82):
        u = (lt - t0) / 0.3
        if 0 <= u < 1: back = 0.45 * math.sin(math.pi * u) ** 0.7
    arrive = 1.0 - eout(lt / 0.22)
    nail_at(door - dr.normalized() * (back + 3.0 * arrive), dr)
    c = lerp(Vector((h['x'] + 2.4, 9.3, 1.25)), Vector((h['x'] + 2.0, 9.7, 1.35)), ease(lt / d))
    set_cam(c, door + Vector((-0.2, -0.3, -0.1)), 26, 5.6)
    fill(c + Vector((0.5, -1.5, 2.5)), door, 70, 2.0, (0.75, 0.8, 1.0))
    rimlight(Vector((h['x'] - 3, 8, 4)), door, 70)

def s_walk(lt, d):
    # wide: the giant vampire glides above the roofs, bats around him
    set_env('night')
    k = ease(lt / d)
    hp = Vector((lerp(-10, 4, k), -38.0, 25.0 + 0.6 * math.sin(lt * 4)))
    c = lerp(Vector((-24.0, 3.2, 1.2)), Vector((-20.0, 3.6, 1.5)), k)
    giant(hp, (10, 3 * math.sin(lt * 2), 180 + 24), wide=0.35, brows=-0.6, look=c, glow=0.5)
    keyface(5000, -1, hp)
    set_cam(c, hp + Vector((0, 0, -7)), 22, 8)
    bats(T, hp + Vector((0, 8, 0)), 18, 12, 1.5, 8, 1.4)

def s_tapwin(lt, d):
    # the nail taps on a lit upstairs window
    set_env('night')
    h = WIN_H_
    wx = h['x'] - h['w'] * 0.28; wz = h['h'] * 0.74
    glass = Vector((wx + 0.2, FRONT - 0.15, wz + 0.15))
    dr = Vector((-0.15, 1.0, -0.35))
    back = 0.0
    for t0 in (0.18, 0.5):
        u = (lt - t0) / 0.28
        if 0 <= u < 1: back = 0.35 * math.sin(math.pi * u) ** 0.7
    arrive = 1.0 - eout(lt / 0.18)
    nail_at(glass - dr.normalized() * (back + 2.5 * arrive), dr)
    c = lerp(Vector((wx + 2.6, 9.4, wz - 0.6)), Vector((wx + 2.2, 9.8, wz - 0.4)), ease(lt / d))
    set_cam(c, glass + Vector((-0.4, -0.2, -0.1)), 26, 5.6)
    fill(c + Vector((0.5, -1.5, 2.0)), glass, 60, 2.0, (0.75, 0.8, 1.0))

def s_mom(lt, d):
    # his face right at the window, sweet voice: "Sweetie, it's Mom. Let me in."
    set_env('night')
    h = WIN_H_
    wx = h['x'] - h['w'] * 0.28; wz = h['h'] * 0.74
    m = mouth('W1', T, 1.4)
    hp = Vector((wx + 0.5, -5.5, 9.0))
    win = Vector((wx, FRONT, wz))
    giant(hp, (16, -8, 180), talk=0.55 * m, wide=0.0, flat=0.25 * (1 - m), brows=0.35, look=win, glow=0.3, blink=0.25)
    keyface(3000, 1, hp)
    area('rimlight', (wx - 1.0, FRONT - 0.6, wz), hp + Vector((0, 8, -2)), 1500, 3.0, (1.0, 0.62, 0.3))   # warm window light on his face
    k = ease(lt / d)
    c = lerp(Vector((wx - 1.9, 11.3, wz - 1.2)), Vector((wx - 1.6, 10.8, wz - 1.0)), k)
    set_cam(c, Vector((wx + 0.5, 2.5, 7.4)), 20, 8)

def s_lips(lt, d):
    s_mom(lt + 1.0, d + 1.0)
    h = WIN_H_
    wx = h['x'] - h['w'] * 0.28; wz = h['h'] * 0.74
    k = ease(lt / d)
    c = lerp(Vector((wx + 1.6, 9.6, 3.6)), Vector((wx + 1.3, 8.9, 3.4)), k)
    set_cam(c, Vector((wx + 0.5, 3.0, 4.3)), 26, 8)

def s_wake(lt, d):
    # her dark bedroom: Mia sits up in bed, tap tap on the glass
    set_env('room', groups={'NRoom': 0.35})
    room_light()
    theo_bed(); outside_theo(lt)
    k = ease((lt - 0.25) / 0.3)
    pose('miap', MIA_BED, 180, legs=(-88, -88), arms=(20, 20, 0, 0), brows=0.25 + 0.5 * k, head=(26 * k, 0), eyes=(0.3 * k, 0.05))
    hpos = head_pos('miap')
    c = lerp(Vector((1.3, 12.75, 5.75)), Vector((1.55, 12.85, 5.7)), ease(lt / d))
    set_cam(c, hpos + Vector((0, 0, -0.2)), 30, 4.0)

def s_window(lt, d):
    # through the window: her little brother, banging on the glass
    set_env('room', groups={'NRoom': 0.35})
    room_light(); porch_light()
    theo_bed(); outside_theo(lt)
    pose('miap', MIA_BED, 180, legs=(-88, -88), arms=(20, 20, 0, 0), brows=0.75, head=(26, 0), eyes=(0.3, 0.05))
    c = lerp(Vector((0.6, 14.2, 5.35)), Vector((0.3, 13.5, 5.25)), ease(lt / d))
    set_cam(c, Vector((-0.45, 12.0, 5.15)), 32, 4.0)

def s_bang(lt, d):
    # close: his face at the glass, "Mia! Let me in! I'm locked out!"
    set_env('room', groups={'NRoom': 0.35})
    room_light(); porch_light(180)
    theo_bed()
    m = mouth('T1', T)
    look = 75 * ease((lt - (d - 1.1)) / 0.4) * (1 - ease((lt - (d - 0.35)) / 0.3))
    outside_theo(lt, 'bang', m=m, look=look)
    hp = head_pos('theo')
    rimlight((hp.x + 0.6, 12.9, hp.z + 0.5), hp, 90, 0.8, (1.0, 0.72, 0.45))
    c = lerp(Vector((hp.x + 0.15, 12.62, hp.z + 0.05)), Vector((hp.x + 0.1, 12.48, hp.z + 0.02)), ease(lt / d))
    set_cam(c, hp + Vector((0, 0, 0.02)), 26, 4.0, focus=(hp - c).length - 0.1)

def s_sleep(lt, d):
    # but there he is, asleep in the bed beside hers
    set_env('room', groups={'NRoom': 0.35})
    room_light(); porch_light()
    theo_bed(); outside_theo(lt)
    hb = head_pos('theop')
    c = lerp(Vector((-1.5, 15.9, 6.6)), Vector((-1.9, 15.2, 6.3)), ease(lt / d))
    set_cam(c, hb + Vector((0.5, 0.2, -0.15)), 28, 4.0, focus=(hb - c).length)

def s_nicetry(lt, d):
    # Mia, smug: "Nice try."
    set_env('room', groups={'NRoom': 0.35})
    room_light(); theo_bed(); outside_theo(lt)
    m = mouth('M1', T)
    pose('miap', MIA_BED, 180, legs=(-88, -88), arms=(20, 20, 0, 0), brows=-0.45, smile=1, mouth=m, head=(20, -4), eyes=(0.2, 0))
    facecam('miap', 180 + 22, 1.7, up=0.05, side=-0.15, push=0.2 * ease(lt / d), lens=38)

def s_curtains(lt, d):
    # she pulls the curtains shut on his face
    set_env('room', groups={'NRoom': 0.35})
    room_light(); porch_light(); theo_bed(); outside_theo(lt, 'bang', look=0)
    k = ease((lt - 0.25) / 0.85)
    curtains(k)
    pose('miap', MIA_WIN, -90, arms=(lerp(95, 85, k), lerp(95, 85, k), lerp(12, -6, k), lerp(12, -6, k)), brows=-0.3, head=(0, 4))
    c = lerp(Vector((1.1, 16.2, 6.3)), Vector((0.8, 15.6, 6.1)), ease(lt / d))
    set_cam(c, Vector((-0.1, 12.6, 5.5)), 30, 5.6)

def s_crying(lt, d):
    # outside: he sinks against the dark window, crying
    set_env('night', groups={'NRoom': 0.35})
    curtains(1.0); theo_bed()
    outside_theo(lt, 'press', cry=1.0)
    porch_light(70)
    c = lerp(Vector((2.9, 8.2, 5.0)), Vector((2.5, 8.7, 5.1)), ease(lt / d))
    set_cam(c, TOUT + Vector((0.1, 0.4, 1.35)), 28, 5.6)
    bats(T, Vector((0, 4, 9)), 7, 5, 0.6, 3, 1.4)

def s_cry2(lt, d):
    # close through the glass: "Mia, please! That's not me in the bed!"
    set_env('night', groups={'NRoom': 0.35})
    curtains(1.0); theo_bed()
    m = 0.55 * mouth('T2', T)
    outside_theo(lt, 'press', m=m, cry=1.0, y=11.48)
    porch_light(60)
    hp = head_pos('theo')
    rimlight((hp.x + 0.45, 12.25, hp.z + 0.35), hp, 160, 0.5, (1.0, 0.6, 0.45))
    c = lerp(Vector((hp.x + 0.12, 12.30, hp.z + 0.03)), Vector((hp.x + 0.08, 12.27, hp.z + 0.01)), ease(lt / d))
    set_cam(c, hp, 24, 4.0, focus=(hp - c).length - 0.1)

def s_turn(lt, d):
    # Mia turns around slowly
    set_env('room', groups={'NRoom': 0.35})
    room_light(0.6); curtains(1.0); theo_bed()
    k = ease((lt - 0.1) / (d * 0.8))
    pose('miap', MIA_WIN, -90 + 180 * k, walk=0.25 * math.sin(math.pi * k), phase=k * 1.0, arms=(8, 8, 0, 0),
         brows=0.95, eyes=(0, 0.1), head=(0, 0))
    hm = head_pos('miap')
    c = lerp(Vector((0.7, 15.6, 6.0)), Vector((0.5, 15.0, 6.0)), ease(lt / d))
    set_cam(c, hm + Vector((0, 0, -0.15)), 34, 4.0)

def s_situp(lt, d):
    # the boy in the bed sits up; a vampire shadow rises on the wall behind him
    set_env('room', groups={'NRoom': 0.5})
    room_light(0.7); curtains(1.0)
    up = ease(lt / (d * 0.75))
    theo_bed(up=up, eyes_closed=1.0 - ease((lt - d * 0.55) / 0.15), smile=1, head=(-30 * ease((lt - d * 0.6) / (d * 0.4)), 0))
    sh = O('wallshadow'); sh.hide_render = False; s_ = lerp(0.25, 0.95, eout(lt / d)); sh.scale = (1, s_ * 0.6, s_)
    pose('miap', MIA_WIN + Vector((0, 0.1, 0)), 90 + 10, brows=0.95, eyes=(0.4, 0), arms=(8, 8, 0, 0))
    c = lerp(Vector((-0.3, 16.4, 6.1)), Vector((-0.7, 15.9, 6.0)), ease(lt / d))
    set_cam(c, Vector((-3.1, 13.9, 5.6)), 26, 5.6)

def s_reveal(lt, d):
    # red eyes, fangs: "Thanks for keeping him out."
    set_env('room', groups={'NRoom': 0.5})
    room_light(0.7); curtains(1.0)
    m = mouth('V1', T, 1.3)
    theo_bed(up=1.0, turn=1.0, red=1.0, fang=1.0, m=0.75 * m, smile=1, eyes_closed=0.0, head=(0, -6))
    sh = O('wallshadow'); sh.hide_render = False; sh.scale = (1, 0.57, 0.95)
    facecam('theop', -5, 1.6, up=0.02, push=0.45 * ease(lt / d), lens=38, side=0.1)
    rimlight(head_pos('theop') + Vector((-1.2, 1.5, 1.0)), head_pos('theop'), 60, 1.0)

def s_outside(lt, d):
    # outside: the real brother at the dark window; red eyes between the curtains
    k = ease((lt - (d - 0.45)) / 0.3)
    set_env('night', groups={'NRoom': 0.35 * (1 - k)})
    curtains(1.0); theo_bed(up=1.0, turn=1.0)
    outside_theo(lt, 'press', cry=1.0)
    for sx in (-1, 1): O(f'gap_eye{sx}').hide_render = lt < 0.35
    porch_light(190 * (1 - 0.6 * k))
    c = lerp(Vector((0.7, 9.3, 5.6)), Vector((0.6, 9.9, 5.5)), ease(lt / d))
    set_cam(c, Vector((0.2, 12.4, 5.3)), 32, 5.6)

def s_black(lt, d):
    INFO['black'] = True

SHOTF = {k[2:]: v for k, v in globals().items() if k.startswith('s_')}

def shot_at(t):
    sh = TL['shots']; i = 0
    while i + 1 < len(sh) and sh[i + 1][1] <= t: i += 1
    s = sh[i][1]; e = sh[i + 1][1] if i + 1 < len(sh) else TL['total']
    return sh[i][0], t - s, e - s

def apply(t):
    global T
    T = t; INFO.clear()
    name, lt, d = shot_at(t)
    reset()
    SHOTF[name](lt, d)
    INFO['shot'] = name
    return INFO
