# Rencana Pengembangan Universal Creative Engine
## AI Creator Studio — Online AI & Full Offline Video Production

**Status: DRAFT RENCANA ARSITEKTUR DAN HASIL AUDIT.**
**Target: studio produksi video universal. Implementasi belum diizinkan.**

Dokumen ini mengembangkan visi pengguna, mengacu pada source aktual dan
checkpoint kandidat Stage 3B Tahap 5–6. Seluruh rancangan tabel, kontrak,
modul, estimasi, dan target pengujian di bawah merupakan usulan, bukan fitur
yang sudah dibangun. Tidak menggantikan `STAGE4_PLAN.md` secara otomatis.

## 1. Tujuan dan batas cakupan

Ekskavator, truk, dan buldozer merupakan contoh konten awal, bukan identitas
permanen aplikasi. Studio harus dapat membantu produksi animasi 3D, animasi
2D, cerita anak, petualangan, komedi, horor, sejarah, edukasi, dokumenter,
motivasi, teknologi, sains, storytelling, promosi produk, konten bisnis,
video sinematik dan media sosial. Daftar ini terbuka, bukan enum genre tetap.

Tujuan jangka panjang:

- Cerita otomatis, manual, atau kombinasi keduanya; serial dan video mandiri.
- Online AI menggunakan provider eksternal yang dipilih pengguna.
- Offline Studio menggunakan template, aturan, pustaka, aset dan audio lokal;
  model lokal opsional, bukan syarat penggunaan.
- Keluaran kreatif kedua mode menggunakan kontrak yang sama, satu orkestrasi
  produksi dan satu antrean video. Pemilihan renderer bergantung pada tipe
  visual dan kemampuan teruji, bukan mode kreatif atau genre.
- Penggunaan ulang karakter, lokasi, media, suara, material dan animasi.
- Durasi fleksibel, produksi multi-adegan dan multi-shot, progres dan pemulihan.
- Pertahankan Python, Flask, Jinja2, SQLite, JavaScript native, Blender,
  FFmpeg dan ffprobe. Hindari infrastruktur tambahan sebelum diperlukan.

Genre (isi cerita), gaya visual (tampilan), jenis produksi (bentuk penyajian),
target platform (tujuan distribusi), dan render profile (encoding, ukuran,
FPS, renderer) berbeda. Horor dapat berupa slideshow atau animasi 3D;
edukasi dapat berupa visual 2D atau 3D. Mengatur profil tidak membuktikan
renderer, rig, gerakan atau aset yang dibutuhkan telah tersedia.

**Batas implementasi pertama:** kontrak kreatif universal, editor, generator
offline dan online sebagai data kreatif tervalidasi serta persetujuan manusia.
Produksi cerita nyata, TTS, tipe media baru, video panjang, local AI dan editor
3D merupakan tahap lanjutan. Tidak ada janji otomatis menghasilkan film
berkualitas tertentu dari sekadar prompt.

## 2. Audit aktual Stage 1–3B

### 2.1. Baseline dan metode

Root yang diperiksa, semuanya absolut:

- Production (legacy, port 5000): `/var/www/Project/testing/ai-creator-studio`.
- Kandidat Tahap 5: `/var/www/Project/testing/ai-creator-stage3b-phase5.Rp0CCi`.
- Kandidat Tahap 6: `/var/www/Project/testing/ai-creator-stage3b-phase6`.
- Source acuan rancangan: `/var/www/Project/testing/ai-creator-stage3b-phase6/source`.

Audit statis source, laporan dan log existing, pemeriksaan checksum Stage 1,
perbandingan pohon source, proses, port dan perangkat. Tidak membuka DB aktif
melalui SQLite, mengakses halaman production, membaca nilai secret, memanggil
provider, menjalankan launcher, mengulang render/regresi, atau memasang paket.
Waktu log mengikuti host. Status proses dan resource hanya snapshot saat audit.

### 2.2. Komponen yang dapat digunakan kembali

Nama file dalam tabel relatif terhadap root source Tahap 6 di atas.

| Source aktual | Temuan audit | Keputusan |
|---|---|---|
| `stage1/run_test.py`, `stage1/scene.py` | WAV sintetis 2,05 detik, tiga cue audio, kubus bergerak, timeline berbasis sampel, Blender headless, pemeriksaan cue visual | Baseline immutable. Gunakan prinsip audio-first, bukan scene atau pemeriksaan warna kubus sebagai renderer universal |
| `stage2/production_runner.py:21–50` | Snapshot `stage2-1` tetap, 1280×720, 24 FPS, Cycles, CPU/CUDA, audio sintetis. `run()` menolak snapshot berbeda | Pertahankan byte dan kontrak lama. Runner baru dengan versi snapshot baru, bukan menyisipkan cerita ke snapshot lama |
| `stage2/production_runner.py:126–155` | Satu rangkaian PNG, satu audio, MP4 H.264/AAC, verifikasi frame dan full decode | Pertahankan disiplin validasi; jalur shot dan manifest segmen baru |
| `app.py`, `templates/episode.html` | Form produksi memilih device; tampilan menyebut scene uji kubus. Retry mengambil config job lama | Tambahkan editor kreatif dan aksi produksi baru terpisah; job lama tetap dapat dijalankan dan di-retry |
| `database.py`, `schema.sql` | SQLite WAL, FK, `projects`, `episodes`, `jobs`, `assets`; config/device job immutable; init schema saat startup | Pertahankan ID, relasi, timestamp, path artefak. Migrasi eksplisit dengan gate versi sebelum startup |
| `worker.py:20–54,56–93,113–126` | FIFO job Pending, klaim di `BEGIN IMMEDIATE`, satu worker; progres hitung PNG; timeout global 1.200 detik; status Completed/Failed | Gunakan antrean yang sama. Tambah dispatch versi, progres segmen dan deadline berdasarkan rencana produksi baru; jangan mengubah perilaku job lama |
| `assets.py`, `stage3/validation.py` | Upload, scope proyek/episode, preview, rename, hash, kuota, pemeriksaan media; model diperiksa struktural, tidak di-import Blender | Satu pustaka aset existing; metadata reusable tambahan. Kemampuan produksi diverifikasi terpisah |
| `stage3b/setup_linux.py`, `bootstrap.sh` | Setup/cache/repair kandidat Linux dan receipt; tidak ada instalasi otomatis dari launcher | Gunakan manifest dan readiness existing; paket opsional baru harus melalui review tersendiri |
| `stage3b/runtime.py:96–118` | `start_runner` hardcode runner Stage 2; executable managed, process group, pass_fds dan pembatasan decoder Linux | Dispatch runner terpercaya berdasarkan versi; pertahankan lock, timeout, akses executable dan isolasi proses |
| `stage3b/backup.py:23–25,105–172` | Format data-1, allowlist tabel/path, schema persis v0, validasi snapshot dan PNG Completed | Backup berversi dan validator berdasarkan pipeline; pembaca v1 lama tetap tersedia |
| `stage3b/launcher_linux.py`, `LAUNCHER.md` | Lifecycle, probe, readiness, maintenance, drain job; server sinkron | Tugas kreatif jangan berjalan dalam request halaman; perpanjang drain/lock dan readiness sesuai pekerjaan baru |
| `stage3b/time_display.py`, `static/js/monitor.js` | Kontrak Tahap 6: DB UTC, API UTC ber-offset, UI WIB; polling | Gunakan untuk seluruh data kreatif, pemakaian dan progres produksi |
| `stage3b/provider.example.json` | Contoh konfigurasi, bukan integrasi GPT aktif | Gunakan konsep pemilihan provider, jangan menganggap API siap |

### 2.3. Ketergantungan konten spesifik dan gap

Pencarian istilah ekskavator, truk, buldozer dan padanan Inggris pada skrip
produksi dan template yang diperiksa tidak menemukan logika kendaraan dalam
core produksi. Pemeriksaan source menemukan ketergantungan nyata pada **scene
uji kubus**, audio sintetis, material warna, cue tiga gerakan, ukuran gambar,
FPS tetap, satu rangkaian frame dan satu MP4. Jadi pipeline existing bukan
mesin animasi kendaraan maupun mesin cerita universal yang sudah siap pakai.

Belum ada jalur brief -> naskah -> karakter/aksi/aset -> storyboard -> scene
Blender aktual. Tidak tersedia pemetaan dialog ke audio nyata, shot compiler,
lip-sync tokoh, rig universal, timeline panjang, TTS, atau pemulihan segmen
yang tervalidasi. Jangan mengklaim video cerita berhasil hanya karena scene
diagnostik berhasil. Jangan mengubah Stage 1 untuk menutup gap ini.

