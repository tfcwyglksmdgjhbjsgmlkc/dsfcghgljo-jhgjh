# Builds the v10 Blender scene: a dark town at night under a red moon, block kids and a giant vampire.
# Run: python3.11 build.py  (env BLEND=output path, TEX=texture folder)
import bpy, bmesh, math, random, os, sys, json
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from world import *
from mathutils.bvhtree import BVHTree
TEX = os.environ.get('TEX', '/home/user/work10/tex')
BLEND = os.environ.get('BLEND', '/home/user/work10/scene.blend')
QUICK = os.environ.get('QUICK', '0') == '1'
rnd = random.Random(11)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
SCOL = sc.collection

# ------------------------------------------------------------------ fog group
fog = bpy.data.node_groups.new('Fog', 'ShaderNodeTree')
fog.interface.new_socket('Shader', in_out='INPUT', socket_type='NodeSocketShader')
fog.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader')
gn = fog.nodes; gl = fog.links
gi = gn.new('NodeGroupInput'); go = gn.new('NodeGroupOutput')
def val(name, v):
    n = gn.new('ShaderNodeValue'); n.name = name; n.label = name; n.outputs[0].default_value = v; return n
def math_(op, a=None, b=None, v1=None, v2=None):
    n = gn.new('ShaderNodeMath'); n.operation = op
    if v1 is not None: n.inputs[0].default_value = v1
    if v2 is not None: n.inputs[1].default_value = v2
    if a is not None: gl.new(a, n.inputs[0])
    if b is not None: gl.new(b, n.inputs[1])
    return n
cam = gn.new('ShaderNodeCameraData'); lp = gn.new('ShaderNodeLightPath'); geo = gn.new('ShaderNodeNewGeometry')
sxyz = gn.new('ShaderNodeSeparateXYZ'); gl.new(geo.outputs['Position'], sxyz.inputs[0])
dens = val('fog_density', 0.004); base = val('fog_base', 0.0); hgt = val('fog_height', 400.0)
dz = math_('SUBTRACT', sxyz.outputs['Z'], base.outputs[0])
dz = math_('MAXIMUM', dz.outputs[0], None, v2=0.0)
dz = math_('DIVIDE', dz.outputs[0], hgt.outputs[0])
hf = math_('MULTIPLY', dz.outputs[0], None, v2=-1.0)
hf = math_('EXPONENT', hf.outputs[0])
de = math_('MULTIPLY', dens.outputs[0], hf.outputs[0])
od = math_('MULTIPLY', cam.outputs['View Distance'], de.outputs[0])
od = math_('MULTIPLY', od.outputs[0], None, v2=-1.0)
tr = math_('EXPONENT', od.outputs[0])
fac = math_('SUBTRACT', None, tr.outputs[0], v1=1.0)
fac = math_('MULTIPLY', fac.outputs[0], lp.outputs['Is Camera Ray'])
fcol = gn.new('ShaderNodeRGB'); fcol.name = 'fog_color'; fcol.outputs[0].default_value = (0.5, 0.58, 0.68, 1)
em = gn.new('ShaderNodeEmission'); gl.new(fcol.outputs[0], em.inputs['Color'])
mix = gn.new('ShaderNodeMixShader')
gl.new(fac.outputs[0], mix.inputs[0]); gl.new(gi.outputs[0], mix.inputs[1]); gl.new(em.outputs[0], mix.inputs[2])
gl.new(mix.outputs[0], go.inputs[0])

def add_fog(m):
    nt = m.node_tree; out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
    if not out.inputs['Surface'].links: return
    src = out.inputs['Surface'].links[0].from_socket
    g = nt.nodes.new('ShaderNodeGroup'); g.node_tree = fog
    nt.links.new(src, g.inputs[0]); nt.links.new(g.outputs[0], out.inputs['Surface'])

# "night" values used by windows / string lights / lamps. One group per part of town so the lights can go out in a wave.
NIGHTG = {}
def night_group(name):
    g = bpy.data.node_groups.new(name, 'ShaderNodeTree')
    g.interface.new_socket('Value', in_out='OUTPUT', socket_type='NodeSocketFloat')
    v = g.nodes.new('ShaderNodeValue'); v.name = 'night'; v.outputs[0].default_value = 0.0
    o = g.nodes.new('NodeGroupOutput'); g.links.new(v.outputs[0], o.inputs[0]); NIGHTG[name] = g; return g
nightg = night_group('Night')
for _i in range(4): night_group(f'NG{_i}')
night_group('NTree'); night_group('NRoom')

MATS = {}
def mat(name, color, rough=0.6, emit=None, estr=0.0, metal=0.0, night_emit=None, spec=0.5, group='Night'):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if emit is not None:
        p.inputs['Emission Color'].default_value = (*emit, 1)
        p.inputs['Emission Strength'].default_value = estr
    if night_emit is not None:  # emission = night * strength
        ncol, nstr = night_emit
        p.inputs['Emission Color'].default_value = (*ncol, 1)
        g = nt.nodes.new('ShaderNodeGroup'); g.node_tree = NIGHTG[group]
        mm = nt.nodes.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = nstr
        nt.links.new(g.outputs[0], mm.inputs[0]); nt.links.new(mm.outputs[0], p.inputs['Emission Strength'])
    add_fog(m); MATS[name] = m
    return m

def node_mat(name, build):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; build(nt, nt.nodes['Principled BSDF'])
    add_fog(m); MATS[name] = m; return m

def stone_build(c1, c2, moss, mossamt=0.55, scale=0.05):
    def b(nt, p):
        N = nt.nodes; L = nt.links
        tc = N.new('ShaderNodeTexCoord')
        n1 = N.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = scale * 6; n1.inputs['Detail'].default_value = 8
        n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = scale * 40; n2.inputs['Detail'].default_value = 6
        vo = N.new('ShaderNodeTexVoronoi'); vo.feature = 'DISTANCE_TO_EDGE'; vo.inputs['Scale'].default_value = scale * 20
        for n in (n1, n2, vo): L.new(tc.outputs['Object'], n.inputs['Vector'])
        geo = N.new('ShaderNodeNewGeometry'); sz = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Normal'], sz.inputs[0])
        # moss where surface faces up, broken by noise
        mup = N.new('ShaderNodeMath'); mup.operation = 'MULTIPLY_ADD'
        L.new(sz.outputs['Z'], mup.inputs[0]); mup.inputs[1].default_value = 1.0
        L.new(n1.outputs['Fac'], mup.inputs[2])
        mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 1.0 - mossamt + 0.25; mr.inputs['From Max'].default_value = 1.0 - mossamt + 0.55
        L.new(mup.outputs[0], mr.inputs['Value'])
        sr = N.new('ShaderNodeValToRGB'); sr.color_ramp.elements[0].color = (*c1, 1); sr.color_ramp.elements[1].color = (*c2, 1)
        L.new(n2.outputs['Fac'], sr.inputs['Fac'])
        mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'
        L.new(mr.outputs['Result'], mx.inputs['Factor']); L.new(sr.outputs['Color'], mx.inputs[6])
        mx.inputs[7].default_value = (*moss, 1)
        # dark cracks
        cr = N.new('ShaderNodeMapRange'); cr.inputs['From Min'].default_value = 0.0; cr.inputs['From Max'].default_value = 0.06
        cr.inputs['To Min'].default_value = 0.35; L.new(vo.outputs['Distance'], cr.inputs['Value'])
        mul = N.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs['Factor'].default_value = 1.0
        L.new(mx.outputs[2], mul.inputs[6]); L.new(cr.outputs['Result'], mul.inputs[7])
        L.new(mul.outputs[2], p.inputs['Base Color'])
        p.inputs['Roughness'].default_value = 0.92
        bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.6
        add = N.new('ShaderNodeMath'); add.operation = 'ADD'
        L.new(n2.outputs['Fac'], add.inputs[0]); L.new(cr.outputs['Result'], add.inputs[1])
        L.new(add.outputs[0], bp.inputs['Height']); L.new(bp.outputs['Normal'], p.inputs['Normal'])
    return b

