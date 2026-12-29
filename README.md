# AI Creator Studio

Studio lokal, satu pengguna. Beranda menampilkan library proyek. Setiap proyek dapat punya banyak episode, dengan Production Studio tersendiri per episode. Creative Brain dan Produksi Tahap 3 tetap punya antrean terpisah. Alur Tahap 3 tersedia di `/legacy`.

## Instalasi Cepat (Linux & Windows)

Prasyarat utama:
- **Python 3.10+** (disarankan Python 3.12–3.14)
- **Blender 4.5 LTS** (pastikan `blender` ada di `PATH` atau set `BLENDER_BIN`)
- **FFmpeg & ffprobe** (pastikan ada di `PATH`)

### 1. Clone & Jalankan Installer

**Linux / macOS:**
```bash
git clone git@github.com:suur01/ai-creator-studio.git
cd ai-creator-studio
./install.sh
# Atau sertakan piper-tts untuk skrip video mandiri (examples/kontainer-v21):
./install.sh --with-tts
```

**Windows (CMD / PowerShell):**
```bat
git clone git@github.com:suur01/ai-creator-studio.git
cd ai-creator-studio
install.bat
REM Atau sertakan piper-tts untuk skrip video mandiri (examples\kontainer-v21):
install.bat --with-tts
```

