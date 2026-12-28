"""Offline Linux candidate setup. No launcher, activation or application data access."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parent
MANIFEST_SHA = 'bf099f3d50ab9bdadbd3bcf030c69c10fdca9ed4a76e3cf96109238215fea21a'
PLATFORM = 'linux-x86_64'
GIB = 1024**3


class Blocked(RuntimeError):
    pass


def digest(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def manifest():
    raw = (ROOT / 'package-candidates.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA:
        raise Blocked('Candidate manifest changed; review required')
    data = json.loads(raw)
    packages = [p for p in data['packages'] if p['platform'] == PLATFORM]
    wheels = [p for p in data['wheels'] if p['platform'] in ('any', PLATFORM)]
    if {f"{w['name']}=={w['version']}" for w in wheels} != set((ROOT.parent / 'requirements.txt').read_text().splitlines()):
        raise Blocked('Requirements differ from candidate lock')
    return packages, wheels


def separate(a, b):
    return a != b and not a.is_relative_to(b) and not b.is_relative_to(a)


def workspace(path, create):
    # Only a dedicated, private workspace; never adopt an existing installation.
    if not path.is_absolute() or path != path.resolve():
        raise Blocked('Workspace must be an absolute, canonical path without symlinks')
    protected = [ROOT.parent, Path.home() / '.local/opt', ROOT.parent / 'data']
    if os.environ.get('STUDIO_DATA'):
        protected.append(Path(os.environ['STUDIO_DATA']).resolve())
    if any(not separate(path, p.resolve()) for p in protected):
        raise Blocked('Workspace overlaps protected installation or data')
    if not path.exists() and create:
        path.mkdir(mode=0o700)
    info = path.stat()
    if not path.is_dir() or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise Blocked('Workspace must be a user-owned directory with mode 0700')
    marker = path / '.stage3b-candidate-workspace'
    if marker.is_symlink():
        raise Blocked('Invalid workspace marker')
    if not marker.exists():
        if not create or any(path.iterdir()):
            raise Blocked('Use a new, empty workspace')
        with marker.open('x') as f:
            f.write(MANIFEST_SHA + '\n')
    if not marker.is_file() or marker.read_text() != MANIFEST_SHA + '\n':
        raise Blocked('Invalid workspace marker')
    for child in path.iterdir():
        if child.is_symlink():
            raise Blocked('Workspace contains a symlink')
    return path


@contextmanager
def locked(root):
    fd = os.open(root / 'setup.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Blocked('Invalid setup lock')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Blocked('Another setup is running') from None
        yield
    finally:
        os.close(fd)


def valid(path, package):
    return (not path.is_symlink() and path.is_file() and
            path.stat().st_size == package['size'] and digest(path) == package['sha256'])


def cache_entries(source, packages, managed=None):
    return [{'filename': p['filename'], 'sha256': p['sha256'], 'size': p['size'],
             'status': 'PASS' if (managed is not None and valid(managed / p['sha256'] / p['filename'], p))
             or (source is not None and valid(source / p['filename'], p)) else 'MISSING_OR_CORRUPT'}
            for p in packages]


def import_cache(source, destination, packages):
    for p in packages:
        folder = destination / p['sha256']
        folder.mkdir(exist_ok=True)
        if folder.is_symlink() or not folder.is_dir():
            raise Blocked('Invalid cache directory')
        target = folder / p['filename']
        if valid(target, p):
            continue
        if target.exists() or target.is_symlink():
            raise Blocked('Managed cache corrupt; preserve it and use a fresh workspace: ' + p['filename'])
        # Copy into private storage before verification/execution. Never write to source.
        original = source / p['filename'] if source is not None else None
        if original is None or not valid(original, p):
            raise Blocked('Missing or corrupt package: ' + p['filename'])
        fd, name = tempfile.mkstemp(prefix=p['filename'] + '.', suffix='.part', dir=folder)
        part = Path(name)
        with os.fdopen(fd, 'wb') as output, original.open('rb') as input_file:
            remaining = p['size']
            while remaining:
                chunk = input_file.read(min(remaining, 1024**2))
                if not chunk:
                    break
                output.write(chunk)
                remaining -= len(chunk)
            if remaining or input_file.read(1):
                raise Blocked('Package size changed while copying: ' + p['filename'])
            output.flush()
            os.fsync(output.fileno())
        if not valid(part, p):
            raise Blocked('Package hash changed while copying: ' + p['filename'])
        part.rename(target)
        print('Cache PASS:', p['filename'], flush=True)


def extract(archive, destination, top):
    # Only the reviewed tar formats. stdlib data_filter also checks real paths
    # at extraction time. Reject links used as directory ancestors, even internal.
    seen = set()
    links = set()
    total = count = 0
    with tarfile.open(archive, 'r|*') as tar:
        for member in tar:
            count += 1
            total += member.size
            path = PurePosixPath(member.name)
            if (not path.parts or path.parts[0] != top or path.is_absolute() or
                    '..' in path.parts or '\\' in member.name or ':' in member.name or
                    not (member.isfile() or member.isdir() or member.issym()) or
                    path in seen or any(parent in links for parent in path.parents) or
                    count > 20000 or member.size < 0 or member.size > GIB or total > 2*GIB):
                raise Blocked('Unsafe archive member or expansion limit exceeded')
            if member.issym():
                if (PurePosixPath(member.linkname).is_absolute() or '\\' in member.linkname or
                        ':' in member.linkname or
                        not (destination / path.parent / member.linkname).resolve().is_relative_to(destination / top) or
                        any(path in entry.parents for entry in seen)):
                    raise Blocked('Unsafe archive link')
                links.add(path)
            seen.add(path)
            tar.extract(member, destination, filter='data')


def environment(home, ffmpeg=None):
    # Never forward API keys, proxy credentials, PYTHONPATH, LD_PRELOAD or app data.
    return {'HOME': str(home), 'TMPDIR': str(home), 'PATH': (str(ffmpeg) + ':' if ffmpeg else '') + '/usr/bin:/bin',
            'LANG': 'C.UTF-8', 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONNOUSERSITE': '1',
            'PIP_CONFIG_FILE': '/dev/null', 'PIP_NO_INDEX': '1', 'PIP_DISABLE_PIP_VERSION_CHECK': '1'}


def run(command, env, label, timeout=120):
    # Output from child processes is not persisted (may include environment data).
    print('Probe:', label, flush=True)
    result = subprocess.run([str(x) for x in command], env=env, cwd=env['HOME'],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, timeout=timeout)
    if result.returncode:
        raise Blocked(f'{label} failed (exit {result.returncode})')
    return result.stdout


def inventory(root):
    result = {}
    for p in sorted(root.rglob('*')):
        info = p.lstat()
        if p.is_symlink():
            if not p.resolve().is_relative_to(root):
                raise Blocked('Runtime link outside candidate')
            value = ['link', os.readlink(p)]
        elif stat.S_ISREG(info.st_mode):
            value = ['file', stat.S_IMODE(info.st_mode), info.st_size, digest(p)]
        elif stat.S_ISDIR(info.st_mode):
            value = ['dir', stat.S_IMODE(info.st_mode)]
        else:
            raise Blocked('Unexpected runtime file type')
        result[str(p.relative_to(root))] = value
    return result


def tools(runtime, packages):
    paths = {p['id']: [runtime / x for x in p['executables']] for p in packages}
    return paths['python-linux'][0], paths['blender-linux'][0], *paths['ffmpeg-linux']


def probe(runtime, packages, wheels, scratch):
    python, blender, ffmpeg, ffprobe = tools(runtime, packages)
    venv = runtime / 'venv/bin/python'
    env = environment(scratch, ffmpeg.parent)
    expected = {w['name']: w['version'] for w in wheels}
    info = json.loads(run([venv, '-B', '-c',
        'import sys,platform,sqlite3,ssl,zlib,venv,ensurepip,importlib.metadata as m,json; '
        'import flask,click,blinker,itsdangerous,jinja2,markupsafe,werkzeug; '
        'print(json.dumps(dict(python=platform.python_version(),machine=platform.machine(),'
        'sqlite=sqlite3.sqlite_version,ssl=ssl.OPENSSL_VERSION,venv=sys.prefix!=sys.base_prefix,'
        'packages={n:m.version(n) for n in '+repr(list(expected))+'})))'], env, 'Python imports'))
    if info['python'] != '3.14.4' or info['machine'] != 'x86_64' or not info['venv'] or info['packages'] != expected:
        raise Blocked('Python or dependency version mismatch')
    run([venv, '-B', '-m', 'pip', 'check'], env, 'pip check')
    version = run([blender, '--version'], env, 'Blender version').splitlines()[0]
    if version != 'Blender 4.5.18 LTS':
        raise Blocked('Incorrect Blender version')
    internal = run([blender, '--background', '--factory-startup', '--disable-autoexec', '--python-exit-code', '1',
                    '--python-expr', 'import bpy,sys; assert bpy.app.background; print("INTERNAL="+sys.version.split()[0])'],
                   env, 'Blender headless')
    if 'INTERNAL=3.11.15' not in internal.splitlines():
        raise Blocked('Incorrect Blender internal Python')
    versions = [run([tool, '-version'], env, tool.name + ' version').splitlines()[0] for tool in (ffmpeg, ffprobe)]
    if any(not line.split()[2].startswith('n8.0.1-66-g27b8d1a017-') for line in versions):
        raise Blocked('Incorrect FFmpeg build')
    video = scratch / 'smoke.mp4'
    run([ffmpeg, '-nostdin', '-v', 'error', '-f', 'lavfi', '-i', 'color=s=64x64:r=24', '-f', 'lavfi',
         '-i', 'sine=frequency=440', '-t', '0.25', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(video)],
        env, 'H.264/AAC encode')
    streams = json.loads(run([ffprobe, '-v', 'error', '-show_streams', '-of', 'json', video], env, 'Media probe'))['streams']
    if {s['codec_name'] for s in streams} != {'h264', 'aac'}:
        raise Blocked('Incorrect smoke codecs')
    run([ffmpeg, '-nostdin', '-v', 'error', '-xerror', '-i', video, '-map', '0', '-f', 'null', '-'], env, 'Full decode')
    return {'python': info, 'blender': version, 'blender_internal_python': '3.11.15', 'ffmpeg': versions,
            'executables': {'python': str(venv), 'blender': str(blender), 'ffmpeg': str(ffmpeg), 'ffprobe': str(ffprobe)},
            'media_smoke': 'PASS'}


def host_report(path):
    return {'platform': platform.system(), 'architecture': platform.machine(), 'os': platform.freedesktop_os_release().get('PRETTY_NAME'),
            'bootstrap_python': platform.python_version(), 'disk_free': shutil.disk_usage(path).free,
            'os_tools': {name: str(p) if p.is_file() and os.access(p, os.X_OK) else None
                         for name in ('time', 'prlimit', 'ffmpeg', 'ffprobe', 'nvidia-smi') for p in [Path('/usr/bin') / name]},
            'manifest_sha256': MANIFEST_SHA, 'windows': 'NOT READY', 'production_activation': False,
            'clean_os': 'NOT TESTED', 'app_integration': 'NOT TESTED', 'download': 'DISABLED'}


def require_space(root):
    # Three expanded runtime archives total ~2.2 GB, plus cache, venv, scratch and 5 GiB reserve.
    if shutil.disk_usage(root).free < 9*GIB:
        raise Blocked('Insufficient disk space: 9 GiB free required')


def build(root, packages, wheels, cache, transaction):
    candidate = Path(tempfile.mkdtemp(prefix='3.14.4-4.5.18-8.0.1-', dir=root / 'runtime'))
    runtime = candidate / 'files'
    runtime.mkdir()
    print('Candidate:', candidate, flush=True)
    for p in packages:
        print('Extract:', p['filename'], flush=True)
        extract(cache / p['sha256'] / p['filename'], runtime, p['executables'][0].split('/')[0])
    python, _, ffmpeg, _ = tools(runtime, packages)
    env = environment(transaction, ffmpeg.parent)
    run([python, '-B', '-m', 'venv', runtime / 'venv'], env, 'Create venv at final path')
    lock = candidate / 'requirements.lock'
    lock.write_text(''.join(f"{w['name']}=={w['version']} --hash=sha256:{w['sha256']}\n" for w in wheels))
    command = [runtime / 'venv/bin/python', '-B', '-m', 'pip', 'install', '--no-index', '--require-hashes', '--only-binary=:all:', '--no-cache-dir']
    for wheel in wheels:
        command.extend(['--find-links', cache / wheel['sha256']])
    run([*command, '-r', lock], env, 'Offline wheel install')
    report = probe(runtime, packages, wheels, transaction)
    # Commit only candidate evidence; no active pointer exists. Unfinished dirs are retained.
    receipt = {'manifest_sha256': MANIFEST_SHA, 'inventory': inventory(runtime), 'probe': report}
    temp = candidate / 'receipt.part'
    temp.write_text(json.dumps(receipt))
    temp.rename(candidate / 'receipt.json')
    return candidate, report


def reusable(root):
    for candidate in sorted((root / 'runtime').iterdir(), reverse=True):
        receipt = candidate / 'receipt.json'
        if candidate.is_symlink() or receipt.is_symlink() or not receipt.is_file():
            continue
        try:
            data = json.loads(receipt.read_text())
            runtime = candidate / 'files'
            if (not runtime.is_symlink() and runtime.is_dir() and data['manifest_sha256'] == MANIFEST_SHA and
                    data['inventory'] == inventory(runtime)):
                return candidate
        except (Blocked, OSError, ValueError, KeyError, TypeError):
            # A damaged candidate is evidence, not a repair target in place.
            continue
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'cache', 'setup', 'repair'))
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--cache', type=Path, help='Read-only Tahap 1 installer cache; optional after import')
    parser.add_argument('--accept-candidates', action='store_true', help='Explicit consent for isolated candidate setup')
    args = parser.parse_args()
    os.umask(0o077)
    if platform.system() != 'Linux' or platform.machine() != 'x86_64' or os.geteuid() == 0:
        raise Blocked('Linux x86_64, non-root required; Windows NOT READY')
    packages, wheels = manifest()
    source = args.cache.resolve(strict=True) if args.cache is not None else None
    if source is not None and (not source.is_dir() or not separate(args.workspace.resolve(), source)):
        raise Blocked('Cache and workspace must be separate directories')
    report = host_report(args.workspace.parent)
    managed = None
    if args.workspace.exists() and (args.workspace / '.stage3b-candidate-workspace').is_file():
        managed = workspace(args.workspace, False) / 'installer-cache'
    report['cache'] = cache_entries(source, packages + wheels, managed)
    report['status'] = 'NEEDS_SETUP'
    if args.action in ('check', 'cache'):
        if any(p['status'] != 'PASS' for p in report['cache']):
            report['status'] = 'NOT_READY'
        elif args.workspace.exists() and (args.workspace / '.stage3b-candidate-workspace').is_file():
            root = workspace(args.workspace, False)
            with locked(root):
                candidate = reusable(root) if (root / 'runtime').is_dir() else None
                if candidate:
                    report.update(status='CANDIDATE_INTEGRITY_PASS', candidate=str(candidate))
        print(json.dumps(report, indent=2))
        return int(report['status'] == 'NOT_READY')
    if not args.accept_candidates:
        raise Blocked('Review cache/check output and pass --accept-candidates explicitly')
    if any(p['status'] != 'PASS' for p in report['cache']):
        print(json.dumps(report, indent=2))
        raise Blocked('Offline cache incomplete; no download attempted')
    root = workspace(args.workspace, True)
    with locked(root):
        for name in ('runtime', 'installer-cache', 'reports'):
            (root / name).mkdir(exist_ok=True)
        transaction = Path(tempfile.mkdtemp(prefix='setup-', dir=root / 'reports'))
        report_path = transaction / 'environment.json'
        print('Report:', report_path, flush=True)
        report.update(status='IN_PROGRESS', action=args.action, started=time.time())
        report_path.write_text(json.dumps(report, indent=2))
        try:
            candidate = reusable(root) if args.action == 'setup' else None
            if candidate:
                result = probe(candidate / 'files', packages, wheels, transaction)
                report['reused'] = True
            else:
                require_space(root)
                cache = root / 'installer-cache'
                import_cache(source, cache, packages + wheels)
                candidate, result = build(root, packages, wheels, cache, transaction)
                report['reused'] = False
            report.update(status='CANDIDATE_PASS', candidate=str(candidate), probes=result)
        except BaseException as exc:
            report.update(status='NOT_READY', error=str(exc) if isinstance(exc, Blocked) else type(exc).__name__)
            raise
        finally:
            report['finished'] = time.time()
            report_path.write_text(json.dumps(report, indent=2))
        print(json.dumps(report, indent=2))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (Blocked, OSError, ValueError, tarfile.TarError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print('BLOCKED:', str(exc) if isinstance(exc, Blocked) else type(exc).__name__, file=sys.stderr)
        sys.exit(1)