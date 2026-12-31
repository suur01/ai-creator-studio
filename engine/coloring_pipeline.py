"""Reusable crayon-gradation coloring animation pipeline (contour zig-zag strokes + synchronized hand)."""
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


def _hex_rgb(code: str) -> np.ndarray:
    h = code.lstrip('#')
    return np.array([int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)], dtype=np.float32)


def _smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def tint_crayon_hand(hand_rgba: Image.Image, target_hex: str, base_hex: str = 'df6185') -> Image.Image:
    """Recolor only the pink/rose crayon stick in the hand sprite while preserving skin tones."""
    im = hand_rgba.convert('RGBA')
    arr = np.array(im, dtype=np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    # Isolate magenta-rose crayon pixels (high R, lower G, moderate B)
    mask = np.clip((b - g + 3.0) / 18.0, 0.0, 1.0) * np.clip((r - g - 45.0) / 45.0, 0.0, 1.0)
    src_col = _hex_rgb(base_hex)
    dst_col = _hex_rgb(target_hex)
    ratio = np.where(src_col > 1.0, dst_col / src_col, 1.0)
    arr[:, :, :3] = np.clip(arr[:, :, :3] * (1.0 + mask[:, :, None] * (ratio - 1.0)), 0.0, 255.0)
    return Image.fromarray(arr.astype(np.uint8), 'RGBA')


def build_zigzag_stroke_path(
    mask_bool: np.ndarray,
    roi: tuple[int, int, int, int],
    n_sweeps: int = 16,
    step_px: float = 5.0,
    angle_deg: float = -22.0,
    seed: int = 42,
) -> list[tuple[float, float]]:
    """Generate a continuous diagonal zig-zag crayon stroke path strictly inside a mask ROI."""
    x0, y0, x1, y1 = roi
    h, w = mask_bool.shape
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(w, x1), min(h, y1)
    if x1 <= x0 or y1 <= y0:
        return []

    rng = np.random.default_rng(seed)
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    half_diag = 0.6 * math.hypot(x1 - x0, y1 - y0)

    pts: list[tuple[float, float]] = []
    u_vals = np.linspace(-half_diag, half_diag, n_sweeps)
    v_samples = np.arange(-half_diag, half_diag, max(2.0, step_px))

    for s_idx, u in enumerate(u_vals):
        vs = v_samples if (s_idx % 2 == 0) else v_samples[::-1]
        for v in vs:
            px = cx + u * ca - v * sa + float(rng.normal(0.0, 0.8))
            py = cy + u * sa + v * ca + float(rng.normal(0.0, 0.8))
            ix, iy = int(round(px)), int(round(py))
            if x0 <= ix < x1 and y0 <= iy < y1 and mask_bool[iy, ix]:
                pts.append((px, py))
    return pts


class CrayonCanvas:
    """Simulated waxy crayon-on-tooth-paper canvas with real stroke accumulation."""

    def __init__(self, lineart_path: Path, color_ref_path: Path, mask_path: Path, work_size: tuple[int, int] = (1200, 1560), seed: int = 108):
        self.w, self.h = work_size
        rng = np.random.default_rng(seed)
        self.line = Image.open(lineart_path).convert('RGB').resize(work_size, Image.Resampling.LANCZOS)
        self.ref = Image.open(color_ref_path).convert('RGB').resize(work_size, Image.Resampling.LANCZOS)
        m_im = Image.open(mask_path).convert('L').resize(work_size, Image.Resampling.NEAREST)
        self.mask = np.asarray(m_im) > 180

        self.line_arr = np.asarray(self.line, dtype=np.float32)
        self.ref_arr = np.asarray(self.ref, dtype=np.float32)
        # Paper tooth & rich oil-pastel wax grain
        grain = rng.normal(0.0, 2.8, (self.h, self.w)).astype(np.float32)
        self.tooth = np.clip(rng.uniform(0.55, 1.25, (self.h, self.w)).astype(np.float32), 0.35, 1.25)
        self.tooth[grain > 3.2] *= 0.45
        self.grain = grain

        base = np.clip(self.line_arr + grain[:, :, None] * 0.25, 0.0, 255.0)
        self.buf = base.copy()
        self.ink_alpha = np.clip((210.0 - self.line_arr.min(axis=2)) / 180.0, 0.0, 1.0)

    def apply_stroke(self, x: float, y: float, hex_color: str, pressure: float = 0.85, radius: float = 20.0, ref_blend: float = 0.0):
        """Stamp one rich oil-pastel crayon stroke footprint at (x, y) strictly inside the region mask."""
        r_i = int(math.ceil(radius * 1.35))
        x0, x1 = max(0, int(round(x)) - r_i), min(self.w, int(round(x)) + r_i + 1)
        y0, y1 = max(0, int(round(y)) - r_i), min(self.h, int(round(y)) + r_i + 1)
        if x1 <= x0 or y1 <= y0:
            return

        yy, xx = np.ogrid[y0:y1, x0:x1]
        dist2 = ((xx - x) / radius) ** 2 + ((yy - y) / (radius * 0.72)) ** 2
        falloff = np.clip(1.0 - dist2, 0.0, 1.0) ** 0.95
        m_sub = self.mask[y0:y1, x0:x1]
        op = np.clip(falloff * pressure * self.tooth[y0:y1, x0:x1] * m_sub * 0.42, 0.0, 0.88)
        if not np.any(op > 0.002):
            return

        col = _hex_rgb(hex_color)[None, None, :]
        target_col = col * (1.0 - ref_blend) + self.ref_arr[y0:y1, x0:x1] * ref_blend if ref_blend > 0 else col
        pigment = np.clip(target_col + self.grain[y0:y1, x0:x1, None] * 1.2, 0.0, 255.0)
        ink = self.ink_alpha[y0:y1, x0:x1, None]
        pigment = pigment * (1.0 - ink * 0.92) + self.line_arr[y0:y1, x0:x1] * (ink * 0.92)

        cur = self.buf[y0:y1, x0:x1]
        self.buf[y0:y1, x0:x1] = cur + (pigment - cur) * op[:, :, None]

    def to_image(self) -> Image.Image:
        return Image.fromarray(np.clip(np.rint(self.buf), 0, 255).astype(np.uint8), 'RGB')


def compose_desk_frame(
    canvas_img: Image.Image,
    hand_sprite: Image.Image | None,
    hand_tip_canvas: tuple[float, float] | None,
    hand_lift: float = 0.0,
    hand_tilt_deg: float = 0.0,
    crop_box_norm: tuple[float, float, float, float] = (0.02, 0.25, 0.72, 0.90),
    out_size: tuple[int, int] = (1280, 720),
    case_img: Image.Image | None = None,
    badge_text: str | None = None,
    active_swatch_hex: str | None = None,
    swatches: list[tuple[str, str]] | None = None,
) -> Image.Image:
    """Render one 16:9 frame with warm desk, paper shadow, zoomed artwork, synchronized hand, and swatch HUD."""
    ow, oh = out_size
    frame = Image.new('RGB', (ow, oh), (174, 126, 82))
    draw = ImageDraw.Draw(frame)

    # Subtle warm wood grain stripes
    for yy in range(0, oh, 3):
        delta = int(6 * math.sin(yy * 0.07) + 4 * math.cos(yy * 0.019))
        draw.line([(0, yy), (ow, yy)], fill=(174 + delta, 126 + delta // 2, 82 + delta // 3), width=3)

    # Crop artwork region and place on crisp paper sheet with soft drop shadow
    cw, ch = canvas_img.size
    nx0, ny0, nx1, ny1 = crop_box_norm
    src_crop = canvas_img.crop((round(nx0 * cw), round(ny0 * ch), round(nx1 * cw), round(ny1 * ch)))
    margin_y = int(oh * 0.04)
    paper_h = oh - 2 * margin_y
    paper_w = min(int(ow * 0.72), int(round(paper_h * src_crop.width / max(1, src_crop.height))))
    paper_x = int(ow * 0.24)
    paper_y = (oh - paper_h) // 2

    # Soft shadow under paper
    sh_layer = Image.new('RGBA', (ow, oh), (0, 0, 0, 0))
    sh_draw = ImageDraw.Draw(sh_layer)
    sh_draw.rounded_rectangle([paper_x + 10, paper_y + 12, paper_x + paper_w + 10, paper_y + paper_h + 12], radius=8, fill=(38, 22, 12, 95))
    sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(10))
    frame_rgba = Image.alpha_composite(frame.convert('RGBA'), sh_layer)

    art_resized = src_crop.resize((paper_w, paper_h), Image.Resampling.LANCZOS)
    frame_rgba.paste(art_resized, (paper_x, paper_y))

    # Optional Joyko case on the top-left desk area
    if case_img is not None:
        cw_target = int(ow * 0.175)
        ch_target = int(round(cw_target * case_img.height / max(1, case_img.width)))
        cx = int(ow * 0.025)
        cy = int(oh * 0.06)
        c_sh = Image.new('RGBA', (ow, oh), (0, 0, 0, 0))
        ImageDraw.Draw(c_sh).rounded_rectangle([cx + 6, cy + 8, cx + cw_target + 6, cy + ch_target + 8], radius=6, fill=(35, 20, 10, 85))
        c_sh = c_sh.filter(ImageFilter.GaussianBlur(6))
        frame_rgba = Image.alpha_composite(frame_rgba, c_sh)
        frame_rgba.paste(case_img.resize((cw_target, ch_target), Image.Resampling.LANCZOS), (cx, cy))

    # Synchronized hand + crayon tip locked to active canvas coordinate (macro close-up, wrist off-screen right)
    if hand_sprite is not None and hand_tip_canvas is not None:
        hx_norm = (hand_tip_canvas[0] / cw - nx0) / max(1e-5, (nx1 - nx0))
        hy_norm = (hand_tip_canvas[1] / ch - ny0) / max(1e-5, (ny1 - ny0))
        tip_screen_x = paper_x + hx_norm * paper_w + 75.0 * hand_lift
        tip_screen_y = paper_y + hy_norm * paper_h - 50.0 * hand_lift

        scale_h = oh * 0.68
        hw = int(round(hand_sprite.width * (scale_h / hand_sprite.height)))
        hh = int(round(scale_h))
        hs = hand_sprite.resize((hw, hh), Image.Resampling.LANCZOS)
        anchor_x, anchor_y = hw * 0.265, hh * 0.722
        if abs(hand_tilt_deg) > 0.05:
            hs = hs.rotate(hand_tilt_deg, resample=Image.Resampling.BICUBIC, expand=False, center=(anchor_x, anchor_y))

        px = int(round(tip_screen_x - anchor_x))
        py = int(round(tip_screen_y - anchor_y))
        hand_sh = Image.new('RGBA', hs.size, (40, 20, 12, 0))
        hand_sh.putalpha(hs.getchannel('A').filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.28)))
        sh_layer_h = Image.new('RGBA', (ow, oh), (0, 0, 0, 0))
        sh_layer_h.paste(hand_sh, (px + 4, py + 7 + round(20 * hand_lift)))
        frame_rgba = Image.alpha_composite(frame_rgba, sh_layer_h)

        layer = Image.new('RGBA', (ow, oh), (0, 0, 0, 0))
        layer.paste(hs, (px, py))
        frame_rgba = Image.alpha_composite(frame_rgba, layer)

    # Clean HUD swatch card on right side
    if swatches or badge_text:
        hud = ImageDraw.Draw(frame_rgba)
        try:
            font_b = ImageFont.truetype('/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf', max(16, int(oh * 0.025)))
            font_s = ImageFont.truetype('/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf', max(13, int(oh * 0.020)))
        except OSError:
            font_b = ImageFont.load_default()
            font_s = font_b
        card_x = int(ow * 0.025)
        card_y = int(oh * 0.26)
        card_w = int(ow * 0.175)
        card_h = int(oh * 0.28)
        hud.rounded_rectangle([card_x, card_y, card_x + card_w, card_y + card_h], radius=12, fill=(24, 28, 38, 210), outline=(218, 178, 96, 180), width=2)
        if badge_text:
            hud.text((card_x + 14, card_y + 12), badge_text, fill=(245, 240, 225, 255), font=font_b)
        if swatches:
            sy = card_y + 48
            for label, hx in swatches:
                is_active = (active_swatch_hex or '').lower() == hx.lower()
                col = tuple(int(hx.lstrip('#')[i:i+2], 16) for i in (0, 2, 4)) + (255,)
                outline = (255, 225, 130, 255) if is_active else (180, 180, 180, 120)
                hud.rounded_rectangle([card_x + 14, sy, card_x + 42, sy + 24], radius=6, fill=col, outline=outline, width=2 if is_active else 1)
                hud.text((card_x + 52, sy + 3), label, fill=(255, 235, 160, 255) if is_active else (210, 215, 225, 220), font=font_s)
                sy += 36

    return frame_rgba.convert('RGB')
