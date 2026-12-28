# Stage 3A — Activation and Database Migration

## Status akhir: MIGRATION PASS — ACTIVATION VERIFICATION PASS

Maintenance awal 21 Desember 2026 (waktu host, sekitar 10:51–10:53).
Database normal sudah dimigrasikan secara aditif. Flask dan worker baru aktif.
Smoke test berhenti karena navigasi halaman Job #1 masih menampilkan Tahap 2.
Tidak ada rollback otomatis, perubahan kode aplikasi, upload aset produksi,
atau pekerjaan Stage 4. Layanan yang sudah sehat dipertahankan aktif agar data
pengguna tetap dapat diakses; proses maintenance awal dihentikan.

Setelah pengguna menyetujui Opsi A, perbaikan navigasi diuji secara terisolasi
dan diterapkan pada layanan normal. Seluruh smoke test, regresi Stage 1–3,
restore tambahan, dan pemeriksaan integritas akhir lulus pada 21 Desember
2026. Stage 3A selesai; Stage 4 belum dimulai.

## Hasil ketentuan aktivasi

| No. | Pemeriksaan | Hasil |
|---|---|---|
| 1 | Audit Stage 3 dan migrasi | PASS: init_db membaca schema.sql, WAL, DDL Stage 3 dalam BEGIN IMMEDIATE/COMMIT dengan IF NOT EXISTS; log suite Stage 2 dan Stage 3 sebelumnya lulus |
| 2 | Backup SQLite terbaru | PASS: Connection.backup dari database WAL normal |
| 3 | Backup aset | PASS: belum ada aset sebelum migrasi; direktori assets sebelum perbaikan disalin, manifest aset baru tersedia |
| 4 | Restore terisolasi | PASS: schema/row identik, integrity/FK, artefak dan session key identik; migrasi ulang dua kali; dashboard, aset, Job #1 dan endpoint video HTTP 200 via test client |
| 5 | Status Flask/worker dan antrean | PASS: PID 849734/849735; tidak ada Pending/Processing, Job #1 Completed |
| 6 | Penghentian graceful | PASS: SIGTERM dashboard kemudian worker; tanpa SIGKILL; port bebas, worker lock bebas, DB masih identik dengan backup |
| 7 | Migrasi normal | PASS: dua kali init_db; schema hasil pertama dan kedua identik; WAL tetap aktif |
| 8 | Data/schema Stage 2 | PASS: seluruh row projects, episodes, jobs, sqlite_sequence dan definisi objek lama identik |
| 9 | Startup normal | PASS: Flask PID 896410 bind 127.0.0.1:5000 setelah perbaikan; worker PID 891709 tetap siap dan memegang worker.lock |
| 10 | Smoke test fitur | PASS: navigasi konsisten, 24 PNG dan satu WAV, galeri, detail, preview gambar, unduhan, rename, filter, pagination, validasi ukuran/format, CSRF dan keamanan upload |
| 11 | Job #1/playback | PASS: Completed 100%, snapshot identik, HTTP 200/206, attachment identik, full decode FFmpeg, playback Chrome, 66 artefak identik |
| 12 | Integrity dan FK | PASS: integrity_check ok, foreign_key_check kosong sebelum dan sesudah migrasi |
| 13 | Laporan dan backup | PASS: laporan ini, backup persisten awal dan tambahan, restore dan log regresi di bawah |

## Backup dan restore

Lokasi persisten di luar direktori data normal:

`/var/www/Project/testing/ai-creator-stage3a-backup-20261221-105142.NNvRP8/`

Direktori mode 0700, studio.db mode 0600; ukuran total sekitar 108 MiB termasuk restore.

- `studio.db`: snapshot pra-migrasi melalui SQLite Backup API; tidak menyalin file DB aktif secara mentah. `database.sha256` diverifikasi kembali setelah migrasi.
- `projects/`: salinan seluruh 66 artefak lama. `artifacts.sha256` berisi manifest sumber normal, diverifikasi sebelum dan sesudah penghentian, migrasi dan startup.
- `session.key` dan `session.sha256`: secret session lama disalin dan diverifikasi, tanpa mencetak isinya.
- Salinan kode, schema, template, static, dokumentasi, Stage 2 dan Stage 3; `source.sha256` memverifikasi semua sumber pra-maintenance tidak berubah.
- `restore/`: salinan DB melalui Backup API dan salinan file yang diuji terpisah memakai STUDIO_DATA. DB restore kemudian dimigrasikan, berbeda dari snapshot asli `studio.db` yang tetap tidak berubah.
- Tidak ada direktori assets pra-migrasi yang perlu disalin.

## Hasil migrasi dan integritas normal sebelum perbaikan

