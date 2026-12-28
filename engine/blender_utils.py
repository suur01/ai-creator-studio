"""Reusable Blender 4.5 scene building utilities for AI Creator Studio."""
import os
from mathutils import Vector


def setup_scene(res_mode='720p', samples=4, fps=24):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'BLENDER_EEVEE_NEXT'
    s.eevee.taa_render_samples = samples
    s.render.resolution_x = 1920 if res_mode == '1080p' else 1280
    s.render.resolution_y = 1080 if res_mode == '1080p' else 720
    s.render.resolution_percentage = 100
    s.render.fps = fps
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGB'
    s.render.image_settings.compression = 10
    s.view_settings.view_transform = 'Standard'
    world = s.world = bpy.data.worlds.new('Sky')
    world.use_nodes = True
    return s, world.node_tree.nodes.get('Background')


def col(h: str):
    return tuple((int(h[i:i+2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)) + (1.0,)


def smooth(t: float) -> float:
    t = min(1.0, max(t, 0.0))
    return t * t * (3.0 - 2.0 * t)


class SceneBuilder:
    def __init__(self, scene):
        self.scene = scene
        self.mat = {}
        self.meshes = {}
        self.groups = {}
        self.group = 'default'

    def material(self, h, rough=0.55, metal=0.0, emit=0.0, alpha=1.0):
        import bpy
        key = (h, rough, metal, emit, alpha)
        if key not in self.mat:
            m = self.mat[key] = bpy.data.materials.new(f'{h}_{len(self.mat)}')
            m.use_nodes = True
            p = m.node_tree.nodes.get('Principled BSDF')
            p.inputs['Base Color'].default_value = col(h)
            p.inputs['Roughness'].default_value = rough
            p.inputs['Metallic'].default_value = metal
            if emit > 0:
                p.inputs['Emission Color'].default_value = col(h)
                p.inputs['Emission Strength'].default_value = emit
            if alpha < 1.0:
                p.inputs['Alpha'].default_value = alpha
        return self.mat[key]

    def obj(self, me, p, name=None):
        import bpy
        o = bpy.data.objects.new(name or self.group, me)
        self.scene.collection.objects.link(o)
        o.location = p
        self.groups.setdefault(self.group, []).append(o)
        return o

    def box(self, x, y, z, w, d, h, c, b=0.03, rough=0.55, metal=0.0, emit=0.0, alpha=1.0):
        import bpy
        key = ('box', round(w, 3), round(d, 3), round(h, 3), c, b, rough, metal, emit, alpha)
        if key not in self.meshes:
            bpy.ops.mesh.primitive_cube_add()
            o = bpy.context.object
            o.dimensions = (w, d, h)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            if b > 0:
                mod = o.modifiers.new('Bevel', 'BEVEL')
                mod.width = min(b, w / 3, d / 3, h / 3)
                mod.segments = 2
                bpy.ops.object.modifier_apply(modifier=mod.name)
            me = self.meshes[key] = o.data
            me.materials.append(self.material(c, rough, metal, emit, alpha))
            bpy.data.objects.remove(o, do_unlink=True)
        return self.obj(self.meshes[key], (x, y, z))

    def ball(self, x, y, z, w, d, h, c, rough=0.45, metal=0.0, emit=0.0, alpha=1.0):
        import bpy
        key = ('ball', c, rough, metal, emit, alpha)
        if key not in self.meshes:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12)
            o = bpy.context.object
            me = self.meshes[key] = o.data
            me.materials.append(self.material(c, rough, metal, emit, alpha))
            me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
            bpy.data.objects.remove(o, do_unlink=True)
        o = self.obj(self.meshes[key], (x, y, z))
        o.scale = (w, d, h)
        return o

    def rod(self, p, q, r, c, emit=0.0):
        v = Vector(q) - Vector(p)
        o = self.box(*((Vector(p) + Vector(q)) * 0.5), r, r, max(0.01, v.length), c, b=r * 0.25, emit=emit)
        o.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
        return o
