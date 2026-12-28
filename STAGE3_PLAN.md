# AI Creator Studio — Rencana Tahap 3: Asset Management

**Status: rancangan, menunggu persetujuan.** Dokumen ini bukan implementasi atau laporan PASS Tahap 3. Tidak ada perubahan kode, schema DB, aset, dependensi, atau konfigurasi runtime pada tahap perencanaan.

Root proyek: `/var/www/Project/testing/ai-creator-studio/`. Path relatif di bawah mengacu pada root ini, kecuali disebut relatif terhadap `STUDIO_DATA`.

Rencana ini mengikuti lingkup terbaru pengguna: Tahap 3 adalah Asset Management, menggantikan usulan provider AI/naskah Tahap 3 dalam `PROJECT_PLAN.md`. Dokumen lama dipertahankan sebagai riwayat. Tahap 4 akan direncanakan terpisah.

## 1. Hasil pemeriksaan Tahap 1 dan 2

| Komponen | Kondisi aktual | Implikasi Tahap 3 |
|---|---|---|
| Baseline Tahap 1 | 186 file, SHA-256 dan daftar path cocok dengan `stage2/baseline.sha256` | Tidak boleh diubah, termasuk scene, skrip, hasil render, dan bytecode baru |
| Flask | `app.py` memakai `create_app()`, Jinja2, route GET/POST | Tambah Blueprint aset, bukan aplikasi web kedua |
| Keamanan HTTP | Bind 127.0.0.1:5000, `TRUSTED_HOSTS`, session secret persisten, CSRF pada semua POST, HttpOnly, SameSite=Lax | Pertahankan semua proteksi; route aset ikut hook CSRF global |
| Batas request | `MAX_CONTENT_LENGTH=65536`; hook CSRF membaca `request.form` sebelum route | Perlu batas multipart khusus upload sebelum parsing, tanpa menaikkan limit route lama |
| DB | Python 3.14.4, SQLite 3.46.1, WAL, foreign key aktif per koneksi melalui `connect()`, timeout 10 detik | Gunakan DB yang sama dan migrasi aditif, transaksi singkat |
| Relasi | `projects` memiliki banyak `episodes`; `episodes` memiliki banyak `jobs`; belum ada aset | Tabel `assets` baru, project wajib, episode opsional |
| Data normal | Pemeriksaan read-only: 1 proyek, 1 episode, 1 job Completed, integrity_check `ok`, foreign_key_check kosong | Data pengguna sudah ada; tidak boleh reset DB atau memakai data tes di database normal |
| Penyimpanan | `STUDIO_DATA` default `data/`; menolak path dalam `stage1/`; output di `data/projects/.../jobs/` | Root aset terpisah `data/assets/`; tetap mendukung direktori tes terisolasi |
| Produksi | Worker lock, FIFO, snapshot immutable, runner menolak snapshot selain versi `stage2-1` | Tidak menambah field aset ke `jobs.config_json`; tidak memakai worker produksi untuk upload |
| UI | Tema gelap, template base/project/episode, CSS grid, label dan fokus keyboard | Pertahankan gaya, tambah navigasi galeri dan form upload |
| Environment | Flask 3.1.3, Jinja2 3.1.6, Werkzeug 3.1.9; `pip check` sukses | Tidak ada upgrade paket dalam rencana |
| Alat media | FFmpeg/ffprobe 8.0.1, demuxer png_pipe/jpeg_pipe/webp_pipe/wav/mp3 tersedia; `prlimit` tersedia | Kandidat validasi media dan thumbnail tanpa paket baru |
| Blender | 4.5.18 LTS; header file baseline `BLENDER-v405` | Pemeriksaan header BLEND versi 4.5, tanpa membuka file upload melalui Blender |
| Disk | Sekitar 455 GiB tersedia pada filesystem workspace saat pemeriksaan | Batas upload dan kuota tetap diperlukan; ruang aktual bisa berubah |

Referensi hasil Tahap 2: `stage2/REPORT.md` (23 kriteria PASS sebelumnya), `stage2/test_stage2.py`, `README.md`. Tidak menjalankan ulang render pada fase rencana. Server yang sedang berjalan tidak dihentikan atau direstart.

## 2. Lingkup dan keputusan desain

### Termasuk

- Upload satu file per request: gambar PNG/JPG/JPEG/WEBP, audio WAV/MP3, model 3D BLEND/GLB/GLTF.
- Galeri seluruh aset, filter proyek, episode, kategori, pencarian nama dan pagination (24 aset per halaman).
- Aset proyek (bersama untuk episode dalam proyek) atau aset khusus satu episode. Galeri episode menampilkan aset proyek tersebut dan aset episode itu; bukan milik episode lain. Galeri proyek dapat menampilkan semua aset di proyek tersebut.
- Preview thumbnail gambar, detail metadata semua tipe, unduhan file asli dan perubahan nama tampilan. Nama asli dan bytes file tetap.
- Identitas aset permanen, checksum SHA-256, kategori/format aktual, dan lokasi relatif agar dapat dirujuk Tahap 4.

