import bpy, math, random, json, sys, os
from mathutils import Vector, Euler
from math import sin, cos, pi

random.seed(32)
R = random.uniform
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = 'BLENDER_EEVEE_NEXT'
s.eevee.taa_render_samples = 5
s.render.resolution_x = 1280
s.render.resolution_y = 720
s.render.resolution_percentage = 100
s.render.fps = 24
s.render.image_settings.file_format = 'PNG'
s.render.image_settings.color_mode = 'RGB'
s.render.image_settings.compression = 10
s.view_settings.view_transform = 'Standard'

world = s.world = bpy.data.worlds.new('Sky')
world.use_nodes = True
sky = world.node_tree.nodes.get('Background').inputs[0]

def col(h):
    return tuple((int(h[i:i+2], 16) / 255) ** 2.2 for i in (0, 2, 4)) + (1,)

mat = {}
meshes = {}
groups = {}
g = 'land'

def material(h):
    if h not in mat:
        m = mat[h] = bpy.data.materials.new(h)
        m.use_nodes = True
        p = m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value = col(h)
        p.inputs['Roughness'].default_value = 0.62
        if h in ['ffdc83', 'fff4cd', 'ffd99c']:
            p.inputs['Emission Color'].default_value = col(h)
            p.inputs['Emission Strength'].default_value = 0.72
        if h in ['263747', '94a7ac', '275574', '437b95']:
            p.inputs['Metallic'].default_value = 0.38
            p.inputs['Roughness'].default_value = 0.29
    return mat[h]

def obj(me, p, name):
    o = bpy.data.objects.new(name, me)
    s.collection.objects.link(o)
    o.location = p
    groups.setdefault(g, []).append(o)
    return o

def box(x, y, z, w, d, h, c, b=0.025, a=0):
    key = (w, d, h, c, b)
    if key not in meshes:
        bpy.ops.mesh.primitive_cube_add()
        o = bpy.context.object
        o.dimensions = (w, d, h)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if b:
            mod = o.modifiers.new('Chamfer', 'BEVEL')
            mod.width = min(b, w / 3, d / 3, h / 3)
            mod.segments = 2
            mod.harden_normals = True
            bpy.ops.object.modifier_apply(modifier=mod.name)
        me = meshes[key] = o.data
        me.materials.append(material(c))
        bpy.data.objects.remove(o, do_unlink=True)
    o = obj(meshes[key], (x, y, z), g)
    o.rotation_euler.y = a
    return o

def ball(x, y, z, w, d, h, c):
    if c not in meshes:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10)
        o = bpy.context.object
        me = meshes[c] = o.data
        me.materials.append(material(c))
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        bpy.data.objects.remove(o, do_unlink=True)
    o = obj(meshes[c], (x, y, z), g)
    o.scale = (w, d, h)
    return o

def rod(p, q, r, c):
    v = Vector(q) - Vector(p)
    o = box(*((Vector(p) + Vector(q)) * 0.5), r, r, v.length, c, r * 0.35)
    o.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
    return o

ink = '263747'
steel = '94a7ac'
cream = 'f7e6c8'
wood = 'c47a40'
gold = 'ffdc83'
navy = '183449'
white = 'fff4cd'

# Lingkungan lahan, pepohonan, awan, pagar
box(0, 0, -0.27, 150, 150, 0.48, '87b74e')
box(0, 0, -0.06, 18, 11, 0.12, 'd9b385')
for i in range(44):
    x, y = R(-9, 9), R(-5.4, -3.5)
    r = R(0.04, 0.18)
    ball(x, y, 0.02, r, r * 0.7, r * 0.44, 'b99b7b')
for i in range(38):
    x, y = R(-15, 15), R(8, 19)
    z = R(3, 7)
    ball(x, y, z, 1.8, 1.8, 2.6, '6c9d4a')
for x, y in [(-9, 3), (-7, 6), (-3, 7), (2, 7), (6, 6), (9, 3), (12, 1), (-12, 1), (-12, -5), (13, -6)]:
    z = R(3.5, 5.7)
    rod((x, y, 0), (x, y, z), 0.46, '825435')
    for i in range(9):
        a = i * 2.4
        u = x + cos(a) * 1.15
        v = y + sin(a) * 1.15
        w = z + R(-0.2, 1.7)
        rod((x, y, z * 0.6), (u, v, w), 0.19, '825435')
        ball(u, v, w, 1.28, 1.28, 1.37, random.choice(['4a913d', '8bc345', '5aab38', '79b634']))