M = {}
def noise_bump(nt, p, scale, strength, col1=None, col2=None, det=6):
    N = nt.nodes; L = nt.links; tc = N.new('ShaderNodeTexCoord')
    n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = det
    L.new(tc.outputs['Object'], n.inputs['Vector'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = strength
    L.new(n.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], p.inputs['Normal'])
    if col1 is not None:
        r = N.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color = (*col1, 1); r.color_ramp.elements[1].color = (*col2, 1)
        L.new(n.outputs['Fac'], r.inputs['Fac']); L.new(r.outputs['Color'], p.inputs['Base Color'])
    return n
def snow_b(nt, p):
    noise_bump(nt, p, 1.3, 0.25, (0.80, 0.85, 0.94), (0.93, 0.95, 1.0))
    p.inputs['Roughness'].default_value = 0.55
    p.inputs['Specular IOR Level'].default_value = 0.35
M['snow'] = node_mat('snow', snow_b)
M['snowbig'] = node_mat('grass', lambda nt, p: (noise_bump(nt, p, 0.5, 0.5, (0.035, 0.06, 0.03), (0.08, 0.12, 0.05)), p.inputs['Roughness'].__setattr__('default_value', 0.9)))
def wood_b(col, scale=3.0):
    def b(nt, p):
        N = nt.nodes; L = nt.links; tc = N.new('ShaderNodeTexCoord')
        w_ = N.new('ShaderNodeTexWave'); w_.inputs['Scale'].default_value = scale; w_.inputs['Distortion'].default_value = 3
        L.new(tc.outputs['Object'], w_.inputs['Vector'])
        mr = N.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = 0.75; L.new(w_.outputs['Fac'], mr.inputs['Value'])
        mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1
        mx.inputs[6].default_value = (*col, 1); L.new(mr.outputs['Result'], mx.inputs[7]); L.new(mx.outputs[2], p.inputs['Base Color'])
        p.inputs['Roughness'].default_value = 0.6
    return b
M['wood'] = node_mat('wood', wood_b((0.42, 0.25, 0.12)))
M['floor'] = node_mat('floor', wood_b((0.55, 0.33, 0.16), 1.2))
WALLS = [mat(f'wall{i}', c, 0.8) for i, c in enumerate([
    (0.50, 0.66, 0.80), (0.86, 0.58, 0.58), (0.92, 0.80, 0.48), (0.62, 0.80, 0.68), (0.90, 0.86, 0.76), (0.72, 0.62, 0.84), (0.86, 0.66, 0.44)])]
ROOFS = [mat(f'roof{i}', c, 0.7) for i, c in enumerate([(0.42, 0.12, 0.10), (0.20, 0.22, 0.30), (0.30, 0.20, 0.14), (0.16, 0.32, 0.28)])]
M['trim'] = mat('trim', (0.95, 0.95, 0.92), 0.5)
M['door'] = mat('door', (0.45, 0.10, 0.08), 0.5)
M['door2'] = mat('door2', (0.12, 0.30, 0.22), 0.5)
WINM = [mat(f'window{g}', (0.04, 0.05, 0.08), 0.1, night_emit=((1.0, 0.64, 0.30), 5.0), group=f'NG{g}') for g in range(4)]
BULBM = [mat(f'bulb{g}', (1.0, 0.85, 0.6), 0.3, night_emit=((1.0, 0.70, 0.36), 40.0), group=f'NG{g}') for g in range(4)]
M['bulbtree_r'] = mat('bulbtree_r', (1, 0.2, 0.2), 0.3, night_emit=((1.0, 0.15, 0.1), 40.0), group='NTree')
M['bulbtree_b'] = mat('bulbtree_b', (0.3, 0.4, 1), 0.3, night_emit=((0.25, 0.45, 1.0), 40.0), group='NTree')
M['bulbtree_y'] = mat('bulbtree_y', (1, 0.8, 0.3), 0.3, night_emit=((1.0, 0.72, 0.25), 40.0), group='NTree')
M['star'] = mat('star', (1, 0.8, 0.3), 0.3, night_emit=((1.0, 0.75, 0.3), 30.0), group='NTree', metal=0.5)
M['lampglass'] = mat('lampglass', (1, 0.8, 0.5), 0.3, night_emit=((1.0, 0.7, 0.35), 25.0))
M['iron'] = mat('iron', (0.03, 0.03, 0.035), 0.45, metal=0.6)
M['pine'] = mat('pine', (0.03, 0.12, 0.07), 0.9)
M['pine2'] = mat('pine2', (0.05, 0.16, 0.08), 0.9)
M['trunk'] = mat('trunk', (0.15, 0.09, 0.05), 0.9)
M['coal'] = mat('coal', (0.01, 0.01, 0.012), 0.35)
M['carrot'] = mat('carrot', (0.95, 0.38, 0.05), 0.5)
M['stick'] = mat('stick', (0.20, 0.12, 0.06), 0.9)
M['wreath'] = mat('wreath', (0.04, 0.22, 0.08), 0.8)
M['red'] = mat('red', (0.75, 0.04, 0.05), 0.5)
M['mountain'] = node_mat('mountain', lambda nt, p: noise_bump(nt, p, 0.004, 0.6, (0.05, 0.055, 0.07), (0.12, 0.12, 0.15)))
M['flake'] = mat('flake', (1, 1, 1), 0.5, emit=(0.85, 0.9, 1.0), estr=0.6)
# giant
def skin_b(nt, p):
    noise_bump(nt, p, 0.35, 0.3, (0.66, 0.68, 0.72), (0.84, 0.85, 0.88))
    p.inputs['Roughness'].default_value = 0.55
    p.inputs['Subsurface Weight'].default_value = 0.0
M['gskin'] = node_mat('gskin', skin_b)
M['gsocket'] = mat('gsocket', (0.20, 0.17, 0.24), 0.8)
M['gmouth'] = mat('gmouth', (0.02, 0.01, 0.012), 0.8)
M['gteeth'] = mat('gteeth', (0.85, 0.80, 0.62), 0.35)
M['gbrow'] = mat('gbrow', (0.02, 0.02, 0.025), 0.6)
M['gnail'] = mat('gnail', (0.015, 0.015, 0.02), 0.25)
M['gcoat'] = mat('gcoat', (0.012, 0.012, 0.018), 0.6)
M['gred'] = mat('gred', (0.42, 0.01, 0.025), 0.45)
M['gcap1'] = mat('gcap1', (0.08, 0.12, 0.35), 0.8)
M['gcap2'] = mat('gcap2', (0.85, 0.85, 0.82), 0.8)
M['ghair'] = mat('ghair', (0.012, 0.012, 0.016), 0.3)
def eye_b(nt, p):
    # eyeball: white, pale blue-grey iris with a dark ring and a small black pupil, facing the object's -Y axis
    N = nt.nodes; L = nt.links; tc = N.new('ShaderNodeTexCoord')
    sp = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sp.inputs[0])
    # radial distance from the -Y axis on the front: r = sqrt(x^2+z^2) (unit sphere)
    x2 = N.new('ShaderNodeMath'); x2.operation = 'MULTIPLY'; L.new(sp.outputs['X'], x2.inputs[0]); L.new(sp.outputs['X'], x2.inputs[1])
    z2 = N.new('ShaderNodeMath'); z2.operation = 'MULTIPLY'; L.new(sp.outputs['Z'], z2.inputs[0]); L.new(sp.outputs['Z'], z2.inputs[1])
    ad = N.new('ShaderNodeMath'); ad.operation = 'ADD'; L.new(x2.outputs[0], ad.inputs[0]); L.new(z2.outputs[0], ad.inputs[1])
    sq = N.new('ShaderNodeMath'); sq.operation = 'SQRT'; L.new(ad.outputs[0], sq.inputs[0])
    back = N.new('ShaderNodeMath'); back.operation = 'GREATER_THAN'; back.inputs[1].default_value = 0.0; L.new(sp.outputs['Y'], back.inputs[0])
    nr = N.new('ShaderNodeMath'); nr.operation = 'MULTIPLY'; nr.inputs[1].default_value = 1.0 / (0.185 * HS); L.new(sq.outputs[0], nr.inputs[0])
    rr = N.new('ShaderNodeMath'); rr.operation = 'MAXIMUM'; L.new(nr.outputs[0], rr.inputs[0]); L.new(back.outputs[0], rr.inputs[1])
    cr = N.new('ShaderNodeValToRGB'); E_ = cr.color_ramp.elements; cr.color_ramp.interpolation = 'LINEAR'
    E_[0].position = 0.0; E_[0].color = (0.005, 0.005, 0.008, 1)
    E_[1].position = 0.15; E_[1].color = (0.005, 0.005, 0.008, 1)
    for pos, c in ((0.17, (0.25, 0.0, 0.0)), (0.36, (0.62, 0.01, 0.01)), (0.40, (0.06, 0.0, 0.0)), (0.44, (0.88, 0.80, 0.74)), (1.0, (0.80, 0.62, 0.58))):
        e = E_.new(pos); e.color = (*c, 1)
    L.new(rr.outputs[0], cr.inputs['Fac']); L.new(cr.outputs['Color'], p.inputs['Base Color'])
    ce = N.new('ShaderNodeValToRGB'); E2 = ce.color_ramp.elements; ce.color_ramp.interpolation = 'LINEAR'   # glow: the red iris only
    E2[0].position = 0.0; E2[0].color = (0, 0, 0, 1); E2[1].position = 0.16; E2[1].color = (0, 0, 0, 1)
    for pos, c in ((0.18, (1.0, 0.0, 0.0)), (0.36, (1.0, 0.03, 0.0)), (0.40, (0, 0, 0)), (1.0, (0, 0, 0))):
        e = E2.new(pos); e.color = (*c, 1)
    L.new(rr.outputs[0], ce.inputs['Fac']); L.new(ce.outputs['Color'], p.inputs['Emission Color'])
    p.inputs['Roughness'].default_value = 0.08; p.inputs['Coat Weight'].default_value = 0.6
    p.name = 'EYEBSDF'
M['geye'] = node_mat('geye', eye_b)
def imgmat(name, path, rough=0.7, box_proj=False, scale=1.0):
    def b(nt, p):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(path)
        if box_proj:
            t.projection = 'BOX'; t.projection_blend = 0.1
            tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale, scale, scale)
            nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
        nt.links.new(t.outputs['Color'], p.inputs['Base Color']); p.inputs['Roughness'].default_value = rough
    return node_mat(name, b)
M['wallpaper'] = imgmat('wallpaper', f'{TEX}/wallpaper.png', 0.8, True, 0.45)
M['quilt'] = imgmat('quilt', f'{TEX}/quilt.png', 0.9, True, 0.5)
M['stripe'] = imgmat('stripe', f'{TEX}/stripe.png', 0.8, True, 1.6)
M['sheet'] = mat('sheet', (0.92, 0.9, 0.86), 0.8)
M['lampshade'] = mat('lampshade', (1.0, 0.85, 0.6), 0.6, night_emit=((1.0, 0.6, 0.3), 3.0), group='NRoom')
M['ceiling'] = mat('ceiling', (0.78, 0.70, 0.58), 0.8)
M['glass'] = mat('glass', (0.7, 0.8, 0.9), 0.02)
M['glass'].node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value = 1.0
# the moon: no fog on it, so it shows through the haze
M['moon'] = bpy.data.materials.new('moon'); M['moon'].use_nodes = True
_mn = M['moon'].node_tree.nodes; _mo = _mn['Material Output']; _me = _mn.new('ShaderNodeEmission'); _me.inputs['Color'].default_value = (1.0, 0.07, 0.02, 1); _me.inputs['Strength'].default_value = 0.9
M['moon'].node_tree.links.new(_me.outputs[0], _mo.inputs['Surface'])
M['shadow'] = mat('shadow', (0.0, 0.0, 0.0), 1.0)
_sp = M['shadow'].node_tree.nodes['Principled BSDF']; _sp.inputs['Alpha'].default_value = 0.8
M['redglow'] = mat('redglow', (1, 0.1, 0.05), 0.4, emit=(1.0, 0.04, 0.02), estr=7.0)
M['fang'] = mat('fang', (0.97, 0.96, 0.92), 0.3)

# ------------------------------------------------------------------ primitives
_mc = {}
def box_mesh(sx, sy, sz):
    k = (round(sx, 3), round(sy, 3), round(sz, 3))
    if k in _mc: return _mc[k]
    me = bpy.data.meshes.new('box'); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co.x *= sx; v.co.y *= sy; v.co.z *= sz
    bm.to_mesh(me); bm.free(); _mc[k] = me; return me

def link(ob, parent=None):
    SCOL.objects.link(ob)
    if parent: ob.parent = parent
    return ob

def box(name, size, loc, m, parent=None, bevel=0.0, rot=(0, 0, 0)):
    ob = bpy.data.objects.new(name, box_mesh(*size)); ob.location = loc; ob.rotation_euler = rot
    ob.data.materials.clear() if False else None
    if not ob.data.materials: ob.data.materials.append(m)
    ob.material_slots[0].link = 'OBJECT'; ob.material_slots[0].material = m
    if bevel:
        b = ob.modifiers.new('bev', 'BEVEL'); b.width = bevel; b.segments = 2; b.limit_method = 'NONE'
    return link(ob, parent)

def empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None); e.location = loc; return link(e, parent)

def mesh_from_bm(name, bm, m, parent=None, smooth=False):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth:
        for pl in me.polygons: pl.use_smooth = True
    me.materials.append(m); ob = bpy.data.objects.new(name, me); return link(ob, parent)

def prism_roof(name, w, d, h, loc, m, overhang=0.6, parent=None):
    """gable roof, ridge along x"""
    bm = bmesh.new(); W = w / 2 + overhang; D = d / 2 + overhang
    vs = [bm.verts.new(v) for v in [(-W, -D, 0), (W, -D, 0), (W, D, 0), (-W, D, 0), (-W, 0, h), (W, 0, h)]]
    for f in [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]:
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_from_bm(name, bm, m, parent); ob.location = loc
    s = ob.modifiers.new('sol', 'SOLIDIFY'); s.thickness = 0.35
    return ob

def pyramid(name, w, h, loc, m, parent=None):
    bm = bmesh.new(); W = w / 2
    vs = [bm.verts.new(v) for v in [(-W, -W, 0), (W, -W, 0), (W, W, 0), (-W, W, 0), (0, 0, h)]]
    for f in [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 1, 0)]: bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_from_bm(name, bm, m, parent); ob.location = loc; return ob

def cyl(name, r, h, loc, m, verts=16, parent=None, rot=(0, 0, 0), r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r if r2 is None else r2, depth=h)
    ob = mesh_from_bm(name, bm, m, parent, smooth=True); ob.location = loc; ob.rotation_euler = rot; return ob

def ball(name, r, loc, m, parent=None, scale=(1, 1, 1), seg=24):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    ob = mesh_from_bm(name, bm, m, parent, smooth=True); ob.location = loc; ob.scale = scale; return ob

# ------------------------------------------------------------------ world (sky) + lights
w = bpy.data.worlds.new('sky'); sc.world = w; w.use_nodes = True
WN = w.node_tree.nodes; WL = w.node_tree.links
bg = WN['Background']
tc = WN.new('ShaderNodeTexCoord'); sep = WN.new('ShaderNodeSeparateXYZ'); WL.new(tc.outputs['Generated'], sep.inputs[0])
ramp = WN.new('ShaderNodeValToRGB'); ramp.name = 'skyramp'
ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[1].position = 0.45
WL.new(sep.outputs['Z'], ramp.inputs['Fac'])
vor = WN.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 260; WL.new(tc.outputs['Generated'], vor.inputs['Vector'])
st = WN.new('ShaderNodeMapRange'); st.inputs['From Min'].default_value = 0.93; st.inputs['From Max'].default_value = 1.0
st.inputs['To Max'].default_value = 3.0
WL.new(vor.outputs['Color'], st.inputs['Value'])  # color -> first channel
sv = WN.new('ShaderNodeValue'); sv.name = 'stars'; sv.outputs[0].default_value = 0.0
stm = WN.new('ShaderNodeMath'); stm.operation = 'MULTIPLY'; WL.new(st.outputs['Result'], stm.inputs[0]); WL.new(sv.outputs[0], stm.inputs[1])
up = WN.new('ShaderNodeMath'); up.operation = 'GREATER_THAN'; up.inputs[1].default_value = 0.05; WL.new(sep.outputs['Z'], up.inputs[0])
stm2 = WN.new('ShaderNodeMath'); stm2.operation = 'MULTIPLY'; WL.new(stm.outputs[0], stm2.inputs[0]); WL.new(up.outputs[0], stm2.inputs[1])
addc = WN.new('ShaderNodeMix'); addc.data_type = 'RGBA'; addc.blend_type = 'ADD'
WL.new(stm2.outputs[0], addc.inputs['Factor']); WL.new(ramp.outputs['Color'], addc.inputs[6]); addc.inputs[7].default_value = (0.8, 0.85, 1, 1)
WL.new(addc.outputs[2], bg.inputs['Color'])

def light(name, kind, loc, energy, color, size=0.5, rot=(0, 0, 0)):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = color
    if kind == 'SUN': ld.angle = math.radians(size)
    else: ld.shadow_soft_size = size
    ob = bpy.data.objects.new(name, ld); ob.location = loc; ob.rotation_euler = rot; return link(ob)
sun = light('sun', 'SUN', (0, 0, 100), 4.0, (1.0, 0.93, 0.82), 2.0, (math.radians(50), 0, math.radians(-35)))
moon = light('moon', 'SUN', (0, 0, 100), 0.0, (0.55, 0.68, 1.0), 1.0, (math.radians(55), 0, math.radians(150)))
key = light('keylight', 'AREA', (0, 0, 5), 0.0, (1, 0.85, 0.7), 2.0)
key.data.shape = 'DISK'; key.data.size = 3.0


rim = light('rimlight', 'AREA', (0, 0, 5), 0.0, (0.6, 0.75, 1.0), 2.0)
rim.data.shape = 'DISK'; rim.data.size = 4.0

def ngroup(x): return max(0, min(3, int((x + 60) / 30)))

# ------------------------------------------------------------------ ground, road, snow banks
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=120, y_segments=120, size=200)
rr_ = random.Random(3)
for v in bm.verts:
    x, y = v.co.x, v.co.y
    if abs(y) > 26 or abs(x) > 80:
        v.co.z = 1.5 * math.sin(x * 0.05 + 1) * math.cos(y * 0.04) + 0.02 * max(0.0, abs(y) - 26) ** 1.3
ground = mesh_from_bm('ground', bm, M['snowbig'], smooth=True)
M['road'] = node_mat('road', stone_build((0.09, 0.09, 0.10), (0.20, 0.19, 0.18), (0.05, 0.07, 0.04), 0.3, 0.7))
box('road', (220, STREET_HALF * 2 - 0.6, 0.06), (0, 0, 0.03), M['road'])


# ------------------------------------------------------------------ string-light helper: many small bulbs in one mesh
def bulbs_mesh(name, pts, m, r=0.07, parent=None):
    bm = bmesh.new()
    for p in pts:
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
        for v in res['verts']: v.co += Vector(p)
    ob = mesh_from_bm(name, bm, m, parent, smooth=True); return ob
def wire_mesh(name, pts, parent=None, r=0.012):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 0
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
    ob = bpy.data.objects.new(name, cu); ob.data.materials.append(M['iron']); return link(ob, parent)
def strand(a, b, sag, step=0.45, clip=None):
    a = Vector(a); b = Vector(b); n = max(2, int((b - a).length / step)); out = []
    for i in range(n + 1):
        t = i / n; p = a.lerp(b, t)
        if clip: p.z -= sag * abs(math.sin(math.pi * ((t * (b - a).length / clip) % 1.0)))
        else: p.z -= sag * 4 * t * (1 - t)
        out.append(tuple(p))
    return out

# ------------------------------------------------------------------ houses (gable facing the street, thick snow on the roof)
HOUSES = []
def gable(name, w, d, rh, loc, m, overhang, parent, solid=0.3):
    ob = prism_roof(name, d, w, rh, loc, m, overhang, parent); ob.rotation_euler = (0, 0, math.pi / 2)
    if solid is None: ob.modifiers.clear()
    else: ob.modifiers['sol'].thickness = solid
    return ob
def house(x, side, w, d, h, wall, roof, seed, front=FRONT, lights=True, hollow=False):
    r = random.Random(seed); g = ngroup(x)
    y0 = side * (front + d / 2)
    root = empty(f'house{seed}', (x, y0, 0)); root.rotation_euler = (0, 0, 0 if side > 0 else math.pi)
    # local frame: facade at local y = -d/2 (faces the street)
    fy = -d / 2
    if not hollow:
        box(f'h{seed}_walls', (w, d, h), (0, 0, h / 2), wall, root)
    rh = w * 0.42
    gable(f'h{seed}_gw', w, d, rh, (0, 0, h), wall, 0.0, root, None)
    gable(f'h{seed}_roof', w, d, rh, (0, 0, h + 0.02), roof, 0.6, root, 0.3)
    box(f'h{seed}_base', (w + 0.2, d + 0.2, 0.7), (0, 0, 0.35), M['trim'], root)
    if r.random() < 0.6:
        box(f'h{seed}_chim', (0.9, 0.9, 2.6), (w * 0.22, d * 0.15, h + rh * 0.55 + 0.8), ROOFS[2], root)
        box(f'h{seed}_chims', (1.05, 1.05, 0.25), (w * 0.22, d * 0.15, h + rh * 0.55 + 2.2), ROOFS[1], root)
    W = WINM[g]
    def window(tag, xx, zz, ww=1.2, hh=1.4):
        box(f'h{seed}_wf{tag}', (ww + 0.3, 0.12, hh + 0.3), (xx, fy - 0.04, zz), M['trim'], root)
        box(f'h{seed}_w{tag}', (ww, 0.12, hh), (xx, fy - 0.08, zz), W, root)
        box(f'h{seed}_wx{tag}', (0.07, 0.14, hh), (xx, fy - 0.1, zz), M['trim'], root)
        box(f'h{seed}_wy{tag}', (ww, 0.14, 0.07), (xx, fy - 0.1, zz), M['trim'], root)
        box(f'h{seed}_ws{tag}', (ww + 0.4, 0.3, 0.12), (xx, fy - 0.15, zz - hh / 2 - 0.12), M['trim'], root)
    if not hollow:
        for k, xx in enumerate((-w * 0.28, w * 0.28)):
            window(f'a{k}', xx, h * 0.3)
            window(f'b{k}', xx, h * 0.74)
        box(f'h{seed}_door', (1.2, 0.14, 2.3), (0, fy - 0.06, 1.15 + 0.35), r.choice([M['door'], M['door2']]), root)
        box(f'h{seed}_doorf', (1.5, 0.1, 2.5), (0, fy - 0.03, 1.25 + 0.35), M['trim'], root)
        if False:
            tor = bpy.data.meshes.new(f'h{seed}_wreathm'); bmw = bmesh.new()
            bmesh.ops.create_cone(bmw, cap_ends=False, segments=16, radius1=0.38, radius2=0.38, depth=0.12)
            bmw.to_mesh(tor); bmw.free(); tor.materials.append(M['wreath'])
            wo = bpy.data.objects.new(f'h{seed}_wreath', tor); wo.location = (0, fy - 0.2, 2.3); wo.rotation_euler = (math.pi / 2, 0, 0); link(wo, root)
            m_ = wo.modifiers.new('sol', 'SOLIDIFY'); m_.thickness = 0.16
            box(f'h{seed}_bow', (0.25, 0.08, 0.16), (0, fy - 0.3, 1.98), M['red'], root)
    window('g', 0, h + rh * 0.35, 0.8, 0.8)
    if False:
        # string lights along the front gable edges and over the door
        ov = 0.6; yy = fy - ov - 0.05
        L_ = strand((-w / 2 - ov, yy, h - 0.05), (0, yy, h + rh + 0.15), 0.12, 0.42, 1.1)
        R_ = strand((0, yy, h + rh + 0.15), (w / 2 + ov, yy, h - 0.05), 0.12, 0.42, 1.1)
        pts = L_ + R_[1:]
        bulbs_mesh(f'h{seed}_bulbs', [Vector(p) - Vector((0, 0, 0.07)) for p in pts], BULBM[g], 0.075, root)
        wire_mesh(f'h{seed}_wire', pts, root)
        D_ = strand((-1.2, fy - 0.25, 2.95), (1.2, fy - 0.25, 2.95), 0.35, 0.3)
        bulbs_mesh(f'h{seed}_bulbsd', [Vector(p) - Vector((0, 0, 0.06)) for p in D_], BULBM[g], 0.06, root)
    HOUSES.append(dict(x=x, y=y0, w=w, d=d, h=h, side=side, root=root.name, g=g))
    return root

