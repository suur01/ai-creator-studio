"""Crayon coloring tutorial renderer for script.json projects with "renderer": "coloring".

Top-down desk, stroke-level crayon pigment inside region masks (light/mid/dark gradation),
a photographic hand whose crayon tip follows every stroke, crayon SFX derived from the
same stroke timeline, palette HUD, time-lapse badge, establishing shot and end card.
Audio must already exist (engine.audio_pipeline writes scene.json + audio/mix.wav).
"""
from pathlib import Path
import json
import math
import shutil
import subprocess

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as nd
from scipy.signal import butter, sosfilt

SIZE = (1920, 1080)
BIL = Image.Resampling.BILINEAR
BIC = Image.Resampling.BICUBIC
LAN = Image.Resampling.LANCZOS
FONT_B = '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'
FONT_R = '/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf'

STEP = 3.0            # path sample spacing (base px)
DAB_R = 11.0          # crayon contact radius (base px)
LIVE_SPEED = 380.0    # tip speed in real time (base px / s)
HAND_K = 1.03         # hand sprite scale per unit zoom (keeps hand/paper ratio constant)
PRESSURE = {'0': .55, '1': .6, '2': .66, '0u': .3, '1u': .32}
DISSOLVE = 8


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def hex_rgb(code):
    h = code.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


# ----------------------------------------------------------------------------- paper

class Paper:
    """Line-art sheet at S x base resolution with crayon pigment accumulation."""

    def __init__(self, proj, cfg, seed=130):
        self.S = S = int(cfg.get('scale', 2))
        self.density = float(cfg.get('density', 1.0))
        line = Image.open(proj / cfg['lineart']).convert('RGB')
        self.base = line.size
        W, H = self.base[0] * S, self.base[1] * S
        self.size = (W, H)
        rng = np.random.default_rng(seed)
        paper = np.asarray(line.resize((W, H), LAN), np.float32) / 255
        grain = nd.gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), .9)
        grain /= grain.std()
        self.paper = np.clip(paper * (1 + .018 * grain)[..., None], 0, 1)
        n = nd.gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), 1.1)
        n /= n.std()
        fib = nd.gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), (0.6, 5.0))
        fib /= fib.std()
        # Wax catches on paper peaks; higher density fills deeper into the paper tooth.
        base_tooth = smooth((n + .25 * fib + 1.15 + max(0.0, self.density - 1.0) * 0.55) / 2.1) ** max(0.45, 0.8 - max(0.0, self.density - 1.0) * 0.25)
        floor = min(0.32, max(0.0, self.density - 1.0) * 0.35)
        self.tooth = (floor + (1.0 - floor) * base_tooth).astype(np.float32)
        self.C = np.ones((H, W, 3), np.float32)
        self.img = Image.fromarray((self.paper * 255 + .5).astype(np.uint8))
        self.line_lum = np.asarray(line.convert('L'), np.float32) / 255
        ref = Image.open(proj / cfg['color_reference']).convert('RGB').resize(self.base, LAN)
        self.ref_base = np.asarray(ref, np.float32) / 255
        self.ref_canvas = None
        self.dirty = None

    def ref_pigment(self):
        if self.ref_canvas is None:
            sm = Image.fromarray((self.ref_base * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5))
            self.ref_canvas = np.asarray(sm.resize(self.size, BIL), np.uint8)
        return self.ref_canvas

    def stamp(self, x, y, dx, dy, pressure, pigment, allowed):
        """One elliptical crayon footprint, elongated along the stroke, clipped to allowed mask."""
        S = self.S
        x, y, r = x * S, y * S, DAB_R * S
        R = int(r * 1.3) + 2
        xi, yi = int(x), int(y)
        x0, x1 = max(0, xi - R), min(self.size[0], xi + R + 1)
        y0, y1 = max(0, yi - R), min(self.size[1], yi + R + 1)
        if x1 <= x0 or y1 <= y0:
            return
        m = allowed[y0:y1, x0:x1]
        if not m.any():
            return
        yy, xx = np.ogrid[y0:y1, x0:x1]
        ddx, ddy = xx - x, yy - y
        par = (ddx * dx + ddy * dy) / (1.35 * r)
        per = (ddy * dx - ddx * dy) / (.92 * r)
        a = np.clip(1 - (par * par + per * per), 0, 1) * (pressure * .52 * self.density)
        a = np.minimum(a * self.tooth[y0:y1, x0:x1] * m, .96)[..., None]
        P = pigment if pigment is not None else self.ref_pigment()[y0:y1, x0:x1].astype(np.float32) / 255
        c = self.C[y0:y1, x0:x1]
        c += (P - c) * a
        d = self.dirty
        self.dirty = (x0, y0, x1, y1) if d is None else (min(d[0], x0), min(d[1], y0), max(d[2], x1), max(d[3], y1))

    def flush(self):
        if self.dirty is None:
            return
        x0, y0, x1, y1 = self.dirty
        patch = (self.paper[y0:y1, x0:x1] * self.C[y0:y1, x0:x1] * 255 + .5).astype(np.uint8)
        self.img.paste(Image.fromarray(patch), (x0, y0))
        self.dirty = None

    def base_image(self):
        self.flush()
        return self.img.resize(self.base, LAN)


# ----------------------------------------------------------------------------- regions

