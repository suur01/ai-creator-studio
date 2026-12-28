"""Audio-first smoke test; run with system Python, not Blender's Python."""

import argparse
import array
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import time
import wave
from fractions import Fraction


ROOT = Path(__file__).resolve().parent
FPS = 24
SAMPLE_RATE = 48000


def probe(path):
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format",
        "-count_frames", "-of", "json", str(path),
    ]))


def run_logged(command, log, **kwargs):
    start = time.perf_counter()
    with log.open("w") as output:
        subprocess.run(command, stdout=output, stderr=subprocess.STDOUT,
                       check=True, **kwargs)
    return round(time.perf_counter() - start, 3)


def make_audio(path):
    # Three audible cues; their sample offsets are known from synthesis.
    # Deliberately use a duration that does not land on a frame boundary.
    samples = array.array("h", [0]) * (SAMPLE_RATE * 205 // 100)
    cues = [SAMPLE_RATE // 4, SAMPLE_RATE, SAMPLE_RATE * 7 // 4]
    length = SAMPLE_RATE // 8
    for start, frequency in zip(cues, (440, 550, 660)):
        for i in range(length):
            envelope = min(1, i / 240, (length - 1 - i) / 240)
            samples[start + i] = round(12000 * envelope * math.sin(
                2 * math.pi * frequency * i / SAMPLE_RATE))
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        audio.writeframes(samples.tobytes())
    with wave.open(str(path), "rb") as audio:
        count, rate = audio.getnframes(), audio.getframerate()
    duration = Fraction(count, rate)
    return {
        "sample_rate": rate, "sample_count": count, "duration": float(duration),
        "fps": FPS, "frame_count": math.ceil(duration * FPS),
        "cues": [{"sample": cue, "frame": 1 + round(Fraction(cue * FPS, rate))}
                 for cue in cues],
    }


def check_cues(video, timeline):
    audio = array.array("h")
    audio.frombytes(subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(video), "-map", "0:a:0",
        "-f", "s16le", "-ac", "1", "-ar", str(SAMPLE_RATE), "-",
    ]))
    pixels = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(video), "-map", "0:v:0",
        "-vf", "scale=160:90", "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
    ])
    size = 160 * 90 * 3
    assert len(pixels) == size * timeline["frame_count"]
    # ponytail: color tracking only for this orange test cube, not production scenes.
    heights = []
    for offset in range(0, len(pixels), size):
        frame = pixels[offset:offset + size]
        rows = [i // 3 // 160 for i in range(0, size, 3)
                if frame[i] > frame[i + 1] + 30 and frame[i + 1] > frame[i + 2] + 15]
        assert rows
        heights.append(sum(rows) / len(rows))
    checks = []
    for cue in timeline["cues"]:
        sample, frame = cue["sample"], cue["frame"] - 1
        peak = min(range(frame - 3, frame + 4), key=heights.__getitem__)
        onset = next(i for i in range(sample - 960, sample + 960) if abs(audio[i]) > 2000)
        delta = abs(peak / FPS - onset / SAMPLE_RATE)
        assert delta <= 1 / FPS
        checks.append({"expected_seconds": sample / SAMPLE_RATE, "visual_frame": peak + 1,
                       "audio_onset_seconds": onset / SAMPLE_RATE, "delta_ms": round(delta * 1000, 3)})
    return {"cues": checks, "decoded_audio_samples": len(audio)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", type=Path, default=Path.home() /
                        ".local/opt/blender-4.5.18-linux-x64/blender")
    parser.add_argument("--device", choices=("CPU", "CUDA"), default="CPU")
    args = parser.parse_args()
    blender = args.blender.expanduser().resolve(strict=True)
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="test-", dir=runs))
    print(f"Artifacts: {output}", flush=True)
    (output / "frames").mkdir()
    audio = output / "audio.wav"
    timeline = make_audio(audio)
    source_probe = probe(audio)
    assert abs(float(source_probe["streams"][0]["duration"]) - timeline["duration"]) < 1 / SAMPLE_RATE
    (output / "timeline.json").write_text(json.dumps(timeline, indent=2))
    (output / "audio_probe.json").write_text(json.dumps(source_probe, indent=2))

    # Test explicitly without display server variables or user startup settings.
    env = os.environ.copy()
    for key in ("DISPLAY", "WAYLAND_DISPLAY"):
        env.pop(key, None)
    render_seconds = run_logged([
        "/usr/bin/time", "-v", "-o", str(output / "render_resources.txt"),
        str(blender), "--background", "--factory-startup", "--disable-autoexec",
        "--threads", "8", "--python-exit-code", "1", "--python", str(ROOT / "scene.py"),
        "--", str(output), args.device,
    ], output / "render.log", env=env, timeout=900)
    frames = sorted((output / "frames").glob("*.png"))
    assert [p.name for p in frames] == [f"{i:04d}.png" for i in range(1, timeline["frame_count"] + 1)]
    assert frames[0].read_bytes() != frames[timeline["cues"][0]["frame"] - 1].read_bytes()

    video = output / "result.mp4"
    encode_seconds = run_logged([
        "ffmpeg", "-nostdin", "-y", "-framerate", str(FPS), "-start_number", "1",
        "-i", str(output / "frames/%04d.png"), "-i", str(audio),
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(video),
    ], output / "encode.log", timeout=120)
    metadata = probe(video)
    (output / "video_probe.json").write_text(json.dumps(metadata, indent=2))
    v = next(s for s in metadata["streams"] if s["codec_type"] == "video")
    a = next(s for s in metadata["streams"] if s["codec_type"] == "audio")
    assert v["codec_name"] == "h264" and a["codec_name"] == "aac"
    assert (v["width"], v["height"]) == (1280, 720)
    assert Fraction(v["avg_frame_rate"]) == FPS
    assert int(v["nb_read_frames"]) == timeline["frame_count"]
    assert abs(float(v["start_time"])) < 1 / FPS and abs(float(a["start_time"])) < 1 / FPS
    assert abs(float(a["duration"]) - timeline["duration"]) <= 1 / FPS
    assert abs(float(v["duration"]) - float(a["duration"])) <= 1 / FPS
    assert abs(float(v["duration"]) - timeline["frame_count"] / FPS) < 0.00001
    decode_seconds = run_logged([
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(video),
        "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-",
    ], output / "decode.log", timeout=120)
    result = {
        "status": "PASS", "device_requested": args.device, "render_seconds": render_seconds,
        "encode_seconds": encode_seconds, "decode_seconds": decode_seconds,
        "audio_seconds": float(a["duration"]), "video_seconds": float(v["duration"]),
        "av_delta_seconds": abs(float(v["duration"]) - float(a["duration"])),
        "frames": int(v["nb_read_frames"]), "mp4_bytes": video.stat().st_size,
        **check_cues(video, timeline),
    }
    (output / "result.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()