Batas pustaka aset saat ini (`schema.sql:42–65`, `stage3/validation.py:14–20,97–135`):

| Jenis | Format existing | Batas existing |
|---|---|---|
| Gambar | PNG, JPEG, WebP statis | 20 MiB; sisi <=8192, <=32 juta piksel |
| Audio | WAV, MP3 | 100 MiB, <=1800 detik, 1–2 kanal, 8–96 kHz |
| Model | BLEND, GLB, GLTF | 250 MiB untuk BLEND/GLB, 50 MiB GLTF |

`assets.py` membatasi kuota 10 GiB, reserve 5 GiB, request 251 MiB.
Video sumber dan paket tekstur/rig tidak didukung sebagai format upload baru.
Library sekarang scoped ke proyek, dengan aset bersama dalam proyek; reuse
lintas proyek belum otomatis. Batas CHECK SQL berarti menambah `video` bukan
sekadar menambah opsi filter UI. Butuh migrasi dan validasi baru jika disetujui.

### 2.4. Status Tahap 5 dan Tahap 6

Tahap 5 tersedia sebagai kandidat Linux, bukan production aktif. `AUDIT.md`,
`source/stage3b/LAUNCHER.md` dan `final-integrity-verified.log` mencatat lifecycle,
probe CPU/CUDA, lock, drain, status stopped, integritas file baseline dan job
historis. Log akhir Tahap 5 mencatat HTTP log production bertambah, prefix lama
identik, 2205 file baseline lain identik. Tidak mengartikan ini sebagai
verifikasi ulang seluruh data hari ini.

Tahap 6 (checkpoint disetujui pengguna) memakai baseline Tahap 5. `REPORT.md`
dan `final-integrity-verified.log` mencatat perubahan timezone, integritas
source/data, restore historis byte-identik, dan dua sidecar SQLite baru di
workspace Tahap 5:

`/var/www/Project/testing/ai-creator-stage3b-phase5.Rp0CCi/tmp/history-smoke/data/studio.db-shm`

`/var/www/Project/testing/ai-creator-stage3b-phase5.Rp0CCi/tmp/history-smoke/data/studio.db-wal`

Kedua file dipertahankan. Tidak mengklaim daftar file Tahap 5 historis identik.
Log `regression/driver.log` Tahap 6 mencatat `managed exit=0`, `legacy exit=0`;
`regression/launcher-driver.log` mencatat `launcher and restore PASS`.
`regression/final-status.log` mencatat service kandidat berhenti, lock tidak
aktif. Ini hasil pengujian sebelumnya, bukan eksekusi regresi baru.

- Portability keseluruhan: **PARTIAL PASS**. Windows native: **NOT READY**.
- Clean Linux, fresh setup/repair end-to-end, browser native Tahap 6, CPU-only
  admission, crash saat setup/render probe, shutdown saat upload belum terbukti.
- B16/B20 tetap terbuka; B22 aktivasi production belum dilakukan.
- Manifest runtime `CANDIDATES_NOT_APPROVED_FOR_INSTALLATION` tetap berlaku.
- `fcntl`, `pass_fds`, `killpg`, `prlimit` dan launcher Linux bukan dukungan
  Windows. Perlu adapter platform, ACL, proses anak/lock Windows dan pengujian
  native tersendiri sebelum klaim lintas platform.
- Runtime kandidat tidak otomatis dipilih atau dipasang. Fondasi Linux dapat
  dipakai pada kandidat baru setelah izin dan verifikasi readiness; gerbang
  portable release tetap terpisah dari keberhasilan fitur kreatif.

Source production tidak memiliki launcher/runtime/backup kandidat lengkap.
Perbandingan aktual menunjukkan file platform, worker, app dan template
berbeda. Jadikan Tahap 6 acuan desain, jangan mengasumsikan sudah terdeployment.

### 2.5. Pemeriksaan aktual dan kapasitas

Checksum `stage2/baseline.sha256` lulus pada production dan Tahap 6. Proses
production saat audit: worker PID 891709 dan Flask PID 896410 hidup; port
127.0.0.1:5000 listening. Tidak ada listener 15006 dalam pemeriksaan socket.
Tidak ada restart/stop layanan. Pemeriksaan file sebelum penulisan dokumen
tercatat di bagian 15; verifikasi tidak meliputi hash baru DB production aktif.

Requirements source memuat tujuh pin (Flask 3.1.3, Jinja2 3.1.6, Werkzeug
3.1.9, blinker 1.9.0, click 8.5.1, itsdangerous 2.2.0, MarkupSafe 3.0.4).
Laporan Tahap 6 memakai Python 3.14.4, Blender 4.5.18 LTS dan FFmpeg 8.0.1
keluarga build managed/legacy. Tidak melakukan probe executable baru.

`free -h`: RAM 15 GiB, available 5,9 GiB, swap terpakai 6,8 GiB.
`nvidia-smi`: RTX 3050 6144 MiB. Disk filesystem kandidat tersedia 432 GiB
saat diperiksa. Bukan jaminan kapasitas untuk seluruh proyek mendatang.
Satu pekerjaan berat aktif, tanpa LLM lokal bersamaan dengan render.

## 3. Hubungan dengan rencana Stage 4 existing

`/var/www/Project/testing/ai-creator-studio/STAGE4_PLAN.md` sudah mendefinisikan
14 tabel, `studio-creative-1`, `studio-history-1`, revisi immutable,
Kesinambungan Cerita, persetujuan, keamanan provider, biaya, dan backup v2.
Rencana itu GPT-first dan membatasi hasil sampai JSON kreatif disetujui.
Editor manual offline dalam rencana tersebut belum berarti generator offline.

Usulan perubahan setelah persetujuan eksplisit:

| Pertahankan | Perlu revisi ruang lingkup |
|---|---|
| Panduan serial, profil karakter, riwayat, revocation, approval/export, nonce, UTC/WIB | Profil konten universal dan lokasi, asal hasil offline, seed dan revisi template |
| Validasi ketat, scope dan snapshot, batas biaya, SSRF, secret backend | `creative_tasks` mendukung tugas lokal tanpa model/provider dan tanpa baris biaya |
| Satu worker, antrean kreatif terpisah, FIFO job video, backup berversi | Generator offline didahulukan, online memakai kontrak bersama; shot dan durasi estimasi |
| Handoff kreatif bukan job produksi otomatis, C01–C20 | Kontrak produksi terpisah untuk tahap berikut; acceptance offline dan renderer tambahan |

Karena belum ada implementasi Stage 4, sepakati satu kontrak kreatif universal
sebelum schema pertama dibangun. Usulan mempertahankan nama `studio-creative-1`
yang belum dirilis dan memperluas draftnya; bila ternyata kontrak lama telah
diedarkan/diimplementasi sebelum tahap ini, buat versi baru dan reader lama,
jangan menafsir ulang paket yang sudah disetujui. Tidak mengubah isi dokumen
Stage 4, migrasi atau file existing dalam audit ini. Setelah persetujuan visi,
selaraskan detail rencana Stage 4 (termasuk C01–C20 dan estimasi), bukan mulai
dua implementasi paralel.

## 4. Arsitektur target

```text
Flask / Jinja2 / JavaScript native
  Proyek, profil konten, pustaka, editor dan status pekerjaan
                      |
          Creative Engine (Python)
    --------------------------------------
    Offline Studio             Online AI
    Template + aturan          Adapter teks provider
    Manual / local AI opsional Konfirmasi data & biaya
    --------------------------------------
                      |
    Konteks serial + validasi bersama + revisi + persetujuan
                      |
    Paket kreatif studio-creative-1 (immutable)
    ===== batas fondasi kreatif / Stage 4 yang direvisi =====
                      |
    Production Engine (kompilasi lokal, media dan readiness)
    Audio nyata -> timeline -> scene/shot -> manifest produksi
                      |
    jobs SQLite + worker existing + runtime adapter
                      |
    Runner lama stage2-1 | Runner baru studio-production-1
                       /                         \
            Blender (3D terkurasi)          FFmpeg (slideshow/2D sederhana)
                       \                         /
               Segmen terverifikasi + audio master
                      |
               FFmpeg + ffprobe + Output Manager
```

