# Stage 3B Tahap 6 — Audit dan rancangan timezone WIB

Status: **RANCANGAN DIREVISI — IMPLEMENTASI ISOLATED DISETUJUI**.
Persetujuan pengguna mencakup kandidat Tahap 6 saja. Maintenance dan
production activation tidak disetujui.

Dokumen ini melengkapi `STAGE3B_PLAN.md` bagian 7–10, bukan mengganti gate
penerimaan, portability atau B22. Persetujuan implementasi terisolasi Tahap 6
bukan persetujuan deployment/aktivasi production. Aktivasi tetap memerlukan
review diff, backup terbaru, restore teruji, maintenance graceful dan izin
terpisah. Tidak memulai Stage 4, GPT, TTS atau AI Story Generator.

## 1. Lingkup dan metode audit

- Production: `/var/www/Project/testing/ai-creator-studio`.
- Source kandidat Tahap 5: `/var/www/Project/testing/ai-creator-stage3b-phase5.Rp0CCi/source`.
- Evidence kandidat: `/var/www/Project/testing/ai-creator-stage3b-phase5.Rp0CCi` (`tmp`, `regression`, `final-integrity-verified.log`, `source-diff.log`).
- Setup report lama: `/var/www/Project/testing/ai-creator-stage3b-phase2.W6vYzE/workspace/reports`.

Audit hanya membaca source Python/SQL/HTML/JS/shell, schema, enam DB,
manifest/report, contoh log, evidence regression dan identitas proses.
DB dibuka dengan SQLite `mode=ro&immutable=1` setelah memeriksa WAL/journal
nonkosong; ukuran/mtime diperiksa tetap sama setelah pembacaan. Ini observasi
file DB pada saat audit, bukan snapshot live yang dijamin konsisten terhadap
writer eksternal. Tidak menjalankan `create_app`, `init_db`, HTTP production,
setup, launcher start/stop atau regression lama. Hanya dokumen ini ditambahkan.

## 2. Hasil audit aktual

### 2.1 Database dan arti waktu

`schema.sql` production dan kandidat identik. Semua field waktu berikut
bertipe TEXT; SQLite `CURRENT_TIMESTAMP` menghasilkan UTC dengan format
`YYYY-MM-DD HH:MM:SS` (presisi detik, tanpa penanda offset).

| Entitas | Field | Sumber dan arti |
|---|---|---|
| Project | `created_at`, `updated_at` | Default INSERT (`app.py`); UPDATE nama/deskripsi memakai `CURRENT_TIMESTAMP`. Tidak ada field selesai. |
| Episode | `created_at`, `updated_at` | Default INSERT; UPDATE judul/deskripsi memakai `CURRENT_TIMESTAMP`. Tidak ada field selesai. |
| Job | `created_at` | Default saat `database.enqueue`, termasuk retry sebagai job baru. |
| Job | `started_at` | `worker.claim()` saat transisi Pending ke Processing; nullable. |
| Job | `finished_at` | `worker.finish()` untuk Completed/Failed; recovery Processing memakai `CURRENT_TIMESTAMP` (`worker.py` production, `stage3b/runtime.py:recover_jobs` kandidat). Nullable. Waktu recovery bukan waktu crash yang pasti. |
| Asset | `created_at`, `updated_at` | Default INSERT saat metadata upload disimpan (`assets.py`); rename mengubah `updated_at`. Bukan waktu file asli dibuat atau mulai upload. Tidak ada field selesai. |

Waktu `updated_at` bukan otomatis waktu penyelesaian project/episode. Jangan
membuat status selesai atau kolom baru dari asumsi tersebut. Hasil valid
terakhir episode dapat menampilkan `finished_at` job Completed yang dipilih.
Tidak mengubah arti timestamp recovery, immutable snapshot atau asset identity.

Pemeriksaan seluruh nilai sembilan kolom pada enam DB (bukan sampling row):

| DB | Project | Episode | Job | Asset | Nilai non-null sesuai format UTC lama |
|---|---:|---:|---:|---:|---:|
| Production `data/studio.db` | 1 | 1 | 1 | 25 | 57 |
| Tahap 5 `tmp/studio-data/studio.db` | 1 | 1 | 3 | 25 | 63 |
| `tmp/reference-bundle/data/studio.db` | 1 | 1 | 1 | 25 | 57 |
| `tmp/history-bundle/data/studio.db` | 1 | 1 | 8 | 0 | 28 |
| `tmp/history-smoke/data/studio.db` | 1 | 1 | 9 | 0 | 31 |
| `tmp/model-smoke/data/studio.db` | 1 | 1 | 1 | 32 | 71 |

