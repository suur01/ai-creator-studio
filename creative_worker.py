"""Persistent Creative queue; legacy worker unchanged and render lock shared."""
import argparse
import fcntl
import os
import signal
import sys
import time

import creative_service as service


def process_one():
    lock = None
    try:
        with service.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            task = db.execute("SELECT * FROM creative_tasks WHERE status='pending' ORDER BY id LIMIT 1").fetchone()
            if not task:
                return False
            if task['action'] == 'render':
                lock = (service.DATA / 'worker.lock').open('a')
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    lock.close()
                    lock = None
                    task = db.execute("SELECT * FROM creative_tasks WHERE status='pending' AND action<>'render' "
                                      'ORDER BY id LIMIT 1').fetchone()
                    if not task:
                        return False
            db.execute("UPDATE creative_tasks SET status='running' WHERE id=?", (task['id'],))
    except BaseException:
        if lock:
            lock.close()
        raise
    try:
        # Tools invoked by render do not need provider environment or credentials.
        if lock:
            previous = dict(os.environ)
            for k in previous.keys() - {'PATH', 'HOME', 'LANG', 'LC_ALL', 'TZ'}:
                os.environ.pop(k, None)
            try:
                result = service.run_task(task)
            finally:
                os.environ.update(previous)
        else:
            result = service.run_task(task)
        status, result, message = 'done', service.dumps(result), None
    except service.ProviderError as exc:
        status, result, message = 'failed', None, str(exc)
    except KeyboardInterrupt:
        finish(task['id'], 'failed', None, 'Tugas dihentikan; hasil parsial dipertahankan.')
        raise
    except Exception as exc:
        # Never log raw upstream payloads, exceptions, request URLs, or secrets.
        print(f"Tugas {task['id']} gagal ({type(exc).__name__}).", flush=True)
        render = task['action'] == 'render'
        status, result, message = 'failed', None, (
            'Render gagal; periksa folder artefak dan log render.' if render else
            'Pemrosesan gambar gagal; periksa penyimpanan dan alat validasi.' if task['action'].startswith('image_') else
            'Hasil tidak memenuhi kontrak kreatif atau profil visual tidak tersedia.')
    finally:
        if lock:
            lock.close()
    finish(task['id'], status, result, message)
    return True


def finish(task_id, status, result, message):
    with service.connect() as db:
        db.execute('UPDATE creative_tasks SET status=?,result=?,message=? WHERE id=?', (status, result, message, task_id))


def interrupt(signum, frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, interrupt)
    service.init()
    with (service.DATA / 'creative-worker.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('Worker Creative sudah aktif.', file=sys.stderr)
            return 1
        with service.connect() as db:
            db.execute("UPDATE creative_tasks SET status='failed',message='Tugas terputus sebelum restart.' WHERE status='running'")
        print('Worker Creative siap.', flush=True)
        try:
            while True:
                worked = process_one()
                if args.once:
                    break
                if not worked:
                    time.sleep(.5)
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == '__main__':
    sys.exit(main())