Creative Engine hanya menghasilkan data semantik: ide, naskah, narasi,
dialog, emosi, adegan, shot, instruksi aksi dan kamera deklaratif. Production
Engine mengikat data tersebut ke kemampuan nyata, aset, audio, preset dan
renderer. Output Manager berada dalam runner/artefak existing, bukan layanan
penyimpanan baru. Python mengorkestrasi; Blender menangani 3D; FFmpeg mengolah
audio, slideshow dan encoding. Tidak ada perbedaan runner untuk online/offline.

Keputusan implementasi minimum: modul `stage4` untuk fondasi kreatif; modul
produksi baru hanya saat data kreatif terbukti stabil dan tahap produksi
disetujui. Gunakan fungsi biasa, dispatch eksplisit berdasarkan jenis layanan
dan versi, bukan framework plugin dinamis. Jangan memuat skrip dari metadata,
provider atau template pengguna. Tidak menambah Redis, Celery, server DB,
SDK, SPA atau server AI. Adapter platform existing dipakai bila teruji.

## 5. Mode kreatif dan alur UI

### 5.1. Offline Studio Mode

Offline berarti tidak ada DNS/koneksi eksternal untuk tugas ini dan turunannya,
bukan sekadar provider teks tidak dipakai. Gunakan input manual, data lokal,
model/preset yang telah dikonfigurasi, runtime dan aset yang telah tersedia.
Local AI bukan kebutuhan tahap awal. Jika runtime, suara, model atau aset
hilang, tampilkan kebutuhan dan izinkan perbaikan manual; tidak download,
tidak berpindah provider, tidak menyamarkan data sintetis sebagai audio dialog.

Rancangan generator berbasis aturan:

1. Pilih tema, genre, pemirsa, tokoh, lokasi, tujuan, konflik, tantangan,
   penyelesaian, pesan moral, bahasa dan target durasi; kontrol manual tersedia.
2. Pilih revisi template yang kompatibel dengan karakter, kemampuan, lokasi,
   konteks resmi episode sebelumnya dan pilihan profile.
3. Bangun rangka cerita dari beat pembuka, tujuan, konflik, usaha, penyelesaian
   dan konsekuensi. Slot boleh bervariasi (jumlah tantangan, urutan yang sah,
   dialog, lokasi, pilihan resolusi). Template dokumenter/edukasi boleh memakai
   struktur penjelasan dan fakta sumber, tanpa konflik fiktif yang dipaksakan.
4. Evaluasi prasyarat dan efek aturan pada keadaan cerita; pilih kandidat yang
   valid secara deterministik dari seed dan urutan kandidat stabil. Batasi
   jumlah percobaan; jika tidak ada kombinasi sah, tampilkan konflik/kekurangan.
5. Isi dialog/narasi dari pustaka berpola dengan nama, tujuan dan pilihan
   ekspresi; perencana adegan menentukan shot, estimasi panjang, kebutuhan aset.
6. Validasi kontrak, Kesinambungan Cerita dan scope; simpan draft immutable.
   UI menyediakan edit manual dan regenerasi bagian atau keseluruhan.

Sumber template awal cukup JSON terkurasi di source kandidat (read-only),
plus revisi template pengguna bila fitur pengeditan diberikan. Aturan adalah
data deklaratif allowlisted (persamaan keadaan, syarat kemampuan, perubahan
fakta), bukan ekspresi Python, Jinja arbitrer, shell atau kode. Catat versi
generator, seed, hash template, konteks, dan parameter. Input sama harus
mereproduksi hasil kreatif yang sama (tidak termasuk ID/waktu envelope);
input/seed berbeda dapat menghasilkan variasi bermakna, bukan sekadar nama.
Regenerasi tetap tidak boleh menimpa persetujuan lama. Tidak memaksa kreativitas
setara GPT; jika ruang kombinasi habis, beri pesan, bukan loop tak terbatas.

Model AI lokal opsional memerlukan review spesifikasi, lisensi, hash distribusi,
RAM/VRAM, runtime, dan pembuktian tidak egress. Pembatasan jaringan juga berlaku
pada runtime/media anak. Local UI loopback boleh tetap dipakai; layanan atau
model lokal tidak boleh diam-diam proxy ke cloud. Pada pengujian Linux gunakan
isolasi jaringan dengan loopback lokal dan amati kegagalan/percobaan koneksi;
uji path normal, error, aset hilang, dan retry. Untuk klaim full offline,
verifikasi runtime/backend renderer dan frontend tanpa CDN/telemetry.

### 5.2. Online AI Mode dan keamanan provider

Text/LLM lebih dulu. Cerita, dialog, narasi, emosi, shot, deskripsi visual,
ide episode lanjutan dan estimasi timeline dihasilkan melalui adapter teks
OpenAI-compatible, sesuai rencana Stage 4 (`POST {base_url}/chat/completions`).
Tidak mengasumsikan semua provider mendukung parameter model yang sama.
Pemilihan provider/model dan kemampuan teruji eksplisit; layanan lain (TTS,
image, video, music, sound effects) dapat ditambahkan setelah kontraknya nyata.
Tidak membuat adapter kosong untuk layanan yang belum diizinkan.

Pengaturan minimum: nama, ID layanan, Base URL, model, batas input/output,
tarif, status aktif/default per layanan, hasil uji koneksi per revisi config.
Key di store lokal privat, bukan di DB, DATA, bundle, frontend, URL, log atau
environment proses media. Permission 0700/0600 Linux; Windows ACL perlu bukti.
Key terikat ID provider, origin/prefix URL dan versi. URL berubah memerlukan
provisioning ulang. Allowlist backend, TLS, pin DNS/IP, validasi SSRF/rebinding,
tanpa redirect/proxy otomatis, timeout koneksi/baca/total dan batas respons
mengikuti rencana Stage 4 (awal 10/20/90 detik, respons 256 KiB). Tidak ada
tool calling atau eksekusi keluaran AI. Validator bersama menolak data rusak.

Sebelum enqueue, pengguna melihat provider/model, konteks data yang dikirim,
estimasi dan biaya maksimum. Default anggaran nol. Reservasi atomik sebelum
send. Tidak ada retry atau fallback otomatis, termasuk fallback offline ke
online atau antarprovider. Usage ambigu setelah send menjadi `unknown`,
reservasi tidak dilepas sebagai nol tanpa rekonsiliasi; tidak menganggap
langganan ChatGPT menutup biaya API. Provider nyata, model, tarif, anggaran dan
izin test eksternal belum ditetapkan. Mock lokal gratis menjadi default uji.
Konten faktual memerlukan sumber lokal/masukan pengguna dan review manusia;
AI tidak menjadi verifikator fakta atau sumber hak penggunaan aset.

### 5.3. UI dan pergantian mode

```text
Proyek Baru / Episode
  Pilih mode: Online AI | Offline Studio
  Jenis konten, genre, gaya visual dan format output
  Durasi target, bahasa, konsep dan konteks serial
  Bangun cerita (offline) / Generate (online + konfirmasi biaya)
  Editor naskah, dialog, adegan dan shot
  Tinjau Kesinambungan Cerita dan persetujuan
  Ekspor JSON kreatif (batas tahap fondasi)
  [Tahap berikut] Persiapan media, estimasi dan Mulai Produksi
```

Mode terlihat pada proyek, editor, tugas, pemakaian dan ringkasan produksi.
Default proyek mengarah ke Offline Studio jika belum dikonfigurasi. Tiap tugas
membekukan mode, konteks dan konfigurasi. Pengguna boleh mengganti default mode
untuk revisi/tugas berikutnya secara eksplisit; tidak mengubah tugas berjalan,
revisi lama atau snapshot produksi. Proyek lama tidak otomatis dipasangi
default profil/genre atau cerita baru. Persetujuan kreatif terpisah dari
kesiapan render; operasi eksternal per layanan membutuhkan konfirmasi sendiri.
Offline boleh memakai media lokal yang sebelumnya dibuat online, dengan
provenance tetap tercatat dan tanpa pemanggilan eksternal baru.

UI memakai Panduan Cerita Serial, Profil dan Panduan Karakter, Panduan Dunia
dan Lokasi, Riwayat Episode, Kesinambungan Cerita, Pustaka Template, dan
Perencana Adegan. Tidak menulis istilah Inggris yang bertentangan dengan
standar label Stage 4. Form manual tetap dapat dipakai saat provider mati.
Validasi akses, CSRF, escaping, keyboard/focus, label form dan status nonwarna
tetap wajib. Environment status membedakan readiness runtime, kreativitas,
media dan produksi; keberhasilan test provider bukan readiness renderer.

## 6. Kontrak data universal

### 6.1. Profil konten (`studio-content-profile-1`)

Contoh profil, bukan konfigurasi aktif:

```json
{
  "schema_version": "studio-content-profile-1",
  "name": "Petualangan Kendaraan",
  "genre": "adventure",
  "visual_style": "3d_cartoon",
  "production_type": "animation",
  "target_platform": "youtube",
  "aspect_ratio": "16:9",
  "target_duration_seconds": 300,
  "language": "id-ID"
}
```

```json
{
  "schema_version": "studio-content-profile-1",
  "name": "Cerita Horor",
  "genre": "horror",
  "visual_style": "cinematic",
  "production_type": "storytelling",
  "target_platform": "youtube",
  "aspect_ratio": "9:16",
  "target_duration_seconds": 600,
  "language": "id-ID"
}
```

Genre dan style adalah ID konfigurasi/label tervalidasi, bukan nama modul,
file atau klasifikasi yang menentukan renderer otomatis. Jenis produksi juga
dapat dikembangkan. Render profile terpisah (renderer, device, FPS rasional,
dimensi, encoding, preset versi). Validasi dimensi/aspect ratio, bahasa,
bilangan bulat durasi positif, kemampuan runtime dan rentang resource.
Profil baru tidak memerlukan perubahan core kecuali membutuhkan kemampuan
render atau tipe data yang sebelumnya tidak ada. Versi profil immutable
dengan pointer aktif; referensi antar-proyek divalidasi.

### 6.2. Paket kreatif bersama (`studio-creative-1`, revisi usulan)

Pertahankan envelope dan seluruh field wajib rencana Stage 4 §7: ID proyek,
episode, nomor episode, revisi, persetujuan/waktu, bahasa, konteks, `story`,
`scenes`, `continuity`, `production_handoff`. Perluasan berikut harus
difinalkan sebelum implementasi (contoh fragmen gabungan, bukan paket lengkap):

```json
{
  "profile_revision_id": 3,
  "provenance": {
    "origin": "offline_template",
    "mode": "offline",
    "generator_version": "offline-1",
    "template_revision_id": 5,
    "seed": 42
  },
  "scenes": [
    {
      "id": "s1",
      "order": 1,
      "location_id": "kebun",
      "purpose": "Menjelaskan manfaat tanaman",
      "character_ids": [7],
      "action": "Narator memperkenalkan tanaman di kebun.",
      "camera_hint": "wide",
      "transition": "cut",
      "audio_hint": "Suasana kebun",
      "asset_ids": [],
      "dialogues": [
        {"id": "d1", "order": 1, "character_id": 7, "text": "Mari kenali tanaman ini.", "emotion": "tenang", "delivery": "jelas"}
      ],
      "shots": [
        {"id": "sh1", "order": 1, "description": "Tampilkan kebun", "camera_hint": "wide", "dialogue_ids": ["d1"], "target_duration_seconds": 5}
      ]
    }
  ]
}
```

`context` ditambah referensi revisi profil, lokasi dan template jika digunakan;
`provenance` dibuat backend, berisi origin (`manual`, `offline_template`,
`local_ai`, `online_ai`, `history_import`), mode, versi generator, serta
referensi model/config untuk online/local atau template/seed untuk offline.
Riwayat manual tetap `studio-history-1`. Tidak memerlukan field model untuk
template/manual. Draft edit mempertahankan rantai provenance; jangan mengaku
hasil manual sebagai GPT. Hasil online dan offline mempunyai bentuk `story`,
`scenes`, `shots`, dialog dan `continuity` yang sama; hanya metadata asal beda.
Narator mengikuti ID karakter yang valid. Aksi dan kamera berupa saran
deklaratif; backend tidak mengeksekusi teks. Narasi dapat melintasi shot pada
tahap produksi; daftar referensi dialog tidak menggandakan audio.

Backend mengelola ID, status, approver, hash, scope, biaya dan metadata. Provider
hanya mengisi data naskah, bukan path, SQL, script, asset URL, atau approval.
UTF-8 JSON ketat, duplicate key/NaN/Infinity/trailing data ditolak, tipe benar
(bool bukan integer), batas panjang, kedalaman, jumlah dan ukuran, ID/urutan
unik, FK logis, rujukan dialog/shot/karakter/lokasi/aset valid. JSON schema
dan validator stdlib berbagi kontrak; jangan menambah SDK validator tanpa
izin. Validasi ulang ketika review, approve, ekspor dan kompilasi. Canonical
JSON bytes dan SHA-256 untuk paket immutable; hash di metadata terpisah.

Stage 4 membatasi sekitar 6 adegan/30 dialog per generasi. Pertahankan batas
payload per tugas; perluas durasi total dengan outline dan revisi bab/kelompok
adegan pada tahap panjang, bukan menaikkan batas respons menjadi tak terbatas.
Konteks harus berdasar riwayat resmi, ringkasan terverifikasi dan revisi motif,
bukan mengirim seluruh serial setiap kali. Regenerasi sebagian memakai base
revision dan scope; hasil terlambat tidak menimpa draft terbaru. Persetujuan
seluruh paket memeriksa kelengkapan, kesinambungan dan hash bab. Paket kreatif
disetujui belum berarti `render_ready`.

### 6.3. Kontrak produksi baru (`studio-production-1`)

Hanya dibangun setelah izin tahap produksi. Snapshot job baru berasal dari
approval spesifik, hash paket kreatif, binding aset dan timeline yang telah
divalidasi. Contoh fragmen struktur snapshot (bukan job yang bisa dijalankan):

```json
{
  "pipeline_version": "studio-production-1",
  "creative": {"approval_id": 19, "revision_id": 81},
  "render": {"renderer": "blender_3d", "device": "CUDA", "width": 1280, "height": 720, "fps_num": 24, "fps_den": 1},
  "audio": {"sample_rate": 48000, "channels": 1, "total_samples": 960000},
  "shots": [{"id": "sh1", "scene_id": "s1", "start_sample": 0, "end_sample": 960000, "start_frame": 0, "end_frame": 480}]
}
```

Snapshot final wajib memuat hash konten/approval, hash aset dan media input,
versi binding dan preset gerakan/kamera, render settings/versi runner, audio
master dan cue, batas waktu/resource, kontrak output dan seluruh segmen.
Path relatif berasal dari backend, bukan AI; immutable, scoped, hash diverifikasi
lagi sebelum tiap proses. `render.device` tetap CPU/CUDA sesuai CHECK existing;
jalur FFmpeg awal CPU. Versi snapshot hanya dipetakan ke runner built-in yang
terpercaya. `stage2-1` tetap ditangani runner lama, tanpa perubahan isinya.

Jangan menyimpan hasil media runtime sebagai modifikasi config job. Persiapan
audio/binding sebelum enqueue produksi final dicatat sebagai pekerjaan lokal
terpisah dengan snapshot input, lalu compile final ketika media siap. Gunakan
antrean tugas kreatif/pekerjaan persiapan pada tahap yang disetujui, bukan
melakukan TTS sinkron dalam halaman. Pekerjaan yang butuh API memerlukan
reservasi dan persetujuan sebelum membuat media. Retry job produksi tidak
memicu panggilan AI/TTS eksternal baru; menggunakan input immutable yang sama.

## 7. Pustaka, serial dan konsistensi

Karakter: identitas, deskripsi tampilan/sifat, kemampuan, kelemahan, hubungan,
bahasa/gaya bicara, profil suara, referensi visual/model, rig, material,
tekstur, daftar animasi, ekspresi dan gerak yang benar-benar tersedia. Manusia,
hewan, kendaraan dan fantasi diperlakukan melalui metadata, bukan tipe tokoh
yang di-hardcode. Lokasi/dunia: aturan, keadaan fakta, aset latar/environment,
skala dan titik gerak/preset kamera bila relevan. Hubungan tokoh berada dalam
revisi profil dan event kesinambungan; jangan membuat DB fakta duplikat sebelum
dibuktikan perlu. Template cerita/dialog/adegan/preset dapat digunakan ulang.

Manfaatkan `assets` sebagai katalog dan penyimpanan asli. Musik, suara efek,
narasi menjadi role metadata atas aset audio; background/tekstur bisa dirujuk
sebagai image; model/rig/animasi terikat kemampuan teruji, bukan format file
semata. Referensi karakter, lokasi dan suara menunjuk asset ID dan SHA-256.
Reuse dalam proyek menggunakan scope `episode_id IS NULL` yang sudah ada.
Reuse lintas proyek awal melalui operasi import/copy eksplisit menggunakan
pipeline validasi dan kuota existing dengan provenance asset sumber; tidak
memindahkan/mengubah scope immutable atau memberi akses lintas proyek otomatis.
Library global/deduplikasi fisik ditunda sampai kebutuhan terbukti.