Objek baru: tabel `assets`, index `episodes_project_id_id`, `assets_scope`,
`assets_kind`, dua index unique otomatis SQLite (`sqlite_autoindex_assets_1`,
`sqlite_autoindex_assets_2`) serta trigger `assets_identity_immutable`.
Seluruh definisi schema lama tetap sama. Tidak ada tabel lama yang di-drop,
di-recreate atau diubah. Pemeriksaan kedua init_db menunjukkan idempotensi.

- Proyek: 1; episode: 1; job: 1 (Completed, 100%, CUDA).
- Row `projects`, `episodes`, `jobs`, `sqlite_sequence` identik terhadap backup.
- Aset: 0. Startup hanya membuat `data/assets/` (0700) dan `upload.lock` (0600).
- Integrity `ok`, foreign key kosong, mode WAL.
- 186 file Stage 1 dan 66 artefak produksi lama: daftar path dan SHA-256 identik.
- Session key dan sumber pra-maintenance: hash identik.
- pip check sebelum maintenance: tidak ada dependensi rusak. Tidak memasang paket.

## Riwayat temuan smoke test awal dan titik penghentian

HTTP nyata ke localhost:5000 mengembalikan 200 untuk `/`, `/projects/1`,
`/episodes/1`, `/jobs/1`, dan `/assets`. Assertion yang mensyaratkan link
`/assets` pada semua halaman gagal di `/jobs/1`, sebelum upload dilakukan.
Inspeksi GET mengonfirmasi dashboard/galeri memakai Stage 3 sedangkan Job #1
masih menampilkan header Tahap 2 tanpa menu Galeri Aset.

Penyebab berdasarkan inspeksi sumber: `app.py:155` meneruskan snapshot job
sebagai argumen `config` pada render_template job.html. Ini menutupi objek config
Flask yang dipakai `templates/base.html:10` untuk `config.ASSET_MANAGEMENT`.
Blueprint aset aktif (`assets.py:212`); temuan ini bukan kegagalan DDL atau
hilangnya data produksi. Saat maintenance awal dihentikan, belum ada perbaikan.

Job #1 menampilkan hasil valid, 50 frame, durasi video 2,083 s, audio 2,05 s,
dan link MP4. Karena maintenance dihentikan, belum dapat menyatakan playback
browser pada layanan normal atau rangkaian upload/rename/download lulus.

## Bukti

Pada direktori backup tersebut: `backup.log`, `restore-test.log`, `shutdown.log`,
`migration.log`, `startup.log`, `app.log`, `worker.log`, `http-test.log`,
`final-state.log`, `app.pid`, `worker.pid`, `page-.html`,
`page-projects-1.html`, `page-episodes-1.html`.
HTTP test log berisi empat GET 200 sampai assertion halaman job. GET galeri
dan pemeriksaan header tambahan tercatat pada app.log. Final-state log
mengonfirmasi integrity/FK, data lama dan status worker setelah tes berhenti.

## Penyelesaian Opsi A

Perbaikan minimal: `app.py:155` mengirim `job_config` alih-alih `config`,
dan `templates/job.html:19` membaca `job_config|tojson(indent=2)`.
`templates/base.html` tetap memakai objek konfigurasi Flask. Snapshot JSON,
worker, mekanisme produksi, dan schema tidak diubah. `stage3/test_stage3.py`
memeriksa navigasi lima halaman dan snapshot fixture yang sengaja memiliki
`ASSET_MANAGEMENT: false`. Suite Stage 3 serta Job #1 dari restore awal lulus
sebelum perubahan diterapkan ke sumber normal.

Bukti persisten tambahan (direktori mode 0700):

`/var/www/Project/testing/ai-creator-stage3a-verify.MS7UZr/`

- `pre-deploy.db`: backup database yang sudah dimigrasikan melalui SQLite
  Backup API, sebelum perbaikan/upload, mode 0600; `pre-deploy.sha256`.
- `pre-deploy-assets/`: salinan direktori aset saat masih kosong dari row aset.
- `pre-deploy-restore/`: salinan backup tersebut beserta aset, session key dan
  66 artefak dari backup awal yang masih identik. Restore tambahan diuji setelah
  regresi: dashboard, project, episode, job, galeri dan MP4 HTTP 200, integrity
  ok, FK kosong, hash video identik (`pre-deploy-restore.log`).
- `deploy.log`: antrean kosong, Flask lama 891707 dihentikan SIGTERM tanpa
  eskalasi, Flask baru 896410 aktif. Worker 891709 tidak perlu dihentikan karena
  tidak ada perubahan worker atau pipeline maupun migrasi destruktif.

### Smoke test HTTP normal

