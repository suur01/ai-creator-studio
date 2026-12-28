# AI Creator Studio — Tahap 3: Asset Management

## 1. Status

Implementasi MVP selesai pada sumber, diuji menggunakan database dan storage terisolasi. Suite Tahap 1 (CUDA/CPU), Tahap 2 asli, dan Tahap 3 lulus. Migrasi database produksi normal belum dilakukan; menunggu persetujuan maintenance terpisah sesuai STAGE3_PLAN.md. Tidak ada pekerjaan Tahap 4.

Tidak ada paket baru. Python 3.14, Flask 3.1/Werkzeug 3.1, SQLite, FFmpeg 8 dan prlimit yang sudah tersedia tetap digunakan. Aplikasi normal tetap berjalan dengan proses Tahap 2 lama.

## 2. Implementasi dan jaminan konsistensi

- Upload satu file; lock flock nonblocking sebelum parsing CSRF; maksimal request 251 MiB, multipart field memory 64 KiB dan delapan part. Limit endpoint produksi tetap 65.536 byte. Parser upload memakai pembacaan 16 KiB untuk menghindari collision antara ukuran chunk dan batas buffer decoder Werkzeug; parser route lain tetap sama.
- Kuota 10 GiB termasuk file asli, thumbnail, staging dan orphan; reserve 5 GiB. Pemeriksaan disk sebelum parse, saat copy, dan sebelum publikasi. Spool multipart dibatasi request; transfer ke staging memakai chunk dan SHA-256.
- File/direktori privat. UUID server, destination eksklusif, atomic directory rename di filesystem yang sama, fsync byte dan direktori, kemudian commit SQLite synchronous FULL. Tidak ada row committed sebelum file siap. Tidak ada overwrite aset/artefak produksi. Cleanup memeriksa hasil commit melalui koneksi baru; commit tidak pasti mempertahankan file jika status tidak dapat ditentukan. Crash sebelum commit mungkin menyisakan orphan tetapi tidak menghasilkan row aset. Startup mencatat orphan/missing file saat upload lock bebas, tidak menghapusnya.
- Validasi signature, codec, dimensi, durasi, decode nyata dan encode thumbnail server. FFmpeg/ffprobe dengan demuxer eksplisit, protokol file, thread limit, timeout dan prlimit (1 GiB address space, CPU time, output 4 MiB). WAV PCM dan MP3 audio-only. PNG/JPEG/WEBP statis; preview PNG maksimal 512px.
- Model hanya validasi struktur dalam subprocess Python terbatas. BLEND 4.5 uncompressed block/ENDB; GLB 2.0 header/chunk/buffer; GLTF JSON, embedded base64, referensi bufferView/image, batas nesting dan elemen. Tidak ada eksekusi Blender, akses URL/resource eksternal atau extension model. Bukan validator geometri lengkap atau jaminan aman import.
- Galeri, pencarian, filter scope/kategori, pagination 24, detail, rename, preview dan download attachment. FK scope dan trigger identitas immutable. Tidak ada perubahan snapshot atau pipeline produksi.

## 3. Hasil kriteria penerimaan

Hasil berikut berdasarkan suite integrasi dan pemeriksaan tambahan HTTP/browser/produksi. PASS berlaku untuk skenario yang dijalankan; simulasi limit tidak berarti telah menghabiskan seluruh kapasitas fisik.