for i in range(14):
    x, y, z = R(-35, 35), R(20, 39), R(10, 16)
    for j in range(4):
        ball(x + j * 1.3, y, z, 2.2, 1.4, R(0.7, 1.9), 'f4f9ff')
for i in range(15):
    box(i * 2 - 14, 4.8, 0.66, 1.98, 0.2, 1.35, 'c6c3b9')
    box(i * 2 - 14, 4.8, 1.4, 0.22, 0.28, 0.18, 'e1d8ca')
for i in range(10):
    box(8.7, i * 2 - 7, 0.65, 0.2, 1.98, 1.3, 'c6c3b9')

# Dua kontainer (0=biru bawah, 1=merah atas)
for k, c, trim in [(0, '2266ae', '16467b'), (1, 'e34f38', 'ad352d')]:
    g = 'shell' + str(k)
    z = 0.15 + k * 2.8
    box(0, 0, z + 0.08, 7, 3.3, 0.16, trim)
    box(0, 0, z + 2.72, 7, 3.3, 0.16, trim)
    for x in [-3.42, 3.42]:
        for y in [-1.56, 1.56]:
            box(x, y, z + 1.4, 0.16, 0.18, 2.8, trim)
            for h in [0.1, 2.7]:
                box(x, y, z + h, 0.21, 0.21, 0.2, c)
                box(x, y - 0.11, z + h, 0.1, 0.02, 0.08, ink)
    box(0, 1.59, z + 1.4, 6.8, 0.1, 2.48, c)
    box(-3.45, 0, z + 1.4, 0.1, 3.13, 2.5, c)
    for i in range(15):
        box(-3.52, -1.4 + i * 0.2, z + 1.4, 0.09, 0.095, 2.46, c)
    g = 'front' + str(k)
    box(0, -1.59, z + 1.4, 6.8, 0.1, 2.5, c)
    for i in range(33):
        box(-3.2 + i * 0.2, -1.66, z + 1.4, 0.105, 0.09, 2.48, c)
    g = 'cargo' + str(k)
    for j in [-1, 1]:
        box(3.46, j * 0.77, z + 1.4, 0.11, 1.51, 2.46, c)
        for h in [0.25, 1.34, 2.55]:
            box(3.54, j * 0.77, z + h, 0.07, 1.49, 0.09, trim)
        for y in [j * 0.32, j * 1.19]:
            box(3.59, y, z + 1.4, 0.055, 0.06, 2.42, steel)
            for h in [0.35, 1.14, 2.46]:
                box(3.59, y, z + h, 0.09, 0.16, 0.09, ink)
            box(3.63, y - j * 0.14, z + 1.12, 0.04, 0.31, 0.06, steel)
        for h in [0.38, 2.43]:
            box(3.55, j * 1.47, z + h, 0.11, 0.19, 0.13, steel)
    g = 'side' + str(k)
    box(3.45, 0, z + 1.4, 0.1, 3.15, 2.48, c)
    for i in range(15):
        box(3.52, -1.4 + i * 0.2, z + 1.4, 0.09, 0.1, 2.48, c)
    g = 'glass' + str(k)
    for x, w, h, bot in ([(-1.38, 2.96, 2.21, 0.17), (1.96, 1.6, 1.38, 0.82)] if not k else [(-1.55, 2.36, 1.48, 0.73), (1.55, 2.42, 2.21, 0.17)]):
        zz = z + h / 2 + bot
        box(x, -1.72, zz, w + 0.18, 0.12, h + 0.18, cream)
        box(x, -1.8, zz, w + 0.08, 0.11, h + 0.08, ink)
        for j in [-1, 1]:
            xx = x + j * w * 0.25
            box(xx, -1.865, zz, w * 0.48, 0.035, h - 0.06, '275574' if k else '437b95')
            box(xx, -1.89, zz - h * 0.18, w * 0.44, 0.03, h * 0.53, 'ffd99c')
            box(xx, -1.91, zz - h * 0.14, w * 0.42, 0.02, h * 0.44, 'bf8559')
            for l in [-1, 1]:
                box(xx + l * w * 0.195, -1.94, zz, 0.055, 0.04, h - 0.08, 'e7bd84')
            box(xx, -1.91, zz + h * 0.25, w * 0.43, 0.02, 0.025, '7ca6bd')
        box(x, -1.94, zz, 0.075, 0.08, h, ink)
        box(x, -1.995, zz - 0.23, 0.035, 0.05, 0.23, steel)
    box(3.58, -0.14, z + 1.55, 0.13, 1.92, 1.51, cream)
    box(3.66, -0.14, z + 1.55, 0.12, 1.8, 1.4, ink)
    box(3.74, -0.14, z + 1.55, 0.06, 1.65, 1.23, '437b95')
    box(3.79, -0.14, z + 1.55, 0.06, 0.07, 1.31, ink)