307 nilai non-null, seluruhnya parseable dengan format lama; tidak ditemukan
NULL atau format lain pada dataset tersebut. Schema tetap mengizinkan NULL
pada job Pending/Processing. Tidak ditemukan job dengan `started_at <
created_at`, `finished_at < started_at` atau `finished_at < created_at`.
Format sendiri tidak membuktikan zona waktu: interpretasi UTC didukung oleh
seluruh jalur penulisan aplikasi yang ditemukan (`CURRENT_TIMESTAMP`).
Belum membuktikan asal setiap nilai dari direct/manual writer atau seluruh
backup lama di luar enam DB; audit tambahan per dataset sebelum interpretasi
otomatis jika ada sumber lain atau pola berbeda.

Contoh aktual production job #1:

| Field SQLite mentah | Presentasi yang direncanakan |
|---|---|
| `created_at = 2026-12-21 02:53:05` | `21-12-2026 09:53:05 WIB` |
| `started_at = 2026-12-21 02:53:05` | `21-12-2026 09:53:05 WIB` |
| `finished_at = 2026-12-21 02:53:29` | `21-12-2026 09:53:29 WIB` |

Selisih timestamp 24 detik, bukan otomatis durasi render presisi tinggi.

### 2.2 UI, API, log dan output

| Lokasi | Kondisi saat audit / masalah |
|---|---|
| `templates/dashboard.html` | Daftar project dan job terbaru belum menampilkan waktu. |
| `templates/project.html`, `templates/episode.html` | Metadata waktu project/episode belum tampil. Riwayat job episode menampilkan `created_at` mentah dengan judul UTC. |
| `templates/job.html` | Menampilkan created/started/finished mentah; label UTC hanya pada dibuat. Durasi render/audio/video dalam detik. |
| `templates/asset.html`, `templates/assets.html` | Detail upload/rename berlabel UTC dan mentah; galeri belum menampilkan waktu. |
| `app.py:job_status`, `GET /api/jobs/<int:item_id>` | `jsonify(status(job_data(...)))` mengirim seluruh row job termasuk tiga timestamp SQLite tanpa offset, serta log tail. Satu endpoint JSON aplikasi yang ditemukan. |
| `static/js/monitor.js` | Tidak parse atau konversi timestamp; polling status/progress/log, reload terminal state. Halaman tidak memperbarui waktu mulai selama polling. |
| Flask/Werkzeug access log | Format default local OS tanpa offset, contoh `[21/Dec/2026 15:21:47]` pada log launcher. Flask warning menggunakan `asctime` tanpa offset, contoh `[2026-12-21 15:09:45,337]` pada model smoke. |
| `worker.py`, `stage3b/launcher_linux.py`, `stage2/production_runner.py` | Print status/fase tidak bertimestamp. `worker.log` per job memuat stdout/stderr runner dan traceback. Log mentah render/encode/decode dan resource report memuat output tool, waktu build, elapsed, bukan seluruhnya wall-clock. |
| `stage3b/launcher_linux.py:check`, `templates/environment.html` | `report.time` sudah ISO dengan `+00:00`. TXT, heading web dan JSON dump web masih UTC. Nested backup summary menampilkan `created_utc`. Report point-in-time, bukan live status. |
| `stage3b/setup_linux.py` | Setup report `started`/`finished` memakai `time.time()` (Unix epoch detik/pecahan). Probe/phase print tanpa timestamp. Receipt runtime tidak punya waktu transaksi tersendiri. Empat report Tahap 2 yang dibaca memang menyimpan angka epoch. |
| `stage3b/backup.py`, launcher `backup_summary` | `manifest.created_utc` sudah ISO ber-offset UTC. Restore membawa manifest lama, **bukan** waktu restore; `VERIFIED` berisi checksum manifest. CLI belum menampilkan waktu restore eksplisit. |
| `stage1/run_test.py`, `stage2/production_runner.py` | JSON snapshot/progress/result/timeline/runtime mengandung konfigurasi, hitungan frame, waktu media relatif dan durasi; FFprobe `start_time`/`duration` bukan timestamp kalender. Sample output job #1 tidak memiliki `creation_time`. |
| `stage3b/launcher_linux.py:process` | `start` dari `/proc/<pid>/stat` (clock ticks sejak boot) dan `boot` ID adalah identitas lifecycle. `st_mtime_ns` dipakai memilih report/log. Bukan timestamp UI untuk langsung dikonversi. |
| Flask/file HTTP | `Date`, `Last-Modified`, cookie expiry dan header cache mengikuti protokol HTTP; tidak boleh diubah menjadi WIB. Download log/asset dan binary media mempertahankan bytes asli. |