class Region:
    def __init__(self, name, spec, proj, paper, others):
        self.name = name
        self.label = spec.get('label', name)
        self.angle = float(spec.get('angle', 70))
        self.band = float(spec.get('band', 90))
        pal = spec.get('palette', ['ref'])
        self.ref = pal[0] == 'ref'
        self.palette = None if self.ref else [hex_rgb(c) for c in pal]
        self.hex = None if self.ref else pal
        seq = spec.get('sequence')
        self.sequence = seq or (['0'] if self.ref else ['0', '1', '2', '1u'])
        m = np.asarray(Image.open(proj / spec['mask']).convert('L').resize(paper.base, Image.Resampling.NEAREST)) > 127
        self.mask = m
        grown = nd.binary_dilation(m, iterations=2) & ~others
        up = Image.fromarray((grown * 255).astype(np.uint8)).resize(paper.size, BIL)
        self.allowed = np.asarray(up) > 127
        self.done = {}
        self.shade = self._shade(paper)
        if self.ref:
            vals = paper.ref_base[m]
            self.hand_rgb = np.median(vals, axis=0) if len(vals) else np.array([.8, .7, .6], np.float32)
        else:
            self.hand_rgb = None

    def _shade(self, paper):
        """Rank-normalised shadow field: light from top-left, edges, fold lines and reference shading."""
        m = self.mask
        if not m.any():
            return np.zeros(m.shape, np.float32)
        H, W = m.shape
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        proj = xx * .55 + yy * .83
        lo, hi = np.percentile(proj[m], [2, 98])
        g = np.clip((proj - lo) / max(1, hi - lo), 0, 1)
        fill = nd.binary_closing(m, iterations=4) | m
        e = np.exp(-nd.distance_transform_edt(fill) / 28)
        ink = paper.line_lum < .55
        interior = ink & nd.binary_erosion(fill, iterations=3)
        f = np.exp(-nd.distance_transform_edt(~interior) / 22) if interior.any() else np.zeros_like(g)
        L = paper.ref_base.mean(axis=2)
        med = np.median(L[m])
        r = np.clip((med - L) / .1, 0, 1)
        s = .42 * g + .18 * e + .3 * f + .45 * r
        mf = m.astype(np.float32)
        s = nd.gaussian_filter(s * mf, 5) / np.maximum(nd.gaussian_filter(mf, 5), 1e-4)
        out = np.zeros_like(s)
        v = s[m]
        out[m] = np.argsort(np.argsort(v)) / max(1, len(v) - 1)
        return out.astype(np.float32)

    def weight(self, key):
        s = self.shade
        if self.ref:
            w = np.ones_like(s)
        elif key == '0':
            w = .62 + .38 * smooth((s - .03) / .2)
        elif key == '1':
            w = smooth((s - .42) / .26)
        elif key == '2':
            w = smooth((s - .83) / .13)
        else:
            w1, w2 = smooth((s - .42) / .26), smooth((s - .83) / .13)
            w = np.clip(1.3 * 4 * w1 * (1 - w1) + 4 * w2 * (1 - w2), 0, 1)
            if key == '0u':
                w = np.clip(1.4 * 4 * w1 * (1 - w1), 0, 1)
        return (w * self.mask).astype(np.float32)

    def pigment(self, key):
        return None if self.ref else self.palette[int(key[0])]

    def crayon_rgb(self, key):
        return self.hand_rgb if self.ref else self.palette[int(key[0])]


