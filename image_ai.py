"""9Router image adapter and validated, immutable Creative image drafts."""
import base64
import binascii
import http.client
import json
import os
import re
import shutil
import struct
import subprocess
from urllib import error, parse, request

import assets
import creative_service as svc
from database import connect as studio_connect
from text_providers import NoRedirect, ProviderError, validate_base_url, validate_key


IMAGE_LIMIT = 20 * assets.MIB
REFERENCE_LIMIT = 10 * assets.MIB
RESPONSE_LIMIT = 28 * assets.MIB
ENDPOINT = '/v1/images/generations'


def options(db):
    row = db.execute('SELECT size,quality FROM image_options WHERE id=1').fetchone()
    return dict(row) if row else {'size': '', 'quality': ''}


def save_options(db, config, fields):
    size, quality = (fields.get(k, '').strip() for k in ('size', 'quality'))
    if size and not re.fullmatch(r'auto|[1-9][0-9]{0,4}x[1-9][0-9]{0,4}', size):
        raise ProviderError('Ukuran gambar harus berbentuk 1024x1024 atau auto.')
    if quality and not re.fullmatch(r'[a-zA-Z0-9_-]{1,32}', quality):
        raise ProviderError('Kualitas gambar harus berupa satu nilai yang didukung model.')
    if config['provider_id'] == '9router' and config['api_type'] == 'images':
        ImageClient(config, require_model=False, require_key=False)
    db.execute('INSERT INTO image_options VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET '
               'size=excluded.size,quality=excluded.quality', (size, quality))


