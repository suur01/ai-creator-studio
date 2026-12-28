"""Reusable documentary badge and lower-third graphic overlay pipeline."""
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


def _render_one(args):
    png_path, badge_txt, lt = args
    if not badge_txt and not lt:
        return
    with Image.open(png_path) as im:
        im = im.convert('RGBA')
        w, h = im.size
        sc = h / 720.0
        overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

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
        sid = next(q['id'] for q in shots if q['start_frame'] <= f_idx < q['end_frame_exclusive'])
        sh = shot_map.get(sid, {})
        b_txt = sh.get('badge', badge)
        lt = sh.get('lower_third')
        tasks.append((str(p), b_txt, lt))

    with ProcessPoolExecutor(max_workers=8) as ex:
        list(ex.map(_render_one, tasks))
    print(f'OVERLAY_OK: {len(tasks)} frames')
