"""Adapter of the immutable stage1 test scene; executed as a worker child."""
import argparse
import json
import os
import signal
import subprocess
import sys
import time
import wave
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLENDER = '/home/suur/.local/opt/blender-4.5.18-linux-x64/blender'


def snapshot(device):
    if device not in ('CPU', 'CUDA'):
        raise ValueError('Perangkat tidak valid')
    return {
        'pipeline_version': 'stage2-1',
        'blender': {'executable': BLENDER, 'version': '4.5.18 LTS',
                    'background': True, 'python_version': '3.11.15'},
        'render': {'device': device, 'engine': 'CYCLES', 'resolution_x': 1280,
                   'resolution_y': 720, 'resolution_percentage': 100, 'fps': 24,
                   'samples': 8, 'denoising': False, 'threads': 8,
                   'frame_format': 'PNG', 'timeout_seconds': 900},
        'audio': {'source': 'synthetic_test_audio', 'sample_rate': 48000,
                  'channels': 1, 'sample_width_bytes': 2},
        'export': {'container': 'mp4', 'video_codec': 'libx264', 'audio_codec': 'aac',
                   'audio_bitrate': '128k', 'pixel_format': 'yuv420p', 'faststart': True,
                   'timeout_seconds': 120},
        'validation': {'full_decode': True, 'check_cues': True, 'max_sync_delta_frames': 1},
    }


