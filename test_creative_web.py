"""Web/queue integration using a named loopback fixture, never live provider credentials."""
import base64
import fcntl
import io
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch
from PIL import Image, ImageDraw

from app import create_app
import app as web_app
import creative_service as svc
import creative_worker as worker
import database
import assets
from text_providers import OpenAICompatible, ProviderError, parse_output


class Gateway(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, content_type='application/json'):
        encoded = json.dumps(body).encode() if content_type == 'application/json' else body
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        parts = urlsplit(self.path)
        if parts.path == '/v1/models/image':
            self.reply({'data': [{'id': model} for model in ('cx/fixture-image', 'fixture/text-to-image', 'fixture/broken-image')]})
        elif parts.path == '/v1/models/info':
            model = parse_qs(parts.query).get('id', [''])[0]
            self.reply({'id': model, 'kind': 'image', 'endpoint': '/v1/images/generations',
                        'params': ['size', 'quality', 'n'] if model.startswith('cx/') else [],
                        'capabilities': ['text2img', 'edit'] if model.startswith('cx/') else ['text2img']})
        else:
            self.send_error(404)

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.calls.append((self.path, self.headers.get('Authorization'), payload))
        if self.path == '/v1/images/generations?response_format=binary':
            if payload['model'] == 'fixture/broken-image':
                self.reply(b'\x89PNG\r\n\x1a\ninvalid', 'image/png')
                return
            png = io.BytesIO()
            Image.new('RGB', (32, 32), 'blue').save(png, 'PNG')
            if 'image' in payload:
                self.reply({'data': [{'b64_json': base64.b64encode(png.getvalue()).decode()}]})
            else:
                self.reply(png.getvalue(), 'image/png')
            return
        if self.path.startswith('/reject/'):
            self.send_response(302)
            self.send_header('Location', f'http://127.0.0.1:{self.server.server_port}/v1/chat/completions')
            self.end_headers()
            return
        messages = payload.get('messages')
        data = json.loads(messages[1]['content'] if messages else payload['input'])
        if 'brief' in data:
            result = {'title': 'Cerita fixture untuk pengujian', 'synopsis': 'Roki menjaga titipan di kebun.',
                      'beats': [{'shot_id': shot['shot_id'], 'beat': shot['visible_action']} for shot in data['profile']['shots']]}
        elif 'story' in data:
            p = data['profile']
            result = {k: p[k] for k in ('renderer_id', 'visual_style')} | {
                'panels': [{'shot_id': shot['shot_id'], 'scene': f'Panel uji {i}',
                            'action_description': shot['visible_action'], 'narration': 'Roki menjaga titipan.'}
                           for i, shot in enumerate(p['shots'], 1)]}
        else:
            result = {'ok': 'studio'}
        content = json.dumps(result)
        if self.path.startswith('/reflect/'):
            content = json.dumps({'ok': 'studio', 'echo': self.headers['Authorization']})
        body = {'id': f'fixture-{len(self.server.calls)}', 'model': 'fixture-local'}
        if messages:
            content = f'```json\n{content}\n```'
            body['choices'] = [{'finish_reason': 'stop', 'message': {'content': content}}]
        else:
            body.update(status='completed', output=[{'type': 'message', 'content': [{'type': 'output_text', 'text': content}]}])
        encoded = json.dumps(body).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


class CreativeWebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Gateway)
        cls.server.calls = []
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base_url = f'http://127.0.0.1:{cls.server.server_port}/v1'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.data = Path(tempfile.mkdtemp(prefix='studio-creative-web-test-'))
        for module in (svc, database, web_app, assets):
            self.enterContext(patch.object(module, 'DATA', self.data))
        self.enterContext(patch.object(assets, 'ROOT', self.data/'assets'))
        self.app = create_app()
        self.app.testing = True
        self.client = self.app.test_client()
        page = self.client.get('/creative/providers')
        self.token = re.search(rb'name="csrf_token" value="([^"]+)"', page.data)[1].decode()

    def post(self, url, **fields):
        return self.client.post(url, data=dict(fields, csrf_token=self.token), follow_redirects=True)

    def configure(self, **overrides):
        return self.post('/creative/providers', **(dict(family='text', provider_id='9router', base_url=self.base_url,
                         model='fixture-local', api_type='chat/completions', output_mode='prompt', auth='saved',
                         api_key='test-secret-do-not-expose') | overrides))

    def project(self):
        self.post('/creative/projects', name='Proyek fixture terisolasi', brief='Roki menjaga titipan.')
        return '/creative/projects/1'

    def configure_image(self, **overrides):
        return self.post('/creative/providers', **(dict(family='image', provider_id='9router', base_url=self.base_url,
                         model='cx/fixture-image', api_type='images', output_mode='schema', auth='saved',
                         api_key='image-test-secret-not-for-display', size='1024x1024', quality='high') | overrides))

    def image_scope(self):
        path = self.client.post('/studio/projects/new', data={'csrf_token': self.token, 'name': 'Serial visual',
                               'genre': 'Serial', 'description': 'Palet kebun'}).location
        first = self.client.post(path+'/episodes', data={'title': 'Pertama', 'csrf_token': self.token}).location
        second = self.client.post(path+'/episodes', data={'title': 'Kedua', 'csrf_token': self.token}).location
        return path, first, second

    def test_image_catalog_inference_and_isolated_configuration_fixture(self):
        self.configure()
        with svc.connect() as db:
            before = svc.setting(db, 'text')
        page = self.configure_image()
        self.assertIn(b'Belum ada tes generasi berhasil', page.data)
        self.assertNotIn(b'image-test-secret-not-for-display', page.data)
        check = self.post('/studio/image-provider/inspect')
        self.assertIn(b'cx/fixture-image', check.data)
        self.assertIn(b'quality', check.data)
        self.assertIn(b'bukan hasil tes generasi', check.data)
        self.assertEqual(self.client.post('/studio/image-provider/test').status_code, 403)
        self.post('/studio/image-provider/test')
        self.assertTrue(worker.process_one())
        path, auth, payload = self.server.calls[-1]
        self.assertEqual((path, auth), ('/v1/images/generations?response_format=binary', 'Bearer image-test-secret-not-for-display'))
        self.assertEqual((payload['model'], payload['size'], payload['quality'], payload['n']), ('cx/fixture-image', '1024x1024', 'high', 1))
        with svc.connect() as db:
            self.assertEqual(svc.setting(db, 'text'), before)
            task_id = db.execute("SELECT id FROM creative_tasks WHERE action='image_test'").fetchone()[0]
        preview = f'/studio/image-provider/test/{task_id}/preview'
        with self.client.get(preview) as response:
            self.assertEqual((response.status_code, response.mimetype), (200, 'image/png'))
        self.configure_image(auth='env', api_key='')
        self.assertEqual(self.client.get(preview).status_code, 404)
        with svc.connect() as db:
            self.assertEqual(svc.setting(db, 'image')['secret'], 'image-test-secret-not-for-display')
            self.assertEqual(svc.setting(db, 'text'), before)

    def test_image_conversation_reference_and_asset_version_fixture(self):
        self.configure_image()
        project, first, second = self.image_scope()
        self.assertIn(b'Percakapan gambar', self.client.get(project+'/images').data)
        path = first+'/images'
        png = io.BytesIO()
        Image.new('RGB', (24, 24), 'red').save(png, 'PNG')
        self.client.post('/assets/upload?context=studio', data={'csrf_token': self.token, 'project_id': project.split('/')[-1],
                         'episode_id': '', 'name': 'Poster unggahan', 'file': (io.BytesIO(png.getvalue()), 'poster.png')})
        with database.connect() as db:
            ref = db.execute('SELECT id FROM assets').fetchone()[0]
        self.post(path, name='Konsep baru', prompt='Buat poster tanpa teks.', reference_id=ref, include_context='1')
        self.assertTrue(worker.process_one())
        call = self.server.calls[-1][2]
        self.assertIn('Palet kebun', call['prompt'])
        self.assertNotIn('Konsep baru', call['prompt'])
        self.assertEqual(call['image'], 'data:image/png;base64,' + base64.b64encode(png.getvalue()).decode())
        with svc.connect() as db:
            task = db.execute('SELECT task_id FROM image_turns').fetchone()[0]
        version = f'{path}/{task}'
        with self.client.get(version+'/preview') as resp:
            self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.client.get(f'{second}/images/{task}/preview').status_code, 404)
        self.assertEqual(self.client.get(f'{project}/images/{task}/preview').status_code, 404)
        self.assertIn(b'Setujui versi', self.post(version+'/save').data)
        self.assertIn(b'Gambar ditolak', self.post(version+'/reject').data)
        self.assertIn(b'Ditolak', self.client.get(path).data)
        self.post(path, name='Konsep revisi', prompt='Tambahkan bingkai hijau.', parent_id=task, edit_parent='1')
        self.assertTrue(worker.process_one())
        revised_call = self.server.calls[-1][2]
        self.assertIn('Buat poster tanpa teks.', revised_call['prompt'])
        self.assertIn('Tambahkan bingkai hijau.', revised_call['prompt'])
        self.assertIn('data:image/png;base64,', revised_call['image'])
        with svc.connect() as db:
            revised = db.execute('SELECT task_id FROM image_turns WHERE parent_id=?', (task,)).fetchone()[0]
        self.post(f'{path}/{revised}/approve')
        for _ in range(2):
            self.assertIn(b'Buka versi di pustaka aset', self.post(f'{path}/{revised}/save').data)
        with database.connect() as db:
            rows = db.execute('SELECT episode_id,name FROM assets ORDER BY id').fetchall()
            self.assertEqual([tuple(r) for r in rows], [(None, 'Poster unggahan'), (int(first.split('/')[-1]), 'Konsep revisi')])
        self.assertIn(b'Konsep revisi', self.client.get(first).data)
        self.assertNotIn(b'Konsep revisi', self.client.get(second).data)

    def test_image_rejects_unlisted_unsupported_and_invalid_results_fixture(self):
        _, first, _ = self.image_scope()
        for model, size, message in (
                ('fixture-not-listed', '', b'tidak tercantum'),
                ('fixture/text-to-image', '1024x1024', b'tidak mengiklankan parameter size'),
                ('fixture/broken-image', '', b'validasi konten')):
            self.configure_image(model=model, size=size, quality='')
            self.post(first+'/images', name='Tidak masuk pustaka', prompt='Uji kontrak gambar.')
            self.assertTrue(worker.process_one())
            self.assertIn(message, self.client.get(first+'/images').data)
        with database.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM assets').fetchone()[0], 0)

    def test_navigation_csrf_and_missing_credentials(self):
        for path in ('/', '/legacy', '/creative/providers', '/creative/projects', '/creative/videos'):
            self.assertEqual(self.client.get(path).status_code, 200)
        baseline = self.client.get('/creative/videos/baseline', headers={'Range': 'bytes=0-31'})
        self.assertEqual(baseline.status_code, 206)
        baseline.close()
        self.assertEqual(self.client.post('/creative/providers/test').status_code, 403)
        rejected = self.client.post('/creative/providers', data={'api_key': 'csrf-rejected-key'})
        self.assertEqual(rejected.status_code, 403)
        self.assertIn(b'Sesi formulir tidak valid.', rejected.data)
        self.assertNotIn(b'csrf-rejected-key', rejected.data)
        oversized = self.post('/creative/providers', api_key='x' * 70_000)
        self.assertEqual(oversized.status_code, 413)
        self.assertIn(b'Formulir terlalu besar.', oversized.data)
        with patch.dict(os.environ, {'OPENAI_API_KEY': '', 'STUDIO_OPENAI_API_KEY': ''}):
            self.assertIn(b'API Key belum tersedia', self.post('/creative/providers/test').data)
            self.assertIn(b'API Key belum tersedia', self.post(self.project()+'/story').data)
            self.assertFalse(worker.process_one())

    def test_configuration_and_real_loopback_protocol(self):
        calls = len(self.server.calls)
        saved = self.configure()
        self.assertEqual(saved.history[0].status_code, 303)
        self.assertEqual(saved.history[0].location, '/creative/providers')
        for text in (b'Konfigurasi 9Router berhasil disimpan.', b'Provider: 9Router', self.base_url.encode(),
                     b'fixture-local', b'Jenis API: Chat Completions', b'Sumber autentikasi: API Key tersimpan di backend',
                     b'Test Connection', b'Konfigurasi aktif belum diuji.'):
            self.assertIn(text, saved.data)
        self.assertNotIn(b'Tes koneksi berhasil', saved.data)
        self.assertNotIn(b'test-secret-do-not-expose', saved.data)
        self.assertEqual(len(self.server.calls), calls)
        self.assertNotIn(b'berhasil disimpan', self.client.get('/creative/providers').data)
        self.assertIn(b'Konfigurasi 9Router berhasil disimpan.', self.configure(family='tts', model='tts-test', api_key='test-independent-tts').data)
        self.assertNotIn(b'test-secret-do-not-expose', self.client.get('/creative/providers').data)
        self.assertNotIn(b'test-independent-tts', self.client.get('/creative/providers').data)
        self.assertIn(b'Masukkan API Key baru', self.configure(base_url=self.base_url+'/berubah', api_key='').data)
        self.assertIn(b'Base URL tidak valid', self.configure(base_url='http://example.com/v1').data)
        queued = self.post('/creative/providers/test')
        self.assertIn(b'Tes koneksi dalam antrean.', queued.data)
        self.assertNotIn(b'Tes koneksi berhasil', queued.data)
        self.assertTrue(worker.process_one())
        self.assertIn(b'Tes koneksi berhasil.', self.client.get('/creative/providers').data)
        path, key, payload = self.server.calls[-1]
        self.assertEqual((path, key), ('/v1/chat/completions', 'Bearer test-secret-do-not-expose'))
        self.assertNotIn('response_format', payload)
        with svc.connect() as db:
            self.assertEqual(svc.setting(db, 'text')['model'], 'fixture-local')
            self.assertEqual(svc.setting(db, 'tts')['model'], 'tts-test')
        self.assertEqual((self.data/'creative.db').stat().st_mode & 0o777, 0o600)
        direct = OpenAICompatible('openai', self.base_url, 'fixture-local', 'responses', 'schema', 'fixture-key')
        direct.test()
        self.assertIs(self.server.calls[-1][2]['text']['format']['strict'], True)
        no_redirect = OpenAICompatible('9router', self.base_url.replace('/v1', '/reject'), 'fixture-local',
                                       'chat/completions', 'prompt', 'fixture-key')
        with self.assertRaisesRegex(ProviderError, 'HTTP 302'):
            no_redirect.test()
        self.assertEqual(self.server.calls[-1][0], '/reject/chat/completions')
        echo = OpenAICompatible('9router', self.base_url.replace('/v1', '/reflect'), 'fixture-local',
                                 'chat/completions', 'prompt', 'fixture-key')
        with self.assertRaisesRegex(ProviderError, 'mengandung kredensial'):
            echo.test()

    def test_provider_validation_retains_safe_draft(self):
        self.configure()
        with svc.connect() as db:
            previous = svc.setting(db, 'text')
        response = self.configure(base_url='http://example.com/v1', model='draft-model', output_mode='object',
                                  api_key='rejected-test-secret')
        self.assertEqual(response.status_code, 422)
        for text in (b'Konfigurasi tidak disimpan.', b'Base URL tidak valid', b'value="http://example.com/v1"',
                     b'value="draft-model"', b'fixture-local'):
            self.assertIn(text, response.data)
        self.assertRegex(response.data, rb'value="object"\s+selected')
        self.assertNotIn(b'rejected-test-secret', response.data)
        secret_in_url = self.configure(base_url='https://example.com/v1?token=hidden-url-secret',
                                       model='rejected-test-secret', api_key='rejected-test-secret')
        self.assertNotIn(b'hidden-url-secret', secret_in_url.data)
        self.assertNotIn(b'rejected-test-secret', secret_in_url.data)
        former_key = self.configure(model='test-secret-do-not-expose', api_key='replacement-secret')
        self.assertEqual(former_key.status_code, 422)
        self.assertNotIn(b'test-secret-do-not-expose', former_key.data)
        self.assertNotIn(b'replacement-secret', former_key.data)
        with svc.connect() as db:
            self.assertEqual(svc.setting(db, 'text'), previous)

    def test_provider_commit_failure_preserves_previous_configuration(self):
        self.configure()
        with svc.connect() as db:
            previous = svc.setting(db, 'text')
            # Deferred constraint fails at commit, after the provider UPDATE succeeds.
            db.executescript('''CREATE TABLE test_provider_guard (
                project_id INTEGER REFERENCES creative_projects(id) DEFERRABLE INITIALLY DEFERRED);
                CREATE TRIGGER test_provider_commit AFTER UPDATE ON provider_settings BEGIN
                    INSERT INTO test_provider_guard VALUES(-1);
                END;''')
        failed = self.configure(model='draft-after-commit-failure', api_key='new-private-test-key')
        self.assertEqual(failed.status_code, 503)
        self.assertIn(b'Penyimpanan lokal tidak dapat ditulis.', failed.data)
        self.assertIn(b'value="draft-after-commit-failure"', failed.data)
        self.assertIn(b'fixture-local', failed.data)
        for private in (b'FOREIGN KEY', b'new-private-test-key', b'test-secret-do-not-expose', b'berhasil disimpan'):
            self.assertNotIn(private, failed.data)
        with svc.connect() as db:
            self.assertEqual(svc.setting(db, 'text'), previous)
            self.assertEqual(db.execute('SELECT count(*) FROM test_provider_guard').fetchone()[0], 0)

    def test_provider_connection_failure_is_separate_and_revision_scoped(self):
        self.configure()
        self.post('/creative/providers/test')
        self.assertTrue(worker.process_one())
        saved = self.configure(base_url=self.base_url.replace('/v1', '/reject'))
        self.assertIn(b'Konfigurasi aktif belum diuji.', saved.data)
        self.assertNotIn(b'Tes koneksi berhasil', saved.data)
        self.post('/creative/providers/test')
        self.assertTrue(worker.process_one())
        failed = self.client.get('/creative/providers')
        self.assertIn(b'Tes koneksi gagal. Provider menjawab HTTP 302.', failed.data)
        self.assertNotIn(b'berhasil disimpan', failed.data)

    def test_story_review_and_render(self):
        self.configure()
        url = self.project()
        self.assertIn(b'Tahap ini belum tersedia', self.post(url+'/board').data)
        self.post(url+'/story')
        self.assertTrue(worker.process_one())
        self.assertIn(b'Cerita fixture', self.client.get(url).data)
        self.post(url+'/board')
        self.assertTrue(worker.process_one())
        page = self.client.get(url)
        self.assertIn(b'Review 9 panel', page.data)
        digest = re.search(rb'name="revision" value="([a-f0-9]{64})"', page.data)[1].decode()
        self.assertIn(b'Setujui versi storyboard', self.post(url+'/render', revision=digest).data)
        self.post(url+'/approve', revision=digest)
        with svc.connect() as db:
            board = json.loads(db.execute('SELECT storyboard FROM creative_projects').fetchone()[0])
        self.assertIn(b'Storyboard disetujui', self.client.get(url).data)
        fields = {f'{key}_{i}': panel[key] for i, panel in enumerate(board['panels'])
                  for key in ('scene', 'action_description', 'narration')}
        fields['narration_0'] = 'Roki membawa pesan.'
        self.assertIn(b'Persetujuan lama tidak berlaku', self.post(url+'/revise', revision=digest, **fields).data)
        self.assertIn(b'Versi storyboard berubah', self.post(url+'/approve', revision=digest).data)
        digest = re.search(rb'name="revision" value="([a-f0-9]{64})"', self.client.get(url).data)[1].decode()
        self.post(url+'/approve', revision=digest)
        self.post(url+'/render', revision=digest)
        with (self.data/'worker.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertFalse(worker.process_one())
        if os.environ.get('STUDIO_TEST_REAL_RENDER') == '1':
            print(f'Blender nyata; data tes terisolasi: {self.data}', flush=True)
            self.assertTrue(worker.process_one())
        else:
            def simulated_render(dest, plan):
                self.assertEqual(plan['panels'][0]['narration'], 'Roki membawa pesan.')
                (dest/'result.mp4').write_bytes(b'not-a-video-unit-test')
                (dest/'storyboard-3x3.png').write_bytes(b'not-a-png-unit-test')
                (dest/'result.json').write_text('{"status":"TEST_ONLY"}')
            with patch.object(svc.RENDERERS[svc.DEFAULT_RENDERER], 'render', side_effect=simulated_render):
                self.assertTrue(worker.process_one())
        with svc.connect() as db:
            task = db.execute("SELECT * FROM creative_tasks WHERE action='render'").fetchone()
        self.assertEqual(task['status'], 'done', (self.data, task['message']))
        out = svc.output_dir(task['id'])
        self.assertEqual(json.loads((out/'demo.json').read_text())['review_sha256'], digest)
        if os.environ.get('STUDIO_TEST_REAL_RENDER') == '1':
            self.assertEqual(json.loads(task['result'])['frames'], 648)
            print(f'MP4: {out / "result.mp4"}', flush=True)
        response = self.client.get(f"/creative/videos/{task['id']}", headers={'Range': 'bytes=0-7'})
        self.assertEqual(response.status_code, 206)
        response.close()
        image = self.client.get(f"/creative/videos/{task['id']}/storyboard")
        self.assertEqual((image.status_code, image.mimetype), (200, 'image/png'))
        image.close()
        self.assertIn(b'Unduh MP4', self.client.get('/creative/videos').data)

    def test_project_episode_production_studio(self):
        self.configure()
        fields = dict(name='Serial studio', genre='Serial', renderer_id=svc.DEFAULT_RENDERER,
                      description='Konsep utama', characters='Sahabat bersama', locations='Kebun bersama',
                      visual_style='Palet senja')
        project = self.client.post('/studio/projects/new', data=dict(fields, csrf_token=self.token))
        self.assertEqual(project.status_code, 303)
        project = project.location
        self.assertIn(b'Serial studio', self.client.get('/').data)
        first = self.client.post(project+'/episodes', data={'title': 'Episode pertama', 'csrf_token': self.token}).location
        second = self.client.post(project+'/episodes', data={'title': 'Episode kedua', 'csrf_token': self.token}).location
        pid, eid = project.rsplit('/', 1)[1], first.rsplit('/', 1)[1]
        png, audio = io.BytesIO(), io.BytesIO()
        Image.new('RGB', (32, 32), 'purple').save(png, 'PNG')
        with wave.open(audio, 'wb') as wav:
            wav.setparams((1, 2, 8000, 0, 'NONE', 'not compressed'))
            wav.writeframes(b'\0\0' * 2400)

        def upload(name, filename, data, episode_id=''):
            return self.client.post('/assets/upload?context=studio', data={'csrf_token': self.token, 'project_id': pid,
                                    'episode_id': episode_id, 'name': name, 'file': (io.BytesIO(data), filename)})

        self.assertEqual(upload('Berkas rusak', 'rusak.png', b'not-png').status_code, 415)
        uploaded = upload('Poster bersama', 'cover.png', png.getvalue())
        self.assertEqual((uploaded.status_code, uploaded.location), (303, project+'#references'))
        uploaded = upload('Narator episode pertama', 'voice.wav', audio.getvalue(), eid)
        self.assertEqual((uploaded.status_code, uploaded.location), (303, first+'#references'))
        with database.connect() as db:
            poster, voice = [row['id'] for row in db.execute('SELECT id FROM assets ORDER BY id')]
        self.assertEqual(self.client.get(f'/assets/{poster}/preview', buffered=True).status_code, 200)
        media = self.client.get(f'/assets/{voice}/audio', headers={'Range': 'bytes=0-31'}, buffered=True)
        self.assertEqual((media.status_code, media.mimetype, media.data[:4]), (206, 'audio/wav', b'RIFF'))
        self.assertEqual(self.client.get(f'/assets/{poster}/audio').status_code, 404)
        self.assertIn(b'Detail proyek tersimpan', self.post(project, **fields, cover_id=poster).data)
        details = dict(title='Episode pertama', description='Perjalanan singkat', story_text='Cerita asli\nBaris kedua.',
                       voice_id=voice, target_seconds='27', characters='Tamu episode')
        self.assertIn(b'Detail episode tersimpan', self.post(first, **details).data)
        self.assertIn(b'Cerita asli\nBaris kedua.', self.client.get(first).data)
        inherited = self.client.get(second).data
        self.assertIn(b'Poster bersama', inherited)
        self.assertIn(b'Sahabat bersama', inherited)
        self.assertNotIn(b'Narator episode pertama', inherited)
        self.assertIn(b'Pilih aset dengan jenis yang sesuai', self.post(second, title='Kedua', voice_id=voice).data)

        production = first+'/production'
        self.assertIn(b'Production Studio', self.post(production).data)
        with svc.connect() as db:
            cid = db.execute('SELECT creative_id FROM studio_productions').fetchone()[0]
        action = f'/creative/projects/{cid}'
        self.post(action+'/story')
        self.assertTrue(worker.process_one())
        data = json.loads(self.server.calls[-1][2]['messages'][1]['content'])
        self.assertIn('Cerita asli Baris kedua.', data['brief'])
        self.post(action+'/story')
        self.assertTrue(worker.process_one())
        developed = json.loads(self.server.calls[-1][2]['messages'][1]['content'])
        self.assertIn('Kembangkan cerita: Roki menjaga titipan di kebun.', developed['brief'])
        self.assertIn('Materi episode: Cerita asli Baris kedua.', developed['brief'])
        manual = dict(title='Cerita produksi saya', synopsis='Sinopsis produksi',
                      **{f'beat_{i}': f'Beat manual {i+1}' for i in range(len(data['profile']['shots']))})
        self.assertIn(b'Cerita tersimpan', self.post(action+'/manual-story', **manual).data)
        self.post(action+'/board')
        self.assertTrue(worker.process_one())
        data = json.loads(self.server.calls[-1][2]['messages'][1]['content'])
        self.assertEqual(data['story']['title'], 'Cerita produksi saya')
        self.assertIn('Narator episode pertama', [ref['nama'] for ref in data['reference']['referensi']])

        def revision():
            return re.search(rb'name="revision" value="([a-f0-9]{64})"', self.client.get(production).data)[1].decode()

        digest = revision()
        self.assertIn(b'Setujui versi storyboard', self.post(action+'/render', revision=digest).data)
        self.post(action+'/approve', revision=digest)
        with svc.connect() as db:
            self.assertIsNone(db.execute("SELECT id FROM creative_tasks WHERE action='render'").fetchone())
        self.post(action+'/board', revision=digest)
        self.assertTrue(worker.process_one())
        digest = revision()
        self.assertIn(b'Setujui versi storyboard', self.post(action+'/render', revision=digest).data)
        self.post(action+'/approve', revision=digest)
        self.assertIn(b'masuk antrean', self.post(action+'/render', revision=digest).data)
        if os.environ.get('STUDIO_TEST_REAL_RENDER') == '1':
            print(f'Blender nyata · alur proyek/episode: {self.data}', flush=True)
            self.assertTrue(worker.process_one())
        else:
            def simulated_render(dest, plan):
                self.assertEqual(plan['title'], 'Cerita produksi saya')
                (dest/'result.mp4').write_bytes(b'studio-test-video')
                (dest/'result.json').write_text('{"status":"TEST_ONLY"}')

            with patch.object(svc.RENDERERS[svc.DEFAULT_RENDERER], 'render', side_effect=simulated_render):
                self.assertTrue(worker.process_one())
        with svc.connect() as db:
            task = db.execute("SELECT * FROM creative_tasks WHERE action='render'").fetchone()
            self.assertEqual(task['status'], 'done', task['message'])
        self.assertEqual(self.client.get(f'/creative/videos/{task["id"]}', buffered=True).status_code, 200)
        self.assertIn(b'Tonton video', self.client.get(first).data)
        videos = self.client.get('/creative/videos').data
        self.assertIn(first.encode(), videos)
        self.assertIn(b'Episode pertama', videos)
        manual['beat_0'] = 'Revisi manual'
        self.post(action+'/manual-story', **manual)
        self.assertIn(b'Storyboard belum tersedia', self.post(action+'/render', revision=digest).data)
        self.assertIn(b'Tonton video', self.client.get(first).data)

    def test_renderer_selection_is_independent_of_genre(self):
        renderer = svc.RENDERERS[svc.DEFAULT_RENDERER]
        with patch.dict(svc.RENDERERS, {'alt-fixture': renderer}):
            new = self.client.get('/studio/projects/new')
            self.assertIn(b'value="alt-fixture"', new.data)
            invalid = self.post('/studio/projects/new', name='Konsep', genre='Explainer', renderer_id='bad-renderer')
            self.assertEqual(invalid.status_code, 422)
            saved = self.client.post('/studio/projects/new', data={'csrf_token': self.token, 'name': 'Konsep',
                                     'genre': 'Explainer', 'renderer_id': 'alt-fixture'})
            self.assertEqual(saved.status_code, 303)
            ep = self.client.post(saved.location+'/episodes', data={'csrf_token': self.token, 'title': 'Bagian I'})
            self.assertEqual(ep.status_code, 303)
            self.post(ep.location+'/production')
            with svc.connect() as db:
                self.assertEqual(db.execute('SELECT renderer_id FROM creative_projects').fetchone()[0], 'alt-fixture')

    def test_safe_json_fallback(self):
        self.assertEqual(parse_output('```json\n{"ok":true}\n```'), {'ok': True})
        for data in ('{"ok":true,"ok":false}', '{"bad":NaN}', 'prose {"ok":true}',
                     '{"ok":true} {"other":true}', '[]'):
            with self.subTest(data=data), self.assertRaises(ProviderError):
                parse_output(data)

    def test_contact_sheet_ascii_truncation(self):
        renderer = svc.RENDERERS[svc.DEFAULT_RENDERER]
        profile = renderer.profile()
        (self.data/'frames').symlink_to(renderer.VISUAL/'frames', target_is_directory=True)
        # Stress layout truncation independently of the production text contract.
        label = ('contoh label panjang ' * 10).strip()
        plan = dict(profile, panels=[dict(shot, scene=label, narration=label) for shot in profile['shots']])
        draw_text = ImageDraw.ImageDraw.text
        drawn = []

        def capture(draw, xy, text, *args, **kwargs):
            drawn.append(text)
            return draw_text(draw, xy, text, *args, **kwargs)

        with patch.object(ImageDraw.ImageDraw, 'text', capture):
            renderer.contact_sheet(self.data, plan)
        self.assertIn('01 | 0 - 3 dtk | Wide', drawn)
        self.assertTrue(any(text.endswith('...') for text in drawn))
        with Image.open(self.data/'storyboard-3x3.png') as png:
            self.assertEqual(png.size, (1440, 1086))
            png.verify()


if __name__ == '__main__':
    unittest.main()