Contoh artefak aktual:

- Environment terbaru `tmp/launcher/check-_gp41v1c/environment.json`:
  `2026-12-21T08:20:14.055033+00:00` (WIB 15:20:14, tanggal sama).
- Reference bundle `created_utc`: `2026-12-21T07:28:44.170171+00:00`.
- History bundle dan history restore sama-sama `2026-12-21T07:31:49.277264+00:00`,
  membuktikan field tersebut tidak berubah menjadi waktu restore.
- Host saat audit menggunakan `Asia/Jakarta`, offset `+0700`. Bootstrap
  `/usr/bin/python3`, production `.venv/bin/python` dan managed Python 3.14.4
  berhasil load `ZoneInfo('Asia/Jakarta')` dan konversi UTC 31 Desember 17:00
  menjadi 1 Januari 00:00 +07:00. Tidak menganggap timezone host selalu WIB.
- Belum ada `tzdata` dalam manifest paket kandidat; host Linux menyediakan
  `/usr/share/zoneinfo/Asia/Jakarta`. Ketersediaan data IANA pada clean Linux,
  Windows native dan offline runtime lain belum terbukti.

## 3. Kontrak timezone yang diusulkan

| Lapisan | Standar |
|---|---|
| SQLite | Tetap UTC dalam format existing `YYYY-MM-DD HH:MM:SS`. Tidak migrasi schema, tidak UPDATE timestamp lama untuk timezone. |
| HTML/tampilan terminal manusia | `DD-MM-YYYY HH:mm:ss WIB`, zona `Asia/Jakarta` tetap, tidak mengikuti zona browser/host. Semua label waktu, termasuk log, harus eksplisit. |
| JSON API aplikasi | RFC 3339/ISO 8601 UTC dengan offset eksplisit `+00:00` (bentuk canonical), contoh `2026-12-21T02:53:05+00:00`. `null` bila waktu belum ada. Pertahankan nama field dan tipe string/null existing; perubahan format didokumentasikan. WIB hanya pada lapisan tampilan. |
| JSON report/manifest mesin | Field UTC existing tetap UTC dengan `+00:00`, presisi asal terjaga. Field tambahan presentasi `*_wib` ber-offset `+07:00` bila dibutuhkan; label format per field jelas. |
| Log aplikasi baru | ISO 8601 dengan offset eksplisit dan WIB, contoh `2026-12-21T15:21:47.123+07:00`, level/komponen/event. |
| Durasi dan identitas proses | Tetap angka/detik/clock ticks, tidak dikenai konversi timezone. |

Gunakan stdlib `datetime`, `timezone.utc`, `zoneinfo.ZoneInfo('Asia/Jakarta')`.
Satu helper kecil dengan parsing berdasarkan kontrak field: SQLite legacy UTC,
ISO aware (termasuk UTC `Z`, `+00:00`, WIB dan offset lain), epoch detik khusus
report setup. Timestamp SQLite naive yang valid diberi informasi UTC terlebih
dahulu; ISO aware langsung `astimezone`; epoch memakai `fromtimestamp` dengan
UTC eksplisit. Jangan memakai `replace(tzinfo=Jakarta)` pada waktu UTC,
`timedelta(hours=7)`, penambahan SQL jam atau `astimezone()` tanpa target.
Jangan menebak zona dari input naive umum, metadata file, host atau browser.

Helper menjaga instant dan presisi asal, menerima NULL sesuai kontrak,
menolak nilai tidak valid/ambigu. UI menampilkan `—` untuk NULL dan `Waktu
tidak valid` untuk nilai rusak dengan warning diagnostik; API mengembalikan
`null` dan indikator field timestamp bermasalah yang terdokumentasi untuk
nilai rusak, tanpa menyembunyikan status job. Tidak mengganti dengan waktu
sekarang. Backup/report input dengan timestamp tak valid tidak diklaim valid
secara timezone; bedakan warning metadata waktu dari checksum/integrity.
Konversi hanya pada copy data presentasi, bukan row/manifest yang disimpan.
ISO WIB yang dikonversi lagi harus mempertahankan instant dan hasil sama.
Jika aturan IANA historis berbeda dari +07:00, gunakan offset aktual dan
label `Asia/Jakarta`, bukan label WIB palsu. Dataset saat ini berada pada WIB.

