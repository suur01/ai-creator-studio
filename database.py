import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get('STUDIO_DATA', ROOT / 'data')).resolve()
if DATA.is_relative_to(ROOT / 'stage1'):
    raise ValueError('STUDIO_DATA tidak boleh berada di baseline Tahap 1')


@contextmanager
def connect():
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / 'studio.db', timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute('PRAGMA foreign_keys=ON')
        with db:
            yield db
    finally:
        db.close()


def init_db():
    with connect() as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript((ROOT / 'schema.sql').read_text())


def enqueue(db, episode, config, retry=None):
    job_id = db.execute(
        'INSERT INTO jobs(episode_id,device,config_json,retry_of_job_id) VALUES(?,?,?,?)',
        (episode['id'], config['render']['device'], json.dumps(config), retry)
    ).lastrowid
    path = f"projects/{episode['project_id']:06d}/episodes/{episode['id']:06d}/jobs/{job_id:06d}"
    db.execute('UPDATE jobs SET artifact_dir=? WHERE id=?', (path, job_id))
    return job_id


def artifact(job):
    path = (DATA / job['artifact_dir']).resolve()
    if not path.is_relative_to(DATA / 'projects'):
        raise ValueError('Direktori artefak tidak valid')
    return path