### Tidak termasuk

- AI, TTS, model/rigging/animasi otomatis, browser 3D editor, render thumbnail 3D, ekstraksi scene Blender, konversi model atau penggunaan aset dalam job.
- Upload folder/ZIP, drag-and-drop multi-file, URL remote, deduplikasi otomatis, hapus permanen, replace file, pemindahan antar proyek, dan pengarsipan. Upload ulang selalu aset baru, termasuk nama atau isi sama. Pengelolaan lanjutan direncanakan jika diperlukan.
- Multi-user, autentikasi publik dan storage cloud.

## 3. Arsitektur fitur

```text
Browser (Flask/Jinja2, localhost)
    | multipart POST + CSRF
    v
Blueprint aset (assets.py)
    | cek scope, limit, nama dan isi file
    | validasi media lokal / validasi struktur model
    | siapkan thumbnail untuk gambar
    +-- SQLite (connect(), tabel assets)
    +-- STUDIO_DATA/assets/ (file privat)

Pipeline Tahap 2 tetap terpisah:
Dashboard produksi -> jobs SQLite -> worker -> runner Tahap 1 -> data/projects/
```

Tidak ada worker tambahan untuk MVP. Upload/validasi dilakukan sinkron dalam request dengan batas durasi, satu upload aktif per `STUDIO_DATA`. Jangan menahan transaksi SQLite selama transfer file, validasi, thumbnail, atau hashing. Request galeri/monitoring produksi tetap dapat dilayani selama upload.

Blueprint berbagi session, error handling dan hook keamanan Flask yang sudah ada. Validasi file dan pengelolaan storage berada di modul aset terpisah dari route produksi. Tidak ada perubahan terhadap `worker.py` maupun `stage2/production_runner.py`.

### Route usulan

| Metode | Route | Fungsi |
|---|---|---|
| GET | `/assets` | Galeri, filter `project_id`, `episode_id`, `kind`, `q`, `page` |
| POST | `/assets/upload` | Upload satu file, nama dan scope; redirect detail setelah commit |
| GET | `/assets/<int:asset_id>` | Detail, metadata dan thumbnail jika gambar |
| GET | `/assets/<int:asset_id>/preview` | PNG thumbnail yang dibuat server; tidak melayani file asli |
| GET | `/assets/<int:asset_id>/download` | Unduh file asli sebagai attachment |
| POST | `/assets/<int:asset_id>/rename` | Ubah nama tampilan dengan CSRF |

Filter memakai ID numerik tervalidasi, query parameterized, urutan `id DESC`, bukan SQL dinamis dari user. Undefined ID atau file hilang menghasilkan 404. Episode yang tidak sesuai proyek ditolak 400. Filter tidak dimaksudkan sebagai kontrol akses multi-user: aplikasi tetap satu pengguna lokal.

UI: link Galeri Aset pada header, link aset pada halaman proyek/episode dengan filter otomatis, form `enctype=multipart/form-data`, pesan kesalahan bahasa Indonesia, kartu gambar dengan `alt` dan `loading=lazy`. Audio/model menampilkan ikon kategori, format, ukuran, nama dan tombol unduh, tanpa autoplay atau viewer model. Tidak membutuhkan JavaScript baru. Form pemilihan proyek/episode dapat memakai daftar episode berlabel proyek, diverifikasi ulang di server.

## 4. Rancangan database dan migrasi

Database tetap `STUDIO_DATA/studio.db`, menggunakan `database.connect()` dan `init_db()` yang ada. Tambah satu tabel dan indeks; tidak membuat DB kedua, tidak mengubah definisi tabel produksi atau trigger `jobs_snapshot_immutable`.

### Tabel `assets` (usulan kontrak schema)

| Kolom | Tipe dan constraint | Keterangan |
|---|---|---|
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT | ID stabil untuk rujukan UI/Tahap 4 |
| `project_id` | INTEGER NOT NULL, FK projects(id) | Pemilik proyek wajib |
| `episode_id` | INTEGER NULL, FK komposit | NULL berarti aset bersama proyek |
| `name` | TEXT NOT NULL, CHECK panjang 1–120 | Nama tampilan dapat diubah |
| `original_name` | TEXT NOT NULL, CHECK panjang 1–255 | Nama file asli tervalidasi, immutable |
| `kind` | TEXT NOT NULL, CHECK image/audio/model | Kategori yang ditentukan server |
| `format` | TEXT NOT NULL, CHECK png/jpg/jpeg/webp/wav/mp3/blend/glb/gltf | Ekstensi lowercase yang cocok isi aktual |
| `mime_type` | TEXT NOT NULL | MIME dari allowlist server, bukan header client |
| `size_bytes` | INTEGER NOT NULL, CHECK >0 dan sesuai limit kategori | Bytes aktual file asli |
| `storage_path` | TEXT NOT NULL UNIQUE | Path relatif terhadap DATA, dibuat server |
| `preview_path` | TEXT UNIQUE NULL | Thumbnail PNG untuk image; NULL untuk audio/model |
| `sha256` | TEXT NOT NULL, CHECK 64 karakter hex lowercase | Hash bytes asli |
| `created_at` | TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP | Waktu upload UTC |
| `updated_at` | TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP | Waktu edit nama UTC |