Missing zoneinfo: readiness harus melaporkan prasyarat yang hilang dengan
jelas; blok start normal, jangan diam-diam UTC atau fixed offset. Probe di
bootstrap, managed/legacy Python, termasuk environment child yang dibatasi.
Tidak menginstal paket atau mengubah `/etc/localtime`, TZ/PATH global.
Jika target tidak punya IANA data (terutama Windows), usulkan paket data
tzdata yang dipin dan diaudit hash/provenance/license, cache offline serta
perubahan manifest/receipt dengan persetujuan terpisah. Tidak melakukan
download otomatis atau mengubah manifest kandidat dalam audit ini.

## 4. Rancangan perubahan setelah disetujui

1. Tambahkan helper parsing/format di source kandidat baru, dari salinan Tahap
   5. Dapat diakses bootstrap script dan managed/legacy app tanpa import Flask
   atau memicu init DB. Pertahankan entry point `-I -B` dan isolasi runtime.
2. Daftarkan filter Jinja pada `create_app`; format waktu di template saja.
   Tambah metadata created/updated project/episode, upload/update asset,
   riwayat dan waktu mulai/selesai job pada detail; dashboard job terbaru
   menampilkan created dan finished jika tersedia. Tidak membuat kolom
   completion project/episode/asset yang tidak ada. Gunakan `<time datetime>`
   berformat ISO aware untuk semantik aksesibilitas bila waktu tersedia.
   Serializer endpoint job bekerja pada copy row dan menormalisasi tiga
   timestamp ke UTC eksplisit, bukan WIB; status, log tail,
   `Cache-Control: no-store`, polling dan field lain tidak berubah.
   Jika waktu mulai diperbarui live, monitor memakai formatter eksplisit
   Asia/Jakarta terhadap timestamp UTC API, bukan zona browser.
3. Format log app dengan `logging.Formatter.formatTime` berbasis `record.created`
   dan zona eksplisit; akses Werkzeug memakai `WSGIRequestHandler` khusus
   untuk timestamp request (launcher `make_server` dan direct `app.run`).
   Gunakan satu timestamp per event, tanpa prefix ganda pada access log,
   handler duplikat atau perubahan routing, CSRF, request drain dan admission.
   Worker/startup/phase/error baru diberi timestamp saat event/emisi,
   bukan saat log dibaca; pertahankan marker `Worker siap` yang diperiksa
   launcher. Jika menambah timestamp header fase pada log runner, jangan
   mengubah output raw Blender/FFmpeg atau mengganggu redirection/timeout.
   Label log lama/raw tool sebagai zona tidak terverifikasi atau waktu relatif
   bila sesuai; jangan regex konversi teks sembarang, menebak waktu build,
   menulis ulang bukti historis atau mengubah file yang didownload.
4. Environment: pertahankan `time` ISO UTC dalam JSON. WIB dihitung saat
   presentasi, bukan disimpan di report mesin. TXT dan web gunakan WIB; nested summary backup juga
   tampil WIB. Dump JSON raw tetap tersedia sebagai data teknis berlabel UTC,
   bukan tampilan utama waktu. Report lama tanpa field WIB dirender melalui
   helper dari field sumber, tanpa rewriting file. Setup `started`/`finished`
   epoch tetap untuk kompatibilitas; tambahkan field ISO UTC yang berasal
   dari instant sama. WIB hanya untuk presentasi. Ukur elapsed setup
   dengan monotonic jika ditampilkan; tidak dari jam lokal. Readiness dan
   pemilihan report terakhir sesuai konfigurasi tetap dipertahankan.
5. Backup: pertahankan `created_utc`, format `ai-creator-studio-data-1`,
   manifest hash, `VERIFIED`, byte payload dan schema checksum. Summary/CLI
   backup/verify/restore tampilkan waktu backup dalam WIB. Waktu restore baru
   dicatat saat operasi berhasil diverifikasi, berbeda dari `created_utc`,
   di output CLI/launcher atau report transaksi di luar bundle/data (tidak
   menambah entri dalam layout bundle yang strict). Restore gagal tidak
   mencatat sukses; tidak menimpa report lama atau mengubah konfigurasi aktif.
   Backup verification tetap bukan bukti freshness/keaslian.