class ImageClient:
    def __init__(self, config, *, require_model=True, require_key=True):
        if config['provider_id'] != '9router' or config['api_type'] != 'images':
            raise ProviderError('Pilih provider 9Router dan jenis API Images di pengaturan Image AI.')
        self.base = validate_base_url(config['base_url'])
        if not parse.urlsplit(self.base).path.endswith('/v1'):
            raise ProviderError('Base URL Image AI harus berakhir dengan /v1.')
        if config['auth'] == 'none' and parse.urlsplit(self.base).hostname not in ('localhost', '127.0.0.1', '::1'):
            raise ProviderError('Tanpa API Key hanya diizinkan untuk endpoint loopback.')
        self.key = svc.effective_key(config)
        validate_key(self.key)
        self.model = config['model']
        if require_key and config['auth'] != 'none' and not self.key:
            raise ProviderError('API Key gateway 9Router untuk Image AI belum tersedia.')
        if require_model and not self.model:
            raise ProviderError('Pilih Model ID dari daftar model gambar 9Router.')
        self.opener = request.build_opener(request.ProxyHandler({}), NoRedirect())

    def fetch(self, path, payload=None):
        headers = {'Accept': 'application/json, image/*' if payload is not None else 'application/json'}
        if self.key:
            headers['Authorization'] = f'Bearer {self.key}'
        body = None
        if payload is not None:
            body = svc.dumps(payload).encode()
            headers['Content-Type'] = 'application/json'
        limit = RESPONSE_LIMIT if payload is not None else 1024 * 1024
        try:
            with self.opener.open(request.Request(self.base + path, data=body, headers=headers),
                                  timeout=180 if payload is not None else 8) as response:
                content_type, raw = response.headers.get_content_type(), response.read(limit + 1)
        except error.HTTPError as exc:
            code = exc.code
            exc.close()
            hint = {400: 'Periksa model, parameter, dan koneksi provider hulu.',
                    401: 'Periksa API Key gateway 9Router.', 403: 'Periksa izin model atau paket provider.',
                    404: 'Endpoint atau model tidak ditemukan.', 429: 'Periksa kuota dan batas laju.'}.get(code, 'Periksa gateway dan provider hulu.')
            raise ProviderError(f'9Router menolak permintaan (HTTP {code}). {hint}') from None
        except (OSError, http.client.HTTPException, ValueError):
            raise ProviderError('9Router tidak dapat dihubungi atau respons terputus.') from None
        if len(raw) > limit:
            raise ProviderError('Respons Image AI melebihi batas ukuran.')
        if payload is not None and content_type.startswith('image/'):
            return raw
        try:
            value = json.loads(raw)
        except (ValueError, RecursionError):
            value = None
        if not isinstance(value, dict) or 'error' in value:
            raise ProviderError('9Router tidak mengembalikan respons Image AI yang valid.')
        return value

    def catalog(self):
        rows = self.fetch('/models/image').get('data')
        if not isinstance(rows, list):
            raise ProviderError('Daftar model gambar 9Router tidak valid.')
        return sorted({row['id'] for row in rows if isinstance(row, dict)
                       and isinstance(row.get('id'), str) and 0 < len(row['id']) <= 200
                       and not (self.key and self.key in row['id'])})

    def details(self):
        if not self.model:
            raise ProviderError('Simpan Model ID sebelum memeriksa kemampuan model.')
        info = self.fetch('/models/info?' + parse.urlencode({'id': self.model, 'kind': 'image'}))
        if info.get('id') != self.model or info.get('kind') != 'image' or info.get('endpoint') != ENDPOINT:
            raise ProviderError('Model tidak terverifikasi untuk endpoint generasi gambar 9Router.')
        params = info.get('params')
        caps = info.get('capabilities')
        params = {p for p in params if isinstance(p, str)} if isinstance(params, list) else set()
        caps = {p for p in caps if isinstance(p, str)} if isinstance(caps, list) else set()
        upstream = self.model.split('/', 1)[0]
        # 0.6.3 uses a JSON `image` data URI for these adapter routes, not /images/edits.
        gemini_edit = self.model in {f'{prefix}/{model}' for prefix in ('gemini', 'gc') for model in
                                     ('gemini-2.5-flash-image', 'gemini-3-pro-image-preview', 'gemini-3.1-flash-image-preview')}
        edit = ('edit' in caps and upstream in ('cx', 'codex', 'hf', 'huggingface', 'fal-ai')) or gemini_edit
        text = not ('edit' in caps and not caps.intersection({'text2img', 'textToImage'}))
        return {'params': params, 'edit': edit, 'text': text}

    def generate(self, prompt, settings, reference=None):
        if self.model not in self.catalog():
            raise ProviderError('Model ID tidak tercantum di /v1/models/image. Hubungkan provider gambar di 9Router.')
        info = self.details()
        if reference and not info['edit']:
            raise ProviderError('Model dan adapter 9Router tidak mendukung referensi gambar di Studio ini.')
        if not reference and not info['text']:
            raise ProviderError('Model hanya untuk edit. Pilih gambar referensi atau ganti model.')
        payload = {'model': self.model, 'prompt': prompt}
        for name, value in settings.items():
            if value and name not in info['params']:
                raise ProviderError(f'Model tidak mengiklankan parameter {name}. Kosongkan opsi tersebut.')
            if value:
                payload[name] = value
        if 'n' in info['params']:
            payload['n'] = 1
        if reference:
            path, fmt = reference
            with path.open('rb') as source:
                data = source.read(REFERENCE_LIMIT + 1)
            if len(data) > REFERENCE_LIMIT:
                raise ProviderError('Gambar referensi maksimal 10 MiB untuk edit AI.')
            payload['image'] = f'data:{assets.FORMATS[fmt][1]};base64,' + base64.b64encode(data).decode('ascii')
        reply = self.fetch('/images/generations?response_format=binary', payload)
        if isinstance(reply, bytes):
            return reply
        data = reply.get('data')
        if isinstance(data, list) and data and isinstance(data[0], dict):
            encoded = data[0].get('b64_json')
            if isinstance(encoded, str) and encoded:
                try:
                    return base64.b64decode(encoded, validate=True)
                except (ValueError, binascii.Error):
                    pass
        # Binary mode asks 9Router to resolve upstream URLs itself. Never fetch arbitrary URLs here.
        raise ProviderError('9Router tidak mengembalikan byte gambar atau base64 yang valid.')


