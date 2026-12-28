# Early Video Production Plan

## AI Creator Studio — Video cerita pertama sebelum Universal Creative Engine lengkap

Tanggal: 22 Desember 2026. Status: **USULAN, menunggu persetujuan implementasi terpisah.**

Dokumen pendamping, bukan pengganti `STAGE4_PLAN.md` dan `UNIVERSAL_CREATIVE_ENGINE_PLAN.md`. Kedua rencana tetap berlaku sampai perubahan urutan/lingkup disetujui. Tidak ada perubahan kontrak yang sudah dirilis, implementasi kode, migrasi, instalasi, download, request AI, aktivasi layanan atau render baru dalam pekerjaan perencanaan ini.

## 1. Keputusan utama dan definisi keberhasilan

**Rekomendasi: susun ulang sebagian roadmap. Mulai fondasi kontrak Stage 4 B dan jalur produksi 3D kecil secara paralel; jangan menunggu B–E lengkap.** Video pertama ditargetkan pada Milestone 3 (M3), bukan M6 atau akhir H. M6 adalah integrasi produksi cerita reusable dengan aplikasi, bukan kesempatan pertama melihat video.

| Hasil | Target | Makna |
|---|---|---|
| M1 | MP4 karakter 3D bergerak 5–8 detik | Bukti karakter/animasi, bukan video cerita lengkap |
| M3 | Cerita 15–30 detik, tiga adegan, karakter bergerak, kamera cut dan narasi aktual | Video cerita pertama, dari runner kandidat terisolasi |
| M6 | Cerita 15–30 detik dari paket kreatif yang disetujui, multi-karakter, dialog dan job aplikasi | Jalur produksi reusable dan terintegrasi, dengan retry/restore |

Video cerita berarti penonton dapat mengenali tokoh, memahami tujuan, melihat konflik dan penyelesaian, serta mendengar audio yang sesuai. Bukan kubus bergerak, test tone, slideshow yang dilabel animasi 3D, atau potongan video stok. Keberhasilan teknis MP4 saja belum cukup; review manusia atas cerita, visual dan audio wajib.

MVP membatasi karakter kartun mekanis, lingkungan sederhana dan aksi terkurasi. Universal berarti kontrak dan mesin dapat dipakai ulang dengan konfigurasi berbeda, bukan sudah mendukung semua rig, genre, gaya atau instruksi bebas. Kualitas film sinematik/animasi humanoid alami tidak dijanjikan. Tidak ada target produksi publik pada checkpoint ini.

## 2. Audit aktual Stage 1–3B

### 2.1. Metode, lokasi, dan tingkat bukti

Audit read-only membandingkan source, laporan, log pengujian dan artefak existing. Tidak menjalankan suite aplikasi, launcher, Blender render, migrasi atau membuka SQLite WAL. Satu pemeriksaan ffprobe `-count_frames` terhadap MP4 existing dilakukan untuk mengonfirmasi stream langsung. Pemeriksaan itu bukan render baru atau uji playback fisik.

Root acuan absolut:

| Nama | Lokasi |
|---|---|
| P (production legacy) | `/var/www/Project/testing/ai-creator-studio` |
| N (Tahap 5) | `/var/www/Project/testing/ai-creator-stage3b-phase5.Rp0CCi` |
| E (Tahap 6) | `/var/www/Project/testing/ai-creator-stage3b-phase6` |
| S (source dasar kandidat) | `/var/www/Project/testing/ai-creator-stage3b-phase6/source` |
| Runtime managed existing | `/var/www/Project/testing/ai-creator-stage3b-phase2.W6vYzE/workspace/runtime/3.14.4-4.5.18-8.0.1-i7jptgk7` |

Semua referensi `S/...`, `E/...`, `P/...` dalam audit menunjuk ke root absolut di tabel. Nama file rancangan nanti relatif terhadap root kandidat baru yang belum dibuat, bukan direktori existing.

- **TERBUKTI HISTORIS**: ada log/artefak pengujian yang dibaca sekarang; tidak berarti suite dijalankan ulang hari ini.
- **SOURCE**: perilaku ditemukan pada kode; untuk hal tanpa bukti runtime, jangan mengklaim PASS.
- **LAPORAN**: catatan historis yang belum seluruhnya diperiksa ulang.
- **USULAN / NOT TESTED**: belum ada bukti implementasi/tes fitur tersebut di source yang diaudit.

### 2.2. Kemampuan tersedia

| Tahap | Yang telah tersedia dan terbukti | Batas aktual, bukan kemampuan yang diasumsikan |
|---|---|---|
| Stage 1 | Python memanggil Blender headless, Cycles CPU/CUDA, keyframe lokasi kubus, kamera ortografis, area light, WAV sintetis, PNG, FFmpeg H.264/AAC dan validasi cue | Hanya satu kubus, kamera tetap, tiga lompatan, 2,05 detik audio. Belum karakter, rig, model import produksi, aktivitas umum, multi-shot, dialog atau cerita |
| Stage 2 | Flask/Jinja2 localhost, CRUD proyek/episode, SQLite WAL/FK, job snapshot immutable, antrean FIFO, worker lock, progress/polling, output per job, retry baru, recovery dan streaming MP4 | Runner menerima `stage2-1` saja, konfigurasi sama persis dengan snapshot CPU/CUDA. Tidak menerima cerita, pilihan aset, durasi bebas atau kamera dinamis |
| Stage 3/3A | Galeri shared/episode, upload gambar/audio/model, scope FK, hash, preview gambar, rename, download, batas ukuran, kuota, atomic publish dan deteksi orphan. Aktivasi aditif Stage 3A dan perbaikan navigasi dilaporkan sukses | Audio yang di-upload belum dihubungkan ke job. BLEND/GLB/GLTF hanya divalidasi struktur. Tidak ada preview render model, evaluasi skeleton, retarget, lisensi terverifikasi atau jaminan import aman |
| Stage 3B Tahap 6 | Adapter runtime Linux legacy/managed, verifikasi receipt/inventory, lifecycle/lock turunannya, probe CPU/CUDA, backup/restore, retry histori, UTC DB/API dan WIB UI/log | Managed dibatasi kandidat tes, readiness/backup masih khusus schema v0 dan `stage2-1`. Belum ada jalur produksi cerita atau kesiapan Windows native |

### 2.3. Jejak source yang menentukan keputusan

| File dan bagian (S) | Temuan SOURCE | Pemakaian ulang / perubahan yang dibutuhkan kelak |
|---|---|---|
| `stage1/scene.py:45–81` | Mesh cube/plane, keyframe lokasi, kamera dan light tunggal | Pertahankan baseline; pola keyframe dan render jadi referensi, bukan ubah scene lama |
| `stage2/production_runner.py:21–50,126–155` | Render 1280×720, 24 FPS, 8 samples, WAV sintetis mono 48 kHz, `config != snapshot(device)` ditolak. Validasi cue spesifik kubus | Runner terpisah; reuse prinsip audio-first, frame count, full decode dan output, bukan `check_cues` warna kubus sebagai tes karakter |
| `schema.sql:16–37,42–74`, `database.py` | `jobs` sudah memiliki config JSON, CPU/CUDA, status, FK dan trigger immutable; `assets` identitas immutable; startup menjalankan schema v0 | Tidak butuh tabel job kedua. Jangan memasukkan job baru sebelum versi pipeline didukung end-to-end. Migrasi Stage 4 tetap eksplisit |
| `worker.py:20–54,56–93,113–126` | FIFO, satu lock per DATA, timeout global 1.200 s, PNG root dihitung untuk progress, recovery Processing menjadi Failed | Dispatch per versi, progress segmen tervalidasi dan deadline terikat snapshot baru. Perilaku lama tidak diubah |
| `stage3/validation.py`, `assets.py` | Validator media nyata; model struktural. Audio WAV PCM/MP3 maksimal 100 MiB dan 1.800 s; image 20 MiB, BLEND/GLB 250 MiB, GLTF embedded 50 MiB. Kuota aset 10 GiB/reserve 5 GiB | Reuse scope, format, storage, staging dan hash. Tambah gerbang readiness produksi, bukan memperlonggar upload atau menganggap semua aset render-ready |
| `stage3b/runtime.py:46–119,127–176` | Runner di-hardcode ke Stage 2, `start_new_session`, FD lock diwariskan, process group termination. Environment menyalin environment parent | Perlu dispatcher allowlist, environment media tanpa secret, HOME/TMP/cache khusus kandidat dan pembatasan subprocess |
| `stage3b/backup.py:109–174` | Schema exact v0, `snapshot(device)` exact, Completed wajib `test_scene.blend`, `frames/NNNN.png` dan artefak uji | Validator berversi wajib sebelum job cerita disimpan. Jangan menyamarkan job cerita sebagai Stage 2 agar backup lolos |
| `stage3b/launcher_linux.py:137–158,177–212,317–333` | Readiness schema v0/snapshot lama dan lifecycle drain; probe media untuk jalur lama | Gate versi DB, capability produksi, backup dan drain lintas job/tugas. Probe lama tetap relevan, tidak cukup untuk model/rig |
| `app.py:135–146,159–209`, `templates/job.html` | Retry mengubah device di config baru; UI hasil/cue/log spesifik pipeline, video hanya Completed | Retry berbasis versi; render profile alternatif harus divalidasi ulang; label pipeline/hasil berbeda, route MP4 existing dapat dipakai kembali |

### 2.4. Bukti yang diperiksa

