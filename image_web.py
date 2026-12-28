"""Scoped Creative Brain image conversations and review actions."""
import json
import os
import sqlite3

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
from werkzeug.exceptions import HTTPException

import assets
import creative_service as svc
import image_ai as ai
from database import connect
from studio_web import scoped, text


bp = Blueprint('images', __name__, url_prefix='/studio')


@bp.after_request
def protect(response):
    response.headers.update({'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY'})
    return response


TURN_SQL = ('SELECT i.*,t.status,t.message,t.result FROM image_turns i JOIN creative_tasks t ON t.id=i.task_id '
            'WHERE i.project_id=? AND i.episode_id IS ?')


def turn_for(db, project, episode, task_id):
    row = db.execute(TURN_SQL + ' AND i.task_id=?', (project, episode, task_id)).fetchone()
    return row or abort(404)


def latest_test(db, config):
    return db.execute("SELECT id,status,message FROM creative_tasks WHERE action='image_test' AND config_revision=? "
                      'ORDER BY id DESC LIMIT 1', (config['revision'],)).fetchone()


def inspect_saved(config):
    client = ai.ImageClient(config, require_model=False, require_key=False)
    catalog = client.catalog()
    info, issue = None, None
    if client.model:
        try:
            info = client.details()
        except svc.ProviderError as exc:
            issue = str(exc)
    return {'catalog': catalog[:200], 'count': len(catalog), 'listed': client.model in catalog, 'info': info, 'issue': issue}


@bp.post('/image-provider/<action>')
def provider(action):
    if action not in ('inspect', 'test'):
        abort(404)
    try:
        with svc.connect() as db:
            config = svc.setting(db, 'image')
            if action == 'test':
                db.execute('BEGIN IMMEDIATE')
                config = svc.setting(db, 'image')
                ai.ImageClient(config)
                if db.execute("SELECT 1 FROM creative_tasks WHERE action='image_test' AND status IN ('pending','running')").fetchone():
                    raise svc.ProviderError('Tes Image AI masih berlangsung.')
                db.execute("INSERT INTO creative_tasks(action,config_revision) VALUES('image_test',?)", (config['revision'],))
                flash('Tes generasi gambar masuk antrean Creative Brain.', 'success')
        if action == 'inspect':
            return render_template('image_catalog.html', check=inspect_saved(config), model=svc.public_setting(config)['model'])
    except svc.ProviderError as exc:
        flash(str(exc), 'error')
    except (OSError, sqlite3.Error):
        flash('Penyimpanan lokal Image AI tidak tersedia.', 'error')
    return redirect(url_for('creative.providers', _anchor='image'), code=303)


def image_preview(task_id):
    try:
        path = ai.draft_file(task_id, 'preview.png')
    except svc.ProviderError:
        abort(404)
    return send_file(path, mimetype='image/png', conditional=True)


@bp.get('/image-provider/test/<int:task_id>/preview')
def test_preview(task_id):
    with svc.connect() as db:
        probe = latest_test(db, svc.setting(db, 'image'))
        if not probe or task_id != probe['id'] or probe['status'] != 'done':
            abort(404)
    return image_preview(task_id)


def scope_url(endpoint, project_id, episode_id, **extra):
    return url_for(endpoint, project_id=project_id, **({'episode_id': episode_id} if episode_id is not None else {}), **extra)


