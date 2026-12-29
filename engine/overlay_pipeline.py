"""Reusable documentary badge, animated lower-third, and motion-graphics infographic pipeline."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import json


def _find_font(bold=True, size=24):
    candidates = (
        [
            '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
            r'C:\Windows\Fonts\arialbd.ttf',
        ]
        if bold
        else [
            '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
            r'C:\Windows\Fonts\arial.ttf',
        ]
    )
    for c in candidates:
        if Path(c).is_file():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _draw_person_icon(draw, cx, cy, s, color):
    """Draw a clean vector-style human silhouette icon."""
    draw.ellipse([cx - 6 * s, cy - 18 * s, cx + 6 * s, cy - 6 * s], fill=color)
    draw.rounded_rectangle([cx - 10 * s, cy - 4 * s, cx + 10 * s, cy + 16 * s], radius=round(5 * s), fill=color)


def _draw_infographic(draw, w, h, sc, info, progress):
    p = _ease(min(1.0, progress / 0.45))
    kind = info.get('kind')

    if kind == 'dimension_bar':
        # Garis ukur horizontal modern dengan animasi memanjang di atas kapal
        y = round(108 * sc)
        x_mid = w // 2
        half_span = round(460 * sc * p)
        if half_span > 16:
            x0, x1 = x_mid - half_span, x_mid + half_span
            draw.line([(x0, y), (x1, y)], fill=(224, 179, 84, 245), width=max(2, round(4 * sc)))
            for vx in (x0, x1):
                draw.line([(vx, y - round(12 * sc)), (vx, y + round(12 * sc))], fill=(224, 179, 84, 255), width=max(2, round(3 * sc)))
            lbl = info.get('label', '364 METER')
            f_big = _find_font(True, max(18, round(28 * sc)))
            bb = draw.textbbox((0, 0), lbl, font=f_big)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            px, py = round(18 * sc), round(8 * sc)
            draw.rounded_rectangle(
                [x_mid - tw // 2 - px, y - th // 2 - py, x_mid + tw // 2 + px, y + th // 2 + py],
                radius=round(6 * sc), fill=(11, 37, 69, 230), outline=(224, 179, 84, 240), width=max(1, round(2 * sc))
            )
            draw.text((x_mid - tw // 2, y - th // 2 - round(3 * sc)), lbl, font=f_big, fill=(248, 250, 252, 255))

    elif kind == 'deck_diagram':
        # Panel diagram 20 dek (18 tamu + 2 teknis) di sisi kanan layar
        pw, ph = round(310 * sc), round(450 * sc)
        x0 = w - pw - round(32 * sc)
        y0 = round(84 * sc)
        draw.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=round(10 * sc), fill=(11, 37, 69, 222), outline=(224, 179, 84, 210), width=max(1, round(2 * sc)))
        f_h = _find_font(True, max(14, round(19 * sc)))
        f_s = _find_font(False, max(11, round(14 * sc)))
        draw.text((x0 + round(18 * sc), y0 + round(16 * sc)), "STRUKTUR 20 DEK", font=f_h, fill=(248, 250, 252, 255))
        draw.text((x0 + round(18 * sc), y0 + round(42 * sc)), "18 Dek Penumpang · 2 Dek Teknis", font=f_s, fill=(224, 179, 84, 245))

        lit_count = round(20 * min(1.0, progress / 0.65))
        bar_w = pw - round(36 * sc)
        bar_h = round(11 * sc)
        gap = round(16 * sc)
        base_y = y0 + ph - round(32 * sc)
        for d in range(20):
            by = base_y - d * gap
            is_lit = d < lit_count
            is_guest = d >= 2
            col = (224, 179, 84, 245) if (is_lit and is_guest) else (72, 149, 239, 235) if is_lit else (30, 58, 95, 160)
            draw.rounded_rectangle([x0 + round(18 * sc), by - bar_h, x0 + round(18 * sc) + bar_w, by], radius=round(3 * sc), fill=col)

    elif kind == 'stat_card':
        # Kartu statistik animasi count-up untuk penumpang/kru
        cw, ch = round(540 * sc), round(210 * sc)
        x0 = (w - cw) // 2 if info.get('center') else round(42 * sc)
        y0 = (h - ch) // 2 - round(20 * sc) if info.get('center') else round(84 * sc)
        draw.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=round(12 * sc), fill=(11, 37, 69, 232), outline=(224, 179, 84, 230), width=max(1, round(2 * sc)))
        for idx, item in enumerate(info.get('items', [])[:2]):
            ix = x0 + round((42 + idx * 255) * sc)
            _draw_person_icon(draw, ix + round(20 * sc), y0 + round(72 * sc), sc * 1.35, (224, 179, 84, 255))
            val = round(item['value'] * p)
            val_str = f"{val:,}".replace(',', '.')
            f_num = _find_font(True, max(24, round(38 * sc)))
            f_lbl = _find_font(False, max(13, round(17 * sc)))
            draw.text((ix + round(52 * sc), y0 + round(42 * sc)), val_str, font=f_num, fill=(248, 250, 252, 255))
            draw.text((ix, y0 + round(116 * sc)), item['label'], font=f_lbl, fill=(224, 179, 84, 245))
            if item.get('sub'):
                draw.text((ix, y0 + round(144 * sc)), item['sub'], font=f_lbl, fill=(203, 213, 225, 235))

    elif kind == 'neighborhoods_grid':
        cw, ch = round(840 * sc), round(380 * sc)
        x0, y0 = (w - cw) // 2, (h - ch) // 2 - round(15 * sc)
        draw.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=round(14 * sc), fill=(11, 37, 69, 232), outline=(224, 179, 84, 230), width=max(1, round(2 * sc)))
        f_h = _find_font(True, max(18, round(26 * sc)))
        f_item = _find_font(True, max(14, round(19 * sc)))
        draw.text((x0 + round(32 * sc), y0 + round(24 * sc)), "8 KAWASAN UTAMA (NEIGHBORHOODS)", font=f_h, fill=(248, 250, 252, 255))
        names = info.get('items', ["Central Park", "Surfside", "Chill Island", "Thrill Island", "AquaDome", "Royal Promenade", "The Hideaway", "Suite Neighborhood"])
        show_n = max(1, round(len(names) * p))
        for idx, nm in enumerate(names[:show_n]):
            col_i, row_i = idx % 2, idx // 2
            bx = x0 + round((32 + col_i * 400) * sc)
            by = y0 + round((82 + row_i * 68) * sc)
            draw.rounded_rectangle([bx, by, bx + round(370 * sc), by + round(52 * sc)], radius=round(8 * sc), fill=(24, 58, 102, 230), outline=(224, 179, 84, 180), width=1)
            draw.text((bx + round(18 * sc), by + round(14 * sc)), f"0{idx+1}  {nm}", font=f_item, fill=(248, 250, 252, 255))

    elif kind == 'chapter_end':
        cw, ch = round(820 * sc), round(220 * sc)
        x0, y0 = (w - cw) // 2, (h - ch) // 2
        draw.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=round(14 * sc), fill=(11, 37, 69, 228), outline=(224, 179, 84, 240), width=max(2, round(2 * sc)))
        f_sub = _find_font(False, max(14, round(18 * sc)))
        f_big = _find_font(True, max(22, round(32 * sc)))
        draw.text((x0 + round(44 * sc), y0 + round(48 * sc)), info.get('kicker', 'SELANJUTNYA'), font=f_sub, fill=(224, 179, 84, 255))
        draw.text((x0 + round(44 * sc), y0 + round(84 * sc)), info.get('title', 'BAB 2 — Delapan Dunia dalam Satu Kapal'), font=f_big, fill=(248, 250, 252, 255))
        draw.text((x0 + round(44 * sc), y0 + round(142 * sc)), info.get('sub', 'Icon of the Seas — Royal Caribbean International'), font=f_sub, fill=(203, 213, 225, 240))


def _render_one(args):
    png_path, badge_txt, lt, info, progress = args
    if not badge_txt and not lt and not info:
        return
    with Image.open(png_path) as im:
        im = im.convert('RGBA')
        w, h = im.size
        sc = h / 720.0
        overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        if info:
            _draw_infographic(draw, w, h, sc, info, progress)

        if badge_txt:
            f_badge = _find_font(True, max(14, round(17 * sc)))
            bbox = draw.textbbox((0, 0), badge_txt, font=f_badge)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            px, py = round(14 * sc), round(7 * sc)
            bx1 = w - round(24 * sc)
            bx0 = bx1 - tw - px * 2
            by0 = round(20 * sc)
            by1 = by0 + th + py * 2
            draw.rounded_rectangle([bx0, by0, bx1, by1], radius=round(6 * sc),
                                   fill=(11, 37, 69, 200), outline=(224, 179, 84, 210), width=max(1, round(1.5 * sc)))
            draw.text((bx0 + px, by0 + py - round(2 * sc)), badge_txt, font=f_badge, fill=(248, 250, 252, 245))

        if lt:
            title, sub = lt[0], lt[1] if len(lt) > 1 else ''
            f_title = _find_font(True, max(16, round(24 * sc)))
            f_sub = _find_font(False, max(12, round(16 * sc)))
            b1 = draw.textbbox((0, 0), title, font=f_title)
            b2 = draw.textbbox((0, 0), sub, font=f_sub) if sub else (0, 0, 0, 0)
            box_w = max(b1[2] - b1[0], b2[2] - b2[0]) + round(44 * sc)
            box_h = round((74 if sub else 48) * sc)
            x0, y1 = round(32 * sc), h - round(32 * sc)
            y0 = y1 - box_h
            draw.rectangle([x0, y0, x0 + box_w, y1], fill=(11, 37, 69, 215))
            draw.rectangle([x0, y0, x0 + round(6 * sc), y1], fill=(224, 179, 84, 255))
            draw.text((x0 + round(20 * sc), y0 + round(12 * sc)), title, font=f_title, fill=(248, 250, 252, 255))
            if sub:
                draw.text((x0 + round(20 * sc), y0 + round(43 * sc)), sub, font=f_sub, fill=(224, 179, 84, 245))

        Image.alpha_composite(im, overlay).convert('RGB').save(png_path, 'PNG', optimize=False)


def apply_overlays(frames_dir: Path, script_path: Path, scene_path: Path):
    spec = json.loads(script_path.read_text(encoding='utf-8'))
    scene = json.loads(scene_path.read_text(encoding='utf-8'))
    badge = spec.get('badge', '')
    shot_map = {int(sh.get('id', i + 1)): sh for i, sh in enumerate(spec['shots'])}
    shots = scene['shots']

    tasks = []
    for p in sorted(frames_dir.glob('*.png')):
        f_idx = int(p.stem) - 1
        rec = next(q for q in shots if q['start_frame'] <= f_idx < q['end_frame_exclusive'])
        sid = rec['id']
        progress = (f_idx - rec['start_frame']) / max(1, (rec['end_frame_exclusive'] - rec['start_frame'] - 1))
        sh = shot_map.get(sid, {})
        tasks.append((str(p), sh.get('badge', badge), sh.get('lower_third'), sh.get('infographic'), progress))

    with ProcessPoolExecutor(max_workers=8) as ex:
        list(ex.map(_render_one, tasks))
    print(f'OVERLAY_OK: {len(tasks)} frames')
