"""Flask Creative workspace. POSTs use the application's existing CSRF gate."""
import json
import sqlite3

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for

import creative_service as svc
from creative_brain import require_text, review_hash, validate_story


bp = Blueprint('creative', __name__, url_prefix='/creative')
LABELS = {'pending': 'Antrean', 'running': 'Berjalan', 'done': 'Selesai', 'failed': 'Gagal'}
AUTH_LABELS = {'env': 'Variabel lingkungan backend', 'saved': 'API Key tersimpan di backend',
               'none': 'Tanpa API Key'}
STORAGE_ERRORS = (sqlite3.Error, OSError)


@bp.after_request
def protect(response):
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    return response


def item_for(db, item_id):
    if not 0 < item_id < 2**63:
        abort(404)
    row = db.execute('SELECT * FROM creative_projects WHERE id=?', (item_id,)).fetchone()
    return row if row else abort(404)


def task_for(db, task_id):
    if not 0 < task_id < 2**63:
        abort(404)
    row = db.execute("SELECT * FROM creative_tasks WHERE id=? AND action='render' AND status='done'", (task_id,)).fetchone()
    return row if row else abort(404)


def can_use(config):
    try:
        svc.text_client(config)
    except svc.ProviderError as exc:
        return str(exc)
    return None


def text_status():
    with svc.connect() as db:
        config = svc.setting(db, 'text')
        probe = db.execute("SELECT status FROM creative_tasks WHERE action='test' AND config_revision=? ORDER BY id DESC LIMIT 1",
                           (config['revision'],)).fetchone()
        return svc.PROVIDERS[config['provider_id']], can_use(config), probe['status'] if probe else None


@bp.route('/providers', methods=['GET', 'POST'])
def providers():
    if request.method == 'POST':
        family = request.form.get('family')
        if family not in svc.FAMILIES:
            return provider_page(save_error='Jenis konfigurasi provider tidak valid.', status_code=400)
        try:
            with svc.connect() as db:
                db.execute('BEGIN IMMEDIATE')
                provider_id = svc.store_setting(db, family, request.form)
        except svc.ProviderError as exc:
            return provider_page(family, save_error=str(exc), status_code=422)
        except STORAGE_ERRORS:
            return provider_page(family, save_error='Penyimpanan lokal tidak dapat ditulis. Coba lagi.', status_code=503)
        flash(f'Konfigurasi {svc.PROVIDERS[provider_id]} berhasil disimpan.', 'success')
        return redirect(url_for('.providers'), code=303)
    return provider_page()


def provider_page(family=None, *, save_error=None, status_code=200):
    from image_ai import options
    from image_web import latest_test

    configs, draft, probe, active_probe, issue = [], None, None, False, None
    image_options, image_probe = {}, None
    try:
        with svc.connect() as db:
            saved = {name: svc.setting(db, name) for name in svc.FAMILIES}
            text = saved['text']
            probe = db.execute("SELECT status,message FROM creative_tasks WHERE action='test' AND config_revision=? "
                               'ORDER BY id DESC LIMIT 1', (text['revision'],)).fetchone()
            active_probe = db.execute("SELECT 1 FROM creative_tasks WHERE action='test' "
                                      "AND status IN ('pending','running')").fetchone() is not None
            issue = can_use(text)
            configs = [svc.public_setting(config) for config in saved.values()]
            image_options = options(db)
            image_probe = latest_test(db, saved['image'])
            if family:
                draft = svc.provider_draft(family, request.form, saved[family])
    except STORAGE_ERRORS:
        status_code = 503
        issue = 'Konfigurasi tersimpan tidak dapat dibaca. Muat ulang halaman untuk mencoba lagi.'
    return render_template('providers.html', configs=configs, draft=draft, save_error=save_error,
                           families=svc.FAMILIES, providers=svc.PROVIDERS, auth_labels=AUTH_LABELS,
                           api_types=svc.TYPES, formats=svc.FORMATS, probe=probe, active_probe=active_probe,
                           issue=issue, text_ids=svc.TEXT_IDS, image_options=image_options, image_probe=image_probe), status_code