| Evidence existing | Hasil yang ditemukan | Arti dan keterbatasan |
|---|---|---|
| `S/stage1/REPORT.md`, `S/stage1/runs/test-0hp3hedr/result.json` dan `result.mp4` dalam run yang sama | 50 frame, render CUDA 25,515 s, AAC 2,05 s, video 2,083333 s. ffprobe sekarang mengonfirmasi H.264 1280×720 24 FPS, AAC mono 48 kHz, 50 frame dan durasi tersebut | MP4 diagnostik benar-benar ada. Selisih A/V 33,333 ms; cue historis maksimum 1,375 ms, bukan bukti lip-sync karakter |
| `E/regression/{legacy,managed}/status.log`, `E/regression/driver.log`, `E/regression/{legacy,managed}/stage2.log` | Stage 1 CPU/CUDA, Stage 2, Stage 3 PASS pada kedua runtime; driver exit=0 keduanya. Render Stage 2 legacy CUDA 24,065 s / CPU 53,417 s; managed CUDA 25,511 s / CPU 54,728 s; masing-masing 50 frame | Bukti produksi lokal, FIFO, lock, shutdown/crash recovery, retry, immutable snapshot dan range/download. Tidak ada benchmark karakter |
| `E/regression/{legacy,managed}/stage3.log`, `S/stage3/REPORT.md`, `S/stage3/test_stage3.py:111–115` | `ALL STAGE3 CHECKS PASSED` kedua runtime; fixture model GLTF/GLB kecil dan BLEND dari Stage 1, negative external URI diuji | Bukti upload/validasi/publikasi. Bukan bukti model produksi bertekstur, rigged atau animasi siap |
| `S/stage3/ACTIVATION_REPORT.md` | MIGRATION PASS dan ACTIVATION VERIFICATION PASS, 21 Desember; smoke awal gagal navigasi job lalu diperbaiki; Job #1 playback/full decode dan 66 artefak identik dilaporkan | Stage 3A memang telah diaktifkan secara historis, berbeda dari kandidat Tahap 6. Tidak mengulang smoke production saat ini |
| `E/regression/launcher-tests.log`, `backup-cli-restore.log`, `history-smoke.log`, `model-smoke.log` (tiga log terakhir di direktori regression yang sama) | Lifecycle/duplicate/drain/crash PASS; restore 25 aset/117 file; retry historis job 9 Completed; model restore smoke 32 aset | Restore v0, retry diagnostik dan penyajian aset terbukti. Model smoke bukan import atau render 32 karakter |
| `E/regression/timezone-release-managed.log`, `actual-job-api-managed.log`, `E/REPORT.md` | UTC API, WIB HTML/log, NULL/invalid dan missing IANA PASS; 8 row Completed/Failed asli dipertahankan | Pertahankan representasi waktu serta row lama; waktu media selalu relatif, bukan WIB |
| `E/final-integrity-verified.log`, `E/regression/final-status.log` | Log checkpoint menyatakan hash production/Tahap 5 lama identik dan kandidat berhenti. Tahap 5 memiliki tambahan dua sidecar dari audit sebelumnya | Bukti historis, jangan menghapus sidecar untuk memperbaiki inventaris |

Stage 3B masih **PARTIAL PASS** untuk portability: Windows native, clean Linux, browser native Tahap 6, fresh setup/repair end-to-end, CPU-only admission launcher, crash launcher saat setup/probe dan stop saat upload aktif belum terbukti lengkap. B16/B20 terbuka dan B22 NOT PERFORMED; manifest tetap `CANDIDATES_NOT_APPROVED_FOR_INSTALLATION`. Tidak diselesaikan diam-diam oleh MVP produksi.

### 2.5. Kondisi sekarang dan gap

Pemeriksaan hash Stage 1 dan daftar file exact pada P dan S lulus. Fingerprint metode historis ketiga source cocok dengan §15.3 Stage 4 (lihat §10). Runtime historis Python 3.14.4, Blender 4.5.18 LTS (Python internal 3.11.15), FFmpeg 8.0.1; RTX 3050 6 GiB. `df` saat audit: 433 GiB tersedia pada filesystem workspace; `free`: RAM 15 GiB, sekitar 7,8 GiB available. Angka dinamis, bukan jatah produksi. Tidak ada benchmark readiness hardware baru atau pemeriksaan GPU saat ini.

Observasi `ss -ltn` untuk port 5000/15006 saat audit tidak menampilkan listener; filter proses app/worker/render juga tidak menampilkan kecocokan. Berbeda dari laporan historis port 5000 aktif. Tidak menyimpulkan layanan benar-benar mati pada seluruh namespace/host, tidak melakukan HTTP probe/restart, dan tidak memakai port itu tanpa pemeriksaan ulang serta izin.

Yang belum ditemukan sebagai kemampuan operasional pada S:

- Creative Contract, generator offline, provider AI teks/gambar, approval/continuity kreatif dan compiler produksi Stage 4 (semua masih rancangan).
- Karakter produksi reusable, rig/clip teruji, animasi aksi umum, multi-object interaction, kamera per shot, import model produksi yang aman, ekspresi dan lip-sync.
- Binding audio pengguna, master audio multi-track, shot planner, segmen, render cerita multi-scene dan validasi cue cerita.
- Dispatcher `studio-production-1`, kebijakan retry produksi cerita, backup/restore kontrak baru dan readiness capability baru.

Tidak mengasumsikan aset karakter atau audio dialog sesuai cerita tersedia hanya karena ada galeri/backup. Perlu membuat aset lokal yang disetujui atau menggunakan aset pengguna dengan hak jelas setelah izin. Tidak mencari atau membuka media pribadi di luar fixture audit.

## 3. Jalur terpendek ke video cerita pertama

### 3.1. Cerita MVP: "Roki Mengembalikan Benih"

Pilih karakter robot kartun beroda dengan badan, kepala berputar, mata, lengan sendi mekanis dan roda terlihat. Mesh low-poly dari primitive Blender, hierarki parent dan pivot sendi; satu karakter utuh dengan siluet/warna tetap. Bukan kubus tunggal dan bukan humanoid dengan skinning. Gerak roda mengikuti jarak, root bergerak, lengan meraih, kepala menoleh. Buat lewat builder/preset kode terpercaya satu kali, bukan script baru tiap cerita. Tidak membutuhkan download rig/Mixamo, model AI, physics solver, motion capture atau bone retargeting.

Lokasi sederhana: jalan taman, benih terjatuh, petak kebun. Gunakan prop kecil dan material flat, pencahayaan konsisten. Rekam narasi Indonesia oleh pengguna/pengisi suara berizin, lewat alat yang sudah tersedia di luar engine; file WAV/MP3 lokal masuk workflow setelah persetujuan. Jika rekaman belum tersedia, M1 dapat menggunakan efek suara lokal sah, tetapi penerimaan M3 menunggu narasi aktual. Audio sintetis diagnostik hanya fixture teknis, tidak memenuhi cerita akhir.

| Scene/shot | Beat cerita | Aktivitas nyata karakter | Kamera | Audio target ilustratif (bukan durasi final) |
|---|---|---|---|---|
| s1/sh1 | Pembukaan di jalan taman; Roki melihat benih jatuh | `move_to`, `look_at`, berhenti, kepala menoleh | wide/establishing | "Roki melihat benih tertinggal di jalan." ~6 s termasuk jeda |
| s2/sh2 | Konflik kecil: benih perlu dibawa ke kebun | `reach`, `pick_up`, `turn_to`, berpegangan pada prop, berjalan/menggelinding | medium 3/4 | "Ia mengambilnya, lalu menuju kebun." ~7 s |
| s3/sh3 | Penyelesaian: benih diletakkan di petak tanah, Roki gembira | `place`, `wave`, `celebrate` | medium/close | "Benih kembali ke tanah. Roki pun gembira." ~7 s |

Tiga scene memiliki staging/lokasi berbeda dan cut eksplisit, tidak semata mengganti kamera pada test cube. Contoh target 20 s, 480 frame: durasi final berasal dari audio yang dibaca ulang. Tidak perlu benar-benar menumbuhkan tanaman, simulasi tanah, kontak fisika bebas, atau pergantian kostum. M4 menambahkan robot kedua sebagai teman penerima/penolong; M5 menambahkan percakapan dan ekspresi; M6 menghasilkan versi cerita baru lewat kontrak, bukan sekadar mengekspor ulang M3.

### 3.2. Scope terkecil dan pilihan jalur

| Wajib untuk M3 | Tidak wajib untuk video pertama |
|---|---|
| Satu karakter 3D mechanical rig/hierarki reusable, beberapa prop dan set, aksi bergerak/menoleh/ambil/letak/selebrasi | Mesh humanoid, inverse kinematics umum, cloth/hair, crowd, character import bebas |
| Tiga scene, minimal tiga shot berbeda, kamera statis per shot dan hard cut | Dolly/smooth tracking kompleks, crossfade, simulasi fisika |
| Audio narasi berizin, PCM master, cue aksi, frame mapping, MP4 | TTS, voice clone, word/phoneme aligner, presisi gerak bibir |
| CLI Python terpercaya dari fixture lokal, validasi input, no-egress, render Blender, FFmpeg, bukti dan review pengguna | Provider online, UI produksi lengkap, timeline editor browser, job DB baru |

Alternatif slideshow FFmpeg bisa menghasilkan video narasi lebih cepat, tetapi tidak memenuhi target karakter 3D bergerak. Rekomendasi tarik bagian audio/planner/assembler F dan subset animasi 3D G ke depan; tidak menjadikan implementasi slideshow terpisah sebagai blocker. Jalur slideshow tetap direncanakan kemudian sebagai renderer `ffmpeg_2d` dengan kontrak produksi sama, bukan dihapus dari visi.

## 4. MVP Production Engine yang reusable

Alur target (semua komponen baru masih USULAN):

```text
Manual / Offline Studio / Online AI
    |
    v
Creative Contract + approval + revisi konteks (Stage 4)
    |
    v
Preparation: asset binding + audio nyata + preset action/camera terpilih
    |
    v
Python Production Orchestrator / compiler + validator
    |
    v
Snapshot immutable studio-production-1 + per-shot plan
    |
    v
Scene Builder / Character & Asset Manager / Animation / Camera
    |
    v
Blender headless per shot -> frame PNG terverifikasi
    |
    v
FFmpeg Video Assembler (master audio sekali) -> Output Validator
    |
    v
MP4 + manifest + laporan validasi + status Completed bila semua lulus
```