def plan_strokes(w, roi, angle, band, rng):
    """Back-and-forth crayon strokes along `angle`, progressing across, inside weight field w."""
    zone = w > .03
    if roi is not None:
        x0, y0, x1, y1 = [int(v) for v in roi]
        r = np.zeros_like(zone)
        r[max(0, y0):y1, max(0, x0):x1] = True
        zone &= r
    ys, xs = np.nonzero(zone)
    if len(xs) == 0:
        return [], zone
    th = math.radians(angle)
    d = np.array([math.cos(th), math.sin(th)])
    n = np.array([-math.sin(th), math.cos(th)])
    u = xs * d[0] + ys * d[1]
    v = xs * n[0] + ys * n[1]
    umin = u.min()
    k = ((u - umin) // band).astype(int)
    H, W = w.shape
    amp = band * .66
    adv = 2 * DAB_R * .72
    segs = []
    for b, kb in enumerate(np.unique(k)):
        sel = k == kb
        vmin, vmax = v[sel].min() - 4, v[sel].max() + 4
        uc = umin + (kb + .5) * band
        cycles = max(1.0, (vmax - vmin) / adv)
        npts = int(cycles * 4 * amp / STEP) + 2
        phi = np.linspace(0, 2 * math.pi * cycles, npts) + rng.uniform(0, 2 * math.pi)
        jit = 1 + .14 * np.sin(phi * .37 + rng.uniform(0, 6)) + .06 * rng.standard_normal()
        uu = uc + amp * jit * np.sin(phi) + 4 * np.sin(phi * .21 + b)
        vv = np.linspace(vmin, vmax, npts) + 1.5 * np.sin(phi * 2.0)
        if b % 2:
            vv = vv[::-1]
        px = uu * d[0] + vv * n[0]
        py = uu * d[1] + vv * n[1]
        ix = np.clip(np.rint(px).astype(int), 0, W - 1)
        iy = np.clip(np.rint(py).astype(int), 0, H - 1)
        inside = zone[iy, ix] & (px >= 0) & (px < W) & (py >= 0) & (py < H)
        pres = w[iy, ix] * (.86 + .14 * np.cos(phi + .6)) * inside
        speed = .38 + .62 * np.abs(np.cos(phi))  # slows at each turnaround
        # split where the path leaves the zone for more than ~8 samples
        idx = np.flatnonzero(inside)
        if len(idx) == 0:
            continue
        breaks = np.flatnonzero(np.diff(idx) > 8)
        starts = np.r_[idx[0], idx[breaks + 1]]
        ends = np.r_[idx[breaks], idx[-1]]
        for a, e in zip(starts, ends):
            if e - a < 4:
                continue
            sl = slice(a, e + 1)
            segs.append(dict(pts=np.stack([px[sl], py[sl]], 1), pres=pres[sl], speed=speed[sl]))
    return segs, zone


# ----------------------------------------------------------------------------- hand

def tint_hand(hand, rgb):
    a = np.array(hand).astype(np.float32)
    c = a[:, :, :3]
    wax = smooth((c[:, :, 2] - c[:, :, 1] + 5) / 22) * smooth((c[:, :, 0] - c[:, :, 1] - 30) / 50) * (a[:, :, 3] > 0)
    lum = c.mean(axis=2)
    ref = np.median(lum[wax > .6]) if (wax > .6).any() else 150
    rel = np.clip(lum / ref, .55, 1.35)[..., None]
    new = np.clip(np.asarray(rgb, np.float32) * 255 * rel, 0, 255)
    a[:, :, :3] = c * (1 - wax[..., None]) + new * wax[..., None]
    return Image.fromarray(a.astype(np.uint8), 'RGBA')


def rig(hand, tip, t, lift, delta):
    """Mesh warp: rigid wax and finger pads, flexible knuckles and wrist (from preview_v006)."""
    w, h = hand.size
    xs = np.unique(np.r_[np.arange(400, w - 20, 32), int(round(tip[0])), w]).astype(int)
    ys = np.unique(np.r_[np.arange(0, h - 1, 32), int(round(tip[1])), h]).astype(int)
    x, y = np.meshgrid(xs, ys)
    wrist = smooth((x - 735) / 580)
    arm = smooth((x - 1150) / 522)
    curl = smooth((y - 595) / 120) * smooth((x - 545) / 150) * (1 - wrist)
    flex = smooth((600 - y) / 300) * smooth((x - 490) / 160) * (1 - wrist)
    a = .036 * math.sin(2.8 * t) + .025 * lift - .00052 * delta
    b = .058 * math.sin(3.6 * t + .7) + .052 * lift
    ang = a + b * wrist
    dx, dy = x - tip[0], y - tip[1]
    px = tip[0] + dx * np.cos(ang) + dy * np.sin(ang) + arm * delta * .6 + curl * 6 * math.sin(6 * t)
    py = tip[1] + dy * np.cos(ang) - dx * np.sin(ang) + arm * delta * .32 + flex * 7 * math.sin(5 * t) - curl * 8 * math.cos(5 * t)
    coords = np.stack([px, py], -1)
    mesh = [((int(xs[i] - 400), int(ys[j]), int(xs[i + 1] - 400), int(ys[j + 1])),
             tuple(coords[[j, j + 1, j + 1, j], [i, i, i + 1, i + 1]].flatten()))
            for j in range(len(ys) - 1) for i in range(len(xs) - 1)]
    return hand.transform((w - 400, h), Image.Transform.MESH, mesh, BIL)


# ----------------------------------------------------------------------------- timeline

class Timeline:
    """Per-shot event list: strokes (with per-point timestamps), travels/lifts and crayon swaps."""

    def __init__(self):
        self.events = []

    def add_stroke(self, t0, seg, dur, region, key, speed):
        w = STEP / seg['speed']
        ts = t0 + np.r_[0, np.cumsum(w)[:-1]] / w.sum() * dur
        self.events.append(dict(kind='stroke', t0=t0, t1=t0 + dur, ts=ts, pts=seg['pts'], pres=seg['pres'],
                                region=region, key=key, speed=speed))
        return t0 + dur

    def add_travel(self, t0, p0, p1, dur, lift, rgb, speed=1.0, swap_to=None):
        self.events.append(dict(kind='travel', t0=t0, t1=t0 + dur, p0=np.asarray(p0, float), p1=np.asarray(p1, float),
                                lift=lift, rgb=rgb, speed=speed, swap_to=swap_to))
        return t0 + dur


def seg_len(seg):
    return len(seg['pts']) * STEP


def natural_time(segs):
    t = sum(np.sum(STEP / s['speed']) / LIVE_SPEED for s in segs)
    for a, b in zip(segs, segs[1:]):
        t += travel_time(a['pts'][-1], b['pts'][0])
    return t


def travel_time(p, q):
    dist = float(np.hypot(*(np.asarray(q) - np.asarray(p))))
    return 0.0 if dist < 2 else .1 + dist / 1800


# ----------------------------------------------------------------------------- renderer

class ColoringRenderer:
    def __init__(self, proj_dir, script_path, out_root):
        self.proj = Path(proj_dir)
        self.spec = json.loads(Path(script_path).read_text(encoding='utf-8'))
        self.cfg = self.spec['coloring']
        self.out = Path(out_root)
        self.scene = json.loads((self.out / 'scene.json').read_text(encoding='utf-8'))
        self.fps = int(self.scene['fps'])
        self.out_size = tuple(int(v) for v in self.spec.get('output_size', self.cfg.get('output_size', SIZE)))
        self.portrait = self.out_size[1] > self.out_size[0]
        self.rng = np.random.default_rng(7)
        self.paper = Paper(self.proj, self.cfg)
        names = list(self.cfg['regions'])
        masks = {n: np.asarray(Image.open(self.proj / self.cfg['regions'][n]['mask']).convert('L')
                               .resize(self.paper.base, Image.Resampling.NEAREST)) > 127 for n in names}
        self.regions = {}
        for n in names:
            others = np.zeros_like(masks[n])
            for o in names:
                if o != n:
                    others |= masks[o]
            self.regions[n] = Region(n, self.cfg['regions'][n], self.proj, self.paper, others)
        hand = Image.open(self.proj / self.cfg['hand']).convert('RGBA')
        self.hand_src = hand
        self.tip = np.array(self.cfg.get('hand_tip', [439, 675]), float)
        self.hand_cache = {}
        self._desk()
        self.fonts = dict(b30=font(FONT_B, 30), b26=font(FONT_B, 26), r22=font(FONT_R, 22), b54=font(FONT_B, 54),
                          r30=font(FONT_R, 30), b40=font(FONT_B, 40), b34=font(FONT_B, 34))
        H, W = self.out_size[1], self.out_size[0]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))
        self.vignette = (1 - .1 * smooth((r - .55) / .8))[..., None].astype(np.float32)
        self.rub_events = []   # (time, base px/s, pressure)
        self.clicks = []

    # -- desk & establishing ---------------------------------------------------
    def _desk(self):
        desk = Image.open(self.proj / self.cfg['desk_topdown']).convert('RGB')
        x0, y0, x1, y1 = self.cfg['desk_paper_rect']
        self.kd = self.paper.base[0] / (x1 - x0)
        self.desk_origin = np.array([x0, y0], float)
        h_rect = self.paper.base[1] / self.kd
        sh = Image.new('L', desk.size, 0)
        ImageDraw.Draw(sh).rectangle((x0 + 6, y0 + 9, x1 + 8, y0 + h_rect + 12), fill=150)
        sh = sh.filter(ImageFilter.GaussianBlur(11))
        desk.paste((52, 30, 16), mask=sh)
        self.desk = desk
        est_key = self.cfg.get('establishing')
        if est_key and (self.proj / est_key).is_file():
            est = Image.open(self.proj / est_key).convert('RGB')
            self.est = est.resize((est.width * 2, est.height * 2), LAN)
        else:
            self.est = None

    def establishing(self, paper_img):
        if self.est is None:
            return paper_img.copy()
        quad = np.array([(387, 354), (768, 312), (1011, 534), (504, 597)], float) * 2
        W0, H0 = paper_img.size
        uv = [(0, 0), (W0, 0), (W0, H0), (0, H0)]
        A, b = [], []
        for (x, y), (u, v) in zip(quad, uv):
            A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
            b += [u, v]
        coeffs = np.linalg.solve(A, b)
        sheet = paper_img.convert('RGBA').transform(self.est.size, Image.Transform.PERSPECTIVE, tuple(coeffs), BIC)
        im = self.est.copy()
        im.paste(sheet, mask=sheet.getchannel('A'))
        return im

    def est_frame(self, est_img, zoom):
        if self.est is None:
            return self.cover_zoom(est_img, zoom)
        cx0, cy0, cx1, cy1 = 80, 0, 2192, 1188
        w, h = (cx1 - cx0) / zoom, (cy1 - cy0) / zoom
        cx, cy = (cx0 + cx1) / 2 + 40 * (zoom - 1), (cy0 + cy1) / 2 + 120 * (zoom - 1)
        return est_img.transform(self.out_size, Image.Transform.EXTENT, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), BIC)

    def cover_zoom(self, img, zoom=1.0, focus=(0.5, 0.5)):
        OW, OH = self.out_size
        IW, IH = img.size
        scale = max(OW / IW, OH / IH) * zoom
        cw, ch = OW / scale, OH / scale
        cx = np.clip(IW * focus[0], cw / 2, max(cw / 2, IW - cw / 2))
        cy = np.clip(IH * focus[1], ch / 2, max(ch / 2, IH - ch / 2))
        return img.transform(self.out_size, Image.Transform.EXTENT, (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2), BIC)

    # -- top-down view -----------------------------------------------------------
    def topdown(self, view):
        OW, OH = self.out_size
        cx, cy, z = view
        kd = self.kd
        hw, hh = OW / 2 / z, OH / 2 / z
        box = (self.desk_origin[0] + (cx - hw) / kd, self.desk_origin[1] + (cy - hh) / kd,
               self.desk_origin[0] + (cx + hw) / kd, self.desk_origin[1] + (cy + hh) / kd)
        frame = self.desk.transform(self.out_size, Image.Transform.EXTENT, box, BIL)
        if z > 1.0:
            frame = frame.filter(ImageFilter.GaussianBlur(min(6, 2.5 * (z - 1) + 1)))
        self.paper.flush()
        W0, H0 = self.paper.base
        sx0 = max(0, math.ceil((0 - cx) * z + OW / 2))
        sy0 = max(0, math.ceil((0 - cy) * z + OH / 2))
        sx1 = min(OW, math.floor((W0 - cx) * z + OW / 2))
        sy1 = min(OH, math.floor((H0 - cy) * z + OH / 2))
        if sx1 > sx0 and sy1 > sy0:
            S = self.paper.S
            bx0 = ((sx0 - OW / 2) / z + cx) * S
            by0 = ((sy0 - OH / 2) / z + cy) * S
            bx1 = ((sx1 - OW / 2) / z + cx) * S
            by1 = ((sy1 - OH / 2) / z + cy) * S
            zc = z / S
            rf = 4 if zc < .3 else 2 if zc < .62 else 1
            src = self.paper.img
            if rf > 1:
                ix0, iy0 = max(0, int(bx0) - rf * 2), max(0, int(by0) - rf * 2)
                ix0, iy0 = ix0 - ix0 % rf, iy0 - iy0 % rf
                ix1, iy1 = min(src.width, int(bx1) + rf * 3), min(src.height, int(by1) + rf * 3)
                src = src.crop((ix0, iy0, ix1, iy1)).reduce(rf)
                bx0, bx1 = (bx0 - ix0) / rf, (bx1 - ix0) / rf
                by0, by1 = (by0 - iy0) / rf, (by1 - iy0) / rf
            art = src.transform((sx1 - sx0, sy1 - sy0), Image.Transform.EXTENT, (bx0, by0, bx1, by1), BIC)
            frame.paste(art, (sx0, sy0))
        return frame

    def to_screen(self, p, view):
        OW, OH = self.out_size
        cx, cy, z = view
        return np.array([(p[0] - cx) * z + OW / 2, (p[1] - cy) * z + OH / 2])

    def to_art(self, s, view):
        OW, OH = self.out_size
        cx, cy, z = view
        return np.array([(s[0] - OW / 2) / z + cx, (s[1] - OH / 2) / z + cy])

    def hand_sprite(self, rgb):
        key = tuple(np.round(np.asarray(rgb) * 255).astype(int))
        if key not in self.hand_cache:
            self.hand_cache[key] = tint_hand(self.hand_src, rgb)
        return self.hand_cache[key]

    def draw_hand(self, frame, view, pos, lift, rgb, t, delta):
        z = view[2]
        scale = HAND_K * z * (1 + .025 * lift)
        sprite = rig(self.hand_sprite(rgb), self.tip, t, lift, delta)
        sprite = sprite.resize((round(sprite.width * scale), round(sprite.height * scale)), BIL)
        s = self.to_screen(pos, view) + [0, -lift * 46 * z]
        xy = np.rint(s - (self.tip - [400, 0]) * scale).astype(int)
        alpha = sprite.getchannel('A')
        shadow = alpha.filter(ImageFilter.GaussianBlur(10 + 14 * lift)).point(lambda v: int(v * (.3 - .13 * lift)))
        off = xy + np.rint(np.array([9, 16 + 44 * lift]) * z).astype(int)
        frame.paste((70, 38, 26), (int(off[0]), int(off[1]), int(off[0]) + sprite.width, int(off[1]) + sprite.height), shadow)
        frame.paste(sprite, (int(xy[0]), int(xy[1])), sprite)

    # -- HUD -----------------------------------------------------------------------
    def card(self, frame, box, alpha=1.0):
        layer = Image.new('RGBA', self.out_size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        x0, y0, x1, y1 = box
        d.rounded_rectangle((x0 + 4, y0 + 8, x1 + 4, y1 + 8), 22, fill=(40, 22, 10, int(70 * alpha)))
        layer = layer.filter(ImageFilter.GaussianBlur(8))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle(box, 22, fill=(255, 250, 241, int(236 * alpha)))
        frame.paste(layer, (0, 0), layer)
        return ImageDraw.Draw(frame)

    def swatch(self, d, cx, cy, r, rgb, active=False, alpha=1.0):
        col = tuple(int(v * 255) for v in rgb)
        if active:
            d.ellipse((cx - r - 7, cy - r - 7, cx + r + 7, cy + r + 7), outline=(60, 45, 35), width=3)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col, outline=(120, 100, 90), width=1)

    def palette_card(self, frame, region, active_key, alpha):
        reg = self.regions[region]
        if reg.ref:
            return
        box = (48, 44, 400, 214)
        d = self.card(frame, box, alpha)
        f = self.fonts
        d.text((74, 62), reg.label, font=f['b30'], fill=(52, 38, 30))
        labels = ['Terang', 'Tengah', 'Gelap']
        act = int(active_key[0]) if active_key else -1
        for i, (lab, rgb) in enumerate(zip(labels, reg.palette)):
            cx = 104 + i * 110
            self.swatch(d, cx, 140, 25, rgb, i == act)
            tw = d.textlength(lab, font=f['r22'])
            d.text((cx - tw / 2, 174), lab, font=f['r22'], fill=(80, 64, 56) if i != act else (40, 28, 22))

    def palettes_card(self, frame, names, alpha):
        OW, OH = self.out_size
        x0 = (OW - 500) // 2 if self.portrait else 1372
        y0 = (OH - (92 + len(names) * 96) - 120) if self.portrait else 250
        rows = len(names)
        box = (x0, y0, x0 + 500, y0 + 92 + rows * 96)
        d = self.card(frame, box, alpha)
        f = self.fonts
        d.text((x0 + 28, y0 + 22), 'Tiga tingkat warna', font=f['b30'], fill=(52, 38, 30))
        for j, n in enumerate(names):
            reg = self.regions[n]
            yy = y0 + 92 + j * 96
            d.text((x0 + 28, yy + 22), reg.label, font=f['r30'], fill=(70, 55, 46))
            for i, rgb in enumerate(reg.palette):
                self.swatch(d, x0 + 300 + i * 66, yy + 42, 24, rgb)
        if alpha < 1:
            pass

    def badge(self, frame, speed):
        d = ImageDraw.Draw(frame, 'RGBA')
        txt = f'{int(round(speed))}× lebih cepat'
        f = self.fonts['b26']
        tw = d.textlength(txt, font=f)
        x1, y0 = self.out_size[0] - 48, 48
        x0 = x1 - tw - 96
        d.rounded_rectangle((x0, y0, x1, y0 + 58), 29, fill=(32, 26, 22, 190))
        for k in range(2):
            ox = x0 + 26 + k * 18
            d.polygon([(ox, y0 + 17), (ox + 17, y0 + 29), (ox, y0 + 41)], fill=(255, 236, 200, 255))
        d.text((x0 + 76, y0 + 12), txt, font=f, fill=(255, 246, 232, 255))

    def title_text(self, frame, title, sub, alpha, y=None):
        if alpha <= 0 or not (title or sub):
            return
        OW, OH = self.out_size
        layer = Image.new('RGBA', self.out_size, (0, 0, 0, 0))
        g = np.zeros((OH, OW), np.float32)
        g_start = int(OH * 0.59)
        g[:, :] = smooth((np.arange(OH)[:, None] - g_start) / max(1, OH - g_start))
        grad = Image.fromarray((g * 175 * alpha).astype(np.uint8))
        frame.paste((24, 16, 10), mask=grad)
        d = ImageDraw.Draw(layer)
        max_w = OW - 120
        f_title = self.fonts['b54']
        if title and d.textlength(title, font=f_title) > max_w:
            f_title = self.fonts['b40']
        if title and d.textlength(title, font=f_title) > max_w:
            f_title = self.fonts['b34']
        y = int(OH * (0.76 if self.portrait else 0.796)) if y is None else y
        if title:
            tw = d.textlength(title, font=f_title)
            tx = (OW - tw) / 2 if self.portrait else 96
            d.text((tx, y), title, font=f_title, fill=(255, 248, 236, int(255 * alpha)))
        if sub:
            f_sub = self.fonts['r30']
            if d.textlength(sub, font=f_sub) > max_w:
                f_sub = self.fonts['b26']
            sw = d.textlength(sub, font=f_sub)
            sx = (OW - sw) / 2 if self.portrait else 98
            d.text((sx, y + 76), sub, font=f_sub, fill=(255, 236, 214, int(235 * alpha)))
        frame.paste(layer, (0, 0), layer)

    # -- coloring work --------------------------------------------------------------
    def pass_segments(self, region, key, roi):
        reg = self.regions[region]
        w = reg.weight(key)
        done = reg.done.get(key)
        if done is not None:
            w = w * ~done
        segs, zone = plan_strokes(w, roi, reg.angle + (8 if key.endswith('u') else 0), reg.band, self.rng)
        return segs, zone

    def mark_done(self, region, key, zone):
        reg = self.regions[region]
        reg.done[key] = zone if key not in reg.done else (reg.done[key] | zone)

    def apply_offscreen(self, region, key):
        segs, zone = self.pass_segments(region, key, None)
        reg = self.regions[region]
        pig = reg.pigment(key)
        p = PRESSURE.get(key, .5) * (.8 if region == 'background' else 1.25 if region == 'detail' else 1)
        for s in segs:
            self._stamp_points(reg, pig, s['pts'], s['pres'] * p)
        self.mark_done(region, key, zone)

    def _stamp_points(self, reg, pig, pts, pres):
        if len(pts) < 2:
            return
        dirs = np.gradient(pts, axis=0)
        nrm = np.maximum(np.hypot(dirs[:, 0], dirs[:, 1]), 1e-6)
        dirs = dirs / nrm[:, None]
        for (x, y), (dx, dy), pr in zip(pts, dirs, pres):
            if pr > .01:
                self.paper.stamp(x, y, dx, dy, pr, pig, reg.allowed)

    def build_timeline(self, sh, rec, t_start, t_end, view_fn):
        tl = Timeline()
        passes = sh.get('passes', [])
        if not sh.get('hand') or not passes:
            return tl, []
        dur = t_end - t_start
        planned = []
        for ps in passes:
            key = str(ps['tone']) + ('u' if ps.get('unify') else '')
            segs, zone = self.pass_segments(ps['region'], key, ps.get('roi'))
            self.mark_done(ps['region'], key, zone)   # reserved; strokes are stamped as time advances
            planned.append(dict(region=ps['region'], key=key, segs=segs, live=bool(ps.get('live')),
                                nat=natural_time(segs)))
        n_swaps = sum(1 for a, b in zip(planned, planned[1:]) if (a['region'], a['key'][0]) != (b['region'], b['key'][0]))
        entry, exitd, swap = .75, .7, .75
        window = dur - entry - exitd - swap * n_swaps - .35
        live = sum(p['nat'] for p in planned if p['live'])
        fast = sum(p['nat'] for p in planned if not p['live'])
        live_speed = max(1.0, live / (window * .5)) if live else 1.0
        rem = window - live / live_speed
        fast_speed = max(1.0, fast / max(.5, rem)) if fast else 1.0
        off_s = lambda: self.to_art((self.out_size[0] + 260, self.out_size[1] + 160), view_fn(t))
        t = t_start + .1
        first = next((p for p in planned if p['segs']), None)
        if first is None:
            return tl, planned
        reg0 = self.regions[first['region']]
        rgb = reg0.crayon_rgb(first['key'])
        t = tl.add_travel(t, off_s(), first['segs'][0]['pts'][0], entry, .9, rgb)
        cur = first['segs'][0]['pts'][0]
        prev = None
        for p in planned:
            if not p['segs']:
                continue
            reg = self.regions[p['region']]
            sp = live_speed if p['live'] else fast_speed
            new_rgb = reg.crayon_rgb(p['key'])
            if prev is not None and (prev['region'], prev['key'][0]) != (p['region'], p['key'][0]):
                out_pt = off_s()
                t = tl.add_travel(t, cur, out_pt, swap / 2, 1.0, rgb)
                self.clicks.append(t)
                rgb = new_rgb
                t = tl.add_travel(t, out_pt, p['segs'][0]['pts'][0], swap / 2, 1.0, rgb)
                cur = p['segs'][0]['pts'][0]
            for s in p['segs']:
                tt = travel_time(cur, s['pts'][0]) / sp
                if tt > 0:
                    t = tl.add_travel(t, cur, s['pts'][0], tt, min(1.0, .25 + tt * 3), rgb, sp)
                d = float(np.sum(STEP / s['speed'])) / LIVE_SPEED / sp
                t = tl.add_stroke(t, s, d, p['region'], p['key'], sp)
                tl.events[-1]['rgb'] = rgb
                cur = s['pts'][-1]
            prev = p
        tl.add_travel(t, cur, off_s(), exitd, .9, rgb)
        return tl, planned

    def advance(self, tl, ta, tb):
        """Stamp every stroke point whose timestamp falls in [ta, tb)."""
        for ev in tl.events:
            if ev['kind'] != 'stroke' or ev['t1'] < ta or ev['t0'] >= tb:
                continue
            i0, i1 = np.searchsorted(ev['ts'], [ta, tb])
            if i1 <= i0:
                continue
            reg = self.regions[ev['region']]
            pts = ev['pts']
            lo, hi = max(0, i0 - 1), min(len(pts), i1 + 1)
            dirs = np.gradient(pts[lo:hi], axis=0) if hi - lo > 1 else np.array([[1., 0.]])
            nrm = np.maximum(np.hypot(dirs[:, 0], dirs[:, 1]), 1e-6)
            dirs = dirs / nrm[:, None]
            pig = reg.pigment(ev['key'])
            p = PRESSURE.get(ev['key'], .5)
            for i in range(i0, i1):
                pr = ev['pres'][i] * p
                if pr > .01:
                    dx, dy = dirs[min(i - lo, len(dirs) - 1)]
                    self.paper.stamp(pts[i][0], pts[i][1], dx, dy, pr, pig, reg.allowed)
                    self.rub_events.append((float(ev['ts'][i]), ev['speed'], float(ev['pres'][i])))

    def pose(self, tl, t, dt):
        for ev in tl.events:
            if ev['t0'] <= t < ev['t1']:
                if ev['kind'] == 'travel':
                    u = (t - ev['t0']) / (ev['t1'] - ev['t0'])
                    p = ev['p0'] + (ev['p1'] - ev['p0']) * smooth(u)
                    return p, ev['lift'] * math.sin(math.pi * u) ** .7, ev['rgb'], ev['speed']
                i = int(np.searchsorted(ev['ts'], t))
                i = min(max(i, 0), len(ev['pts']) - 1)
                p = ev['pts'][i].copy()
                if ev['speed'] > 3:
                    j0 = int(np.searchsorted(ev['ts'], t - dt))
                    p = .5 * p + .5 * ev['pts'][max(0, j0):i + 1].mean(axis=0)
                return p, 0.0, ev['rgb'], ev['speed']
        return None

    # -- main ----------------------------------------------------------------------
    def run(self, out_mp4=None, frame_subset=None, still_dir=None):
        fps = self.fps
        shots = {int(s.get('id', i + 1)): s for i, s in enumerate(self.spec['shots'])}
        total = self.scene['frames']
        subset = set(frame_subset) if frame_subset is not None else None
        proc = None
        if out_mp4 is not None:
            cmd = [shutil.which('ffmpeg') or 'ffmpeg', '-nostdin', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                   '-s', f'{self.out_size[0]}x{self.out_size[1]}', '-r', str(fps), '-i', 'pipe:0', '-an', '-c:v', 'libx264', '-preset', 'medium',
                   '-crf', '17', '-pix_fmt', 'yuv420p', '-movie_timescale', '24000', str(out_mp4)]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        prev_last = None
        log = []
        for rec in self.scene['shots']:
            sh = shots[rec['id']]
            f0, f1 = rec['start_frame'], rec['end_frame_exclusive']
            t0, t1 = f0 / fps, f1 / fps
            for item in sh.get('before', []):
                self._before(item)
            view = sh.get('view', {})
            est_mode = view.get('mode') == 'establishing'
            teaser_mode = view.get('mode') == 'teaser'
            vf, vt = view.get('from'), view.get('to')
            end_wide = float(view.get('end_wide_sec', 0))
            move_end = t1 - end_wide

            def view_fn(t, vf=vf, vt=vt, t0=t0, move_end=move_end):
                if vf is None:
                    return (self.paper.base[0] / 2, self.paper.base[1] / 2, .5)
                u = smooth((t - t0) / max(.1, move_end - t0))
                return tuple(np.asarray(vf, float) + (np.asarray(vt, float) - vf) * u)

            tl, planned = self.build_timeline(sh, rec, t0, t1, view_fn)
            est_img = None
            if est_mode or end_wide:
                est_img = self.establishing(self.paper.base_image())
            teaser_img = None
            if teaser_mode:
                teaser_img = Image.open(self.proj / self.cfg['color_reference']).convert('RGB')
            hud = sh.get('hud', {})
            last_frame = None
            last_delta = 0.0
            for f in range(f0, f1):
                t = f / fps
                self.advance(tl, t - 1 / fps, t)
                if subset is not None and f not in subset and not (f == f1 - 1):
                    continue
                if teaser_mode:
                    z0, z1 = view.get('zoom', [1.0, 1.07])
                    focus = view.get('focus', [0.5, 0.55])
                    frame = self.cover_zoom(teaser_img, z0 + (z1 - z0) * smooth((t - t0) / max(.1, t1 - t0)), focus)
                    a = smooth((t - t0 - .25) / .45) * (1 - smooth((t - t1 + .65) / .45))
                    card = sh.get('title_card', {})
                    ov_path = card.get('overlay')
                    if ov_path and (self.proj / ov_path).is_file():
                        if a > 0:
                            ov = Image.open(self.proj / ov_path).convert('RGBA')
                            if ov.size != self.out_size:
                                ov = ov.resize(self.out_size, LAN)
                            if a < 0.999:
                                r_, g_, b_, al_ = ov.split()
                                al_ = al_.point(lambda v: int(v * a))
                                ov = Image.merge('RGBA', (r_, g_, b_, al_))
                            frame.paste(ov, (0, 0), ov)
                    else:
                        self.title_text(frame, card.get('title', self.spec.get('title_card', '')),
                                        card.get('subtitle', self.spec.get('subtitle_card', '')), a)
                elif est_mode:
                    z0, z1 = view.get('zoom', [1.0, 1.06])
                    frame = self.est_frame(est_img, z0 + (z1 - z0) * smooth((t - t0) / (t1 - t0)))
                    a = smooth((t - t0 - .8) / .8) * (1 - smooth((t - t1 + 1.2) / .8))
                    self.title_text(frame, self.spec.get('title_card', 'Belajar Mewarnai Ibu dan Anak'),
                                    self.spec.get('subtitle_card', 'Teknik gradasi crayon yang lembut'), a)
                else:
                    v = view_fn(t)
                    frame = self.topdown(v)
                    pose = self.pose(tl, t, 1 / fps)
                    if pose is not None:
                        p, lift, rgb, sp = pose
                        prevp = self.pose(tl, t - .13, 1 / fps)
                        delta = (p[0] - prevp[0][0]) if prevp is not None else 0.0
                        delta = float(np.clip(delta, -60, 60))
                        last_delta = .6 * last_delta + .4 * delta
                        self.draw_hand(frame, v, p, lift, rgb, t, last_delta)
                    in_hud = smooth((t - t0 - .3) / .5) * (1 - smooth((t - t1 + .5) / .4))
                    if 'palette' in hud and in_hud > 0:
                        key = None
                        if pose is not None:
                            ev = next((e for e in tl.events if e['t0'] <= t < e['t1'] and e['kind'] == 'stroke'), None)
                            key = ev['key'] if ev else None
                            if key is None:
                                prev_ev = [e for e in tl.events if e['kind'] == 'stroke' and e['t1'] <= t]
                                key = prev_ev[-1]['key'] if prev_ev else (planned[0]['key'] if planned else None)
                        self.palette_card(frame, hud['palette'], key, in_hud)
                    if 'palettes' in hud and in_hud > 0:
                        self.palettes_card(frame, hud['palettes'], in_hud)
                    if pose is not None and pose[3] > 1.6:
                        self.badge(frame, pose[3])
                    if end_wide and t >= move_end:
                        u = smooth((t - move_end) / .6)
                        wide = self.est_frame(est_img, 1.06 - .06 * smooth((t - move_end) / end_wide))
                        frame = Image.blend(frame, wide, u)
                        card = sh.get('end_card', {})
                        a = smooth((t - move_end - .6) / .7)
                        self.title_text(frame, card.get('title', ''), card.get('subtitle', ''), a)
                arr = (np.asarray(frame, np.float32) * self.vignette).astype(np.uint8)
                frame = Image.fromarray(arr)
                if prev_last is not None and f - f0 < DISSOLVE:
                    frame = Image.blend(prev_last, frame, (f - f0 + 1) / (DISSOLVE + 1))
                last_frame = frame
                if proc is not None:
                    proc.stdin.write(frame.tobytes())
                if still_dir is not None and (subset is None or f in subset):
                    frame.save(Path(still_dir) / f'{f + 1:04d}.png')
                if f % 96 == 0:
                    print(f'frame {f}/{total}', flush=True)
            # finish anything this shot reserved but did not reach on screen
            for ev in tl.events:
                if ev['kind'] == 'stroke':
                    self.advance(tl, t1, ev['t1'] + 1)
                    break
            self.advance(tl, t1, 1e9)
            for p in planned:
                self.apply_offscreen(p['region'], p['key'])
            prev_last = last_frame
            log.append(dict(shot=rec['id'], passes=[dict(region=p['region'], key=p['key'], live=p['live'],
                                                          natural_sec=round(p['nat'], 2)) for p in planned],
                            badge_speeds=sorted({round(e['speed'], 1) for e in tl.events if e['kind'] == 'stroke'})))
        if proc is not None:
            proc.stdin.close()
            assert proc.wait() == 0
        self.paper.flush()
        return log

    def _before(self, item):
        if item == 'all':
            for n, reg in self.regions.items():
                for key in reg.sequence:
                    self.apply_offscreen(n, key)
            return
        region, key = item.split(':')
        self.apply_offscreen(region, key)

    # -- audio ----------------------------------------------------------------------
    def build_audio(self, out_wav):
        mix, sr = sf.read(self.out / 'audio' / 'mix.wav', dtype='float64')
        if mix.ndim > 1:
            mix = mix.mean(axis=1)
        n = len(mix)
        rng = np.random.default_rng(87)
        noise = rng.standard_normal(n)

        def band(lo, hi, x=noise):
            return sosfilt(butter(2, [lo, hi], fs=sr, btype='bandpass', output='sos'), x)

        env = np.zeros(n)
        if self.rub_events:
            ev = np.array(self.rub_events)
            ev = ev[np.argsort(ev[:, 0])]
            idx = np.clip((ev[:, 0] * sr).astype(int), 0, n - 1)
            # density of stamped points per audio sample -> tip speed; cap so time-lapse is not harsh
            dens = np.bincount(idx, weights=ev[:, 2], minlength=n)
            win = int(.035 * sr)
            k = np.hanning(win * 2 + 1)
            k /= k.sum()
            env = np.convolve(dens, k, mode='same') * sr / (LIVE_SPEED / STEP)
            env = np.sqrt(np.clip(env, 0, 6) / 6) * .9
        texture = 1 + np.clip(band(25, 120) * 4, -.45, .45)
        rub = (band(220, 1000) * .16 + band(900, 4000) * .08 + band(4000, 7500) * .018) * texture * env
        for tc in self.clicks:
            i = int(tc * sr)
            m = np.arange(int(.05 * sr)) / sr
            if i + len(m) < n:
                rub[i:i + len(m)] += .03 * np.sin(2 * np.pi * 820 * m) * np.exp(-m * 120)
        room = band(80, 500) * .006
        sfx = rub + room
        sf.write(self.out / 'audio' / 'sfx_crayon.wav', sfx, sr)
        stereo = np.column_stack([mix + sfx * .95, mix + sfx * 1.05])
        peak = np.abs(stereo).max()
        if peak > .95:
            stereo *= .95 / peak
        sf.write(out_wav, stereo, sr)