6. Durasi job: selisih waktu kalender (jika ditampilkan) dari instant UTC,
   label elapsed/observed, tidak sama dengan render_seconds; untuk timeout,
   benchmark dan elapsed proses pakai `time.monotonic()`/`time.perf_counter()`
   existing. Jangan konversi FFprobe timestamps media, cue, FPS, `Time:`
   Blender, resource elapsed, PID start ticks, boot ID, filesystem mtime,
   HTTP header dates, media metadata asli atau snapshot historis.

## 5. Daftar file kemungkinan berubah

Path berikut relatif terhadap root **salinan kandidat Tahap 6 yang belum dibuat**,
dengan referensi source absolut `/var/www/Project/testing/ai-creator-stage3b-phase5.Rp0CCi/source`.
Tidak diterapkan ke root production saat ini.

| File | Perubahan yang direncanakan |
|---|---|
| `stage3b/time_display.py` (baru, nama usulan) | Helper timezone kecil, serialisasi timestamp dan formatter log bersama jika dibutuhkan. |
| `app.py` | Filter Jinja, serialisasi API timestamp, konfigurasi logging dan handler direct server. |
| `templates/dashboard.html`, `templates/project.html`, `templates/episode.html`, `templates/job.html`, `templates/asset.html` | Metadata dan label WIB. |
| `templates/assets.html`, `templates/base.html`, `static/js/monitor.js` | Hanya bila metadata gallery/label global/live timestamp diperlukan. |
| `worker.py` | Timestamp log event, bukan perubahan SQL atau lifecycle. |
| `stage3b/launcher_linux.py`, `templates/environment.html` | Probe IANA, report JSON/TXT/web, backup/restore summary, access log. |
| `stage3b/setup_linux.py` | Probe timezone runtime, timestamp report dan fase; epoch kompatibel. |
| `stage3b/backup.py` | Presentasi CLI waktu backup/restore, bukan format bundle. |
| `stage2/production_runner.py` | Hanya jika perlu header waktu fase log; perubahan sempit di kandidat dengan review integrasi, tidak mengubah pipeline. |
| `stage3b/runtime.py` | Hanya jika probe/precondition timezone dibutuhkan di runtime entry point; recovery SQL, lock dan PID unchanged. |
| `stage3b/test_timezone.py` (baru), `stage3b/test_launcher.py`, `stage3b/test_backup.py`, `stage3b/test_restored_app.py`, `stage3b/test_setup_linux.py` | Check runnable timezone, test integrasi/regression relevan. |
| `README.md`, `stage3b/LAUNCHER.md`, `stage3b/REPORT.md` | Dokumentasi API/report, batas kompatibilitas, evidence dan checkpoint setelah uji. |

Tidak perlu mengubah `schema.sql`, `database.py`, SQL `assets.py`, Stage 1,
snapshot `stage2-1`, dependency pin atau `package-candidates.json` untuk Linux
yang sudah memiliki IANA data. Jangan menerapkan integration patch lama ke
production. Tidak mengubah Stage 1–3A production atau bukti Tahap 1–5.

## 6. Strategi pengujian timezone dan regression

Semua suite menggunakan workspace/fixture baru mode privat, `STUDIO_DATA`,
HOME, cache, port dan runtime eksplisit. Tidak memakai live DB atau port 5000
production; test Stage 2 yang hardcode port memakai network namespace
terpisah seperti Tahap 5. Jangan menjalankan ulang `test_launcher.py` pada
fixture tetap lama (tidak idempotent). Simpan log dan hasil gagal.

### 6.1 Unit dan integrasi boundary

| UTC input | Harapan WIB |
|---|---|
| `2026-12-21T16:59:59+00:00` | `2026-12-21T23:59:59+07:00` |
| `2026-12-21T17:00:00+00:00` | `2026-12-22T00:00:00+07:00` |
| `2026-12-31T17:00:00Z` | `2027-01-01T00:00:00+07:00` |
| `2028-02-29T17:00:00.123456+00:00` | `2028-03-01T00:00:00.123456+07:00` |
| SQLite `2026-12-21 17:00:00` | `2026-12-22T00:00:00+07:00` |
| ISO `2026-12-22T00:00:00+07:00` | Tidak berubah (uji double conversion). |
| ISO `2026-12-21T12:00:00-05:00` | `2026-12-22T00:00:00+07:00` |

