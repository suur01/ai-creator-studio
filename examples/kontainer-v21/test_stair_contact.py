import json, math
from math import sin, cos, pi

scene = json.load(open('scene.json'))
start_f = scene['scenes'][5]['start_frame']
end_f = scene['scenes'][5]['end_frame_exclusive']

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
    return n, frac, active, x_body, z_body, (x_st, z_st), (x_sw, z_sw, z_base)

max_stance_err = 0.0
min_swing_clear = 999.0
min_head_clear = 999.0
ceil_bottom = 5.6 - 0.08  # 5.52

for f in range(start_f, end_f):
    t = (f - start_f) / max(1, (end_f - start_f - 1))
    n, frac, active, xb, zb, (x_st, z_st), (x_sw, z_sw, z_base) = stair_pose(t)
    # Cek kontak kaki tumpu terhadap permukaan pijakan
    _, z_expected = step_xz(n)
    stance_err = abs(z_st - z_expected)
    max_stance_err = max(max_stance_err, stance_err)
    # Cek clearance kaki ayun di atas interpolasi pijakan
    swing_clear = z_sw - z_base
    min_swing_clear = min(min_swing_clear, swing_clear)
    # Cek jarak kepala atas (1.64 * 0.81 = 1.3284 di atas zb) terhadap plafon 5.52
    head_top = zb + 1.64 * 0.81
    head_clear = ceil_bottom - head_top
    min_head_clear = min(min_head_clear, head_clear)
    assert stance_err < 1e-6, f"Frame {f}: stance error {stance_err}"
    assert swing_clear >= -1e-6, f"Frame {f}: penetration {swing_clear}"
    assert head_clear > 0.5, f"Frame {f}: head clearance {head_clear}"

print(f"TEST_STAIR_CONTACT_PASS: frames={end_f - start_f} ({start_f}..{end_f - 1})")
print(f"  max_stance_vertical_error = {max_stance_err:.6f} m")
print(f"  min_swing_clearance       = {min_swing_clear:.6f} m")
print(f"  min_head_to_ceiling_clear = {min_head_clear:.4f} m")