Aset baru: video, material kompleks, rig, environment dan bundel tekstur butuh
dukungan format, preview, keamanan parser dan lisensi. Untuk video sumber
awal usulkan MP4 lokal allowlisted codec, validasi metadata, durasi, resolusi,
jumlah stream, decode terbatas, quota dan timeout. Jangan memperlebar CHECK
SQL tanpa validator dan migration plan. Tidak membuka BLEND tidak terpercaya
dengan autoexec; import terisolasi, skrip terpercaya, pembatasan filesystem/
jaringan, dependensi dan ukuran. Hash memastikan byte sama, bukan kesiapan
rig, lisensi, atau keamanan konten. Simpan informasi asal/lisensi/hak suara.

Serial dan Next Episode berlaku kedua mode:

1. Pilih revisi Panduan Cerita Serial, Profil dan Panduan Karakter, Panduan
   Dunia dan Lokasi, riwayat resmi serta konflik terbuka.
2. Usulkan beberapa ide lanjutan dari provider atau slot aturan lokal yang
   memenuhi keadaan resmi; pengguna memilih atau menulis ide sendiri.
3. Bentuk naskah/scene/shot, edit, validasi, setujui, lalu siapkan media.

Konteks hanya memakai episode sebelumnya yang berstatus resmi. `before`
perubahan keadaan wajib cocok dengan kanon. Approval pengganti episode lama
mencabut approval lama dan seluruh rantai hilir terdampak dalam transaksi
atomik setelah konfirmasi. Riwayat approval, event revocation, ekspor, job dan
output lama dipertahankan. Tidak ada regenerasi berbayar otomatis. Video
mandiri boleh tanpa sejarah sebelumnya, bukan membutuhkan serial fiktif.

## 8. Audio, produksi dinamis dan durasi fleksibel

### 8.1. Audio-first dan voice

Upload suara lokal, narasi, dialog, musik dan sound effects menggunakan aset
existing. Pada tahap ekspansi, tambah profil suara dan adapter TTS lokal atau
eksternal (layanan terpisah, izin/biaya terpisah). Offline wajib bisa berjalan
dengan audio upload tanpa TTS. Model suara lokal pilihan pengguna, tidak
download/aktif otomatis dan tidak dijanjikan kualitas sama dengan provider.
Normalisasi audio ke format internal PCM (awal 48 kHz), sample count nyata,
track narasi/dialog/musik/SFX, cue posisi, gain, mix dan master tervalidasi.
Simpan offset, hash sumber, versi transform; clipping dan sample count diuji.
Bagian tanpa suara boleh memakai silence eksplisit sesuai rencana pengguna.
Durasi target bukan izin memotong paksa dialog atau memanjangkan audio diam-diam.

Lip-sync presisi membutuhkan timestamp kata/fonem (jika tersedia), pemetaan
viseme, rig dan evaluasi sinkronisasi. Durasi audio cukup untuk timeline umum,
bukan gerak bibir. Jika data alignment tidak tersedia, gunakan visual tanpa
lip-sync atau status approximate yang disetujui, bukan klaim sinkron presisi.

### 8.2. Durasi, shot dan timeline

| Pilihan UI | Contoh target |
|---|---|
| Short | 15–60 detik |
| Reels/TikTok | 30–180 detik |
| Video pendek | 1–5 menit |
| Video menengah | 5–15 menit |
| Video panjang | 15–60 menit |
| Film/episode | >60 menit |

Preset durasi hanya bantuan input, tidak menjadi batas schema permanen.
Kebutuhan kreativitas dihitung dari target (outline, beat, scene dan shot);
timeline final dari audio aktual dan interval visual. Batas admission awal
diuji pada 15–60 detik, lalu multi-scene 1–5 menit, 15 menit dan akhirnya 60+
menit melalui milestone terpisah. Durasi di atas kapasitas tervalidasi tidak
boleh dijanjikan render; boleh disusun sebagai outline, disegmentasi, dan
menampilkan keterbatasan yang jelas.

Gunakan interval sampel integer dan FPS rasional (num/den). Dengan batas
sampel kumulatif S, `B(S) = ceil(S * fps_num / (sample_rate * fps_den))`,
frame count keseluruhan `B(total_samples)`. Shot i mengambil rentang global
`[B(start_i), B(end_i))`, frame Blender lokal 1..jumlah frame shot. Jangan
menjumlah `ceil(duration_shot * fps)` secara terpisah karena drift kumulatif.
Shot nol-frame perlu penggabungan/revisi sebelum render. Transisi awal cut;
crossfade/overlap memerlukan kontrak timeline eksplisit kemudian. Untuk visual
tanpa dialog, interval silence/visual tetap eksplisit dalam master audio.
Cue referensi audio, timestamp global dan mapping shot disimpan. Validasi selisih
durasi akhir audio/video paling banyak satu frame dan cue yang terukur.

### 8.3. Renderer dan pemulihan

Mulai dengan vertical slice kecil: slideshow/narasi FFmpeg dari gambar/audio
lokal, kemudian 3D Blender dengan aksi, rig, lighting dan kamera terkurasi.
Pilihan renderer berdasarkan render profile serta capability match, bukan
genre. Slideshow 2D sederhana tidak sama dengan animasi 2D penuh. Tambahkan
jalur 2D kompleks, sinematik atau compositing hanya ketika kebutuhan praktis
teruji. Blender tetap mesin 3D utama; render 2D sederhana tidak perlu Blender.

Runner baru membangun scene per shot atau kelompok shot yang masuk resource
budget. Jangan mengimpor seluruh proyek panjang ke satu proses Blender.
Tiap segmen menghasilkan manifest frame range, input hash, runtime/settings,
hasil validasi, output hash dan status. Render ke lokasi sementara di dalam
artefak job; publikasi atomik setelah full decode/validasi frame. Simpan
progres dari jumlah frame/segmen terverifikasi; jangan mengandalkan hitung PNG
global seperti job lama. Satu worker, render berurutan, per-shot deadline dan
job deadline berbasis estimasi konservatif. Pertahankan process group dan lock
hingga semua child selesai; launcher drain diberi batas jelas dan status
pekerjaan belum selesai tidak boleh ditandai Completed.

Jika crash, job lama tetap Failed dengan evidence intact. Retry membuat job
ID dan direktori baru, snapshot sama, dapat menyalin segmen dari pekerjaan
lama hanya bila hash input, runtime/preset/frame range, file output dan hasil
decode masih valid. Segmen rusak/partial dirender ulang. Tidak hardlink artefak
yang dapat ditulis, tidak mengubah job lama, tidak menghapus evidence. Periksa
ruang disk untuk salinan. Recovery otomatis pekerjaan kreatif online tidak
mengirim ulang request. Status Completed hanya ketika output final valid.

FFmpeg menggabungkan video segmen dengan resolusi, timebase, codec, FPS,
pixel format dan urutan konsisten. Gunakan concat demuxer/stream copy hanya
jika kompatibilitas dan timestamp telah diverifikasi; jika tidak, normalisasi
dan encode ulang dengan preset eksplisit. Gabungkan video dahulu lalu mux
master audio sekali (hindari AAC priming/gap per segmen). Full decode, jumlah
frame, stream, timestamp, cue lintas batas, durasi dan hash final wajib.
Proses panjang harus streaming/chunked, bukan memuat seluruh PCM/PNG ke RAM.

### 8.4. Perkiraan resource (ilustrasi, belum benchmark)

Pada 24 FPS: 60 detik = 1.440 frame, 5 menit = 7.200 frame, 60 menit = 86.400
frame. Jika rata-rata PNG 1 MiB, satu jam sekitar 84,4 GiB frame mentah; jika
2 detik/frame, 48 jam render, belum encoding, audio, backup/retry. Angka
sebenarnya berbeda menurut scene, rig, resolution, device dan samples.
Admission memperhitungkan disk reserve, frame/segmen, output, retry, backup,
RAM/VRAM, waktu render benchmark kandidat dan batas timeout. Jangan
menurunkan kualitas/CPU fallback otomatis atau membersihkan hasil lama untuk
mencukupi disk. Pada tahap panjang, gunakan format segmen yang tervalidasi
dan retention policy yang disetujui tersendiri; audit saat ini tidak cleanup.

## 9. Rancangan database dan migrasi