seed = 0
for side in (1, -1):
    x = -78.0
    while x < 78:
        w = rnd.uniform(7.5, 9.5); d = rnd.uniform(8, 10); h = rnd.uniform(5.6, 7.4)
        cx = x + w / 2
        skip = side == 1 and abs(cx - MIA[0]) < (w / 2 + MIA_W / 2 + 1.0)
        skip = skip or (side == -1 and abs(cx - TREE[0]) < 13)
        if not skip:
            house(cx, side, w, d, h, rnd.choice(WALLS), rnd.choice(ROOFS), seed); seed += 1
        x += w + rnd.uniform(2.5, 4.5)
for side in (1, -1):
    for k in range(12):
        cx = -72 + k * 13 + rnd.uniform(-2, 2)
        if side == 1 and abs(cx - MIA[0]) < 12: continue
        house(cx, side, rnd.uniform(7, 9), 8, rnd.uniform(6, 8.5), rnd.choice(WALLS), rnd.choice(ROOFS), seed, front=FRONT + 14, lights=rnd.random() < 0.6); seed += 1

# ------------------------------------------------------------------ her house (hollow upstairs bedroom with a real window)
mx, my = MIA
MH = empty('miahouse', (mx, my, 0))
wallm = WALLS[0]; t = 0.3; W2, D2 = MIA_W / 2, MIA_D
wx0, wx1 = -WIN_W / 2, WIN_W / 2; wz0, wz1 = WIN[2] - WIN_H / 2, WIN[2] + WIN_H / 2
# front wall in pieces around the bedroom window and the front door
dz1 = 2.6
box('mh_f_left', (W2 + wx0, t, MIA_H), ((-W2 + wx0) / 2, t / 2, MIA_H / 2), wallm, MH)
box('mh_f_right', (W2 - wx1, t, MIA_H), ((W2 + wx1) / 2, t / 2, MIA_H / 2), wallm, MH)
box('mh_f_top', (WIN_W, t, MIA_H - wz1), (0, t / 2, (MIA_H + wz1) / 2), wallm, MH)
box('mh_f_mid', (WIN_W, t, wz0 - dz1), (0, t / 2, (wz0 + dz1) / 2), wallm, MH)
box('mh_back', (MIA_W, t, MIA_H), (0, D2 - t / 2, MIA_H / 2), wallm, MH)
for sx in (-1, 1): box(f'mh_side{sx}', (t, D2, MIA_H), (sx * (W2 - t / 2), D2 / 2, MIA_H / 2), wallm, MH)
box('mh_floor2', (MIA_W - 0.2, D2 - 0.2, 0.25), (0, D2 / 2, FLOOR2 - 0.12), M['floor'], MH)
box('mh_ceil', (MIA_W - 0.2, D2 - 0.2, 0.2), (0, D2 / 2, MIA_H - 0.1), M['ceiling'], MH)
box('mh_ground', (MIA_W - 0.2, D2 - 0.2, 0.2), (0, D2 / 2, 0.1), M['floor'], MH)
# door (hinged on its left edge) + dark hall behind
DH = empty('mia_door', (-0.8, -0.05, 0.0), MH)
box('mia_doorb', (1.6, 0.14, dz1 - 0.05), (0.8, 0, dz1 / 2), M['door2'], DH)
box('mh_doorf', (2.0, 0.1, dz1 + 0.25), (0, -0.04, (dz1 + 0.25) / 2), M['trim'], MH)
# fake hole for the door: the trim frame goes round it, the wall pieces leave it open
box('mh_f_lowl', (0.01, 0.01, 0.01), (0, 0, -5), wallm, MH)
# ground floor windows (glow panels)
for k, xx in enumerate((-2.9, 2.9)):
    box(f'mh_gwf{k}', (1.5, 0.12, 1.7), (xx, -0.05, 1.9), M['trim'], MH)
    box(f'mh_gw{k}', (1.2, 0.12, 1.4), (xx, -0.08, 1.9), WINM[1], MH)
# bedroom window frame + cross bars + sill
for nm, sz, lc in (('top', (WIN_W + 0.3, 0.4, 0.15), (0, 0.05, wz1 + 0.07)), ('bot', (WIN_W + 0.5, 0.55, 0.15), (0, -0.05, wz0 - 0.07)),
                   ('l', (0.15, 0.4, WIN_H + 0.3), (wx0 - 0.07, 0.05, WIN[2])), ('r', (0.15, 0.4, WIN_H + 0.3), (wx1 + 0.07, 0.05, WIN[2])),
                   ('mv', (0.06, 0.08, WIN_H), (0, 0.15, WIN[2])), ('mh', (WIN_W, 0.08, 0.06), (0, 0.15, WIN[2]))):
    box(f'mh_win_{nm}', sz, lc, M['trim'], MH)
gl_ = box('mh_win_glass', (WIN_W, 0.03, WIN_H), (0, 0.10, WIN[2]), M['glass'], MH); gl_.visible_shadow = False
# porch roof under her window (her brother stands on it), on two posts
PORCH_Z = FLOOR2 - 0.45
box('mh_porch', (3.8, 2.4, 0.22), (0, -1.2, PORCH_Z - 0.11), ROOFS[0], MH, bevel=0.03)
box('mh_porchedge', (3.9, 0.14, 0.3), (0, -2.4, PORCH_Z - 0.15), M['trim'], MH)
for sx in (-1, 1): box(f'mh_post{sx}', (0.2, 0.2, PORCH_Z - 0.2), (sx * 1.75, -2.25, (PORCH_Z - 0.2) / 2), M['trim'], MH)
# roof on her house + lights (group 1)
rh = MIA_W * 0.42
gable('mh_gw', MIA_W, MIA_D, rh, (0, D2 / 2, MIA_H), wallm, 0.0, MH, None)
gable('mh_roof', MIA_W, MIA_D, rh, (0, D2 / 2, MIA_H + 0.02), ROOFS[0], 0.6, MH, 0.3)
yy = -0.65
pts = strand((-W2 - 0.6, yy, MIA_H - 0.05), (0, yy, MIA_H + rh + 0.15), 0.12, 0.42, 1.1) + strand((0, yy, MIA_H + rh + 0.15), (W2 + 0.6, yy, MIA_H - 0.05), 0.12, 0.42, 1.1)[1:]
# bulbs round the bedroom window (inside and out)
wp = strand((wx0 - 0.15, -0.12, wz1 + 0.12), (wx1 + 0.15, -0.12, wz1 + 0.12), 0.18, 0.28)
HOUSES.append(dict(x=mx, y=my + D2 / 2, w=MIA_W, d=MIA_D, h=MIA_H, side=1, root='miahouse', g=2))

# ------------------------------------------------------------------ the bedroom
RM = empty('room', (mx, my, 0))
ix0, ix1, iy0, iy1 = -W2 + t + 0.02, W2 - t - 0.02, t + 0.02, D2 - t - 0.02
fz, cz = FLOOR2, MIA_H - 0.2
for nm, sz, lc in (('back', (ix1 - ix0, 0.05, cz - fz), (0, iy1, (fz + cz) / 2)),
                   ('l', (0.05, iy1 - iy0, cz - fz), (ix0, (iy0 + iy1) / 2, (fz + cz) / 2)),
                   ('r', (0.05, iy1 - iy0, cz - fz), (ix1, (iy0 + iy1) / 2, (fz + cz) / 2))):
    box(f'rm_wp_{nm}', sz, lc, M['wallpaper'], RM)
for nm, sz, lc in (('fl', (wx0 - ix0, 0.05, cz - fz), ((ix0 + wx0) / 2, iy0, (fz + cz) / 2)), ('fr', (ix1 - wx1, 0.05, cz - fz), ((ix1 + wx1) / 2, iy0, (fz + cz) / 2)),
                   ('ft', (WIN_W, 0.05, cz - wz1), (0, iy0, (cz + wz1) / 2)), ('fb', (WIN_W, 0.05, wz0 - fz), (0, iy0, (wz0 + fz) / 2))):
    box(f'rm_wp_{nm}', sz, lc, M['wallpaper'], RM)
