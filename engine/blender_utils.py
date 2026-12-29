"""Reusable Blender 4.5 scene building utilities with cinematic PBR, AgX, Bloom, Planar Reflections, Volumetrics, and Geometry Nodes instancing."""
import os
from mathutils import Vector


def setup_scene(res_mode='720p', samples=None, fps=24, quality='cinematic'):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'BLENDER_EEVEE_NEXT'
    s.eevee.taa_render_samples = samples if samples is not None else (6 if quality == 'cinematic' else 4)
    s.render.resolution_x = 1920 if res_mode == '1080p' else 1280
    s.render.resolution_y = 1080 if res_mode == '1080p' else 720
    s.render.resolution_percentage = 100
    s.render.fps = fps
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGB'
    s.render.image_settings.compression = 10

    # Ambient Occlusion, Shadows & Screen-Space Raytracing (terkendali untuk VRAM 6 GB)
    s.eevee.use_gtao = True
    s.eevee.gtao_distance = 1.2
    s.eevee.gtao_quality = 0.5 if quality == 'cinematic' else 0.25
    s.eevee.use_shadows = True
    s.eevee.shadow_resolution_scale = 1.0 if quality == 'cinematic' else 0.75
    s.eevee.use_raytracing = (quality == 'cinematic')
    s.eevee.use_volumetric_shadows = False

    if quality == 'cinematic':
        try:
            s.view_settings.view_transform = 'AgX'
            s.view_settings.look = 'AgX - Medium High Contrast'
        except Exception:
            s.view_settings.view_transform = 'Standard'
        s.view_settings.exposure = 0.15
        _setup_compositor_bloom_and_grade(s)
    else:
        s.view_settings.view_transform = 'Standard'

    world = s.world = bpy.data.worlds.new('Sky')
    world.use_nodes = True
    return s, world.node_tree.nodes.get('Background')


def _setup_compositor_bloom_and_grade(scene):
    """Enable Compositor Glare (FOG_GLOW bloom) and subtle cinematic color balance."""
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()

    rl = tree.nodes.new('CompositorNodeRLayers')
    glare = tree.nodes.new('CompositorNodeGlare')
    glare.glare_type = 'FOG_GLOW'
    glare.quality = 'HIGH'
    glare.threshold = 0.90
    glare.size = 7
    glare.mix = -0.35

    cb = tree.nodes.new('CompositorNodeColorBalance')
    cb.correction_method = 'LIFT_GAMMA_GAIN'
    cb.lift = (0.985, 0.992, 1.01)
    cb.gamma = (1.0, 1.0, 1.0)
    cb.gain = (1.02, 1.01, 0.99)

    comp = tree.nodes.new('CompositorNodeComposite')
    tree.links.new(rl.outputs['Image'], glare.inputs['Image'])
    tree.links.new(glare.outputs['Image'], cb.inputs['Image'])
    tree.links.new(cb.outputs['Image'], comp.inputs['Image'])


