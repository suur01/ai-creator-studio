"""Cross-platform installer for AI Creator Studio (Linux & Windows)."""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / '.venv'


def venv_python():
    if os.name == 'nt':
        return VENV_DIR / 'Scripts' / 'python.exe'
    return VENV_DIR / 'bin' / 'python'


def run(cmd):
    print('+', ' '.join(str(c) for c in cmd), flush=True)
    subprocess.check_call([str(c) for c in cmd], cwd=ROOT)


def find_blender():
    env_bin = os.environ.get('BLENDER_BIN')
    if env_bin and Path(env_bin).is_file():
        return env_bin
    found = shutil.which('blender')
    if found:
        return found
    candidates = (
        [
            Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Blender Foundation' / 'Blender 4.5' / 'blender.exe',
            Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Blender Foundation' / 'Blender 4.2' / 'blender.exe',
        ]
        if os.name == 'nt'
        else [
            Path.home() / '.local' / 'opt' / 'blender-4.5.18-linux-x64' / 'blender',
            Path('/usr/local/bin/blender'),
            Path('/usr/bin/blender'),
        ]
    )
    for c in candidates:
        if c.is_file():
            return str(c)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legacy', action='store_true', help='Install only requirements.txt (without Pillow/NumPy/ArboTTS)')
    parser.add_argument('--with-tts', action='store_true', help='Also install piper-tts for standalone container video scripts')
    parser.add_argument('--skip-arbotts', action='store_true', help='Skip installing ArboTTS (bilingual Indonesian/English TTS)')
    parser.add_argument('--check-only', action='store_true', help='Only verify environment and external tools without modifying .venv')
    args = parser.parse_args()

    projects_dir = ROOT.parent / 'proyek-ai-creator-studio'
    projects_dir.mkdir(parents=True, exist_ok=True)
    print(f'Folder proyek: {projects_dir}')

    if sys.version_info < (3, 10):
        print(f'Error: Python 3.10+ diperlukan, ditemukan {sys.version.split()[0]}', file=sys.stderr)
        return 1

    py = venv_python()
    if not args.check_only:
        if not py.is_file():
            print(f'Membuat virtual environment di {VENV_DIR} ...', flush=True)
            run([sys.executable, '-m', 'venv', VENV_DIR])
        req_file = ROOT / ('requirements.txt' if args.legacy else 'requirements-creative.txt')
        run([py, '-m', 'pip', 'install', '--upgrade', 'pip'])
        run([py, '-m', 'pip', 'install', '-r', req_file])
        if not args.legacy and not args.skip_arbotts:
            run([py, '-m', 'pip', 'install', 'git+https://github.com/ARBO-TEAM/arboTTS.git'])
        if args.with_tts:
            run([py, '-m', 'pip', 'install', 'piper-tts'])
        run([py, '-m', 'pip', 'check'])
    else:
        print(f'Python aktif : {sys.executable} ({sys.version.split()[0]})')
        print(f'Venv Python  : {py} ({"OK" if py.is_file() else "belum ada"})')

    blender_bin = find_blender()
    ffmpeg_bin = shutil.which('ffmpeg')
    ffprobe_bin = shutil.which('ffprobe')

    print('\n--- Ringkasan Alat Eksternal ---')
    arbotts_ok = False
    if py.is_file():
        arbotts_ok = subprocess.run(
            [str(py), '-c', 'import importlib.metadata; importlib.metadata.version("arbotts")'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).returncode == 0
    print(f'ArboTTS : {"OK" if arbotts_ok else "belum terpasang (jalankan install.py tanpa --skip-arbotts)"}')
    print(f'Blender : {blender_bin or "TIDAK DITEMUKAN (install Blender 4.5 LTS dan tambahkan ke PATH atau set BLENDER_BIN)"}')
    print(f'FFmpeg  : {ffmpeg_bin or "TIDAK DITEMUKAN (install FFmpeg dan tambahkan ke PATH)"}')
    print(f'FFprobe : {ffprobe_bin or "TIDAK DITEMUKAN (install FFmpeg/ffprobe dan tambahkan ke PATH)"}')

    print('\n--- Cara Menjalankan ---')
    if os.name == 'nt':
        print('  1) Jalankan web    : .venv\\Scripts\\python.exe -B app.py')
        print('  2) Jalankan worker : .venv\\Scripts\\python.exe -B creative_worker.py')
    else:
        print('  1) Jalankan web    : .venv/bin/python -B app.py')
        print('  2) Jalankan worker : .venv/bin/python -B creative_worker.py')
    print('  3) Buka browser    : http://127.0.0.1:5000/')
    return 0


if __name__ == '__main__':
    sys.exit(main())