- Uji round-trip UTC/WIB dengan instant dan fractional seconds identik;
  epoch setup mewakili instant boundary yang sama. Uji NULL, string kosong,
  tanggal invalid, ISO naive tak dikenal, epoch invalid, missing IANA data.
- Seluruh kelompok test timezone (DB, UI/API, log, report, restore) memakai
  sekurangnya satu fixture sebelum dan sesudah batas 17:00 UTC. Tidak hanya
  unit test helper. Timestamp fixture boleh diinjeksi pada salinan uji baru,
  bukan mengubah jam OS, backup lama atau row immutable production.
- Jalankan dengan TZ child `UTC`, `Asia/Jakarta`, `America/New_York`; browser
  non-WIB untuk UI/polling. Hasil WIB harus sama, termasuk pergantian tanggal.
  Uji bootstrap, legacy dan managed Python; missing data test di subprocess
  tersendiri agar cache ZoneInfo tidak menyamarkan kondisi.
- SQL default/UPDATE dan recovery tetap UTC pada semua TZ; periksa job
  Pending (NULL start/finish), Processing, Completed, Failed, retry, recovery.
  Uji project/episode create/edit, asset upload/rename; pastikan nilai DB tidak
  berubah hanya karena membaca halaman/API. Uji durasi melintasi tengah malam
  WIB: mulai 16:59:59 UTC, selesai 17:00:01 UTC = tepat 2 detik, bukan negatif
  atau 7 jam; monotonic timeout dan performa tidak dipengaruhi TZ.
- API: semua waktu non-null ISO UTC `+00:00`, null tetap null;
  endpoint/routing/error status/no-store/monitor tetap kompatibel. Assert
  waktu HTML/API mewakili instant DB yang sama. Log request, warning Flask,
  worker service dan event job bertimestamp WIB, tanpa perubahan isi tool raw,
  tanpa duplikasi handler saat app factory dipanggil berulang.
- Report: baca report lama dan baru, JSON UTC dan WIB setara, nested backup
  summary/TXT/web benar saat beda tanggal; uji setup sukses/gagal, field
  finished, epoch lama, readiness missing timezone dan label point-in-time.
- Backup/restore: bundle lama tetap verify, restore ke root baru, compare
  seluruh row timestamp/DB schema, checksum asset/video/log/config/session
  key tanpa mencetak secret. `created_utc` tetap asli; waktu restore baru
  berbeda, output WIB lintas tanggal, tidak mengubah manifest atau data lama.
  Negative verify/restore tetap gagal aman, tidak menandai restore sukses.

### 6.2 Regression Stage 1–5 dan gate penerimaan

- Unit/negative timezone runnable, kemudian test Stage 2/3 (HTTP, CSRF,
  asset validation, antrean, retry, historical playback, snapshot immutable).
- `stage1/run_test.py` CPU/CUDA pada managed dan legacy; `stage2/test_stage2.py`
  dan `stage3/test_stage3.py` full pada kedua runtime. Bandingkan hasil render,
  codec/frame/A-V cue, resource/performance dengan baseline; tidak menuntut
  durasi render identik bit-for-bit (variabilitas mesin), cek satuan dan toleransi
  validasi existing. Stage 1 source dan artifacts lama tetap immutable.
- `stage3b/test_runtime.py`, `test_candidates.py`, `test_setup_linux.py`,
  `test_backup.py`, `test_restored_app.py`, `test_launcher.py`; check status,
  lock inheritance/PID safety, start/stop/restart, crash recovery, timeout,
  negative readiness, CPU-only admission, backup offline, shutdown upload
  aktif dan crash launcher saat setup/probe. Tiga skenario terakhir yang
  belum diuji end-to-end pada Tahap 5 harus dibuktikan atau tetap marked
  NOT TESTED; tidak mengklaim lulus hanya karena timezone unit test lulus.
- Full lifecycle suite terhadap source final, bukan hanya smoke sebelum
  patch terakhir. Historical restore delapan job dan retry job baru;
  model restore 32 asset, orphan/staging tetap tersimpan; restore reference
  production copy. Jalankan setup/repair ulang hanya di kandidat baru sesuai
  persetujuan lingkup dan cache terverifikasi; tidak menyentuh runtime lama.