@bp.errorhandler(403)
@bp.errorhandler(413)
def rejected_provider_request(error):
    if request.endpoint not in ('creative.providers', 'creative.test_provider') or request.method != 'POST':
        return error
    reason = ('Sesi formulir tidak valid. Muat ulang halaman lalu coba lagi.' if error.code == 403
              else 'Formulir terlalu besar. Periksa panjang isian lalu coba lagi.')
    if request.endpoint == 'creative.test_provider':
        flash(f'Tes koneksi tidak dijalankan: {reason}', 'error')
        return provider_page(status_code=error.code)
    return provider_page(save_error=reason, status_code=error.code)


@bp.post('/providers/test')
def test_provider():
    try:
        with svc.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            config = svc.setting(db, 'text')
            svc.text_client(config)
            if db.execute("SELECT 1 FROM creative_tasks WHERE action='test' AND status IN ('pending','running')").fetchone():
                raise svc.ProviderError('Tes koneksi masih berlangsung.')
            db.execute("INSERT INTO creative_tasks(action,config_revision) VALUES('test',?)", (config['revision'],))
    except svc.ProviderError as exc:
        flash(f'Tes koneksi tidak dijalankan: {exc}', 'error')
    except STORAGE_ERRORS:
        flash('Tes koneksi tidak dapat dijadwalkan. Penyimpanan lokal tidak tersedia.', 'error')
    else:
        return redirect(url_for('.providers', _anchor='connection-test'), code=303)
    return redirect(url_for('.providers'), code=303)


@bp.route('/projects', methods=['GET', 'POST'])
def projects():
    if request.method == 'POST':
        name, brief = (request.form.get(k, '').strip() for k in ('name', 'brief'))
        brief = ' '.join(brief.split())
        try:
            require_text(name, 'Nama proyek', 120)
            require_text(brief, 'Brief', 2000)
        except ValueError as exc:
            flash(str(exc), 'error')
            return redirect(url_for('.projects'))
        with svc.connect() as db:
            item_id = db.execute('INSERT INTO creative_projects(name,brief,renderer_id) VALUES(?,?,?)',
                                 (name, brief, svc.DEFAULT_RENDERER)).lastrowid
        return redirect(url_for('.project', item_id=item_id))
    with svc.connect() as db:
        rows = db.execute('SELECT id,name,story IS NOT NULL AS has_story,storyboard IS NOT NULL AS has_board,approval '
                          'FROM creative_projects WHERE id NOT IN (SELECT creative_id FROM studio_productions) '
                          'ORDER BY id DESC').fetchall()
    return render_template('creative_projects.html', projects=rows)


@bp.get('/projects/<int:item_id>')
def project(item_id):
    from studio_web import context_for

    if not 0 < item_id < 2**63:
        abort(404)
    with svc.connect() as db:
        link = db.execute('SELECT episode_id FROM studio_productions WHERE creative_id=?', (item_id,)).fetchone()
    if link:
        project, episode, _ = context_for(link['episode_id'])
        return redirect(url_for('studio.production', project_id=project['id'], episode_id=episode['id']))
    return render_studio(item_id)


def render_studio(item_id, *, project=None, episode=None, assets=()):
    with svc.connect() as db:
        item = item_for(db, item_id)
        tasks = db.execute('SELECT * FROM creative_tasks WHERE project_id=? ORDER BY id DESC', (item_id,)).fetchall()
        status = can_use(svc.setting(db, 'text'))
    profile, plan, digest, rendered_frames = None, None, None, None
    if episode:
        try:
            profile = svc.checked_profile(item)
        except (KeyError, OSError, ValueError):
            flash('Profil renderer tidak tersedia.', 'error')
    if item['storyboard']:
        try:
            plan = svc.plan_for(item)
            digest = review_hash(plan)
        except (KeyError, OSError, ValueError):
            flash('Profil storyboard tidak bisa diverifikasi; persetujuan dan render dinonaktifkan.', 'error')
    active_render = next((task for task in tasks if task['action'] == 'render' and task['status'] == 'running'), None)
    if active_render and plan:
        frames_dir = svc.output_dir(active_render['id']) / 'frames'
        rendered_frames = min(plan['frame_count'], sum(1 for _ in frames_dir.glob('[0-9][0-9][0-9][0-9].png')))
    return render_template('creative_project.html', item=item, tasks=tasks, issue=status, plan=plan, digest=digest,
                           active=any(t['status'] in ('pending', 'running') for t in tasks), labels=LABELS,
                           rendered_frames=rendered_frames, studio_project=project, episode=episode,
                           assets=assets, profile=profile, baseline_renderer=svc.DEFAULT_RENDERER,
                           story=json.loads(item['story']) if item['story'] else None, operations=svc.OPERATIONS,
                           story_receipt=json.loads(item['story_receipt']) if item['story_receipt'] else None,
                           board_receipt=json.loads(item['board_receipt']) if item['board_receipt'] else None)