Constraint tambahan:

- CHECK pasangan `kind`/`format`/`mime_type` konsisten, preview wajib hanya untuk gambar; batas ukuran di DB dan aplikasi sama.
- Tambahkan `UNIQUE INDEX episodes_project_id_id ON episodes(project_id,id)` agar SQLite dapat memakai FK `assets(project_id,episode_id) REFERENCES episodes(project_id,id) ON DELETE RESTRICT ON UPDATE RESTRICT`. FK `project_id` tetap terpisah ke `projects(id)`, sehingga scope tanpa episode tetap valid. Identitas episode dan proyek tidak berubah.
- Indeks `assets(project_id,episode_id,id)` dan `assets(kind,id)` untuk filter. Tidak perlu tabel jenis aset, tagging, atau relasi many-to-many sekarang.
- Trigger `assets_identity_immutable` menolak perubahan kolom identitas/scope/path/hash/format/ukuran/waktu upload, kecuali `name` dan `updated_at`. Aset baru bukan versi overwrite.

### Migrasi aman

Setelah persetujuan, tambahkan DDL idempotent `CREATE ... IF NOT EXISTS` di akhir `schema.sql`, dalam transaksi eksplisit untuk blok Tahap 3. `init_db()` lama menjalankan schema saat startup; tidak perlu mengubah `database.py`. Uji schema lama tanpa tabel aset, DB baru, dan init berulang. Hindari DROP, ALTER tabel lama, penghapusan row, dan penggantian secret/lock.

Sebelum integrasi produksi normal: tunggu job aktif selesai, hentikan proses secara tertib dengan persetujuan, buat cadangan konsisten memakai SQLite backup API (jangan menyalin hanya file `.db` saat WAL aktif), backup sumber Tahap 2 dan manifest SHA-256 file lama/artefak. Uji restore pada salinan. Migrasi dan tes pertama memakai database salinan di direktori tes. Jalankan `integrity_check`, `foreign_key_check` serta bandingkan schema dan seluruh row tabel lama sebelum/sesudah migrasi normal (tanpa job aktif).

Rollback utama: kembali ke sumber Tahap 2 tanpa menghapus tabel aset atau file aset; schema aditif tidak dipakai kode lama. Restore DB cadangan hanya jika migrasi rusak, setelah proses berhenti dan data pasca-backup diamankan. Jangan mengembalikan DB pengguna ke versi lama tanpa pemeriksaan potensi kehilangan data dan persetujuan.

## 5. Penyimpanan

```text
data/                                  # STUDIO_DATA default
├── studio.db
├── session.key                        # tetap
├── worker.lock                        # tetap
├── projects/                         # artefak produksi Tahap 2, tetap
│   └── 000001/episodes/000001/jobs/000001/production/
└── assets/                           # root upload baru, bukan static/
    ├── upload.lock                   # lock terpisah dari worker.lock
    ├── .staging/                     # direktori sementara privat
    └── projects/
        └── 000001/
            ├── shared/
            │   └── <uuid-hex>/
            │       ├── original.png
            │       └── preview.png
            └── episodes/
                └── 000001/
                    └── <uuid-hex>/
                        └── original.glb
```

ID proyek/episode mengikuti format enam digit Tahap 2. UUID acak dibuat server, direktori final eksklusif (`exist_ok=False`), nama fisik `original.<format>` dan `preview.png`. Contoh path pada DB: `assets/projects/000001/shared/<uuid-hex>/original.png`. Nama pengguna tidak menjadi bagian path. Root aset privat (direktori 0700, file 0600), tidak masuk `static/`; `data/` telah ada di `.gitignore`.

Simpan byte asli tanpa konversi/normalisasi, thumbnail merupakan turunan. Jangan menyalin aset ke direktori job atau menulis di `stage1/`. Semua operasi menggunakan DATA yang sama seperti aplikasi. Tolak root aset yang berupa symlink, path absolut, komponen `..`, symlink pada komponen penyimpanan, dan path resolusi di luar root atau scope yang diharapkan. Hanya regular file yang boleh disajikan.

## 6. Alur upload dan konsistensi data