Di M1–M5, masukan atas alur berasal dari fixture editorial manual lokal dengan label fixture, bukan approval palsu. M6 mengaktifkan handoff aplikasi. Tidak ada akses provider dari produksi.

| Komponen logis | Tanggung jawab dan output | File rencana (kelompok minimum) |
|---|---|---|
| Python Production Orchestrator | Persiapan terpisah, compile, admission, urut shot, subprocess fixed argv, lifecycle, deadline, progress, publikasi hasil | `production/planner.py`, `production/runner.py` |
| Audio dan timeline | Decode aset terpilih, normalisasi, jadwal cue, mix/jeda eksplisit, sample count master, frame range | `production/audio.py`, `production/planner.py` |
| Character dan Asset Manager produksi | Mapping karakter/revisi ke recipe/rig/palet versi tertentu, prop/set, asset ID/scope/hash/rights; katalog clip capability dan copy input immutable | `production/bindings.py`, `production/presets/*.json` |
| Scene Builder dan Shot Processor | Bangun ulang lingkungan, karakter di posisi awal, light, continuity state, shot lokal dan manifest segmen | `production/render_blender.py`, `production/planner.py` |
| Animation Engine | Hierarki/pivot, aksi registry, urutan keyframe, root motion, constraint kontak sederhana, easing dan transisi pose | `production/animation.py` (di-import hanya oleh script Blender) |
| Camera Engine | Preset framing wide/medium/close, target posisi yang divalidasi, cut di batas shot, komposisi konsisten | Fungsi dalam `production/render_blender.py`; modul baru hanya jika kompleksitas membutuhkannya |
| Blender Renderer | Factory startup, GPU/CPU eksplisit, input plan saja, per-shot render dan batas frame, simpan scene dan log | `production/render_blender.py`, pemanggilan di `production/runner.py` |
| FFmpeg Video Assembler | Frame sequence global terverifikasi, encode H.264/yuv420p, mux AAC master sekali, faststart, staging output | Fungsi dalam `production/runner.py` |
| Output Validator | Kontrak schema dan relasi, per-shot frame/decode/hash, stream final, duration/cue, bukti pose/framing dan status | `production/validation.py`, `production/production.schema.json`, `production/test_plan.py`, `production/test_runner.py` |

Pakai Python stdlib di host, `bpy` hanya dari Python internal Blender. Tidak perlu memasang `bpy` ke venv, ORM baru, SDK AI, engine game, NumPy, Celery atau plugin. Pilih preset JSON dan fungsi registry sederhana, bukan class/plugin framework per komponen. Satu paket `production/` sesuai nama pada dokumen universal; jangan membuat engine kedua berbeda untuk setiap mode/genre.

### 4.1. Character/asset readiness dan kontinuitas visual

- Katalog recipe versi/hash: character ID/revision, rig family/version (awal `modular_robot`), skala/meter dan orientasi, material/palet, nama sendi allowlist, batas rotasi, action IDs yang didukung. Recipe dibuat developer/artist terpercaya. Gerak menggunakan keyframe root dan sendi; tidak perlu armature humanoid untuk robot rigid-part. Tambah kapabilitas armature terkurasi setelah ada aset dan kebutuhan nyata.
- Asset Manager existing tetap pemilik upload, galeri, ID, scope dan hash. Lapisan binding hanya memeriksa kebutuhan renderer, bukan galeri tandingan. Model reference bukan instruksi import. Pada M1–M6 utamakan recipe lokal terkurasi; tidak buka BLEND/GLTF/GLB arbitrer dari upload. Jika perlu model eksternal, lakukan review import terisolasi, larang script/driver/add-on/resource eksternal, cek geometri, rig/aksi, skala, material, texture dan budget; gate/izin terpisah sebelum mendukung.
- Bekukan character/location revision, transform awal/akhir, arah pandang, prop owner dan posisi, serta versi clip. Shot berikut mewarisi state final secara deklaratif; jika pindah lokasi, perpindahan ditentukan scene plan, bukan teleport yang tak dijelaskan. Contoh: benih di jalan -> di tangan Roki -> di tanah kebun; tidak muncul ganda saat cut. Continuity kreatif tetap dari kontrak Stage 4, bukan ditulis ulang oleh renderer.
- Interaksi M4 dimulai dengan stop/turn/greet/handover, hanya satu pemilik prop per waktu, pose target dan jarak aman terukur; tidak menjanjikan collision avoidance umum. M5 memakai ekspresi mata/kepala/mulut preset. Periksa foot/wheel-ground contact, penetrasi prop, framing dan keterbacaan secara visual serta check transform pada frame kunci.

### 4.2. Audio-first, timeline dan contoh angka

1. Pilih rekaman narasi/dialog/SFX yang sah dan sesuai scope; decode WAV/MP3 melalui FFmpeg demuxer/protokol lokal yang eksplisit, batas ukuran/durasi dan full decode, mengikuti validator media existing. Format internal awal PCM signed 16-bit mono 48 kHz. Gain/mix opsional M5; validasi clipping dan panjang hasil. Tidak memotong dialog atau memperlambat suara diam-diam untuk target durasi.
2. Catat asset ID/hash, transform codec/resample, jumlah sampel setelah normalisasi (`wave.getnframes()` untuk PCM), cue awal/akhir tiap dialog/beat, jeda silence yang disetujui. Buat master sekali sebelum compile/enqueue final. Hash master dan cue manifest; durasi aktual adalah total sampel dibagi sample rate, bukan angka AI atau metadata MP3 mentah.
3. Pakai offset integer absolut dan FPS rasional. `B(S) = ceil(S * fps_num / (sample_rate * fps_den))`; implementasi integer ceiling, tidak memakai float per dialog/shot. Shot mengambil rentang sampel `[start_sample,end_sample)` dan frame global `[B(start_sample),B(end_sample))`. Blender lokal mulai frame 1; untuk frame global g, frame lokal = g - B(start_sample) + 1. Visual cue memakai mapping absolut yang sama (kuantisasi maksimal satu frame). Cue pada batas akhir eksklusif harus masuk shot berikutnya, bukan frame di luar range.
4. Semua interval kontigu, tidak tumpang tindih, end final sama dengan jumlah sampel master. Shot nol-frame ditolak dan diminta revisi/gabung, bukan menambah frame diam-diam. Cut awal tanpa overlap; audio lintas shot tetap satu master. Cue dialog dapat melintasi shot; jangan menduplikasi audio karena dua shot memakai ID dialog sama.

Contoh aritmetika 20 detik ilustratif, 48 kHz, 24 FPS (belum rekaman):

| Shot | Start sample | End sample | Start frame (0-based) | End frame eksklusif | Frame |
|---|---:|---:|---:|---:|---:|
| sh1 | 0 | 288001 | 0 | 145 | 145 |
| sh2 | 288001 | 624001 | 145 | 313 | 168 |
| sh3 | 624001 | 960000 | 313 | 480 | 167 |
| Total | 0 | 960000 | 0 | 480 | 480 |

Tes non-aligned tambahan: tiga shot masing-masing 2.001 sampel menghasilkan B(0)=0, B(2001)=2, B(4002)=3, B(6003)=4, total 4 frame, sedangkan pembulatan per shot menghasilkan 6. Tes juga FPS rasional, batas cue, silence, input rusak dan mismatch sample count. Durasi master 15–30 s pada M3/M6; bila rekaman di luar batas, minta revisi rekaman/jeda atau persetujuan perubahan target.

Durasi dan cue gerak umum bukan lip-sync. M5 menggunakan cue dialog manual dan envelope audio untuk gerak mulut sederhana; ekspresi/anggukan sesuai speaker. Label `approximate`, bukan sinkron fonem. Lip-sync presisi memerlukan aligner, viseme, rig dan evaluasi terpisah; tidak menjadi syarat video pertama.

### 4.3. Render, assembler dan validasi output

Render awal satu shot per proses Blender, CPU atau CUDA yang dipilih eksplisit; Cycles sederhana sesuai runtime teruji. Preset preview kandidat 640×360, final 1280×720 24 FPS, 8 samples sebagai titik awal; uji beberapa frame representatif sebelum render panjang. Resolusi, samples dan lighting final dibekukan setelah review preview. Kamera wide/medium/close berdasarkan posisi/target tervalidasi, bukan string kode. Frame lokal PNG bernama deterministik; setiap shot mempunyai start/end global, input hash, runtime/settings, scene file, frame inventory/hash dan status validasi.

Gunakan direktori baru per attempt. Render dan encode ke staging di dalam workspace/job yang sama. Susun sequence global dari frame terverifikasi dalam urutan shot (rename/copy eksklusif di attempt sendiri, hitung biaya copy; tidak menimpa/hardlink artefak lama). FFmpeg encode satu rangkaian frame CFR, mux master audio sekali, `libx264`, `yuv420p`, AAC, faststart. Tanpa `-shortest`, loop atau filtergraph dari input AI. PNG dipertahankan pada MVP pendek; segment video concat dan streaming panjang dapat ditambahkan ketika ukuran menuntut. Tidak perlu encoder video per shot sekarang sehingga tidak ada AAC gap/priming di sambungan shot.

Output Validator harus gagal aman dengan exception eksplisit, tidak hanya assertion runtime: cek frame count/nama/range/ukuran dan decode frame, hash input/output, satu video dan satu audio stream sesuai profil, codec/pixel format/resolusi/FPS, timestamp kontigu tanpa gap, jumlah frame ter-decode, full decode FFmpeg `-xerror`, durasi audio vs master dan A/V <= satu frame (41,667 ms di 24 FPS), tidak ada clipping/cue terpotong. Perhitungkan AAC padding seperti baseline; jangan menuntut jumlah sampel decode AAC identik dengan PCM tanpa melihat durasi/priming. Ukur cue dari audio aktual dan pose/prop/frame visual yang relevan, sertakan bukti lintas cut; tabel timestamp saja bukan bukti sync hasil.