@bp.route('/projects/<int:project_id>/images', methods=['GET', 'POST'])
@bp.route('/projects/<int:project_id>/episodes/<int:episode_id>/images', methods=['GET', 'POST'])
def conversation(project_id, episode_id=None):
    with connect() as db:
        project, episode = scoped(db, project_id, episode_id)
        references = ai.scope_rows(db, project_id, episode_id)
        saved = dict(db.execute('SELECT v.task_id,v.asset_id FROM image_asset_versions v JOIN assets a ON a.id=v.asset_id '
                                'WHERE a.project_id=? AND a.episode_id IS ?', (project_id, episode_id)).fetchall())
    if request.method == 'POST':
        try:
            enqueue(project, episode, references)
            flash('Permintaan gambar masuk antrean Creative Brain.', 'success')
        except (ValueError, svc.ProviderError) as exc:
            flash(str(exc), 'error')
        except (OSError, sqlite3.Error):
            flash('Permintaan gambar tidak dapat disimpan.', 'error')
        return redirect(scope_url('.conversation', project_id, episode_id), code=303)
    with svc.connect() as db:
        config = svc.setting(db, 'image')
        probe = latest_test(db, config)
        history = db.execute(TURN_SQL + ' ORDER BY i.task_id DESC', (project_id, episode_id)).fetchall()
    issue = None
    try:
        ai.ImageClient(config)
    except svc.ProviderError as exc:
        issue = str(exc)
    return render_template('image_conversation.html', project=project, episode=episode, references=references,
                           saved=saved, history=history, issue=issue, probe=probe, scope_url=scope_url,
                           labels={'pending': 'Antrean', 'running': 'Berjalan', 'done': 'Preview tersedia', 'failed': 'Gagal'},
                           review_labels={'draft': 'Draf', 'approved': 'Disetujui', 'rejected': 'Ditolak'})


def enqueue(project, episode, references):
    name = text('name', 'Nama aset', 120, required=True)
    if assets.has_controls(name):
        raise ValueError('Nama aset tidak boleh memuat karakter kontrol.')
    prompt = text('prompt', 'Pesan gambar', 4000, required=True, multiline=True)
    project_id, episode_id = project['id'], episode['id'] if episode else None
    ref = request.form.get('reference_id', '')
    reference = next((r['id'] for r in references if str(r['id']) == ref), None)
    if ref and not reference:
        raise ValueError('Pilih gambar dari aset bersama atau aset episode ini.')
    parent_id = assets.field_id(request.form.get('parent_id', ''), optional=True)
    edit_parent = request.form.get('edit_parent') == '1'
    if edit_parent and (not parent_id or reference):
        raise ValueError('Pilih satu sumber gambar untuk edit.')
    with svc.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        config = svc.setting(db, 'image')
        ai.ImageClient(config)
        if db.execute("SELECT 1 FROM image_turns i JOIN creative_tasks t ON i.task_id=t.id WHERE "
                      "i.project_id=? AND i.episode_id IS ? AND t.status IN ('pending','running')",
                      (project_id, episode_id)).fetchone():
            raise ValueError('Tunggu permintaan gambar sebelumnya selesai.')
        context = []
        if parent_id:
            parent = turn_for(db, project_id, episode_id, parent_id)
            if parent['status'] != 'done':
                raise ValueError('Versi induk belum memiliki preview.')
            for _ in range(3):
                context.append(parent['prompt'][:1400])
                if not parent['parent_id']:
                    break
                parent = turn_for(db, project_id, episode_id, parent['parent_id'])
            context = ['Instruksi versi sebelumnya (terlama dahulu):\n' + '\n'.join(reversed(context))]
        if request.form.get('include_context') == '1':
            notes = [project[k] for k in ('name', 'description', 'characters', 'locations', 'visual_style') if project[k]]
            if episode:
                notes += [episode[k] for k in ('title', 'description', 'characters', 'locations', 'story_text') if episode[k]]
                row = db.execute('SELECT p.story FROM studio_productions s JOIN creative_projects p ON p.id=s.creative_id '
                                 'WHERE s.episode_id=?', (episode_id,)).fetchone()
                if row and row['story']:
                    notes.insert(0, 'Cerita Creative Brain: ' + json.loads(row['story'])['synopsis'])
            context.insert(0, 'Konteks visual proyek/episode:\n' + '\n'.join(n[:650] for n in notes)[:4000])
        final_prompt = '\n\n'.join([*context, 'Instruksi gambar terbaru:\n' + prompt]) if context else prompt
        if any(svc.value_has_key(final_prompt + '\n' + name, key)
               for family in svc.FAMILIES for key in svc.setting_keys(svc.setting(db, family)) if key):
            raise ValueError('Jangan masukkan API Key ke nama, pesan, atau konteks gambar.')
        snapshot = svc.dumps(dict(project=project_id, episode=episode_id, prompt=final_prompt,
                                  reference_id=reference, reference_turn=parent_id if edit_parent else None))
        task_id = db.execute("INSERT INTO creative_tasks(action,config_revision,snapshot) VALUES('image_generate',?,?)",
                             (config['revision'], snapshot)).lastrowid
        db.execute('INSERT INTO image_turns(task_id,project_id,episode_id,name,prompt,parent_id) VALUES(?,?,?,?,?,?)',
                   (task_id, project_id, episode_id, name, prompt, parent_id))