1. Pengguna membuka galeri, memilih proyek (wajib), episode (opsional), nama tampilan dan satu file. `accept` HTML memberi petunjuk, bukan keamanan.
2. Pada hook awal yang berjalan **sebelum hook CSRF `request.form`**: identifikasi endpoint upload, ambil `fcntl.flock` nonblocking terpisah (`assets/upload.lock`), set limit request multipart khusus. Jika upload aktif, tolak 409. Lock dilepas melalui teardown pada semua exit, termasuk CSRF gagal dan 413. File lock tidak dihapus ketika aktif.
3. Hook CSRF lama tetap memeriksa hidden token. Tolak tipe request selain multipart, field/file duplikat atau tambahan tak dikenal, field scope/nama invalid, file kosong, extension tidak diizinkan.
4. Pastikan proyek/episode ada dan sesuai; cek kuota dan ruang kosong. Salin stream dalam chunk (misalnya 1 MiB) ke direktori staging eksklusif sambil menghitung ukuran dan SHA-256. Jangan memuat file besar ke RAM. Pertimbangkan spool multipart Werkzeug yang sudah dapat memakai temp filesystem sebelum salinan ini dibuat; batasi request sebelum parsing dan cek ruang temp maupun storage sebelum parse serta sebelum publikasi.
5. Validasi isi file (bagian 7). Buat thumbnail untuk gambar. Semua validasi selesai sebelum transaksi metadata. Aset yang belum lolos tidak tersedia di galeri.
6. Buat direktori final eksklusif, pindahkan file hasil staging ke dalamnya dengan operasi pada filesystem yang sama. Flush/fsync file dan direktori sebelum commit DB. Simpan metadata dalam transaksi singkat, cek ulang relasi dengan FK. Setelah commit sukses, redirect ke detail.
7. Jika gagal, rollback transaksi, bersihkan hanya file/direktori milik upload yang jelas belum committed. Jika commit tidak pasti, jangan hapus file; periksa DB melalui koneksi baru dan simpan untuk inspeksi bila status tidak dapat dipastikan. Tidak menghapus aset valid atau produksi lama.
8. Jika proses crash sebelum commit, file staging/final tanpa row bisa tertinggal. Galeri hanya membaca row committed. Pada startup dashboard, saat lock upload bebas, identifikasi dan laporkan orphan dan file hilang (path/ID tanpa menampilkan raw content); jangan hapus otomatis. Operator dapat meninjau orphan secara manual setelah backup. Lock dilepas OS ketika proses mati. File yang hilang menghasilkan pesan tidak tersedia, bukan row palsu atau regenerate original.

SQLite dan filesystem bukan satu transaksi atomik. Rancangan ini sengaja memakai publikasi file sebelum commit untuk menghindari metadata committed yang menunjuk file belum selesai. Crash dapat menyisakan orphan; recovery tidak mengorbankan data valid. Tidak menambahkan sistem antrean atau status upload kompleks.

## 7. Validasi format, ukuran dan keamanan

### Batas awal yang diusulkan untuk disetujui

| Jenis | Ekstensi | Maksimum file | Pemeriksaan isi |
|---|---|---:|---|
| Gambar | png, jpg, jpeg, webp | 20 MiB | Signature, format aktual, dimensi, decode, thumbnail |
| Audio | wav, mp3 | 100 MiB | Container/codec aktual, stream audio, durasi, full decode |
| Model | blend, glb | 250 MiB | Header/struktur dasar, tanpa eksekusi Blender |
| Model JSON | gltf | 50 MiB | JSON UTF-8 glTF 2.0, resource self-contained |

Batas tambahan: request upload maksimum 251 MiB (file + overhead), satu file, `max_form_memory_size` 64 KiB, `max_form_parts` 8. Route Tahap 2 tetap 65.536 byte. Gambar maksimum masing-masing dimensi 8192 dan 32 juta pixel total, thumbnail maksimum 512×512; audio maksimum 30 menit, 2 channel, sample rate 8–96 kHz. Kuota awal total disk `assets/` 10 GiB (termasuk thumbnail dan orphan); sisakan minimal 5 GiB ruang bebas pada filesystem DATA dan temp setelah memperhitungkan worst-case ukuran request + staging. Pemeriksaan ulang selama penyimpanan, cleanup kegagalan, dan penanganan ENOSPC tetap wajib karena disk juga digunakan proses produksi. Kuota bukan reservasi ruang disk OS.

Gunakan properti request Flask 3.1 (`max_content_length`, `max_form_memory_size`, `max_form_parts`) sebelum parser berjalan. Jangan menaikkan global limit 64 KiB. Batas chunk aktual tetap diterapkan meski Content-Length salah/tidak ada (termasuk uji WSGI chunked). Uji HTTP sungguhan, bukan hanya test client. Flask development server tetap untuk lokal; timeout transfer lambat tidak dijamin oleh aplikasi WSGI, bukan layanan internet.

### Nama dan tipe

- Allowlist extension case-insensitive, final suffix harus cocok format aktual. Tolak kosong, `.`/`..`, path separator `/` dan `\\`, NUL/control character, nama lebih dari 255 byte UTF-8, nama tersembunyi dan filename ambigu dengan trailing dot/space. Tolak suffix executable/HTML terselubung walau memakai nama mirip gambar bila isi tidak cocok.
- Nama tampilan: trim, panjang 1–120 karakter, Unicode boleh, tolak control character. Tidak dipakai sebagai path. Jinja autoescaping tetap aktif, tidak memakai `|safe` untuk data upload. Download memakai `send_file(..., as_attachment=True, download_name=...)` dengan nama asli tervalidasi; MIME dari mapping server.
- MIME kiriman client tidak dipercaya dan tidak menjadi bukti validitas. Signature saja juga bukan bukti file aman. Tolak file yang truncated/rusak sesuai validator yang ditetapkan. Tidak menerima SVG, HTML, JS, EXE, script, ZIP atau format di luar daftar.

