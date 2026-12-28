# Stage 3B — Setup & Environment Manager

Status: **RENCANA — menunggu persetujuan pengguna.**

Tujuan: instalasi ulang dan pemindahan AI Creator Studio antar-PC Linux dan
Windows tanpa instalasi dependency satu per satu, tanpa kehilangan data, dan
tanpa mengganti pipeline yang sudah lulus Stage 1–3A. Setup harus dapat berjalan
sebelum Flask atau virtual environment tersedia. Stage 4 di luar lingkup.

Dokumen ini hanya berisi rencana dan audit read-only. Tidak ada download,
instalasi, perubahan konfigurasi, migrasi DB, perubahan source code aplikasi,
atau restart layanan selama penyusunan rencana.

## 1. Audit environment aktual

Pemeriksaan host 21 Desember 2026 (waktu host), pada:
`/var/www/Project/testing/ai-creator-studio/`.

| Komponen | Hasil aktual | Status |
|---|---|---|
| OS | Ubuntu 26.04.1 LTS, x86_64 | Teruji |
| Python aplikasi | 3.14.4, `.venv` berbasis `/usr/bin/python3.14` | Teruji |
| pip | 25.1.1; `pip check` tidak menemukan dependency rusak | PASS |
| Blender | 4.5.18 LTS, build `4b433dc91dcc`, `/home/suur/.local/opt/blender-4.5.18-linux-x64/blender` | PASS, versi tepat |
| Python internal Blender | 3.11.15 menurut Stage 1/2 | Berbeda dengan Python aplikasi |
| FFmpeg dan ffprobe | 8.0.1-3ubuntu2, `/usr/bin/ffmpeg`, `/usr/bin/ffprobe` | PASS, libx264 dan AAC tersedia |
| NVIDIA | RTX 3050 6 GiB, driver 595.112.07 | Terdeteksi |
| CUDA | `nvidia-smi` melaporkan 13.2 sebagai kemampuan driver | Render CUDA sudah lulus sebelumnya; bukan bukti toolkit terinstal |
| SQLite | 3.46.1 melalui modul `sqlite3`, WAL | `integrity_check=ok`, FK kosong |
| Data | `STUDIO_DATA`, default `data/`; ukuran saat ini sekitar 54 MiB | 1 proyek, 1 episode, 1 job Completed, 25 aset uji |
| Ruang disk | Workspace 455 GiB bebas; `/tmp` sekitar 5,8 GiB bebas | Cukup saat audit, harus diperiksa ulang |
| Runtime terpasang | Blender sekitar 1,2 GiB, `.venv` sekitar 19 MiB | Bukan estimasi kebutuhan puncak setup |
| Layanan | Flask 896410, worker 891709; Job #1 Completed | Tidak dihentikan |
| Windows | Tidak diuji pada host Windows | NOT TESTED / belum siap |

Sumber bukti: `stage1/REPORT.md`, `stage2/REPORT.md`,
`stage3/REPORT.md`, `stage3/ACTIVATION_REPORT.md`, hasil `--version`, metadata
paket terpasang, `pip check`, `nvidia-smi`, dan query DB read-only.
Tidak mengulang render pada fase rencana. Stage 3A sebelumnya PASS, termasuk
regresi CUDA/CPU dan playback. Status saat ini bukan sertifikasi setup baru.

### 1.1 Python dan dependency

`requirements.txt` mengunci tujuh paket berikut. Minimum diambil dari metadata
`Requires-Python` paket yang benar-benar terpasang, bukan tebakan.

| Paket | Versi | Requires-Python |
|---|---|---|
| blinker | 1.9.0 | >=3.9 |
| click | 8.5.1 | >=3.10 |
| Flask | 3.1.3 | >=3.9 |
| itsdangerous | 2.2.0 | >=3.8 |
| Jinja2 | 3.1.6 | >=3.7 |
| MarkupSafe | 3.0.4 | >=3.9 |
| Werkzeug | 3.1.9 | >=3.9 |

Batas minimum gabungan metadata adalah Python 3.10. Ini bukan jaminan bahwa
aplikasi, SQLite, wheel native, API Python, dan subprocess kompatibel pada
semua versi >=3.10. Dukungan awal yang diusulkan: CPython 3.14.4 x64, versi
yang sudah lulus di Linux. Windows 3.14.4 dan versi lain harus melewati uji
wheel, stdlib, serta regresi sebelum masuk daftar kompatibel. Jangan turunkan
versi Python atau upgrade dependency otomatis. Python internal Blender tetap
milik Blender; tidak digunakan untuk virtual environment aplikasi.

