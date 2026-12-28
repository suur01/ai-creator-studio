import json
import os
import secrets
from importlib.util import find_spec
from pathlib import Path

from flask import (Flask, abort, jsonify, redirect, render_template, request,
                   send_file, session, url_for)

from database import DATA, ROOT, artifact, connect, enqueue, init_db
from assets import init_assets
from stage2.production_runner import snapshot


def create_app():
    init_db()
    app = Flask(__name__)
    key = DATA / 'session.key'
    try:
        fd = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd, 'w') as file:
            file.write(secrets.token_hex(32))
    app.config.update(SECRET_KEY=key.read_text(), TRUSTED_HOSTS=['127.0.0.1', 'localhost'],
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                      MAX_CONTENT_LENGTH=65536)
    init_assets(app)
    source = Path(os.environ.get('STUDIO_CREATIVE_SOURCE',
                  ROOT.parent / 'ai-creator-early-video-m1-2ST3IB/source/production'))
    app.config['CREATIVE_AVAILABLE'] = ((source / 'text_providers.py').is_file()
                                        and all(find_spec(name) for name in ('PIL', 'numpy')))
    if app.config['CREATIVE_AVAILABLE']:
        import creative_service
        from creative_web import bp as creative_app
        from image_web import bp as image_app
        from studio_web import bp as studio_app, library

        creative_service.init()
        app.register_blueprint(creative_app)
        app.register_blueprint(studio_app)
        app.register_blueprint(image_app)

    @app.context_processor
    def csrf():
        if 'csrf_token' not in session:
            session['csrf_token'] = secrets.token_urlsafe(32)
        return {'csrf_token': session['csrf_token']}

    @app.before_request
    def protect():
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            expected = session.get('csrf_token', '')
            supplied = request.form.get('csrf_token', '')
            if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
                abort(403, 'Token CSRF tidak valid')

    def one(db, table, item_id):
        # table is a literal chosen by routes, never supplied by users.
        row = db.execute(f'SELECT * FROM {table} WHERE id=?', (item_id,)).fetchone()
        if row is None:
            abort(404)
        return row

    def fields(name):
        title = request.form.get(name, '').strip()
        desc = request.form.get('description', '').strip()
        if not 1 <= len(title) <= 120 or len(desc) > 2000 or '\0' in title + desc:
            abort(400, 'Judul/nama wajib 1–120 karakter, deskripsi maksimal 2000 karakter')
        return title, desc

    @app.get('/')
    def home():
        if not app.config['CREATIVE_AVAILABLE']:
            return dashboard()
        return library()

    @app.get('/legacy')
    def dashboard():
        with connect() as db:
            projects = db.execute('SELECT * FROM projects ORDER BY id DESC').fetchall()
            episodes = db.execute('SELECT count(*) FROM episodes').fetchone()[0]
            counts = dict(db.execute('SELECT status,count(*) FROM jobs GROUP BY status').fetchall())
            jobs = db.execute('SELECT jobs.*,episodes.title FROM jobs JOIN episodes ON episodes.id=jobs.episode_id '
                              'ORDER BY jobs.id DESC LIMIT 20').fetchall()
        return render_template('dashboard.html', projects=projects, episodes=episodes, counts=counts, jobs=jobs)

    @app.post('/projects')
    def create_project():
        with connect() as db:
            item_id = db.execute('INSERT INTO projects(name,description) VALUES(?,?)', fields('name')).lastrowid
        return redirect(url_for('project', item_id=item_id))

    @app.route('/projects/<int:item_id>', methods=['GET', 'POST'])
    def project(item_id):
        with connect() as db:
            item = one(db, 'projects', item_id)
            if request.method == 'POST':
                db.execute('UPDATE projects SET name=?,description=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',
                           (*fields('name'), item_id))
                return redirect(url_for('project', item_id=item_id))
            episodes = db.execute('SELECT * FROM episodes WHERE project_id=? ORDER BY id', (item_id,)).fetchall()
        return render_template('project.html', project=item, episodes=episodes)

    @app.post('/projects/<int:item_id>/episodes')
    def create_episode(item_id):
        with connect() as db:
            one(db, 'projects', item_id)
            eid = db.execute('INSERT INTO episodes(project_id,title,description) VALUES(?,?,?)',
                             (item_id, *fields('title'))).lastrowid
        return redirect(url_for('episode', item_id=eid))

    @app.route('/episodes/<int:item_id>', methods=['GET', 'POST'])
    def episode(item_id):
        with connect() as db:
            item = one(db, 'episodes', item_id)
            if request.method == 'POST':
                db.execute('UPDATE episodes SET title=?,description=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',
                           (*fields('title'), item_id))
                return redirect(url_for('episode', item_id=item_id))
            jobs = db.execute('SELECT * FROM jobs WHERE episode_id=? ORDER BY id DESC', (item_id,)).fetchall()
        latest = next((j for j in jobs if j['status'] == 'Completed'), None)
        return render_template('episode.html', episode=item, jobs=jobs, latest=latest)

    @app.post('/episodes/<int:item_id>/jobs')
    def create_job(item_id):
        device = request.form.get('device', 'CUDA')
        if device not in ('CUDA', 'CPU'):
            abort(400, 'Perangkat tidak valid')
        with connect() as db:
            jid = enqueue(db, one(db, 'episodes', item_id), snapshot(device))
        return redirect(url_for('job', item_id=jid))

    @app.post('/jobs/<int:item_id>/retry')
    def retry(item_id):
        with connect() as db:
            old = one(db, 'jobs', item_id)
            if old['status'] != 'Failed':
                abort(409, 'Hanya job gagal yang dapat di-retry')
            device = request.form.get('device', old['device'])
            if device not in ('CUDA', 'CPU'):
                abort(400)
            config = json.loads(old['config_json'])
            config['render']['device'] = device
            jid = enqueue(db, one(db, 'episodes', old['episode_id']), config, item_id)
        return redirect(url_for('job', item_id=jid))

    def job_data(item_id):
        with connect() as db:
            return dict(one(db, 'jobs', item_id))

    def safe_file(item, name):
        directory = artifact(item)
        path = (directory / name).resolve()
        if not path.is_relative_to(directory) or not path.is_file():
            abort(404)
        return path

    def status(item):
        directory = artifact(item)
        logs = {}
        for name in ('worker.log', 'production/render.log', 'production/encode.log', 'production/decode.log'):
            path = directory / name
            if path.is_file() and path.resolve().is_relative_to(directory):
                with path.open('rb') as file:
                    file.seek(max(0, path.stat().st_size - 16000))
                    logs[name] = file.read(16000).decode(errors='replace')
        return {**item, 'logs': logs}

    @app.get('/jobs/<int:item_id>')
    def job(item_id):
        item = status(job_data(item_id))
        result = None
        if item['status'] == 'Completed':
            result = json.loads(safe_file(item, 'production/result.json').read_text())
        return render_template('job.html', job=item, result=result, job_config=json.loads(item['config_json']))

    @app.get('/api/jobs/<int:item_id>')
    def job_status(item_id):
        response = jsonify(status(job_data(item_id)))
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.get('/jobs/<int:item_id>/video')
    def video(item_id):
        item = job_data(item_id)
        if item['status'] != 'Completed':
            abort(404)
        return send_file(safe_file(item, 'production/result.mp4'), mimetype='video/mp4',
                         as_attachment=request.args.get('download') == '1', download_name=f'job-{item_id}.mp4')

    @app.get('/jobs/<int:item_id>/logs/<name>')
    def log_file(item_id, name):
        if name not in ('worker.log', 'render.log', 'encode.log', 'decode.log', 'render_resources.txt'):
            abort(404)
        return send_file(safe_file(job_data(item_id), name if name == 'worker.log' else 'production/' + name),
                         mimetype='text/plain', as_attachment=True, download_name=name)

    return app


if __name__ == '__main__':
    create_app().run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)