### Gambar dan audio (alat sudah tersedia)

- Gunakan ffprobe/FFmpeg dengan demuxer eksplisit sesuai format yang diminta (png_pipe/jpeg_pipe/webp_pipe/wav/mp3) setelah pemeriksaan signature. Verifikasi container/codec sesuai allowlist (`png`, `mjpeg`, `webp`, WAV PCM integer/float, MP3 codec `mp3`). Untuk gambar hanya gambar statis, tolak APNG/WEBP animasi (periksa indikator animation/chunk dan jumlah frame); thumbnail dari decode aktual, bukan mengganti extension. JPEG/JPG mengacu format yang sama. Tolak format tersamar dan header palsu yang gagal decode.
- Audio hanya satu stream audio valid, WAV PCM atau MP3 tanpa video/attachment lain untuk MVP. Durasi finite, positif, sesuai batas, codec/channel/sample rate valid. Full decode `-xerror` ke null untuk mendeteksi data rusak, tanpa mengubah audio asli. Periksa durasi hasil decode agar metadata durasi palsu tidak melewati batas. File audio tidak otomatis dimasukkan timeline produksi.
- Preview gambar berupa PNG yang di-encode ulang server, tanpa metadata input dan tanpa file original disajikan inline. Ukuran hasil maksimal 512×512, tanpa upscale.
- Subprocess memakai argv tetap, `shell=False`, path staging absolut, `-nostdin` untuk FFmpeg, `protocol_whitelist=file`, demuxer eksplisit, tidak memakai playlist/concat/filter dari user atau mengakses URL. Timeout probe 10 detik, thumbnail 20 detik, decode 60 detik. Batasi ukuran output/log, jumlah thread (2), memori proses (usulan 1 GiB `prlimit --as`), CPU time, dan ukuran preview. Jalankan tanpa memegang DB transaction/worker lock, pastikan child berhenti saat timeout. Uji limit pada fixture ekstrem dan alat versi aktual; jika memerlukan perubahan limit/dependensi, mintakan persetujuan.
- Limit dan decoding menekan risiko parser/decompression bomb, bukan sandbox atau antivirus. Gunakan hanya aset yang dipercaya pengguna; jangan mengklaim semua file berbahaya dapat dideteksi.

### Model 3D (dukungan penyimpanan, bukan import)

| Format | Validasi minimum yang wajib | Batas yang disepakati untuk MVP |
|---|---|---|
| BLEND | Header 12 byte `BLENDER`, penanda pointer-size/endianness, versi 3 digit yang sesuai 4.5 (`405`), struktur block header/panjang dan ENDB tidak terpotong, dibaca terbatas tanpa eksekusi | File uncompressed Blender 4.5; compressed dan versi lain ditolak dengan pesan simpan ulang. Tidak mengetahui keamanan script atau linked resource internal |
| GLB | Magic `glTF`, versi 2, panjang header sama ukuran aktual, batas/alignment chunk valid, chunk JSON pertama dan BIN opsional, JSON `asset.version=2.0`, referensi buffer dan image lokal-internal valid | GLB self-contained, tidak ada URI eksternal. JSON chunk maksimal 8 MiB; versi/extension yang belum didukung ditolak |
| GLTF | JSON UTF-8 object, `asset.version=2.0`, struktur buffer/bufferView/image dasar valid, indeks/panjang/offset dalam batas, URI `data:` embedded base64 yang tervalidasi | Self-contained saja, tanpa `.bin` atau tekstur terpisah. Tolak JSON invalid, duplicate keys, NaN/Infinity, nesting >64, referensi eksternal, scheme selain data, absolute/relative path |

GLB/GLTF memakai `json`, `struct`, `base64` dari stdlib. Untuk MVP tidak mendukung glTF extensions yang memerlukan resource/proses tambahan; tolak extension yang belum diperiksa (termasuk `extensionsRequired`/`extensionsUsed` nonempty) dan URI lain di luar field embedded yang dikenal. Validasi ukuran decoded data terhadap metadata buffer, image embedded hanya tipe PNG/JPEG, batas ukuran/nesting/elemen dokumen sebelum parsing berisiko. GLB BIN diperiksa dengan seek dan panjang, bukan membaca 250 MiB sekaligus. GLTF JSON dibatasi 50 MiB, decoding base64 satu resource per waktu dengan batas ukuran total sesuai file; parsing model dalam subprocess terbatas waktu/memori jika diperlukan untuk memenuhi tes resource (stdlib dan prlimit, tanpa Blender). Tidak melakukan validasi geometri penuh, shader, rig, lisensi atau kesesuaian karakter. Penolakan resource eksternal mencegah referensi `file://`, `http(s)://`, traversal, atau fetch network.

Tidak menjalankan `bpy`, Blender CLI, Python script dari aset, atau unpack linked resource pada Tahap 3. BLEND yang terdaftar tetap belum dipastikan aman dibuka; simpan sebagai attachment. Tahap 4 wajib punya kebijakan import/isolasi terpisah, termasuk autoexec mati dan penanganan linked data.