def scope_rows(db, project, episode):
    return db.execute('SELECT * FROM assets WHERE project_id=? AND (episode_id IS NULL OR episode_id=?) '
                      "AND kind='image' ORDER BY id DESC", (project, episode)).fetchall()


def draft_dir(task_id):
    root = svc.DATA / 'creative-images'
    path = root / f'{task_id:08d}'
    if root.is_symlink() or path.is_symlink() or path.resolve() != path:
        raise ProviderError('Lokasi penyimpanan Image AI tidak valid.')
    return path


def draft_file(task_id, name):
    path = draft_dir(task_id) / name
    if path.is_symlink() or not path.is_file():
        raise ProviderError('Berkas gambar Image AI tidak tersedia.')
    return path


def save_draft(task_id, raw):
    if not 0 < len(raw) <= IMAGE_LIMIT:
        raise ProviderError('Ukuran gambar kosong atau melebihi 20 MiB.')
    fmt = ('png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'jpg' if raw.startswith(b'\xff\xd8\xff')
           else 'webp' if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP' else None)
    if not fmt:
        raise ProviderError('9Router tidak menghasilkan file PNG, JPEG, atau WebP.')
    folder = draft_dir(task_id)
    if shutil.disk_usage(svc.DATA).free < assets.RESERVE + IMAGE_LIMIT + 4 * assets.MIB:
        raise ProviderError('Cadangan ruang untuk hasil Image AI tidak cukup.')
    folder.parent.mkdir(mode=0o700, exist_ok=True)
    folder.mkdir(mode=0o700)
    source, preview = folder / f'original.{fmt}', folder / 'preview.png'
    try:
        with os.fdopen(os.open(source, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as out:
            out.write(raw)
            out.flush()
            os.fsync(out.fileno())
        assets.validate(source, fmt, preview)
        preview.chmod(0o600)
        for path in (preview, folder, folder.parent, svc.DATA):
            assets.sync(path)
    except (assets.Invalid, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError, EOFError, struct.error):
        raise ProviderError('Berkas gambar ditolak oleh validasi konten.') from None
    return fmt


def run_task(task):
    with svc.connect() as db:
        config = svc.setting(db, 'image')
        if config['revision'] != task['config_revision']:
            raise ProviderError('Konfigurasi Image AI berubah setelah tugas dijadwalkan. Jadwalkan ulang.')
        settings = options(db)
    client = ImageClient(config)
    reference = None
    if task['action'] == 'image_test':
        prompt = 'Ikon sederhana: satu lingkaran biru di tengah latar putih polos, tanpa teks.'
    else:
        snap = json.loads(task['snapshot'])
        prompt = snap['prompt']
        if snap.get('reference_id'):
            with studio_connect() as db:
                row = next((r for r in scope_rows(db, snap['project'], snap['episode'])
                            if r['id'] == snap['reference_id']), None)
            if not row:
                raise ProviderError('Gambar referensi tidak tersedia di lingkup ini.')
            try:
                reference = (assets.asset_file(row), row['format'])
            except assets.Invalid:
                raise ProviderError('Berkas referensi tidak tersedia.') from None
        elif snap.get('reference_turn'):
            with svc.connect() as db:
                parent = db.execute("SELECT t.result FROM image_turns i JOIN creative_tasks t ON t.id=i.task_id "
                                    "WHERE i.task_id=? AND i.project_id=? AND i.episode_id IS ? AND t.status='done'",
                                    (snap['reference_turn'], snap['project'], snap['episode'])).fetchone()
            if not parent:
                raise ProviderError('Preview versi induk tidak tersedia.')
            fmt = json.loads(parent['result'])['format']
            if fmt not in ('png', 'jpg', 'webp'):
                raise ProviderError('Format versi induk tidak didukung.')
            reference = (draft_file(snap['reference_turn'], f'original.{fmt}'), fmt)
    fmt = save_draft(task['id'], client.generate(prompt, settings, reference))
    return {'format': fmt, 'model': config['model'], 'provider': '9router'}