def write_srt(scene, path):
    def stamp(s):
        ms = int(round(s * 1000))
        return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'
    out, k = [], 1
    for sh in scene['shots']:
        text = sh['text']
        parts, buf = [], ''
        for tok in text.replace('! ', '!|').replace('. ', '.|').replace('? ', '?|').split('|'):
            parts.append(tok.strip())
        total = sum(len(p) for p in parts)
        t = sh['voice_start']
        span = sh['voice_end'] - sh['voice_start']
        for p in parts:
            d = span * len(p) / total
            out.append(f'{k}\n{stamp(t)} --> {stamp(t + d)}\n{p}\n')
            t += d
            k += 1
    Path(path).write_text('\n'.join(out), encoding='utf-8')


def render_coloring_project(proj_dir, script_path, out_root, preview=False):
    out_root = Path(out_root)
    out_dir = out_root / 'output'
    out_dir.mkdir(parents=True, exist_ok=True)
    r = ColoringRenderer(proj_dir, script_path, out_root)
    scene = r.scene
    if preview:
        prev = out_root / 'preview'
        prev.mkdir(exist_ok=True)
        picks = []
        for q in scene['shots']:
            a, b = q['start_frame'], q['end_frame_exclusive']
            picks += [a + (b - a) // 4, a + (b - a) // 2, a + 3 * (b - a) // 4]
        r.run(frame_subset=picks, still_dir=prev)
        from engine.produce import make_sheet
        make_sheet(prev, out_root / 'preview_storyboard.jpg', cols=3)
        print(f"PREVIEW_SHEET_READY: {out_root / 'preview_storyboard.jpg'}")
        return out_root / 'preview_storyboard.jpg'
    video = out_dir / 'video_only.mp4'
    log = r.run(out_mp4=video)
    (out_root / 'render_log.json').write_text(json.dumps(log, indent=2), encoding='utf-8')
    r.paper.base_image().save(out_root / 'final_artwork.png')
    wav = out_root / 'audio' / 'final_mix.wav'
    r.build_audio(wav)
    srt = out_dir / 'short_1080p.srt'
    write_srt(scene, srt)
    ffmpeg = shutil.which('ffmpeg') or 'ffmpeg'
    meas = subprocess.run([ffmpeg, '-nostdin', '-hide_banner', '-i', str(wav), '-af',
                           'loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'],
                          capture_output=True, text=True).stderr
    j = json.loads(meas[meas.rfind('{'):meas.rfind('}') + 1])
    ln = (f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
          f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    mp4 = out_dir / 'short_1080p.mp4'
    subprocess.check_call([ffmpeg, '-nostdin', '-y', '-v', 'error', '-i', str(video), '-i', str(wav), '-i', str(srt),
                           '-map', '0:v:0', '-map', '1:a:0', '-map', '2:s:0', '-c:v', 'copy', '-af', ln + ',aresample=48000',
                           '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', '-c:s', 'mov_text',
                           '-metadata:s:s:0', 'language=ind', '-movflags', '+faststart', str(mp4)])
    return mp4