- Final integrity check dengan baseline baru sebelum perubahan kandidat:
  hash source, DB, asset, snapshot, video, session key, backup/cache dan
  Stage 1; identitas proses production dan port, SQLite integrity/FK pada
  salinan konsisten, tidak ada service/lock kandidat tertinggal. Bedakan
  aktivitas normal production oleh pengguna dari mutasi oleh regression.

Penerimaan timezone Linux: semua waktu manusia yang dikelola aplikasi tampil
WIB, API eksplisit, durasi/media/identitas proses tetap benar, historical data
dan bundle tetap kompatibel, zona host tidak mempengaruhi presentasi,
regression lulus dengan evidence. Raw log/metadata pihak ketiga dan timestamp
mesin/protokol tetap asalnya dengan label semantik yang benar, bukan diubah
agar terlihat WIB. Untuk Windows/clean Linux, ulangi gate saat platform
tersedia; tidak naikkan status hanya dari hasil Linux host saat ini.

## 7. Evidence Tahap 5 dan batas pekerjaan berikutnya

Audit membaca marker aktual `regression/launcher-tests.log`, `backup-tests.log`,
`setup-negative.log`, `adapter.log`, `readiness-negative.log`, `model-smoke.log`,
`history-smoke.log`, `managed/status.log`, `legacy/status.log`, `driver.log`,
`final-start.log`, `final-smoke.log`. Marker PASS launcher, final smoke
(`ALL_FINAL_LAUNCHER_CHECKS_PASSED`), restore, backup, runtime adapter,
negative readiness, Stage 1–3 dan regression driver ditemukan.
`setup-check.log` berakhir `NEEDS_SETUP`, bukan bukti instalasi baru sukses.
`final-integrity-verified.log` menyimpan status checkpoint stopped dan PASS;
`source-diff.log` sesuai daftar perubahan Tahap 5. PID production 891709 dan
896410 masih terlihat dengan start time lama; pencarian proses phase5 tidak
menemukan service saat audit. Ini bukan rerun suite atau validasi ulang semua
hash/lock maupun integritas production terhadap baseline lama.

Status tetap: Tahap 5 Linux isolated PASS pada checkpoint, overall portability
PARTIAL PASS, Windows NOT READY, B16/B20 belum terpenuhi, clean Linux dan
bootstrap tanpa Python OS belum terbukti, audit paket belum selesai,
`CANDIDATES_NOT_APPROVED_FOR_INSTALLATION`, B22 NOT PERFORMED. Tidak menghapus
workspace/bundle/log, tidak melanjutkan VM Windows, tidak mengubah sistem.

## 8. Revisi dan persetujuan pengguna

Disetujui: SQLite UTC existing tanpa migration, seluruh presentasi manusia
WIB, API job ISO 8601 UTC `+00:00`, manifest/report mesin UTC, log Flask dan
worker baru WIB ber-offset, log historis/raw output tetap utuh. Konversi WIB
hanya pada lapisan tampilan/log. Implementasi dan pengujian pada kandidat
Tahap 6 terisolasi saja. Ajukan hasil beserta diff dan keterbatasan kepada
pengguna; berhenti sebelum maintenance/aktivasi production dan tunggu
persetujuan terpisah.

Audit ulang API sebelum implementasi: hanya `GET /api/jobs/<int:item_id>`
menghasilkan JSON aplikasi. `static/js/monitor.js` membaca status, progress,
stage dan logs, tidak membaca timestamp; regression Stage 2/3 juga tidak
bergantung pada format timestamp lama. Nama field, tipe string/null, status
HTTP, no-store, log tail dan snapshot dipertahankan. Perubahan format string
timestamp adalah perubahan kontrak yang disengaja; consumer eksternal yang
memakai parser format SQLite lama harus beralih ke parser ISO aware. Tidak
ada bukti consumer eksternal lain; jangan mengklaim kompatibilitas parser lama.

Tambahan regression wajib: `2026-01-01T16:59:59Z` dan `2026-01-01T17:00:00Z`
tetap tanggal 1 Januari dalam API UTC, tetapi tampil 1 Januari 23:59:59 dan
2 Januari 00:00:00 WIB. Input aware WIB `2026-01-02T00:00:00+07:00`
dinormalisasi ke `2026-01-01T17:00:00+00:00` dalam API.