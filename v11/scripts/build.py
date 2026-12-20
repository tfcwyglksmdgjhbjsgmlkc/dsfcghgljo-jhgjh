# Builds the v11 Blender scene: a bright kid's bedroom, a hallway door, lil bro (two outfits) and mom.
# Run: python3.11 build.py   (env BLEND = output .blend, WORK = folder for the face/display images)
import bpy, math, os, sys, random
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chars
from chars import make_char, add_box, _mat, _empty
import faces
BLEND = os.environ.get('BLEND', '/home/user/w11/scene.blend')
WORK = os.environ.get('WORK', os.path.dirname(BLEND))
os.makedirs(WORK + '/img', exist_ok=True)
rnd = random.Random(5)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'Inter-Black.otf')

# blank images that shots.py redraws every frame
for n in ('kid', 'kidb', 'mom'):
    faces.draw({}, 'mom' if n == 'mom' else 'kid').save(f'{WORK}/img/face_{n}.png')
faces.thermo(98.6, FONT).save(f'{WORK}/img/thermo.png')

def M(name, c, **k): return _mat(name, c, **k)
ROOT = _empty('set', (0, 0, 0))
def box(name, size, loc, color, rot=(0, 0, 0), bevel=0.01, rough=0.5, emit=None, estr=0.0, parent=None):
    return add_box(name, size, loc, color, parent or ROOT, rot=rot, bevel=bevel, rough=rough, emit=emit, estr=estr)

# ------------------------------------------------------------------ room: x -3..3, y -2.5..2.5, z 0..2.8
WALL = (0.52, 0.72, 0.92); TRIM = (0.95, 0.95, 0.93)
# floor: wooden planks
fl = box('floor', (6.0, 5.0, 0.1), (0, 0, -0.05), (0.6, 0.38, 0.2), bevel=0)
fm = fl.data.materials[0]; nt = fm.node_tree; p = nt.nodes['Principled BSDF']
br = nt.nodes.new('ShaderNodeTexBrick'); br.offset = 0.5; br.squash = 1.0
br.inputs['Scale'].default_value = 1.0; br.inputs['Mortar Size'].default_value = 0.006
br.inputs['Color1'].default_value = (0.62, 0.38, 0.19, 1); br.inputs['Color2'].default_value = (0.52, 0.31, 0.15, 1)
br.inputs['Mortar'].default_value = (0.3, 0.17, 0.08, 1); br.inputs['Brick Width'].default_value = 1.2; br.inputs['Row Height'].default_value = 0.16
tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'], br.inputs['Vector']); nt.links.new(br.outputs['Color'], p.inputs['Base Color'])
p.inputs['Roughness'].default_value = 0.35
box('ceiling', (6.0, 5.0, 0.1), (0, 0, 2.85), (0.96, 0.96, 0.95), bevel=0)
# back wall (y=2.5) with a window opening x -1.65..-0.35, z 1.15..2.15
def wall_with_hole(name, axis, pos, span, hole, color):
    """axis 'y': wall at y=pos spanning x span; hole (a0,a1,z0,z1) along x. axis 'x': wall at x=pos spanning y."""
    a0, a1 = span; h0, h1, z0, z1 = hole if hole else (0, 0, 0, 0)
    pieces = []
    if hole:
        pieces += [(a0, h0, 0, 2.8), (h1, a1, 0, 2.8), (h0, h1, 0, z0), (h0, h1, z1, 2.8)]
    else:
        pieces += [(a0, a1, 0, 2.8)]
    for i, (b0, b1, c0, c1) in enumerate(pieces):
        if b1 - b0 < 1e-3 or c1 - c0 < 1e-3: continue
        if axis == 'y':
            box(f'{name}{i}', (b1 - b0, 0.12, c1 - c0), ((b0 + b1) / 2, pos, (c0 + c1) / 2), color, bevel=0)
        else:
            box(f'{name}{i}', (0.12, b1 - b0, c1 - c0), (pos, (b0 + b1) / 2, (c0 + c1) / 2), color, bevel=0)