# Fondasi, atap, balkon, pagar balkon kanan (khusus adegan akhir tanpa tangga luar)
g = 'slab'
box(0, 0, 0.055, 8, 4.3, 0.11, 'cdb799')
box(-1.4, -2.2, 0.08, 3.2, 0.7, 0.16, 'ead5bb')
for i in range(12):
    box(i * 0.8 - 4.4, -3, 0.017, 0.79, 0.89, 0.045, 'e2d2be')

g = 'roof'
box(0, 0, 5.86, 7.95, 4.5, 0.23, ink)
box(0, 0, 5.73, 7.8, 4.4, 0.09, wood)
for x in [-3, -1, 1, 3]:
    box(x, -2.04, 5.66, 0.21, 0.18, 0.04, white)

g = 'balcony'
box(1.65, -2.18, 2.89, 3.65, 1.13, 0.2, ink)
for x in [-0.1, 0.77, 1.65, 2.55, 3.43]:
    box(x, -2.72, 3.53, 0.055, 0.055, 1.12, ink)
for z in [3.23, 3.51, 3.8, 4.07]:
    box(1.65, -2.72, z, 3.6, 0.055, 0.055, ink)
    box(-0.1, -2.17, z, 0.055, 1.1, 0.055, ink)
box(-0.1, -1.65, 3.54, 0.06, 0.06, 1.11, ink)

# Pagar penutup sisi kanan balkon saat tangga luar sudah ditiadakan di adegan akhir
g = 'balcony_close'
for z in [3.23, 3.51, 3.8, 4.07]:
    box(3.43, -2.17, z, 0.055, 1.1, 0.055, ink)
box(3.43, -1.65, 3.54, 0.06, 0.06, 1.11, ink)

# Tangga luar (k=0) dan tangga dalam (k=1)
for k in range(2):
    g = 'outside' if not k else 'inside'
    x0 = 3.45 if not k else -1.4
    y = -2.19 if not k else 0.81
    step = 0.238 if not k else 0.225
    rise = 2.8 / 15 if not k else 2.745 / 15
    z0 = 0.15 if not k else 0.3
    w = 1.05 if not k else 1.18
    C = ink if not k else wood
    for j in range(15):
        x = x0 + (j + 0.5) * step
        z = z0 + rise * (15 - j)
        box(x, y, z - 0.065, step + 0.025, w, 0.13, C)
        box(x, y - w * 0.48, z + 0.006, step, 0.04, 0.018, steel if not k else 'edb575')
    for side in [-1, 1]:
        if k and side > 0:
            continue
        yy = y + side * w * 0.48
        for h in [-0.16, 0.95] + ([0.45] if not k else []):
            rod((x0, yy, z0 + 2.8 + h), (x0 + 15 * step, yy, z0 + h), 0.09 if h != 0.45 else 0.042, C)
        for j in range(0, 16, 3):
            box(x0 + j * step, yy, z0 + 2.8 - j * rise + 0.46, 0.05, 0.05, 1, ink)

g = 'garden'
for x, y in [(-3.2, -2.05), (0.32, -1.95), (3.9, -0.6), (-4, 0), (3.1, -2.2)]:
    box(x, y, 0.35, 0.5, 0.5, 0.54, cream, 0.1)
    for i in range(13):
        a = i * 2.4
        r = R(0.19, 0.46)
        o = ball(x + r * cos(a), y + r * sin(a), R(0.75, 1.02), 0.13, 0.103, 0.43, random.choice(['4c9229', '81b83b', '307744']))
        o.rotation_euler.y = 0.7
        o.rotation_euler.z = a

