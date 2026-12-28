"""Project and episode library over existing production and asset databases."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import creative_service as svc
from database import connect


bp = Blueprint('studio', __name__, url_prefix='/studio')
GENRES = ('Film pendek', 'Serial', 'Stickman / 2D', '3D Cartoon', 'Vehicle / Automotive',
          'Blocky / Game-style', 'Simulation', 'Explainer', 'Lainnya')
COVER_FIELDS = (('cover_id', 'image'),)
EPISODE_ASSETS = (*COVER_FIELDS, ('voice_id', 'audio'), ('music_id', 'audio'))


def renderer_name(renderer_id):
    if renderer_id == svc.DEFAULT_RENDERER:
        return '3D Cartoon · Roki'
    return renderer_id or 'Belum dipilih'


def scoped(db, project_id, episode_id=None):
    if not 0 < project_id < 2**63 or (episode_id is not None and not 0 < episode_id < 2**63):
        abort(404)
    project = db.execute('SELECT p.*,d.genre,d.renderer_id,d.characters,d.locations,d.visual_style,d.cover_id '
                         'FROM projects p LEFT JOIN studio_project_details d ON p.id=d.project_id WHERE p.id=?',
                         (project_id,)).fetchone()
    if not project:
        abort(404)
    if episode_id is None:
        return project, None
    episode = db.execute('SELECT e.*,d.story_text,d.characters,d.locations,d.sound_notes,d.target_seconds,'
                         'd.cover_id,d.voice_id,d.music_id FROM episodes e LEFT JOIN studio_episode_details d '
                         'ON e.id=d.episode_id WHERE e.id=? AND e.project_id=?', (episode_id, project_id)).fetchone()
    if not episode:
        abort(404)
    return project, episode


def site_assets(db, project_id, episode_id=None):
    return db.execute('SELECT id,name,kind,episode_id FROM assets WHERE project_id=? '
                      'AND (episode_id IS NULL OR episode_id=?) ORDER BY id DESC', (project_id, episode_id)).fetchall()


def text(name, label, limit, required=False, multiline=False):
    value = request.form.get(name, '').strip()
    if (len(value) > limit or (required and not value) or
            any(not c.isprintable() and not (multiline and c in '\r\n\t') for c in value)):
        raise ValueError(f'{label}: isi teks valid, maksimal {limit} karakter.')
    return value


def asset_ids(rows, fields):
    result = []
    for field, kind in fields:
        value = request.form.get(field, '')
        if not value:
            result.append(None)
        else:
            row = next((row for row in rows if str(row['id']) == value and row['kind'] == kind), None)
            if not row:
                raise ValueError('Pilih aset dengan jenis yang sesuai dari proyek atau episode ini.')
            result.append(row['id'])
    return result


def project_fields():
    name = text('name', 'Judul proyek', 120, True)
    description = text('description', 'Deskripsi proyek', 2000, multiline=True)
    genre, renderer = request.form.get('genre'), request.form.get('renderer_id', '')
    if genre not in GENRES or (renderer and renderer not in svc.RENDERERS):
        raise ValueError('Pilih genre dan renderer yang tersedia. Renderer boleh dipilih nanti.')
    notes = [text(key, label, 2000, multiline=True) for key, label in
             [('characters', 'Karakter'), ('locations', 'Lokasi'), ('visual_style', 'Gaya visual')]]
    return name, description, genre, renderer, *notes


def episode_fields():
    title = text('title', 'Judul episode', 120, True)
    synopsis = text('description', 'Sinopsis', 2000, multiline=True)
    notes = [text(key, label, limit, multiline=True) for key, label, limit in
             [('story_text', 'Cerita lengkap', 12000), ('characters', 'Karakter episode', 2000),
              ('locations', 'Lokasi episode', 2000), ('sound_notes', 'Catatan suara', 2000)]]
    raw = request.form.get('target_seconds', '')
    if raw and (not raw.isascii() or not raw.isdecimal() or len(raw) > 4 or not 1 <= int(raw) <= 3600):
        raise ValueError('Durasi target harus 1–3600 detik.')
    return title, synopsis, *notes, int(raw) if raw else None


def episode_states():
    with svc.connect() as db:
        rows = db.execute('''SELECT s.episode_id,p.story,p.storyboard,p.approval,
            (SELECT status FROM creative_tasks WHERE project_id=p.id ORDER BY id DESC LIMIT 1) AS latest,
            EXISTS(SELECT 1 FROM creative_tasks WHERE project_id=p.id AND action='render' AND status='done') AS video
            FROM studio_productions s JOIN creative_projects p ON p.id=s.creative_id''').fetchall()
    labels = {}
    for row in rows:
        labels[row['episode_id']] = ('Sedang diproduksi' if row['latest'] in ('pending', 'running') else
                                     'Perlu perhatian' if row['latest'] == 'failed' else
                                     'Storyboard disetujui' if row['approval'] else
                                     'Review storyboard' if row['storyboard'] else
                                     'Cerita tersedia' if row['story'] else 'Dalam pengembangan', bool(row['video']))
    return labels


def library():
    with connect() as db:
        projects = db.execute('SELECT p.*,d.genre,d.renderer_id,d.cover_id FROM projects p '
                              'LEFT JOIN studio_project_details d ON p.id=d.project_id ORDER BY p.id DESC').fetchall()
        episodes = db.execute('SELECT id,project_id FROM episodes').fetchall()
        legacy_video = {row[0] for row in db.execute("SELECT DISTINCT episode_id FROM jobs WHERE status='Completed'")}
    states, cards = episode_states(), []
    grouped = {}
    for episode in episodes:
        grouped.setdefault(episode['project_id'], []).append(episode['id'])
    for project in projects:
        ids = grouped.get(project['id'], [])
        labels = [states.get(i, ('Draf', False))[0] for i in ids]
        videos = sum(i in legacy_video or states.get(i, ('', False))[1] for i in ids)
        status = next((label for label in ('Sedang diproduksi', 'Perlu perhatian', 'Review storyboard') if label in labels),
                      'Video tersedia' if videos else 'Dalam pengembangan' if ids else 'Belum ada episode')
        cards.append(dict(project, count=len(ids), status=status))
    with svc.connect() as db:
        archives = db.execute('SELECT id,name FROM creative_projects WHERE id NOT IN '
                              '(SELECT creative_id FROM studio_productions) ORDER BY id DESC').fetchall()
    return render_template('studio_library.html', projects=cards, archives=archives, renderer_name=renderer_name)


@bp.route('/projects/new', methods=['GET', 'POST'])
def new_project():
    if request.method == 'POST':
        try:
            name, description, *details = project_fields()
            with connect() as db:
                project_id = db.execute('INSERT INTO projects(name,description) VALUES(?,?)', (name, description)).lastrowid
                save_project_details(db, project_id, details, None)
            flash('Proyek dibuat. Tambahkan episode atau unggah poster.', 'success')
            return redirect(url_for('.project', project_id=project_id), code=303)
        except ValueError as exc:
            flash(str(exc), 'error')
    return render_template('studio_new.html', genres=GENRES, renderers=svc.RENDERERS, renderer_name=renderer_name,
                           draft=request.form), (422 if request.method == 'POST' else 200)


def save_project_details(db, project_id, details, cover):
    db.execute('INSERT INTO studio_project_details VALUES(?,?,?,?,?,?,?) ON CONFLICT(project_id) DO UPDATE SET '
               'genre=excluded.genre,renderer_id=excluded.renderer_id,characters=excluded.characters,'
               'locations=excluded.locations,visual_style=excluded.visual_style,cover_id=excluded.cover_id',
               (project_id, *details, cover))


@bp.route('/projects/<int:project_id>', methods=['GET', 'POST'])
def project(project_id):
    with connect() as db:
        project, _ = scoped(db, project_id)
        assets = site_assets(db, project_id)
        if request.method == 'POST':
            try:
                name, description, *details = project_fields()
                cover, = asset_ids(assets, COVER_FIELDS)
                # Existing episode work keeps its renderer even when the project default changes.
                db.execute('UPDATE projects SET name=?,description=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',
                           (name, description, project_id))
                save_project_details(db, project_id, details, cover)
            except ValueError as exc:
                flash(str(exc), 'error')
            else:
                flash('Detail proyek tersimpan.', 'success')
                return redirect(url_for('.project', project_id=project_id), code=303)
        episodes = db.execute('SELECT * FROM episodes WHERE project_id=? ORDER BY id', (project_id,)).fetchall()
    return render_template('studio_project.html', project=project, assets=assets, episodes=episodes,
                           genres=GENRES, renderers=svc.RENDERERS, renderer_name=renderer_name,
                           states=episode_states(), draft=request.form if request.method == 'POST' else project), (
                               422 if request.method == 'POST' else 200)


@bp.post('/projects/<int:project_id>/episodes')
def new_episode(project_id):
    with connect() as db:
        scoped(db, project_id)
        try:
            title = text('title', 'Judul episode', 120, True)
        except ValueError as exc:
            flash(str(exc), 'error')
            return redirect(url_for('.project', project_id=project_id), code=303)
        episode_id = db.execute('INSERT INTO episodes(project_id,title) VALUES(?,?)', (project_id, title)).lastrowid
    return redirect(url_for('.episode', project_id=project_id, episode_id=episode_id), code=303)


@bp.route('/projects/<int:project_id>/episodes/<int:episode_id>', methods=['GET', 'POST'])
def episode(project_id, episode_id):
    with connect() as db:
        project, episode = scoped(db, project_id, episode_id)
        assets = site_assets(db, project_id, episode_id)
        if request.method == 'POST':
            try:
                title, synopsis, *details = episode_fields()
                selected = asset_ids(assets, EPISODE_ASSETS)
                db.execute('UPDATE episodes SET title=?,description=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',
                           (title, synopsis, episode_id))
                db.execute('INSERT INTO studio_episode_details VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(episode_id) '
                           'DO UPDATE SET story_text=excluded.story_text,characters=excluded.characters,'
                           'locations=excluded.locations,sound_notes=excluded.sound_notes,target_seconds=excluded.target_seconds,'
                           'cover_id=excluded.cover_id,voice_id=excluded.voice_id,music_id=excluded.music_id',
                           (episode_id, *details, *selected))
            except ValueError as exc:
                flash(str(exc), 'error')
            else:
                flash('Detail episode tersimpan.', 'success')
                return redirect(url_for('.episode', project_id=project_id, episode_id=episode_id), code=303)
        old_jobs = db.execute('SELECT id,status FROM jobs WHERE episode_id=? ORDER BY id DESC', (episode_id,)).fetchall()
    with svc.connect() as db:
        production = db.execute('SELECT s.creative_id,p.renderer_id FROM studio_productions s JOIN creative_projects p '
                                'ON p.id=s.creative_id WHERE s.episode_id=?', (episode_id,)).fetchone()
        results = db.execute("SELECT t.id,t.status FROM creative_tasks t JOIN studio_productions s ON s.creative_id=t.project_id "
                             "WHERE s.episode_id=? AND t.action='render' ORDER BY t.id DESC", (episode_id,)).fetchall()
    return render_template('studio_episode.html', project=project, episode=episode, assets=assets,
                           production=production, renderer_name=renderer_name, legacy_jobs=old_jobs, results=results,
                           draft=request.form if request.method == 'POST' else episode), (
                               422 if request.method == 'POST' else 200)


@bp.route('/projects/<int:project_id>/episodes/<int:episode_id>/production', methods=['GET', 'POST'])
def production(project_id, episode_id):
    from creative_web import render_studio

    with connect() as db:
        project, episode = scoped(db, project_id, episode_id)
        assets = site_assets(db, project_id, episode_id)
    with svc.connect() as db:
        if request.method == 'POST':
            db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT creative_id FROM studio_productions WHERE episode_id=?', (episode_id,)).fetchone()
        if not row and request.method == 'POST':
            if project['renderer_id'] not in svc.RENDERERS:
                flash('Pilih renderer yang terpasang di detail proyek.', 'error')
                return redirect(url_for('.episode', project_id=project_id, episode_id=episode_id), code=303)
            brief = production_brief(project, episode)
            item_id = db.execute('INSERT INTO creative_projects(name,brief,renderer_id) VALUES(?,?,?)',
                                 (episode['title'], brief, project['renderer_id'])).lastrowid
            db.execute('INSERT INTO studio_productions VALUES(?,?)', (episode_id, item_id))
        else:
            item_id = row['creative_id'] if row else None
    if request.method == 'POST':
        return redirect(url_for('.production', project_id=project_id, episode_id=episode_id), code=303)
    if item_id is None:
        return redirect(url_for('.episode', project_id=project_id, episode_id=episode_id), code=303)
    return render_studio(item_id, project=project, episode=episode, assets=assets)


def production_brief(project, episode, story=None):
    draft = ' '.join(filter(None, (episode['story_text'], episode['description'], episode['title'])))
    idea = draft[:1450]
    if story:
        beats = ' '.join(b['beat'] for b in story['beats'])
        idea = f"Kembangkan cerita: {story['synopsis'][:300]} {beats[:650]} Materi episode: {draft[:440]}"
    context = ' '.join(filter(None, (project['description'], project['characters'], episode['characters'],
                                      project['locations'], episode['locations'], project['visual_style'])))
    return ' '.join(f'{idea} Konteks proyek: {context[:450]}'.split())[:2000]


def context_for(episode_id):
    with connect() as db:
        row = db.execute('SELECT project_id FROM episodes WHERE id=?', (episode_id,)).fetchone()
        if not row:
            abort(404)
        project, episode = scoped(db, row['project_id'], episode_id)
        return project, episode, site_assets(db, row['project_id'], episode_id)


def board_reference(project, episode, assets):
    selected = {episode[k] for k, _ in EPISODE_ASSETS} | {project['cover_id']}
    return {'karakter': [x[:300] for x in (project['characters'], episode['characters']) if x],
            'lokasi': [x[:300] for x in (project['locations'], episode['locations']) if x],
            'gaya': (project['visual_style'] or '')[:300], 'suara': (episode['sound_notes'] or '')[:300],
            'referensi': [{'jenis': row['kind'], 'nama': row['name'],
                          'peran': [role for key, role in (('cover_id', 'gambar episode'), ('voice_id', 'narasi'),
                                                          ('music_id', 'musik/efek')) if row['id'] == episode[key]] +
                                   (['poster proyek'] if row['id'] == project['cover_id'] else [])}
                          for row in assets if row['id'] in selected]}