wall_with_hole('wallB', 'y', 2.56, (-3.1, 3.1), (-1.65, -0.35, 1.15, 2.15), WALL)
wall_with_hole('wallF', 'y', -2.56, (-3.1, 3.1), None, WALL)
wall_with_hole('wallL', 'x', -3.06, (-2.6, 2.6), None, (0.98, 0.78, 0.45))
wall_with_hole('wallR', 'x', 3.06, (-2.6, 2.6), (-0.1, 1.4, 0.0, 2.15), WALL)
# skirting boards
for nm, sz, lc in (('skB', (6, 0.04, 0.12), (0, 2.49, 0.06)), ('skF', (6, 0.04, 0.12), (0, -2.49, 0.06)),
                   ('skL', (0.04, 5, 0.12), (-2.99, 0, 0.06))):
    box(nm, sz, lc, TRIM, bevel=0.004)
box('skR1', (0.04, 2.4, 0.12), (2.99, -1.3, 0.06), TRIM, bevel=0.004); box('skR2', (0.04, 1.1, 0.12), (2.99, 1.95, 0.06), TRIM, bevel=0.004)
# window frame + sill + curtains
for nm, sz, lc in (('wf_t', (1.42, 0.16, 0.08), (-1.0, 2.5, 2.17)), ('wf_b', (1.5, 0.22, 0.07), (-1.0, 2.45, 1.12)),
                   ('wf_l', (0.08, 0.16, 1.04), (-1.69, 2.5, 1.65)), ('wf_r', (0.08, 0.16, 1.04), (-0.31, 2.5, 1.65)),
                   ('wf_m', (0.05, 0.08, 1.0), (-1.0, 2.53, 1.65)), ('wf_h', (1.3, 0.092, 0.05), (-1.0, 2.531, 1.65))):
    box(nm, sz, lc, TRIM, bevel=0.01)
for i, x in enumerate((-1.92, -0.08)):
    c = box(f'curtain{i}', (0.36, 0.08, 1.45), (x, 2.42, 1.5), (0.95, 0.42, 0.35), bevel=0.03)
box('rod', (2.1, 0.04, 0.04), (-1.0, 2.42, 2.3), (0.25, 0.25, 0.28), bevel=0.01)
# outside the window: grass, fence, trees, a house across the street
box('out_grass', (30, 20, 0.1), (0, 12.6, -0.3), (0.35, 0.72, 0.25), bevel=0)
for i in range(14):
    box(f'fence{i}', (0.12, 0.06, 0.9), (-4 + i * 0.6, 5.5, 0.2), (0.97, 0.97, 0.97), bevel=0.01)
box('fence_rail', (9, 0.05, 0.08), (0, 5.47, 0.45), (0.97, 0.97, 0.97), bevel=0.005)
for i, (x, y, s) in enumerate(((-2.8, 7.5, 1.4), (0.6, 9.0, 1.8), (-0.9, 12.0, 1.6))):
    box(f'trunk{i}', (0.25 * s, 0.25 * s, 1.8 * s), (x, y, 0.9 * s - 0.3), (0.45, 0.28, 0.14), bevel=0.02)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.1 * s, location=(x, y, 2.1 * s))
    t = bpy.context.active_object; t.name = f'leaves{i}'; t.data.materials.append(M(f'leaves_m', (0.18, 0.55, 0.18), rough=0.8))
    for pp in t.data.polygons: pp.use_smooth = True
    t.parent = ROOT
box('house_far', (5, 3, 3.2), (3.5, 15, 1.3), (0.95, 0.85, 0.65), bevel=0.02)
box('house_roof', (5.4, 3.4, 0.4), (3.5, 15, 3.0), (0.55, 0.2, 0.18), bevel=0.02)

