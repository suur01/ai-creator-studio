"""Reusable audio synthesis, music, ambience, ducking, and scene timing pipeline."""
from pathlib import Path
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import types
import wave
import numpy as np


def _find_tts_site():
    candidates = [
        os.environ.get('STUDIO_TTS_SITE'),
        str(Path(__file__).resolve().parent.parent / 'data' / 'creative-renders' / 'kontainer-1QQWjA' / 'tts'),
    ]
    for c in candidates:
        if c and Path(c).is_dir() and c not in sys.path:
            sys.path.insert(0, c)


def _default_model():
    env_m = os.environ.get('PIPER_MODEL')
    if env_m and Path(env_m).is_file():
        return env_m
    local_m = Path(__file__).resolve().parent.parent / 'data' / 'creative-renders' / 'kontainer-1QQWjA' / 'id_ID-news_tts-medium.onnx'
    if local_m.is_file():
        return str(local_m)
    raise FileNotFoundError('Model Piper .onnx tidak ditemukan. Set env PIPER_MODEL atau letakkan model di folder proyek.')


def save_wav(path: Path, x: np.ndarray, sr: int = 48000):
    with wave.open(str(path), 'wb') as f:
        f.setparams((1, 2, sr, 0, 'NONE', 'not compressed'))
        f.writeframes(np.rint(np.clip(x, -0.99, 0.99) * 32767).astype('<i2').tobytes())


_ARBOTTS_VOICE_ALIASES = {
    'nina': 'nina-v3',
    'omar': 'omar-v3',
}


def _import_arbotts():
    """Import ArboTTS without requiring optional torch/clone dependencies."""
    if 'arbotts.clone' not in sys.modules:
        try:
            import torch  # noqa: F401
        except ImportError:
            stub = types.ModuleType('arbotts.clone')
            stub.AutoClone = None
            stub.StudioClone = None
            stub.rewrite_indonesian_phonetics = None
            sys.modules['arbotts.clone'] = stub
    from arbotts import ArboTTS
    return ArboTTS


def _load_audio_mono(path: Path, ffmpeg: str, sr: int) -> np.ndarray:
    """Decode any audio file (.wav/.mp3/.m4a/.ogg) to mono float64 at target sample rate."""
    if not path.is_file():
        raise FileNotFoundError(f'File audio tidak ditemukan: {path}')
    raw = subprocess.check_output(
        [ffmpeg, '-v', 'error', '-i', str(path), '-ac', '1', '-ar', str(sr), '-f', 'f32le', 'pipe:1']
    )
    return np.frombuffer(raw, '<f4').astype(float)


def _create_tts_synthesizer(spec: dict):
    """Build a per-shot TTS callback (text, raw_wav, shot_dict) -> (samples, in_sr)."""
    provider = str(spec.get('tts_provider') or os.environ.get('STUDIO_TTS_PROVIDER') or 'piper').strip().lower()
    if provider == 'custom':
        return None
    if provider == 'arbotts':
        import soundfile as sf
        ArboTTS = _import_arbotts()
        raw_voice = str(spec.get('tts_voice') or spec.get('tts_tier') or 'nina-v3').strip().lower()
        tier = _ARBOTTS_VOICE_ALIASES.get(raw_voice, raw_voice)
        engine = ArboTTS(tier=tier)
        default_lang = str(spec.get('lang', 'id'))

        def _synth_arbotts(tts_text: str, raw_wav: Path, sh: dict):
            ls = float(sh.get('length_scale', 1.0))
            speed = float(sh.get('tts_speed', 1.0 / ls if ls > 0 else 1.0))
            lang = str(sh.get('lang', default_lang))
            engine.speak(tts_text, raw_wav, lang=lang, speed=speed)
            audio, in_sr = sf.read(str(raw_wav), dtype='float32')
            if audio.ndim > 1:
                audio = audio.mean(axis=1)
            return audio.astype(float), int(in_sr)

        return _synth_arbotts

    _find_tts_site()
    from piper_tts import PiperVoice, SynthesisConfig
    model_path = spec.get('tts_model') or _default_model()
    voice_engine = PiperVoice.load(model_path)

    def _synth_piper(tts_text: str, raw_wav: Path, sh: dict):
        ls = float(sh.get('length_scale', 1.0))
        with wave.open(str(raw_wav), 'wb') as f:
            voice_engine.synthesize_wav(
                tts_text,
                f,
                syn_config=SynthesisConfig(length_scale=ls, noise_scale=0.42, noise_w_scale=0.65),
            )
        with wave.open(str(raw_wav)) as f:
            x = np.frombuffer(f.readframes(f.getnframes()), '<i2').astype(float) / 32768.0
            in_sr = f.getframerate()
        return x, int(in_sr)

    return _synth_piper