# Interior yang ditingkatkan: ruang keluarga, dapur fungsional, kamar tidur atas
g = 'room'
# Lantai bawah, dinding bawah, dinding atas (rapat tanpa celah langit), lantai atas kiri & kanan, plafon
box(0, 0, 0.22, 7, 3.24, 0.16, 'e8b17a')
box(0, 1.49, 1.55, 7, 0.13, 2.66, cream)
box(-3.39, 0, 1.55, 0.14, 3, 2.66, cream)
box(3.39, 0, 1.55, 0.14, 3, 2.66, cream)
box(0, 1.46, 4.17, 7, 0.14, 2.76, 'edceaa')
box(-3.4, 0, 4.17, 0.13, 3, 2.76, cream)
box(3.4, 0, 4.17, 0.13, 3, 2.76, cream)
box(-2.45, 0.93, 2.89, 2.1, 1.18, 0.23, cream)
box(2.8, 0.93, 2.89, 1.4, 1.18, 0.23, cream)
box(-2.45, 0.93, 3.02, 2.1, 1.18, 0.07, wood)
box(2.8, 0.93, 3.02, 1.4, 1.18, 0.07, wood)
box(0, 0, 5.6, 7, 3.22, 0.16, cream)
# Lampu plafon hangat lantai atas & bawah
for x in [-2, 0, 2]:
    box(x, -0.35, 5.49, 0.26, 0.26, 0.05, white)
    box(x, -0.35, 2.74, 0.26, 0.26, 0.05, white)
# Hiasan dinding ruang keluarga & kamar tidur
for x, zz in [(-2.45, 1.92), (-0.45, 1.92), (-2.35, 4.45)]:
    box(x, 1.39, zz, 0.74, 0.05, 0.96, wood)
    box(x, 1.35, zz, 0.62, 0.05, 0.84, cream)
    ball(x, 1.31, zz + 0.06, 0.21, 0.03, 0.25, '60994a')
    box(x, 1.29, zz - 0.18, 0.06, 0.03, 0.29, wood)
# Kamar tidur lantai atas (kasur, bantal, selimut, nakas, lampu tidur, karpet, lemari kecil)
box(-2.72, 0.69, 3.22, 1.3, 1.4, 0.42, wood)
box(-2.72, 0.62, 3.51, 1.32, 1.31, 0.29, '75a4c6', 0.12)
box(-2.72, 0.35, 3.54, 1.34, 0.74, 0.26, '4b94db', 0.10)
box(-2.72, 1.02, 3.72, 1.15, 0.48, 0.22, white, 0.1)
box(-1.82, 1.12, 3.26, 0.38, 0.38, 0.48, wood)
box(-1.82, 1.12, 3.56, 0.08, 0.08, 0.16, ink)
ball(-1.82, 1.12, 3.72, 0.16, 0.16, 0.14, gold)
box(-2.55, -0.35, 3.06, 1.5, 0.85, 0.02, 'd8c3a5', 0.01)
box(2.85, 1.18, 3.85, 0.9, 0.5, 1.55, wood)
box(2.85, 0.92, 3.85, 0.82, 0.03, 1.42, cream)

# Dapur fungsional di lantai bawah kanan (countertop, wastafel+keran, kompor+panci, kulkas, kabinet atas)
box(2.55, 1.24, 0.68, 0.95, 0.46, 0.76, wood)
box(2.55, 1.24, 1.09, 1.00, 0.50, 0.08, 'e1d8ca')
# Wastafel & keran di kiri countertop
box(2.28, 1.24, 1.135, 0.34, 0.34, 0.02, steel)
box(2.28, 1.24, 1.142, 0.28, 0.28, 0.015, ink)
rod((2.28, 1.38, 1.14), (2.28, 1.38, 1.34), 0.025, steel)
rod((2.28, 1.38, 1.34), (2.28, 1.26, 1.31), 0.022, steel)
# Kompor dua tungku & panci di kanan countertop
box(2.78, 1.24, 1.14, 0.38, 0.34, 0.025, ink)
ball(2.70, 1.24, 1.16, 0.07, 0.07, 0.015, 'e34f38')
ball(2.86, 1.24, 1.16, 0.07, 0.07, 0.015, 'e34f38')
box(2.70, 1.24, 1.22, 0.14, 0.14, 0.10, steel)
# Kulkas di ujung kanan dapur
box(3.18, 1.18, 1.06, 0.42, 0.52, 1.54, steel, 0.03)
box(3.18, 0.91, 1.22, 0.38, 0.02, 0.03, ink)
box(2.99, 0.91, 1.38, 0.025, 0.04, 0.22, ink)
box(2.99, 0.91, 0.78, 0.025, 0.04, 0.18, ink)
# Kabinet atas dapur & lampu bawah kabinet
for x in [2.36, 2.78]:
    box(x, 1.28, 2.12, 0.38, 0.33, 0.68, 'ad6432')
    box(x, 1.11, 2.12, 0.04, 0.03, 0.21, steel)
box(2.57, 1.24, 1.76, 0.75, 0.08, 0.02, gold)