@bp.post('/projects/<int:item_id>/<action>')
def advance(item_id, action):
    from studio_web import board_reference, context_for, production_brief

    context = None
    if action not in ('story', 'manual-story', 'board', 'revise', 'approve', 'render'):
        abort(404)
    try:
        with svc.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            item = item_for(db, item_id)
            link = db.execute('SELECT episode_id FROM studio_productions WHERE creative_id=?', (item_id,)).fetchone()
            context = context_for(link['episode_id']) if link else None
            if db.execute("SELECT 1 FROM creative_tasks WHERE project_id=? AND status IN ('pending','running')",
                          (item_id,)).fetchone():
                raise ValueError('Tunggu tugas aktif selesai.')
            if action == 'manual-story':
                if not context:
                    abort(404)
                profile = svc.checked_profile(item)
                story = dict(title=request.form.get('title', '').strip(), synopsis=request.form.get('synopsis', '').strip(),
                             beats=[dict(shot_id=shot['shot_id'], beat=request.form.get(f'beat_{i}', '').strip())
                                    for i, shot in enumerate(profile['shots'])])
                validate_story(story, profile)
                if item['story'] and json.loads(item['story']) == story:
                    flash('Tidak ada perubahan cerita.', 'success')
                else:
                    db.execute('UPDATE creative_projects SET story=?,story_receipt=?,profile_hash=?,original_board=NULL,'
                               'storyboard=NULL,board_receipt=NULL,approval=NULL WHERE id=?',
                               (svc.dumps(story), svc.dumps({'source': 'manual'}), review_hash(profile), item_id))
                    flash('Cerita tersimpan. Buat storyboard baru sebelum menyetujui dan merender.', 'success')
            elif action in ('story', 'board'):
                if (action == 'story' and item['story'] and not context) or (action == 'board' and not item['story']):
                    raise ValueError('Tahap ini belum tersedia atau sudah selesai.')
                if action == 'board' and item['storyboard']:
                    if not context or request.form.get('revision') != review_hash(svc.plan_for(item)):
                        raise ValueError('Tinjau versi storyboard tersimpan sebelum membuat ulang.')
                config = svc.setting(db, 'text')
                svc.text_client(config)
                snapshot = None
                if context:
                    project, episode, assets = context
                    story = json.loads(item['story']) if item['story'] else None
                    snapshot = {'brief': production_brief(project, episode, story)} if action == 'story' else {
                        'reference': board_reference(project, episode, assets)}
                db.execute('INSERT INTO creative_tasks(project_id,action,config_revision,snapshot) VALUES(?,?,?,?)',
                           (item_id, action, config['revision'], svc.dumps(snapshot) if snapshot else None))
                flash('Pekerjaan masuk antrean.', 'success')
            else:
                if not item['storyboard']:
                    raise ValueError('Storyboard belum tersedia.')
                plan = svc.plan_for(item)
                digest = review_hash(plan)
                if request.form.get('revision') != digest:
                    raise ValueError('Versi storyboard berubah. Tinjau ulang sebelum melanjutkan.')
                if action == 'revise':
                    board = json.loads(item['storyboard'])
                    for n, panel in enumerate(board['panels']):
                        for field in ('scene', 'action_description', 'narration'):
                            panel[field] = request.form.get(f'{field}_{n}', '').strip()
                    new_plan = svc.plan_for(item, board)
                    if review_hash(new_plan) != digest:
                        db.execute('UPDATE creative_projects SET storyboard=?,approval=NULL WHERE id=?', (svc.dumps(board), item_id))
                        flash('Revisi tersimpan. Persetujuan lama tidak berlaku.', 'success')
                    else:
                        flash('Tidak ada perubahan storyboard.', 'success')
                elif action == 'approve':
                    db.execute('UPDATE creative_projects SET approval=? WHERE id=?', (digest, item_id))
                    flash('Versi storyboard ini disetujui. Render belum dimulai.', 'success')
                else:
                    if item['approval'] != digest:
                        raise ValueError('Setujui versi storyboard ini sebelum render.')
                    story_meta, board_meta = (json.loads(item[k]) for k in ('story_receipt', 'board_receipt'))
                    snapshot = dict(story=json.loads(item['story']), board=json.loads(item['storyboard']),
                                    approval=digest, renderer_id=item['renderer_id'], profile_sha256=item['profile_hash'],
                                     storyboard_sha256=review_hash(json.loads(item['original_board'])),
                                     source=story_meta.get('source', 'text_ai'),
                                    story_response=story_meta, storyboard_response=board_meta)
                    db.execute("INSERT INTO creative_tasks(project_id,action,snapshot) VALUES(?,'render',?)",
                               (item_id, svc.dumps(snapshot)))
                    flash('Render versi disetujui masuk antrean.', 'success')
    except ValueError as exc:
        flash(str(exc), 'error')
    except (KeyError, OSError):
        flash('Profil visual tidak bisa dibaca.', 'error')
    if context:
        project, episode, _ = context
        return redirect(url_for('studio.production', project_id=project['id'], episode_id=episode['id']), code=303)
    return redirect(url_for('.project', item_id=item_id))


