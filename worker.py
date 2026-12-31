import argparse
import json
import os
import signal
import subprocess
import sys
import time
import traceback

from database import DATA, ROOT, artifact, connect, init_db
from file_lock import try_lock_nonblocking

stopping = False


def stop(signum, frame):
    global stopping
    stopping = True


def claim():
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        job = db.execute("SELECT * FROM jobs WHERE status='Pending' ORDER BY id LIMIT 1").fetchone()
        if job:
            db.execute("UPDATE jobs SET status='Processing',stage='Persiapan',progress=1,"
                       'started_at=CURRENT_TIMESTAMP WHERE id=?', (job['id'],))
        return job


def finish(job_id, error=None):
    with connect() as db:
        if error is None:
            db.execute("UPDATE jobs SET status='Completed',stage='Selesai',progress=100,"
                       'finished_at=CURRENT_TIMESTAMP WHERE id=?', (job_id,))
        else:
            db.execute("UPDATE jobs SET status='Failed',error_message=?,finished_at=CURRENT_TIMESTAMP "
                       'WHERE id=?', (error, job_id))


def terminate(process):
    # Signal the entire group on POSIX, or terminate process on Windows.
    if os.name == 'nt':
        try:
            process.terminate()
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        process.poll()
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.1)
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def update_progress(job, output):
    marker = output / 'progress.json'
    if not marker.is_file():
        return
    state = json.loads(marker.read_text())
    stage, percent = state['stage'], state['progress']
    if stage == 'Render':
        total = state['frames']
        count = min(total, len(list((output / 'frames').glob('*.png'))))
        stage = f'Render: {count}/{total} frame'
        percent = 15 + 70 * count // total
    with connect() as db:
        db.execute('UPDATE jobs SET stage=?,progress=max(progress,?) WHERE id=?',
                   (stage, percent, job['id']))


def produce(job, lock_fd):
    process = None
    log_path = None
    try:
        directory = artifact(job)
        directory.mkdir(parents=True, exist_ok=False)
        log_path = directory / 'worker.log'
        (directory / 'manifest.json').write_text(json.dumps(json.loads(job['config_json']), indent=2))
        if stopping:
            raise RuntimeError('Worker dihentikan sebelum produksi')
        env = os.environ.copy()
        env.pop('PYTHONOPTIMIZE', None)
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        with log_path.open('x') as log:
            popen_kwargs = dict(stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env)
            if os.name == 'nt':
                popen_kwargs['creationflags'] = subprocess.CREATE_NEW_PROCESS_GROUP
            else:
                popen_kwargs['start_new_session'] = True
                popen_kwargs['pass_fds'] = (lock_fd,)
            process = subprocess.Popen([sys.executable, '-B', '-u', str(ROOT / 'stage2/production_runner.py'),
                                        str(directory), str(lock_fd)], **popen_kwargs)
            deadline = time.monotonic() + 1200
            while process.poll() is None:
                if stopping or time.monotonic() >= deadline:
                    raise RuntimeError('Worker dihentikan' if stopping else 'Timeout produksi')
                update_progress(job, directory / 'production')
                time.sleep(0.25)
            update_progress(job, directory / 'production')
            if stopping:
                raise RuntimeError('Worker dihentikan')
            if process.returncode:
                raise RuntimeError(f'Pipeline gagal (exit {process.returncode}); lihat worker.log/render.log')
        result = json.loads((directory / 'production/result.json').read_text())
        if result['status'] != 'PASS' or not (directory / 'production/result.mp4').stat().st_size:
            raise RuntimeError('Hasil belum valid')
        finish(job['id'])
        print(f"Job {job['id']}: Completed", flush=True)
    except Exception as exc:
        if process is not None:
            terminate(process)
        if log_path is not None:
            with log_path.open('a') as log:
                traceback.print_exc(file=log)
        finish(job['id'], str(exc))
        print(f"Job {job['id']}: Failed: {exc}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true', help='Proses maksimal satu job lalu keluar')
    args = parser.parse_args()
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    with (DATA / 'worker.lock').open('a') as lock:
        try:
            try_lock_nonblocking(lock)
        except BlockingIOError:
            print('Worker atau pipeline lain masih aktif', file=sys.stderr)
            return 1
        init_db()
        with connect() as db:
            db.execute("UPDATE jobs SET status='Failed',error_message='Produksi terputus sebelum restart',"
                       "finished_at=CURRENT_TIMESTAMP WHERE status='Processing'")
        print('Worker siap', flush=True)
        while not stopping:
            job = claim()
            if job:
                produce(job, lock.fileno())
            if args.once:
                break
            if not job:
                time.sleep(0.5)
        # Close only: explicit LOCK_UN would unlock inherited descriptors too.
    return 0


if __name__ == '__main__':
    sys.exit(main())