def synthesize_audio(script_path: Path, out_dir: Path) -> dict:
    spec = json.loads(script_path.read_text(encoding='utf-8'))
    sr = int(spec.get('sample_rate', 48000))
    fps = int(spec.get('fps', 24))
    ffmpeg = shutil.which('ffmpeg') or 'ffmpeg'

    out_dir.mkdir(parents=True, exist_ok=True)
    needs_tts = any(not sh.get('audio_file') for sh in spec['shots'])
    synth_shot = _create_tts_synthesizer(spec) if needs_tts else None
    if needs_tts and synth_shot is None:
        raise ValueError('tts_provider="custom" memerlukan "audio_file" pada setiap shot.')

    cursor = int(float(spec.get('lead_in_sec', 0.8)) * sr)
    segments = []
    shot_records = []

    for idx, sh in enumerate(spec['shots'], start=1):
        sid = int(sh.get('id', idx))
        tts_text = sh.get('tts_text') or sh.get('text', '')
        gap = float(sh.get('gap_after_sec', 1.0))
        min_dur = float(sh.get('min_dur_sec', 5.0))
        mood = sh.get('mood', 'none')

        if sh.get('audio_file'):
            af = Path(sh['audio_file'])
            af = af if af.is_absolute() else (script_path.parent / af)
            x = _load_audio_mono(af, ffmpeg, 22050)
            in_sr = 22050
        else:
            raw_wav = out_dir / f'raw_{sid:02d}.wav'
            x, in_sr = synth_shot(tts_text, raw_wav, sh)
        nz = np.flatnonzero(abs(x) > 0.006)
        if len(nz):
            x = x[max(0, nz[0] - 441):min(len(x), nz[-1] + 442)]

        y = np.frombuffer(
            subprocess.check_output(
                [ffmpeg, '-v', 'error', '-f', 'f32le', '-ar', str(in_sr), '-ac', '1', '-i', 'pipe:0',
                 '-af', f'highpass=f=70,aresample={sr}', '-f', 'f32le', 'pipe:1'],
                input=x.astype('<f4').tobytes(),
            ),
            '<f4',
        ).astype(float)
        y *= 0.145 / max(1e-6, float(np.sqrt(np.mean(y * y))))
        y = 0.80 * np.tanh(y / 0.80)
        if len(y) > 480:
            y[:240] *= np.linspace(0, 1, 240)
            y[-480:] *= np.linspace(1, 0, 480)

        shot_start = cursor - int(0.35 * sr) if idx > 1 else 0
        v_start = cursor
        v_end = cursor + len(y)
        segments.append((v_start, v_end, y))

        shot_dur = max(min_dur, (v_end - shot_start) / sr + gap)
        shot_end_frame = round((shot_start / sr + shot_dur) * fps)
        shot_start_frame = 0 if idx == 1 else shot_records[-1]['end_frame_exclusive']

        shot_records.append(dict(
            id=sid,
            title=sh.get('title', f'Shot {sid:02d}'),
            mood=mood,
            start_frame=shot_start_frame,
            end_frame_exclusive=shot_end_frame,
            voice_start=round(v_start / sr, 3),
            voice_end=round(v_end / sr, 3),
            text=sh['text'],
        ))
        cursor = int((shot_end_frame / fps) * sr + 0.35 * sr)

    total_frames = shot_records[-1]['end_frame_exclusive']
    total_sec = total_frames / fps
    n_samples = int(round(total_sec * sr))

    voice = np.zeros(n_samples)
    for s_i, e_i, y in segments:
        if e_i <= n_samples:
            voice[s_i:e_i] = y

    t = np.arange(n_samples) / sr
    music = _build_music(t, n_samples, total_sec, sr, spec.get('music_style', 'documentary'))
    ambience = _build_ambience(t, n_samples, sr, fps, shot_records)
    sfx_track = _build_sfx(spec, script_path.parent, ffmpeg, sr, fps, n_samples, shot_records)

    # Fast O(N) moving-average speech envelope for sidechain ducking
    win = max(1, int(0.30 * sr))
    cs = np.cumsum(np.insert(np.abs(voice), 0, 0.0))
    half = win // 2
    idx_hi = np.minimum(len(voice), np.arange(len(voice)) + half + 1)
    idx_lo = np.maximum(0, np.arange(len(voice)) - half)
    env_speech = (cs[idx_hi] - cs[idx_lo]) / (idx_hi - idx_lo)
    duck = 1.0 - 0.62 * np.clip(env_speech / 0.075, 0.0, 1.0)
    mix = voice + (music + ambience) * duck + sfx_track
    peak = float(np.abs(mix).max()) if len(mix) else 0.0
    if peak >= 0.96:
        mix = 0.96 * np.tanh(mix / 0.96)
    assert abs(mix).max() < 0.99

    save_wav(out_dir / 'narator.wav', voice, sr)
    save_wav(out_dir / 'musik.wav', music, sr)
    save_wav(out_dir / 'ambience.wav', ambience, sr)
    if np.any(sfx_track):
        save_wav(out_dir / 'sfx.wav', sfx_track, sr)
    save_wav(out_dir / 'mix.wav', mix, sr)

    scene_meta = dict(
        project=spec.get('project', script_path.parent.name),
        chapter=spec.get('chapter', 'episode-01'),
        fps=fps,
        frames=total_frames,
        duration_seconds=round(total_sec, 3),
        shots=shot_records,
    )
    (out_dir.parent / 'scene.json').write_text(json.dumps(scene_meta, ensure_ascii=False, indent=2), encoding='utf-8')
    _write_storyboard(out_dir.parent / 'storyboard.md', scene_meta)
    return scene_meta