Publikasi atomik `result.mp4` dan `result.json` PASS setelah validasi; worker menandai Completed hanya sesudah hasil final lengkap/hash benar. Jika file partial/korup, timeout, crash, OOM, disk reserve terlampaui atau input berubah, hentikan seluruh process group, status Failed, pertahankan artefak/log untuk inspeksi. Tidak mempublikasikan hasil setengah jadi. Review pengguna terpisah dari status teknis.

## 5. Creative Contract menjadi instruksi produksi aman

### 5.1. Satu jalur untuk semua mode, dua jenis data

Pertahankan `studio-content-profile-1`, `studio-creative-1`, `studio-history-1`, `studio-production-1`, dan `stage2-1`. Profil konten bukan render profile. Tidak menambah field per provider. Creative Contract bersifat deskriptif dan immutable setelah approval, dengan `production_handoff.render_ready: false` sebagai keadaan saat ekspor Stage 4. Readiness produksi dihitung terpisah untuk binding/snapshot tertentu; jangan mengedit paket disetujui supaya flag menjadi true.

| Input kontrak Stage 4 | Pemetaan compiler/binding | Kondisi blokir |
|---|---|---|
| `schema_version`, `project_id`, `episode_id`, `revision_id`, `approval_id`, `profile_revision_id`, hash luar paket | Parse strict, cocokkan DB approval aktif, canonical hash dan konteks | Draft, `studio-history-1`, approval dicabut, scope/versi/hash salah |
| `context.characters` dan `context.locations` | Binding karakter/location stable ID + revision ke recipe/rig/layout versi yang dipilih | Recipe tak tersedia, revisi usang, mode/style tidak cocok capability |
| `story` / `scenes[].action` / `shots[].description` | Brief untuk manusia memilih aksi terkurasi dan prop/state; bukan bahasa eksekusi | Instruksi semantik belum punya mapping; tampilkan kebutuhan review |
| `camera_hint`, order, scene/shot IDs, `transition` | Preset camera allowlist; hard cut, urutan eksplisit | Hint tidak didukung, transisi selain cut tidak di-map diam-diam |
| `dialogues`, `dialogue_ids`, `target_duration_seconds` | Pilih rekaman sesuai ID speaker/dialog, cue aktual dan master PCM; target estimasi saja | Audio/cue wajib hilang, urutan/speaker salah, duplikasi track, durasi di luar admission |
| `asset_references`, `asset_ids` | Resolve ID/hash/kind/role/target/scope/rights lewat backend; image bisa hanya referensi, model bukan auto-import | Hash/path symlink/missing/salah proyek atau format/capability tak didukung |
| `continuity`, `context.prior_approval_ids` | Cocokkan kanon aktif dan keadaan tokoh/prop/lokasi; review state visual antarscene | Kontradiksi terstruktur atau kanon berubah sebelum commit enqueue |
| `provenance.mode/origin` | Audit sumber; mode tidak memilih renderer | Metadata provider/secret tidak diteruskan ke Blender |

Awalnya action binding manual, lebih andal daripada tebakan NLP. Editor dapat menyarankan pemetaan allowlist di masa depan, selalu divalidasi dan ditinjau. Pseudorencana terstruktur ilustratif untuk shot sh2 dari cerita di §3 (fragmen data, bukan snapshot final atau kode):

```json
{
  "id": "sh2",
  "scene_id": "s2",
  "start_sample": 288001,
  "end_sample": 624001,
  "start_frame": 145,
  "end_frame": 313,
  "camera_preset": "medium_three_quarter",
  "actions": [
    {"actor": "roki", "preset": "reach", "target": "seed", "start_frame": 145, "end_frame": 181},
    {"actor": "roki", "preset": "pick_up", "target": "seed", "start_frame": 181, "end_frame": 205},
    {"actor": "roki", "preset": "turn_to", "target": "garden", "start_frame": 205, "end_frame": 229},
    {"actor": "roki", "preset": "move_to", "target": "garden_path", "start_frame": 229, "end_frame": 313}
  ]
}
```

Angka frame dalam fragmen global/end-exclusive, ID lokal merujuk ke binding record server; harus ada definisi pose/target/state yang sah. Tidak berisi Python, path, shell, Blender expression atau arbitrary `bpy` property. Registry menentukan implementasi dan batas gerak. Nama file schema produksi belum dibekukan; freeze field dan aturan bersama B sebelum implementasi (snapshot versi 1 tetap konsisten dengan §6.3 dokumen universal).

### 5.2. Snapshot final dan trust boundary

- Compiler dipercaya karena kode versioned, bukan karena teks berasal dari AI atau pengguna. Parse JSON ketat: duplicate key, unknown field/version, NaN, bool untuk int, nesting/byte limit (awal creative 256 KiB; plan produksi usulan 1 MiB/depth 16 di luar media), ID/enum/range, referensi dan finite number. Batasi jumlah scene/shot/cast/aksi/prop, gerak, frame dan resource. Jangan menjalankan `eval`, `exec`, `shell=True`, generated `--python-expr`, arbitrary import/function lookup atau template script dari input. CLI Blender hanya menunjuk script repository yang fixed dan terverifikasi, flags fixed, factory startup, `--disable-autoexec`, `--python-exit-code` dan headless.
- Persiapan media mendahului enqueue: simpan manifest persiapan lokal (input/output hash, versi transform dan binding). Jangan mengubah config job untuk menyisipkan output audio setelah enqueue. Compile final dari master yang sudah ada, cek ulang approval aktif/nonce dalam transaksi saat enqueue; jika berubah, tolak dan minta review. Pending yang approval-nya kemudian dicabut menjadi Failed sebelum render saat claim; job yang sudah admitted/Processing tetap terikat snapshot lama, hasil historis diberi label superseded dan tidak menjadi kanon baru. Tidak menimpa job lama; retry normal perlu approval masih aktif, kecuali reproduksi histori eksplisit yang terpisah dan disetujui kemudian.
- Snapshot `pipeline_version: studio-production-1` memuat hash approval/paket, ID proyek/episode/revisi, daftar asset/master/cue hash, binding/preset/runner/runtime versions, render profile dan `render.device` CPU/CUDA, frame range/segmen, timeout/resource budget, kontrak output dan relative input location buatan backend. Hash snapshot di manifest luar untuk menghindari self-reference. DB job JSON dan manifest harus cocok. Bekukan paket/input bytes di area persiapan privat; saat job baru, salin ke input job (tanpa hardlink mutable, verifikasi dan reserve disk). Jika staging/commit ambigu, pertahankan orphan dengan bukti, jangan hilangkan file yang mungkin sudah committed. Backup production job wajib mandiri atas input yang dipakai; tidak bergantung pada cache, working directory artist atau path absolut mesin lain. Hanya enqueue setelah input durable tersedia. Rancang urutan publish/commit dan tes crash sebelum integrasi.
- Usulan urutan minimum M6: simpan preparation bundle immutable dan berhash di bawah direktori proyek/episode terkelola, di luar job directory. Preparation bundle menjadi bagian inventaris backup baru, bukan cache sementara. Adakan `fsync`/publikasi eksklusif sebelum transaksi enqueue. Worker tetap membuat direktori job eksklusif saat claim, kemudian menyalin input tervalidasi; jangan membuat direktori job lebih dahulu karena worker existing menolak collision. Job yang gagal sebelum copy lengkap tetap merujuk preparation bundle durable untuk retry/restore. Backup memvalidasi rujukan tersebut dan copy lengkap jika Completed. Tidak perlu tabel preparation baru pada MVP selama referensi file cukup. Untuk double-submit, nonce server tersimpan dalam snapshot, pencarian nonce scoped dan insert diproses dalam satu `BEGIN IMMEDIATE`; request sama mengembalikan ID lama, nonce sama dengan input berbeda ditolak. Ini usulan untuk diuji, bukan mengandalkan worker lock sebagai dedup admission HTTP.
- Blender/FFmpeg hanya membaca input tervalidasi dan output directory sendiri. Tidak diberi database/session key/API key/provider URL; allowlist environment tanpa secret, PATH/binary runtime tepercaya, HOME/TMP/CUDA cache baru. Path resolve di root privat, O_NOFOLLOW/exclusive create bila relevan, cek regular file/hash lagi sebelum proses. Sandbox filesystem/jaringan OS yang benar-benar efektif dan privilege minimal sebagai gate sebelum menjalankan untrusted media; `--disable-autoexec` bukan sandbox. MVP tidak mengimpor model arbitrary sama sekali. Tidak download asset, CDN atau fallback provider.
- No-egress: blokir egress eksternal di kandidat dan observasi percobaan DNS/connect dari host process/Blender/FFmpeg/anak proses (termasuk skenario missing asset/failure/retry). Nol percobaan eksternal, bukan hanya koneksi gagal. Jika alat isolasi/observasi existing tidak tersedia, laporkan NOT TESTED dan blokir klaim offline terbukti; jangan instal diam-diam. Tidak meneruskan traffic proxy atau credentials.

M1–M5 memakai fixture editorial dengan hash dan provenance `manual_fixture` di manifest tes **terpisah** (bukan enum origin Creative Contract, bukan `studio-creative-1` approved atau job `studio-production-1` live). Fixture entry point hanya CLI internal kandidat, menolak input aplikasi dan tidak membuat row DB. Ia memanggil compiler inti yang sama setelah pemetaan input lokal; validator aksi/media/timeline/renderer sama dengan integrasi final. Jangan menambahkan mode bypass approval ke production runner. M6 mengganti fixture adapter dengan pembaca approval resmi, bukan membuat engine kedua. Konten fixture boleh dipakai sebagai draft manual baru dan disetujui melalui jalur normal; tidak impor approval fiktif.

## 6. Kerja paralel tanpa merusak Stage 1–3B

### 6.1. Batas workspace dan koordinasi

