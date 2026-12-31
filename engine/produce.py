"""Universal CLI orchestrator: audio -> Blender -> overlay -> sheet -> FFmpeg MP4 -> validate."""
from pathlib import Path
from PIL import Image, ImageOps
import argparse
import json
import os
import shutil
import subprocess
import sys
import wave

from engine.audio_pipeline import synthesize_audio
from engine.illustration_pipeline import apply_cross_dissolves, render_illustrated_frames, render_video_clip_frames
from engine.overlay_pipeline import apply_overlays

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROJECTS_DIR = ROOT.parent / 'proyek-ai-creator-studio'


def find_blender() -> str:
    env_b = os.environ.get('BLENDER_BIN')
    if env_b and Path(env_b).is_file():
        return env_b
    which_b = shutil.which('blender')
    if which_b:
        return which_b
    candidates = [
        ROOT.parent / 'ai-creator-stage3b-phase2.W6vYzE' / 'workspace' / 'runtime' / '3.14.4-4.5.18-8.0.1-i7jptgk7' / 'files' / 'blender-4.5.18-linux-x64' / 'blender',
        Path.home() / '.local' / 'opt' / 'blender-4.5.18-linux-x64' / 'blender',
        Path(r'C:\Program Files\Blender Foundation\Blender 4.5\blender.exe'),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    raise FileNotFoundError('Blender 4.5 tidak ditemukan. Set env BLENDER_BIN atau tambahkan ke PATH.')


def make_sheet(frames_dir: Path, out_jpg: Path, cols: int = 3):
    imgs = [Image.open(p) for p in sorted(frames_dir.glob('*.png'))]
    if not imgs:
        return
    w, h = imgs[0].size
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * w, rows * h), 'black')
    for i, im in enumerate(imgs):
        sheet.paste(ImageOps.contain(im, (w, h)), (i % cols * w, i // cols * h))
        im.close()
    sheet.save(out_jpg, quality=88)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True, help='Path relatif/absolut ke folder proyek/bab (berisi script.json)')
    parser.add_argument('--out', help='Folder output (default: <project>/render)')
    parser.add_argument('--res', choices=['720p', '1080p'], default='720p')
    parser.add_argument('--quality', choices=['draft', 'cinematic'], default='cinematic')
    parser.add_argument('--audio-only', action='store_true')
    parser.add_argument('--preview-sheet', action='store_true', help='Render 1 frame tengah per shot + contact sheet')
    parser.add_argument('--skip-render', action='store_true', help='Lewati Blender, langsung encode dari frames/')
    args = parser.parse_args()

    DEFAULT_PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    raw_proj = Path(args.project)
    proj_dir = raw_proj.resolve() if raw_proj.exists() else (DEFAULT_PROJECTS_DIR / raw_proj).resolve()
    script_path = proj_dir / 'script.json'
    if not script_path.is_file():
        raise FileNotFoundError(f'script.json tidak ditemukan di {proj_dir}')
    spec = json.loads(script_path.read_text(encoding='utf-8'))

    if args.out:
        out_root = Path(args.out).resolve()
    else:
        out_root = proj_dir / 'render'
    audio_dir = out_root / 'audio'
    output_dir = out_root / 'output'
    output_dir.mkdir(parents=True, exist_ok=True)

    scene_json = out_root / 'scene.json'
    if args.skip_render and scene_json.is_file() and (audio_dir / 'mix.wav').is_file():
        scene_meta = json.loads(scene_json.read_text(encoding='utf-8'))
        print(f"AUDIO_REUSED: {scene_meta['duration_seconds']}s ({scene_meta['frames']} frames)")
    else:
        scene_meta = synthesize_audio(script_path, audio_dir)
        print(f"AUDIO_READY: {scene_meta['duration_seconds']}s ({scene_meta['frames']} frames)")
    if args.audio_only:
        return 0

    if spec.get('renderer') == 'coloring':
        from engine.coloring_short import render_coloring_project
        res = render_coloring_project(proj_dir, script_path, out_root, preview=args.preview_sheet)
        if not args.preview_sheet:
            ffprobe = shutil.which('ffprobe') or 'ffprobe'
            ffmpeg = shutil.which('ffmpeg') or 'ffmpeg'
            probe = subprocess.check_output([ffprobe, '-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', str(res)])
            (output_dir / f'{res.stem}_probe.json').write_bytes(probe)
            subprocess.check_call([ffmpeg, '-nostdin', '-v', 'error', '-xerror', '-i', str(res), '-map', '0:v:0', '-map', '0:a:0', '-f', 'null', '-'])
            print(f'PRODUCE_DONE: {res}')
        return 0

    scene_py = proj_dir / 'scene.py'
    blender = find_blender()
    env = os.environ.copy()
    env['STUDIO_ROOT'] = str(ROOT)
    env['PYTHONPATH'] = str(ROOT) + (os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')

    if args.preview_sheet:
        prev_dir = out_root / 'preview'
        prev_dir.mkdir(parents=True, exist_ok=True)
        shot_map = {int(sh.get('id', i + 1)): sh for i, sh in enumerate(spec['shots'])}
        mid_all = [(q['start_frame'] + q['end_frame_exclusive']) // 2 for q in scene_meta['shots']]
        mid_3d = [
            str(f) for q, f in zip(scene_meta['shots'], mid_all)
            if not (shot_map.get(q['id'], {}).get('asset_file') or shot_map.get(q['id'], {}).get('image') or shot_map.get(q['id'], {}).get('video_file'))
        ]
        if mid_3d:
            subprocess.check_call([
                blender, '-t', '6', '-b', '--factory-startup', '--python-exit-code', '1',
                '-P', str(scene_py), '--', str(prev_dir), str(scene_json), f'--{args.res}', f'--{args.quality}', *mid_3d
            ], env=env)
        render_illustrated_frames(proj_dir, prev_dir, script_path, scene_json, res_mode=args.res, frame_subset=mid_all)
        render_video_clip_frames(proj_dir, prev_dir, script_path, scene_json, res_mode=args.res, frame_subset=mid_all)
        apply_overlays(prev_dir, script_path, scene_json)
        make_sheet(prev_dir, out_root / 'preview_storyboard.jpg')
        print(f"PREVIEW_SHEET_READY: {out_root / 'preview_storyboard.jpg'}")
        return 0

    frames_dir = out_root / 'frames'
    if not args.skip_render:
        frames_dir.mkdir(parents=True, exist_ok=True)
        shot_map = {int(sh.get('id', i + 1)): sh for i, sh in enumerate(spec['shots'])}
        frames_3d = [
            str(f)
            for q in scene_meta['shots']
            if not (shot_map.get(q['id'], {}).get('asset_file') or shot_map.get(q['id'], {}).get('image') or shot_map.get(q['id'], {}).get('video_file'))
            for f in range(q['start_frame'], q['end_frame_exclusive'])
        ]
        if frames_3d:
            subprocess.check_call([
                blender, '-t', '6', '-b', '--factory-startup', '--python-exit-code', '1',
                '-P', str(scene_py), '--', str(frames_dir), str(scene_json), f'--{args.res}', f'--{args.quality}', *frames_3d
            ], env=env)
        render_illustrated_frames(proj_dir, frames_dir, script_path, scene_json, res_mode=args.res)
        render_video_clip_frames(proj_dir, frames_dir, script_path, scene_json, res_mode=args.res)
        apply_cross_dissolves(frames_dir, scene_json, dissolve_frames=8)
        apply_overlays(frames_dir, script_path, scene_json)

    nf = scene_meta['frames']
    expected_size = (1920, 1080) if args.res == '1080p' else (1280, 720)
    files = sorted(frames_dir.glob('*.png'))
    assert len(files) == nf, f'Expected {nf} frames, got {len(files)}'
    for p in (files[0], files[nf // 2], files[-1]):
        with Image.open(p) as im:
            assert im.size == expected_size, f'{p}: {im.size}'
            im.verify()

    mp4_name = 'final_1080p.mp4' if args.res == '1080p' else 'preview_720p.mp4'
    mp4_path = output_dir / mp4_name
    ffmpeg = shutil.which('ffmpeg') or 'ffmpeg'
    ffprobe = shutil.which('ffprobe') or 'ffprobe'

    subprocess.check_call([
        ffmpeg, '-nostdin', '-y', '-v', 'error', '-xerror',
        '-framerate', str(scene_meta['fps']), '-start_number', '1',
        '-i', str(frames_dir / '%04d.png'), '-i', str(audio_dir / 'mix.wav'),
        '-map', '0:v:0', '-map', '1:a:0',
        '-c:v', 'libx264', '-crf', '17' if args.res == '1080p' else '18', '-pix_fmt', 'yuv420p',
        '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-ac', '1',
        '-movflags', '+faststart', '-movie_timescale', '48000', str(mp4_path),
    ])
    probe = subprocess.check_output([ffprobe, '-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', str(mp4_path)])
    (output_dir / f'{mp4_path.stem}_probe.json').write_bytes(probe)
    subprocess.check_call([ffmpeg, '-nostdin', '-v', 'error', '-xerror', '-i', str(mp4_path), '-map', '0:v:0', '-map', '0:a:0', '-f', 'null', '-'])
    print(f'PRODUCE_DONE: {mp4_path}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