def _build_music(t: np.ndarray, n_samples: int, total_sec: float, sr: int, style: str) -> np.ndarray:
    music = np.zeros(n_samples)
    if style == 'none':
        return music
    chords = [
        (48, 55, 60, 64), (45, 52, 60, 64), (41, 48, 57, 60), (43, 50, 59, 62),
        (48, 55, 64, 67), (45, 57, 60, 64), (41, 53, 57, 60), (43, 55, 59, 62),
    ]
    bar_len = 4.0
    for bar in range(math.ceil(total_sec / bar_len)):
        ch = chords[bar % len(chords)]
        s0, s1 = int(bar * bar_len * sr), min(n_samples, int((bar + 1) * bar_len * sr))
        if s0 >= n_samples:
            break
        u = t[:s1 - s0]
        pad_env = np.sin(np.pi * u / bar_len) ** 0.45
        music[s0:s1] += sum(np.sin(2 * np.pi * 440 * 2 ** ((n - 69) / 12) * u) for n in ch) * 0.0042 * pad_env
        for step_idx, n in enumerate([ch[0], ch[1], ch[2], ch[3], ch[2], ch[1], ch[3], ch[2]]):
            ns = s0 + int(step_idx * 0.5 * sr)
            if ns >= n_samples:
                break
            nu = t[:min(int(1.8 * sr), n_samples - ns)]
            ph = 2 * np.pi * 440 * 2 ** ((n + 12 - 69) / 12) * nu
            env = (1 - np.exp(-nu * 45)) * np.exp(-nu * 2.1)
            music[ns:ns + len(nu)] += (np.sin(ph) + 0.18 * np.sin(2 * ph)) * env * 0.011
    return music * np.minimum(1.0, np.minimum(t / 1.2, (total_sec - t) / 2.0))