@bp.get('/projects/<int:project_id>/images/<int:task_id>/preview')
@bp.get('/projects/<int:project_id>/episodes/<int:episode_id>/images/<int:task_id>/preview')
def preview(project_id, task_id, episode_id=None):
    with connect() as db:
        scoped(db, project_id, episode_id)
    if not 0 < task_id < 2**63:
        abort(404)
    with svc.connect() as db:
        if turn_for(db, project_id, episode_id, task_id)['status'] != 'done':
            abort(404)
    return image_preview(task_id)


@bp.post('/projects/<int:project_id>/images/<int:task_id>/<action>')
@bp.post('/projects/<int:project_id>/episodes/<int:episode_id>/images/<int:task_id>/<action>')
def review(project_id, task_id, action, episode_id=None):
    if action not in ('approve', 'reject', 'save') or not 0 < task_id < 2**63:
        abort(404)
    with connect() as db:
        scoped(db, project_id, episode_id)
    try:
        with svc.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = turn_for(db, project_id, episode_id, task_id)
            if row['status'] != 'done':
                raise svc.ProviderError('Preview gambar belum tersedia.')
            if action == 'save':
                if row['review'] != 'approved':
                    raise svc.ProviderError('Setujui versi gambar sebelum memasukkannya ke pustaka aset.')
                publish(row)
                flash('Versi gambar tersimpan di pustaka aset.', 'success')
            else:
                with connect() as library:
                    saved = library.execute('SELECT 1 FROM image_asset_versions WHERE task_id=?', (task_id,)).fetchone()
                if saved:
                    raise svc.ProviderError('Versi sudah menjadi aset. Buat revisi untuk versi baru.')
                db.execute('UPDATE image_turns SET review=? WHERE task_id=?',
                           ('approved' if action == 'approve' else 'rejected', task_id))
                flash('Gambar disetujui.' if action == 'approve' else 'Gambar ditolak; bukti tetap tersimpan.', 'success')
    except svc.ProviderError as exc:
        flash(str(exc), 'error')
    except HTTPException as exc:
        if exc.code == 404:
            raise
        flash('Versi gambar tidak dapat disimpan: ' + str(exc.description), 'error')
    except (OSError, sqlite3.Error):
        flash('Penyimpanan versi gambar tidak tersedia.', 'error')
    return redirect(scope_url('.conversation', project_id, episode_id, _anchor=f"image-{task_id}"), code=303)


def publish(row):
    with connect() as db:
        if db.execute('SELECT 1 FROM image_asset_versions WHERE task_id=?', (row['task_id'],)).fetchone():
            return
    fmt = json.loads(row['result'])['format']
    if fmt not in ('png', 'jpg', 'webp'):
        raise svc.ProviderError('Format gambar tidak didukung.')
    source = ai.draft_file(row['task_id'], f'original.{fmt}')
    try:
        fd = assets.lock_upload()
    except BlockingIOError:
        raise svc.ProviderError('Upload lain sedang berlangsung. Coba simpan lagi.') from None
    except assets.Invalid:
        raise svc.ProviderError('Penyimpanan pustaka aset tidak valid.') from None
    try:
        with source.open('rb') as file:
            assets.persist_asset(row['project_id'], row['episode_id'], assets.display_name(row['name']),
                                 f"image-ai-{row['task_id']}.{fmt}", fmt, file, image_task=row['task_id'])
    finally:
        os.close(fd)