# ------------------------------------------------------------------ bed against the back wall, x -1.55..-0.45
box('bed_frame', (1.2, 2.15, 0.32), (-1.0, 1.42, 0.2), (0.45, 0.6, 0.85), bevel=0.03)
box('bed_head', (1.3, 0.12, 1.05), (-1.0, 2.45, 0.6), (0.4, 0.55, 0.82), bevel=0.04)
box('bed_foot', (1.3, 0.1, 0.55), (-1.0, 0.33, 0.36), (0.4, 0.55, 0.82), bevel=0.04)
box('mattress', (1.1, 2.0, 0.2), (-1.0, 1.42, 0.45), (0.97, 0.97, 0.97), bevel=0.05)
box('pillow', (0.75, 0.42, 0.16), (-1.0, 2.15, 0.61), (0.98, 0.98, 1.0), bevel=0.07)
bl = box('blanket', (1.18, 1.6, 0.34), (-1.0, 1.15, 0.68), (0.98, 0.55, 0.22), bevel=0.1)
box('pillow2', (0.72, 0.16, 0.5), (-1.0, 2.27, 0.86), (0.85, 0.92, 1.0), rot=(math.radians(-22), 0, 0), bevel=0.08)
bm = bl.data.materials[0]; nt = bm.node_tree; p = nt.nodes['Principled BSDF']
ck = nt.nodes.new('ShaderNodeTexChecker'); ck.inputs['Scale'].default_value = 5.0
ck.inputs['Color1'].default_value = (0.9, 0.38, 0.1, 1); ck.inputs['Color2'].default_value = (0.95, 0.68, 0.15, 1)
tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Generated'], ck.inputs['Vector']); nt.links.new(ck.outputs['Color'], p.inputs['Base Color'])
p.inputs['Roughness'].default_value = 0.85
# nightstand + lamp (right of the bed)
box('stand', (0.5, 0.45, 0.58), (-0.1, 2.2, 0.29), (0.96, 0.96, 0.96), bevel=0.02)
box('stand_drawer', (0.42, 0.02, 0.18), (-0.1, 1.97, 0.4), (0.85, 0.85, 0.85), bevel=0.01)
box('stand_knob', (0.06, 0.03, 0.04), (-0.1, 1.955, 0.4), (0.3, 0.3, 0.3), bevel=0.005)
box('lamp_base', (0.18, 0.18, 0.05), (-0.12, 2.25, 0.605), (0.25, 0.25, 0.3), bevel=0.02)
box('lamp_stem', (0.03, 0.03, 0.32), (-0.12, 2.25, 0.79), (0.25, 0.25, 0.3), bevel=0.005)
bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.17, radius2=0.1, depth=0.2, location=(-0.12, 2.25, 1.0))
sh = bpy.context.active_object; sh.name = 'lamp_shade'; sh.parent = ROOT
m = M('shade_m', (1.0, 0.92, 0.6), emit=(1.0, 0.85, 0.5), estr=1.5); sh.data.materials.append(m)
s_ = sh.modifiers.new('sol', 'SOLIDIFY'); s_.thickness = 0.01
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.055, location=(-0.12, 2.25, 0.92))
bu = bpy.context.active_object; bu.name = 'bulb'; bu.parent = ROOT; bu.data.materials.append(M('bulb_m', (1, 1, 0.9), emit=(1.0, 0.9, 0.6), estr=8.0))
lamp = bpy.data.lights.new('lamp_light', 'POINT'); lamp.energy = 15; lamp.color = (1.0, 0.8, 0.5); lamp.shadow_soft_size = 0.05
lo = bpy.data.objects.new('lamp_light', lamp); sc.collection.objects.link(lo); lo.location = (-0.12, 2.25, 0.92)
# rug, posters, shelf, toys, desk
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.0, depth=0.02, location=(0.3, 0.2, 0.01))
rug = bpy.context.active_object; rug.name = 'rug'; rug.scale = (1.3, 0.9, 1); rug.parent = ROOT
rug.data.materials.append(M('rug_m', (0.55, 0.35, 0.8), rough=0.95))
for i, (x, z, w, h, c1, c2) in enumerate(((0.9, 1.65, 0.6, 0.8, (0.15, 0.2, 0.45), (1.0, 0.8, 0.1)), (1.8, 1.55, 0.5, 0.65, (0.9, 0.25, 0.3), (1, 1, 1)))):
    box(f'poster{i}', (w, 0.02, h), (x, 2.49, z), c1, bevel=0.003, rough=0.7)
    box(f'poster{i}_art', (w * 0.55, 0.01, h * 0.4), (x, 2.475, z + 0.05), c2, bevel=0.003, emit=c2, estr=0.2)
