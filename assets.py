"""Local asset library. Published files precede the SQLite metadata commit."""
import fcntl
import hashlib
import os
import shutil
import sqlite3
import stat
import struct
import subprocess
import tempfile
import unicodedata
import uuid
from pathlib import Path

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template,
                   request, send_file, url_for)
from werkzeug.formparser import FormDataParser, MultiPartParser
from werkzeug.exceptions import HTTPException

from database import DATA, connect
from stage3.validation import FORMATS, MIB, Invalid, validate

bp = Blueprint('assets', __name__, url_prefix='/assets')
ROOT = DATA / 'assets'
QUOTA = 10 * 1024 * MIB
RESERVE = 5 * 1024 * MIB
REQUEST_LIMIT = 251 * MIB


class InsufficientStorage(HTTPException):
    code = 507
    description = 'Ruang penyimpanan tidak cukup'


class UploadParts(MultiPartParser):
    streams = None

    def start_file_streaming(self, event, total_content_length):
        if '\\' in event.headers.get('Content-Disposition', ''):
            abort(400, 'Nama file tidak valid')
        stream = super().start_file_streaming(event, total_content_length)
        self.streams.append(stream)
        return stream


class UploadFormParser(FormDataParser):
    def _parse_multipart(self, stream, mimetype, content_length, options):
        # Werkzeug's default 64 KiB read plus boundary carry-over exceeds a
        # 64 KiB decoder limit for large files. Smaller reads retain that limit.
        parser = UploadParts(stream_factory=self.stream_factory, cls=self.cls,
                                 max_form_memory_size=self.max_form_memory_size,
                                 max_form_parts=self.max_form_parts, buffer_size=16*1024)
        parser.streams = []
        try:
            boundary = options.get('boundary', '').encode('ascii')
        except UnicodeError:
            abort(400, 'Boundary multipart tidak valid')
        # Werkzeug's own test encoder occasionally exceeds RFC's 70-byte
        # recommendation. Keep a bounded margin for local clients.
        if not 1 <= len(boundary) <= 128:
            abort(400, 'Boundary multipart tidak valid')
        try:
            form, files = parser.parse(stream, boundary, content_length)
        except OSError:
            for spool in parser.streams:
                spool.close()
            abort(507, 'Gagal menyimpan data sementara upload')
        except BaseException:
            for spool in parser.streams:
                spool.close()
            raise
        return stream, form, files


def secure_path(path):
    if not path.is_relative_to(ROOT) or '..' in path.parts:
        raise Invalid('Lokasi aset tidak valid')
    for part in (ROOT, *(ROOT.joinpath(*path.relative_to(ROOT).parts[:i])
                         for i in range(1, len(path.relative_to(ROOT).parts)+1))):
        if part.is_symlink():
            raise Invalid('Symlink aset ditolak')
    if path.resolve() != path:
        raise Invalid('Lokasi aset tidak valid')
    return path


def mkdir(path):
    secure_path(path)
    if path != ROOT and not path.parent.is_dir():
        mkdir(path.parent)
    path.mkdir(mode=0o700, exist_ok=True)
    secure_path(path)


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def lock_upload():
    mkdir(ROOT)
    fd = os.open(secure_path(ROOT / 'upload.lock'), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Invalid('Lock aset tidak valid')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BaseException:
        os.close(fd)
        raise
    return fd


def used_bytes():
    total = 0
    for directory, dirs, files in os.walk(ROOT, followlinks=False):
        for name in dirs + files:
            info = (Path(directory) / name).lstat()
            if stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode):
                total += max(info.st_size, info.st_blocks * 512)
    return total


def capacity(extra, temp=False):
    if used_bytes() + extra > QUOTA or shutil.disk_usage(ROOT).free < RESERVE + extra:
        abort(507, 'Kuota atau ruang penyimpanan aset tidak cukup')
    if temp and shutil.disk_usage(tempfile.gettempdir()).free < RESERVE + REQUEST_LIMIT:
        abort(507, 'Ruang sementara upload tidak cukup')


def before_upload():
    """Registered before the app's CSRF hook, before any multipart parsing."""
    if request.endpoint != 'assets.upload':
        return
    request.max_content_length = REQUEST_LIMIT
    request.max_form_memory_size = 65536
    request.max_form_parts = 8
    request.form_data_parser_class = UploadFormParser
    if request.mimetype != 'multipart/form-data':
        abort(415, 'Gunakan formulir multipart')
    try:
        g.asset_lock = lock_upload()
        # Spool and staging may share a filesystem. Reserve for both before parsing.
        capacity(0)
        if shutil.disk_usage(ROOT).free < RESERVE + 2*REQUEST_LIMIT + 4*MIB:
            abort(507, 'Ruang penyimpanan upload tidak cukup')
        capacity(0, temp=True)
    except BlockingIOError:
        abort(409, 'Upload lain sedang berlangsung')
    except Invalid as exc:
        abort(409, str(exc))
    except OSError:
        abort(507, 'Penyimpanan aset tidak tersedia')