def run(output, config, lock_fd):
    # Import without writing bytecode into the baseline.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT / 'stage1'))
    from run_test import make_audio, probe, check_cues

    device = config['render']['device']
    if config != snapshot(device):
        raise ValueError('Snapshot tidak didukung runner ini')
    if sys.flags.optimize:
        raise RuntimeError('Validasi baseline membutuhkan assertions aktif')
    output.mkdir(exist_ok=False)
    (output / 'frames').mkdir()

    def progress(stage, percent, frames=0):
        tmp = output / 'progress.tmp'
        tmp.write_text(json.dumps({'stage': stage, 'progress': percent, 'frames': frames}))
        tmp.replace(output / 'progress.json')
        print(stage, flush=True)

    def logged(command, name, timeout, **kwargs):
        start = time.monotonic()
        with (output / name).open('x') as log:
            try:
                subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                               check=True, timeout=timeout, pass_fds=(lock_fd,), **kwargs)
            except subprocess.TimeoutExpired:
                print(f'Timeout: {name}', flush=True)
                # Runner is a dedicated process group; kill remaining descendants too.
                os.killpg(os.getpgrp(), signal.SIGKILL)
        return round(time.monotonic() - start, 3)

    progress('Persiapan', 5)
    env = os.environ.copy()
    for key in ('DISPLAY', 'WAYLAND_DISPLAY', 'PYTHONOPTIMIZE'):
        env.pop(key, None)
    version = subprocess.check_output([BLENDER, '--version'], text=True, timeout=15,
                                      pass_fds=(lock_fd,), env=env).splitlines()[0]
    if version != 'Blender ' + config['blender']['version']:
        raise RuntimeError(f'Versi Blender tidak sesuai: {version}')
    actual = {'blender': version}
    for tool in ('ffmpeg', 'ffprobe'):
        actual[tool] = subprocess.check_output([tool, '-version'], text=True, timeout=15,
                                               pass_fds=(lock_fd,)).splitlines()[0]
    (output / 'runtime.json').write_text(json.dumps(actual, indent=2))
    progress('Audio', 10)
    audio = output / 'audio.wav'
    timeline = make_audio(audio)
    with wave.open(str(audio), 'rb') as wav:
        assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (48000, 1, 2)
    source = probe(audio)
    assert abs(float(source['streams'][0]['duration']) - timeline['duration']) < 1 / 48000
    (output / 'timeline.json').write_text(json.dumps(timeline, indent=2))
    (output / 'audio_probe.json').write_text(json.dumps(source, indent=2))
    progress('Render', 15, timeline['frame_count'])
    render = logged(['/usr/bin/time', '-v', '-o', str(output / 'render_resources.txt'),
                     BLENDER, '--background', '--factory-startup', '--disable-autoexec',
                     '--threads', '8', '--python-exit-code', '1', '--python',
                     str(ROOT / 'stage1/scene.py'), '--', str(output), device],
                    'render.log', 900, env=env)
    log = (output / 'render.log').read_text()
    assert 'internal Python 3.11.15' in log and 'background=True' in log
    if device == 'CUDA':
        assert 'CUDA devices: [' in log
    # Inspect saved settings and the same runtime thread override as the render.
    # Blender CLI --threads is not persisted in the saved scene.
    inspect = ('import bpy,json; s=bpy.context.scene; r=s.render; '
               'print("ACTUAL="+json.dumps([r.engine,s.cycles.device,s.cycles.samples,'
               's.cycles.use_denoising,r.threads_mode,r.threads,r.resolution_x,r.resolution_y,'
               'r.resolution_percentage,r.fps,r.fps_base,r.image_settings.file_format,'
               's.frame_start,s.frame_end]))')
    logged([BLENDER, '--background', '--disable-autoexec', str(output / 'test_scene.blend'), '--threads', '8',
            '--python-exit-code', '1', '--python-expr', inspect], 'scene_check.log', 30, env=env)
    settings = json.loads(next(line.removeprefix('ACTUAL=') for line in
                               (output / 'scene_check.log').read_text().splitlines() if line.startswith('ACTUAL=')))
    assert settings == ['CYCLES', 'GPU' if device == 'CUDA' else 'CPU', 8, False, 'FIXED', 8,
                        1280, 720, 100, 24, 1.0, 'PNG', 1, timeline['frame_count']]
    actual['scene_settings_verified'] = True
    (output / 'runtime.json').write_text(json.dumps(actual, indent=2))
    frames = sorted((output / 'frames').glob('*.png'))
    assert [p.name for p in frames] == [f'{i:04d}.png' for i in range(1, timeline['frame_count'] + 1)]
    assert frames[0].read_bytes() != frames[timeline['cues'][0]['frame'] - 1].read_bytes()
    progress('Encoding', 85)
    video = output / 'result.mp4'
    encode = logged(['ffmpeg', '-nostdin', '-n', '-framerate', '24', '-start_number', '1',
                     '-i', str(output / 'frames/%04d.png'), '-i', str(audio), '-map', '0:v:0',
                     '-map', '1:a:0', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
                     '-b:a', '128k', '-movflags', '+faststart', str(video)], 'encode.log', 120)
    # FFmpeg's faststart pass relocates the moov atom in front of media data.
    assert 'moving the moov atom to the beginning' in (output / 'encode.log').read_text()
    progress('Validasi', 95)
    metadata = probe(video)
    (output / 'video_probe.json').write_text(json.dumps(metadata, indent=2))
    v = next(s for s in metadata['streams'] if s['codec_type'] == 'video')
    a = next(s for s in metadata['streams'] if s['codec_type'] == 'audio')
    assert v['codec_name'] == 'h264' and a['codec_name'] == 'aac'
    assert v['pix_fmt'] == 'yuv420p' and (v['width'], v['height']) == (1280, 720)
    assert Fraction(v['avg_frame_rate']) == 24 and int(v['nb_read_frames']) == timeline['frame_count']
    assert int(a['sample_rate']) == 48000 and a['channels'] == 1
    assert all(abs(float(s['start_time'])) < 1/24 for s in (v, a))
    ad, vd = float(a['duration']), float(v['duration'])
    assert abs(ad - timeline['duration']) <= 1/24 and abs(vd - ad) <= 1/24
    assert abs(vd - timeline['frame_count']/24) < 0.00001
    decode = logged(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', str(video),
                     '-map', '0:v:0', '-map', '0:a:0', '-f', 'null', '-'], 'decode.log', 120)
    result = {'status': 'PASS', 'device_requested': device, 'render_seconds': render,
              'encode_seconds': encode, 'decode_seconds': decode, 'audio_seconds': ad,
              'video_seconds': vd, 'av_delta_seconds': abs(vd-ad), 'frames': len(frames),
              'mp4_bytes': video.stat().st_size, **check_cues(video, timeline)}
    (output / 'result.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('lock_fd', type=int)
    args = parser.parse_args()
    if os.getpgrp() != os.getpid():
        raise RuntimeError('Runner harus dijalankan worker dalam process group sendiri')
    os.fstat(args.lock_fd)
    run(args.directory / 'production', json.loads((args.directory / 'manifest.json').read_text()), args.lock_fd)