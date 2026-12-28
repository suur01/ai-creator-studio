from piper_tts import PiperVoice, SynthesisConfig
import wave, numpy as np, pathlib

v = PiperVoice.load('id_ID-news_tts-medium.onnx')
# Atur kecepatan bicara alami per baris (tanpa percepatan agresif):
# Pembuka & penutup sedikit lebih tenang; masalah & solusi jelas dan tegas.
scales = [0.98, 0.94, 0.94, 0.95, 0.96, 0.95, 0.95, 0.98]
lines = pathlib.Path('narasi.txt').read_text().strip().splitlines()
assert len(lines) == len(scales)

for i, (text, ls) in enumerate(zip(lines, scales)):
    with wave.open(f'line{i}.wav', 'wb') as f:
        v.synthesize_wav(text, f, syn_config=SynthesisConfig(length_scale=ls, noise_scale=0.45, noise_w_scale=0.65))
    with wave.open(f'line{i}.wav') as f:
        a = np.frombuffer(f.readframes(f.getnframes()), 'i2')
        idx = np.where(abs(a) > 120)[0]
        print(i, round(len(a) / 22050, 4), round(idx[0] / 22050, 4), round(idx[-1] / 22050, 4), flush=True)