def release_upload(_error):
    fd = g.pop('asset_lock', None)
    if fd is not None:
        os.close(fd)


def scope_path(project, episode):
    parent = ROOT / 'projects' / f'{project:06d}'
    return parent / 'shared' if episode is None else parent / 'episodes' / f'{episode:06d}'


def asset_file(row, preview=False):
    value = row['preview_path' if preview else 'storage_path']
    if not value or Path(value).is_absolute():
        raise Invalid('File aset tidak tersedia')
    path = secure_path(DATA / value)
    parent = scope_path(row['project_id'], row['episode_id'])
    token = path.parent.name
    if (path.parent.parent != parent or len(token) != 32 or any(c not in '0123456789abcdef' for c in token)
            or path.name != ('preview.png' if preview else f"original.{row['format']}") or not path.is_file()):
        raise Invalid('File aset tidak tersedia')
    if preview and (row['kind'] != 'image' or path.parent != (DATA / row['storage_path']).parent):
        raise Invalid('Preview tidak tersedia')
    return path


def report_orphans(app):
    try:
        fd = lock_upload()
    except BlockingIOError:
        return
    try:
        with connect() as db:
            rows = db.execute('SELECT * FROM assets').fetchall()
        known = set()
        for row in rows:
            for preview in (False, True) if row['preview_path'] else (False,):
                try:
                    known.add(asset_file(row, preview))
                except Invalid:
                    app.logger.warning('File aset #%s hilang/tidak valid (preview=%s)', row['id'], preview)
        for dirpath, dirs, files in os.walk(ROOT, followlinks=False):
            directory = Path(dirpath)
            if directory.parent == ROOT/'.staging' or (len(directory.name) == 32 and not any(p.parent == directory for p in known)):
                app.logger.warning('Direktori yatim/invalid aset: %r', str(directory.relative_to(ROOT)))
            for name in files + [d for d in dirs if (Path(dirpath)/d).is_symlink()]:
                path = Path(dirpath) / name
                if path != ROOT/'upload.lock' and path not in known:
                    app.logger.warning('File yatim/invalid aset: %r', str(path.relative_to(ROOT)))
    finally:
        os.close(fd)


def init_assets(app):
    app.config['ASSET_MANAGEMENT'] = True
    app.aborter.mapping[507] = InsufficientStorage
    app.register_blueprint(bp)
    app.before_request(before_upload)
    app.teardown_request(release_upload)
    try:
        report_orphans(app)
    except (Invalid, OSError, sqlite3.Error):
        app.logger.warning('Pemeriksaan penyimpanan aset gagal; data produksi tidak diubah')


def field_id(value, optional=False):
    if optional and not value:
        return None
    if not value or not value.isascii() or not value.isdecimal() or len(value) > 19 or not 0 < int(value) < 2**63:
        abort(400, 'ID tidak valid')
    return int(value)


def check_scope(db, project, episode):
    if project is not None and not db.execute('SELECT 1 FROM projects WHERE id=?', (project,)).fetchone():
        abort(404, 'Proyek tidak ditemukan')
    if episode is not None:
        row = db.execute('SELECT project_id FROM episodes WHERE id=?', (episode,)).fetchone()
        if row is None:
            abort(404, 'Episode tidak ditemukan')
        if project != row['project_id']:
            abort(400, 'Episode bukan milik proyek ini')


def has_controls(value):
    return any(unicodedata.category(c).startswith('C') for c in value)


def display_name(value):
    name = value.strip()
    if not 1 <= len(name) <= 120 or has_controls(value):
        abort(400, 'Nama aset wajib 1–120 karakter tanpa karakter kontrol')
    return name


def filename_format(name):
    if (not name or len(name.encode('utf-8')) > 255 or name.startswith('.') or name.endswith(('.', ' '))
            or '/' in name or '\\' in name or has_controls(name)):
        abort(400, 'Nama file tidak valid')
    fmt = Path(name).suffix.lower().removeprefix('.')
    if fmt not in FORMATS:
        abort(415, 'Format file tidak didukung')
    return fmt