@bp.get('/videos')
def videos():
    from database import connect

    with svc.connect() as db:
        rows = db.execute("SELECT t.id,t.project_id,t.status,t.created_at,p.name,s.episode_id FROM creative_tasks t "
                          "JOIN creative_projects p ON p.id=t.project_id LEFT JOIN studio_productions s ON s.creative_id=p.id "
                          "WHERE t.action='render' ORDER BY t.id DESC").fetchall()
    with connect() as db:
        episodes = {row['id']: row for row in db.execute('SELECT e.id,e.title,e.project_id,p.name FROM episodes e '
                                                       'JOIN projects p ON p.id=e.project_id')}
        legacy = db.execute("SELECT id,episode_id FROM jobs WHERE status='Completed' ORDER BY id DESC").fetchall()
    storyboards = {row['id'] for row in rows if row['status'] == 'done' and
                   (svc.output_dir(row['id']) / 'storyboard-3x3.png').is_file()}
    return render_template('creative_videos.html', jobs=rows, labels=LABELS, episodes=episodes,
                           storyboards=storyboards, legacy=legacy)


@bp.get('/videos/<int:task_id>')
def video(task_id):
    with svc.connect() as db:
        task_for(db, task_id)
    path = svc.output_dir(task_id) / 'result.mp4'
    if not path.is_file() or not path.resolve().is_relative_to(svc.DATA / 'creative-renders'):
        abort(404)
    return send_file(path, mimetype='video/mp4', as_attachment=request.args.get('download') == '1',
                     download_name=f'creative-{task_id}.mp4')


@bp.get('/videos/<int:task_id>/storyboard')
def rendered_storyboard(task_id):
    with svc.connect() as db:
        task_for(db, task_id)
    path = svc.output_dir(task_id) / 'storyboard-3x3.png'
    if not path.is_file() or not path.resolve().is_relative_to(svc.DATA / 'creative-renders'):
        abort(404)
    return send_file(path, mimetype='image/png')


@bp.get('/videos/baseline')
def baseline():
    # Explicit public-in-this-local-app allowlist, never an arbitrary filesystem path.
    path = svc.RENDERERS[svc.DEFAULT_RENDERER].VISUAL / 'result.mp4'
    if not path.is_file():
        abort(404)
    return send_file(path, mimetype='video/mp4')


@bp.get('/storyboard-reference')
def storyboard_reference():
    path = svc.RENDERERS[svc.DEFAULT_RENDERER].VISUAL / 'storyboard-3x3.png'
    if not path.is_file():
        abort(404)
    return send_file(path, mimetype='image/png')