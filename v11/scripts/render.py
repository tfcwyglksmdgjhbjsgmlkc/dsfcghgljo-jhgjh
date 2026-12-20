# usage: python3.11 render.py -- BLEND TIMELINE OUTDIR FPS W H SPP START END [STEP]
#        python3.11 render.py -- BLEND TIMELINE OUTDIR times W H SPP t1,t2,...   (stills at given seconds)
import bpy, sys, os, json, math
from bpy_extras.object_utils import world_to_camera_view
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
a = sys.argv[sys.argv.index('--') + 1:]
blend, tlp, out = a[0], a[1], a[2]
bpy.ops.wm.open_mainfile(filepath=blend)
import shots
shots.load(tlp, blend)
sc = bpy.context.scene
W, H, spp = int(a[4]), int(a[5]), int(a[6])
sc.render.resolution_x, sc.render.resolution_y = W, H; sc.render.resolution_percentage = 100
sc.cycles.samples = spp
sc.render.use_persistent_data = False   # persistent data left stale lighting on some frames (dark walls)
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'
os.makedirs(out, exist_ok=True)
if a[3] == 'times':
    jobs = [(f't{float(x):06.2f}', float(x)) for x in a[7].split(',')]
else:
    fps = float(a[3]); s, e = int(a[7]), int(a[8]); step = int(a[9]) if len(a) > 9 else 1
    e = min(e, int(math.ceil(json.load(open(tlp))['total'] * fps)))
    jobs = [(f'{f:05d}', f / fps) for f in range(s, e, step)]
cam = sc.objects['Cam']
MAXF = int(os.environ.get('MAXF', '0'))  # render at most this many frames, then exit (fresh process keeps RAM low)
made = 0
for tag, t in jobs:
    fp = f'{out}/{tag}.png'
    if os.path.exists(fp) and os.path.exists(f'{out}/{tag}.json'): continue
    if MAXF and made >= MAXF: print('batch limit reached', flush=True); sys.exit(0)
    made += 1
    info = shots.apply(t)
    bpy.context.view_layer.update()
    meta = {'t': t, 'shot': info.get('shot'), 'black': bool(info.get('black'))}
    if info.get('cta'): meta['cta'] = True
    if 'ring' in info:
        v = world_to_camera_view(sc, cam, info['ring']); meta['ring'] = [v.x, 1 - v.y, v.z]
    meta['roll'] = 0
    if info.get('black'):
        img = bpy.data.images.new('blk', W, H); img.pixels.foreach_set([0.0, 0.0, 0.0, 1.0] * (W * H))
        img.filepath_raw = fp + '.tmp.png'; img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
    else:
        sc.render.filepath = fp + '.tmp.png'
        bpy.ops.render.render(write_still=True)
    os.replace(fp + '.tmp.png', fp)
    json.dump(meta, open(f'{out}/{tag}.json.tmp', 'w')); os.replace(f'{out}/{tag}.json.tmp', f'{out}/{tag}.json')
    print('done', tag, info.get('shot'), flush=True)