SQLite tetap satu sumber metadata. Pertahankan `projects`, `episodes`, `jobs`,
`assets`, ID, FK, scope, timestamp UTC, job snapshot immutable, direktori dan
session key. Jangan backfill genre, cerita atau urutan episode historis.
Rancangan tahap fondasi menggunakan tabel Stage 4 existing sebagai dasar
(belum dibuat), dengan perubahan kebutuhan berikut; tidak membuat tabel
duplikat untuk online dan offline.

| Tabel Stage 4 usulan | Adaptasi universal |
|---|---|
| `ai_providers`, `ai_provider_revisions`, `ai_models`, `creative_settings` | Layanan teks lebih dulu, model/default per layanan, harga/anggaran dan referensi secret nonrahasia; kemampuan layanan eksplisit |
| `series_guides`, `series_guide_revisions` | Aturan dunia/pemirsa/tema, seri atau mandiri |
| `characters`, `character_revisions` | Identitas, profil, hubungan, aset/kemampuan/voice reference dalam revisi; bukan tabel per genre |
| `creative_episodes` | Urutan, pointer draft dan approval seperti Stage 4; tanpa backfill |
| `creative_tasks` | `mode`, `kind`, snapshot konteks, `model_id` nullable untuk pekerjaan lokal; `template_revision_id`/seed untuk template, nonce, status, base revision dan safe result metadata |
| `story_revisions` | Origin manual/offline/local/online/import, mode/provenance, profil revisi, schema, hash, parent/source_task immutable |
| `story_approvals`, `approval_revocations` | Dokumen approval dan event revocation append-only, paket tetap immutable |
| `ai_usage` | Hanya pekerjaan eksternal berpotensi berbiaya, reservasi/unknown menurut aturan Stage 4; tidak perlu row biaya fiktif untuk offline |

Tambahan minimum saat universal foundation disetujui:

| Tabel usulan | Kolom pokok dan constraint |
|---|---|
| `content_profile_revisions` | id, project_id FK, revision_no, profile_json, content_hash, created_at; UNIQUE(project_id,revision_no), immutable |
| `project_creative_settings` | project_id PK/FK, default_mode, active_profile_revision_id; FK scope proyek, default mode offline |
| `locations` | id, project_id FK, stable_key, active_revision_id; UNIQUE(project_id,stable_key) |
| `location_revisions` | id, location_id FK, revision_no, content_json, content_hash, created_at; UNIQUE(location_id,revision_no), immutable; asset scope divalidasi |
| `story_templates` | id, project_id FK nullable hanya untuk preset terkurasi, template_key, active_revision_id; unique key dalam scope (indeks parsial untuk preset global) |
| `story_template_revisions` | id, template_id FK, revision_no, schema_version, rules_json, content_hash, created_at; UNIQUE(template_id,revision_no), immutable |

Template tabel dibuat saat dukungan template editable/versioned diperlukan;
fixture terkurasi read-only cukup untuk validasi generator awal. Simpan scene,
shot, dialog, relationship dan world state dalam JSON revisi yang divalidasi;
tidak normalisasi menjadi puluhan tabel sebelum kebutuhan query muncul.
Semua pointer aktif wajib FK scope dan update optimistik; relasi global vs
proyek diuji. Revisi parent lebih tua dan satu scope, proof hash, constraints
dan trigger immutable. Satu tugas kreatif Pending/Processing global memakai
partial UNIQUE index. Untuk tugas offline/model null, CHECK mode/kind dan
service validation mencegah send eksternal. `ai_usage` terkait tugas online
secara unik dan transaksi reservasi dijaga. Lock/transaction tidak ditahan
selama HTTP atau render.

Tahap media/produksi kemudian menambah tabel hanya jika diperlukan:

| Tabel usulan | Kebutuhan |
|---|---|
| `asset_metadata_revisions` | asset_id FK, revision_no, roles, licence/provenance, metadata_json, hash; versi metadata reusable, byte asset tetap |
| `voice_profile_revisions` | project_id FK, voice_key, revision_no, provider/model reference atau local preset, parameter/alignment capability, hash; tanpa secret |
| `production_plan_revisions` | episode_id, approval_id FK, plan_json, plan_hash, media bindings/audio/timeline, revision_no, created_at; snapshot immutable sebelum enqueue |
| `job_segments` | job_id FK, ordinal, shot/segmen ID, frame range, input_hash, status, attempt/progress, artifact reference, output_hash, reused_from reference, safe_error; unique job/ordinal, progress bounded |

Finalisasi DDL berdasarkan fixture/validator dan tahap yang disetujui, bukan
membuat seluruh tabel sekarang. Job segment status mutable secara terbatas,
manifest snapshot immutable; Completed proof append-only. Artefak berada di
direktori job existing. Media persiapan yang dipakai ulang memakai katalog
aset dan manifest, bukan file tersembunyi di storage kedua.

### 9.1. Jalur migrasi dan backup

1. Kandidat baru mode privat, salinan source Tahap 6, runtime/cache existing
   read-only, salinan data dari backup terverifikasi ke target baru. Jangan
   menyalin DB WAL aktif dengan `cp` saja. Backup production baru, jika perlu,
   membutuhkan izin maintenance terpisah; audit ini tidak membuatnya.
2. Offline, lock worker/upload/maintenance, pastikan tidak ada tugas/job
   Pending/Processing atau child yang hidup. Verifikasi version/schema,
   integrity/FK, ID, config_json, hash aset dan artefak historis. Simpan manifest
   pembuktian awal, tanpa menyalin key provider ke bundle.
3. Setelah revisi Stage 4 disetujui, migrasi 0 -> 1 aditif (`PRAGMA user_version`
   di transaksi yang sama) untuk fondasi kreatif/profil. `schema.sql` lama
   dipertahankan byte-identik sebagai basis pembaca v0; migrasi tambahan
   memiliki SQL eksplisit, bukan auto-migration startup.
4. Startup dan launcher membaca versi eksplisit; schema tidak dikenal atau
   belum dimigrasi menolak fitur baru sebelum write. CLI migrate idempotent
   pada target versi benar, menolak perubahan parsial/unknown. Rollback jika
   transaksi gagal. Tidak mengubah data existing dan tidak rewrite timestamp.
5. Ekspansi media dan produksi dapat memakai versi berikutnya 2/3 berdasarkan
   checkpoint nyata. Tipe video baru memerlukan rebuild tabel `assets`
   terkontrol karena CHECK existing, mempertahankan seluruh kolom lama, ID,
   sequence, FK, indexes, trigger, bytes, path dan batas format lama. Uji
   transaksi, FK dan exact row equality; jangan menggunakan `writable_schema`
   atau menonaktifkan pemeriksaan tanpa rekonsiliasi lengkap. Jalankan pada
   salinan offline saja. Jika belum perlu tipe baru, jangan rebuild tabel.
6. Backup format data-1 tetap untuk v0, data-2 usulan untuk v1 (fondasi).
   Versi backup berikut untuk ekspansi schema/kontrak harus eksplisit dengan
   validator terdaftar, allowlist table/path, schema+version+manifest, snapshot
   per pipeline, approval/creative JSON dan artefak segmen; jangan melonggarkan
   validator lama menjadi terima sembarang schema. Pembaca baru membaca v1
   bundle lama dan seluruh versi yang resmi didukung. Restore ke target baru,
   baru migrasi jika diminta. Restore tidak terkoneksi provider otomatis.
7. Uji backup/restore roundtrip, kegagalan/crash, disk penuh, format/versi asing,
   file hilang, hash salah, FK, dan snapshot historis. Rollback setelah commit
   melalui restore backup versi sebelumnya ke target baru, bukan downgrade
   destruktif. Pertahankan kandidat gagal dan bukti.

Bundle legacy memuat session key plaintext. Transfer hanya melalui media
terpercaya atau volume terenkripsi. API key provider, store credential,
cache/model lokal bukan bagian dari backup data; restore meminta provisioning
ulang dan uji koneksi bila online diperlukan. Tidak mengganti session key atau
menghapus konfigurasi historis tanpa izin.

## 10. Daftar file rencana (belum dibuat/diubah)

Semua path relatif berikut berada di root **kandidat baru yang belum dibuat**;
basis salinan absolut adalah `/var/www/Project/testing/ai-creator-stage3b-phase6/source`.
Tidak menulis implementasi ke production atau workspace Tahap 5–6. Nama
file bersifat usulan, digabung bila fungsi sederhana tidak membutuhkan modul.