@bp.get('')
def gallery():
    project = field_id(request.args.get('project_id'), True)
    episode = field_id(request.args.get('episode_id'), True)
    kind = request.args.get('kind', '')
    q = request.args.get('q', '').strip()
    page = field_id(request.args.get('page', '1'))
    if kind not in ('', 'image', 'audio', 'model') or len(q) > 120 or page > 1_000_000:
        abort(400, 'Filter tidak valid')
    if episode is not None and project is None:
        with connect() as db:
            row = db.execute('SELECT project_id FROM episodes WHERE id=?', (episode,)).fetchone()
            if row is None:
                abort(404)
            project = row['project_id']
    clauses, params = [], []
    for clause, value in [('a.project_id=?', project), ('(a.episode_id=? OR a.episode_id IS NULL)', episode),
                          ('a.kind=?', kind), ('instr(lower(a.name),lower(?))>0', q)]:
        if value is not None and value != '':
            clauses.append(clause)
            params.append(value)
    where = ' WHERE ' + ' AND '.join(clauses) if clauses else ''
    with connect() as db:
        check_scope(db, project, episode)
        projects = db.execute('SELECT id,name FROM projects ORDER BY id').fetchall()
        episodes = db.execute('SELECT e.id,e.project_id,e.title,p.name FROM episodes e JOIN projects p ON p.id=e.project_id ORDER BY e.id').fetchall()
        total = db.execute('SELECT count(*) FROM assets a' + where, params).fetchone()[0]
        rows = db.execute('SELECT a.*,p.name AS project_name,e.title AS episode_title FROM assets a '
                          'JOIN projects p ON p.id=a.project_id LEFT JOIN episodes e ON e.id=a.episode_id' + where +
                          ' ORDER BY a.id DESC LIMIT 24 OFFSET ?', (*params, (page-1)*24)).fetchall()
    return render_template('assets.html', assets=rows, projects=projects, episodes=episodes,
                           project_id=project, episode_id=episode, kind=kind, q=q, page=page, total=total)


def insert_asset(project, episode, name, original, fmt, size, storage, preview, digest, image_task=None):
    kind, mime, _ = FORMATS[fmt]
    with connect() as db:
        db.execute('PRAGMA synchronous=FULL')
        check_scope(db, project, episode)
        asset_id = db.execute('INSERT INTO assets(project_id,episode_id,name,original_name,kind,format,mime_type,size_bytes,storage_path,preview_path,sha256) '
                          'VALUES(?,?,?,?,?,?,?,?,?,?,?)', (project, episode, name, original, kind, fmt, mime, size,
                                                            storage, preview, digest)).lastrowid
        if image_task is not None:
            db.execute('INSERT INTO image_asset_versions(task_id,asset_id) VALUES(?,?)', (image_task, asset_id))
        return asset_id


def cleanup_uncommitted(directory, storage):
    try:
        with connect() as db:
            committed = db.execute('SELECT 1 FROM assets WHERE storage_path=?', (storage,)).fetchone()
        if not committed:
            shutil.rmtree(secure_path(directory))
    except (OSError, sqlite3.Error, Invalid):
        # Unknown commit result: preserve bytes for inspection, never delete on uncertainty.
        current_app.logger.warning('Periksa file yatim aset: %r', str(directory.relative_to(ROOT)))


@bp.post('/upload')
def upload():
    studio = request.args.get('context') == 'studio' and current_app.config.get('CREATIVE_AVAILABLE')
    if (set(request.files) != {'file'} or len(request.files.getlist('file')) != 1
            or set(request.form) != {'csrf_token', 'project_id', 'episode_id', 'name'}
            or any(len(request.form.getlist(k)) != 1 for k in request.form)):
        abort(400, 'Form upload tidak valid')
    file = request.files['file']
    fmt = filename_format(file.filename)
    if studio and FORMATS[fmt][0] not in ('image', 'audio'):
        abort(415, 'Studio menerima gambar atau audio')
    name = display_name(request.form['name'])
    project = field_id(request.form['project_id'])
    episode = field_id(request.form['episode_id'], True)
    try:
        with connect() as db:
            check_scope(db, project, episode)
    except sqlite3.Error:
        abort(503, 'Database tidak tersedia')
    asset_id = persist_asset(project, episode, name, file.filename, fmt, file.stream)
    if studio:
        flash('Aset tersimpan. Pilih aset pada detail untuk menetapkannya sebagai poster, referensi, atau audio.', 'success')
        endpoint = 'studio.episode' if episode else 'studio.project'
        scope = {'episode_id': episode} if episode else {}
        return redirect(url_for(endpoint, project_id=project, **scope, _anchor='references'), code=303)
    return redirect(url_for('assets.detail', asset_id=asset_id))


