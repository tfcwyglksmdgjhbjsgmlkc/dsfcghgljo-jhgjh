"""R6 block characters: build (in build.py) and pose (per frame, in shots.py).
Character forward is local +x, left is +y, up is +z. Units: metres. One R6 'stud' = 0.35 m * scale."""
import bpy, math, os
from mathutils import Vector, Matrix, Euler

ST = 0.35  # metres per R6 stud at scale 1

# ------------------------------------------------------------------ building
def _mat(name, color, rough=0.45, spec=0.35, emit=None, estr=0.0):
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1); p.inputs['Roughness'].default_value = rough
    p.inputs['Specular IOR Level'].default_value = spec
    if emit is not None:
        p.inputs['Emission Color'].default_value = (*emit, 1); p.inputs['Emission Strength'].default_value = estr
    return m

def _box(name, size, loc, mat, parent, bevel=0.012, seg=2):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    o = bpy.context.active_object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True)
    o.location = loc; o.parent = parent
    if bevel:
        b = o.modifiers.new('bev', 'BEVEL'); b.width = bevel; b.segments = seg; b.limit_method = 'ANGLE'
    o.data.materials.append(mat)
    for poly in o.data.polygons: poly.use_smooth = True
    return o

def _empty(name, loc, parent=None):
    o = bpy.data.objects.new(name, None); o.empty_display_size = 0.05
    bpy.context.scene.collection.objects.link(o); o.location = loc; o.parent = parent
    return o