# skirting + beams
box('rm_skirt', (ix1 - ix0, 0.08, 0.25), (0, iy1 - 0.05, fz + 0.12), M['wood'], RM)
for k in range(4): box(f'rm_beam{k}', (ix1 - ix0, 0.3, 0.3), (0, iy0 + 1.2 + k * 2.2, cz - 0.15), M['wood'], RM)
# bed: against the right wall, head end at the window wall
bx0, bx1, by0, by1 = ix1 - 2.0, ix1 - 0.05, iy0 + 0.3, iy0 + 2.7
bcx, bcy = (bx0 + bx1) / 2, (by0 + by1) / 2
box('bed_frame', (bx1 - bx0, by1 - by0, 0.45), (bcx, bcy, fz + 0.22), M['wood'], RM)
box('bed_head', (bx1 - bx0, 0.15, 1.4), (bcx, by0 - 0.05, fz + 0.7), M['wood'], RM)
box('bed_foot', (bx1 - bx0, 0.15, 0.9), (bcx, by1 + 0.05, fz + 0.45), M['wood'], RM)
box('bed_mattress', (bx1 - bx0 - 0.1, by1 - by0 - 0.1, 0.3), (bcx, bcy, fz + 0.6), M['sheet'], RM, bevel=0.06)
box('bed_pillow', (1.2, 0.5, 0.22), (bcx, by0 + 0.4, fz + 0.85), M['sheet'], RM, bevel=0.09)
box('bed_quilt', (bx1 - bx0 + 0.06, by1 - by0 - 0.8, 0.12), (bcx, bcy + 0.38, fz + 0.79), M['quilt'], RM, bevel=0.04)
BED = (bcx, bcy, fz + 0.75)
cx0, cx1 = ix0 + 0.05, ix0 + 2.0; ccx = (cx0 + cx1) / 2
box('bed2_frame', (cx1 - cx0, by1 - by0, 0.45), (ccx, bcy, fz + 0.22), M['wood'], RM)
box('bed2_head', (cx1 - cx0, 0.15, 1.4), (ccx, by0 - 0.05, fz + 0.7), M['wood'], RM)
box('bed2_foot', (cx1 - cx0, 0.15, 0.9), (ccx, by1 + 0.05, fz + 0.45), M['wood'], RM)
box('bed2_mattress', (cx1 - cx0 - 0.1, by1 - by0 - 0.1, 0.3), (ccx, bcy, fz + 0.6), M['sheet'], RM, bevel=0.06)
box('bed2_pillow', (1.2, 0.5, 0.16), (ccx, by0 + 0.4, fz + 0.83), M['sheet'], RM, bevel=0.07)
Q2 = empty('bed2_quiltp', (ccx, by1 - 0.05, fz + 0.75), RM)     # pivot at the foot end; the rig scales it along y
box('bed2_quilt', (cx1 - cx0 + 0.06, 1.0, 0.5), (0, -0.5, 0.18), M['quilt'], Q2, bevel=0.12)
box('rm_stand2', (0.7, 0.6, 0.7), (cx1 + 0.55, by0 + 0.1, fz + 0.35), M['wood'], RM)
BED2 = (mx + ccx, my + by0 + 0.4, fz + 0.85)
# the shadow that rises on the left wall behind his bed: head with pointed ears, high collar, cape
bm = bmesh.new(); pts_ = []
prof = [(0.0, 0.0), (1.6, 0.0), (1.75, 1.2), (2.6, 2.4), (1.2, 2.2), (1.05, 2.6), (0.75, 2.75), (0.62, 3.3), (0.42, 3.75), (0.33, 3.55), (0.2, 3.62), (0.0, 3.6)]
vs_ = [bm.verts.new((0.0, x, z)) for x, z in prof] + [bm.verts.new((0.0, -x, z)) for x, z in reversed(prof[1:-1])]
bm.faces.new(vs_)
shd = mesh_from_bm('wallshadow', bm, M['shadow'], RM); shd.location = (ix0 + 0.06, by0 + 0.75, fz + 0.2)
# two red eyes for the gap between the closed curtains (shown at the end)
for sx in (-1, 1): ball(f'gap_eye{sx}', 0.035, (0.45 + sx * 0.07, iy0 + 0.55, WIN[2] - 0.05), M['redglow'], RM, scale=(1, 0.5, 0.7))
# nightstand + lamp, bunting, picture, rug
box('rm_stand', (0.7, 0.6, 0.7), (bx0 - 0.55, by0 + 0.1, fz + 0.35), M['wood'], RM)
cyl('rm_lampbase', 0.08, 0.4, (bx0 - 0.55, by0 + 0.1, fz + 0.9), M['trim'], 12, RM)
cyl('rm_lampshade', 0.25, 0.3, (bx0 - 0.55, by0 + 0.1, fz + 1.2), M['lampshade'], 16, RM, r2=0.16)
rl = bpy.data.lights.new('room_light', 'POINT'); rl.energy = 0; rl.color = (1.0, 0.65, 0.35); rl.shadow_soft_size = 0.3
rlo = bpy.data.objects.new('room_light', rl); rlo.location = (bx0 - 0.55, by0 + 0.1, fz + 1.15); link(rlo, RM)
fill = bpy.data.lights.new('room_fill', 'AREA'); fill.energy = 0; fill.color = (0.6, 0.72, 1.0); fill.size = 1.8
flo = bpy.data.objects.new('room_fill', fill); flo.location = (mx, my + iy0 + 0.6, WIN[2]); flo.rotation_euler = (math.radians(-80), 0, 0); link(flo)   # world space: the rig moves it
bcol = [M['red'], M['wreath'], WALLS[2], WALLS[0]]
for k in range(14):
    xx = ix0 + 0.4 + k * (ix1 - ix0 - 0.8) / 13; zz = cz - 0.45 - 0.35 * math.sin(math.pi * k / 13)
    bm = bmesh.new(); vs = [bm.verts.new(v) for v in ((-0.17, 0, 0.12), (0.17, 0, 0.12), (0, 0, -0.25))]; bm.faces.new(vs)
    o = mesh_from_bm(f'rm_flag{k}', bm, bcol[k % 4], RM); o.location = (xx, iy1 - 0.08, zz)
box('rm_picf', (1.1, 0.06, 0.8), (-1.6, iy1 - 0.06, fz + 2.1), M['wood'], RM)
box('rm_pic', (0.9, 0.06, 0.6), (-1.6, iy1 - 0.1, fz + 2.1), WALLS[0], RM)
cyl('rm_rug', 1.3, 0.02, (-0.8, iy0 + 4.0, fz + 0.02), M['quilt'], 32, RM)
# curtains either side of the window (candy stripes)
for sx in (-1, 1): box(f'rm_curt{sx}', (0.45, 0.1, WIN_H + 0.6), (sx * (WIN_W / 2 + 0.3), iy0 + 0.1, WIN[2] - 0.1), M['red'], RM, bevel=0.03)

# ------------------------------------------------------------------ lamps + strings across the street
for i, (lx, ly) in enumerate(LAMPS):
    L0 = empty(f'lamp{i}', (lx, ly, 0))
    cyl(f'lamp_pole{i}', 0.09, 4.4, (0, 0, 2.2), M['iron'], 8, L0)
    box(f'lamp_glass{i}', (0.45, 0.45, 0.6), (0, 0, 4.6), M['lampglass'], L0)
    pyramid(f'lamp_cap{i}', 0.75, 0.38, (0, 0, 4.92), M['iron'], L0)
    ball(f'lamp_snow{i}', 0.12, (0, 0, 5.32), M['iron'], L0, seg=12)
    ld = bpy.data.lights.new(f'lamp_light{i}', 'POINT'); ld.energy = 0; ld.color = (1.0, 0.7, 0.4); ld.shadow_soft_size = 0.3
    lo = bpy.data.objects.new(f'lamp_light{i}', ld); lo.location = (0, 0, 4.4); link(lo, L0)
for k, xs in enumerate(()):
    a = (xs, -STREET_HALF - 1.0, 6.8); b = (xs + 3, STREET_HALF + 1.0, 6.8)
    pts = strand(a, b, 1.3, 0.5)
    g = ngroup(xs)
    bulbs_mesh(f'xs_bulbs{k}', [Vector(p) - Vector((0, 0, 0.09)) for p in pts], BULBM[g], 0.09)
    wire_mesh(f'xs_wire{k}', pts)
    for p in (a, b): cyl(f'xs_pole{k}_{p[1]:.0f}', 0.08, 6.8, (p[0], p[1], 3.4), M['iron'], 8)

# ------------------------------------------------------------------ snowy pines (linked meshes) + the town tree
def pine_mesh(name, green):
    bm = bmesh.new()
    for k, (r, z, hh) in enumerate(((2.2, 2.0, 3.6), (1.7, 3.8, 3.2), (1.1, 5.4, 2.8))):
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=9, radius1=r, radius2=0.05, depth=hh)
        for v in res['verts']: v.co.z += z
        for f in res['faces'] if 'faces' in res else []: f.material_index = 0
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=9, radius1=r * 0.82, radius2=0.04, depth=hh * 0.62)
        for v in res['verts']: v.co.z += z + hh * 0.26
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.25, radius2=0.25, depth=1.4)
    for v in res['verts']: v.co.z += 0.7
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(green); me.materials.append(M['pine'])
    # snow cones are the 2nd, 4th, 6th cone: tag faces by vertex height band
    import numpy as _np
    nf = len(me.polygons); per = nf // 7 if nf % 7 == 0 else None
    if per:
        for i, pl in enumerate(me.polygons): pl.material_index = 1 if (i // per) in (1, 3, 5) else 0
    return me
PM = pine_mesh('pine', M['pine']); PM2 = pine_mesh('pine2', M['pine2'])
def pine(name, loc, s, me=None):
    ob = bpy.data.objects.new(name, me or (PM if rnd.random() < 0.5 else PM2)); ob.location = loc
    ob.scale = (s, s, s * rnd.uniform(0.9, 1.3)); ob.rotation_euler = (0, 0, rnd.uniform(0, 6.28)); return link(ob)
k = 0
for i in range(520):
    x = rnd.uniform(-160, 160); y = rnd.uniform(-160, 160)
    if abs(y) < 31 and abs(x) < 85: continue
    if abs(x) < 26 and 30 < y < 75: continue
    if abs(x) < 40 and -75 < y < -30: continue        # and the space where the vampire stands          # keep the space behind her house clear for the giant
    pine(f'pine_t{k}', (x, y, -0.3), rnd.uniform(1.2, 2.4)); k += 1
# distant snowy mountains
for i in range(22):
    a = i / 22 * 2 * math.pi + rnd.uniform(-0.1, 0.1); r = rnd.uniform(700, 1000); h = rnd.uniform(200, 420)
    c = cyl(f'mtn{i}', rnd.uniform(220, 380), h, (math.cos(a) * r, math.sin(a) * r, h / 2 - 40), M['mountain'], 7, r2=rnd.uniform(5, 30))
    c.rotation_euler = (0, 0, rnd.uniform(0, 6))

# ------------------------------------------------------------------ snowmen (linked meshes): one in nearly every front yard
def snowman_mesh(name, variant):
    bm = bmesh.new(); mi = []
    def sph(r, c, m):
        res = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=r)
        for v in res['verts']: v.co += Vector(c)
        for f in {f for v in res['verts'] for f in v.link_faces}: f.material_index = m
    sph(0.75, (0, 0, 0.68), 0); sph(0.55, (0, 0, 1.72), 0); sph(0.4, (0, 0, 2.5), 0)
    for sy in (-1, 1): sph(0.06, (-0.34, sy * 0.13, 2.6), 1)          # coal eyes, face looks to -x
    for k in range(3): sph(0.06, (-0.54 + 0.06 * abs(k - 1), 0, 1.9 - k * 0.25), 1)
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.07, radius2=0.005, depth=0.5)
    for v in res['verts']: v.co = Matrix.Rotation(math.radians(-90), 3, 'Y') @ v.co + Vector((-0.6, 0, 2.48))
    for f in {f for v in res['verts'] for f in v.link_faces}: f.material_index = 2
    for sy in (-1, 1):
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=5, radius1=0.035, radius2=0.02, depth=1.1)
        for v in res['verts']: v.co = Matrix.Rotation(math.radians(sy * 55), 3, 'X') @ v.co + Vector((0, sy * 0.85, 2.05))
        for f in {f for v in res['verts'] for f in v.link_faces}: f.material_index = 3
    if variant == 1:     # hat
        for rr_, hh, zz in ((0.42, 0.06, 2.82), (0.27, 0.45, 3.05)):
            res = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=rr_, radius2=rr_, depth=hh)
            for v in res['verts']: v.co += Vector((0, 0, zz))
            for f in {f for v in res['verts'] for f in v.link_faces}: f.material_index = 1
    if variant == 2:     # scarf
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.47, radius2=0.42, depth=0.2)
        for v in res['verts']: v.co += Vector((0, 0, 2.15))
        for f in {f for v in res['verts'] for f in v.link_faces}: f.material_index = 4
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    for m_ in (M['snow'], M['coal'], M['carrot'], M['stick'], M['red']): me.materials.append(m_)
    return me
