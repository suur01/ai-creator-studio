"""2.5D cinematic camera motion (pan/zoom/tilt), grid cropping, video clip frames, color grading, and cross-dissolve pipeline."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image, ImageEnhance, ImageFilter
import json
import shutil
import subprocess
import tempfile
import numpy as np


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _apply_grade(im: Image.Image, grade: str, blur_bg: bool) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(1.06)
    im = ImageEnhance.Color(im).enhance(0.97)
    if grade == 'golden_hour':
        arr = np.asarray(im, dtype=np.float32)
        arr[..., 0] = np.clip(arr[..., 0] * 1.12 + 10.0, 0, 255)
        arr[..., 1] = np.clip(arr[..., 1] * 0.99 + 4.0, 0, 255)
        arr[..., 2] = np.clip(arr[..., 2] * 0.80, 0, 255)
        im = Image.fromarray(arr.astype(np.uint8), 'RGB')
    elif grade == 'deep_blue':
        arr = np.asarray(im, dtype=np.float32)
        arr[..., 0] = np.clip(arr[..., 0] * 0.90, 0, 255)
        arr[..., 1] = np.clip(arr[..., 1] * 0.97, 0, 255)
        arr[..., 2] = np.clip(arr[..., 2] * 1.08 + 6.0, 0, 255)
        im = Image.fromarray(arr.astype(np.uint8), 'RGB')
    if blur_bg:
        im = im.filter(ImageFilter.GaussianBlur(radius=6))
        im = ImageEnhance.Brightness(im).enhance(0.55)
    return im


def split_storyboard_grid(
    grid_path: Path,
    out_dir: Path,
    rows: int = 2,
    cols: int = 2,
    prefix: str = 'scene',
    target_size: tuple[int, int] | None = (1920, 1080),
) -> list[Path]:
    """Crop a storyboard grid (e.g., 2x2 or 3x2) into individual upscaled panel PNGs."""
    out_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    with Image.open(grid_path) as im:
        im = im.convert('RGB')
        w, h = im.size
        pw, ph = w / cols, h / rows
        idx = 1
        for r in range(rows):
            for c in range(cols):
                panel = im.crop((round(c * pw), round(r * ph), round((c + 1) * pw), round((r + 1) * ph)))
                if target_size:
                    panel = panel.resize(target_size, Image.Resampling.LANCZOS)
                out_p = out_dir / f'{prefix}_{idx:02d}.png'
                panel.save(out_p, 'PNG', optimize=False)
                saved.append(out_p)
                idx += 1
    return saved


def _render_motion_frame(args):
    src_path, dst_path, w_out, h_out, motion, grade, blur_bg, grid, t = args
    u = _ease(t)
    with Image.open(src_path) as im:
        im = im.convert('RGB')
        if grid:
            rows = int(grid.get('rows', 2))
            cols = int(grid.get('cols', 2))
            g_idx = int(grid.get('index', 0))
            gw, gh = im.size
            pw, ph = gw / cols, gh / rows
            r, c = divmod(g_idx, cols)
            im = im.crop((round(c * pw), round(r * ph), round((c + 1) * pw), round((r + 1) * ph)))
        im = _apply_grade(im, grade, blur_bg)
        sw, sh = im.size
        target_ar = w_out / h_out
        if sw / sh > target_ar:
            base_h, base_w = sh, sh * target_ar
        else:
            base_w, base_h = sw, sw / target_ar

        if motion == 'push_in':
            zoom, cx, cy = 1.0 + 0.09 * u, sw * 0.5, sh * 0.5
        elif motion == 'pull_back':
            zoom, cx, cy = 1.09 - 0.09 * u, sw * 0.5, sh * 0.5
        elif motion == 'pan_right':
            zoom, cx, cy = 1.08, sw * (0.465 + 0.07 * u), sh * 0.5
        elif motion == 'pan_left':
            zoom, cx, cy = 1.08, sw * (0.535 - 0.07 * u), sh * 0.5
        elif motion == 'tilt_up':
            zoom, cx, cy = 1.08, sw * 0.5, sh * (0.535 - 0.07 * u)
        else:
            zoom, cx, cy = 1.0 + 0.07 * u, sw * 0.5, sh * 0.5

        cw, ch = base_w / zoom, base_h / zoom
        x0 = max(0.0, min(sw - cw, cx - cw * 0.5))
        y0 = max(0.0, min(sh - ch, cy - ch * 0.5))
        im.crop((x0, y0, x0 + cw, y0 + ch)).resize((w_out, h_out), Image.Resampling.LANCZOS).save(dst_path, 'PNG', optimize=False)


def apply_cross_dissolves(frames_dir: Path, scene_path: Path, dissolve_frames: int = 8):
    """Apply subtle cross-dissolves at shot boundaries safely without read/write race conditions."""
    scene = json.loads(scene_path.read_text(encoding='utf-8'))
    shots = scene['shots']
    total_written = 0
    for i in range(len(shots) - 1):
        end_f = shots[i]['end_frame_exclusive']
        if end_f - dissolve_frames < shots[i]['start_frame'] or end_f + dissolve_frames >= shots[i + 1]['end_frame_exclusive']:
            continue
        src_a_path = frames_dir / f'{max(1, end_f - dissolve_frames):04d}.png'
        src_b_path = frames_dir / f'{min(scene["frames"], end_f + 1):04d}.png'
        if not (src_a_path.is_file() and src_b_path.is_file()):
            continue
        with Image.open(src_a_path) as fa, Image.open(src_b_path) as fb:
            ia = fa.convert('RGB')
            ib = fb.convert('RGB')
        for k in range(dissolve_frames):
            f_idx = end_f - dissolve_frames // 2 + k
            dst = frames_dir / f'{f_idx + 1:04d}.png'
            alpha = (k + 1) / (dissolve_frames + 1)
            Image.blend(ia, ib, alpha).save(dst, 'PNG', optimize=False)
            total_written += 1
    print(f'DISSOLVE_OK: {total_written} boundary frames')


def render_illustrated_frames(proj_dir: Path, out_dir: Path, script_path: Path, scene_path: Path, res_mode='720p', frame_subset=None):
    spec = json.loads(script_path.read_text(encoding='utf-8'))
    scene = json.loads(scene_path.read_text(encoding='utf-8'))
    w_out, h_out = (1920, 1080) if res_mode == '1080p' else (1280, 720)
    shot_map = {int(sh.get('id', i + 1)): sh for i, sh in enumerate(spec['shots'])}

    tasks = []
    subset_set = set(frame_subset) if frame_subset is not None else None
    written = 0
    for rec in scene['shots']:
        sid = rec['id']
        sh = shot_map.get(sid, {})
        img_rel = sh.get('asset_file') or sh.get('image')
        if not img_rel:
            continue
        src = Path(img_rel) if Path(img_rel).is_absolute() else (proj_dir / img_rel)
        if not src.is_file():
            raise FileNotFoundError(f'Gambar ilustrasi tidak ditemukan: {src}')
        motion = sh.get('camera_motion') or sh.get('motion', 'push_in')
        grade = sh.get('grade', 'daylight')
        blur_bg = bool(sh.get('blur_bg', False))
        grid = sh.get('grid')
        sf, ef = rec['start_frame'], rec['end_frame_exclusive']
        for f in range(sf, ef):
            if subset_set is not None and f not in subset_set:
                continue
            t = (f - sf) / max(1, (ef - sf - 1))
            tasks.append((str(src), str(out_dir / f'{f+1:04d}.png'), w_out, h_out, motion, grade, blur_bg, grid, t))

    if tasks:
        with ProcessPoolExecutor(max_workers=8) as ex:
            list(ex.map(_render_motion_frame, tasks))
    print(f'ILLUSTRATION_OK: {len(tasks)} frames')
    return len(tasks)


def render_video_clip_frames(proj_dir: Path, out_dir: Path, script_path: Path, scene_path: Path, res_mode='720p', frame_subset=None):
    """Extract, scale-crop, and optionally color-grade frames for shots backed by video_file (I2V or footage)."""
    spec = json.loads(script_path.read_text(encoding='utf-8'))
    scene = json.loads(scene_path.read_text(encoding='utf-8'))
    fps = int(scene.get('fps', 24))
    w_out, h_out = (1920, 1080) if res_mode == '1080p' else (1280, 720)
    shot_map = {int(sh.get('id', i + 1)): sh for i, sh in enumerate(spec['shots'])}
    subset_set = set(frame_subset) if frame_subset is not None else None
    ffmpeg = shutil.which('ffmpeg') or 'ffmpeg'

    written = 0
    for rec in scene['shots']:
        sid = rec['id']
        sh = shot_map.get(sid, {})
        vid_rel = sh.get('video_file')
        if not vid_rel:
            continue
        src = Path(vid_rel) if Path(vid_rel).is_absolute() else (proj_dir / vid_rel)
        if not src.is_file():
            raise FileNotFoundError(f'Klip video tidak ditemukan: {src}')
        sf, ef = rec['start_frame'], rec['end_frame_exclusive']
        n_shot = ef - sf
        if n_shot <= 0:
            continue
        grade = sh.get('grade', 'none')
        blur_bg = bool(sh.get('blur_bg', False))
        loop_clip = bool(sh.get('loop', False))
        vf = f'scale={w_out}:{h_out}:force_original_aspect_ratio=increase,crop={w_out}:{h_out},fps={fps}'
        if not loop_clip:
            vf += f',tpad=stop_mode=clone:stop_duration={max(1.0, n_shot / fps + 2.0):.2f}'
        with tempfile.TemporaryDirectory(prefix='clip_frames_') as tmp:
            cmd = [ffmpeg, '-v', 'error', '-y']
            if loop_clip:
                cmd += ['-stream_loop', '-1']
            cmd += ['-i', str(src), '-vf', vf, '-frames:v', str(n_shot), str(Path(tmp) / '%04d.png')]
            subprocess.check_call(cmd)
            for idx in range(n_shot):
                f = sf + idx
                if subset_set is not None and f not in subset_set:
                    continue
                clip_png = Path(tmp) / f'{idx + 1:04d}.png'
                dst = out_dir / f'{f + 1:04d}.png'
                if grade != 'none' or blur_bg:
                    with Image.open(clip_png) as im:
                        _apply_grade(im.convert('RGB'), grade, blur_bg).save(dst, 'PNG', optimize=False)
                else:
                    shutil.copy2(clip_png, dst)
                written += 1
    if written:
        print(f'VIDEO_CLIPS_OK: {written} frames')
    return written