| Pemeriksaan | Hasil |
|---|---|
| Dashboard, project, episode, job, gallery, detail | HTTP 200, Galeri Aset dan Tahap 3 konsisten |
| Snapshot Job #1 | JSON tampilan identik dengan snapshot database |
| Upload PNG/WAV dengan application/octet-stream | PASS: 25 aset, ID 1–25 |
| Preview | PNG HTTP 200, dimensi maksimum 512; audio HTTP 404 sesuai kontrak preview khusus gambar |
| Unduhan | Semua 25 original identik byte-for-byte, attachment, nosniff |
| Rename | ID 1 menjadi `Stage 3A - Smoke test image 01 verified`, original dan SHA-256 tetap |
| Filter dan pagination | Pencarian nama, project, episode, image/audio; halaman pertama 24, kedua 1 |
| Validasi format dan ukuran | SVG dan PNG palsu 415; gambar >20 MiB 413 |
| Keamanan | CSRF salah 403, traversal 400, Host asing 400, endpoint lama >64 KiB 413; tidak menambah row dari upload ditolak |

Aset uji dipertahankan, tidak ada aset lama yang ditimpa. ID 1–24 adalah PNG
64×64 untuk project 1 (episode NULL), SHA-256 original sama:
`9fdfef2270fb6c9110cc878100ef0acc18ca661b082b33d04ad68c4fa24240ca`.
ID 25 adalah WAV mono 0,2 detik untuk project 1 episode 1, SHA-256:
`4e9cc5bbce2136140462d11c5fec6e6c1ed10602c2bca874dbb58e7b9be21092`.
Checksum, ukuran file, scope dan lokasi storage diperiksa; daftar ID ada pada
`asset-ids.json`, manifest akhir pada `assets-final.sha256`. Bukti HTTP pada
`normal-http.log`, HTML halaman dan fixture PNG/WAV pada direktori tambahan.

### Playback Job #1 dan browser

- `/jobs/1/video` HTTP 200, `Range: bytes=0-1023` HTTP 206 dengan byte tepat,
  `?download=1` attachment identik; `/api/jobs/1` tetap Completed.
- SHA-256 MP4: `c66c8a4af2cddced764790b86e6a7c401e9fe0062d946657bc80ed04849f770e`.
- FFprobe dan full decode video/audio dengan FFmpeg `-xerror`: PASS.
- Chrome 159 headless, navigasi enam halaman, decoding gambar, galeri/detail
  desktop 1366×900 dan mobile 390×844; mobile tanpa overflow horizontal.
- Playback nyata: currentTime 0,502838 s, durasi 2,083333 s, 1280×720,
  readyState 4, error null. Bukti `browser.log`, `job1-playback.png`,
  `gallery-desktop.png`, `gallery-mobile.png`, `detail-desktop.png`,
  `detail-mobile.png`, `job-1-ffprobe.json`, `job-1-decode.log`.

### Regresi ulang

| Suite | Hasil | Bukti di direktori tambahan |
|---|---|---|
| Stage 1 CUDA | PASS, EXIT=0, render 23,318 s | stage1-CUDA.log |
| Stage 1 CPU | PASS, EXIT=0, render 52,807 s | stage1-CPU.log |
| Stage 2 | ALL CHECKS PASSED, EXIT=0 | stage2-regression.log |
| Stage 3 | ALL STAGE3 CHECKS PASSED | stage3-regression.log, restore-navigation.log |

Stage 1 memakai salinan identik `run_test.py` dan `scene.py` di direktori
regresi agar tidak membuat output baru di Stage 1 asli. Stage 2 memakai
STUDIO_DATA sementara dan network namespace terisolasi agar port 5000 normal
tidak terganggu. Stage 3 mencakup format, batas, scope, immutable original,
lock, concurrency, quota, symlink, error injection dan orphan. Batas resource
ekstrem tetap diuji dengan simulasi sesuai REPORT.md, bukan menghabiskan disk.

### Integritas akhir dan penutupan

- `projects`, `episodes`, `jobs`, dan entri lama `sqlite_sequence` identik
  dengan backup pra-migrasi; hanya row aset dan sequence aset ditambahkan.
- Seluruh schema normal identik dengan backup setelah migrasi, integrity
  `ok`, foreign key check kosong, WAL aktif.
- Seluruh 186 file Stage 1 dan 66 artefak produksi identik, tidak ada file
  tambahan pada kedua kelompok. Backup DB awal dan session key lolos manifest.
- Manifest sumber hanya berbeda pada tiga file perbaikan yang disetujui
  sebelum laporan diperbarui. Pemeriksaan pertama memakai path `./app.py`
  versus `app.py`; normalisasi path mengonfirmasi tidak ada perubahan tambahan.
- `pip check` dan `node --check static/js/monitor.js` lulus.
- Bukti: `final-integrity.log`, `source-integrity.log`, `regression-progress.log`.
- Flask 896410, worker 891709 memegang lock, Job #1 Completed, antrean kosong,
  25 aset uji tersedia di layanan normal http://127.0.0.1:5000/assets.

Seluruh 13 ketentuan aktivasi terpenuhi. Tidak ada rollback database, penghapusan
data atau backup, perubahan Stage 1, atau pekerjaan Stage 4. Stage 3A selesai;
menunggu persetujuan pengguna sebelum tahap berikutnya.