def face_material(name, skin, img_path):
    """Skin with a painted face image projected from the front (+x) of the head, by object coordinates."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    p = N['Principled BSDF']; p.inputs['Roughness'].default_value = 0.42; p.inputs['Specular IOR Level'].default_value = 0.3
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sep.inputs[0])
    # head object space: radius R, centre z 0. u = y/(2R)+0.5 mirrored so +y (character's left) is image right... the
    # camera looks at the face from +x, so image left = character right (-y).  u = 0.5 + y/(2R)
    R = 0.21
    mu = N.new('ShaderNodeMath'); mu.operation = 'MULTIPLY_ADD'; mu.inputs[1].default_value = 1 / (2 * R); mu.inputs[2].default_value = 0.5
    L.new(sep.outputs['Y'], mu.inputs[0])
    mv = N.new('ShaderNodeMath'); mv.operation = 'MULTIPLY_ADD'; mv.inputs[1].default_value = 1 / (2 * R); mv.inputs[2].default_value = 0.5
    L.new(sep.outputs['Z'], mv.inputs[0])
    cmb = N.new('ShaderNodeCombineXYZ'); L.new(mu.outputs[0], cmb.inputs[0]); L.new(mv.outputs[0], cmb.inputs[1])
    tex = N.new('ShaderNodeTexImage'); tex.extension = 'CLIP'; tex.interpolation = 'Cubic'
    img = bpy.data.images.load(img_path, check_existing=False); img.name = name + '_img'
    img.alpha_mode = 'STRAIGHT'; tex.image = img
    L.new(cmb.outputs[0], tex.inputs['Vector'])
    front = N.new('ShaderNodeMath'); front.operation = 'GREATER_THAN'; front.inputs[1].default_value = 0.0
    L.new(sep.outputs['X'], front.inputs[0])
    a = N.new('ShaderNodeMath'); a.operation = 'MULTIPLY'; L.new(tex.outputs['Alpha'], a.inputs[0]); L.new(front.outputs[0], a.inputs[1])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = (*skin, 1)
    L.new(a.outputs[0], mix.inputs['Factor']); L.new(tex.outputs['Color'], mix.inputs['B'])
    L.new(mix.outputs['Result'], p.inputs['Base Color'])
    # painted parts are matte
    rg = N.new('ShaderNodeMath'); rg.operation = 'MULTIPLY_ADD'; rg.inputs[1].default_value = 0.4; rg.inputs[2].default_value = 0.42
    L.new(a.outputs[0], rg.inputs[0]); L.new(rg.outputs[0], p.inputs['Roughness'])
    return m

def make_char(name, s, skin, shirt, pants, face_png, extras=None, sleeve=1.0):
    """s = scale (adult 1.0). extras: callable(name, s, parts) adds hats, hair and props.
    sleeve: 1 = long sleeves (skin only on the hand), 0.3 = short sleeves."""
    u = ST * s
    root = _empty(name, (0, 0, 0))
    hip = _empty(name + '_hip', (0, 0, 2 * u), root)          # top of the legs
    hip['s'] = s
    chest = _empty(name + '_chest', (0, 0, 0), hip)             # lean / twist of the upper body
    M = lambda n, c, **k: _mat(n, c, **k)
    msk = M(name + '_skin', skin); msh = M(name + '_shirt', shirt); mpa = M(name + '_pants', pants)
    _box(name + '_torso', (u, 2 * u, 2 * u), (0, 0, u), msh, chest, bevel=0.02 * s)
    neck = _empty(name + '_neck', (0, 0, 2 * u), chest)
    # head: rounded cylinder, radius 0.21 s, height 0.42 s, a little gap above the torso
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.21, depth=0.40, location=(0, 0, 0))
    h = bpy.context.active_object; h.name = name + '_head'
    b = h.modifiers.new('bev', 'BEVEL'); b.width = 0.07; b.segments = 6; b.limit_method = 'ANGLE'
    for poly in h.data.polygons: poly.use_smooth = True
    h.data.materials.append(face_material(name + '_face', skin, face_png))
    h.scale = (s, s, s); h.location = (0, 0, 0.215 * s); h.parent = neck
    parts = {'root': root, 'hip': hip, 'chest': chest, 'neck': neck, 'head': h}
    for side in (1, -1):
        sp = _empty(f'{name}_arm{side}', (0, side * 1.5 * u, 1.75 * u), chest)
        _box(f'{name}_armm{side}', (u, u, 2 * u), (0, 0, -0.75 * u), msh, sp, bevel=0.02 * s)
        hand = _empty(f'{name}_hand{side}', (0, 0, -1.7 * u), sp)
        lp = _empty(f'{name}_leg{side}', (0, side * 0.5 * u, 0), hip)
        _box(f'{name}_legm{side}', (u, u * 0.98, 2 * u), (0, 0, -u), mpa, lp, bevel=0.02 * s)
        parts[f'arm{side}'] = sp; parts[f'hand{side}'] = hand; parts[f'leg{side}'] = lp
    # skin part at the end of each arm (hand, or forearm too for short sleeves)
    sk = 0.7 * u if sleeve >= 1 else (2.0 - 2.0 * sleeve) * u
    for side in (1, -1):
        _box(f'{name}_handm{side}', (u * 1.012, u * 1.012, sk), (0, 0, -1.75 * u + sk / 2), msk, parts[f'arm{side}'], bevel=0.02 * s)
    if extras: extras(name, s, parts)
    return parts

def add_box(name, size, loc, color, parent, rot=(0, 0, 0), bevel=0.01, rough=0.45, emit=None, estr=0.0):
    o = _box(name, size, loc, _mat(name + '_m', color, rough=rough, emit=emit, estr=estr), parent, bevel=bevel)
    o.rotation_euler = rot
    return o

# ------------------------------------------------------------------ posing
def O(n): return bpy.data.objects[n]
def R(d): return math.radians(d)

DEFAULT = dict(loc=(0, 0, 0), yaw=0.0, hipz=0.0, hippitch=0.0, hiproll=0.0, lean=0.0, twist=0.0, side=0.0,
               head=(0.0, 0.0, 0.0),   # yaw (left +), pitch (down +), roll
               armL=(0.0, 0.0), armR=(0.0, 0.0),   # (raise forward deg, out sideways deg)
               armLt=0.0, armRt=0.0,               # twist of the arm about its own length
               legL=0.0, legR=0.0, legLo=0.0, legRo=0.0)

def pose(name, p):
    """p: dict of DEFAULT keys. yaw 0 faces +x."""
    q = dict(DEFAULT); q.update(p)
    O(name).location = q['loc']; O(name).rotation_euler = (0, 0, R(q['yaw']))
    hip = O(name + '_hip'); s = hip.get('s', 1.0)
    hip.location = (0, 0, 2 * ST * s + q['hipz'])
    hip.rotation_euler = Euler((R(q['hiproll']), R(q['hippitch']), 0), 'XYZ')
    O(name + '_chest').rotation_euler = Euler((R(q['side']), R(q['lean']), R(q['twist'])), 'XYZ')
    hy, hp, hr = q['head']
    O(name + '_neck').rotation_euler = Euler((R(hr), R(hp), R(hy)), 'XYZ')
    for side, key, kt in ((1, 'armL', 'armLt'), (-1, 'armR', 'armRt')):
        fw, out = q[key]
        # out first (about x), then raise forward (about y), then twist about the arm
        O(f'{name}_arm{side}').rotation_euler = (Matrix.Rotation(R(-fw), 3, 'Y') @ Matrix.Rotation(R(out * side), 3, 'X') @ Matrix.Rotation(R(q[kt] * side), 3, 'Z')).to_euler()
    for side, key, ko in ((1, 'legL', 'legLo'), (-1, 'legR', 'legRo')):
        O(f'{name}_leg{side}').rotation_euler = (Matrix.Rotation(R(-q[key]), 3, 'Y') @ Matrix.Rotation(R(q[ko] * side), 3, 'X')).to_euler()

def show(name, vis):
    stack = [O(name)]
    while stack:
        o = stack.pop(); o.hide_render = not vis; stack.extend(o.children)