| ID | Hasil | Bukti |
|---|---|---|
| A01 | PASS | pip check, sintaks Python/JS, tanpa instalasi |
| A02 | PASS | DDL lama, init ulang, DB baru suite Tahap 2, restore backup pengguna; row/schema lama sama, integrity/FK baik |
| A03 | PASS | Shared/episode, ID palsu, FK scope silang ditolak |
| A04 | PASS | PNG/JPG/JPEG/WEBP, uppercase, hash/content original |
| A05 | PASS | WAV PCM/MP3 fixture aktual, full decode |
| A06 | PASS | BLEND baseline, GLB dan GLTF embedded; validator tidak memanggil Blender |
| A07 | PASS | Scope, kategori, nama, page 1/2, galeri kosong |
| A08 | PASS | PNG hasil server, dimensi header <=512, alt, browser memuat preview |
| A09 | PASS | Metadata, persistensi setelah create_app/proses child, checksum |
| A10 | PASS | Bytes unduhan identik, attachment/nosniff/no-store, ID/file hilang 404 |
| A11 | PASS | Rename escaped, immutability SQL, hash/path tetap |
| A12 | PASS | Traversal, backslash, control, filename panjang ditolak; parameter SQL tetap |
| A13 | PASS | HTML menyamar, mismatch signature, PNG/JPEG/WAV terpotong, MP3 palsu, MIME client berbeda |
| A14 | PASS | Batas per ekstensi diskalakan ke fixture persis dan +1 byte; batas PNG nyata 20 MiB terlampaui; request 251 MiB Content-Length ditolak, multipart berlebih, chunked nyata dan WSGI size limit, endpoint produksi >64 KiB ditolak |
| A15 | PASS dengan cakupan terbatas | Gambar melewati dimensi, APNG, WAV >30 menit/6 channel, JSON nesting/GLB JSON >8 MiB, output limit subprocess, injected timeout. Tidak menguji semua kombinasi decode bomb atau membuktikan seluruh variasi file valid pada batas ekstrem |
| A16 | PASS | External URI, traversal, base64 rusak, duplicate JSON keys, non-finite, extension model, GLB length dan BLEND rusak/compressed ditolak |
| A17 | PASS | CSRF salah/hilang, Host asing ditolak, bind localhost, HTTP multipart aktual |
| A18 | PASS | Path DB keluar DATA, symlink ke session key, collision dan scope path ditolak; permission 0700/0600 |
| A19 | PASS | Nama/bytes sama mendapat ID/path berbeda; original pertama tidak berubah |
| A20 | PASS | Injeksi ENOSPC atomic rename, kuota, DB failure, timeout, collision, crash os._exit sebelum commit, commit ambigu setelah sukses; orphan dipertahankan dan dilaporkan, lock pulih |
| A21 | PASS | Dua request upload paralel, kedua 409, galeri/job API dan writer SQLite dapat berjalan selama validasi |
| A22 | PASS | Storage khusus STUDIO_DATA di /tmp, tidak ada upload dalam static, stage1 atau job produksi |
| A23 | PASS | Suite Tahap 2 asli lengkap EXIT=0, tambahan upload saat render CUDA aktif, snapshot identik dan job Completed |
| A24 | PASS | 186 file baseline Tahap 1 dan 66 file artefak pengguna identik menurut SHA-256 beserta daftar path; sumber di luar tujuh file yang disetujui identik |
| A25 | PASS | Chrome headless nyata, screenshot desktop/mobile, tidak ada horizontal overflow, label form, fokus Tab, preview, download bytes, error unsupported file |

Catatan batas pengujian: ukuran maksimum tiap format diuji secara diskalakan sesuai strategi rencana; tidak mengisi disk 10 GiB atau membuat host ENOSPC nyata. Timeout validator disimulasikan; batas ukuran output subprocess diuji nyata. Tidak ada pengujian exhaustive terhadap semua codec/parser exploit, power-loss perangkat keras, atau audit aksesibilitas penuh. A15 belum membuktikan seluruh skenario resource ekstrem; jangan menganggap fitur sebagai sandbox/antivirus.

## 4. Regresi produksi nyata

Tahap 1 dijalankan dari salinan identik `run_test.py` dan `scene.py` agar output baru tidak masuk baseline. Tahap 2 dijalankan dengan suite asli tanpa perubahan assertion dalam network namespace Linux (`unshare -Urn`, loopback up) sehingga port 5000 tersedia tanpa menghentikan dashboard normal. Render CUDA/CPU nyata tetap memakai perangkat host.

| Pengujian | Render (s) | Frame | MP4 byte | Selisih AV (ms) | Hasil |
|---|---:|---:|---:|---:|---|
| Tahap 1 CUDA | 24,763 | 50 | 259440 | 33,333 | PASS |
| Tahap 1 CPU | 53,259 | 50 | 260509 | 33,333 | PASS |
| Tahap 2 CUDA job 1 | 24,513 | 50 | 258925 | 33,333 | PASS |
| Tahap 2 CPU job 3 | 53,003 | 50 | 260509 | 33,333 | PASS |
| Upload saat render CUDA | 27,978 | 50 | 259437 | 33,333 | PASS |