# Ruang keluarga (karpet, sofa, bantal, meja kopi, lampu lantai hangat)
g = 'couch'
box(-1.55, -0.72, 0.306, 3.0, 1.55, 0.014, 'd8c3a5', 0.005)
box(-2.05, -0.53, 0.55, 2.26, 0.92, 0.5, '506b86', 0.14)
box(-2.05, -0.2, 0.96, 2.24, 0.3, 0.85, '687e96', 0.14)
for i in range(3):
    x = -2.72 + i * 0.67
    box(x, -0.63, 0.79, 0.64, 0.65, 0.23, '899fb0', 0.1)
    box(x, -0.46, 1.08, 0.51, 0.22, 0.51, ['f7b839', '265e9f', 'eda84d'][i], 0.1, 0.24)
for x in [-3.06, -1.04]:
    box(x, -0.54, 0.87, 0.22, 0.9, 0.52, '5f7897', 0.09)
box(-0.4, -0.9, 0.54, 1.03, 0.68, 0.11, wood)
box(-0.4, -0.9, 0.38, 0.66, 0.5, 0.31, '8b5936')
box(-0.4, -0.9, 0.65, 0.24, 0.24, 0.18, cream)
for j in range(8):
    a = j * 2.4
    o = ball(-0.4 + 0.11 * cos(a), -0.9 + 0.11 * sin(a), 0.86, 0.055, 0.06, 0.17, '4a943b')
    o.rotation_euler.y = 0.52
    o.rotation_euler.z = a
# Lampu berdiri hangat di sudut kiri ruang keluarga
rod((-3.22, -0.1, 0.3), (-3.22, -0.1, 1.78), 0.04, ink)
box(-3.22, -0.1, 0.32, 0.32, 0.32, 0.04, ink)
ball(-3.22, -0.1, 1.88, 0.24, 0.24, 0.20, gold)

# Bukaan lantai (hatch)
g = 'hatch'
box(0.35, 0.93, 2.93, 3.5, 1.18, 0.23, wood)

# Karakter penghuni + payung
g = 'kid'
skin = 'ffb17d'
hair = '432a21'
coat = 'ffbf16'
pant = '274869'
ball(0, 0, 0.64, 0.255, 0.19, 0.35, coat)
ball(0, 0.027, 0.91, 0.28, 0.25, 0.13, coat)
ball(0, 0, 1.22, 0.314, 0.31, 0.32, skin)
ball(0, 0.04, 1.36, 0.35, 0.34, 0.28, hair)
for i in range(7):
    x = (i - 3) * 0.083
    o = ball(x, -0.224, 1.42 - 0.045 * abs(i - 3) / 3, 0.087, 0.101, 0.138, hair)
    o.rotation_euler.y = 0.51
for j in [-1, 1]:
    ball(j * 0.29, 0, 1.18, 0.07, 0.07, 0.084, skin)
    ball(j * 0.12, -0.275, 1.22, 0.067, 0.036, 0.085, 'fffbf0')
    ball(j * 0.129, -0.307, 1.235, 0.039, 0.022, 0.061, hair)
    ball(j * 0.14, -0.328, 1.259, 0.012, 0.009, 0.013, white)
    ball(j * 0.17, -0.255, 1.11, 0.054, 0.02, 0.03, 'ee825c')
    box(j * 0.121, -0.278, 1.328, 0.1, 0.022, 0.021, hair, 0.01, -j * 0.22)
box(0, -0.288, 1.081, 0.075, 0.018, 0.021, hair)
ball(0, -0.31, 1.16, 0.032, 0.032, 0.032, skin)
for j in [-1, 1]:
    g = 'leg' + str(j)
    ball(j * 0.115, 0, 0.335, 0.1, 0.105, 0.226, pant)
    ball(j * 0.115, -0.038, 0.095, 0.124, 0.18, 0.095, ink)
    box(j * 0.115, -0.045, 0.039, 0.234, 0.31, 0.055, cream)
g = 'kid'
rod((-0.19, 0, 0.8), (-0.27, -0.09, 0.52), 0.17, coat)
ball(-0.27, -0.09, 0.48, 0.078, 0.077, 0.092, skin)
rod((0.19, 0, 0.8), (0.31, -0.23, 0.72), 0.16, coat)
ball(0.31, -0.23, 0.72, 0.079, 0.073, 0.085, skin)

g = 'umbrella'
rod((0.31, -0.23, 0.47), (0.31, -0.23, 2.25), 0.034, ink)
ball(0.31, -0.23, 1.86, 0.97, 0.97, 0.39, '1661be')
ball(0.31, -0.23, 1.84, 0.96, 0.96, 0.26, '12458c')
ball(0.31, -0.23, 2.24, 0.057, 0.057, 0.07, steel)
for j in range(10):
    a = j * pi / 5
    rod((0.31, -0.23, 2.24), (0.31 + 0.97 * cos(a), -0.23 + 0.97 * sin(a), 1.86), 0.018, '4b94db')