box('poster2', (0.02, 0.7, 0.5), (-2.98, -0.5, 1.6), (0.2, 0.6, 0.35), bevel=0.003)
box('poster2_star', (0.01, 0.3, 0.3), (-2.97, -0.5, 1.6), (1, 0.9, 0.2), rot=(math.radians(45), 0, 0), bevel=0.003)
box('shelf', (0.3, 1.2, 0.04), (-2.85, 0.6, 1.5), (0.96, 0.96, 0.96), bevel=0.005)
for i in range(5):
    box(f'book{i}', (0.2, 0.06 + rnd.random() * 0.03, 0.22 + rnd.random() * 0.08), (-2.85, 0.15 + i * 0.12, 1.65),
        [(0.9, 0.2, 0.2), (0.2, 0.5, 0.9), (0.95, 0.8, 0.2), (0.3, 0.75, 0.3), (0.7, 0.3, 0.8)][i], bevel=0.005)
box('ball', (0.2, 0.2, 0.2), (1.6, 1.3, 0.1), (1.0, 0.3, 0.2), bevel=0.09)
box('sock', (0.22, 0.08, 0.03), (0.9, -0.3, 0.015), (0.95, 0.95, 0.95), rot=(0, 0, 0.6), bevel=0.01)
box('desk', (0.9, 0.55, 0.05), (-2.5, -1.4, 0.75), (0.75, 0.5, 0.3), bevel=0.01)
for i, (dx, dy) in enumerate(((-0.4, -0.23), (0.4, -0.23), (-0.4, 0.23), (0.4, 0.23))):
    box(f'desk_leg{i}', (0.05, 0.05, 0.73), (-2.5 + dy, -1.4 + dx, 0.37), (0.6, 0.4, 0.25), bevel=0.005)
# TV + console on the front wall (y=-2.5)
box('tv_stand', (1.6, 0.45, 0.5), (-0.6, -2.25, 0.25), (0.3, 0.3, 0.33), bevel=0.02)
box('tv', (1.3, 0.08, 0.75), (-0.6, -2.42, 1.0), (0.05, 0.05, 0.06), bevel=0.02)
tvs = box('tv_screen', (1.2, 0.01, 0.66), (-0.6, -2.375, 1.0), (0.1, 0.4, 0.9), emit=(0.2, 0.6, 1.0), estr=1.2, bevel=0)
box('tv_game1', (0.3, 0.005, 0.3), (-0.85, -2.368, 0.95), (1, 0.8, 0.1), emit=(1, 0.8, 0.1), estr=1.5, bevel=0)
box('tv_game2', (0.2, 0.005, 0.5), (-0.3, -2.368, 1.0), (0.2, 0.9, 0.3), emit=(0.2, 0.9, 0.3), estr=1.5, bevel=0)
cons = box('console', (0.4, 0.3, 0.08), (-0.15, -2.2, 0.54), (0.96, 0.96, 0.98), bevel=0.02)
box('console_light', (0.02, 0.005, 0.02), (-0.8, -2.049, 0.54), (0.2, 0.8, 1.0), emit=(0.2, 0.8, 1.0), estr=6, bevel=0, parent=cons).location = (0.12, 0.151, 0.0)
# game controller (a prop that moves): body + grips + sticks + buttons
ctl = _empty('controller', (-1.05, -2.12, 0.52))
add_box('ctl_body', (0.17, 0.09, 0.035), (0, 0, 0), (0.12, 0.12, 0.14), ctl, bevel=0.015)
for sd in (1, -1):
    add_box(f'ctl_grip{sd}', (0.055, 0.07, 0.035), (sd * 0.065, -0.04, 0), (0.12, 0.12, 0.14), ctl, rot=(0, 0, sd * 0.4), bevel=0.015)
    add_box(f'ctl_stick{sd}', (0.022, 0.022, 0.02), (sd * 0.03, -0.01, 0.022), (0.3, 0.3, 0.32), ctl, bevel=0.008)