| Tahap | File baru minimum yang direncanakan | Peran |
|---|---|---|
| B/E | `stage4/__init__.py`, `routes.py`, `service.py`, `validation.py`, `creative.schema.json`, `migrate.py`, `migrations/001_creative.sql` (seluruhnya di `stage4/`) | Editor, profil, draft, approval, kontrak/migrasi dari rencana Stage 4 yang diselaraskan |
| B/E | `stage4/test_creative.py`, `stage4/test_migration.py`, `templates/creative/*.html`, `static/js/creative.js` | Fixture, pengujian, tampilan server-rendered |
| C | `stage4/offline.py`, `stage4/templates_data/*.json`, `stage4/tasks.py`, `stage4/test_offline.py`, `stage4/test_tasks.py` | Generator aturan dan fixture; task worker tanpa jaringan |
| D | `stage4/provider.py`, `stage4/secrets.py`, `stage4/test_provider.py` | Adapter teks, secret, anggaran dan uji mock |
| F | `production/audio.py`, `production/planner.py`, `production/validation.py`, `production/production.schema.json`, `production/test_plan.py` | Media preparation, binding dan timeline; adapter TTS hanya bila dipilih |
| F/G | `production/runner.py`, `production/render_blender.py`, `production/test_runner.py`, migrasi media/produksi bernomor berikutnya | Runner baru, render shot, manifest/progres/recovery; fungsi FFmpeg dalam runner sampai butuh pemisahan |
| Tiap checkpoint | `stage4/REPORT.md` atau `production/REPORT.md`, evidence di root workspace kandidat | Hasil dan batas acceptance teruji |

| Existing yang mungkin berubah pada kandidat | Alasan dan batas |
|---|---|
| `app.py`, `database.py`, `worker.py` | Registrasi UI, gate schema, dispatch tugas kreatif/produksi baru tanpa merusak FIFO dan retry historis |
| `stage3b/runtime.py` | Dispatch allowlist runner, environment tanpa secret, deadline/proses anak yang sesuai |
| `stage3b/launcher_linux.py`, `stage3b/backup.py`, `stage3b/LAUNCHER.md`, `stage3b/BACKUP.md` | Readiness per kemampuan, drain, validator backup baru, dokumentasi |
| `templates/base.html`, `dashboard.html`, `project.html`, `episode.html`, `job.html`, `environment.html`, `static/css/style.css`, `static/js/monitor.js` (template di `templates/`) | Navigasi, profil, mode, editor/status segmen, UI WIB |
| `assets.py`, `stage3/validation.py`, `templates/assets.html`, `templates/asset.html` | Hanya saat dukungan media baru dibutuhkan; batas existing tetap untuk aset lama |
| `stage3b/test_backup.py`, `stage3b/test_launcher.py`, `stage3b/test_runtime.py`, test existing lainnya | Tambah fixture kontrak dan regresi; jangan mengubah expected lama agar kegagalan terlihat lulus |

Stage 1, snapshot `stage2-1`, runner lama, schema v0, dependency pin, manifest
runtime dan data historis tidak diubah hanya demi visi universal. H (browser
editor) belum diberi daftar implementasi; perlu kebutuhan UX dan proof of
concept tersendiri. Three.js/Babylon.js bukan dependency yang telah disetujui.

## 11. Roadmap, kompleksitas dan ketergantungan

Urutan teknis yang diusulkan: A -> B bersama bagian dasar E -> C -> D -> sisa
E -> F -> G. Profil konten dasar diperlukan sebelum generator, bukan setelah
integrasi online. H terpisah/opsional. Setiap checkpoint kandidat dimulai
setelah izin, migrasi dan regresi diselesaikan sebelum checkpoint berikut.
Hari kerja merupakan estimasi kasar untuk satu pengembang, tidak termasuk
review pengguna, aset artistik, waktu render panjang, persetujuan provider,
uji OS native dan perbaikan yang belum diketahui. Tidak menjanjikan tanggal.

| Tahap | Hasil / batas | Kompleksitas | Dependensi | Estimasi hari kerja |
|---|---|---|---|---|
| A Audit dan Arsitektur | Dokumen ini, pilihan baseline dan keputusan terbuka | Sedang | Bukti Tahap 5/6 | Audit statis ini selesai; review 1–2 |
| B Creative Engine Foundation | Kontrak universal, migrasi v1, backup, editor, serial, approval | Tinggi | Persetujuan revisi Stage 4, kandidat dan data salinan | 5–8 |
| C Offline Studio | Template, dialog, aturan scene/shot, variasi, Next Episode dan uji no-network | Tinggi | B + profil dasar E | 4–7 |
| D Online AI Integration | Provider teks, sekret, task, anggaran, validasi, mock; real opsional | Tinggi | B/C kontrak lolos; izin tambahan untuk provider nyata | 4–7 |
| E Content Profiles | Profil dasar saat B; perluasan preset, validasi capability, lokasi | Sedang | B; uji lintas C/D | 2–4 |
| F Audio dan Asset Expansion | Audio upload/mix, binding, slideshow pendek end-to-end; ekspansi aset/TTS jika disetujui | Tinggi | B–E, runtime/media lokal dan renderer readiness | 8–15 |
| G Long Video Production | 3D terkurasi, multi-scene/shot, segmen, retry/recovery, concat, benchmark bertahap | Sangat tinggi | F; kapasitas disk, waktu, rig/aset, kontrak backup baru | 12–25 |
| H Browser Creative Editor | Review/prototype editor visual; renderer tetap sesuai tipe produksi | Sangat tinggi | G, kebutuhan UX, evaluasi dependency dan keamanan | 10–20+ (opsional, perlu rencana baru) |

B–E sekitar 15–26 hari kerja untuk fondasi kreatif online/offline (revisi
estimasi Stage 4 lama, bukan tambahan proyek tersendiri). B–G sekitar 35–66
hari kerja untuk cakupan awal yang terukur; bukan estimasi pembuatan semua
genre, TTS berkualitas produksi, film panjang atau rig universal. TTS provider/
local AI, produksi 2D kompleks, lip-sync, image/video/music generation,
library global, dukungan Windows dan film >60 menit membutuhkan scope/benchmark
tambahan; jangan diasumsikan termasuk angka tersebut.

Gate: B memerlukan kontrak dan migration/restore; C wajib validasi variasi
offline dan no-egress; D wajib mock, security dan anggaran; E membuktikan
profil berbeda tanpa core hardcode; F wajib video lokal pendek; G wajib
multi-shot, recovery dan regresi. H tidak dimulai otomatis. Kegagalan gate
lama tetap blocker release yang relevan, walaupun checkpoint baru Linux lulus.

## 12. Strategi pengujian dan acceptance jangka panjang

Semua pengujian di kandidat baru, runtime dan artefak terisolasi. Tidak
menjalankan regresi/VM/provider sekarang. Tahap fondasi menguji kontrak dan
editor; hanya F/G yang boleh mengklaim video cerita nyata. Gunakan unittest/
script assert-based existing dan Flask test client, mock provider lokal,
fixture terkurasi dengan provenance. Validator runtime menggunakan exception,
bukan assertion yang dapat dinonaktifkan. Test browser native terpisah dari
Node VM atau test client. Bukti: exit code, log, manifest, SHA-256, ffprobe,
decode, hasil resource, kegagalan yang dipertahankan.