# Crane / lift pengangkat
g = 'lift'
box(0, 0, 6.18, 4.8, 0.23, 0.23, ink)
box(0, 0, 6.41, 0.31, 0.28, 0.36, 'ffc12d')
for x in [-2.22, 2.22]:
    for y in [-1.4, 1.4]:
        rod((x, 0, 6.17), (x, y, 5.71), 0.049, steel)
box(0, 0, 12, 0.085, 0.085, 11, ink)

# Genangan air & tetes hujan
g = 'wet'
for i in range(65):
    x, y = R(-5, 7), R(-4, -1)
    ball(x, y, 0.048, R(0.15, 0.81), R(0.1, 0.4), 0.012, '668fa3')
for i in range(15):
    box(3.57 + i * 0.238, -2.18, 2.965 - i * 2.8 / 15, 0.22, 1.01, 0.008, '6e9db5')

g = 'rain'
for i in range(270):
    x, y, z = R(-8, 9), R(-7, 1), R(0, 9)
    rod((x, y, z), (x + 0.085, y, z - 0.5), 0.011, 'b9d9f1')

# Pencahayaan & kamera
g = 'light'
bpy.ops.object.light_add(type='SUN', location=(3, -4, 8))
sun = bpy.context.object
sun.data.angle = 0.22
sun.rotation_euler = (0.56, -0.46, -0.45)

bpy.ops.object.light_add(type='AREA', location=(0, -5, 4))
fill = bpy.context.object
fill.data.shape = 'DISK'
fill.data.size = 6

bpy.ops.object.light_add(type='POINT', location=(-0.5, -0.6, 2.4))
warm_low = bpy.context.object
warm_low.data.color = (1.0, 0.78, 0.48)
warm_low.data.energy = 120

bpy.ops.object.light_add(type='POINT', location=(-1.8, -0.4, 5.1))
warm_up = bpy.context.object
warm_up.data.color = (1.0, 0.80, 0.52)
warm_up.data.energy = 100

bpy.ops.object.camera_add()
cam = bpy.context.object
s.camera = cam
cam.data.sensor_width = 36

base = {o: o.location.copy() for l in groups.values() for o in l}
rot = {o: o.rotation_euler.copy() for o in base}
scale = {o: o.scale.copy() for o in base}
print('Objects', len(base), flush=True)

args = sys.argv[sys.argv.index('--') + 1:]
out = args[0]
os.makedirs(out, exist_ok=False)

scene_meta = json.load(open('scene.json'))
total_frames = scene_meta['frames']
ends = [q['start_frame'] for q in scene_meta['scenes']] + [total_frames]

# 7 kamera untuk 7 adegan: variasi wide, medium, dan tracking close/medium shot
views = [
    # 0: Pembuka wide push-in dua kontainer di lahan kosong
    ((6.5, -22.5, 4.8), (1.0, -19.5, 3.3), (0.0, 0.0, 1.45), (0.0, 0.0, 1.45), 35, 41),
    # 1: Pengangkatan & penumpukan kontainer merah, lalu pasang jendela kaca
    ((6.2, -22.5, 5.0), (7.0, -16.5, 3.4), (0.0, 0.0, 2.55), (0.0, 0.0, 2.85), 35, 40),
    # 2: Penataan interior (wide ke medium kanan agar ruang keluarga, dapur, kamar tidur terbaca jelas)
    ((-1.6, -13.2, 4.2), (1.6, -11.6, 3.3), (-0.4, 0.3, 2.65), (0.8, 0.4, 2.45), 38, 42),
    # 3: Masalah tangga luar saat hujan (wide-to-medium tangga luar basah + anak berpayung)
    ((8.5, -18.5, 4.6), (7.2, -16.8, 3.8), (3.3, -1.8, 2.35), (4.0, -2.0, 2.15), 33, 36),
    # 4: Solusi buka lantai & pasang tangga kayu dalam (medium shot fokus ke tengah-atas)
    ((1.5, -12.6, 5.2), (0.3, -11.5, 4.2), (0.2, 0.4, 2.75), (0.2, 0.5, 2.80), 40, 44),
    # 5: Penghuni menaiki tangga dalam (medium shot kontinu + sedikit push-in di tengah tangga)
    ((2.5, -10.4, 2.7), (-1.3, -10.4, 4.3), (1.7, 0.75, 1.35), (-0.9, 0.75, 3.45), 42, 43),
    # 6: Rumah selesai saat senja tanpa tangga luar (wide push-out hangat)
    ((7.5, -16.5, 4.3), (3.5, -17.5, 3.8), (0.6, -0.2, 2.90), (0.4, -0.2, 2.95), 36, 39),
]