for i, c in enumerate(((1, 0.2, 0.2), (0.2, 0.8, 0.3), (0.2, 0.5, 1), (1, 0.85, 0.1))):
    add_box(f'ctl_btn{i}', (0.012, 0.012, 0.008), (0.06 + (i % 2) * 0.015, 0.015 - (i // 2) * 0.015, 0.02), c, ctl, bevel=0.004)
# cable from the controller to the console (shown only while it is plugged in)
cab = add_box('ctl_cable', (0.6, 0.012, 0.012), (0.32, -0.05, -0.012), (0.1, 0.1, 0.1), ctl, bevel=0.004)

# thermometer prop (white stick, grey tip, LCD display)
th = _empty('thermo', (0, 0, 0))
add_box('th_body', (0.16, 0.035, 0.018), (0, 0, 0), (0.97, 0.97, 0.97), th, bevel=0.008)
add_box('th_tip', (0.05, 0.012, 0.012), (-0.1, 0, 0), (0.7, 0.72, 0.75), th, bevel=0.005)
add_box('th_btn', (0.018, 0.018, 0.006), (0.055, 0, 0.01), (0.2, 0.5, 0.95), th, bevel=0.003)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
dsp = bpy.context.active_object; dsp.name = 'th_display'; dsp.scale = (0.07, 0.026, 1); dsp.location = (0.005, 0, 0.0095); dsp.parent = th
dm = bpy.data.materials.new('th_display_m'); dm.use_nodes = True
nt = dm.node_tree; p = nt.nodes['Principled BSDF']
ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = bpy.data.images.load(f'{WORK}/img/thermo.png'); ti.image.name = 'thermo_img'
nt.links.new(ti.outputs['Color'], p.inputs['Base Color']); nt.links.new(ti.outputs['Color'], p.inputs['Emission Color'])
p.inputs['Emission Strength'].default_value = 0.6; p.inputs['Roughness'].default_value = 0.3
dsp.data.materials.append(dm)

# backpack prop for the dressed kid (parented in shots)
# ------------------------------------------------------------------ characters
YEL = (1.0, 0.83, 0.05)
def kid_extras(name, s, P):
    cap = (0.05, 0.75, 0.25)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=0.222 * s, location=(0, 0, 0.35 * s))
    c = bpy.context.active_object; c.name = name + '_cap'; c.scale = (1, 1, 0.5); c.parent = P['neck']
    c.data.materials.append(_mat(name + '_cap_m', cap, rough=0.55)); [setattr(pp, 'use_smooth', True) for pp in c.data.polygons]
    add_box(name + '_capbill', (0.22 * s, 0.3 * s, 0.025 * s), (-0.29 * s, 0, 0.375 * s), cap, P['neck'], rot=(0, -0.12, 0), bevel=0.01 * s)
    add_box(name + '_capband', (0.03 * s, 0.24 * s, 0.035 * s), (0.2 * s, 0, 0.37 * s), (0.5, 0.5, 0.55), P['neck'], bevel=0.008 * s)
def kidb_extras(name, s, P):
    kid_extras(name, s, P)
    u = chars.ST * s
    add_box(name + '_bag', (0.5 * u, 1.7 * u, 1.6 * u), (-0.75 * u, 0, 1.0 * u), (0.95, 0.75, 0.1), P['chest'], bevel=0.05 * s)
    add_box(name + '_bagpocket', (0.2 * u, 1.2 * u, 0.6 * u), (-1.05 * u, 0, 0.7 * u), (0.85, 0.6, 0.05), P['chest'], bevel=0.03 * s)
    for sd in (1, -1):
        add_box(f'{name}_strap{sd}', (1.06 * u, 0.25 * u, 0.06 * u), (0, sd * 0.6 * u, 1.92 * u), (0.15, 0.15, 0.2), P['chest'], bevel=0.01 * s)
    add_box(name + '_hood', (1.05 * u, 2.02 * u, 0.3 * u), (-0.05 * u, 0, 1.92 * u), (0.85, 0.15, 0.15), P['chest'], bevel=0.04 * s)
    add_box(name + '_logo', (0.02 * u, 0.7 * u, 0.5 * u), (0.51 * u, 0, 1.2 * u), (1, 1, 1), P['chest'], bevel=0.005)
def mom_extras(name, s, P):
    hair = (0.33, 0.18, 0.08)
    n = P['neck']
    add_box(name + '_hairtop', (0.47, 0.47, 0.16), (-0.02, 0, 0.42), hair, n, bevel=0.06)
    add_box(name + '_hairback', (0.2, 0.47, 0.36), (-0.15, 0, 0.27), hair, n, bevel=0.05)
    add_box(name + '_hairfringe', (0.1, 0.4, 0.07), (0.17, 0.04, 0.45), hair, n, rot=(0.15, 0, 0), bevel=0.03)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(-0.17, 0, 0.6))
    bun = bpy.context.active_object; bun.name = name + '_bun'; bun.parent = n
    bun.data.materials.append(_mat(name + '_hairtop_m', hair)); [setattr(pp, 'use_smooth', True) for pp in bun.data.polygons]
    for sd in (1, -1):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.022, location=(0, sd * 0.215, 0.15))
        e = bpy.context.active_object; e.name = f'{name}_earring{sd}'; e.parent = n
        e.data.materials.append(_mat('gold_m', (1.0, 0.75, 0.2), rough=0.25))
    u = chars.ST
    add_box(name + '_belt', (1.02 * u, 2.02 * u, 0.15 * u), (0, 0, 0.1 * u), (0.15, 0.15, 0.2), P['chest'], bevel=0.01)