def persist_asset(project, episode, name, filename, fmt, stream, *, image_task=None):
    token = uuid.uuid4().hex
    stage = ROOT / '.staging' / token
    final = scope_path(project, episode) / token
    original = f'original.{fmt}'
    storage = str((final / original).relative_to(DATA))
    preview = str((final / 'preview.png').relative_to(DATA)) if FORMATS[fmt][0] == 'image' else None
    staged = published = False
    try:
        mkdir(stage.parent)
        stage.mkdir(mode=0o700, exist_ok=False)
        staged = True
        size, digest = 0, hashlib.sha256()
        with os.fdopen(os.open(stage/original, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb') as output:
            while chunk := stream.read(MIB):
                size += len(chunk)
                if size > FORMATS[fmt][2] * MIB:
                    abort(413, 'Ukuran aset melebihi batas')
                capacity(len(chunk) + 4096)
                output.write(chunk)
                digest.update(chunk)
            output.flush()
            os.fsync(output.fileno())
        if not size:
            abort(400, 'File kosong')
        if preview:
            capacity(4*MIB)
        try:
            validate(stage/original, fmt, stage/'preview.png')
        except Invalid as exc:
            abort(415 if str(exc).startswith('Format file') else 422, str(exc))
        except (subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError, EOFError, struct.error):
            abort(422, 'Konten rusak atau tidak didukung, atau batas validasi terlampaui')
        if preview:
            (stage/'preview.png').chmod(0o600)
            sync(stage/'preview.png')
        capacity(0)
        if shutil.disk_usage(tempfile.gettempdir()).free < RESERVE:
            abort(507, 'Ruang sementara upload tidak cukup')
        sync(stage)
        mkdir(final.parent)
        # Reserve destination exclusively, then replace only our own empty directory.
        final.mkdir(mode=0o700, exist_ok=False)
        published = True
        os.replace(stage, final)
        staged = False
        sync(stage.parent)
        for directory in (final, *final.parents):
            sync(directory)
            if directory == DATA:
                break
        return insert_asset(project, episode, name, filename, fmt, size, storage, preview, digest.hexdigest(), image_task)
    except FileExistsError:
        abort(409, 'Direktori aset sudah ada')
    except Invalid as exc:
        abort(409, str(exc))
    except (sqlite3.Error, FileNotFoundError):
        abort(503, 'Database atau alat validasi tidak tersedia')
    except OSError:
        abort(507, 'Gagal menyimpan aset')
    finally:
        if staged:
            try:
                shutil.rmtree(stage)
            except OSError:
                current_app.logger.warning('Periksa direktori staging: %r', str(stage.relative_to(ROOT)))
        if published:
            cleanup_uncommitted(final, storage)


def get_asset(asset_id):
    if not 0 < asset_id < 2**63:
        abort(404)
    with connect() as db:
        row = db.execute('SELECT a.*,p.name AS project_name,e.title AS episode_title FROM assets a '
                         'JOIN projects p ON p.id=a.project_id LEFT JOIN episodes e ON e.id=a.episode_id WHERE a.id=?',
                         (asset_id,)).fetchone()
    if row is None:
        abort(404)
    return row


@bp.get('/<int:asset_id>')
def detail(asset_id):
    row = get_asset(asset_id)
    try:
        asset_file(row)
        available = True
    except Invalid:
        available = False
    return render_template('asset.html', asset=row, available=available)


def serve(asset_id, preview, audio=False):
    row = get_asset(asset_id)
    if audio and row['kind'] != 'audio':
        abort(404)
    try:
        path = asset_file(row, preview)
    except Invalid:
        abort(404, 'File aset tidak tersedia')
    response = send_file(path, mimetype='image/png' if preview else row['mime_type'],
                         as_attachment=not (preview or audio), download_name='preview.png' if preview else row['original_name'])
    response.headers.update({'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'private, no-store'})
    return response


@bp.get('/<int:asset_id>/preview')
def preview(asset_id):
    return serve(asset_id, True)


@bp.get('/<int:asset_id>/download')
def download(asset_id):
    return serve(asset_id, False)


@bp.get('/<int:asset_id>/audio')
def audio_preview(asset_id):
    return serve(asset_id, False, audio=True)


@bp.post('/<int:asset_id>/rename')
def rename(asset_id):
    if not 0 < asset_id < 2**63:
        abort(404)
    if set(request.form) != {'csrf_token', 'name'} or any(len(request.form.getlist(k)) != 1 for k in request.form):
        abort(400, 'Form edit nama tidak valid')
    name = display_name(request.form.get('name', ''))
    with connect() as db:
        if not db.execute('UPDATE assets SET name=?,updated_at=CURRENT_TIMESTAMP WHERE id=?', (name, asset_id)).rowcount:
            abort(404)
    return redirect(url_for('assets.detail', asset_id=asset_id))