def smooth(t):
    t = min(1.0, max(t, 0.0))
    return t * t * (3.0 - 2.0 * t)

def step_xz(s):
    if s <= 0:
        return 2.20, 0.30
    if s >= 16:
        return -1.65, 3.045
    return 1.975 - (s - 0.5) * 0.225, 0.30 + s * (2.745 / 15.0)

def stair_pose(t):
    t_walk = min(1.0, max(0.0, (t - 0.03) / 0.92))
    phase = 16.0 * (0.5 * t_walk + 0.5 * smooth(t_walk))
    n = min(15, int(phase))
    frac = phase - n
    if t_walk >= 1.0:
        n = 15
        frac = 1.0
    active = 1 if (n % 2 == 0) else -1
    x_st, z_st = step_xz(n)
    x_fr, z_fr = step_xz(max(0, n - 1))
    x_to, z_to = step_xz(min(16, n + 1))
    u_st = smooth(frac)
    x_sw = x_fr + (x_to - x_fr) * u_st
    z_base = z_fr + (z_to - z_fr) * u_st
    z_sw = z_base + 0.13 * sin(pi * frac)
    x_body = 0.5 * (x_st + x_sw)
    z_body = 0.5 * (z_st + z_base) + 0.025 * sin(pi * frac)
    legs = {
        active: (x_sw, z_sw, 0.16 * sin(pi * frac)),
        -active: (x_st, z_st, 0.0),
    }
    return x_body, z_body, active, frac, legs