### 1.2 Hambatan portability yang ditemukan

| Lokasi saat ini | Hambatan | Rencana setelah persetujuan |
|---|---|---|
| `stage2/production_runner.py` | `BLENDER` menunjuk path absolut milik pengguna Linux, pemeriksaan `config == snapshot(device)` | Resolusi executable lokal melalui konfigurasi runtime tepercaya, bukan path snapshot lama; pertahankan validasi setting produksi |
| `worker.py`, runner | `fcntl.flock`, `pass_fds`, process group, `killpg`, SIGTERM/SIGKILL | Adapter lifecycle dan lock setara per OS, termasuk seluruh proses turunan |
| Runner dan `stage1/run_test.py` | `/usr/bin/time`, executable tanpa `.exe` | Adapter pengukuran resource dan pemanggilan executable; baseline Stage 1 tetap immutable |
| `assets.py` | `fcntl`, `O_NOFOLLOW`, izin POSIX, fsync direktori, publikasi atomik | Lock, ACL, pemeriksaan symlink/reparse point dan durability sesuai platform |
| `stage3/validation.py` | `prlimit` membatasi CPU, address space 1 GiB, output 4 MiB | Pembatas Windows yang setara, tidak menghilangkan limit |
| `database.py` | Default data di bawah application root | Launcher menetapkan `STUDIO_DATA` absolut yang terpisah; path relatif artifact tetap dipakai |
| Retry di `app.py` | Menyalin snapshot lama dan mengganti device | Kebijakan kompatibilitas snapshot lintas-host, tidak mengedit snapshot job sebelumnya |
| Suite Linux | SIGKILL, namespace jaringan, executable script/shim Linux | Suite Windows tambahan; suite Linux asli tetap dijalankan |

Kesimpulan: Setup Manager saja tidak membuat versi saat ini kompatibel Windows.
Linux lain pun perlu menguji lokasi Blender yang berbeda. Dukungan penuh
memerlukan seam portability yang sempit pada integrasi runtime/lock/subprocess
setelah persetujuan terpisah untuk perubahan tersebut. Selama belum disetujui
dan lulus uji, jangan mengklaim Windows READY atau mengganti backend Linux.
WSL bukan pengganti kriteria Windows native. Stage 1 asli, snapshot dan hasil
produksi lama, perilaku Stage 2 dan proteksi Stage 3A wajib dipertahankan.

## 2. Lingkup dan arsitektur setup

Target awal: Linux x86_64, dimulai dari Ubuntu yang sudah diuji, dan Windows
11 x64 native sebagai kandidat yang perlu pengujian nyata. Distro Linux lain,
Windows versi lain, ARM, macOS tidak dianggap didukung tanpa matriks uji baru.

Setup lokal independen dari Flask:

1. Launcher bootstrap per OS (shell Linux, PowerShell Windows) atau paket setup
   per-user yang sudah diuji. Tidak memerlukan Flask, pip global, atau `.venv`.
2. Pemeriksaan environment dan pilihan lokasi data/cache, lalu tampilkan daftar
   dependency yang ditemukan, yang kurang, rencana tindakan dan ruang disk.
3. Setelah persetujuan tindakan, siapkan interpreter jika belum tersedia,
   virtual environment, dependency, Blender dan media tools.
4. Jalankan pemeriksaan kesiapan dari runtime kandidat terisolasi; aktifkan
   runtime hanya setelah seluruh pemeriksaan wajib lulus.
5. Launcher membuka layanan lokal dashboard/worker. Halaman Setup & Environment
   pada UI menunjukkan hasil diagnosis, versi/path, log tersaring dan status
   maintenance. Download/reset runtime tidak dilakukan oleh request web biasa;
   arahkan ke proses setup lokal dengan konfirmasi pengguna.

Usulan tindakan CLI: `check`, `setup`, `repair`, `cache`, `backup`, `restore`,
`launch`. Nama perintah dan format launcher final dipilih saat implementasi.
Gunakan stdout/log dan pilihan interaktif sederhana dahulu; tidak perlu stack
GUI baru, installer service, auto-update daemon, atau dependency tambahan
untuk komponen yang dapat ditangani stdlib/native OS.

### 2.1 Pemisahan direktori

Contoh lokasi absolut yang dapat dipilih pengguna (bukan direktori yang dibuat
pada fase rencana):