Usulan root baru setelah izin: `/var/www/Project/testing/ai-creator-early-video-*` untuk M1–M5 (salinan S) dan `/var/www/Project/testing/ai-creator-stage4-*` untuk B–E (salinan S). Nama aktual dibuat unik; tidak memakai symlink yang dapat mengarahkan penulisan ke source existing. Integrasi M6 dari salinan kandidat B yang lulus, di root baru `/var/www/Project/testing/ai-creator-integrated-*`. Simpan `source/`, `tmp/`, `evidence/` dan konfigurasi privat di root masing-masing, marker managed test sebagaimana Stage 3B; data managed di bawah `tmp/` dan port kandidat berbeda, tidak 5000 atau 15006. Pakai runtime existing read-only setelah verifikasi receipt/inventory; arahkan cache/HOME/tmp ke kandidat. Jangan mengubah venv/runtime/cache lama, dependency pin atau manifest persetujuan paket.

Paralel **pengembangan**, bukan menjalankan dua render berat. Satu pengembang dapat interleave B dan M1–M3; dua pengembang dapat membagi file. `worker.lock` hanya per DATA, tidak melindungi GPU lintas workspace. Sebelum setiap sesi uji, periksa proses/GPU existing, kapasitas dan gunakan satu lock admission render lintas kandidat yang disepakati (baru, bukan lock production); jika layanan lama dapat menjadwalkan render dan tidak dapat dipastikan idle selama window uji, tunda uji GPU/berat sampai window aman yang diizinkan. Jangan stop/pause production untuk meraih GPU. Jangan klaim lock baru melindungi service lama yang tidak ikut protokol.

| Bagian | Jalur kreatif B–E | Jalur produksi M1–M5 | Integrasi M6 |
|---|---|---|---|
| Kontrak | B pemilik validator/schema creative dan approval | Konsumsi fixture sesuai golden example, pemilik production schema/binding; review bersama sebelum freeze | Satu adapter konsumsi approval, uji perubahan versi/rollback |
| DB | Migrasi aditif 0->1, 18 tabel sesuai B; backup data-2 | Tidak mengubah DB lama; run file-only | Reuse `jobs`, tidak menambah tabel status rig/shot dulu; persiapan manifest dan artefak per job; migrasi tambahan terpisah jika terbukti perlu |
| Worker/runtime | B/C/D mengatur creative task, biaya/secret | CLI memakai wrapper process group dan lock kandidat, runtime existing; tidak mengubah runner lama | Dispatch fixed registry `stage2-1` / `studio-production-1`; production FIFO lebih dahulu, satu heavy job, `--once` satu tugas/job |
| UI/backup/launcher | B pemilik gate schema, backup dan UI kreatif | File bundle evidence lokal, bukan bundle DB v1 | Merge terkontrol oleh satu pemilik file overlap; validator backup/launcher mengenal dua pipeline dan schema yang sah |

Sebelum integrasi, sepakati golden fixture dengan IDs, revisions, asset roles, approval/hash, timebase dan batas versi. Bila draft schema berubah sebelum rilis, update fixture lewat review bersama; setelah release, reader lama tetap, versi baru eksplisit. Tidak fork definisi creative atau menambah field aksi bebas pada Stage 4. B tidak perlu menunggu renderer; renderer tidak perlu provider. Jangan menyatukan migration/worker/backup dari dua jalur secara blind copy.

### 6.2. Gate integrasi job, backup/restore, recovery

- Stage 4 v1 dan backup `ai-creator-studio-data-2` adalah scope B. Untuk M6, jika data-2 yang sudah ditetapkan hanya menerima `stage2-1`, keluarkan format produksi baru (usulan `ai-creator-studio-data-3`) meski DB tetap `user_version=1`; format bundle dan versi schema DB berbeda. Alternatif: tetapkan dukungan dua pipeline dalam data-2 sebelum rilis dengan persetujuan. Jangan mengubah arti format yang telah dirilis. Restore perlu reader untuk data-1/data-2 dan format baru bila dipilih; exact schema/version allowlist, standalone SQLite Backup API, manifest hashes, exact row/file equality, validasi input/segmen/output per pipeline, restore ke target baru. Tidak `cp` DB WAL aktif. Backup offline terkoordinasi worker/upload lock; session key plaintext existing hanya media terpercaya/terenkripsi, provider secret dikecualikan.
- `stage1/`, `stage2/production_runner.py`, `stage2/baseline.sha256`, `schema.sql` v0, `stage3/validation.py`, `stage3b/time_display.py`, package/dependency pin dan assertion baseline dipertahankan. Jangan mengubah `stage2-1` agar cocok dengan cerita. Dispatcher/launcher/backup memanggil validator exact versi lama atau baru; versi asing ditolak. Startup tidak migrasi Stage 4 ke versi baru otomatis. Jangan enqueue job `studio-production-1` ke DB yang masih dilayani launcher/backup lama.
- `jobs.config_json` immutable; progress baru menghitung frame/segmen terverifikasi, monoton (bukan hitung file partial). Batas deadline baru snapshot-scoped, 1.200 s job Stage 2 tidak berubah. Retry job Failed membuat ID/dir baru, input dan approval hash sama; jika user eksplisit memilih CPU/CUDA lain, buat snapshot baru dengan render override yang sudah diverifikasi capability/deadline, segmen dari device/settings lain tidak reuse. Recovery Processing jadi Failed setelah lock orphan child lepas; jangan mengadopsi Completed dari runner orphan.
- M1–M5 hingga awal M6 boleh rerender seluruh job gagal (durasi pendek), tetapi M6 menargetkan reuse minimal satu shot/segmen completed di retry baru setelah verifikasi input termasuk runtime/settings/rig/binding/frame range, manifest/hash dan decode. Salin eksklusif, jangan hardlink mutable; partial/corrupt harus dirender ulang, jika disk kurang fail aman. Tidak butuh `job_segments` table awal jika manifest file cukup; migrasi segmen queryable nanti pada G lanjut. Status/progres dan backup validasi segmen harus tetap konsisten.
- Gate readiness M6: restore paket, versi snapshot, asset hash/approval dan capability yang tepat; CPU/CUDA probes tetap; UI localhost/CSRF, error aman, UTC DB/API, WIB UI/log; media time relatif. Drain menolak admission, menangani Pending sesuai kebijakan dan menjaga lock keturunan. Tidak berjalan paralel dengan task AI/produksi berat. Production quota terpisah dari kuota aset; admission per job dan disk reserve; tidak cleanup evidence lama untuk mengejar disk.

## 7. Milestone konkret, file dan acceptance

Estimasi hari kerja satu pengembang familiar Python/Blender, tidak termasuk waktu tunggu izin pengguna, pembuatan aset artistik kompleks, review rekaman, pengulangan render panjang atau blocker OS/security. Semua acceptance M1–M6 **NOT TESTED**. File di bawah merupakan usulan di `source/` kandidat baru, bukan file yang sudah dibuat. Test runnable stdlib/unittest/assert pada fixture baru, tanpa mengubah test baseline.

Gate bersama setiap milestone: source asli dan daftar baseline identik, fixture/dir baru, runtime inventory verified, safety/no-egress dan resource admission relevan, satu job berat, command/exit code dan log tersimpan. Kegagalan tidak dihapus, tidak meneruskan milestone yang bergantung pada fitur gagal tanpa keputusan pengguna. Laporan progres `production/REPORT.md` dan `evidence/` di root kandidat. Artefak run minimal: input/manifest, runtime, binding/scene plan, audio/cues, progress, render/encode/decode logs, frame inventory/hash, `result.json`, MP4/hash, frame/contact sheet, resource metrics dan review visual/audio.

### M1 — Satu karakter 3D bergerak dan menghasilkan MP4 (2–3 hari)

**Tujuan:** 5–8 detik Roki bergerak pada jalan taman, kepala/lengan ikut bergerak, roda berputar, satu kamera, audio lokal. Buktikan vertical slice 3D dari Python sampai MP4; belum cerita lengkap.

- **File baru:** `production/planner.py`, `audio.py`, `runner.py`, `validation.py`, `production.schema.json`, `bindings.py`, `animation.py`, `render_blender.py`, `presets/robot_v1.json`, `test_plan.py`, `test_runner.py`, `fixtures/m1.json` (seluruhnya di `production/`). Fixture audio WAV/MP3 berizin di area input kandidat, bukan source baseline. Tidak ubah file existing.
- **Dependensi:** izin implementasi M1, salinan S dan runtime existing yang lolos gate; koordinasi kontrak awal B; recipe robot lokal dan suara/efek real lokal. Tidak perlu B migration selesai.
- **Acceptance M1.1–M1.3:** (1) MP4 5–8 s pada 24 FPS, 120–192 frame sesuai ceil sample count, H.264/AAC, decode penuh, A/V <= satu frame; minimal satu run CUDA nyata dan CPU smoke terpisah (full clip CPU bila resources memungkinkan). (2) Minimal 3 pose sampel memperlihatkan translasi dan rotasi sendi/roda nontrivial dalam bounds; robot tetap dikenali, tidak out-of-frame. (3) Ubah tujuan gerak melalui fixture kedua tanpa mengubah script Blender; aksi tetap tervalidasi, input invalid gagal tanpa render. Rekaman aktual/efek lokal tidak boleh diklaim tersedia sampai diperoleh.
- **Tes:** unit timebase/PCM sample count, reject missing asset/hash/unknown opcode/traversal, process failure/timeout; inspect transform dan frame ter-decode; cek signature dan playback manusia; tes no-egress. Video tes sintetis hanya tambahan, bukan pengganti acceptance audio lokal.
- **Risiko/mitigasi:** karakter terlihat terlalu sederhana, GPU OOM/import failure; pilih rigid robot asli, set minimal, render frame representatif dahulu, retry CPU eksplisit jika CUDA gagal. Jangan mengklaim CUDA PASS jika hanya CPU lulus.
- **Evidence:** MP4 nyata, `shot.blend` buatan script terpercaya, tiga frame pose, log CUDA/CPU dan probe/decode, manifest/hash, waktu per frame, RSS/VRAM/disk, perbandingan fixture kedua dan review pengguna.

### M2 — Beberapa aktivitas/gerakan reusable (1–2 hari)