SNOWMEN = []
# picket fences along the yards
for side in (1, -1):
    bm = bmesh.new()
    for k in range(300):
        x = -78 + k * 0.52
        if side == 1 and abs(x - mx) < 1.3: continue      # gate in front of her house
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res['verts']: v.co.x *= 0.09; v.co.y *= 0.06; v.co.z *= 0.9; v.co += Vector((x, side * 5.9, 0.45))
    for zz in (0.3, 0.7):
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res['verts']: v.co.x *= 156; v.co.y *= 0.05; v.co.z *= 0.08; v.co += Vector((0, side * 5.95, zz))
    mesh_from_bm(f'fence{side}', bm, M['trim'])

# ------------------------------------------------------------------ the red moon (no fog on it) + a few bats that the rig flaps around
ball('moon', 34, (120, -900, 330), M['moon'], seg=48)
def bat_mesh(name):
    bm = bmesh.new()
    wing = [(0, 0), (0.25, 0.08), (0.55, 0.12), (0.8, 0.05), (0.7, -0.05), (0.55, 0.0), (0.42, -0.08), (0.3, -0.02), (0.15, -0.1), (0.0, -0.06)]
    for sx in (1, -1):
        vs = [bm.verts.new((x * sx, y, 0)) for x, y in wing]
        if sx < 0: vs = vs[::-1]
        bm.faces.new(vs)
    res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.08)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(M['gcoat']); return me
BATM = bat_mesh('bat')
for i in range(14):
    o = bpy.data.objects.new(f'bat{i}', BATM); link(o); o.location = (0, 0, -100)


# ================================================================== the giant (our own design: long pale face, huge round eyes,
# wide toothy grin, long striped night-cap, long white fingers)
def metaball_object(name, elems, res=0.25, thresh=0.6):
    mb = bpy.data.metaballs.new(name); mb.resolution = res; mb.render_resolution = res; mb.threshold = thresh
    for e in elems:
        el = mb.elements.new(type=e.get('type', 'BALL'))
        el.co = e['co']; el.radius = e['r']
        if 'size' in e: el.size_x, el.size_y, el.size_z = e['size']
        el.use_negative = e.get('neg', False); el.stiffness = e.get('stiff', 2.0)
    ob = bpy.data.objects.new(name, mb); SCOL.objects.link(ob)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob); bpy.data.metaballs.remove(mb)
    out = bpy.data.objects.new(name, me); SCOL.objects.link(out)
    for p in me.polygons: p.use_smooth = True
    return out
def chain(points, radii, step=0.3):
    els = []
    for i in range(len(points) - 1):
        a = Vector(points[i]); b = Vector(points[i + 1]); n = max(2, int((b - a).length / step))
        for k in range(n):
            t = k / n; els.append(dict(co=a.lerp(b, t), r=radii[i] + (radii[i + 1] - radii[i]) * t))
    els.append(dict(co=Vector(points[-1]), r=radii[-1]))
    return els

HEADP = empty('head_pivot', HEAD)          # the whole giant above the waist hangs off this (rig moves / tilts it)
bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=5 if QUICK else 6, radius=1.0)
V = np.array([v.co[:] for v in bm.verts]); D = V / np.linalg.norm(V, axis=1)[:, None]
x, y, z = D[:, 0], D[:, 1], D[:, 2]
front = np.clip(-y, 0, 1)
def gdir(cx, cy, cz, w):
    c = np.array([cx, cy, cz]); c = c / np.linalg.norm(c)
    return np.exp(-(np.arccos(np.clip(D @ c, -1, 1)) / w) ** 2)
EYE_D = [(sx * 0.36, -0.88, 0.16) for sx in (-1, 1)]
r = np.ones(len(D))
for (ex, ey, ez) in EYE_D:
    r -= 0.13 * gdir(ex, ey, ez, 0.22)                     # eye sockets
    r -= 0.07 * gdir(ex * 1.15, -0.8, -0.28, 0.2)          # hollow cheeks
    r += 0.05 * gdir(ex * 1.4, -0.72, -0.02, 0.16)         # cheekbones
r += 0.06 * np.exp(-((z - 0.42) / 0.08) ** 2) * front ** 2 * (np.abs(x) < 0.7)     # brow ridge
nose = np.exp(-(x / 0.075) ** 2) * np.clip((0.3 - z) / 0.42, 0, 1) * np.clip((z + 0.14) / 0.1, 0, 1) * front ** 4
r += 0.20 * nose                                           # long pointy nose
r += 0.05 * gdir(0, -0.6, -0.85, 0.2)                      # pointy chin
P = D * r[:, None]
P[:, 0] *= 0.70 * (1 - 0.25 * np.clip(-z, 0, 1))           # long, narrow jaw
P[:, 1] *= 0.78; P[:, 2] *= 1.42
for v, p in zip(bm.verts, P): v.co = Vector(p * HS)
hl_front = 0.48 - 0.17 * np.exp(-(x / 0.11) ** 2) + 0.12 * np.abs(x) - 0.35 * np.clip(np.abs(x) - 0.55, 0, 1)
bl = np.clip((y + 0.3) / 0.6, 0, 1)
hmask = z > hl_front * (1 - bl) + (-0.42) * bl
hbm = bm.copy()
hbm.verts.ensure_lookup_table()
kill = [hbm.verts[i] for i in range(len(hbm.verts)) if not hmask[i]]
bmesh.ops.delete(hbm, geom=kill, context='VERTS')
for v in hbm.verts: v.co = v.co * 1.03
head = mesh_from_bm('ghead', bm, M['gskin'], HEADP, smooth=True)
hair = mesh_from_bm('g_hairshell', hbm, M['ghair'], HEADP, smooth=True)
hs_ = hair.modifiers.new('sol', 'SOLIDIFY'); hs_.thickness = 0.04 * HS; hs_.offset = 1.0
bpy.context.view_layer.update()
_bm = bmesh.new(); _bm.from_mesh(head.data); HBVH = BVHTree.FromBMesh(_bm); _bm.free()
def surf(xx, zz, off=0.0):
    """point on the face (head-local) in front of (xx, zz), pushed out by off"""
    hit = HBVH.ray_cast(Vector((xx, -3 * HS, zz)), Vector((0, 1, 0)))
    if hit[0] is None: return Vector((xx, -0.5 * HS, zz))
    return hit[0] + hit[1] * off
# --- painted-on decals that hug the face; shape keys give expressions
def decal(name, fn, nu, nv, states, m, off, parent=HEADP, skip=None):
    """fn(u, v, state) -> (x, z) in head-local coords; u,v in 0..1. states: list of names, first is the basis"""
    bm = bmesh.new(); vs = []
    for j in range(nv + 1):
        for i in range(nu + 1):
            xx, zz = fn(i / nu, j / nv, states[0]); vs.append(bm.verts.new(surf(xx, zz, off)))
    for j in range(nv):
        for i in range(nu):
            if skip and skip(i, nu): continue
            a = j * (nu + 1) + i; bm.faces.new((vs[a], vs[a + 1], vs[a + nu + 2], vs[a + nu + 1]))
    ob = mesh_from_bm(name, bm, m, parent, smooth=True)
    if len(states) > 1:
        ob.shape_key_add(name='Basis')
        for st in states[1:]:
            k = ob.shape_key_add(name=st)
            for j in range(nv + 1):
                for i in range(nu + 1):
                    xx, zz = fn(i / nu, j / nv, st); k.data[j * (nu + 1) + i].co = surf(xx, zz, off)
    return ob
# mouth: a wide crescent grin. states: grin (basis), open (talking), flat (no smile), wide (huge open grin)
MZ = -0.46 * 1.42 * HS; MW = 0.58 * 0.70 * HS
def mouth_edges(u, st):
    s = 2 * u - 1
    curve = {'grin': 0.13, 'open': 0.10, 'flat': 0.0, 'wide': 0.17}[st] * HS
    gap = {'grin': 0.14, 'open': 0.22, 'flat': 0.014, 'wide': 0.26}[st] * HS
    w = {'grin': 1.0, 'open': 0.78, 'flat': 0.75, 'wide': 1.12}[st]
    zc = MZ + curve * s * s
    h = gap * (1 - s * s) ** 0.55 + 0.004 * HS
    return s * MW * w, zc + 0.25 * h, zc - 0.75 * h
MST = ['grin', 'open', 'flat', 'wide']
def mouth_fn(u, v, st):
    x_, top, bot = mouth_edges(u, st); return x_, top + (bot - top) * v
decal('gm_mouth', mouth_fn, 40, 4, MST, M['gmouth'], 0.05)
NT = 15
def teeth_fn(row):
    def f(u, v, st):
        k = min(int(u * NT), NT - 1); fu = u * NT - k                # which tooth, and where across it
        fu = 0.17 + 0.66 * min(1.0, max(0.0, (fu - 0.17) / 0.66))   # leave a gap between teeth
        uu = (k + fu) / NT
        x_, top, bot = mouth_edges(uu, st); gap = top - bot
        if row == 0: z0, z1 = top, top - 0.20 * gap
        else: z0, z1 = bot + 0.16 * gap, bot
        return x_, z0 + (z1 - z0) * v
    return f