Toleransi sinkronisasi 41,667 ms. Pengujian Tahap 2 meliputi job gagal disengaja, retry, FIFO, locking, SIGTERM/SIGKILL dan recovery. Output terakhir `ALL CHECKS PASSED`, `EXIT=0`. Suite Tahap 3 terakhir `ALL STAGE3 CHECKS PASSED`, `EXIT=0`, 38 row aset fixture (termasuk simulasi commit ambigu yang benar-benar committed). Integrity check `ok`, foreign key check kosong.

## 5. Bukti dan artefak tes

Semua lokasi terisolasi berikut berada di `/tmp` dan dipertahankan untuk inspeksi. Dapat hilang saat reboot atau cleanup OS.

- Backup awal SQLite, salinan sumber dan manifest: `/tmp/ai-creator-stage3-baseline.ac7LGk/`.
- Uji restore/migrasi backup nyata: `/tmp/ai-creator-stage3-restore.3B4SEb/`.
- Tahap 1 log dan output: `/tmp/ai-creator-stage1-regression.shMwhH/` (`regression.log`, `runs/`).
- Tahap 2 log akhir: `/tmp/ai-creator-stage3-final-stage2.hNqLl8`; data `/tmp/ai-creator-stage2-test-6yc8teri/`.
- Tahap 3 log akhir: `/tmp/ai-creator-stage3-final.f0Pi5j`; data `/tmp/ai-creator-stage3-test-b0kw11a1/`.
- HTTP nyata, browser dan render konkuren: `/tmp/ai-creator-stage3-http.ILyn2n/` (`server.log`, `worker-test.log`, `gallery-desktop.png`, `gallery-mobile.png`, `detail-desktop.png`, `detail-mobile.png`, `error.png`, `download.headers`, `browser-download/image.png`, `projects/`).

## 6. File dan integritas

Root: `/var/www/Project/testing/ai-creator-studio/`.

File baru (6): `assets.py`, `stage3/validation.py`, `templates/assets.html`, `templates/asset.html`, `stage3/test_stage3.py`, `stage3/REPORT.md`.

File lama berubah (7, sesuai persetujuan): `app.py`, `schema.sql`, `templates/base.html`, `templates/project.html`, `templates/episode.html`, `static/css/style.css`, `README.md`.

`stage1/`, seluruh `stage2/`, worker, database.py, monitor.js, template dashboard/job, requirements, .gitignore, PROJECT_PLAN dan STAGE3_PLAN tetap identik. Manifest baseline diverifikasi dengan sha256sum dan perbandingan seluruh daftar path. 66 artefak produksi lama juga diperiksa byte/hash dan daftar path. Tidak ada file baru/terhapus pada baseline atau penyimpanan job normal.

Database normal diperiksa read-only terhadap backup: seluruh row `projects`, `episodes`, `jobs`, `sqlite_master` dan `sqlite_sequence` identik. Satu proyek, satu episode dan satu job Completed. `PRAGMA integrity_check=ok`, `foreign_key_check` kosong. Belum ada tabel assets atau direktori data/assets pada data normal. Session lama tetap digunakan. Dashboard PID 849734 dan worker PID 849735 tetap aktif; HTTP normal 200 pada port 5000. Proses dashboard/browser tes dihentikan, tidak menghentikan proses normal.

## 7. Batas aktivasi normal

Kode baru siap diuji lebih lanjut dari STUDIO_DATA terisolasi. Jangan restart dashboard/worker normal sebelum persetujuan maintenance, karena startup menjalankan schema aditif. Buat backup SQLite terbaru dan manifest, pastikan tidak ada job aktif, hentikan proses dengan tertib, migrasi, periksa integritas/row/hash, dan restart setelah disetujui. Backup awal di /tmp bukan pengganti backup permanen sebelum maintenance.

Status akhir: suite yang dijalankan PASS; bukti penerimaan A15 terbatas seperti dijelaskan, tidak mengklaim pengujian resource ekstrem exhaustive. Migrasi normal PENDING. Tahap 4 tidak dimulai.