| ID | Kriteria wajib | Gate |
|---|---|---|
| U01 | Isolasi source/data/runtime/proses, checksum Stage 1 dan snapshot/artefak historis sebelum/sesudah | Semua |
| U02 | Migrasi aditif dan restore v0/v1, FK, integrity, exact old row/file equality, versi asing/failed migration ditolak | B |
| U03 | Kedua mode/manual memakai schema dan validator bersama; duplicate key, size, type, scope, revision malformed ditolak | B–D |
| U04 | Edit, partial regeneration, optimistic conflict, nonce, draft usang tidak menimpa versi terbaru; approval immutable | B–D |
| U05 | Offline menghasilkan minimal tiga variasi sah dari template multiopsi, dengan perubahan konflik/penyelesaian/scene atau dialog bermakna; seed sama reproduksibel; kombinasi mustahil gagal aman | C |
| U06 | Offline generator, editor, retry, error dan produksi lokal berjalan dengan jaringan eksternal diblokir; tanpa DNS/API, auto-download, CDN atau fallback | C dan F/G |
| U07 | Online mock hasil valid, error HTTP/timeout/JSON, response cap, provider/model mismatch, key rotation, SSRF/rebinding, TLS | D |
| U08 | Secret tidak muncul frontend/log/bundle/media child; CSRF/XSS/path injection/prompt tidak menjadi eksekusi | B–G |
| U09 | Anggaran nol, atomic reservation, usage unknown, retry manual, satu task aktif, tanpa charge untuk offline; mock biaya | D |
| U10 | Next Episode online/offline memakai sejarah resmi tiga episode; penggantian approval mencabut rantai terdampak dan menjaga riwayat | B–D |
| U11 | Profil minimal kendaraan/petualangan vs edukasi atau horor non-kendaraan, style/genre/durasi independen, data tersimpan tanpa perubahan core/renderer | E |
| U12 | Referensi karakter/lokasi/aset, reuse scope, hash, format/kuota, model struktural bukan rig siap; import lintas proyek tidak akses sumber tanpa izin | B/E/F |
| U13 | Video narasi lokal 15–60 detik (bukan diagnostik kubus), audio upload, dua mode menghasilkan snapshot produksi dari kreatif yang setara | F |
| U14 | Jobs lama retry `stage2-1` identik, queue/worker lock/stop/recovery tidak menandai Completed palsu; dispatch versi asing ditolak | F/G |
| U15 | Multi-scene, minimal dua shot/adegan, output FFmpeg dan 3D terkurasi, frame count dari sampel, delta A/V <=1 frame, cue lintas batas | G |
| U16 | Gangguan render satu segmen, partial file, stale hash, disk penuh, restart/retry ke job baru; reuse hanya segmen yang lolos bukti | G |
| U17 | Benchmark 1–5 menit lalu 15 dan 60+ menit sesuai izin/perangkat; progres monotonic, budget, timeout, stream decode, tidak drift atau OOM | G bertahap |
| U18 | Backup/restore data kreatif+produksi berversi; manifest/approval/segmen, hasil lama, session key dipertahankan; key provider dikecualikan | B/F/G |
| U19 | Regresi Stage 1 CPU/CUDA, Stage 2 job, Stage 3 asset, Stage 3B managed/legacy/launcher/timezone; readiness, drain, batas portability dicatat | Semua |
| U20 | Browser native, a11y, mode jelas, provider/model/biaya/asal revisi serta readiness ditampilkan; UI UTC/WIB benar | B–G |
| U21 | Pengujian provider nyata hanya jika izin, plafon, model, URL, harga dan key tersedia; tanpa itu NOT RUN | D opsional |
| U22 | Local AI/TTS dan backend render tambahan lulus uji OS/resource/no-egress/lisensi jika dipilih; jika belum, NOT SUPPORTED/NOT RUN | Tahap opsional terkait |

U01–U22 melengkapi C01–C20 pada dokumen Stage 4, tidak menghapus gate keamanan
atau regresi lama. U13–U17 tidak berlaku sebagai klaim lulus fondasi kreatif.
Kriteria keberhasilan jangka panjang: kedua mode menghasilkan naskah valid,
pengguna dapat mengedit, persetujuan dan produksi menggunakan kontrak bersama;
genre baru melalui profil/template tanpa merombak core; karakter/aset reusable;
video pendek serta panjang terbukti dengan bukti sinkronisasi/pemulihan; data
historis aman. Dukungan platform/renderer/kategori dicatat per matriks hasil,
bukan klaim universal tanpa pengujian.

## 13. Risiko dan mitigasi

| Risiko | Mitigasi / keputusan |
|---|---|
| Scope membesar dari GPT ke studio lengkap | Fondasi kreatif tetap milestone tersendiri, offline-first, vertical slice media/produksi setelah izin |
| Scene uji dianggap renderer universal | Versi runner baru, uji video cerita nyata, jaga Stage 1 dan runner lama |
| Template repetitif atau gagal pada kanon | Slot dan aturan bervariasi, seed, prasyarat/efek, percobaan terbatas, edit manual |
| Halusinasi/sumber fakta dan bias | Review manusia, referensi lokal, validasi struktur bukan jaminan kebenaran |
| Provider lock-in, biaya atau kebocoran data | Adapter layanan kecil, budget nol, consent, secret terikat URL, mode offline tanpa fallback |
| GPU/RAM/disk tidak cukup, render lama | Serial, benchmark per shot, admission, staging dan segment recovery, tidak hapus evidence |
| Rig/format/aset tidak siap | Capability match, import aman, metadata lisensi, readiness terpisah |
| Drift audio, AAC gap, shot rounding | Audio master, interval kumulatif integer, mux sekali, full decode/cue |
| Revisi serial dan job lama tidak konsisten | Immutable snapshots, revocation historis atomik, no overwrite |
| Backup lama ditolak atau schema berubah parsial | Migrasi offline berversi, validator per schema/pipeline, restore ke target baru |
| Launcher Linux disangka lintas platform | PARTIAL PASS, gerbang Windows/clean Linux eksplisit, runtime candidate tidak otomatis disetujui |
| Browser editor dan local AI menambah dependency | Tunda sampai manfaat terbukti dan izin/supply-chain review selesai |

## 14. Keputusan yang memerlukan persetujuan

1. Visi universal ini sebagai arah jangka panjang, dan revisi `STAGE4_PLAN.md`
   menjadi fondasi kreatif bersama dengan Offline Studio lebih dahulu.
2. Satu kontrak `studio-creative-1` diperluas sebelum release, metadata profil,
   template, lokasi, shot dan provenance; tidak membuat dua engine produksi.
3. Kandidat baru dari Tahap 6 (Linux terbatas), migrasi v1/backup v2; perluasan
   schema/format berikutnya hanya saat diperlukan. Tidak aktivasi production.
4. Genre/template offline awal, kemampuan media yang akan dibuktikan, batas
   durasi dan render profile awal. Saran: dua profil berbeda, contoh edukasi
   dan petualangan; audio upload, slideshow dulu, lalu 3D terkurasi.
5. Provider teks nyata/model/Base URL/tarif/budget/test opt-in. TTS, local AI,
   image/video/music/SFX provider, aset berbayar atau dependency baru punya
   izin terpisah. Review keamanan dan lisensi sebelum distribusi.
6. Tahap F/G, akses GPU, benchmark video panjang, dukungan format media baru
   dan policy artefak; H browser editor serta portability release terpisah.

Persetujuan dokumen arsitektur tidak menjadi izin otomatis menjalankan tahap
A–H, migrasi production, membayar layanan, setup runtime, download model/aset,
mengambil kredensial, deployment publik atau mengaktifkan production. Jangan
menghapus database, session key, aset, output, backup, cache, workspace atau
bukti. Jangan resume VM Windows atau ulang run Stage 3B tanpa izin. Stage 1
hanya boleh diubah dengan persetujuan khusus.

## 15. Checkpoint audit dan verifikasi dokumen

- Audit source terhadap root di §2.1, pembacaan laporan Tahap 5/6, pemeriksaan
  checksum baseline Stage 1 pada production/Tahap 6, resource dan proses telah
  dilakukan. Bukti historis diberi label pada §2.4; bukan regresi baru.
- Fingerprint awal pohon file reguler (SHA-256 hash atas daftar `sha256sum`
  terurut; mengecualikan `.venv`, `data`, `__pycache__`, dan dokumen universal):
  production `edef4e2c971e391de114fb558e1af8f1ee5c58f9170e786f5bd933ca57aaf27b`,
  Tahap 5 source `b246929210ace9bd082cdcd6884c3808eb339710494459460e162e4fe71d76bb`,
  Tahap 6 source `348dfd99623ec394b1f556d768bb2b76933dd31bf6bb6f97111d38b562aeed65`.
  Ketiga fingerprint sesudah penulisan identik dengan nilai awal. Ini batas
  pembuktian source, bukan seluruh filesystem, DB aktif, atau cache.
- Satu-satunya penulisan yang diizinkan untuk audit ini:
  `/var/www/Project/testing/ai-creator-studio/UNIVERSAL_CREATIVE_ENGINE_PLAN.md`.
  Pemeriksaan struktur Markdown, empat contoh JSON, urutan 15 bagian, U01–U22
  dan istilah wajib lulus. Checksum Stage 1 production/Tahap 6 tetap lulus;
  PID/start-time worker/Flask tetap sama, port 5000 listening. Tidak ada source
  implementasi, migrasi, fixture, pengujian render/API atau workspace baru.

**Kesimpulan:** audit membuktikan fondasi untuk orkestrasi dan pengelolaan
data dapat digunakan kembali; mesin kreatif dan produksi cerita universal
belum tersedia. Rencana ini layak dilanjutkan secara bertahap, dengan ruang
lingkup fondasi kreatif dipisahkan dari produksi dinamis dan video panjang.

**STOP — IMPLEMENTASI MENUNGGU PERSETUJUAN EKSPLISIT PENGGUNA.**