def setup_physical_sky(world, sun_elevation_deg=35.0, sun_rotation_deg=45.0):
    """Replace flat background color with a physically based Nishita sky texture."""
    import math
    nt = world.node_tree
    bg = nt.nodes.get('Background')
    sky = nt.nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'NISHITA'
    sky.sun_disc = True
    sky.sun_size = math.radians(0.8)
    sky.sun_intensity = 0.6
    sky.sun_elevation = math.radians(sun_elevation_deg)
    sky.sun_rotation = math.radians(sun_rotation_deg)
    sky.altitude = 100.0
    sky.air_density = 1.2
    sky.dust_density = 1.0
    sky.ozone_density = 1.2
    nt.links.new(sky.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 0.35
    return sky, bg


def enable_volumetric_atmosphere(scene, density=0.0012, anisotropy=0.45, color=(0.82, 0.90, 1.0), size=(220, 220, 45)):
    """Add a bounded local volume scatter domain so Sun and Sky lights are not blocked at infinity."""
    import bpy
    bpy.ops.mesh.primitive_cube_add(location=(0.0, 0.0, size[2] * 0.4))
    dom = bpy.context.object
    dom.name = 'VolumetricAtmosphereDomain'
    dom.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    m = bpy.data.materials.new('VolumetricAtmosphereMat')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vol = nt.nodes.new('ShaderNodeVolumeScatter')
    vol.inputs['Color'].default_value = (*color, 1.0)
    vol.inputs['Density'].default_value = density
    vol.inputs['Anisotropy'].default_value = anisotropy
    nt.links.new(vol.outputs['Volume'], out.inputs['Volume'])
    dom.data.materials.append(m)
    return dom


def add_planar_reflection(z=0.02, size=140.0):
    """Add an EEVEE planar reflection light probe for water/glossy surfaces."""
    import bpy
    bpy.ops.object.lightprobe_add(type='PLANE', location=(0.0, 0.0, z))
    probe = bpy.context.object
    probe.name = 'PlanarReflectionProbe'
    probe.scale = (size, size, 1.0)
    return probe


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

    def material(self, h, rough=0.55, metal=0.0, emit=0.0, alpha=1.0, tex_kind='none'):
        import bpy
        key = (h, rough, metal, emit, alpha, tex_kind)
        if key not in self.mat:
            m = self.mat[key] = bpy.data.materials.new(f'{h}_{tex_kind}_{len(self.mat)}')
            m.use_nodes = True
            nt = m.node_tree
            p = nt.nodes.get('Principled BSDF')
            p.inputs['Base Color'].default_value = col(h)
            p.inputs['Roughness'].default_value = rough
            p.inputs['Metallic'].default_value = metal
            if emit > 0:
                p.inputs['Emission Color'].default_value = col(h)
                p.inputs['Emission Strength'].default_value = emit
            if alpha < 1.0:
                p.inputs['Alpha'].default_value = alpha

            if tex_kind == 'ocean':
                tex_coord = nt.nodes.new('ShaderNodeTexCoord')
                noise = nt.nodes.new('ShaderNodeTexNoise')
                noise.inputs['Scale'].default_value = 1.4
                noise.inputs['Detail'].default_value = 8.0
                noise.inputs['Roughness'].default_value = 0.55

                wave = nt.nodes.new('ShaderNodeTexWave')
                wave.wave_type = 'BANDS'
                wave.bands_direction = 'Y'
                wave.inputs['Scale'].default_value = 0.6
                wave.inputs['Distortion'].default_value = 5.5
                wave.inputs['Detail'].default_value = 5.0

                mix_h = nt.nodes.new('ShaderNodeMix')
                mix_h.data_type = 'FLOAT'
                mix_h.inputs['Factor'].default_value = 0.35
                nt.links.new(tex_coord.outputs['Object'], noise.inputs['Vector'])
                nt.links.new(tex_coord.outputs['Object'], wave.inputs['Vector'])
                nt.links.new(noise.outputs['Fac'], mix_h.inputs[2])
                nt.links.new(wave.outputs['Fac'], mix_h.inputs[3])

                bump = nt.nodes.new('ShaderNodeBump')
                bump.inputs['Strength'].default_value = 0.10
                bump.inputs['Distance'].default_value = 0.06
                nt.links.new(mix_h.outputs[0], bump.inputs['Height'])
                nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])

                mr = nt.nodes.new('ShaderNodeMapRange')
                mr.inputs['To Min'].default_value = 0.03
                mr.inputs['To Max'].default_value = 0.12
                nt.links.new(noise.outputs['Fac'], mr.inputs['Value'])
                nt.links.new(mr.outputs['Result'], p.inputs['Roughness'])

            elif tex_kind in ('hull', 'concrete'):
                tex_coord = nt.nodes.new('ShaderNodeTexCoord')
                noise = nt.nodes.new('ShaderNodeTexNoise')
                noise.inputs['Scale'].default_value = 2.5 if tex_kind == 'hull' else 5.0
                noise.inputs['Detail'].default_value = 5.0
                bump = nt.nodes.new('ShaderNodeBump')
                bump.inputs['Strength'].default_value = 0.05 if tex_kind == 'hull' else 0.12
                bump.inputs['Distance'].default_value = 0.03
                nt.links.new(tex_coord.outputs['Object'], noise.inputs['Vector'])
                nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
                nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])

        return self.mat[key]

    def obj(self, me, p, name=None):
        import bpy
        o = bpy.data.objects.new(name or self.group, me)
        self.scene.collection.objects.link(o)
        o.location = p
        self.groups.setdefault(self.group, []).append(o)
        return o

    def box(self, x, y, z, w, d, h, c, b=0.03, rough=0.55, metal=0.0, emit=0.0, alpha=1.0, tex_kind='none'):
        import bpy
        key = ('box', round(w, 3), round(d, 3), round(h, 3), c, b, rough, metal, emit, alpha, tex_kind)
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
            me.materials.append(self.material(c, rough, metal, emit, alpha, tex_kind))
            bpy.data.objects.remove(o, do_unlink=True)
        return self.obj(self.meshes[key], (x, y, z))

    def ball(self, x, y, z, w, d, h, c, rough=0.45, metal=0.0, emit=0.0, alpha=1.0, tex_kind='none'):
        import bpy
        key = ('ball', c, rough, metal, emit, alpha, tex_kind)
        if key not in self.meshes:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12)
            o = bpy.context.object
            me = self.meshes[key] = o.data
            me.materials.append(self.material(c, rough, metal, emit, alpha, tex_kind))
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

    def instance_points(self, name, points, instance_mesh, scale_vec=(1.0, 1.0, 1.0)):
        """Procedural instancing via Geometry Nodes on a point-cloud mesh."""
        import bpy
        pts_mesh = bpy.data.meshes.new(f'{name}_pts')
        pts_mesh.from_pydata(points, [], [])
        container = self.obj(pts_mesh, (0.0, 0.0, 0.0), name=name)

        proto = bpy.data.objects.new(f'{name}_proto', instance_mesh)
        proto.hide_render = True
        proto.hide_viewport = True
        self.scene.collection.objects.link(proto)

        mod = container.modifiers.new('GeoInstances', 'NODES')
        ng = bpy.data.node_groups.new(f'{name}_gn', 'GeometryNodeTree')
        ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
        ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        mod.node_group = ng

        n_in = ng.nodes.new('NodeGroupInput')
        n_out = ng.nodes.new('NodeGroupOutput')
        m2p = ng.nodes.new('GeometryNodeMeshToPoints')
        m2p.mode = 'VERTICES'
        obj_info = ng.nodes.new('GeometryNodeObjectInfo')
        obj_info.inputs['Object'].default_value = proto
        inst = ng.nodes.new('GeometryNodeInstanceOnPoints')
        inst.inputs['Scale'].default_value = scale_vec

        ng.links.new(n_in.outputs['Geometry'], m2p.inputs['Mesh'])
        ng.links.new(m2p.outputs['Points'], inst.inputs['Points'])
        ng.links.new(obj_info.outputs['Geometry'], inst.inputs['Instance'])
        ng.links.new(inst.outputs['Instances'], n_out.inputs['Geometry'])
        return container

    def loft_hull(self, name, sections, c, rough=0.35, metal=0.05, tex_kind='hull'):
        """Create a smooth lofted 3D hull mesh from cross-section rings using bmesh."""
        import bpy, bmesh
        bm = bmesh.new()
        rings = []
        for pts in sections:
            rings.append([bm.verts.new(p) for p in pts])
        n_ring = len(rings[0])
        for r_i in range(len(rings) - 1):
            r0, r1 = rings[r_i], rings[r_i + 1]
            for j in range(n_ring):
                jn = (j + 1) % n_ring
                bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.materials.append(self.material(c, rough=rough, metal=metal, tex_kind=tex_kind))
        return self.obj(me, (0.0, 0.0, 0.0), name=name)

    def loft_deck_plate(self, name, x_aft, x_fwd, half_w, z_bot, height, c, stern_curve=2.4, bow_curve=3.6, rough=0.35, metal=0.04, alpha=1.0, tex_kind='hull'):
        """Create a smooth rounded-stern, tapered-bow ship deck plate using bmesh."""
        import bpy, bmesh, math
        bm = bmesh.new()
        n_arc = 10
        pts_2d = []
        # Rounded stern arc (-X)
        for i in range(n_arc + 1):
            ang = math.pi * 0.5 + math.pi * (i / n_arc)
            pts_2d.append((x_aft + stern_curve * (1.0 + math.cos(ang)), half_w * math.sin(ang)))
        # Straight waist to forward shoulder
        pts_2d.append((x_fwd - bow_curve, -half_w))
        # Smooth tapered bow arc (+X)
        for i in range(1, n_arc + 1):
            ang = -math.pi * 0.5 + math.pi * (i / n_arc)
            pts_2d.append((x_fwd - bow_curve * (1.0 - math.cos(ang)), half_w * math.sin(ang)))
        pts_2d.append((x_fwd - bow_curve, half_w))

        bot_v = [bm.verts.new((px, py, z_bot)) for px, py in pts_2d]
        top_v = [bm.verts.new((px, py, z_bot + height)) for px, py in pts_2d]
        n = len(pts_2d)
        for i in range(n):
            inext = (i + 1) % n
            bm.faces.new((bot_v[i], bot_v[inext], top_v[inext], top_v[i]))
        bm.faces.new(bot_v[::-1])
        bm.faces.new(top_v)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.materials.append(self.material(c, rough=rough, metal=metal, alpha=alpha, tex_kind=tex_kind))
        return self.obj(me, (0.0, 0.0, 0.0), name=name)

    def curved_funnel(self, name, cx, cy, z_bot, lx, wy, height, rake_x=-0.9, c='164273'):
        """Create an aerodynamic raked ship funnel with dark exhaust cap."""
        import math
        secs = []
        for s_i, (dz, rx, sx, sy) in enumerate([(0.0, 0.0, 1.0, 1.0), (height * 0.65, rake_x * 0.6, 0.88, 0.86), (height, rake_x, 0.72, 0.72)]):
            ring = []
            for k in range(12):
                ang = 2.0 * math.pi * k / 12
                ring.append((cx + rx + (lx * 0.5 * sx) * math.cos(ang), cy + (wy * 0.5 * sy) * math.sin(ang), z_bot + dz))
            secs.append(ring)
        return self.loft_hull(name, secs, c, rough=0.30, metal=0.15)

    def curved_tube(self, name, points, radius, c, rough=0.25, metal=0.1):
        """Create a smooth 3D Bezier/Poly bevelled tube (for waterslides, pipes, cables)."""
        import bpy
        cu = bpy.data.curves.new(name, type='CURVE')
        cu.dimensions = '3D'
        cu.bevel_depth = radius
        cu.bevel_resolution = 4
        sp = cu.splines.new('NURBS')
        sp.points.add(len(points) - 1)
        for i, pt in enumerate(points):
            sp.points[i].co = (pt[0], pt[1], pt[2], 1.0)
        sp.use_endpoint_u = True
        cu.materials.append(self.material(c, rough=rough, metal=metal))
        return self.obj(cu, (0.0, 0.0, 0.0), name=name)