TSKIP = lambda i, nu: i % 6 == 5     # the quad that spans the gap to the next tooth
decal('gm_teethu', teeth_fn(0), NT * 6, 2, MST, M['gteeth'], 0.09, skip=TSKIP)
decal('gm_teethl', teeth_fn(1), NT * 6, 2, MST, M['gteeth'], 0.09, skip=TSKIP)
def fang_fn(k):
    def f(u, v, st):
        uc = (k + 0.5) / NT; uu = (k - 0.1 + 1.2 * u) / NT
        x_, top, bot = mouth_edges(uu, st); xc, topc, botc = mouth_edges(uc, st)
        ln = max(0.95 * (top - bot), 0.17 * HS)
        return x_ + (xc - x_) * v ** 0.8, top - ln * v
    return f
for k in (3, NT - 4):
    decal(f'gm_fang{k}', fang_fn(k), 6, 6, MST, M['gteeth'], 0.12)
# brows (thin, high, sharply arched). states: calm (basis), up (surprised), down (angry)
for sx in (-1, 1):
    ex = EYE_D[0 if sx < 0 else 1][0] * 0.70 * HS * 0.97
    def brow_fn(u, v, st, sx=sx, ex=ex):
        s = 2 * u - 1; lift = {'calm': 0.0, 'up': 0.09, 'down': -0.03}[st] * HS
        tilt = {'calm': 0.04, 'up': 0.02, 'down': -0.09}[st] * HS        # inner end down = angry
        zc = 0.40 * 1.42 * HS + lift + 0.05 * HS * (1 - s * s) + tilt * (s * sx * -1)
        th = 0.028 * HS * (1 - 0.6 * s * s)
        return ex + s * 0.22 * HS, zc + th * (v - 0.5)
    decal(f'gm_brow{sx}', brow_fn, 24, 2, ['calm', 'up', 'down'], M['gbrow'], 0.06)
# eyes: big round pale balls with a dark ring, set into the sockets. The pupil/iris look out along -Y of the eye object
EYES = []
for sx, (ex, ey, ez) in zip((-1, 1), EYE_D):
    c = surf(ex * 0.70 * HS * 0.97, ez * 1.42 * HS, 0.0)
    rim_ = ball(f'g_eyerim{sx}', 0.2 * HS, (0, 0, 0), M['gsocket'], HEADP, scale=(1, 0.55, 1.08), seg=40)
    rim_.location = c + Vector((0, 0.035 * HS, 0)); rim_.scale = (1.12, 0.5, 1.2)
    ep = empty(f'g_eyep{sx}', c + Vector((0, 0.05 * HS, 0)), HEADP)
    e = ball(f'g_eye{sx}', 0.185 * HS, (0, 0, 0), M['geye'], ep, seg=48)
    lid = ball(f'g_lid{sx}', 0.195 * HS, (0, 0, 0), M['gskin'], ep, scale=(1, 1, 0.02), seg=40)   # blink lid, scaled in z by the rig
    lid.location = (0, 0, 0)
    EYES.append(ep.name)
# ears
for sx in (-1, 1):
    e_ = ball(f'g_ear{sx}', 0.17 * HS, (sx * 0.71 * HS, 0.08 * HS, 0.22 * HS), M['gskin'], HEADP, scale=(0.3, 0.75, 1.9), seg=24)
    e_.rotation_euler = (math.radians(-28), sx * 0.45, 0)
# high vampire collar: black outside, blood red inside, standing up behind the head
bm = bmesh.new(); NA, NZ = 28, 10; vs = []
for j in range(NZ + 1):
    zz = -1.45 + 2.25 * j / NZ; flare = 1.0 + 0.55 * (j / NZ) ** 1.6
    for i in range(NA + 1):
        a = math.radians(-118 + 236 * i / NA)
        rr = 0.78 * HS * flare
        vs.append(bm.verts.new((math.sin(a) * rr, 0.25 * HS + math.cos(a) * rr * 0.85, zz * HS)))
for j in range(NZ):
    for i in range(NA):
        a = j * (NA + 1) + i; bm.faces.new((vs[a], vs[a + 1], vs[a + NA + 2], vs[a + NA + 1]))
col_ = mesh_from_bm('g_vcollar', bm, M['gred'], HEADP, smooth=True)
col_.data.materials.append(M['gcoat'])
so_ = col_.modifiers.new('sol', 'SOLIDIFY'); so_.thickness = 0.05 * HS; so_.material_offset = 1; so_.material_offset_rim = 1
# neck, collar, shoulders and coat (one dark mass going down behind the houses)
body_els = chain([(0, 0.15 * HS, -1.15 * HS), (0, 0.3 * HS, -1.6 * HS)], [0.32 * HS, 0.40 * HS], 0.6)
for sx in (-1, 1):
    body_els += chain([(0, 0.4 * HS, -1.9 * HS), (sx * 1.0 * HS, 0.5 * HS, -2.1 * HS), (sx * 1.6 * HS, 0.55 * HS, -2.8 * HS)], [0.7 * HS, 0.75 * HS, 0.65 * HS], 1.2)
body_els += chain([(0, 0.5 * HS, -2.0 * HS), (0, 0.6 * HS, -3.4 * HS)], [0.9 * HS, 1.0 * HS], 1.2)
body = metaball_object('g_body', body_els, 0.6 if QUICK else 0.4)
body.parent = HEADP; body.location = (0, 0, 0)
body.data.materials.append(M['gcoat'])
cyl('g_neck', 0.30 * HS, 0.9 * HS, (0, 0.18 * HS, -1.05 * HS), M['gskin'], 32, HEADP)
coll = cyl('g_collar', 0.62 * HS, 0.25 * HS, (0, 0.2 * HS, -1.45 * HS), M['gcoat'], 40, HEADP, r2=0.42 * HS)
# ------------------------------------------------------------------ the pointing hand (origin = index fingertip, finger points along -Y)
hand_els = []
FL = 6.0; FR = 0.5       # index finger length and radius (metres)
hand_els += chain([(0, FL, 0), (0, FL * 0.62, 0.05), (0, FL * 0.3, 0.02), (0, 0.25, 0)], [FR * 1.1, FR, FR * 0.92, FR * 0.82], 0.2)
for j, yy in enumerate((FL * 0.62, FL * 0.3)): hand_els.append(dict(co=Vector((0, yy, 0.06)), r=FR * 1.08))   # knuckles
hand_els.append(dict(type='ELLIPSOID', co=Vector((-1.0, FL + 1.6, -0.3)), r=1.0, size=(1.9, 2.2, 0.75)))       # palm
for k, (dx, cl) in enumerate(((-0.95, 1.0), (-1.85, 0.95), (-2.6, 0.8))):                                       # curled fingers
    hand_els += chain([(dx, FL + 0.4, 0), (dx, FL - 0.9, -0.5), (dx, FL - 1.0, -1.5 * cl), (dx, FL + 0.1, -1.9 * cl)], [FR, FR * 0.95, FR * 0.9, FR * 0.85], 0.2)
hand_els += chain([(0.6, FL + 1.8, -0.4), (1.3, FL + 0.6, -0.6), (1.1, FL - 0.4, -1.0)], [FR * 1.2, FR, FR * 0.9], 0.2)      # thumb
hand_els += chain([(-1.0, FL + 3.2, -0.3), (-1.0, FL + 6.0, -0.6)], [1.05, 1.15], 0.4)                                        # wrist
HAND = empty('g_hand')
hm = metaball_object('g_handm', hand_els, 0.16 if QUICK else 0.1)
hm.parent = HAND; hm.data.materials.append(M['gskin'])
nail = ball('g_nail', FR * 0.95, (0, 0.25, 0.24), M['gnail'], HAND, scale=(0.8, 1.6, 0.3), seg=24)
sl = cyl('g_sleeve', 1.5, 30, (-1.0, FL + 20.5, -0.8), M['gcoat'], 32, HAND, rot=(math.pi / 2, 0, 0), r2=1.9)
cuff = cyl('g_cuff', 1.6, 0.8, (-1.0, FL + 5.6, -0.65), M['gred'], 32, HAND, rot=(math.pi / 2, 0, 0))
HAND.location = (0, 60, -40)

# ================================================================== characters (Roblox style, painted toy faces as in v8)
CH_M = {}
def cm(name, col, rough=0.7):
    if name not in CH_M: CH_M[name] = mat('c_' + name, col, rough)
    return CH_M[name]
SKIN = cm('skin', (0.98, 0.70, 0.48), 0.55); BLACK = cm('black', (0.01, 0.01, 0.012), 0.3)
MOUTH = cm('mouth', (0.12, 0.03, 0.03), 0.5); SHOE = cm('shoe', (0.16, 0.10, 0.07))
HEAD_R = 0.36
EYEW = mat('eyewhite', (0.92, 0.92, 0.90), 0.35); BROW = cm('brow', (0.06, 0.035, 0.025), 0.6)
TEETH = mat('teeth', (0.95, 0.94, 0.9), 0.35); TONGUE = cm('tongue', (0.75, 0.22, 0.25), 0.5)
def face_x(y, off=0.0):
    return math.sqrt(max(HEAD_R ** 2 - y * y, 0.0)) + off