### Keamanan penyajian dan kegagalan

- Preview hanya hasil PNG server dan row gambar yang sah. Download selalu attachment, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`; model gunakan `application/octet-stream` untuk BLEND, MIME model dari allowlist untuk GLB/GLTF. Tidak ada route yang menerima path file mentah dari user.
- `GET`/`HEAD` tidak mengubah data. Semua mutasi ikut CSRF global; Host asing tetap ditolak, session key tidak diganti selama migrasi. Upload lock tidak memakai `worker.lock`.
- Kode kesalahan: 400 field/scope/nama salah, 403 CSRF, 404 ID/file tidak ada, 409 upload aktif/collision, 413 ukuran/request di atas batas, 415 format di luar allowlist atau mismatch, 422 konten rusak/tidak didukung, 507 kapasitas tidak cukup, 503 DB/validator sementara tidak tersedia. Unexpected failure 500 generik; log server tidak mencatat isi file/token/secret. Error handler baru terbatas pada fitur aset agar response lama tidak berubah.
- Lingkup ancaman: browser lokal dan file upload tidak dipercaya; OS user yang memiliki akses langsung ke DATA secara sengaja memodifikasi DB/filesystem berada di luar isolasi aplikasi satu pengguna. Jangan publish dashboard ke jaringan.

## 8. Dependensi

**Usulan: nol dependensi baru.** Flask/Werkzeug untuk multipart dan routing, Jinja2, `sqlite3`, `pathlib`, `uuid`, `hashlib`, `json`, `struct`, `base64`, `fcntl`, `tempfile`, `shutil`, `os`, `subprocess` dari stdlib, FFmpeg/ffprobe dan `prlimit` yang sudah terdeteksi di sistem.

Tidak perlu Pillow, python-magic/libmagic, SDK glTF, bpy dalam `.venv`, framework JS, Redis/Celery atau paket sistem baru. `requirements.txt` tetap. Dukungan decoder aktual dan batas resource harus dibuktikan pada implementasi; bila FFmpeg tidak memenuhi validasi/thumbnail, laporkan kekurangan dan ajukan solusi serta versi paket untuk persetujuan, bukan instal diam-diam.

## 9. Daftar file yang direncanakan setelah persetujuan

| File baru | Fungsi |
|---|---|
| `assets.py` | Blueprint, metadata, scope, upload, preview/download, rename, limit hook dan storage consistency |
| `stage3/validation.py` | Pemeriksaan konten media/model, thumbnail, batas subprocess |
| `templates/assets.html` | Galeri, filter, formulir upload, pagination |
| `templates/asset.html` | Detail, thumbnail, unduh, edit nama |
| `stage3/test_stage3.py` | Suite stdlib + Flask test client, HTTP nyata, fixture valid/invalid dan regresi integrasi aset |
| `stage3/REPORT.md` | Hasil aktual setelah implementasi diuji |

| File lama yang perlu perubahan terbatas | Alasan dan batas |
|---|---|
| `app.py` | Registrasi Blueprint dan hook limit/lock sebelum CSRF parsing; tidak mengubah route produksi, host, secret atau global limit |
| `schema.sql` | Tambahan DDL indeks FK komposit, tabel/indeks/trigger aset; definisi lama tetap |
| `templates/base.html` | Link galeri dalam header, label tahap diperbarui tanpa mengubah layout utama |
| `templates/project.html` | Link aset proyek saja |
| `templates/episode.html` | Link aset episode saja; form produksi dan hasil terakhir tetap |
| `static/css/style.css` | Tambahan class khusus galeri/thumbnail, tidak mengganti selector produksi |
| `README.md` | Petunjuk upload, batas format, backup, tes dan recovery orphan |

File yang tidak boleh diubah: seluruh `stage1/`, `stage2/production_runner.py`, `stage2/test_stage2.py`, `stage2/baseline.sha256`, `stage2/REPORT.md`, `worker.py`, `database.py`, `static/js/monitor.js`, `templates/job.html`, `templates/dashboard.html`, `requirements.txt`, `.gitignore`, `PROJECT_PLAN.md`. Tidak perlu merombak layout atau menambah factory/layanan penyimpanan abstrak. Direktori `data/assets/` baru dibuat saat implementasi dijalankan, bukan saat menyusun rencana.

## 10. Fondasi Tahap 4

Kontrak aset: ID stabil + scope proyek/episode + kategori/format + path relatif + ukuran + SHA-256. File asli immutable secara aplikasi dan tidak dihapus otomatis. Model mendapat status konseptual "tersimpan, belum diuji import", bukan siap render. UI wajib menjelaskan ini.

Tahap 4 dapat merancang resolver aset berdasarkan ID, memastikan scope/hash, lalu memilih versi pipeline baru dengan manifest yang menyebut ID dan hash sumber. Hasil turunan karakter/scene harus memiliki lokasi baru, bukan overwrite aset. Aset proyek dapat dipakai episode dalam proyek yang sama; aset episode tidak otomatis tersedia di episode lain. Integrasi pipeline, validasi Blender, penentuan model/rig dan perubahan snapshot produksi memerlukan rencana/persetujuan terpisah. Tidak menyisipkan field aset ke snapshot Tahap 2 karena runner sekarang menuntut kecocokan konfigurasi persis.

## 11. Strategi pengujian dan kriteria penerimaan

Jalankan hanya setelah implementasi disetujui. Tes menggunakan `.venv/bin/python -B` dengan `STUDIO_DATA` baru di `/tmp/ai-creator-stage3-test-*`, bukan data normal. Fixture kecil valid dibuat di direktori tes dengan FFmpeg/stdlib; BLEND valid boleh dihasilkan Blender dari scene fixture yang dipercaya atau membaca salinan file baseline, tanpa membuka upload saat runtime. Malformed fixture dibuat deterministik. Tidak ada download model dari internet. Tes ukuran ekstrem memakai limit kecil yang dapat dikonfigurasi dalam test app atau stream fixture, ditambah satu uji batas produksi nyata; constraint DB tetap diuji secara langsung.

| ID | Kriteria penerimaan teknis | Bukti yang diperlukan |
|---|---|---|
| A01 | Instalasi tetap kompatibel | Python 3.14.4, pip check, tidak ada upgrade paket |
| A02 | Migrasi aditif DB lama dan baru | Tiga tabel lama dan row sama; init berulang berhasil; integrity_check ok, FK check kosong |
| A03 | Relasi proyek/episode | Upload shared dan episode valid; scope silang/ID palsu ditolak lewat HTTP dan SQL |
| A04 | Upload PNG/JPG/JPEG/WEBP | Keempat extension valid termasuk uppercase, metadata aktual dan hash asli identik |
| A05 | Upload WAV/MP3 | Audio valid keduanya disimpan, codec/durasi/full decode lolos |
| A06 | Upload BLEND/GLB/GLTF | Ketiga fixture sesuai profil MVP tersimpan sebagai attachment; tidak ada Blender subprocess akibat request |
| A07 | Galeri, filter dan pagination | Scope shared/episode benar, kategori/nama/empty state, jumlah halaman serta hasil konsisten |
| A08 | Preview | Gambar thumbnail aktual <=512px, PNG, inline safe, alt; audio/model tidak perlu viewer |
| A09 | Metadata/persistensi | Nama, scope, jenis, format, MIME, ukuran, lokasi, UTC dan SHA-256 benar setelah restart proses |
| A10 | Unduhan | Header attachment/nosniff, bytes identik hash; ID tidak dikenal atau missing file 404 |
| A11 | Rename dan immutable | Edit nama tidak mengubah path/bytes; UPDATE identitas lewat SQL ditolak |
| A12 | Filename/HTML/SQL injection | Nama path traversal, control, panjang berlebih ditolak; HTML tampilan escaped; input SQL tetap parameterized |
| A13 | Format dan isi rusak | Extension palsu, MIME spoofing dengan isi salah, signature palsu, truncated file, codec salah ditolak; MIME client yang salah tidak mengubah klasifikasi isi aktual |
| A14 | Batas ukuran/request | Per tipe tepat batas dan di atas batas, multi-file, multipart field berlebihan, file kosong, chunked request; route lama >64 KiB tetap ditolak |
| A15 | Resource limit | Dimensi/animasi/decode bomb, audio duration/channel ekstrem, model JSON terlalu dalam/besar, timeout alat, log/output berlebih; child berhenti, tidak ada row valid |
| A16 | Model tidak mengeksekusi resource | URI external/path traversal, glTF2 invalid/unknown extension, GLB length mismatch, BLEND compressed/header salah ditolak; tidak ada fetch network/autoexec |
| A17 | CSRF dan localhost | Token hilang/salah upload/rename 403; trusted host dan bind sama; GET tidak mutasi |
| A18 | Isolasi path | DB path keluar scope, symlink ke secret/baseline/MP4, folder collision ditolak untuk penyajian/penulisan |
| A19 | Tanpa overwrite | Dua upload nama/isi sama mendapat ID+direktori berbeda; hash awal tetap |
| A20 | Konsistensi saat gagal | Simulasi disk penuh/kuota, IO/DB failure, validator gagal, crash sebelum commit; tidak ada aset parsial terlihat; orphan dilaporkan, lock pulih |
| A21 | Konkurensi | Request upload kedua ditolak, lock lepas setelah error; galeri dan monitoring job tetap tersedia; upload tidak menahan writer DB selama validasi |
| A22 | Pemisahan penyimpanan | Tidak ada file upload dalam static, stage1, atau data/projects; `STUDIO_DATA` alternatif berfungsi |
| A23 | Regresi produksi | Suite Tahap 2 asli lulus lengkap, termasuk CUDA/CPU, FIFO, locking, snapshot, retry, recovery dan sync; tes tambahan upload saat job aktif, snapshot lama tetap |
| A24 | Integritas baseline dan artefak | Manifest 186 file Tahap 1 identik; hash artefak produksi lama dan kode Tahap 2 yang tidak diizinkan berubah sama |
| A25 | Validasi UI | Screenshot desktop/mobile, navigasi keyboard, label field, pesan error, preview dan download di browser nyata |

Suite yang direncanakan:

```bash
cd /var/www/Project/testing/ai-creator-studio
.venv/bin/python -B stage3/test_stage3.py
.venv/bin/python -B stage2/test_stage2.py
.venv/bin/python -m pip check
node --check static/js/monitor.js
sha256sum --quiet -c stage2/baseline.sha256
find stage1 -type f -print0 | sort -z | xargs -0 sha256sum | cmp stage2/baseline.sha256 -
```

Suite Tahap 2 memerlukan port 5000 bebas dan GPU/CPU nyata. Jangan menghentikan server/worker normal atau job aktif tanpa koordinasi; jadwalkan maintenance window setelah job selesai. Capture log, exit code, screenshot dan hasil DB/FS. Tutup hanya proses tes yang dibuat suite. Ulangi suite lengkap jika ada perbaikan. Tahap 3 baru PASS bila semua kriteria terpenuhi, keterbatasan dilaporkan, dan hash baseline terverifikasi. Penggunaan normal hanya setelah tes salinan sukses dan migrasi normal disetujui.

## 12. Risiko kompatibilitas dan mitigasi

| Risiko | Mitigasi |
|---|---|
| Limit multipart baru melonggarkan keamanan route lama | Endpoint-scoped limit sebelum CSRF, regression 64 KiB route lama |
| DDL/migrasi merusak DB pengguna | DDL aditif idempotent, backup API, uji salinan, foreign keys, perbandingan row lama |
| Upload memperlambat queue SQLite | Transaksi metadata pendek, satu upload aktif, validator resource-limited, WAL tetap |
| Upload media bersaing dengan Blender | Satu upload, limit CPU/memori/timeout, tes concurrent render, jangan memakai GPU untuk preview |
| File rusak atau parser exploit | Allowlist, format aktual, decode terbatas, original attachment, tanpa Blender autoexec; bukan sandbox/antivirus |
| GLTF atau BLEND bergantung resource luar | GLTF/GLB embedded-only, BLEND storage-only; jangan mengakses resource luar, import Tahap 4 terpisah |
| Disk/temp penuh atau crash DB/filesystem | Limit, kuota, ruang cadangan, eksklusivitas path, commit terakhir, pelaporan orphan dan backup |
| Path traversal/symlink ke output lama | Root aset privat, nama server, scope check, larangan symlink dan URL file arbitrary |
| Snapshot Tahap 2 berubah | Tidak menambah field asset pada jobs, worker/runner dan tes lama tidak disentuh |
| Tahap 2 regress karena template/hook | Perubahan UI terbatas, suite penuh lama tanpa memodifikasi assertion, screenshot hasil produksi |
| Perubahan baseline tidak terdeteksi | Manifest Tahap 1 sudah ada; buat manifest sumber/artefak Tahap 2 sebelum implementasi karena tidak ada manifest lengkap Tahap 2 yang ditetapkan sebelumnya |
| Model tersimpan dianggap siap produksi | Label validasi struktural saja; pembatasan format dan kontrak import terpisah dijelaskan di UI |

## 13. Urutan implementasi yang diusulkan (belum dijalankan)

1. Persetujuan scope, limit, profil model/media dan perubahan file Tahap 2 yang terdaftar; dokumentasikan kondisi awal, backup serta manifest.
2. Tambah schema aditif dan tes migrasi pada salinan DB.
3. Buat storage, validasi, hook upload limit/lock, route metadata dan tes kegagalan.
4. Buat galeri, preview, filter, detail, rename dan unduhan; integrasi navigasi.
5. Jalankan suite Tahap 3 dan suite Tahap 2 asli; verifikasi baseline dan hash artefak.
6. Siapkan laporan PASS aktual, screenshot, panduan penggunaan; setelah persetujuan migrasi normal, backup dan aktifkan perubahan pada data normal.

### Keputusan yang membutuhkan persetujuan pengguna

- Batas awal 20/100/250 MiB, GLTF 50 MiB, kuota 10 GiB dan ruang cadangan 5 GiB; upload tunggal sinkron.
- Dukungan model self-contained GLB/GLTF 2.0 tanpa extension tambahan dan BLEND 4.5 uncompressed, validasi dasar saja; WAV PCM, MP3 audio-only, gambar statis.
- Aset shared proyek atau satu episode, edit nama serta unduh; tidak ada hapus/replace/pindah dalam MVP.
- Integrasi terbatas ke tujuh file Tahap 2 yang disebutkan, schema aditif, tanpa dependensi baru; backup dan maintenance window sebelum migrasi normal.

**Titik berhenti sekarang: dokumen rencana saja.** Tunggu persetujuan sebelum membuat file implementasi, mengubah schema/kode, menjalankan migrasi, menginstal dependensi atau memulai Tahap 4.