kid = make_char('kid', 0.78, YEL, (0.55, 0.78, 1.0), (0.55, 0.78, 1.0), f'{WORK}/img/face_kid.png', kid_extras)
kidb = make_char('kidb', 0.78, YEL, (0.85, 0.15, 0.15), (0.2, 0.3, 0.6), f'{WORK}/img/face_kidb.png', kidb_extras)
mom = make_char('mom', 1.0, (0.98, 0.76, 0.58), (0.85, 0.3, 0.65), (0.2, 0.25, 0.45), f'{WORK}/img/face_mom.png', mom_extras, sleeve=0.45)
# pajama stripes on the kid's shirt
mm = bpy.data.materials['kid_shirt']; nt = mm.node_tree; p = nt.nodes['Principled BSDF']
wv = nt.nodes.new('ShaderNodeTexWave'); wv.bands_direction = 'Z'; wv.inputs['Scale'].default_value = 3.0
wv.inputs['Distortion'].default_value = 0.0
tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'], wv.inputs['Vector'])
cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.interpolation = 'CONSTANT'
cr.color_ramp.elements[0].color = (0.3, 0.55, 0.95, 1); cr.color_ramp.elements[1].position = 0.5; cr.color_ramp.elements[1].color = (0.68, 0.8, 0.98, 1)
nt.links.new(wv.outputs['Fac'], cr.inputs['Fac']); nt.links.new(cr.outputs['Color'], p.inputs['Base Color'])
bpy.data.materials['kid_pants'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.3, 0.5, 0.9, 1)

# ------------------------------------------------------------------ hallway beyond the door (x > 3)
box('hall_floor', (3, 3.4, 0.1), (4.5, 0.5, -0.05), (0.55, 0.35, 0.18), bevel=0)
box('hall_wallfar', (0.12, 3, 2.8), (5.6, 0.6, 1.4), (0.98, 0.9, 0.7), bevel=0)
box('hall_wallL', (3, 0.12, 2.8), (4.5, 2.0, 1.4), (0.98, 0.9, 0.7), bevel=0)
box('hall_wallR', (3, 0.12, 2.8), (4.5, -1.0, 1.4), (0.98, 0.9, 0.7), bevel=0)
box('hall_ceiling', (3, 3, 0.1), (4.5, 0.6, 2.85), (0.96, 0.96, 0.95), bevel=0)
box('hall_pic', (0.02, 0.6, 0.45), (5.53, 0.6, 1.55), (0.3, 0.6, 0.9), bevel=0.004)
# door frame + door (hinge at y=1.15, opens into the room, swings toward +y... into the room means toward -x)
for nm, sz, lc in (('df_t', (0.16, 1.62, 0.08), (3.04, 0.65, 2.19)), ('df_l', (0.16, 0.07, 2.2), (3.04, -0.135, 1.1)), ('df_r', (0.16, 0.07, 2.2), (3.04, 1.435, 1.1))):
    box(nm, sz, lc, TRIM, bevel=0.01)
