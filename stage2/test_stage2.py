"""Linux integration check: real Blender CUDA/CPU, HTTP, and worker lifecycle.

Run: .venv/bin/python -B stage2/test_stage2.py
All job artifacts are retained in a separate temporary directory for inspection.
"""
import hashlib
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = Path(tempfile.mkdtemp(prefix='ai-creator-stage2-test-'))
os.environ['STUDIO_DATA'] = str(DATA)
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'

from app import create_app
from database import connect, artifact

children = []


def report(message):
    print('PASS:', message, flush=True)


def start(script, *args, env=None):
    log = DATA / f'{script}-{len(children)}.log'
    with log.open('w') as file:
        process = subprocess.Popen([sys.executable, '-B', str(ROOT / script), *args],
                                   env=env, stdout=file, stderr=subprocess.STDOUT)
    children.append(process)
    return process


def wait_until(fn, seconds=30):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = fn()
        if result:
            return result
        time.sleep(0.1)
    raise AssertionError('Timeout menunggu kondisi')


def read_job(jid):
    with connect() as db:
        return dict(db.execute('SELECT * FROM jobs WHERE id=?', (jid,)).fetchone())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    print('Test data:', DATA, flush=True)
    app = create_app()
    app.testing = True
    client = app.test_client()
    assert client.get('/').status_code == 200
    with client.session_transaction() as session:
        token = session['csrf_token']

    def post(url, code=302, **fields):
        response = client.post(url, data={'csrf_token': token, **fields})
        assert response.status_code == code, (url, response.status_code, response.data[:300])
        return response

    def id_from(response):
        return int(response.location.rsplit('/', 1)[1])

    def new_job(device='CUDA'):
        jid = id_from(post(f'/episodes/{eid}/jobs', device=device))
        assert read_job(jid)['status'] == 'Pending'
        assert client.get(f'/jobs/{jid}').status_code == 200
        assert client.get(f'/jobs/{jid}/video').status_code == 404
        return jid

    assert client.get('/', headers={'Host': 'evil.example'}).status_code == 400
    assert client.post('/projects', data={'name': 'no token'}).status_code == 403
    post('/projects', 403, csrf_token='incorrect', name='no')
    post('/projects', 400, name=' ')
    pid = id_from(post('/projects', name='Demo <script>'))
    assert b'Demo &lt;script&gt;' in client.get('/').data
    post(f'/projects/{pid}', name='Demo Tahap 2', description='Uji lokal')
    assert b'Demo Tahap 2' in client.get(f'/projects/{pid}').data
    post('/projects/99999/episodes', 404, title='no')
    eid = id_from(post(f'/projects/{pid}/episodes', title='Episode 1'))
    post(f'/episodes/{eid}', title='Episode uji', description='Non-AI')
    assert b'Episode uji' in client.get(f'/episodes/{eid}').data
    post(f'/episodes/{eid}/jobs', 400, device='OTHER')
    for url in (f'/projects/{pid}', f'/projects/{pid}/episodes', f'/episodes/{eid}', f'/episodes/{eid}/jobs'):
        assert client.post(url).status_code == 403
    with connect() as db:
        assert db.execute('PRAGMA foreign_keys').fetchone()[0] == 1
        assert db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
    assert (DATA / 'session.key').stat().st_mode & 0o777 == 0o600
    report('SQLite, proyek/episode, validasi input, escaping, CSRF, host, secret')

    server = start('app.py')
    def http_ready():
        try:
            with urllib.request.urlopen('http://127.0.0.1:5000/', timeout=1) as response:
                return b'Demo Tahap 2' in response.read()
        except OSError:
            return False
    wait_until(http_ready)
    sockets = subprocess.check_output(['ss', '-ltnp', 'sport = :5000'], text=True)
    assert f'pid={server.pid},' in sockets and '127.0.0.1:5000' in sockets
    assert '0.0.0.0:5000' not in sockets and '[::]:5000' not in sockets
    server.terminate()
    server.wait(10)
    report('HTTP nyata, bind localhost, data tetap ada pada proses dashboard baru')

    cuda = new_job()
    config_before = read_job(cuda)['config_json']
    with connect() as db:
        try:
            db.execute("UPDATE jobs SET config_json='{}' WHERE id=?", (cuda,))
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError('Snapshot can be changed')
    worker = start('worker.py', '--once')
    wait_until(lambda: read_job(cuda)['status'] == 'Processing')
    wait_until(lambda: 'Render:' in read_job(cuda)['stage'])
    blocked = start('worker.py', '--once')
    assert blocked.wait(10) == 1
    samples = []
    while worker.poll() is None:
        state = client.get(f'/api/jobs/{cuda}').get_json()
        samples.append(state['progress'])
        time.sleep(0.25)
    assert worker.returncode == 0 and read_job(cuda)['status'] == 'Completed'
    assert samples == sorted(samples) and any(15 < p < 85 for p in samples)
    assert read_job(cuda)['config_json'] == config_before
    assert 'production/render.log' in client.get(f'/api/jobs/{cuda}').get_json()['logs']
    report('Pending/Processing, worker ganda ditolak, monitoring frame aktual, snapshot tetap')

    def check_completed(jid):
        job = read_job(jid)
        assert job['status'] == 'Completed' and job['progress'] == 100
        path = artifact(job)
        assert json.loads((path/'manifest.json').read_text()) == json.loads(job['config_json'])
        assert json.loads((path/'production/runtime.json').read_text())['scene_settings_verified']
        result = json.loads((path/'production/result.json').read_text())
        assert result['status'] == 'PASS' and result['frames'] == 50
        assert result['av_delta_seconds'] <= 1/24
        assert max(c['delta_ms'] for c in result['cues']) <= 1000/24
        assert client.get(f'/jobs/{jid}').status_code == 200
        response = client.get(f'/jobs/{jid}/video', headers={'Range': 'bytes=0-99'})
        assert response.status_code == 206 and len(response.data) == 100
        response.close()
        response = client.get(f'/jobs/{jid}/video?download=1')
        assert response.status_code == 200 and 'attachment' in response.headers['Content-Disposition']
        assert response.data == (path/'production/result.mp4').read_bytes()
        response.close()
        print('RESULT:', jid, json.dumps(result), flush=True)
        return path

    first = check_completed(cuda)
    first_hash = digest(first/'production/result.mp4')
    report('CUDA Completed, MP4/AV, video range dan unduhan')

    # Force real subprocess failure without modifying binaries or baseline.
    failed = new_job('CPU')
    fake_bin = DATA / 'fail-bin'
    fake_bin.mkdir()
    ffmpeg = fake_bin / 'ffmpeg'
    ffmpeg.write_text('#!/bin/sh\necho "test: FFmpeg unavailable" >&2\nexit 42\n')
    ffmpeg.chmod(0o700)
    env = dict(os.environ, PATH=str(fake_bin) + ':' + os.environ['PATH'])
    assert start('worker.py', '--once', env=env).wait(30) == 0
    assert read_job(failed)['status'] == 'Failed'
    assert 'exit 42' in (artifact(read_job(failed))/'worker.log').read_text() or '42' in (artifact(read_job(failed))/'worker.log').read_text()
    assert client.get(f'/jobs/{failed}/video').status_code == 404
    assert f'/jobs/{cuda}/video'.encode() in client.get(f'/episodes/{eid}').data
    assert digest(first/'production/result.mp4') == first_hash
    assert client.post(f'/jobs/{failed}/retry').status_code == 403
    post(f'/jobs/{cuda}/retry', 409)
    cpu = id_from(post(f'/jobs/{failed}/retry', device='CPU'))
    assert read_job(cpu)['retry_of_job_id'] == failed and cpu != failed
    assert start('worker.py', '--once').wait(180) == 0
    second = check_completed(cpu)
    assert first != second and digest(first/'production/result.mp4') == first_hash
    assert f'/jobs/{cpu}/video'.encode() in client.get(f'/episodes/{eid}').data
    report('Gagal subprocess, retry job baru, CPU Completed, hasil lama tetap valid')

    # Attempt to reuse a directory; worker must fail before writing to it.
    collision = new_job()
    path = artifact(read_job(collision))
    path.mkdir(parents=True)
    (path/'sentinel').write_text('do not overwrite')
    assert start('worker.py', '--once').wait(30) == 0
    assert read_job(collision)['status'] == 'Failed'
    assert list(path.iterdir()) == [path/'sentinel']
    # Symlink escape is also denied on served file routes.
    outside = DATA/'outside.txt'
    outside.write_text('private')
    (first/'production/decode.log').rename(first/'production/decode.original')
    try:
        (first/'production/decode.log').symlink_to(outside)
        assert client.get(f'/jobs/{cuda}/logs/decode.log').status_code == 404
        assert 'production/decode.log' not in client.get(f'/api/jobs/{cuda}').get_json()['logs']
        assert client.get(f'/jobs/{cuda}/logs/..%2F..%2Fsession.key').status_code == 404
    finally:
        (first/'production/decode.log').unlink()
        (first/'production/decode.original').rename(first/'production/decode.log')
    report('Direktori eksklusif dan path traversal/symlink escape ditolak')

    interrupted = new_job('CPU')
    process = start('worker.py', '--once')
    wait_until(lambda: 'Render:' in read_job(interrupted)['stage'])
    pid = int(subprocess.check_output(['pgrep', '-P', str(process.pid), '-f', 'production_runner.py'], text=True).strip())
    process.terminate()
    assert process.wait(20) == 0 and read_job(interrupted)['status'] == 'Failed'
    assert not Path(f'/proc/{pid}').exists()
    assert start('worker.py', '--once').wait(10) == 0
    report('SIGTERM saat render, runner berhenti, lock tersedia kembali')

    crashed = new_job('CUDA')
    pending = [new_job(), new_job()]
    for jid in pending:
        artifact(read_job(jid)).mkdir(parents=True)
    process = start('worker.py', '--once')
    wait_until(lambda: 'Render:' in read_job(crashed)['stage'])
    pid = int(subprocess.check_output(['pgrep', '-P', str(process.pid), '-f', 'production_runner.py'], text=True).strip())
    process.kill()
    process.wait(10)
    try:
        assert read_job(crashed)['status'] == 'Processing'
        assert start('worker.py', '--once').wait(10) == 1
        # Let the orphaned runner finish naturally and release its inherited lock.
        wait_until(lambda: (artifact(read_job(crashed))/'production/result.json').is_file(), 120)
        def exited():
            stat = Path(f'/proc/{pid}/stat')
            return not stat.exists() or stat.read_text().split(') ')[1].split()[0] == 'Z'
        wait_until(exited)
        assert start('worker.py', '--once').wait(20) == 0
        assert read_job(crashed)['status'] == 'Failed'
        assert read_job(pending[0])['status'] == 'Failed' and read_job(pending[1])['status'] == 'Pending'
        assert start('worker.py', '--once').wait(20) == 0
        assert read_job(pending[1])['status'] == 'Failed'
        assert client.get(f'/jobs/{crashed}/video').status_code == 404
    finally:
        # Clean up only this test's orphan group if an assertion failed.
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    assert digest(first/'production/result.mp4') == first_hash
    assert client.get('/').status_code == 200
    assert client.get('/static/js/monitor.js').status_code == 200
    report('SIGKILL worker, inherited lock, recovery setelah runner berhenti, artefak lama utuh')

    subprocess.run(['sha256sum', '--quiet', '-c', 'stage2/baseline.sha256'], cwd=ROOT, check=True)
    expected = len((ROOT/'stage2/baseline.sha256').read_text().splitlines())
    assert len(list(p for p in (ROOT/'stage1').rglob('*') if p.is_file())) == expected
    report(f'Baseline Tahap 1: {expected} file identik, tanpa file tambahan')
    print('ALL CHECKS PASSED', flush=True)


if __name__ == '__main__':
    try:
        main()
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
                child.wait(20)