def _build_ambience(t: np.ndarray, n_samples: int, sr: int, fps: int, shots: list) -> np.ndarray:
    rng = np.random.default_rng(108)
    freq = np.fft.rfftfreq(n_samples, 1 / sr)
    raw = np.fft.rfft(rng.normal(size=n_samples))
    ocean = np.fft.irfft(raw * np.exp(-((freq - 210) / 260) ** 2), n_samples)
    ocean *= 0.010 / max(1e-6, float(ocean.std())) * (0.65 + 0.35 * np.sin(2 * np.pi * 0.13 * t))
    yard = np.fft.irfft(raw * np.exp(-((freq - 140) / 110) ** 2), n_samples)
    yard *= 0.007 / max(1e-6, float(yard.std()))
    rain = np.fft.irfft(raw * np.minimum(1.0, freq / 350) / (1 + (freq / 3800) ** 2), n_samples)
    rain *= 0.016 / max(1e-6, float(rain.std()))

    amb = np.zeros(n_samples)
    for rec in shots:
        a = int(rec['start_frame'] * sr / fps)
        b = min(n_samples, int(rec['end_frame_exclusive'] * sr / fps))
        mood = rec.get('mood', 'none')
        if mood in ('ocean', 'water', 'sunset'):
            amb[a:b] = ocean[a:b]
        elif mood == 'yard':
            amb[a:b] = yard[a:b]
        elif mood == 'rain':
            amb[a:b] = rain[a:b]
        elif mood == 'crowd':
            amb[a:b] = ocean[a:b] * 0.45
    return amb


def _build_sfx(spec: dict, proj_dir: Path, ffmpeg: str, sr: int, fps: int, n_samples: int, shot_records: list) -> np.ndarray:
    """Place foley/SFX clips at exact timestamps (global or relative to each shot)."""
    sfx = np.zeros(n_samples)
    events = []
    for item in spec.get('sfx', []):
        events.append((float(item.get('at_sec', 0.0)), item))
    shot_start_map = {rec['id']: rec['start_frame'] / fps for rec in shot_records}
    for idx, sh in enumerate(spec.get('shots', []), start=1):
        sid = int(sh.get('id', idx))
        base_sec = shot_start_map.get(sid, 0.0)
        for item in sh.get('sfx', []):
            events.append((base_sec + float(item.get('at_sec', 0.0)), item))

    cache = {}
    for start_sec, item in events:
        rel = item.get('file')
        if not rel:
            continue
        p = Path(rel) if Path(rel).is_absolute() else (proj_dir / rel)
        if p not in cache:
            cache[p] = _load_audio_mono(p, ffmpeg, sr)
        clip = cache[p] * float(item.get('volume', 0.55))
        s0 = max(0, int(round(start_sec * sr)))
        if s0 >= n_samples:
            continue
        n_copy = min(len(clip), n_samples - s0)
        sfx[s0:s0 + n_copy] += clip[:n_copy]
    return sfx


def _write_storyboard(path: Path, meta: dict):
    def tc(sec):
        return f'{int(sec)//60:02d}:{int(sec)%60:02d}.{round(sec*1000)%1000:03d}'
    lines = [
        f"# {meta['project']} — {meta['chapter']}",
        f"Durasi {meta['duration_seconds']:.2f}s ({meta['frames']} frame @ {meta['fps']} FPS).",
    ]
    for s in meta['shots']:
        lines.append(f"## {s['id']:02d}. {tc(s['start_frame']/meta['fps'])} – {tc(s['end_frame_exclusive']/meta['fps'])} | {s['title']}")
        lines.append(f"- Frame {s['start_frame']}–{s['end_frame_exclusive']-1} ({s['mood']}): {s['text']}")
    path.write_text('\n\n'.join(lines) + '\n', encoding='utf-8')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--script', required=True)
    p.add_argument('--out', required=True)
    a = p.parse_args()
    m = synthesize_audio(Path(a.script), Path(a.out))
    print(f"AUDIO_OK: frames={m['frames']} duration={m['duration_seconds']}s")