Installer akan membuat `.venv`, memasang dependensi dari `requirements-creative.txt` beserta **[ArboTTS](https://github.com/ARBO-TEAM/arboTTS)** (TTS bilingual Indonesia–Inggris; kode MIT, model `nina-v3`/`omar-v3` Apache-2.0), menjalankan `pip check`, serta memeriksa lokasi `blender`, `ffmpeg`, dan `ffprobe`. Gunakan `--skip-arbotts` bila ingin melewati instalasi ArboTTS, atau `--check-only` untuk memeriksa environment tanpa mengubah `.venv`.

### 2. Menjalankan Aplikasi Web & Worker

Jalankan dua terminal di direktori `ai-creator-studio`, lalu buka `http://127.0.0.1:5000/`:

**Linux:**
```bash
.venv/bin/python -B app.py
.venv/bin/python -B creative_worker.py
# Untuk antrean lama (/legacy): .venv/bin/python -B worker.py --once
```

**Windows:**
```bat
.venv\Scripts\python.exe -B app.py
.venv\Scripts\python.exe -B creative_worker.py
REM Untuk antrean lama (/legacy): .venv\Scripts\python.exe -B worker.py --once
```

> **Catatan Windows:** `worker.py` dan `creative_worker.py` kini memakai `file_lock.py` (otomatis memilih `fcntl` di Linux dan `msvcrt` di Windows). Fitur Creative Brain Roki (`STUDIO_CREATIVE_SOURCE`) tetap memerlukan workspace produksi eksternal `source/production` bila ingin merender karakter Roki.

### 3. Menjalankan Produksi Mandiri dengan Engine Reusable (`engine/`)

Untuk membuat proyek atau bab baru tanpa mengulang kode audio, overlay, maupun encoding FFmpeg, gunakan modul `engine/`:
- `engine/audio_pipeline.py`: Membaca `script.json` → menyintesis narasi, musik, ambience, ducking, `mix.wav`, `scene.json`, `storyboard.md`.
- `engine/overlay_pipeline.py`: Menerapkan badge & *lower-third* dari `script.json`.
- `engine/blender_utils.py`: Helper Blender bersama (`SceneBuilder`, `setup_scene`, `smooth`).
- `engine/produce.py`: Satu perintah untuk menjalankan seluruh pipeline.

Contoh menjalankan proyek **Icon of the Seas — Bab 1** yang disimpan terpisah di `../proyek-ai-creator-studio/icon-of-the-seas/bab-01/` (otomatis dibuat oleh installer sejajar di luar folder `ai-creator-studio/`):
```bash
# 1) Uji cepat audio + lembar kontak storyboard (24 shot):
.venv/bin/python -m engine.produce --project icon-of-the-seas/bab-01 --preview-sheet

# 2) Render video preview 720p atau master 1080p:
.venv/bin/python -m engine.produce --project icon-of-the-seas/bab-01 --res 720p
.venv/bin/python -m engine.produce --project icon-of-the-seas/bab-01 --res 1080p
```

Untuk narasi Bahasa Indonesia yang lebih natural dan aman untuk penggunaan komersial, atur di `script.json` proyek:
```json
"tts_provider": "arbotts",
"tts_voice": "nina-v3"
```
(`nina-v3` untuk suara wanita, `omar-v3` untuk suara pria — sumber: `https://github.com/ARBO-TEAM/arboTTS`).

Contoh resep video kontainer Versi 2.1 tetap tersimpan di `examples/kontainer-v21/` *(catatan lisensi model Piper `id_ID-news_tts-medium`: dataset `s-sakti/data_indsp_news_tts` berlisensi **CC BY-NC-SA 4.0** / nonkomersial)*.

## Creative Brain — jalur produksi video awal

Creative Brain tersedia lewat web dan CLI. Renderer `cartoon-3d-roki-v1` memakai profil dan gaya `potongan-singkat-kontinu-v1` dari baseline M3 Visual Roki 002 yang diterima; hasil lama tidak ditimpa. Narasi memakai eSpeak NG lokal. Genre disimpan terpisah dari renderer; pilihan renderer mengikuti modul yang terdaftar di Creative Brain. Saat ini hanya modul Roki yang terpasang.

Lihat [panduan menjalankan Creative Brain](/var/www/Project/testing/ai-creator-early-video-m1-2ST3IB/source/production/CREATIVE_BRAIN.md) dan [laporan pengujian](/var/www/Project/testing/ai-creator-early-video-m1-2ST3IB/evidence/CREATIVE_BRAIN_REPORT.md).

## Environment

```bash
cd /var/www/Project/testing/ai-creator-studio
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-creative.txt
.venv/bin/python -m pip check
```

Memerlukan Python 3.14, FFmpeg/ffprobe, GNU time, dan Blender `/home/suur/.local/opt/blender-4.5.18-linux-x64/blender`. Tidak perlu sudo atau paket Python global. Instalasi di atas hanya diperlukan bila environment belum tersedia.

`requirements.txt` tetap untuk runtime Tahap 3/3B. Creative Brain juga memakai Pillow, NumPy, `bwrap`, library eSpeak NG, dan workspace produksi M3 yang dipertahankan. Bila lokasi source berbeda, atur `STUDIO_CREATIVE_SOURCE` ke direktori `source/production` dari workspace tersebut. Tanpa source atau dependensi kreatif, Flask tetap membuka dashboard produksi lama.

## Jalankan web lokal

Pengaturan systemd user pada mesin ini sudah aktif. Mulai atau pulihkan dengan:

```bash
systemctl --user start ai-creator-studio.service
systemctl --user status ai-creator-studio.service ai-creator-studio-creative.service
```

Untuk instalasi baru di path ini, setelah memasang dependensi:

```bash
systemctl --user link /var/www/Project/testing/ai-creator-studio/deploy/ai-creator-studio.service /var/www/Project/testing/ai-creator-studio/deploy/ai-creator-studio-creative.service
systemctl --user enable --now ai-creator-studio.service
```

Layanan tidak bergantung pada terminal; start saat boot tanpa login memerlukan `Linger=yes` untuk pengguna. Log: `journalctl --user -u ai-creator-studio.service -u ai-creator-studio-creative.service`. Jangan jalankan Flask manual bersamaan dengan layanan. Alternatif manual: jalankan `/var/www/Project/testing/ai-creator-studio/.venv/bin/python -B /var/www/Project/testing/ai-creator-studio/app.py` dan `/var/www/Project/testing/ai-creator-studio/.venv/bin/python -B /var/www/Project/testing/ai-creator-studio/creative_worker.py` di dua terminal.

Buka http://127.0.0.1:5000/. Untuk render Tahap 3, jalankan `/var/www/Project/testing/ai-creator-studio/.venv/bin/python -B /var/www/Project/testing/ai-creator-studio/worker.py --once`. Worker lama memegang lock produksi selama hidupnya; hentikan setelah selesai agar render Creative bisa mengambil lock. Worker Creative tetap bisa memproses permintaan AI yang menunggu bila lock render sedang dipakai worker lama. Halaman job Tahap 3 tetap menampilkan frame, log, dan MP4; retry membuat job baru.

### Konfigurasi dan alur Creative Brain

1. Buka **AI Provider**. Untuk 9Router, pilih `9Router`, isi Base URL hingga `/v1` (contoh lokal: `http://127.0.0.1:20128/v1`), isi Model ID persis dari konfigurasi gateway, pilih `Chat Completions`, lalu gunakan `Prompt JSON` bila dukungan schema belum diketahui. Untuk OpenAI langsung, gunakan `https://api.openai.com/v1`, `Responses`, dan `JSON Schema` bila model mendukungnya. `JSON Object` juga tersedia. Ubah mode secara eksplisit bila tidak didukung; aplikasi tidak mengulang permintaan secara diam-diam.
2. Pilih API Key tersimpan (input tulis-saja, file backend mode `0600`) atau variabel lingkungan backend. Untuk systemd, simpan variabel yang sesuai di `~/.config/ai-creator-studio/backend.env` mode `0600`, lalu `systemctl --user restart ai-creator-studio.service`. Nama variabel Text AI: `STUDIO_9ROUTER_API_KEY`, `STUDIO_OPENAI_API_KEY` (alternatif `OPENAI_API_KEY`), atau `STUDIO_COMPATIBLE_API_KEY`. Mode tanpa kunci hanya untuk endpoint loopback yang memang dikonfigurasi tanpa autentikasi. Jangan pakai URL atau gateway yang tidak dipercaya. Kunci tersimpan tidak dienkripsi saat diam; pilih env bila tidak ingin kunci di DB.
3. Simpan lalu klik **Tes koneksi tersimpan**. Tes memakai model dan format yang sama dengan proses kreatif, bukan sekadar daftar model. Muat ulang status. Jika tes gagal, periksa kredensial, Model ID, jenis API dan mode JSON. Gemini, Claude, dan NVIDIA NIM bisa dicoba lewat gateway kompatibel dengan Model ID yang tersedia; adapter native belum tersedia. TTS dan Music/Audio AI belum digunakan oleh renderer.
4. Buka **Beranda / Proyek**, buat proyek dan pilih genre serta renderer yang terpasang. Tambahkan episode, simpan materi, dan unggah gambar atau audio bila perlu. Pilih unggahan di formulir detail lalu simpan. Aset bersama tersedia bagi semua episode di proyek itu.
5. Buka **Production Studio** dari episode. Tulis beat sendiri atau minta AI membuat atau mengembangkan cerita. Buat storyboard, tinjau panel, simpan revisi, lalu setujui versi tersimpan. Render hanya masuk antrean lewat **Render versi disetujui**. Buka **Hasil Video** setelah worker selesai. Tidak ada fixture pengganti jika provider gagal. Storyboard AI memakai catatan dan nama referensi; modul Roki tidak membaca atau memasukkan unggahan ke video.

Proyek, episode, dan aset memakai `data/studio.db`; schema menambahkan tabel detail tanpa menulis ulang data lama. Provider, hubungan episode dengan Production Studio, dan antrean memakai `data/creative.db`. Artefak render berada di `data/creative-renders/<task-id>/`. Cadangkan kedua database dan aset secara privat. Nama direktori artefak tidak dipakai ulang; tugas gagal dapat diantrekan lagi tanpa menimpa log lama. **Produksi Tahap 3** tetap tersedia di `/legacy`. Pengujian: `/var/www/Project/testing/ai-creator-studio/.venv/bin/python -B -m unittest -q test_creative_web` dari direktori aplikasi. Set `STUDIO_TEST_REAL_RENDER=1` untuk menjalankan Blender nyata di direktori tes dengan provider fixture lokal.

Hentikan worker dengan Ctrl+C atau SIGTERM. Worker menghentikan process group aktif dan menyimpan status Failed. Bila worker terkena SIGKILL, runner dapat menyelesaikan pekerjaan sendiri; lock tetap dipegang pipeline tersebut. Worker baru menolak berjalan sampai lock bebas, lalu menandai job Processing lama sebagai Failed. Retry manual diperlukan. Jangan hapus worker.lock ketika proses berjalan.

## Image AI melalui 9Router

1. Di dashboard 9Router, hubungkan provider hulu yang memberi akses ke model gambar dan siapkan kuota atau billing yang dibutuhkan. Untuk instance yang mewajibkan autentikasi, gunakan API Key **gateway 9Router** di Studio, bukan API Key provider hulu. Kunci hulu tetap di 9Router.
2. Di [AI Provider → Image AI](http://127.0.0.1:5000/creative/providers#image), pilih **9Router**, **Images**, dan Base URL `http://127.0.0.1:20128/v1` untuk instance lokal. Pilih API Key tersimpan atau variabel `STUDIO_IMAGE_9ROUTER_API_KEY` di lingkungan dashboard **dan** worker. Simpan, lalu periksa model gambar. Pilih ID persis dari `/v1/models/image`; detail dari `/v1/models/info` saja tidak membuktikan model terhubung. Isi ukuran/kualitas hanya jika parameter terdaftar dan nilainya didukung model.
3. Klik **Tes generasi tersimpan**. Worker Creative Brain mengirim satu permintaan ke `/v1/images/generations`; muat ulang sampai preview tervalidasi muncul atau pesan gagal tampil. Tes dapat menggunakan kuota. Model khusus edit tidak bisa menjalankan tes teks-ke-gambar ini; uji dengan referensi unggahan dari percakapan. Penyimpanan konfigurasi dan katalog bukan bukti hasil.
4. Buka **Percakapan gambar** dari proyek atau episode. Tambahkan instruksi dan pilih konteks visual bila perlu. Untuk model edit yang didukung, unggah dan pilih referensi PNG/JPEG/WebP (maksimal 10 MiB untuk edit), atau gunakan versi induk saat revisi. Tanpa opsi edit, revisi mengirim riwayat instruksi, bukan piksel versi induk. 9Router `0.6.3` memakai kolom `image` pada endpoint generasi untuk adapter yang kompatibel; Studio tidak memakai `/v1/images/edits`.
5. Tinjau preview, revisi, tolak, atau setujui. **Simpan sebagai versi aset** menerbitkan salinan versi yang sudah disetujui ke lingkup proyek/episode semula. Draf dan bukti tes tetap tersimpan di `data/creative-images/<task-id>/`. Upload manual tidak bergantung pada AI. Engine Roki tidak memakai gambar ini secara otomatis.

## Data

Database: `/var/www/Project/testing/ai-creator-studio/data/studio.db`.
Artefak: `data/projects/<project-id>/episodes/<episode-id>/jobs/<job-id>/` (ID enam digit). Setiap job memiliki manifest, log, dan subdirektori production. Direktori tidak pernah dipakai ulang. Hasil valid terakhir tetap tersedia jika produksi baru gagal. Semua log/artifact dipertahankan; penggunaan disk bertambah setiap percobaan.

Variabel `STUDIO_DATA` dapat menunjuk direktori **terpisah** untuk pengujian; gunakan nilai sama untuk dashboard dan worker. Jangan menunjuk ke baseline `stage1/` atau direktori yang tidak dipercaya. Aplikasi hanya untuk localhost, bukan deployment publik. CSRF aktif; tidak ada login multi-user. Secret session berada di `data/session.key`.

## Pengujian

Hentikan dashboard lain di port 5000 dan worker yang sedang merender sebelum tes integrasi (agar benchmark tidak bersaing dengan render lain).

```bash
cd /var/www/Project/testing/ai-creator-studio
.venv/bin/python -B stage2/test_stage2.py
sha256sum --quiet -c stage2/baseline.sha256
```

Tes memerlukan CUDA dan CPU, menjalankan render asli, serta membuat database dan artefak terpisah di `/tmp/ai-creator-stage2-test-*`. Direktori tes dipertahankan untuk inspeksi. Cek `stage2/REPORT.md` untuk hasil historis.

## Galeri aset (Tahap 3)

Setelah migrasi normal disetujui, buka Galeri Aset, pilih proyek, episode opsional, nama tampilan dan satu file. Filter episode menyertakan aset bersama proyek tersebut. Galeri mendukung pencarian nama, filter kategori, 24 aset per halaman, detail, edit nama, preview gambar dan unduh asli. Tidak ada hapus/replace atau integrasi aset ke job produksi.

| Format lokal | Batas per file |
|---|---:|
| PNG, JPG, JPEG, WEBP statis | 20 MiB |
| WAV PCM, MP3 audio-only | 100 MiB |
| BLEND 4.5 uncompressed, GLB 2.0 | 250 MiB |
| GLTF 2.0 embedded data URI | 50 MiB |

Gambar maksimal 8192 per dimensi dan 32 juta pixel, thumbnail PNG maksimal 512×512. Audio maksimal 30 menit, 1–2 channel, 8–96 kHz. GLB/GLTF tidak mendukung resource eksternal atau extension; BLEND tidak dibuka otomatis. Validasi model bersifat struktural, bukan jaminan aman diimpor atau siap render. Validator memakai FFmpeg/ffprobe dan `prlimit` yang sudah tersedia, bukan antivirus/sandbox.

Satu upload aktif per `STUDIO_DATA`, request multipart maksimal 251 MiB; route produksi tetap 64 KiB. Kuota 10 GiB mencakup seluruh storage aset, termasuk preview, staging dan orphan. Cadangan disk minimal 5 GiB pada storage dan temp. Original immutable melalui aplikasi, SHA-256 dicatat. File disimpan privat di `STUDIO_DATA/assets/`, dipublikasikan atomik sebelum commit metadata SQLite.

### Backup, migrasi dan recovery

Jangan restart aplikasi/worker normal untuk migrasi sebelum backup dan persetujuan maintenance. Tunggu job aktif selesai. Buat backup SQLite konsisten menggunakan `sqlite3.Connection.backup()` dan verifikasi restore pada direktori terpisah; jangan menyalin hanya `studio.db` saat WAL aktif. Backup juga session key, sumber, `assets/` dan artefak produksi setelah proses berhenti. Startup menjalankan DDL aditif secara idempotent. Periksa integritas, FK dan bandingkan seluruh row lama dengan backup.

Crash sebelum commit dapat menyisakan file yatim. Startup dashboard, saat upload lock bebas, mencatat path orphan dan ID file hilang pada log. Jangan hapus otomatis atau menghapus `upload.lock`. Inspeksi manual setelah backup; jangan hapus file yang direferensikan DB. Rollback kode ke Tahap 2 tidak perlu menghapus tabel atau file aset. Restore DB hanya setelah menilai perubahan sejak backup dan memperoleh persetujuan.

```bash
cd /var/www/Project/testing/ai-creator-studio
.venv/bin/python -B stage3/test_stage3.py
.venv/bin/python -m pip check
node --check static/js/monitor.js
sha256sum --quiet -c stage2/baseline.sha256
find stage1 -type f -print0 | sort -z | xargs -0 sha256sum | cmp stage2/baseline.sha256 -
```

Tes aset memakai direktori terisolasi. Lihat `stage3/REPORT.md` untuk hasil aktual. Jangan lanjut Tahap 4 tanpa persetujuan baru.