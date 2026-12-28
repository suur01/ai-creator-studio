import numpy as np, subprocess, wave, json, math
from pathlib import Path

sr = 48000
rng = np.random.default_rng(42)

def save(name, x):
    with wave.open(name + '.wav', 'wb') as f:
        f.setparams((1, 2, sr, 0, 'NONE', 'not compressed'))
        f.writeframes(np.rint(np.clip(x, -0.99, 0.99) * 32767).astype('<i2').tobytes())

# Jeda antar kalimat (detik) - lebih panjang saat perpindahan adegan penting
gaps = [0.90, 0.45, 0.90, 0.95, 0.95, 0.90, 0.95, 1.20]
segments = []
raw_texts = Path('narasi.txt').read_text().strip().splitlines()
rows = Path('lines.log').read_text().strip().splitlines()

cursor = int(0.60 * sr)  # Mulai narasi di 0.60 detik agar pembuka bernapas
lines = []
for i, (row, text) in enumerate(zip(rows, raw_texts, strict=True)):
    j, d, *_ = map(float, row.split())
    assert int(j) == i
    with wave.open(f'line{i}.wav') as f:
        assert abs(f.getnframes() / f.getframerate() - d) < 0.002
        x = np.frombuffer(f.readframes(f.getnframes()), '<i2').astype(float) / 32768.0
    a = np.flatnonzero(abs(x) > 0.007)
    x = x[max(0, a[0] - 441):min(len(x), a[-1] + 442)]
    # Resample ke 48kHz tanpa atempo (kecepatan alami Piper) + highpass lembut
    y = np.frombuffer(
        subprocess.check_output(
            ['ffmpeg', '-v', 'error', '-f', 'f32le', '-ar', '22050', '-ac', '1', '-i', 'pipe:0',
             '-af', 'highpass=f=70,aresample=48000', '-f', 'f32le', 'pipe:1'],
            input=x.astype('<f4').tobytes()
        ),
        '<f4'
    ).astype(float)
    y *= 0.145 / max(1e-6, np.sqrt(np.mean(y * y)))
    y = 0.80 * np.tanh(y / 0.80)
    y[:240] *= np.linspace(0, 1, 240)
    y[-480:] *= np.linspace(1, 0, 480)
    start = cursor
    end = start + len(y)
    segments.append((start, end, y))
    lines.append(dict(start=start / sr, end=end / sr, text=text))
    cursor = end + int(gaps[i] * sr)

# Bulatkan durasi total ke kelipatan 1 detik penuh (antara 60 dan 90 detik)
total_sec = math.ceil((cursor + 0.5 * sr) / sr)
total_sec = max(60, min(90, total_sec))
total_frames = total_sec * 24
N = total_sec * sr

voice = np.zeros(N)
for start, end, y in segments:
    voice[start:end] = y

# 7 adegan berurutan:
# 0: line 0 (Pembuka)
# 1: lines 1-2 (Penyusunan & jendela)
# 2: line 3 (Interior ruang keluarga, dapur, kamar tidur)
# 3: line 4 (Masalah tangga luar saat hujan)
# 4: line 5 (Solusi membangun tangga dalam)
# 5: line 6 (Penghuni naik tangga dalam)
# 6: line 7 (Rumah selesai tanpa tangga luar saat senja)
ends = [
    0,
    round(24 * (lines[1]['start'] - 0.35)),
    round(24 * (lines[3]['start'] - 0.35)),
    round(24 * (lines[4]['start'] - 0.35)),
    round(24 * (lines[5]['start'] - 0.35)),
    round(24 * (lines[6]['start'] - 0.35)),
    round(24 * (lines[7]['start'] - 0.35)),
    total_frames,
]
print('DURASI_DETIK:', total_sec, 'TOTAL_FRAMES:', total_frames)
print('ENDS:', ends)
save('narator', voice)

labels = [
    'Pembuka: dua kontainer bekas di lahan kosong',
    'Pengangkatan, penumpukan, dan pemasangan jendela serta pintu kaca',
    'Penataan interior: ruang keluarga, dapur fungsional, dan kamar tidur',
    'Masalah penggunaan tangga luar saat hujan deras',
    'Solusi: pembukaan lantai dan pemasangan tangga kayu di dalam rumah',
    'Penghuni menaiki tangga dalam menuju lantai atas dengan nyaman',
    'Rumah kontainer selesai saat senja tanpa tangga luar',
]
scenes = [dict(start_frame=a, end_frame_exclusive=b, description=label) for a, b, label in zip(ends, ends[1:], labels)]
Path('scene.json').write_text(json.dumps(dict(fps=24, frames=total_frames, duration_seconds=total_sec, scenes=scenes, lines=lines), ensure_ascii=False, indent=2))