dh = _empty('door_hinge', (3.0, 1.38, 0))
add_box('door', (0.05, 1.46, 2.1), (0, -0.73, 1.05), (0.98, 0.98, 0.96), dh, bevel=0.01)
add_box('door_knob', (0.07, 0.05, 0.05), (-0.04, -1.3, 1.0), (0.85, 0.7, 0.2), dh, bevel=0.02)
add_box('door_panel1', (0.06, 1.1, 0.7), (0, -0.73, 1.55), (0.93, 0.93, 0.9), dh, bevel=0.01)
add_box('door_panel2', (0.06, 1.1, 0.7), (0, -0.73, 0.6), (0.93, 0.93, 0.9), dh, bevel=0.01)

# ------------------------------------------------------------------ lights, world, camera, render settings
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
wn = w.node_tree.nodes; wl = w.node_tree.links
bg = wn['Background']; tcw = wn.new('ShaderNodeTexCoord'); sxyz = wn.new('ShaderNodeSeparateXYZ')
wl.new(tcw.outputs['Generated'], sxyz.inputs[0])
ramp = wn.new('ShaderNodeValToRGB'); ramp.name = 'skyramp'
ramp.color_ramp.elements[0].position = 0.45; ramp.color_ramp.elements[0].color = (0.75, 0.88, 1.0, 1)
ramp.color_ramp.elements[1].position = 0.8; ramp.color_ramp.elements[1].color = (0.25, 0.55, 1.0, 1)
wl.new(sxyz.outputs['Z'], ramp.inputs[0]); wl.new(ramp.outputs[0], bg.inputs['Color']); bg.inputs['Strength'].default_value = 1.1

sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 1.7; sun.color = (1.0, 0.93, 0.8); sun.angle = math.radians(3)
so = bpy.data.objects.new('sun', sun); sc.collection.objects.link(so)
so.rotation_euler = (math.radians(52), 0, math.radians(200))   # light comes in through the back window
def area(name, loc, rot, energy, size, color=(1, 1, 1)):
    l = bpy.data.lights.new(name, 'AREA'); l.energy = energy; l.size = size; l.color = color
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot
    return o
area('ceiling_light', (0, 0, 2.7), (0, 0, 0), 110, 2.5, (1.0, 0.97, 0.92))
area('win_fill', (-1.0, 2.3, 1.65), (math.radians(-90), 0, 0), 35, 1.2, (0.85, 0.92, 1.0))
area('hall_light', (4.5, 0.6, 2.7), (0, 0, 0), 60, 1.5, (1.0, 0.95, 0.85))
key = area('camkey', (0, 0, 0), (0, 0, 0), 0, 1.6, (1.0, 0.97, 0.94))   # soft front light that follows the camera (shots.py)
key.visible_camera = False; key.visible_glossy = False
cam = bpy.data.cameras.new('Cam'); co = bpy.data.objects.new('Cam', cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 35; cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_fstop = 4.0; cam.clip_start = 0.02

sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'
sc.cycles.samples = 16; sc.cycles.use_denoising = True
try: sc.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
sc.cycles.max_bounces = 4; sc.cycles.diffuse_bounces = 3; sc.cycles.glossy_bounces = 2; sc.cycles.transmission_bounces = 2
sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
sc.cycles.use_light_tree = True
VT = os.environ.get('VIEW', 'Standard')
sc.view_settings.view_transform = VT
sc.view_settings.look = 'None'
sc.view_settings.exposure = float(os.environ.get('EXPO', '-0.4'))
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
sc.render.film_transparent = False
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print('saved', BLEND)