**Tujuan:** robot melakukan move/turn, look, reach/pick/place, wave/celebrate, dengan properti benih, bukan demo transform terpisah yang tidak bisa dirangkai.

- **File:** tambah `production/presets/actions_v1.json`, `production/fixtures/m2.json`; perluas `production/animation.py`, `bindings.py`, `planner.py`, `render_blender.py`, `validation.py`, `test_plan.py`, `test_runner.py` yang dibuat pada M1. Existing Stage 1–3B tetap.
- **Dependensi:** M1 lulus, rig family/version dan action bounds dibekukan, prop recipe lokal. Clip parametris keyframe dan parent constraint; pose awal/akhir eksplisit, tidak perlu animation library eksternal.
- **Acceptance M2.1–M2.3:** (1) Minimal lima jenis aktivitas berbeda terlihat pada MP4 8–12 s, termasuk bergerak, menoleh, mengambil, meletakkan dan menyapa/merayakan. (2) Roda/contact, posisi tangan/prop dan ownership/state benar di frame kunci; pose tidak melompat tak wajar saat aksi berurutan. (3) Dua urutan aksi/target berbeda dari katalog sama, tanpa script baru atau data bebas dieksekusi.
- **Tes:** registry/capability, action range/overlap/no-frame, out-of-bounds, unknown joint/target, prop double-owner, kontiguitas state; evaluasi pose sebelum/sesudah action, review visual MP4 dan cue audio. Uji input kedua nyata (boleh preview pendek).
- **Risiko/mitigasi:** kontak tangan meleset, animasi kaku, wheel sliding; kurasi pivot dan offset pose, clamp speed/joint yang sah, reject kombinasi unsupported alih-alih physics/AI repair otomatis.
- **Evidence:** activity reel MP4, dua fixture dan output frame/transform, action capability matrix dan state trace, negative log, hash preset/script tidak berubah antar fixture.

### M3 — Beberapa adegan dan perpindahan kamera; VIDEO CERITA PERTAMA (2–4 hari)

**Tujuan:** produksi cerita Roki §3, target 20 s/durasi aktual 15–30 s, dari master narasi lokal.

- **File:** tambah `production/presets/locations_v1.json`, `production/presets/cameras_v1.json`, `production/fixtures/roki_story.json`; perluas planner, `audio.py`, `runner.py`, `bindings.py`, `render_blender.py`, `validation.py` dan kedua test production. File existing untouched. Kamera/assembly tetap fungsi di modul existing production, bukan framework baru.
- **Dependensi:** M2, narasi aktual berizin dan cue manual, tiga layout/shot, disk/time budget berdasarkan benchmark M1/M2. B boleh belum selesai, karena jalur fixture berlabel tidak membuat job DB.
- **Acceptance M3.1–M3.4:** (1) MP4 final 15–30 s, 1280×720 24 FPS, 3 scene dan minimal 3 shot kamera berbeda dengan hard cut; hasil audio nyata terbaca/terdengar, bukan test tone. (2) Karakter identik, aksi pembukaan-konflik-resolusi terbaca, prop state konsisten lintas cut. (3) Frame count = B(total_samples), antarshot tidak gap/duplikasi, master mux sekali, full decode dan A/V <= satu frame; minimal satu cue aksi visual terukur per scene, termasuk cue dekat cut, selisih <= satu frame terhadap cue yang disepakati (bukan presisi bibir). (4) Ubah urutan scene/parameter cerita dalam fixture baru yang valid, hasil preview berbeda tanpa script baru; pengguna dapat memahami tujuan dan penyelesaian dari video pertama.
- **Tes:** non-aligned sample boundaries, zero-frame shot, invalid global/local cue, audio panjang/pendek, missing frame, PNG korup, salah urutan, failed render/encode, timeout/disk reserve; re-render ke attempt baru. Periksa contact sheet awal/tengah/akhir tiap shot dan playback layar/speaker pengguna. Jika belum review fisik, catat teknis PASS/review PENDING, bukan penerimaan akhir.
- **Risiko/mitigasi:** durasi melebar, visual/pose antarshot tidak konsisten, render terlalu lama. Preview 640×360 dan shot test representative; rebinding/re-record manual; tidak memotong dialog atau menurunkan final profile otomatis. Pengguna menilai narasi dan framing sebelum full render.
- **Evidence:** `first_story.mp4` sebagai salinan bernama dari output tervalidasi (hash sama), master WAV, storyboard/contact sheet, timeline.json, tiga manifest shot/frame count, cue measurements, log ffprobe/full decode, metrics per shot, review cerita/audio/visual bertanda status. Unduhan/pemutaran file kandidat secara lokal; belum URL job production.

**Checkpoint M3:** target video pertama tercapai jika seluruh kriteria M3 lulus. Hentikan kandidat, tunjukkan video dan hasil review; pengguna memutuskan lanjut M4–M6. Tidak menunggu provider/Stage 4 E/H. Tidak melabelinya integrasi aplikasi siap, karena fixture belum approved DB.

### M4 — Beberapa karakter saling berinteraksi (2–4 hari)

**Tujuan:** Roki dan teman robot berbeda identitas/palet bekerja sama menyerahkan prop; kamera menjaga dua tokoh di frame.

- **File:** tambah preset karakter kedua `production/presets/robot_friend_v1.json`, `production/fixtures/m4.json`; perluas binding, planner, animation, render_blender, validator dan tests production; tidak ubah DB. Gunakan rig family sama sebelum mencoba rig berbeda.
- **Dependensi:** M3 dan feedback pengguna, two-actor capability, target/ownership exclusivity. Audio boleh narasi dari aset lokal.
- **Acceptance M4.1–M4.3:** (1) MP4 10–15 s dengan dua karakter dikenali dan bergerak independen; minimal dua interaksi `greet` + `handover` (atau kerja sama setara yang disetujui). (2) Satu prop berpindah kepemilikan sekali pada cue, tidak mengganda/hilang, posisi/arah kedua tokoh konsisten. (3) Pilih karakter/peran berbeda lewat binding valid, engine tidak berubah, limit dua cast terjaga.
- **Tes:** duplicate actor, cross-project/wrong revision pada binding adapter, target missing, handover order, jarak minimal dan pose contact pada frame kunci, kamera framing, no unintended motion selama hold; review interaksi nyata. Uji reject cast melebihi limit sebelum Blender.
- **Risiko/mitigasi:** penetrasi/interaksi kaku, complexity/VRAM bertambah; blocker pose/collision dievaluasi pada cut, preset pasangan terkurasi, tanpa physics bebas. Benchmark dua tokoh sebelum admission.
- **Evidence:** MP4 dua karakter, screenshot pre/during/post handover, transform/ownership trace, cache/input hashes, two-actor resource report dan review visual.

### M5 — Dialog, audio, ekspresi dan sinkronisasi (3–5 hari)

**Tujuan:** percakapan aktual dua tokoh, respons, ekspresi dan gerakan mulut sederhana; narasi/efek suara dapat ditambah dari file lokal berizin.

- **File:** tambah `production/presets/expressions_v1.json`, `production/fixtures/m5.json`; perluas `audio.py`, `planner.py`, `animation.py`, `bindings.py`, `render_blender.py`, validator dan tests production; tidak tambah TTS/aligner/dependency.
- **Dependensi:** M4, minimal dua rekaman suara/dialog sah dengan speaker ID dan cue yang ditinjau manusia; rig mata/kepala/mulut sederhana dan binding dialog.
- **Acceptance M5.1–M5.3:** (1) MP4 15–25 s, minimal dua speaker dan empat giliran dialog, satu master PCM nyata; cue visual speaker start/end dan reaksi/ekspresi sesuai emosi. (2) Cue onset/end gerak mulut sederhana terhadap cue dialog aktual <= satu frame; non-speaker tidak mengucapkan dialog, tidak ada clipping/overlap tak sengaja, delta A/V akhir <= satu frame. **Approximate lip-sync** saja; tidak mengklaim tepat tiap fonem. (3) Perubahan rekaman menghasilkan timeline baru dari sample count, tidak memperpanjang clip lama diam-diam; input hilang memblokir render.
- **Tes:** normalisasi PCM/MP3, silence/jeda, mix bounded gain, clipping reject, wrong speaker/duplicate dialogue/cut boundary, cue/reaction/mouth hold; full decode, waveform terhadap rendered frames dan review pengguna. Test lipsync approximate dibedakan dari pengukuran alignment fonem yang deferred.
- **Risiko/mitigasi:** voice terlalu pendek/panjang, ekspresi mekanis, noise; rekam ulang atau review jeda/gain, label kualitas jujur. Tidak voice clone atau call provider terselubung.
- **Evidence:** MP4 dialog, asset rights/cue manifest, master dan waveform/cue report, frame mulut/ekspresi beberapa pose, A/V probe, hasil review dengar/lihat.

### M6 — Cerita multi-scene menjadi video utuh dari aplikasi (5–8 hari integrasi)

**Tujuan:** bukan sekadar video fixture. Handoff paket Stage 4 manual yang benar-benar disetujui ke compiler, dua karakter dan dialog (M4–M5), tiga scene atau lebih dalam batas MVP, render/monitor/retry/backup utuh pada kandidat baru.