| Area | Linux | Windows |
|---|---|---|
| App/runtime | `$HOME/.local/share/ai-creator-studio/runtime/` | `%LOCALAPPDATA%\AI Creator Studio\runtime\` |
| User data | `$HOME/.local/share/ai-creator-studio/user-data/` | `%LOCALAPPDATA%\AI Creator Studio\user-data\` |
| Cache | `$HOME/.cache/ai-creator-studio/` | `%LOCALAPPDATA%\AI Creator Studio\cache\` |
| Backup | Direktori terpisah pilihan pengguna | Direktori terpisah pilihan pengguna |

Runtime berisi source release versioned, interpreter terkelola bila diperlukan,
venv, Blender, FFmpeg, ffprobe, konfigurasi path host, logs dan penanda runtime
aktif. User data berisi `studio.db`, `projects/`, `assets/`, `session.key`,
file pengguna; `STUDIO_DATA` menunjuk ke root ini. Cache menyimpan paket asli,
wheel dan manifest tepercaya per OS/arsitektur/versi.

Tidak menyalin `.venv` lintas-PC atau lintas-OS. Venv dibuat ulang pada path
akhir karena menyimpan path interpreter/shebang absolut. Kandidat runtime
dibuat pada direktori versi final yang belum aktif, bukan memindahkan venv
yang sudah dibuat. Launcher membaca penanda aktif setelah validasi siap.

Instalasi lama yang memakai `data/` tidak dipindahkan diam-diam. Deteksi,
tampilkan path, buat backup dan restore terisolasi ke lokasi baru jika pengguna
setuju. Pertahankan sumber sampai penerimaan selesai. Runtime, cache, backup
dan data tidak boleh saling bersarang, bertabrakan, atau mengarah lewat link
ke baseline Stage 1. Tolak lokasi yang tidak aman. Jangan menyimpan SQLite
aktif di network share atau folder sinkronisasi yang tidak teruji locking-nya.

## 3. Dependency detection dan compatibility gate

Pemeriksaan default tidak mengubah disk selain laporan jika diminta:

- OS/arsitektur dan user-level permission; path dengan spasi/Unicode; disk
  lokal, filesystem, kapasitas runtime/cache/data/temp, konektivitas bila
  online diminta. Hitung ruang puncak download, ekstraksi, kandidat, runtime
  lama, wheel, backup dan reserve. Pertahankan kuota aset 10 GiB dan reserve
  5 GiB, termasuk ruang pada filesystem temp yang dipakai upload.
- Python: kandidat pilihan pengguna, runtime managed, executable OS tepercaya;
  periksa versi, arsitektur, `venv`, `ensurepip`, `sqlite3`, SSL, zlib, dukungan
  pip dan wheel yang cocok. `pip check` setelah setup, import dan smoke test.
  Jangan menjalankan executable yang hanya kebetulan ditemukan di CWD.
- Blender: path terkonfigurasi, paket managed, instalasi OS yang tervalidasi;
  versi tepat 4.5.18 LTS, arsitektur, build, library yang diperlukan, headless
  dengan `--factory-startup --disable-autoexec`, Python internal, Cycles CPU.
- FFmpeg/ffprobe: pasangan satu build, versi, encoder libx264/AAC, decoder,
  demuxer/codec PNG/JPEG/WEBP/WAV/MP3, filter thumbnail dan probe JSON; uji
  media kecil dan full decode. Linux `/usr/bin/time` dan `prlimit` juga perlu
  dideteksi, bukan hanya empat executable utama.
- GPU: `nvidia-smi` bila ada, nama/VRAM/driver, probe Cycles CUDA headless dan
  render kecil. `nvidia-smi` bukan syarat CPU, tidak membuktikan render CUDA
  berhasil, dan tidak mewajibkan pemasangan CUDA Toolkit. Driver GPU tidak
  diunduh/dipasang otomatis; tampilkan petunjuk resmi bila dibutuhkan.
- DB: bila sudah ada, buka read-only, cek schema yang dikenal, versi SQLite,
  `integrity_check`, FK, kebutuhan migrasi, status job dan lock. Uji kemampuan
  WAL/write/lock pada DB sementara terpisah, bukan `init_db` pada data asli.
  DB tidak ditemukan harus ditampilkan sebagai instalasi baru atau path salah,
  tidak membuat DB kosong di lokasi yang dikira data lama.
- Storage: path relatif aman dan dapat di-resolve, direktori project/asset,
  file original, checksum/metadata, ACL, ruang, session key tersedia; secret
  tidak dibaca ke laporan. Port localhost dan status instance lain.

Prioritas: gunakan dependency sudah ada bila versi dan probe kompatibel;
kemudian cache terverifikasi; terakhir download yang disetujui. Versi tidak
sesuai bukan alasan menimpa instalasi sistem. CPU tetap dapat READY bila CUDA
tidak tersedia; pemilihan CPU eksplisit, jangan diam-diam mengganti device
pada snapshot lama.

## 4. Automatic download dan setup aman

### 4.1 Sumber dan manifest paket

| Komponen | Kebijakan Linux | Kebijakan Windows |
|---|---|---|
| Blender | Arsip resmi Linux x64 `.tar.xz` 4.5.18 | Arsip portable resmi Windows x64 4.5.18 (konfirmasi ketersediaan/nama/hash sebelum implementasi) |
| FFmpeg/ffprobe | Build Linux x64 teruji dari distribusi tepercaya atau penyedia build yang dirujuk proyek FFmpeg | Build ZIP Windows x64 teruji, FFmpeg dan ffprobe dari paket sama |
| Python | Interpreter sistem kompatibel atau distribusi CPython user-space yang tervalidasi, tanpa apt/sudo otomatis | CPython resmi dari python.org per-user, tanpa administrator, perubahan PATH, atau registrasi global otomatis; metode bootstrap harus lulus uji |
| Python packages | Wheelhouse spesifik Python/ABI/platform | Wheelhouse spesifik Python/ABI/platform Windows |

Blender Linux sudah memiliki bukti sumber dan checksum dari Stage 1:

- https://download.blender.org/release/Blender4.5/blender-4.5.18-linux-x64.tar.xz
- https://download.blender.org/release/Blender4.5/blender-4.5.18.sha256
- SHA-256 arsip Linux: `1109ac2261edee8d1074283ddefc6f150a7590e1d6c73ac00144ce64cc81ffad`.

Tidak mengganti Blender ke versi terbaru secara otomatis. Untuk FFmpeg target
referensi 8.0.1; build Ubuntu saat ini tidak otomatis portable ke distro lain.
Halaman referensi https://ffmpeg.org/download.html mencantumkan penyedia build;
binary platform tertentu harus diaudit sumber, lisensi distribusi, build,
codec dan checksum sebelum disetujui. Python: https://www.python.org/downloads/.
Wheel: https://pypi.org/ dengan versi sesuai requirements asli.

URL tepat, ukuran, SHA-256 dan identitas paket Windows, paket Python bootstrap
Linux/Windows serta FFmpeg portable **belum ditetapkan atau diverifikasi**.
Tidak menggunakan hash rekaan atau URL `latest`. Sebelum implementasi download,
siapkan manifest rilis yang direview berisi ID paket, versi, OS, arsitektur,
ABI bila relevan, URL HTTPS dan host redirect yang diizinkan, ukuran, hash,
tipe arsip, executable yang diharapkan, sumber hash/signature, lisensi dan
status pengujian. Sumber hash harus tepercaya; hash dari cache atau respons
download yang sama tanpa jangkar kepercayaan tidak cukup. Manifest disertakan
pada release aplikasi yang tepercaya (perubahan manifest harus direview atau
diverifikasi dengan signature dan trust key bawaan). Verifikasi signature
publisher apabila tersedia. Paket tanpa bukti provenance ditolak.

Jika tidak ada Python, bootstrap native tetap dapat memeriksa/mengunduh/cache
paket yang diizinkan dan memverifikasi hash, atau memberi instruksi manual
yang tepat jika tidak ada distribusi user-space yang kompatibel. Python
embeddable Windows bukan pengganti otomatis venv/pip. Tidak meng-compile
CPython dari source secara otomatis. Installer resmi per-user hanya boleh
dijalankan setelah konfirmasi; jangan memanggil elevasi, `sudo`, RunAs,
menulis registry global, atau mengubah PATH/Python sistem. System libraries
atau driver yang wajib tetapi tidak tersedia ditandai BLOCKED dengan instruksi
resmi; jangan menjanjikan seluruh PC dapat dipasang tanpa prasyarat OS.

### 4.2 Alur transaksi runtime

1. Tampilkan daftar tindakan, ukuran dan estimasi ruang, lokasi instalasi,
   versi, sumber, penggunaan cache; minta konfirmasi untuk setup/repair.
2. Ambil lock setup per instalasi (dan koordinasi akses data). Unduh dari
   URL manifest ke file `.part`, timeout, batas byte, validasi TLS/redirect,
   progress byte/total jika diketahui. Retry terbatas untuk error sementara.
3. Verifikasi ukuran dan SHA-256 streaming sebelum ekstraksi atau eksekusi.
   Cache hanya dipublikasikan sebagai valid setelah verifikasi. Jangan
   mengeksekusi partial atau mengikuti URL dari input web.
4. Ekstrak ke area kandidat kosong, gunakan allowlist layout/tipe file,
   batasi jumlah file, ukuran per file dan total setelah ekspansi; tolak
   traversal, path absolut/drive/UNC, device files, link keluar, reparse point,
   hardlink berbahaya dan collision case-insensitive/reserved Windows.
   Bila arsip resmi perlu symlink, hanya link internal tervalidasi yang
   diizinkan. Jangan menjalankan script dari arsip sebelum verifikasi.
5. Buat venv memakai interpreter kandidat pada path akhir. Instal semua
   dependency dari lock per platform yang mencakup dependency transitif dan
   hash wheel (`pip --require-hashes --no-index --find-links ...` untuk
   instalasi dari wheelhouse terverifikasi; wheels-only). `requirements.txt`
   tetap baseline versi, bukan lock hash lintas-platform. Resolve dependency
   spesifik OS pada fase penyusunan manifest, bukan upgrade saat setup.
6. Gunakan executable absolut, `shell=False`, environment lokal proses yang
   dibatasi. Bila helper Stage 1 membutuhkan executable dari PATH, prepend
   direktori tool terverifikasi hanya pada child environment. Jangan gunakan
   environment pengguna untuk menyuntik interpreter/module yang tidak dipercaya.
7. Jalankan compatibility gate dan smoke test dengan STUDIO_DATA terisolasi.
   Kandidat gagal tetap nonaktif; simpan laporan, log, file installer valid.
8. Aktivasi pada maintenance window: hentikan penerimaan job/upload baru,
   tunggu antrean dan upload kosong, backup data, shutdown graceful dan pastikan
   seluruh proses turunan berhenti. Commit penunjuk runtime aktif secara atomik
   pada filesystem yang sama, sesuaikan launcher, startup dan smoke test.
   Jika startup gagal, jangan mengaktifkan runtime gagal atau menghapus data;
   pulihkan penunjuk runtime sebelumnya bila kompatibilitas DB terjamin, atau
   berhenti dan laporkan. Tidak melakukan rollback DB otomatis. Instalasi
   pertama tanpa runtime lama tetap NOT READY bila gagal.

Setup ulang versi sama bersifat idempotent: gunakan paket dan runtime yang
masih tervalidasi; tidak menimpa database, aset atau backup, tidak membersihkan
direktori otomatis di luar kandidat yang jelas dimiliki transaksi setup.
Runtime sebelumnya dipertahankan. File yang terkunci di Windows tidak dipaksa
hapus/replace; laporkan proses pemegang lock dan tunggu konfirmasi.

## 5. Portability runtime tanpa mengubah hasil produksi

Apabila perubahan integrasi disetujui, pertahankan jalur Linux teruji dan
buat adapter Windows minimum yang memenuhi semantik sama, bukan fork pipeline:

- Konfigurasi runtime host terpisah dari data portable. Path executable,
  versi runtime dan capability dipilih dari hasil setup yang tepercaya;
  path absolut dari DB lama tidak pernah langsung menjadi program eksekusi.
- Job baru mencatat snapshot aktual saat enqueue dan identitas pipeline/runtime.
  Validasi penuh setting render/audio/export tetap dilakukan. Untuk snapshot
  `stage2-1` lawas, preservasi JSON dan manifest historis byte-for-byte;
  pemetaan path executable lokal hanya saat menjalankan job yang kompatibel.
  Jika perlu versi kontrak baru, tetapkan secara eksplisit dengan uji backward
  compatibility. Pending/Processing diselesaikan atau ditangani melalui
  maintenance sebelum backup. Retry lintas-host membuat job baru, mencatat
  asal retry dan runtime/device baru setelah persetujuan; job asli tidak
  berubah. Snapshot tidak kompatibel ditolak dengan petunjuk.
- Lock Windows harus bekerja lintas proses dan mencegah worker/upload ganda.
  Gunakan mekanisme native OS yang mendukung lifetime/ownership dan crash
  recovery; jangan mengganti lock dengan file PID sederhana. Windows Job
  Objects kandidat untuk kontrol process tree, kill-on-close, CPU/memory;
  audit race saat spawn/assign, jamin child tidak lolos. Pastikan kerja lama
  belum berjalan sebelum recovery worker baru. Batas output decoder 4 MiB
  perlu kontrol tambahan bila Job Objects tidak menegakkannya langsung.
- Windows ACL per-user, path containment termasuk reparse point/junction,
  atomic publish, flush file dan metadata, penanganan error disk/DB harus
  memenuhi tujuan keamanan Stage 3. Tidak menonaktifkan `prlimit` tanpa
  kontrol pengganti; fail closed jika resource guard tidak tersedia.
- Stage 1 asli tidak disentuh; gunakan fixture/scene/helper yang sudah ada,
  wrapper test per OS dan adapter resource measurement untuk test baru.
  Linux regresi Stage 1–3 wajib tetap lulus. Jangan menambah fitur AI/Stage 4.

## 6. Data portability: backup dan restore

Format awal yang diusulkan: direktori bundle portable (boleh dikemas dalam
arsip yang tervalidasi kemudian), bukan menyalin folder aplikasi dan `.venv`.

Isi bundle:

- Snapshot `studio.db` melalui SQLite Backup API agar konsisten dengan WAL;
  bukan copy DB aktif dan tidak perlu membawa file `-wal`/`-shm` terpisah.
- Seluruh `projects/` (termasuk render/frame/audio/log/manifest/snapshot),
  `assets/` (original, preview, metadata yang tersimpan di DB), file pengguna
  dan `session.key` bila pengguna memilih mempertahankan session. Jika key
  tidak dibawa, buat key baru hanya pada tujuan dengan persetujuan.
- Manifest versi format backup, schema/snapshot contract, source release,
  ukuran, SHA-256 setiap file dan path relatif kanonik, jumlah row dan
  informasi verifikasi. Tidak menyertakan lock aktif atau konfigurasi path
  executable host sebagai konfigurasi runtime tujuan. Orphan/staging tidak
  dihapus: laporkan dan pertahankan salinan untuk pemeriksaan terpisah.
- Cache installer dapat diekspor sebagai bundle terpisah, bisa memuat paket
  Linux dan Windows sekaligus tanpa mencampur wheel/binary.

Prosedur backup:

1. Pilih lokasi baru, cek kapasitas/izin. Hentikan penerimaan perubahan (job,
   upload, rename, edit) dan tunggu semua writer/child selesai; SQLite Backup
   API tidak sendiri menjamin sinkronisasi DB dengan file media.
2. Salin snapshot dan file ke staging bundle; hitung hash, cocokkan metadata
   asset, row/schema, daftar artefak. Jalankan integrity/FK check.
3. Publikasikan bundle lengkap dengan marker verified, uji restore pada root
   terisolasi. Pertahankan bundle lama; jangan menimpa backup dengan nama sama.
4. Buka layanan asli kembali setelah backup selesai.

Prosedur restore antar-PC:

1. Jalankan setup runtime tujuan dengan snapshot contract yang kompatibel.
   Verifikasi manifest, ukuran, hash, lokasi dan potensi collision terlebih
   dahulu; treat backup sebagai input tidak tepercaya. SHA-256 mendeteksi
   korupsi, tidak mengotentikasi bundle buatan pihak lain.
2. Pilih root tujuan baru/kosong. Jangan merge ID atau overwrite DB lama.
   Jika data tujuan sudah berisi data, buat backup terpisah dan minta keputusan
   pengguna; merge dataset bukan lingkup awal.
3. Restore ke root terisolasi, integrity/FK, perbandingan row dan schema,
   original/checksum, artifact path relativitas dan playback. Verifikasi
   schema compatibility sebelum `init_db`; bila butuh migrasi, lakukan pada
   salinan dengan backup dan persetujuan. Jangan downgrade schema diam-diam.
4. Aktifkan `STUDIO_DATA` tujuan setelah semua gate lulus dan pengguna setuju.
   Jika gagal, pertahankan data lama, laporan dan staging untuk diagnosis.

Backup memuat data pribadi dan dapat memuat secret. Gunakan izin per-user
dan media simpan terpercaya (misalnya volume terenkripsi). Tidak mengunggah
backup ke layanan eksternal. Jangan log isi session key atau konfigurasi
sensitif. Enkripsi bundle dengan format baru dan sinkronisasi cloud bukan
lingkup awal; jangan menyatakan ZIP biasa terenkripsi.

## 7. Offline recovery, progress, log dan status

Cache content-addressed berdasarkan identitas paket dan SHA-256, tidak
bergantung nama file saja. Simpan arsip asli, manifest rilis tepercaya dan
wheelhouse lengkap termasuk bootstrap Python untuk target OS. Offline mode
tidak membuat request jaringan, tidak menjalankan pip dari index, dan tidak
mengambil versi terbaru. Periksa semua kebutuhan cache sebelum setup; jika
kurang, tampilkan paket/versi/OS/arsitektur/hash yang harus dibawa dari PC
online. Import cache hanya setelah hash dan manifest tepercaya diverifikasi.

Jika download dibatalkan, putus koneksi, mismatch hash, disk penuh, setup
crash atau antivirus mengunci file: runtime lama tetap aktif, kandidat tidak
dipromosikan, log dan cache valid tetap tersedia. `.part` tidak dianggap cache
valid. Resume download opsional nanti; untuk versi awal boleh mulai ulang
file partial setelah persetujuan, bukan menghapus cache lain. Tidak pernah
memakai file rusak hanya agar setup terlihat berhasil.

Progress berbasis fase nyata: detection, planning, download, verification,
extract, venv, dependency install, probe, validation, activation. Download
menampilkan byte aktual/total bila diketahui; operasi lain menampilkan fase,
elapsed dan status, bukan persentase palsu. Tombol cancel/interrupt aman
sebelum commit; saat activation selesaikan atau pulihkan penunjuk runtime
secara aman. Lock setup dan state persisten mencegah dua setup bersaing.

Laporan `environment.json` dan ringkasan human-readable `.txt`/UI berisi:

- Waktu, versi app/manifest, OS/arch, Python dan dependency, path dan sumber
  executable (system/managed/cache), versi/hash paket, hasil import/probe.
- CPU/GPU, driver, hasil render CPU/CUDA, codec, SQLite/schema, storage,
  disk bebas, lock/port, jumlah data dan hasil integrity/FK.
- Daftar `PASS`, `WARN`, `FAIL`, `NOT TESTED`, alasan dan langkah perbaikan.
- Status agregat `READY_CPU`, `READY_CUDA` (CPU gate + CUDA render lulus),
  `NOT_READY` (syarat wajib gagal), `NEEDS_SETUP`, `MAINTENANCE_REQUIRED`.
  Hasil deteksi versi saja tidak boleh menghasilkan READY. Runtime/OS belum
  diuji ditandai NOT TESTED. Jangan otomatis mengubah data untuk menghilangkan
  warning atau menurunkan syarat keamanan.
- Log per transaksi setup: timestamp, fase, exit code/error terstruktur,
  tindakan recovery, path laporan. Sensor secret, token, credential proxy/URL,
  data pengguna dan command line rahasia. Batasi ukuran log diagnostic dan
  jangan menghapus log produksi. Jika report tidak dapat ditulis, tampilkan
  diagnosis terminal dan kode keluar nonzero; tidak mengklaim setup sukses.

## 8. Kriteria penerimaan sebelum aktivasi Stage 3B

Gunakan PC/VM clean Linux dan Windows native; Windows VM cukup untuk CPU,
CUDA diuji pada host NVIDIA nyata bila mengklaim dukungan CUDA Windows. Seluruh
pengujian memakai data terisolasi sebelum produksi. Pengujian destructive
failure injection hanya pada fixture, tidak pada data/backup pengguna.

| ID | Pemeriksaan | Kriteria lulus |
|---|---|---|
| B01 | Audit host lama | Mendeteksi komponen aktual dan memakai versi teruji tanpa reinstall tak perlu |
| B02 | Fresh Linux tanpa dependency app | Bootstrap non-root, Python/venv/tool tersedia sesuai manifest atau BLOCKED jelas jika OS tidak memenuhi syarat |
| B03 | Fresh Windows tanpa dependency app | Setup per-user native tanpa admin, venv/tool teruji, dashboard/worker berjalan |
| B04 | Versi dan ABI | Reject Python/wheel/Blender/FFmpeg salah; tidak upgrade/downgrade otomatis |
| B05 | Sumber dan SHA-256 | Hash salah, manifest tidak tepercaya, redirect di luar allowlist, paket salah OS ditolak sebelum eksekusi |
| B06 | Arsip berbahaya | Traversal, absolute path, link/reparse point, case collision, zip bomb ditolak tanpa menulis di luar kandidat |
| B07 | Offline lengkap | Setup sukses tanpa jaringan dengan cache sesuai OS, termasuk bootstrap saat Python tidak ada |
| B08 | Offline kurang/rusak | Daftar paket yang diperlukan; tidak download, tidak mengaktifkan runtime parsial |
| B09 | Interupsi setup | Gagal jaringan, disk penuh, file lock, cancellation, crash/restart; runtime lama/data aman |
| B10 | Reinstall/idempotensi | Cache dipakai ulang; dependency kompatibel tidak diganti; data/backup lama utuh |
| B11 | Privilege dan environment | Tidak ada elevasi, perubahan Python/PATH global, service global, atau secret di laporan |
| B12 | CPU/CUDA | CPU completed dan full decode; CUDA bila tersedia dan diklaim READY, fallback eksplisit |
| B13 | Lock dan lifecycle | Worker/upload/setup ganda ditolak; shutdown/crash tidak meninggalkan render atau recovery yang tumpang tindih |
| B14 | Keamanan decoder/storage | Batas resource, disk, timeout, no overwrite, path containment dan atomic publish pada kedua OS |
| B15 | Backup konsisten | Backup API + file manifest valid; sinkronisasi DB/file saat maintenance; tidak menyalin WAL aktif mentah |
| B16 | Restore lintas-PC | Linux→Windows dan Windows→Linux dengan path/username berbeda, ID/row/snapshot/checksum artefak dan aset lama identik |
| B17 | Restore gagal/target tidak kosong | Tidak overwrite/merge diam-diam, tidak rollback database otomatis; sumber aman |
| B18 | Job lama/retry | Job Completed dapat diputar/download; snapshot lawas utuh; retry kompatibel membuat job baru, bukan mengubah job lama |
| B19 | Regresi Linux | Stage 1 CUDA/CPU dan Stage 2–3 asli PASS, 186 file baseline dan 66 artefak produksi lama identik |
| B20 | Regresi Windows | Semantik produksi, asset upload/rename/preview/download, CSRF, filter/pagination, timeout, CPU dan playback setara; bukan hanya HTTP 200 |
| B21 | UX/report | Progress nyata, log dan langkah recovery jelas; READY ditentukan gate aktual, bukan hanya executable ditemukan |
| B22 | Aktivasi normal | Backup pra-perubahan dan restore teruji, maintenance graceful, smoke test aplikasi normal, integrity/FK, bukti dan laporan final |

Target lintas-OS hanya dinyatakan selesai jika B03/B07/B13/B14/B16/B20 juga
lulus. Kekurangan dukungan Windows, atau kontrol security yang belum setara,
harus dicatat sebagai penerimaan tertahan, bukan PASS berdasarkan Linux saja.

## 9. Urutan pelaksanaan usulan setelah persetujuan

1. Finalisasi daftar OS/Python/build paket, sumber, hash, lisensi dan matriks
   dukungan; siapkan lingkungan uji native Windows dan Linux bersih.
2. Buat bootstrap dan environment check, versi manifest, cache, offline setup
   dan staging runtime. Uji pada root terisolasi.
3. Tinjau dan minta persetujuan perubahan portability yang diperlukan pada
   integrasi Stage 2/3, tanpa mengubah baseline Stage 1 atau hasil Stage 3A.
   Tambahkan adapter sempit setelah disetujui, bukan refactoring pipeline.
4. Backup/restore bundle, lintas-PC dan kompatibilitas snapshot; uji fail-safe.
5. Launcher dan halaman status environment, regression suite, pengujian
   clean-machine dan offline, laporan readiness masing-masing OS.
6. Ajukan hasil penerimaan terisolasi sebelum maintenance produksi. Setelah
   izin aktivasi, backup terbaru, restore, maintenance graceful dan verifikasi
   normal. Bila gagal, berhenti dan laporkan opsi pemulihan; tidak menghapus
   data atau backup, tidak otomatis rollback DB.

Perkiraan perubahan file setelah disetujui: direktori baru `stage3b/` untuk
setup/check/backup/manifest dan test, launcher Linux/Windows, lock wheel per
platform, dokumentasi penggunaan; adapter runtime/OS dan UI status minimum
bila diperlukan. Daftar dan diff final harus direview sebelum menyentuh
integrasi lama. Laporan implementasi direncanakan `stage3b/REPORT.md` dan laporan
aktivasi terpisah. Pada fase ini hanya `STAGE3B_PLAN.md` ditambahkan.

## 10. Keputusan yang membutuhkan persetujuan

- Target awal Ubuntu x86_64 + Windows 11 x64 native dan Python 3.14.4 sebagai
  kandidat baseline, tetap terkunci Blender 4.5.18 LTS.
- Bootstrap per-user, dependency managed/cache, pilihan lokasi data, tanpa
  elevasi atau perubahan global; prasyarat OS/driver yang tak dapat dipenuhi
  secara aman tetap memerlukan petunjuk manual.
- Izin adaptasi lintas-OS yang terbatas pada path executable, process/lock,
  resource guard, filesystem, dan kompatibilitas snapshot. Jika perubahan
  Stage 2/3 dilarang mutlak, lingkup harus dibatasi pada environment diagnosis,
  backup/restore dan setup Linux kompatibel; Windows native belum layak aktif.
- Bundle backup/restore terpisah dari installer, tidak ada penggabungan DB
  otomatis, dan pengujian dua arah antar-OS sebelum sertifikasi portability.

Belum ada implementasi atau perubahan Stage 1, Stage 2, Stage 3A. Menunggu
persetujuan rencana Stage 3B; Stage 4 tidak dimulai.