def face_parts(name, neck, hc):
    for side in (1, -1):
        y = side * 0.13
        e = empty(name + f'_eyep{side}', (face_x(y), y, hc + 0.05), neck); e.rotation_euler = (0, 0, math.atan2(y, face_x(y)))
        ball(name + f'_eyeo{side}', 1.0, (0.004, 0, 0), BLACK, e, scale=(0.006, 0.085, 0.095), seg=24)
        ball(name + f'_eyew{side}', 1.0, (0.008, 0, 0), EYEW, e, scale=(0.006, 0.075, 0.085), seg=24)
        ball(name + f'_eye{side}', 1.0, (0.012, 0, 0), BLACK, e, scale=(0.006, 0.034, 0.058), seg=20)
        by = side * 0.13
        b = empty(name + f'_browp{side}', (face_x(by, 0.004), by, hc + 0.17), neck); b.rotation_euler = (0, 0, math.atan2(by, face_x(by)))
        box(name + f'_brow{side}', (0.012, 0.11, 0.024), (0, 0, 0), BROW, b, bevel=0.008)
    cu = bpy.data.curves.new(name + '_smilec', 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = 0.011; cu.bevel_resolution = 2
    sp = cu.splines.new('POLY'); n = 9; sp.points.add(n - 1)
    for i in range(n):
        y = -0.085 + 0.17 * i / (n - 1)
        sp.points[i].co = (face_x(y, 0.006), y, hc - 0.13 + 0.028 * (y / 0.085) ** 2, 1)
    so = bpy.data.objects.new(name + '_smile', cu); so.data.materials.append(BLACK); link(so, neck)
    mo = empty(name + '_mouthp', (face_x(0, 0.0), 0, hc - 0.135), neck)
    ball(name + '_mouth', 1.0, (0.006, 0, 0), MOUTH, mo, scale=(0.006, 0.10, 0.07), seg=24)
    box(name + '_teeth', (0.006, 0.13, 0.024), (0.011, 0, 0.045), TEETH, mo)
    ball(name + '_tongue', 1.0, (0.01, 0, -0.036), TONGUE, mo, scale=(0.004, 0.06, 0.026), seg=16)
    for side in (1, -1):
        fy_ = side * 0.06
        fp = empty(name + f'_fangp{side}', (face_x(fy_, 0.008), fy_, hc - 0.115), neck); fp.rotation_euler = (0, 0, math.atan2(fy_, face_x(fy_)))
        cyl(name + f'_fang{side}', 0.018, 0.075, (0, 0, -0.03), M['fang'], 6, fp, r2=0.002)
        ball(name + f'_eyered{side}', 1.0, (0.016, 0, 0), M['redglow'], bpy.data.objects[name + f'_eyep{side}'], scale=(0.006, 0.03, 0.03), seg=16)
        box(name + f'_tear{side}', (0.01, 0.028, 0.16), (0.014, 0, -0.12), cm('tear', (0.55, 0.8, 1.0), 0.05), bpy.data.objects[name + f'_eyep{side}'], bevel=0.004)
def make_char(name, shirt, pants, hair, style, scale=1.0):
    root = empty(name)
    hip = empty(name + '_hip', (0, 0, 0.9), root)
    box(name + '_torso', (0.48, 0.92, 0.9), (0, 0, 0.45), shirt, hip, bevel=0.04)
    for side in (1, -1):
        lp = empty(name + f'_legp{side}', (0, side * 0.23, 0.9), root)
        box(name + f'_leg{side}', (0.44, 0.44, 0.86), (0, 0, -0.43), pants, lp, bevel=0.035)
        box(name + f'_shoe{side}', (0.5, 0.46, 0.16), (0.03, 0, -0.80), SHOE, lp, bevel=0.03)
        ap = empty(name + f'_armp{side}', (0, side * 0.68, 0.82), hip)
        box(name + f'_arm{side}', (0.42, 0.42, 0.86), (0, 0, -0.38), shirt, ap, bevel=0.035)
        box(name + f'_hand{side}', (0.40, 0.40, 0.2), (0, 0, -0.74), SKIN if style != 'mia' else cm('mitten', (0.95, 0.35, 0.55)), ap, bevel=0.03)
    neck = empty(name + '_neck', (0, 0, 0.92), hip)
    hc = 0.36
    hd = cyl(name + '_head', HEAD_R, 0.68, (0, 0, hc), SKIN, verts=40, parent=neck)
    bv = hd.modifiers.new('bev', 'BEVEL'); bv.width = 0.09; bv.segments = 4; bv.limit_method = 'ANGLE'
    face_parts(name, neck, hc)
    if style in ('mia', 'miap'):        # long brown hair with a fringe; pink earmuffs outdoors
        box(name + '_hair', (0.80, 0.80, 0.18), (-0.02, 0, hc + 0.33), hair, neck, bevel=0.04)
        box(name + '_fringe', (0.12, 0.80, 0.12), (0.33, 0, hc + 0.29), hair, neck, bevel=0.03)
        box(name + '_hairb', (0.22, 0.82, 1.05), (-0.33, 0, hc - 0.1), hair, neck, bevel=0.04)
        for side in (1, -1):
            box(name + f'_hairs{side}', (0.55, 0.1, 0.62), (-0.06, side * 0.40, hc + 0.03), hair, neck, bevel=0.03)
        if style == 'mia':
            for side in (1, -1): ball(name + f'_muff{side}', 0.15, (0, side * 0.46, hc + 0.02), cm('muff', (0.98, 0.45, 0.65)), neck, scale=(1, 0.6, 1))
            cu = bpy.data.curves.new(name + '_band', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.03
            sp = cu.splines.new('POLY'); sp.points.add(10)
            for i in range(11):
                a_ = math.pi * i / 10; sp.points[i].co = (0, -0.46 * math.cos(a_), hc + 0.02 + 0.47 * math.sin(a_), 1)
            bo = bpy.data.objects.new(name + '_bando', cu); bo.data.materials.append(cm('muff2', (0.9, 0.3, 0.5))); link(bo, neck)
            box(name + '_scarf', (0.56, 0.96, 0.18), (0, 0, 0.84), cm('scarfp', (0.98, 0.45, 0.65)), hip, bevel=0.04)
    elif style == 'theop':              # pyjamas, messy hair
        box(name + '_hair', (0.78, 0.80, 0.24), (-0.02, 0, hc + 0.31), hair, neck, bevel=0.05)
        box(name + '_hairb', (0.22, 0.80, 0.5), (-0.30, 0, hc + 0.10), hair, neck, bevel=0.04)
        for k_ in range(3): box(name + f'_tuft{k_}', (0.16, 0.14, 0.12), (0.1 - 0.15 * k_, -0.2 + 0.2 * k_, hc + 0.45), hair, neck, bevel=0.03)
    elif style == 'theo':               # bobble hat, scarf
        box(name + '_hairb', (0.22, 0.80, 0.5), (-0.30, 0, hc + 0.10), hair, neck, bevel=0.04)
        box(name + '_beanie', (0.80, 0.80, 0.30), (-0.01, 0, hc + 0.39), cm('tbeanie', (0.15, 0.55, 0.25)), neck, bevel=0.06)
        box(name + '_bfold', (0.84, 0.84, 0.12), (-0.01, 0, hc + 0.27), cm('tbeanie2', (0.9, 0.9, 0.85)), neck, bevel=0.03)
        ball(name + '_pom', 0.15, (-0.05, 0, hc + 0.6), cm('pomr', (0.9, 0.15, 0.15)), neck)
        box(name + '_scarf', (0.56, 0.96, 0.18), (0, 0, 0.84), cm('scarf', (0.85, 0.12, 0.12)), hip, bevel=0.04)
    else:                               # folk kids: hair + hat
        box(name + '_hair', (0.78, 0.78, 0.2), (-0.02, 0, hc + 0.32), hair, neck, bevel=0.04)
        hc_ = cm(f'hat_{name}', (rnd.uniform(0.1, 0.9), rnd.uniform(0.1, 0.6), rnd.uniform(0.1, 0.9)))
        box(name + '_beanie', (0.80, 0.80, 0.26), (-0.01, 0, hc + 0.42), hc_, neck, bevel=0.06)
        ball(name + '_pom', 0.12, (-0.05, 0, hc + 0.6), cm('pom', (0.95, 0.92, 0.85)), neck)
    root.scale = (scale,) * 3
    return root
make_char('miap', M['stripe'], M['stripe'], cm('mhair', (0.32, 0.17, 0.08)), 'miap')
make_char('theo', cm('tcoat', (0.95, 0.62, 0.12)), cm('tpants', (0.18, 0.18, 0.32)), cm('thair', (0.32, 0.17, 0.08)), 'theo', 0.74)
make_char('theop', cm('tpj', (0.30, 0.48, 0.85)), cm('tpj', (0.30, 0.48, 0.85)), cm('thair', (0.32, 0.17, 0.08)), 'theop', 0.74)
# ================================================================== falling snow: one mesh of tiny flakes that the rig keeps around the camera
bm = bmesh.new(); rf = random.Random(5); FLK = []
NF = 900 if QUICK else 1600
for i in range(NF):
    p = Vector((rf.uniform(-1, 1), rf.uniform(0, 1), rf.uniform(-1, 1))); FLK.append(tuple(p))
    res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    for v in res['verts']: v.co = v.co * 0.5
flakes = mesh_from_bm('flakes', bm, M['flake'])
np.save(os.path.splitext(BLEND)[0] + '_flakes.npy', np.array(FLK))
# one big flake for the nose shot
bm = bmesh.new(); vs = []
for k in range(6):
    a_ = k * math.pi / 3
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res['verts']: v.co = Matrix.Rotation(a_, 3, 'Y') @ Vector((v.co.x * 0.006, v.co.y * 0.003, v.co.z * 0.03 + 0.015))
    for sgn in (-1, 1):
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res['verts']: v.co = Matrix.Rotation(a_, 3, 'Y') @ (Matrix.Rotation(sgn * 0.7, 3, 'Y') @ Vector((v.co.x * 0.004, v.co.y * 0.003, v.co.z * 0.012)) + Vector((0, 0, 0.02)))
bigflake = mesh_from_bm('bigflake', bm, M['flake'])
bigflake.location = (0, 0, -50)


# a puff of snow (small balls flying out), placed and scaled by the rig for taps and the sneeze
bm = bmesh.new(); rp = random.Random(9)
for i in range(70):
    d_ = Vector((rp.gauss(0, 1), rp.gauss(0, 1), abs(rp.gauss(0, 1)) * 0.8)).normalized() * rp.uniform(0.3, 1.0)
    res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rp.uniform(0.03, 0.08))
    for v in res['verts']: v.co += d_
puff = mesh_from_bm('puff', bm, M['snow'], smooth=True); puff.location = (0, 0, -60)
puff2 = bpy.data.objects.new('puff2', puff.data); link(puff2); puff2.location = (0, 0, -60)

# ------------------------------------------------------------------ camera + render settings
camd = bpy.data.cameras.new('Cam'); camd.lens = 35; camd.sensor_fit = 'AUTO'; camd.clip_start = 0.02; camd.clip_end = 3000
camd.dof.use_dof = True; camd.dof.aperture_fstop = 4.0
camo = bpy.data.objects.new('Cam', camd); link(camo); sc.camera = camo
r = sc.render; r.engine = 'CYCLES'; r.resolution_x = 360; r.resolution_y = 640; r.resolution_percentage = 100
r.image_settings.file_format = 'JPEG'; r.image_settings.quality = 92
cy = sc.cycles; cy.device = 'CPU'; cy.samples = 16; cy.use_denoising = True
try: cy.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 2; cy.transparent_max_bounces = 8
cy.caustics_reflective = False; cy.caustics_refractive = False; cy.sample_clamp_indirect = 4.0
cy.use_adaptive_sampling = True
r.use_persistent_data = True
try:
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception as e:
    print('look', e)
for ln_ in ('keylight', 'rimlight', 'room_fill'):      # helper lights never show up as bright discs
    O_ = bpy.data.objects[ln_]; O_.visible_camera = False; O_.visible_glossy = False; O_.visible_transmission = False
meta = dict(houses=HOUSES, eyes=EYES, snowmen=SNOWMEN, bed=BED, bed2=BED2)
json.dump(meta, open(os.path.splitext(BLEND)[0] + '_meta.json', 'w'))
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print('saved', BLEND, len(bpy.data.objects), 'objects')