def tc(t):
    return f'{int(t)//60:02d}:{int(t)%60:02d}.{round(t*1000)%1000:03d}'

md = [
    '# Dua Kontainer Disulap Menjadi Rumah Nyaman (Versi 2)',
    f'Uji nonkomersial · 1280 × 720 · 24 FPS · {total_sec} detik ({total_frames} frame). Frame mulai 0, batas akhir eksklusif.',
    'Piper `id_ID-news_tts-medium`, dataset [s-sakti/data_indsp_news_tts](https://github.com/s-sakti/data_indsp_news_tts) ([CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)). Kecepatan bicara natural tanpa atempo. Musik dan hujan sintetis orisinal.',
]
for i, s in enumerate(scenes):
    a, b = ends[i:i+2]
    md.extend([f"## {i+1}. {tc(a/24)} – {tc(b/24)} | {s['description']}", f'Frame {a}–{b-1}. ' + ('Hujan dan musik pelan.' if i == 3 else 'Musik pelan.')])
    md.extend(f"- {tc(l['start'])} – {tc(l['end'])}: {l['text']}" for l in lines if a / 24 <= l['start'] < b / 24)
Path('storyboard.md').write_text('\n\n'.join(md) + '\n')

# Musik latar lembut 96 BPM sepanjang total_sec detik
music = np.zeros(N)
rain = np.zeros(N)
t = np.arange(N) / sr
chords = [
    (48,55,64,67), (43,55,59,62), (45,52,60,64), (41,53,57,60),
    (48,55,60,64), (43,50,59,67), (45,52,60,64), (41,48,57,65),
    (50,57,60,65), (43,55,59,62), (48,55,64,67), (45,52,60,64),
    (41,53,57,60), (43,50,59,62), (48,55,60,64), (48,55,64,67),
]
num_bars = math.ceil(total_sec / 2.5)
for bar in range(num_bars):
    chord = chords[bar % len(chords)]
    for beat, note in enumerate([chord[0], chord[2], chord[1], chord[3], chord[2], chord[1]]):
        start = int((bar * 2.5 + beat * 0.3125) * sr)
        if start >= N:
            break
        u = t[:min(2 * sr, N - start)]
        phase = 2 * np.pi * 440 * 2 ** ((note - 69) / 12) * u
        env = (1 - np.exp(-u * 65)) * np.exp(-u * (1.7 if beat == 0 else 3.8))
        music[start:start + len(u)] += (np.sin(phase) + 0.23 * np.sin(2 * phase) + 0.07 * np.sin(3 * phase)) * env * (0.015 if beat == 0 else 0.010)
    bar_s = bar * 120000
    bar_e = min(N, (bar + 1) * 120000)
    if bar_s < N:
        seg_t = t[:bar_e - bar_s]
        music[bar_s:bar_e] += sum(np.sin(2 * np.pi * 440 * 2 ** ((n - 69) / 12) * seg_t) for n in chord) * 0.0025 * np.sin(np.pi * seg_t / 2.5) ** 0.5

music *= np.minimum(1, np.minimum(t / 0.5, (total_sec - t) / 1.2))

# Efek hujan hanya di Adegan 4 (indeks 3: ends[3] .. ends[4])
a, b = [int(v * sr / 24) for v in ends[3:5]]
u = t[:b - a]
noise = rng.normal(size=len(u))
freq = np.fft.rfftfreq(len(u), 1 / sr)
bed = np.fft.irfft(np.fft.rfft(noise) * np.minimum(1, freq / 350) / (1 + (freq / 3800) ** 2), len(u))
bed *= 0.018 / max(1e-6, bed.std())
for j in rng.integers(0, len(u) - 1600, int(280 * len(u) / (3.5 * sr))):
    v_t = t[:1600]
    bed[j:j + 1600] += 0.036 * np.sin(2 * np.pi * rng.uniform(900, 3600) * v_t) * np.exp(-v_t * 160)
rain[a:b] = bed * np.minimum(1, np.minimum(u / 0.25, (u[-1] - u) / 0.30))

mix = voice + music + rain
assert abs(mix).max() < 1 and not rain[:a].any() and not rain[b:].any()
for name, x in [('musik', music), ('hujan', rain), ('mix', mix)]:
    save(name, x)
    print(name, 'RMS_dB:', round(20 * np.log10(np.mean(x[a:b] ** 2) ** 0.5), 2), 'peak:', round(float(abs(x).max()), 4))
print('voice RMS_dB:', round(20 * np.log10(np.mean(voice[a:b] ** 2) ** 0.5), 2))
