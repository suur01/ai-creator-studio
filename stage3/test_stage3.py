"""Runnable isolated integration checks; no test framework or normal database writes."""
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = Path(tempfile.mkdtemp(prefix='ai-creator-stage3-test-'))
os.environ['STUDIO_DATA'] = str(DATA)
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'

import assets
from app import create_app
from database import connect, init_db
from stage3.validation import MIB, FORMATS, bounded
from werkzeug.datastructures import MultiDict
from werkzeug.test import EnvironBuilder


def report(message):
    print('PASS:', message, flush=True)


def rows():
    with connect() as db:
        return [dict(row) for row in db.execute('SELECT * FROM assets ORDER BY id')]


def fixture(args, name):
    path = DATA / name
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', *args, '-threads', '1', str(path)], check=True, timeout=30)
    return path.read_bytes()


def glb(doc, binary=b''):
    raw = json.dumps(doc).encode()
    raw += b' ' * (-len(raw) % 4)
    data = struct.pack('<I4s', len(raw), b'JSON') + raw
    if binary:
        binary += b'\0' * (-len(binary) % 4)
        data += struct.pack('<I4s', len(binary), b'BIN\0') + binary
    return struct.pack('<4sII', b'glTF', 2, len(data)+12) + data


def main():
    print('Test data:', DATA, flush=True)
    # Migrate the exact pre-stage3 DDL (the append-only block is delimited by BEGIN).
    old_schema = (ROOT/'schema.sql').read_text().split('\nBEGIN IMMEDIATE;')[0]
    with sqlite3.connect(DATA/'studio.db') as db:
        db.executescript(old_schema)
        db.execute("INSERT INTO projects(name) VALUES('Proyek lama')")
        db.execute("INSERT INTO episodes(project_id,title) VALUES(1,'Episode lama')")
        db.execute("INSERT INTO jobs(episode_id,device,status,config_json,artifact_dir) VALUES(1,'CPU','Completed','{}','projects/000001/episodes/000001/jobs/000001')")
        before = {t: db.execute('SELECT * FROM '+t).fetchall() for t in ('projects','episodes','jobs')}
        schema = db.execute("SELECT name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name").fetchall()
    app = create_app()
    app.testing = True
    init_db()
    with connect() as db:
        for table, expected in before.items():
            assert [tuple(x) for x in db.execute('SELECT * FROM '+table)] == expected
        actual = dict(db.execute('SELECT name,sql FROM sqlite_master WHERE sql IS NOT NULL'))
        assert all(actual[k] == v for k,v in schema)
        db.execute("INSERT INTO projects(name) VALUES('Proyek lain')")
        db.execute("INSERT INTO episodes(project_id,title) VALUES(1,'Episode kedua'),(2,'Episode lain')")
        assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
    report('Migrasi aditif, init berulang, data/schema lama utuh')
    client = app.test_client()
    # Pending fixture needs no production output. Its snapshot must not shadow Flask config.
    with connect() as db:
        jid = db.execute("INSERT INTO jobs(episode_id,device,config_json,artifact_dir) VALUES(1,'CPU',?,?)",
                         ('{"render":{"device":"CPU"},"ASSET_MANAGEMENT":false}',
                          'projects/000001/episodes/000001/jobs/navigation-test')).lastrowid
    for path in ('/', '/legacy', '/projects/1', '/episodes/1', f'/jobs/{jid}', '/assets'):
        response = client.get(path)
        assert response.status_code == 200 and b'href="/assets"' in response.data and b'Galeri Aset</a>' in response.data, path
        assert b'href="/legacy"' in response.data and b'Produksi Tahap 3</a>' in response.data, path
    assert b'"ASSET_MANAGEMENT": false' in client.get(f'/jobs/{jid}').data
    report('Navigasi Stage 3 konsisten; snapshot job tidak menutupi Flask config')
    with client.session_transaction() as session:
        token = session['csrf_token']

    def upload(name, content, code=302, **fields):
        response = client.post('/assets/upload', data=dict(csrf_token=token, project_id='1', episode_id='',
                               name=name, file=(io.BytesIO(content), name, 'application/octet-stream')) | fields)
        assert response.status_code == code, (name, response.status_code, code, response.data[:400])
        return int(response.location.rsplit('/',1)[1]) if code == 302 else response

    def rejected(name, content, code, **fields):
        before = rows()
        upload(name, content, code, **fields)
        assert rows() == before

    pixels = ['-f', 'lavfi', '-i', 'color=c=orange:s=64x48', '-frames:v', '1']
    images = {ext: fixture(pixels, 'image.'+ext) for ext in ('png','jpg','webp')}
    images['jpeg'] = images['jpg']
    audio = {ext: fixture(['-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','0.3'], 'audio.'+ext) for ext in ('wav','mp3')}
    model = {'asset': {'version':'2.0'}, 'buffers':[{'byteLength':4,'uri':'data:application/octet-stream;base64,AAAAAA=='}],
             'bufferViews':[{'buffer':0,'byteLength':4}]}
    models = {'gltf':json.dumps(model).encode(), 'glb':glb({'asset':{'version':'2.0'},'buffers':[{'byteLength':4}], 'bufferViews':[{'buffer':0,'byteLength':4}]}, b'1234'),
              'blend':next((ROOT/'stage1').rglob('*.blend')).read_bytes()}
    fixture_map = images | audio | models
    ids = {}
    for ext, content in fixture_map.items():
        aid = upload('sample.'+ext.upper(), content, episode_id='1' if ext=='mp3' else '')
        ids[ext] = aid
        row = rows()[-1]
        assert row['format'] == ext and row['size_bytes'] == len(content)
        assert row['sha256'] == hashlib.sha256(content).hexdigest()
        assert (DATA/row['storage_path']).read_bytes() == content
        assert row['created_at'] and row['updated_at']
        response = client.get(f'/assets/{aid}/download')
        assert response.data == content and 'attachment' in response.headers['Content-Disposition']
        assert response.headers['X-Content-Type-Options'] == 'nosniff'
        response.close()
        preview = client.get(f'/assets/{aid}/preview')
        if ext in images:
            assert preview.status_code == 200 and preview.mimetype == 'image/png'
            assert preview.data.startswith(b'\x89PNG')
            assert max(struct.unpack('>II',preview.data[16:24])) <= 512
        else:
            assert preview.status_code == 404
        preview.close()
        assert client.get(f'/assets/{aid}').status_code == 200
    report('9 extension valid, metadata, hash, preview PNG dan unduhan attachment')

    png = images['png']
    first = rows()[0]
    repeated = upload('sample.PNG', png)
    assert repeated != first['id'] and rows()[-1]['storage_path'] != first['storage_path']
    assert client.post(f'/assets/{repeated}/rename',data={'csrf_token':token,'name':'<script>escaped</script>'}).status_code == 302
    assert b'&lt;script&gt;escaped&lt;/script&gt;' in client.get(f'/assets/{repeated}').data
    assert rows()[0] == first
    assert client.post(f'/assets/{repeated}/rename',data={'name':'bad'}).status_code == 403
    with connect() as db:
        for sql in ("UPDATE assets SET sha256='bad' WHERE id=1", "UPDATE assets SET project_id=2 WHERE id=1"):
            try:
                db.execute(sql)
            except sqlite3.IntegrityError:
                pass
            else:
                raise AssertionError('identity updated')
        try:
            db.execute('INSERT INTO assets(project_id,episode_id,name,original_name,kind,format,mime_type,size_bytes,storage_path,preview_path,sha256) SELECT 2,1,name,original_name,kind,format,mime_type,size_bytes,storage_path||\'x\',preview_path||\'x\',sha256 FROM assets WHERE id=1')
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError('cross-project FK accepted')
    other = upload('other.png', png, project_id='2',episode_id='3')
    assert b'other.png' not in client.get('/assets?project_id=1&episode_id=1').data
    assert b'sample.MP3' not in client.get('/assets?project_id=1&episode_id=2').data
    assert b'sample.MP3' in client.get('/assets?episode_id=1&kind=audio').data
    assert b'escaped' in client.get('/assets?q=escaped').data
    rejected('cross.png',png,400,project_id='2',episode_id='1')
    rejected('bad.png',png,404,project_id='999')
    rejected('bad.png',png,404,episode_id='999')
    for _ in range(15):
        upload('page.gltf',models['gltf'])
    assert b'Berikutnya' in client.get('/assets').data and b'Sebelumnya' in client.get('/assets?page=2').data
    report('Scope shared/episode, filter, pagination, rename, SQL FK dan immutable, no overwrite')

    for filename in ('../bad.png','x\\bad.png','.hidden.png','x.png ','x\x00.png','a'*256+'.png'):
        rejected(filename,png,400)
    rejected('script.svg',b'<svg/>',415)
    rejected('fake.png',b'<html>bad</html>',415)
    rejected('fake.jpg',png,415)
    rejected('empty.png',b'',400)
    rejected('truncated.png',png[:-5],422)
    rejected('truncated.jpg',images['jpg'][:-2],422)
    rejected('truncated.wav',audio['wav'][:-2],422)
    rejected('fake.mp3',b'ID3'+b'\0'*50,422)
    rejected('bad.blend',b'BLENDER-v405',422)
    rejected('compressed.blend',b'\x1f\x8b'+models['blend'][:20],415)
    rejected('bad.glb',models['glb'][:-1],422)
    for uri in ('file:///etc/passwd','../secret.bin','https://example.org/a.bin','data:application/octet-stream;base64,!!!'):
        rejected('bad.gltf',json.dumps({'asset':{'version':'2.0'},'buffers':[{'byteLength':4,'uri':uri}]}).encode(),422)
    for content in (b'{"asset":{"version":"2.0"},"a":NaN}',b'{"asset":{"version":"2.0"},"a":1,"a":2}',
                    b'{"asset":{"version":"2.0"},"extras":'+b'['*70+b'0'+b']'*70+b'}',
                    b'{"asset":{"version":"2.0"},"extensionsUsed":["EXT_test"]}'):
        rejected('bad.gltf',content,422)
    rejected('bad.png',png,403,csrf_token='bad')
    assert client.post('/assets/upload',data={'file':(io.BytesIO(png),'no-token.png')}).status_code == 403
    assert client.post(f'/assets/{repeated}/rename',data={'csrf_token':token,'name':''}).status_code == 400
    assert client.get('/assets',headers={'Host':'foreign.example'}).status_code == 400
    assert client.post('/projects',data={'csrf_token':token,'name':'x'*70000}).status_code == 413
    assert client.post('/assets/upload',data={'csrf_token':token}).status_code == 415
    assert client.get('/assets/999999/download').status_code == 404
    report('Konten palsu/rusak, nama berbahaya, model external URI, CSRF dan batas Tahap 2')

    # Real per-image size limit, then resource/failure injection without disk exhaustion.
    rejected('large.png',png+b'\0'*(20*MIB),413)
    for ext, content in fixture_map.items():
        kind, mime, limit = FORMATS[ext]
        # Exercise the actual streaming comparison with small fixtures by shrinking
        # test units (not the DB constraint or production settings).
        with patch.dict(FORMATS, {ext:(kind,mime,len(content)/MIB)}):
            upload('boundary.'+ext,content)
            rejected('boundary.'+ext,content+b'0',413)
    data = MultiDict([('csrf_token',token),('project_id','1'),('episode_id',''),('name','multi'),
                      ('file',(io.BytesIO(png),'a.png')),('file',(io.BytesIO(png),'b.png'))])
    assert client.post('/assets/upload',data=data).status_code == 400
    rejected('extra.png',png,413,field1='1',field2='2',field3='3',field4='4')
    rejected('field.png',png,413,unexpected='x'*65537)
    with patch.object(assets,'REQUEST_LIMIT',1024):
        rejected('body.png',png+b'0'*1024,413)
        builder = EnvironBuilder(path='/assets/upload', method='POST', data=dict(csrf_token=token,
                                  project_id='1',episode_id='',name='chunked',file=(io.BytesIO(png+b'0'*1024),'body.png')))
        env = builder.get_environ()
        env.pop('CONTENT_LENGTH', None)
        env['wsgi.input_terminated'] = True
        assert client.open(env).status_code == 413
        builder.close()
    assert client.post('/assets/upload',data=b'',content_type='multipart/form-data; boundary=x',
                       environ_overrides={'CONTENT_LENGTH':str(251*MIB+1)}).status_code == 413
    wide = fixture(['-f','lavfi','-i','color=red:s=8194x2','-frames:v','1'],'wide.png')
    rejected('wide.png',wide,422)
    animated = fixture(['-f','lavfi','-i','testsrc2=s=32x32:r=2','-t','1','-f','apng'],'animated.png')
    rejected('animated.png',animated,422)
    surround = fixture(['-f','lavfi','-i','anullsrc=channel_layout=5.1:sample_rate=48000','-t','0.1'],'surround.wav')
    rejected('surround.wav',surround,422)
    long_audio = fixture(['-f','lavfi','-i','anullsrc=channel_layout=mono:sample_rate=8000','-t','1801','-c:a','pcm_u8'],'long.wav')
    rejected('long.wav',long_audio,422)
    rejected('external.glb',glb({'asset':{'version':'2.0'},'buffers':[{'byteLength':4,'uri':'https://example.org/data.bin'}]}),422)
    rejected('large-json.glb',glb({'asset':{'version':'2.0'},'extras':'x'*(8*MIB)}),422)
    try:
        bounded([sys.executable,'-c','print("x"*5000000)'],5)
    except subprocess.CalledProcessError:
        pass
    else:
        raise AssertionError('output limit not enforced')
    with patch.object(assets,'QUOTA',assets.used_bytes()):
        rejected('quota.png',png,507)
    with patch.object(assets,'validate',side_effect=subprocess.TimeoutExpired('ffmpeg',1)):
        rejected('timeout.png',png,422)
    with patch.object(assets,'insert_asset',side_effect=sqlite3.OperationalError('injected')):
        rejected('db.png',png,503)
    with patch.object(assets.os,'replace',side_effect=OSError(errno.ENOSPC,'injected')):
        rejected('disk.png',png,507)
    assert not list((assets.ROOT/'.staging').iterdir())
    # A commit that succeeded before the caller observed an error must never
    # lead to deleting files referenced by a committed row.
    real_insert = assets.insert_asset
    def ambiguous_commit(*args):
        real_insert(*args)
        raise sqlite3.OperationalError('injected after commit')
    with patch.object(assets,'insert_asset',ambiguous_commit):
        upload('committed.png',png,503)
    assert (DATA/rows()[-1]['storage_path']).read_bytes() == png
    fd = assets.lock_upload()
    try:
        rejected('locked.png',png,409)
        assert client.get('/assets').status_code == 200
    finally:
        os.close(fd)
    token_uuid = uuid.uuid4()
    collision = assets.scope_path(1,None)/token_uuid.hex
    collision.mkdir(mode=0o700)
    (collision/'keep').write_bytes(b'keep')
    with patch.object(assets.uuid,'uuid4',return_value=token_uuid):
        rejected('collision.png',png,409)
    assert (collision/'keep').read_bytes() == b'keep'
    original = DATA/first['storage_path']
    moved = original.with_suffix('.saved')
    original.rename(moved)
    assert client.get(f"/assets/{first['id']}/download").status_code == 404
    assert b'File aset tidak tersedia' in client.get(f"/assets/{first['id']}").data
    original.symlink_to(DATA/'session.key')
    assert client.get(f"/assets/{first['id']}/download").status_code == 404
    original.unlink()
    moved.rename(original)
    with connect() as db:
        bad_id = db.execute("INSERT INTO assets(project_id,name,original_name,kind,format,mime_type,size_bytes,storage_path,preview_path,sha256) "
                            "VALUES(1,'bad','bad.png','image','png','image/png',1,'../session.key','../preview.png',?)", ('a'*64,)).lastrowid
    assert client.get(f'/assets/{bad_id}/download').status_code == 404
    assert client.get(f'/assets/{bad_id}/preview').status_code == 404
    with connect() as db:
        db.execute('DELETE FROM assets WHERE id=?',(bad_id,))  # Corrupt test fixture only.
    assert all(p.stat().st_mode & 0o777 == (0o700 if p.is_dir() else 0o600)
               for p in assets.ROOT.rglob('*') if p.is_dir() or p.is_file() if p.name != 'keep')
    assert client.get('/assets/../session.key').status_code == 404
    report('Quota, disk/full, DB/timeout failure, collision, lock dan symlink')

    entered, release = threading.Event(), threading.Event()
    real_validate = assets.validate
    def delayed(*args):
        entered.set()
        assert release.wait(10)
        return real_validate(*args)
    def concurrent_upload():
        with app.test_client() as second:
            second.get('/assets')
            with second.session_transaction() as s:
                csrf = s['csrf_token']
            return second.post('/assets/upload',data=dict(csrf_token=csrf,project_id='1',episode_id='',name='concurrent',file=(io.BytesIO(png),'concurrent.png'))).status_code
    with patch.object(assets,'validate',delayed), ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(concurrent_upload)
        try:
            assert entered.wait(10)
            rejected('locked.png',png,409)
            assert client.get('/assets').status_code == 200
            assert client.get('/api/jobs/1').status_code == 200
            with connect() as db:
                db.execute("UPDATE projects SET description='writer available' WHERE id=1")
        finally:
            release.set()
        assert future.result(timeout=20) == 302
    report('Upload aktif nyata, request kedua ditolak, galeri dan writer DB tidak terblokir')

    # Crash after atomic publish, before metadata commit, in an independent process.
    before = rows()
    child = '''import io, os, assets
from app import create_app
a=create_app();c=a.test_client();c.get('/assets')
with c.session_transaction() as s: token=s['csrf_token']
assets.insert_asset=lambda *a: os._exit(77)
c.post('/assets/upload',data=dict(csrf_token=token,project_id='1',episode_id='',name='crash',file=(io.BytesIO(open(os.environ['STUDIO_DATA']+'/image.png','rb').read()),'crash.png')))
'''
    run = subprocess.run([sys.executable,'-B','-c',child],cwd=ROOT,timeout=30)
    assert run.returncode == 77 and rows() == before
    new = create_app()
    assert new.test_client().get('/assets').status_code == 200
    assert rows() == before
    assert upload('after-crash.png',png) > repeated
    assert original.read_bytes() == png
    with connect() as db:
        assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
    report('Crash setelah publish, orphan dipertahankan, tidak ada row parsial, restart dan lock pulih')
    print('ALL STAGE3 CHECKS PASSED',flush=True)


if __name__ == '__main__':
    main()