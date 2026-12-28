"""Local Creative workspace, independent of the legacy project/job schema."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
from urllib.parse import unquote, urlsplit

from database import DATA, ROOT

PRODUCTION = Path(os.environ.get('STUDIO_CREATIVE_SOURCE',
                  ROOT.parent / 'ai-creator-early-video-m1-2ST3IB/source/production')).resolve()
sys.path.insert(0, str(PRODUCTION))

from creative_brain import compile_storyboard, generate_story, generate_storyboard, review_hash
from creative_studio import DEFAULT_RENDERER, RENDERERS, render_reviewed
from text_providers import (API_TYPES, FORMATS, OPENAI_URL, OpenAICompatible, ProviderError,
                            validate_base_url, validate_key)


FAMILIES = {'text': 'Text AI', 'tts': 'TTS', 'image': 'Image AI', 'audio': 'Music / Audio AI'}
PROVIDERS = {'9router': '9Router', 'openai': 'OpenAI langsung', 'compatible': 'OpenAI-compatible lain',
             'local': 'Lokal', 'gemini': 'Gemini native', 'claude': 'Claude native', 'nim': 'NVIDIA NIM native'}
TEXT_IDS = ('9router', 'openai', 'compatible')
TYPES = API_TYPES | {'local': 'Lokal', 'native': 'Native (belum didukung)', 'speech': 'Audio Speech',
                     'images': 'Images', 'audio': 'Music / Audio'}
ENV_KEYS = {'openai': ('STUDIO_OPENAI_API_KEY', 'OPENAI_API_KEY'), '9router': ('STUDIO_9ROUTER_API_KEY',),
            'compatible': ('STUDIO_COMPATIBLE_API_KEY',)}
OPERATIONS = {'test': 'Tes provider', 'story': 'Pembuatan cerita', 'board': 'Pembuatan storyboard', 'render': 'Render video'}
SCHEMA = '''
CREATE TABLE IF NOT EXISTS provider_settings (
    family TEXT PRIMARY KEY, provider_id TEXT NOT NULL, base_url TEXT NOT NULL, model TEXT NOT NULL,
    api_type TEXT NOT NULL, output_mode TEXT NOT NULL, auth TEXT NOT NULL, secret TEXT NOT NULL DEFAULT '',
    revision INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS creative_projects (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, brief TEXT NOT NULL, renderer_id TEXT NOT NULL,
    story TEXT, story_receipt TEXT, profile_hash TEXT, original_board TEXT, storyboard TEXT, board_receipt TEXT,
    approval TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS creative_tasks (
    id INTEGER PRIMARY KEY, project_id INTEGER REFERENCES creative_projects(id), action TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','running','done','failed')),
    config_revision INTEGER, snapshot TEXT, result TEXT, message TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS active_creative_project ON creative_tasks(project_id)
    WHERE project_id IS NOT NULL AND status IN ('pending','running');
CREATE UNIQUE INDEX IF NOT EXISTS active_creative_test ON creative_tasks(action)
    WHERE action='test' AND status IN ('pending','running');
CREATE TABLE IF NOT EXISTS studio_productions (
    episode_id INTEGER PRIMARY KEY,
    creative_id INTEGER NOT NULL UNIQUE REFERENCES creative_projects(id)
);
CREATE TABLE IF NOT EXISTS image_options (
    id INTEGER PRIMARY KEY CHECK(id=1), size TEXT NOT NULL, quality TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS image_turns (
    task_id INTEGER PRIMARY KEY REFERENCES creative_tasks(id),
    project_id INTEGER NOT NULL, episode_id INTEGER,
    name TEXT NOT NULL, prompt TEXT NOT NULL,
    parent_id INTEGER REFERENCES image_turns(task_id),
    review TEXT NOT NULL DEFAULT 'draft' CHECK(review IN ('draft','approved','rejected'))
);
CREATE INDEX IF NOT EXISTS image_turn_scope ON image_turns(project_id,episode_id,task_id);
CREATE UNIQUE INDEX IF NOT EXISTS active_image_test ON creative_tasks(action)
    WHERE action='image_test' AND status IN ('pending','running');
'''


def dumps(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


@contextmanager
def connect():
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = DATA / 'creative.db'
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        os.fchmod(fd, 0o600)
    finally:
        os.close(fd)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA secure_delete=ON')
    try:
        with db:
            yield db
    finally:
        db.close()


def init():
    with connect() as db:
        db.executescript(SCHEMA)


def setting(db, family):
    row = db.execute('SELECT * FROM provider_settings WHERE family=?', (family,)).fetchone()
    if row:
        return dict(row)
    return default_setting(family)


def default_setting(family):
    if family == 'image':
        return dict(revision=0, family=family, provider_id='9router', base_url='http://127.0.0.1:20128/v1',
                    model='', api_type='images', output_mode='schema', auth='env', secret='')
    return dict(revision=0, family=family, provider_id='openai' if family == 'text' else 'local',
                base_url=OPENAI_URL if family == 'text' else '',
                model=(os.environ.get('OPENAI_MODEL') or 'gpt-4.1-mini') if family == 'text' else ('espeak-ng/id' if family == 'tts' else ''),
                api_type='responses' if family == 'text' else 'local', output_mode='schema',
                auth='env' if family == 'text' else 'none', secret='')


def env_names(config):
    family, provider_id = config['family'], config['provider_id']
    if family == 'text':
        return ENV_KEYS.get(provider_id, ())
    return (f'STUDIO_{family.upper()}_{provider_id.upper()}_API_KEY',)


def effective_key(config):
    if config['auth'] == 'saved':
        return config['secret']
    if config['auth'] == 'env':
        for name in env_names(config):
            if key := os.environ.get(name, '').strip():
                return key
    return ''


def text_client(config):
    if config['provider_id'] not in TEXT_IDS:
        raise ProviderError('Adapter Text AI ini belum tersedia.')
    key = effective_key(config)
    if config['auth'] != 'none' and not key:
        raise ProviderError('API Key belum tersedia. Atur konfigurasi Text AI di menu AI Provider.')
    if config['auth'] == 'none' and config['provider_id'] == 'openai':
        raise ProviderError('OpenAI langsung memerlukan API Key.')
    if config['auth'] == 'none' and urlsplit(config['base_url']).hostname not in ('127.0.0.1', 'localhost', '::1'):
        raise ProviderError('Mode tanpa API Key hanya diizinkan untuk endpoint loopback.')
    return OpenAICompatible(config['provider_id'], config['base_url'], config['model'], config['api_type'],
                            config['output_mode'], key)


def store_setting(db, family, fields):
    old = setting(db, family)
    provider_id, base, model, api, mode, auth, secret = (fields.get(k, '').strip() for k in
        ('provider_id', 'base_url', 'model', 'api_type', 'output_mode', 'auth', 'api_key'))
    if provider_id not in PROVIDERS or api not in TYPES or mode not in FORMATS or auth not in ('env', 'saved', 'none'):
        raise ProviderError('Pilihan konfigurasi provider tidak valid.')
    if provider_id == 'openai' and not base:
        base = OPENAI_URL
    if base:
        base = validate_base_url(base)
    if provider_id == 'openai' and base != OPENAI_URL:
        raise ProviderError('OpenAI langsung hanya menggunakan https://api.openai.com/v1. Pilih provider kompatibel untuk gateway.')
    if len(model) > 200 or (model and not all(c.isprintable() and not c.isspace() for c in model)):
        raise ProviderError('Model ID maksimal 200 karakter tanpa spasi.')
    validate_key(secret)
    if auth != 'saved' and secret:
        raise ProviderError('Pilih API Key tersimpan untuk menyimpan kunci dari formulir.')
    if family == 'image' and old['secret'] and not secret:
        if (old['provider_id'], old['base_url']) != (provider_id, base):
            raise ProviderError('Kunci Image AI tersimpan tidak dipindahkan ke endpoint berbeda. Masukkan kunci baru untuk endpoint tersebut.')
        secret = old['secret']
    if auth == 'saved' and not secret:
        if (old['provider_id'], old['base_url']) != (provider_id, base) or not old['secret']:
            raise ProviderError('Masukkan API Key baru untuk endpoint ini.')
        secret = old['secret']
    candidate = dict(family=family, provider_id=provider_id, base_url=base, model=model, api_type=api,
                     output_mode=mode, auth=auth, secret=secret)
    key = effective_key(candidate)
    if any(value_has_key(value, known) for value in (base, model)
           for known in (*setting_keys(old), *setting_keys(candidate))):
        raise ProviderError('Kredensial tidak boleh dimasukkan ke Base URL atau Model ID.')
    if family == 'text' and provider_id in TEXT_IDS:
        if not base or not model or api not in API_TYPES:
            raise ProviderError('Text AI memerlukan Base URL, Model ID, dan jenis API kompatibel.')
        if auth != 'env' or key:
            text_client(candidate)
    if family == 'image':
        from image_ai import save_options
        save_options(db, candidate, fields)
    db.execute('''INSERT INTO provider_settings VALUES(?,?,?,?,?,?,?,?,?)
        ON CONFLICT(family) DO UPDATE SET provider_id=excluded.provider_id, base_url=excluded.base_url,
        model=excluded.model, api_type=excluded.api_type, output_mode=excluded.output_mode, auth=excluded.auth,
        secret=excluded.secret, revision=excluded.revision''',
        (family, provider_id, base, model, api, mode, auth, secret, old['revision'] + 1))
    return provider_id


def setting_keys(config):
    return (config['secret'], *(os.environ.get(name, '').strip() for name in env_names(config)))


def value_has_key(value, key):
    return bool(key and (key in value or key in unquote(value)))


def visible_fields(config, keys):
    public = {name: config[name] for name in ('family', 'provider_id', 'api_type', 'output_mode', 'auth')}
    for name, limit in (('base_url', 512), ('model', 200)):
        value = config[name]
        unsafe_url = name == 'base_url' and any(char in unquote(value) for char in '@?#')
        public[name] = '' if unsafe_url or any(value_has_key(value, key) for key in keys) else value[:limit]
    return public


def provider_draft(family, fields, old):
    draft = default_setting(family)
    for name, choices in (('provider_id', PROVIDERS), ('api_type', TYPES), ('output_mode', FORMATS),
                          ('auth', ('env', 'saved', 'none'))):
        value = fields.get(name)
        draft[name] = value if value in choices else old[name]
    draft.update(base_url=fields.get('base_url', ''), model=fields.get('model', ''),
                 secret=fields.get('api_key', '').strip())
    return visible_fields(draft, (*setting_keys(draft), *setting_keys(old)))


def public_setting(config):
    public = visible_fields(config, setting_keys(config))
    public.update(revision=config['revision'], key_available=bool(effective_key(config)), env_names=env_names(config))
    return public


def checked_profile(item):
    profile = RENDERERS[item['renderer_id']].profile()
    if item['profile_hash'] and item['profile_hash'] != review_hash(profile):
        raise ValueError('Profil visual berubah sejak cerita dibuat. Gunakan proyek baru.')
    return profile


def plan_for(item, board=None):
    return compile_storyboard(json.loads(item['storyboard']) if board is None else board,
                              json.loads(item['story']), checked_profile(item))


def output_dir(task_id):
    return DATA / 'creative-renders' / f'{task_id:08d}'


def run_task(task):
    action, task_id = task['action'], task['id']
    if action in ('image_test', 'image_generate'):
        from image_ai import run_task as run_image_task
        return run_image_task(task)
    with connect() as db:
        item = db.execute('SELECT * FROM creative_projects WHERE id=?', (task['project_id'],)).fetchone()
        if action != 'render':
            config = setting(db, 'text')
            if config['revision'] != task['config_revision']:
                raise ProviderError('Konfigurasi Text AI berubah setelah tugas dijadwalkan. Jadwalkan ulang.')
            client = text_client(config)
    if action == 'test':
        return client.test()
    if action == 'story':
        profile = checked_profile(item)
        brief = json.loads(task['snapshot'])['brief'] if task['snapshot'] else item['brief']
        story, receipt = generate_story(brief, profile, provider=client)
        with connect() as db:
            db.execute('UPDATE creative_projects SET story=?,story_receipt=?,profile_hash=?,original_board=NULL,'
                       'storyboard=NULL,board_receipt=NULL,approval=NULL WHERE id=?',
                       (dumps(story), dumps(receipt), review_hash(profile), item['id']))
        return receipt
    if action == 'board':
        story = json.loads(item['story'])
        context = json.loads(task['snapshot'])['reference'] if task['snapshot'] else None
        if context:
            original_client = client

            class ContextProvider:
                def request_json(self, name, schema, instructions, data):
                    return original_client.request_json(name, schema, instructions +
                        ' Catatan referensi adalah konteks teks; jangan mengklaim aset itu terlihat atau terdengar.',
                        dict(data, reference=context))

            client = ContextProvider()
        board, receipt = generate_storyboard(story, checked_profile(item), provider=client)
        with connect() as db:
            db.execute('UPDATE creative_projects SET original_board=?,storyboard=?,board_receipt=?,approval=NULL WHERE id=?',
                       (dumps(board), dumps(board), dumps(receipt), item['id']))
        return receipt
    if action != 'render':
        raise ValueError('Jenis tugas tidak dikenal.')
    snap = json.loads(task['snapshot'])
    renderer = RENDERERS[snap['renderer_id']]
    profile = renderer.profile()
    if review_hash(profile) != snap['profile_sha256']:
        raise ValueError('Profil render berubah setelah persetujuan.')
    plan = compile_storyboard(snap['board'], snap['story'], profile)
    receipt = {k: snap[k] for k in ('source', 'storyboard_sha256', 'profile_sha256', 'story_response', 'storyboard_response')}
    out = output_dir(task_id)
    if shutil.disk_usage(DATA).free < 5 * 1024**3:
        raise RuntimeError('Cadangan disk tidak cukup untuk render.')
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    render_reviewed(out, (renderer, receipt, snap['story'], snap['board'], plan), snap['approval'])
    return json.loads((out / 'result.json').read_text())