- **File baru:** `production/routes.py` (form binding/persiapan/submit lokal), `production/test_integration.py`, `production/fixtures/m6.json`, `templates/production/prepare.html` (nama ilustratif). Perluas planner, bindings, runner/validation dan tests production untuk adapter approval dan segment recovery. File existing kandidat yang perlu adaptasi: `app.py`, `database.py`, `worker.py`, `stage3b/runtime.py`, `stage3b/launcher_linux.py`, `stage3b/backup.py`, `stage3b/LAUNCHER.md`, `stage3b/BACKUP.md`, `templates/episode.html`, `templates/job.html`, `static/js/monitor.js` hanya bila progress label baru membutuhkannya; tambah kasus `stage3b/test_backup.py`, `test_runtime.py`, `test_launcher.py` tanpa melonggarkan assertion historis. Tidak mengubah `assets.py`/validator bila model import arbitrary tetap nonaktif. Tidak menambah migrasi DB produksi jika existing jobs dan B v1 cukup; bila perlu, usulkan sebelum perubahan.
- **Dependensi:** M3–M5 lulus, B selesai termasuk schema/backup/approval/continuity dasar dan binding media scoped, freeze `studio-production-1`, merge review §6. Jika C/D1 sudah lulus, uji output mode offline/mock online juga; jika belum, M6 jalur manual tidak menunggu keduanya. Tidak memanggil provider nyata.
- **Acceptance M6.1–M6.5:** (1) Dari draft manual, approval nyata dan media siap, compiler membuat snapshot immutable berhash dan user enqueue eksplisit sekali; satu MP4 cerita baru 15–30 s, minimal tiga scene, dua tokoh/dialog/aksi dan camera cuts, memenuhi semua M3–M5 yang relevan. (2) Draft/riwayat-only, revocation/stale approval, wrong scope, missing assets, versi/aksi asing, request duplikat ditolak sebelum render; data mode tidak mengubah pilihan renderer otomatis. (3) FIFO diagnostic+story, `--once`, progress nyata, stop/crash/orphan/retry, job ID baru, hash histori tetap; uji segmen sukses disalin tervalidasi dan segmen corrupt dirender ulang. (4) Backup/restore format versi yang disetujui mempertahankan DB, approval, input/artifact/segment hash; hasil restore playable dan retry valid, backup v0/v1 lama tetap bisa dipulihkan; tidak ada false Completed. (5) UI kandidat tampil Indonesia, video/download Completed saja, keyboard/CSRF/error aman, waktu UTC/WIB tepat, pengguna menonton cerita baru; regresi baseline relevan legacy/managed lulus.
- **Tes:** golden contract dari B; manual/offline/mock online dengan isi ekuivalen menghasilkan plan produksi ekuivalen (abaikan metadata identitas approval/provenance yang memang berbeda; media/binding identik), bila C/D belum siap catat DEFERRED tes lintas mode dan wajib ulang sesudahnya. Uji failure injection transaksi enqueue, stale/readiness, duplicate nonce (jangan memalsukan dedup dengan asumsi single worker), file collision, asset/input tamper, low disk, kill runner/worker/child, backup pending/failed/complete, retry device override. Jalankan regresi Stage 1 CPU/CUDA, Stage 2, Stage 3, Stage 3B runtime/launcher/backup/timezone dan browser native pada kandidat; lakukan di salinan/mock yang sesuai, catat NOT TESTED bila lingkungan tidak siap.
- **Risiko/mitigasi:** merge konflik worker/backup, DB v1 tidak dikenali launcher, snapshot lama rusak, copy media disk tinggi, review/approval race. Integrasi satu pemilik, exact dispatch version, pin input durable sebelum job, transaksi approval/nonce, restore lama+baru dan fault injection sebelum membuka UI produksi.
- **Evidence:** approval/paket/revisi/hash asli kandidat, job IDs & snapshots, log FIFO/status/polling/stop, MP4 baru dan hash, segment manifest/reuse report, screenshot UI, backup+restore manifests dan perbandingan row/file, test matrix legacy/managed dan exit codes, PID/port/lock akhir, review pengguna, laporan batas portability dan mode yang belum diuji.

### 7.1. Estimasi dan dependensi milestone

| Milestone | Hari kerja | Kumulatif jalur produksi | Gate |
|---|---:|---:|---|
| M1 | 2–3 | 2–3 | Karakter/MP4, kontrak awal dan runtime gate |
| M2 | 1–2 | 3–5 | Aksi reusable dan pose/prop |
| M3 | 2–4 | **5–9** | Video cerita pertama + review manusia |
| M4 | 2–4 | 7–13 | Interaksi dua karakter |
| M5 | 3–5 | 10–18 | Dialog dan ekspresi approximate |
| M6 | 5–8 | 15–26 | B selesai, integrasi nyata, backup/recovery/regresi |

Estimasi produksi saja, termasuk setup kandidat dan benchmark kecil M1; bukan penjumlahan waktu B–E yang dianggap hilang. B semula 5–8 hari dan B–E 15–26 hari di rencana Stage 4. Pekerjaan kontrak bersama jangan dihitung dua kali; angka gabungan membutuhkan estimasi ulang setelah M1/B review. Jika satu developer mengerjakan M3 dahulu setelah freeze kontrak B awal (alokasikan ~1–2 hari dari B), target kalender kerja awal sekitar 6–11 hari sampai video pertama, belum waktu review/rekam/render. Jika dua developer, B dan M1–M3 dapat berjalan bersamaan, tetapi uji berat serial. Jika izin hanya B, tidak boleh mengerjakan M1 diam-diam. Jika robot/audio atau benchmark gagal, estimasi direvisi, bukan deadline yang dijanjikan.

## 8. Resource admission dan risiko keseluruhan

Baseline scene uji CUDA sekitar 0,48–0,51 s/frame, CPU sekitar 1,07–1,10 s/frame. Angka itu bukan benchmark karakter. Pada 24 FPS, 15/20/30 s = 360/480/720 frame. Ilustrasi sensitivitas (render saja, belum startup per shot, encode/decode/copy):

| Durasi | @0,5 s/frame | @2 s/frame | @5 s/frame | PNG @1 MiB/frame |
|---|---:|---:|---:|---:|
| 15 s | 3 menit | 12 menit | 30 menit | 360 MiB |
| 20 s | 4 menit | 16 menit | 40 menit | 480 MiB |
| 30 s | 6 menit | 24 menit | 60 menit | 720 MiB |

Fixture Stage 1 sekitar 53 MiB PNG untuk 50 frame; ukuran konten lebih kompleks berbeda. Budget penyimpanan harus meliputi scene/input master, seluruh frame, sequence tambahan bila copy, output/log, retry dan backup. Usulan admission awal M3/M6: maksimum 30 s, 3 scene/6 shot, 2 karakter rigid, 10 prop kecil, 720 frame 1280×720; M1/M2 lebih kecil. Ini batas capability, bukan pembatas permanen Creative Contract (Stage 4 dapat menyusun 6 scene/24 shot yang belum siap render). Usulan plafon render satu attempt 60 menit total (termasuk encode/validasi), initial production artifact 5 GiB/job dan reserve disk minimum 5 GiB setelah memperhitungkan staging/retry/backup; freeze nilai setelah benchmark/approval. Tolak job jika kebutuhan melebihi batas, jangan memulai job lalu mengorbankan file lama. Kuota agregat untuk semua attempt baru perlu dicek sebelum setiap run, tidak mengandalkan 10 GiB kuota galeri.

Sampel frame representative (awal, aksi kompleks, akhir tiap tipe shot) pada device yang dipilih; ukur wall time, peak RSS, VRAM bila tersedia, disk/frame, startup Blender, encode/decode. Simpan versi device/driver aktual. Estimasi konservatif dari frame terberat dan margin awal 1,5x plus overhead, per-shot deadline dan total deadline. Jika tidak masuk plafon, pilih profile preview lebih ringan untuk uji, atau revisi scene/profil final dengan persetujuan. Tidak otomatis mencoba CPU, tidak mengubah timeout Stage 2. OOM/limit resource ditangani dengan terminate process group dan Failed, evidence utuh. Membaca available RAM/disk saja bukan bukti cukup VRAM atau aman menjalankan job.

| Risiko | Keputusan mitigasi |
|---|---|
| Fondasi kreatif terlalu lama | M3 berdiri sendiri dengan fixture; B hanya gate integrasi resmi, C/D/E bukan blocker render manual |
| Prototype dibuang karena kontrak berbeda | Golden fixture B, satu production planner/registry, adapter fixture terpisah; review freeze contract sebelum coding |
| Aset tak siap/hak pakai | Robot procedural asli, rekaman berizin, registry/hash, arbitrary model import deferred |
| AI/prompt injection atau media exploit | Closed enum/validator, no-code/no-shell, bounded media subprocess, OS isolation, no-egress dan environment allowlist |
| Data lama/backup rusak | Workspace baru, immutable snapshot, strict per-version reader, restore test, no autorewrite/cleanup |
| GPU contention/thermal/timeout | Render serial, admission lintas kandidat dan window aman, measurable deadline, stop/retry eksplisit |
| Sync drift/continuity/animasi kurang natural | Frame batas absolut, master mux sekali, cue dan visual checks, state binding, review manusia |
| Scope membesar ke lip-sync/movie/editor | M3 jelas, M6 terukur, fitur lanjut tetap DEFERRED, bukan klaim sudah selesai |

## 9. Penyusunan ulang Stage 4 dan roadmap paling efisien

### 9.1. Yang dipertahankan, disederhanakan, dan ditunda

