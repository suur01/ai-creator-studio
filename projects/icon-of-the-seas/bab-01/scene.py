"""Definisi adegan & 24 kamera Bab 1 menggunakan engine.blender_utils dan shared/icon_ship."""
import bpy, json, os, sys
from mathutils import Vector
from math import sin, pi
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.blender_utils import SceneBuilder, col, setup_scene, smooth
from shared.icon_ship import build_icon_ship_world

args = sys.argv[sys.argv.index('--') + 1:]
out_dir, scene_json_path = args[0], args[1]
res_mode = '1080p' if '--1080p' in args else '720p'
frame_args = [int(a) for a in args[2:] if a.isdigit()]

s, sky_bg = setup_scene(res_mode=res_mode, samples=4, fps=24)
sky_col, sky_str = sky_bg.inputs[0], sky_bg.inputs[1]

sb = SceneBuilder(s)
build_icon_ship_world(sb, seed=24)

bpy.ops.object.light_add(type='SUN', location=(25, -35, 45))
sun = bpy.context.object
sun.data.angle = 0.18
sun.rotation_euler = (0.65, -0.35, -0.55)

bpy.ops.object.light_add(type='AREA', location=(0, -30, 18))
fill = bpy.context.object
fill.data.shape = 'DISK'
fill.data.size = 24

bpy.ops.object.camera_add()
cam = bpy.context.object
s.camera = cam
cam.data.sensor_width = 36
cam.data.clip_end = 500.0

base = {o: o.location.copy() for k, l in sb.groups.items() for o in l}
scale = {o: o.scale.copy() for o in base}
meta = json.loads(Path(scene_json_path).read_text(encoding='utf-8'))
shots = meta['shots']
os.makedirs(out_dir, exist_ok=True)

CAMERAS = [
    ((34, -46, 20), (26, -34, 15), (0, 0, 2.5), (0, 0, 2.8), 35, 40),
    ((29, -15, 2.8), (24, -12, 3.2), (10, 0, 2.2), (12, 0, 2.6), 38, 42),
    ((18, -22, 4.5), (4, -20, 4.2), (8, 0, 3.2), (0, 0, 3.2), 40, 42),
    ((0, -42, 6.5), (0, -38, 6.5), (0, 0, 2.8), (0, 0, 2.8), 34, 36),
    ((24, -30, 16), (16, -32, 18), (0, 0, 3.2), (0, 0, 3.2), 36, 38),
    ((15, -24, 3.5), (14, -22, 8.5), (2, 0, 2.2), (2, 0, 4.5), 40, 42),
    ((24, -28, 14), (18, -24, 11), (0, 0, 3.5), (0, 0, 3.5), 34, 36),
    ((18, -24, 9), (12, -20, 12), (2, 0, 3.2), (0, 0, 3.8), 36, 38),
    ((10, -18, 6.5), (4, -16, 6.0), (4, 0, 3.5), (-2, 0, 3.5), 42, 44),
    ((22, -26, 8.0), (26, -30, 9.5), (0, 0, 3.2), (0, 0, 3.2), 36, 38),
    ((26, -24, 6.5), (20, -28, 7.5), (4, 0, 3.0), (0, 0, 3.0), 38, 36),
    ((32, -38, 12), (24, -30, 9.0), (0, 0, 3.0), (0, 0, 3.0), 36, 38),
    ((-2, -18, 12.5), (6, -15, 10.5), (-2, 0, 5.4), (2, 0, 5.4), 38, 42),
    ((-18, -16, 5.5), (-24, -12, 7.5), (-10, 0, 3.5), (-12, 0, 4.2), 40, 42),
    ((8, -16, 4.5), (18, -32, 10), (0, 0, 3.5), (0, 0, 3.2), 42, 36),
    ((18, -30, 22), (12, -26, 18), (0, 0, 4.0), (0, 0, 4.0), 36, 38),
    ((6, -11, 9.5), (-2, -10, 8.8), (1, 0, 5.6), (0, 0, 5.6), 44, 46),
    ((-12, -12, 11), (-6, -10, 9.5), (-6.8, 0, 6.5), (-6.5, 0, 6.4), 42, 46),
    ((16, -12, 8.5), (13, -10, 7.5), (11.2, 0, 5.6), (11.2, 0, 5.6), 44, 48),
    ((-14, 14, 6.5), (-6, 14, 5.5), (-6, 0, 3.0), (0, 0, 3.0), 42, 44),
    ((16, -22, 15.5), (-14, -22, 13.5), (6, 0, 4.2), (-6, 0, 4.2), 38, 40),
    ((-26, -32, 10), (-32, -38, 12), (0, 0, 3.2), (0, 0, 3.2), 36, 34),
    ((26, -26, 14.5), (-20, -28, 11.5), (2, 0, 3.4), (-2, 0, 3.4), 36, 38),
    ((22, -18, 6.5), (15, -14, 5.8), (8, 0, 4.2), (10, 0, 4.8), 38, 44),
]

def at(f):
    sh = next(q for q in shots if f < q['end_frame_exclusive'])
    idx = sh['id'] - 1
    t = (f - sh['start_frame']) / max(1, (sh['end_frame_exclusive'] - sh['start_frame'] - 1))
    u = smooth(t)
    a, b, c, d, l, m = CAMERAS[idx]
    cam.location = Vector(a).lerp(Vector(b), u)
    target = Vector(c).lerp(Vector(d), u)
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = l + (m - l) * u

    is_sunset, is_yard, is_tech = idx >= 21, 6 <= idx <= 9, idx in (4, 5, 14, 15)
    sky_col.default_value = col('f4a261' if is_sunset else '94b8d7' if is_yard else '1d3557' if is_tech else '6ec1f5')
    sky_str.default_value = 0.95 if is_sunset else 1.15
    sun.data.energy = 3.2 if is_sunset else 3.8 if is_yard else 4.2
    sun.data.color = (1.0, 0.68, 0.38) if is_sunset else (0.95, 0.97, 1.0)
    fill.data.energy = 550 if is_sunset else 700

    bob_z = 0.04 * sin(f * 0.12) if not is_yard else 0.0
    for name, objs in sb.groups.items():
        vis = True
        if name == 'yard':
            vis = is_yard
        elif name == 'wake':
            vis = not is_yard and idx not in (4, 5, 14)
        elif name == 'dim_len':
            vis = idx in (3, 4)
        elif name == 'dim_wid':
            vis = idx == 4
        elif name == 'people_scale':
            vis = idx == 14
        if idx == 7 and name.startswith('deck_'):
            vis = (t * 18.0) >= int(name.split('_')[1])
        deck_lift = 0.0
        if idx == 5 and name.startswith('deck_'):
            active_d = t * 18.0
            d_num = int(name.split('_')[1])
            if d_num <= active_d:
                deck_lift = 0.06 * sin(min(1.0, active_d - d_num) * pi)
        for o in objs:
            pos = base[o].copy()
            if name not in ('ocean', 'yard', 'dim_len', 'dim_wid'):
                pos.z += bob_z + deck_lift
            if name == 'wake':
                pos.x -= (f * 0.15) % 1.6
            if o.hide_render == vis:
                o.hide_render = not vis
            if vis and (o.location - pos).length > 1e-5:
                o.location = pos
    s.render.filepath = os.path.abspath(f'{out_dir}/{f+1:04d}.png')
    bpy.ops.render.render(write_still=True)

for f in (frame_args if frame_args else range(meta['frames'])):
    at(f)
