"""Executed only with Blender's bundled Python in background mode."""

import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector


output, device = sys.argv[sys.argv.index("--") + 1:]
output = Path(output)
timeline = json.loads((output / "timeline.json").read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
print(f"Blender {bpy.app.version_string}, internal Python {sys.version}; background={bpy.app.background}", flush=True)
assert bpy.app.background

scene.render.engine = "CYCLES"
scene.cycles.samples = 8
scene.cycles.use_denoising = False
scene.cycles.device = "CPU"
if device == "CUDA":
    preferences = bpy.context.preferences.addons["cycles"].preferences
    preferences.compute_device_type = "CUDA"
    preferences.refresh_devices()
    for item in preferences.devices:
        item.use = item.type == "CUDA"
    enabled = [item.name for item in preferences.devices if item.use]
    if not enabled:
        raise RuntimeError("No CUDA render device found")
    print(f"CUDA devices: {enabled}", flush=True)
    scene.cycles.device = "GPU"

scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.render.fps = timeline["fps"]
scene.render.fps_base = 1
scene.frame_start = 1
scene.frame_end = timeline["frame_count"]
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = str(output / "frames") + "/"

bpy.ops.mesh.primitive_plane_add(size=200)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
cube = bpy.context.object
material = bpy.data.materials.new("Test orange")
material.diffuse_color = (0.8, 0.2, 0.04, 1)
cube.data.materials.append(material)

# Peaks align with audio cue onsets; Blender starts at frame 1 (time zero).
cube.keyframe_insert(data_path="location", frame=1)
for cue in timeline["cues"]:
    center = cue["frame"]
    for offset, height in ((-4, 0.5), (0, 1.5), (4, 0.5)):
        cube.location.z = height
        cube.keyframe_insert(data_path="location", frame=center + offset)
cube.keyframe_insert(data_path="location", frame=scene.frame_end)
for cue in timeline["cues"]:
    scene.frame_set(cue["frame"])
    assert abs(cube.location.z - 1.5) < 0.00001
scene.frame_set(1)

bpy.ops.object.camera_add(location=(5, -7, 4))
camera = bpy.context.object
camera.rotation_euler = (Vector((0, 0, 0.9)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.type = "ORTHO"
camera.data.ortho_scale = 5
scene.camera = camera
bpy.ops.object.light_add(type="AREA", location=(2, -3, 5))
light = bpy.context.object
light.rotation_euler = (Vector((0, 0, 0)) - light.location).to_track_quat("-Z", "Y").to_euler()
light.data.energy = 800
light.data.shape = "DISK"
light.data.size = 4
scene.world = bpy.data.worlds.new("Test world")
scene.world.color = (0.2, 0.2, 0.2)

bpy.ops.wm.save_as_mainfile(filepath=str(output / "test_scene.blend"))
bpy.ops.render.render(animation=True)