def at(f):
    k = next(i for i in range(7) if f < ends[i + 1])
    t = (f - ends[k]) / max(1, (ends[k + 1] - ends[k] - 1))
    u = smooth(t)
    cut = k in (2, 4, 5)
    wet = k == 3

    a, b, c, d, l, m = views[k]
    cam.location = Vector(a).lerp(Vector(b), u)
    target = Vector(c).lerp(Vector(d), u)
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = l + (m - l) * u

    if k == 1:
        v = smooth(t / 0.22) * (1.0 - smooth((t - 0.29) / 0.19))
        target.z += v * 1.1
        cam.location.z += v * 1.0
        cam.data.lens -= v * 2.0
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    if k == 5:
        # Push-in halus di pertengahan tangga agar kontak kaki terlihat lebih jelas tanpa cut
        mid = sin(pi * smooth(t))
        cam.data.lens += 5.0 * mid
        cam.location.y += 0.9 * mid
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()

    sky.default_value = col('6c91bb' if wet else 'ffa27a' if k == 6 else '73c8ff')
    world.node_tree.nodes.get('Background').inputs[1].default_value = 0.84 if wet else 1.16
    sun.data.energy = 0.79 if wet else 3.3 if k == 6 else 4.2
    sun.data.color = (0.67, 0.81, 1.0) if wet else (1.0, 0.66, 0.39) if k == 6 else (1.0, 0.92, 0.80)
    sun.hide_render = cut

    fill.data.energy = 950 if cut else 400 if wet else 650
    fill.data.color = (1.0, 0.84, 0.66) if cut else (0.7, 0.82, 1.0)
    fill.location = (0, -3.5, 3.8) if cut else (0, -6, 4)

    warm_low.hide_render = not cut
    warm_up.hide_render = not cut

    building = (k == 1 and t < 0.49)
    if building:
        shift = Vector((4.25 * (1.0 - smooth((t - 0.12) / 0.18)), 0.0, 0.25 + 0.85 * smooth(t / 0.18) - 1.1 * smooth((t - 0.30) / 0.19)))
    elif k == 0:
        shift = Vector((4.25, 0.0, -2.8))
    else:
        shift = Vector((0.0, 0.0, 0.0))

    # Tangga luar hanya ada saat adegan 4 (masalah hujan), dihapus pada adegan akhir (k==6)
    has_outside_stairs = (k == 3)
    # Pagar penutup balkon kanan aktif di adegan akhir (k==6) karena tidak ada tangga luar lagi
    close_balcony_right = (k == 6)

    for name, objs in groups.items():
        if name == 'light':
            continue
        show = {
            'land': not cut,
            'slab': k > 0 and not cut,
            'roof': k >= 3 and not cut,
            'balcony': k >= 3 and not cut,
            'balcony_close': close_balcony_right,
            'outside': has_outside_stairs,
            'garden': k >= 3 and not cut,
            'couch': cut,
            'room': cut,
            'hatch': (k == 2) or (k == 4 and t < 0.25),
            'inside': (k == 4) or (k == 5),
            'wet': wet,
            'rain': wet,
            'kid': wet or (k == 5),
            'leg1': wet or (k == 5),
            'leg-1': wet or (k == 5),
            'umbrella': wet,
            'lift': building,
        }.get(name, not cut)

        if name.startswith(('side', 'glass')):
            show = (not cut and t >= 0.49) if k == 1 else (not cut and k >= 2)
        if name.startswith('cargo'):
            show = (k == 0) or building

        for j, o in enumerate(objs):
            visible = show
            pos = base[o].copy()
            r = rot[o].copy()
            sz = scale[o].copy()

            if name.startswith(('shell', 'front', 'cargo', 'side', 'glass')):
                if k == 0 and name[-1] == '0':
                    pos.x -= 4.25
                if name[-1] == '1':
                    pos += shift
            if name == 'lift':
                pos += shift
            if name in ('glass0', 'glass1') and k == 1:
                pos.z += 0.6 * (1.0 - smooth((t - 0.49) / 0.19))
            if name == 'inside' and k == 4:
                pr = smooth((t - 0.22 - (j // 2 if j < 30 else 16) * 0.018) / 0.12)
                visible = pr > 0
                pos.z += 1.4 * (1.0 - pr)
                sz *= max(0.001, pr)
            if name == 'hatch' and k == 4:
                hp = smooth(t / 0.25)
                pos.y -= hp * 2.5
                sz.y *= max(0.001, 1.0 - hp)
            if name == 'rain':
                pos.z = (pos.z - f * 0.47) % 9.0
                pos.x += (pos.z - 4.5) * -0.17
                visible = wet and not ((pos.x - 7.3) ** 2 + (pos.y + 4.0) ** 2 < 1.1 and pos.z < 2.4)
            if name in ('kid', 'leg1', 'leg-1', 'umbrella'):
                a = -2.48 if wet else -1.43
                if wet:
                    w = smooth(t / 0.72)
                    p = Vector((6.85 + w * 0.37, -4.45 + w * 0.52, 0.055))
                    a -= 0.35 * smooth((t - 0.56) / 0.35)
                    if name.startswith('leg'):
                        pos.z += 0.14 * max(0.0, sin(w * 15.0 * pi) * int(name[3:]))
                    pos.rotate(Euler((0, 0, a)))
                    pos += p
                    r.z += a
                else:
                    # k == 5: langkah kaki bergantian menaiki tangga dalam
                    x_b, z_b, active, frac, legs = stair_pose(t)
                    if name.startswith('leg'):
                        leg_id = int(name[3:])
                        lx, lz, lpitch = legs[leg_id]
                        # Geser kaki secara global ke posisi pijakan masing-masing
                        # Catatan: sol bawah sepatu lokal pada skala 0.81 berada di +0.0093
                        pos_local = pos.copy()
                        pos_local.z *= 0.81
                        pos_local.x *= 0.81
                        pos_local.y *= 0.81
                        sz *= 0.81
                        pos_local.rotate(Euler((lpitch, 0, a)))
                        pos = Vector((lx + pos_local.x, 0.81 + pos_local.y, lz - 0.0093 + pos_local.z))
                        r.x += lpitch
                        r.z += a
                    else:
                        # Badan atas (kid): perpindahan berat, bobbing, dan sedikit condong ke depan
                        pos *= 0.81
                        sz *= 0.81
                        body_sway = active * 0.03 * sin(pi * frac)
                        pos.rotate(Euler((0.08, body_sway, a)))
                        pos += Vector((x_b, 0.81, z_b))
                        r.x += 0.08
                        r.y += body_sway
                        r.z += a

            if o.hide_render == visible:
                o.hide_render = not visible
            if visible and (o.location - pos).length > 0.00001:
                o.location = pos
            if visible and tuple(o.scale) != tuple(sz):
                o.scale = sz
            if visible and tuple(o.rotation_euler) != tuple(r):
                o.rotation_euler = r

    s.render.filepath = os.path.abspath(f'{out}/{f+1:04d}.png')
    bpy.ops.render.render(write_still=True)

for f in (range(total_frames) if len(args) == 1 else map(int, args[1:])):
    at(f)