| Bagian rencana lama | Rekomendasi baru (perlu izin) | Alasan dan gate yang tidak boleh hilang |
|---|---|---|
| B: kontrak dan model data | Ambil freeze kontrak, golden fixture, provenance, asset refs dan approval semantics paling awal. Kerjakan migrasi 18 tabel, version gate, backup v2, editor manual dasar dan continuity sebelum integrasi M6 | Jangan hapus 18 tabel atau ubah v0 di plan ini; tabel provider disiapkan inert jika B disetujui, tanpa fitur jaringan. DB/revisi/nonce/scope, revoke atomik dan restore tetap wajib |
| E dasar: profil, karakter/lokasi | Dahulukan profil dasar, ID/revisi, media binding dasar yang perlu untuk B/M6. Satu story robot manual cukup untuk video pertama, profil kedua tetap bagian acceptance lengkap kemudian | Pisahkan genre dari render capability; profil kendaraan/edukasi dalam Stage 4 tetap target U11/C08; tidak klaim engine dukung keduanya hanya dari robot |
| C: dua template offline deterministik | Tidak perlu sebelum M3. Kerjakan setelah/selang-seling milestone produksi sesuai prioritas; gunakan action catalog produksi sebagai informasi capability advisory, bukan memaksa seluruh cerita render-ready | Tetap dua profil, tiga variasi bermakna, seed uint64/reproduksibilitas, no-egress, recovery; jangan buang kontinuitas atau ganti jadi hard-coded satu dongeng |
| D1: online teks | Tunda sampai offline/manual video terbukti, atau paralel setelah C jika tenaga cukup. Mock dahulu, UI/config minimal, tidak mengorbankan TLS/SSRF/secret/budget | Tidak wajib untuk M3/M6 manual; C04–C07/C18, U07–U09/U21 tetap harus diuji sebelum klaim mode online siap |
| E lanjut: preset/lokasi/kombinasi media, lintas mode | Dahulukan binding/referensi audio/model yang diperlukan M6; tunda banyak preset, galeri template luas, partial regeneration UI kaya. Tes campuran tiga mode setelah C/D1 tersedia | Riwayat manual/kanon, immutable revisions, optimistic concurrency dan regression tidak ditunda dari fitur yang sudah diaktifkan |
| D2, provider nyata | Tunda opsional, izin layanan terpisah, tidak perlu untuk robot/narasi lokal | Seluruh guardrail harga/kuota/privacy dan C21–C23 tetap; mock bukan bukti provider nyata |
| F/G/H | Tarik audio/planner, subset 3D, renderer, assembler/validator dan recovery pendek ke M1–M6. Slideshow F terpisah dan G durasi panjang sesudahnya. H tetap opsional | Tidak menghapus U13–U17, benchmark panjang/segmented encoding, precision lip-sync, rig lain, browser editor, local AI/TTS dan OS portability tetap backlog |

### 9.2. Urutan kerja usulan

1. Persetujuan dokumen ini dan izin scope kandidat baru. Verifikasi baseline/readiness dan freeze bagian antarmuka kontrak B (golden fixture, ID/approval, binding, timebase dan batas versi). Jangan mengaktifkan production.
2. Jalur A: B sisanya (migrasi, backup, editor manual, karakter/lokasi, continuity). Jalur P: M1–M3 (fixture 3D dan audio). Jika satu developer, setelah kontrak awal B, utamakan P sampai M3 sebelum fitur kreatif tambahan; tetap selesaikan B sebelum enqueue cerita resmi. Jika dua developer, paralel file terpisah.
3. Checkpoint M3: tampilkan MP4 cerita nyata, ukur kapasitas, minta review. Jika visual/cerita belum diterima, iterasi scope robot/narasi/preset lebih dahulu. Jangan menunda output ini hanya untuk menambah provider.
4. Lanjut M4/M5 dan selesaikan B + media binding E minimum. C boleh berkembang paralel menggunakan kontrak yang sama. D1 mock setelah C sesuai rencana lama, tidak menjadi blocker video manual.
5. M6 integrasi setelah gate B, backup/launcher/dispatcher dan recovery lulus. Jika C/D belum selesai, user dapat memiliki video dari jalur manual di kandidat; status mode lain belum siap. Lanjut C/D1 dan sisa E, lalu ulang tes lintas mode pada engine yang sama, bukan membangun renderer baru.
6. Setelah evaluasi video pendek, baru tentukan lanjut F slideshow, G lebih panjang/rig lain, D2/real provider atau H. Benchmark 1–5 menit lalu 15/60+ menit sesuai izin; tidak menjanjikan 60 menit berdasarkan 20 detik.

### 9.3. Pemetaan acceptance yang tidak boleh dianggap hilang

| Gate rencana existing | Posisi dengan roadmap baru |
|---|---|
| C01–C03, U01/U02/U18 | B migrasi/backup terisolasi; M6 tambah validator produksi, restore dengan hash dan job histori. Baseline hash semua milestone |
| C08–C13, U03/U04/U10–U12 | B/E dasar, approval/kanon/kontrak bersama. M6 menguji parser/full compile dari approval; C13 handoff tanpa render tetap berlaku pada Stage 4 sendiri |
| C04–C07, C15, C18, C21–C23; U05–U09/U21 | C/D dan D2 opsional/izin nyata. M3 tidak meluluskan generator/provider; no-egress produksi sendiri wajib M1–M6 |
| C14/C16/C17/C19/C20; U19/U20 | Safety/regresi/timezone/UX pada fitur/lingkup yang diaktifkan; laporan keterbatasan browser dan OS, checkpoint stop aman |
| U13/U15 | M3 membuktikan narasi lokal 3D dan multi-scene/audio sync dalam fixture; M6 handoff/job 3D nyata. U13 dua mode dan U15 FFmpeg 2D penuh tetap parsial sampai dites. MP4 Blender yang di-encode FFmpeg bukan renderer slideshow 2D |
| U14/U16/U18 | M6 dispatch/retry/lock/recovery segmen/restore, versi lama tetap exact. M1–M5 tidak mengklaim integrasi worker/backup produksi |
| U17/U22 | Benchmark panjang, TTS/local AI/backend tambahan tetap DEFERRED. M5 approximate lip-sync bukan validasi fonem |

MVP produksi tidak mengubah definisi kelulusan Stage 4. Setelah C/D1/E selesai, uji tiga jalur campuran wajib: draft manual gambar/audio lokal, cerita offline, mock online; pilih media dan binding melalui validator/approval sama. Untuk membuktikan reuse, buat plan dari konten ekuivalen dan satu cerita alternatif yang didukung preset. Uji minimal keluaran video lintas mode sesuai U13 sebelum menandai acceptance penuh. Paket boleh valid kreatif tetapi belum render-ready bila action/media/profile tidak didukung. Tidak memaksa AI mengarang kode untuk menutup gap.

## 10. Integritas audit, batas izin, dan checkpoint

Baseline dibaca dari existing manifest, bukan dibuat ulang. Pemeriksaan awal `sha256sum --quiet -c stage2/baseline.sha256` dan `find stage1 -type f -print0 | sort -z | xargs -0 sha256sum | cmp stage2/baseline.sha256 -` lulus pada P dan S (manifest 186 file menurut laporan Stage 2). Fingerprint source metode §15.3 Stage 4, mengecualikan `.venv`, `data`, `__pycache__`, dua dokumen lama serta dokumen baru ini (supaya penambahan plan tidak mengubah hash source):

| Root | SHA-256 daftar hash terurut sebelum penulisan dokumen ini |
|---|---|
| P | `5d9504ef943062bcfe3d8d4e2bc40083657499340fad85d70421d648f99bbff9` |
| N/source | `b246929210ace9bd082cdcd6884c3808eb339710494459460e162e4fe71d76bb` |
| S | `348dfd99623ec394b1f556d768bb2b76933dd31bf6bb6f97111d38b562aeed65` |

Checksum dokumen yang tidak boleh berubah (sebelum penulisan):

| File pada P | SHA-256 |
|---|---|
| `STAGE4_PLAN.md` | `adf3b7102ffc91da4829315e0488f12c825d3ea23470d3cb25940ea677599a33` |
| `UNIVERSAL_CREATIVE_ENGINE_PLAN.md` | `bb277a0e5f911ad7c911e314c8df43406c863c697a7d8c2ed769e4f43dd5cbe2` |

Ulangi checksum akhir dan fingerprint dengan metode identik, periksa struktur dokumen, fragmen JSON, aritmetika frame/estimasi. Hasil verifikasi akhir disampaikan bersama laporan penyelesaian; tidak memakai hash dokumen baru dalam dirinya sendiri. Fingerprint hanya membuktikan cakupan file yang di-hash, bukan kondisi live DB/runtime/seluruh cache atau tidak adanya proses di namespace lain. Source bukan git repository; tidak mengandalkan `git diff` untuk bukti.

Verifikasi read-only setelah penulisan awal: 10 bagian bernomor, keenam milestone memuat file/dependensi/acceptance/tes/risiko/evidence dan estimasi; fragmen JSON berhasil diparse dengan penolakan duplicate key, rentang aksi/frame dan jumlah 480 frame sesuai formula, estimasi 5–9 serta 15–26 hari konsisten. Kedua checksum dokumen lama dan tiga fingerprint source sama persis dengan tabel. Manifest SHA-256 dan inventaris exact Stage 1 lulus juga pada N/source, selain P dan S. Pemeriksaan diulang setelah penyuntingan akhir. Ini pemeriksaan dokumen dan integritas, bukan regresi aplikasi atau validasi runtime fitur baru.

Sidecar existing N berikut teramati dan wajib dipertahankan: `/var/www/Project/testing/ai-creator-stage3b-phase5.Rp0CCi/tmp/history-smoke/data/studio.db-shm` (32.768 byte) dan `/var/www/Project/testing/ai-creator-stage3b-phase5.Rp0CCi/tmp/history-smoke/data/studio.db-wal` (0 byte). Tidak membuka DB untuk audit ini, tidak menghapus sidecar, workspace, cache, runtime, backup atau evidence.

Lingkup persetujuan yang direkomendasikan berikutnya: (a) freeze kontrak awal B dan pengembangan M1–M3 terisolasi dari S, robot procedural dan audio lokal berizin, (b) menyelesaikan B secara paralel/berselang, (c) review dan checkpoint M3 sebelum izin M4–M6. Izin unduh aset/model, instalasi, provider nyata, perubahan production, Windows VM, deployment atau OS portability tidak tersirat. Perlu persetujuan tambahan untuk setiap perluasan lingkup tersebut. Dokumen ini tidak memberi izin mengubah rencana Stage 4 yang telah ada.

**Status akhir perencanaan: semua fitur produksi baru NOT TESTED; izin implementasi PENDING.** Hanya `EARLY_VIDEO_PRODUCTION_PLAN.md` ditambahkan. Berhenti setelah verifikasi dokumen dan tunggu persetujuan pengguna. Tujuan berikutnya jika disetujui: MP4 karakter nyata secepatnya, video cerita pada M3, lalu integrasi aman pada M6 tanpa menunggu seluruh Stage 4–H.