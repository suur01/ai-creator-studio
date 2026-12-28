"""Shared 3D Icon of the Seas ship & environment builder for all documentary chapters."""
import random
from math import sin, cos, pi


def build_icon_ship_world(sb, seed=24):
    """Build ocean, wake, 20-deck Icon of the Seas model, AquaDome, Central Park, Waterpark, and Meyer Turku yard."""
    random.seed(seed)

    # 1. Laut & buih
    sb.group = 'ocean'
    sb.box(0, 0, -0.35, 340, 340, 0.7, '0b3954', b=0, rough=0.18, metal=0.15)
    for _ in range(42):
        wx, wy = random.uniform(-65, 65), random.uniform(-55, 55)
        if abs(wy) < 4.5 and abs(wx) < 20:
            wy += 9.0 if wy >= 0 else -9.0
        sb.box(wx, wy, 0.01, random.uniform(5.0, 13.0), random.uniform(0.4, 1.1), 0.04, '4589b0', b=0.02, rough=0.25)

    sb.group = 'wake'
    for i in range(18):
        bx, by = 18.2 - i * 1.1, 0.2 + i * 0.22
        for side in (-1, 1):
            sb.ball(bx, side * by, 0.03, 0.75 + i * 0.08, 0.42 + i * 0.05, 0.05, 'e8f4fc', rough=0.35, emit=0.15)
    for i in range(16):
        sb.ball(-18.5 - i * 1.6, 0, 0.02, 1.4, 2.2 + i * 0.24, 0.04, 'cce6f4', rough=0.4, emit=0.12)

    # 2. Lambung bawah & haluan lancip (2 dek teknis bawah)
    sb.group = 'hull_low'
    sb.box(-2.0, 0, 0.55, 29.0, 6.4, 1.1, '13315c', b=0.12, rough=0.35)
    for idx, (lx, lw, ld, lz) in enumerate([(13.8, 3.6, 4.4, 0.55), (15.4, 3.0, 3.1, 0.62), (16.8, 2.4, 1.9, 0.70), (18.0, 1.6, 0.9, 0.78)]):
        sb.box(lx, 0, lz, lw, ld, 1.15 + idx * 0.08, '13315c', b=0.12, rough=0.35)
    sb.box(-1.0, 0, 0.05, 31.0, 6.46, 0.14, '9e2a2b', b=0.02, rough=0.4)

    # 3. 18 Dek Tamu
    for d_idx in range(18):
        sb.group = f'deck_{d_idx:02d}'
        z = 1.25 + d_idx * 0.28
        shrink_x = max(0.0, (d_idx - 10) * 0.65)
        shrink_y = 0.0 if d_idx < 12 else (d_idx - 11) * 0.16
        w_len, w_wid = 31.5 - shrink_x, 6.35 - shrink_y
        cx = -1.5 - shrink_x * 0.22
        sb.box(cx, 0, z, w_len, w_wid, 0.22, 'f8fafc', b=0.02, rough=0.45)
        sb.box(cx, 0, z + 0.03, w_len - 0.8, w_wid + 0.04, 0.10, '1d3557', b=0.01, rough=0.2, metal=0.3)
        if d_idx < 10:
            sb.box(14.0 + d_idx * 0.08, 0, z, max(1.4, 3.8 - d_idx * 0.18), max(1.2, 4.4 - d_idx * 0.28), 0.22, 'f8fafc', b=0.08)
            tip = sb.box(15.6 + d_idx * 0.10, 0, z, 2.2, 2.2, 0.21, 'f8fafc', b=0.05)
            tip.rotation_euler.z = pi / 4.0

    # 4. Lifeboat kuning
    sb.group = 'ship_details'
    for side in (-1, 1):
        for i in range(11):
            sb.box(-11.5 + i * 2.25, side * 3.35, 1.55, 1.45, 0.42, 0.42, 'ffb703', b=0.08, rough=0.35)

    # 5. AquaDome
    sb.group = 'aquadome'
    sb.ball(11.2, 0, 5.2, 4.3, 2.75, 1.75, '5fa8d3', rough=0.12, metal=0.25, emit=0.18, alpha=0.88)
    for a_i in range(6):
        ang = (a_i - 2.5) * 0.28
        sb.rod((11.2 + 3.8 * cos(ang), 2.4 * sin(ang), 5.0), (11.2, 0, 6.85), 0.05, 'e2e8f0')

    # 6. Cerobong kembar
    sb.group = 'funnels'
    for side in (-1, 1):
        sb.box(-10.5, side * 1.15, 6.85, 2.4, 1.15, 1.7, '1d4e89', b=0.10, rough=0.35)
        sb.box(-10.5, side * 1.15, 7.65, 2.1, 0.95, 0.3, '0b2545', b=0.04)

    # 7. Central Park
    sb.group = 'central_park'
    sb.box(0.5, 0, 5.15, 10.5, 2.8, 0.16, '386641', b=0.02)
    for i in range(14):
        tx, ty = -3.8 + i * 0.62, 0.65 if i % 2 == 0 else -0.65
        sb.rod((tx, ty, 5.2), (tx, ty, 5.75), 0.08, '6f4e37')
        sb.ball(tx, ty, 5.95, 0.42, 0.42, 0.45, '4f772d' if i % 3 else '6a994e')

    # 8. Waterpark
    sb.group = 'waterpark'
    sb.box(-6.8, 0, 6.15, 5.5, 3.8, 0.14, '00b4d8', b=0.02, rough=0.15, emit=0.12)
    sb.box(-6.8, 0, 6.10, 6.2, 4.4, 0.10, 'e2e8f0', b=0.02)
    for sx, sy, sc in [(-7.8, 1.5, 'ffb703'), (-6.5, -1.6, 'fb8500'), (-5.2, 1.4, '219ebc')]:
        sb.rod((sx, sy, 7.6), (sx + 1.4, sy * 0.4, 6.25), 0.22, sc)
        sb.rod((sx - 0.6, sy, 6.2), (sx, sy, 7.6), 0.12, 'cbd5e1')

    # 9. Galangan Meyer Turku (ilustratif)
    sb.group = 'yard'
    sb.box(0, 5.5, 0.6, 54, 4.5, 1.2, '64748b', b=0.05)
    sb.box(0, -5.5, 0.6, 54, 4.5, 1.2, '64748b', b=0.05)
    for cx in (-7.0, 6.5):
        for sy in (-5.0, 5.0):
            sb.rod((cx, sy, 1.2), (cx, sy, 12.0), 0.38, 'ffb703')
        sb.box(cx, 0, 12.2, 1.1, 11.4, 0.85, 'ffb703', b=0.06)
        sb.box(cx, 0, 12.8, 1.6, 1.8, 0.7, '1e293b', b=0.04)
        sb.rod((cx, -1.5, 11.8), (cx, -1.5, 6.8), 0.07, '334155')
        sb.rod((cx, 1.5, 11.8), (cx, 1.5, 6.8), 0.07, '334155')

    # 10. Garis ukur dimensi & siluet manusia
    sb.group = 'dim_len'
    sb.rod((-18.2, -4.6, 0.6), (18.2, -4.6, 0.6), 0.10, 'e0b354', emit=0.8)
    sb.box(-18.2, -4.6, 0.6, 0.15, 0.8, 0.8, 'e0b354', emit=0.8)
    sb.box(18.2, -4.6, 0.6, 0.15, 0.8, 0.8, 'e0b354', emit=0.8)

    sb.group = 'dim_wid'
    sb.rod((0, -3.3, 6.8), (0, 3.3, 6.8), 0.10, 'e0b354', emit=0.8)
    sb.box(0, -3.3, 6.8, 0.8, 0.15, 0.8, 'e0b354', emit=0.8)
    sb.box(0, 3.3, 6.8, 0.8, 0.15, 0.8, 'e0b354', emit=0.8)

    sb.group = 'people_scale'
    for px in range(-10, 11, 2):
        for d_i in (2, 5, 8, 11, 14):
            sb.box(px + (d_i % 2) * 0.4, -3.45, 1.25 + d_i * 0.28 + 0.20, 0.10, 0.10, 0.22, 'e0b354', b=0.01, emit=0.75)
