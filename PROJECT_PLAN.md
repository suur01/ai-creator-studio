# AI Creatror Studio — Rencana Pengembangan

**Status:** rancangan untuk persetujuan. Belum ada implementasi, instalasi, aset, atau hasil render.

## 1. Kondisi lingkungan

| Komponen | Hasil pemeriksaan | Implikasi |
| --- | --- | --- |
| Workspace | Direktori kosong saat diperiksa; tidak ada repositori Git atau manifest dependensi | Proyek baru; inisialisasi Git menunggu persetujuan |
| OS dan perangkat keras | Ubuntu 26.04.1 LTS x86_64; 16 CPU logis; sekitar 15,5 GiB RAM; 458 GiB ruang kosong saat diperiksa | Mulai dengan satu render aktif; ukur waktu render dan pemakaian disk sebelum menambah paralelisme |
| GPU | NVIDIA GeForce RTX 3050, 6 GiB VRAM; driver 595.112.07 terdeteksi | Kandidat render GPU; kompatibilitas Blender headless belum diuji |
| Python dan database | Python 3.14.4; `sqlite3` stdlib dengan SQLite 3.46.1; `venv` dan `ensurepip` terdeteksi, tetapi `python3 -m pip` tidak tersedia | Pakai virtual environment setelah disetujui; verifikasi pembuatan environment dan kompatibilitas paket sebelum mengunci versi |
| Paket Python | Jinja2 dan pytest terdeteksi; Flask, FastAPI, Django, dan `bpy` tidak terdeteksi | Paket global bukan kontrak proyek; deklarasikan dependensi yang dipakai nanti |
| Blender | CLI tidak ditemukan di `PATH` | Perlu Blender, disarankan versi LTS yang dikunci setelah uji headless. Skrip menggunakan `bpy` dari Python bawaan Blender, bukan Python aplikasi |
| Video dan audio | FFmpeg dan ffprobe 8.0.1; encoder `libx264` dan `aac` terdaftar | Cukup untuk rencana ekspor MP4 H.264/AAC; encoding dan sinkronisasi belum diuji |
| Alat lain | Git 2.53.0, Node.js 22.23.2, npm 10.9.8 tersedia; CLI `sqlite3` tidak ditemukan | Node/npm dan CLI SQLite tidak diperlukan untuk MVP |

## 2. Arsitektur yang disarankan

**MVP lokal, satu pengguna, satu worker produksi.** Dashboard web dengan Flask, template Jinja2, dan JavaScript native untuk polling status. Flask diusulkan untuk routing dan formulir tanpa SPA; Jinja2 merupakan dependensi template Flask. Gunakan `sqlite3` untuk proyek, episode, konfigurasi nonrahasia, job, dan metadata artefak. Simpan audio, frame, dan MP4 di disk per episode dan per percobaan produksi.

- **Web:** dashboard proyek, manajemen episode, editor naskah, konfigurasi provider/model/suara, serta status dan hasil. Permintaan produksi membuat job di SQLite, bukan menunggu render di request HTTP.
- **Worker Python terpisah:** ambil satu job secara atomik, jalankan tahap produksi, simpan progres dan kesalahan. Simpan percobaan berikutnya terpisah; hasil lama tetap tersedia sampai hasil baru lolos validasi. Tandai job yang ditinggal worker sebagai terputus dan sediakan retry yang tidak menimpa hasil valid.
- **Provider AI:** mulai dengan satu integrasi teks dan satu TTS. Pisahkan konfigurasi provider (kredensial dan koneksi) dari pilihan model per kategori: teks, TTS, gambar, musik, dan efek suara. Simpan profil suara per karakter dengan rujukan ke provider/model TTS dan ID suara. Jangan anggap semua provider mendukung semua kategori.
- **Blender:** proses terpisah dalam mode background. Gunakan templat scene, kamera, dan rig untuk excavator kuning, dump truck biru, dan bulldozer oranye. Python aplikasi mengirim timeline JSON; skrip Blender mengubahnya menjadi keyframe dan merender urutan frame. MVP memakai aksi kendaraan terkurasi, bukan kode Blender yang ditulis AI.
- **FFmpeg/ffprobe:** normalisasi audio, baca durasi, lalu encode frame dan audio menjadi MP4. Simpan log dan tampilkan keluaran hanya setelah file lolos pemeriksaan stream dan durasi.

**Batas keamanan:** dashboard hanya di localhost pada MVP. Jangan simpan kunci API di Git, SQLite, atau log; simpan rujukan kredensial di SQLite dan nilai rahasia di luar workspace dengan akses terbatas. Tombol uji provider memakai endpoint yang dikendalikan adapter, timeout, dan pesan galat tanpa rahasia. Validasi keluaran AI terhadap skema; jangan jalankan sebagai kode. Panggil Blender dan FFmpeg dengan daftar argumen tanpa shell, serta batasi baca/tulis artefak ke direktori proyek yang dikelola aplikasi.

## 3. Alur audio-first

1. **Naskah:** AI menghasilkan cerita, scene, baris dialog, ID pembicara, dan saran aksi. Validasi ID karakter dan aksi; pengguna dapat meninjau dan mengedit sebelum produksi. Simpan revisi naskah serta snapshot konfigurasi model/suara untuk setiap job.
2. **Audio:** buat TTS per baris. Normalisasi dialog ke WAV PCM dengan format konsisten. Ukur durasi aktual tiap klip, susun jeda eksplisit, lalu buat trek dialog master. Jangan gunakan estimasi panjang teks sebagai patokan waktu.
3. **Timeline:** simpan posisi mulai dan akhir berdasarkan jumlah sampel trek master, lalu konversi ke frame absolut pada FPS tetap. Jangan membulatkan durasi setiap dialog secara terpisah agar selisih tidak terakumulasi. Jadwalkan kamera, gerakan kendaraan, dan reaksi berdasarkan timeline. Dialog menjadi patokan; musik dan efek suara opsional tidak menggesernya.
4. **Render:** Blender membaca timeline dan merender urutan frame dengan durasi yang mencakup seluruh audio. Mulai dengan 720p, 24 fps, dan satu scene pendek; pilih mesin render setelah uji headless dan ukur performanya. Jika jalur GPU tidak stabil, uji render CPU dengan resolusi rendah.
5. **Ekspor:** FFmpeg gabungkan frame dan audio menjadi MP4 H.264/AAC. ffprobe cek keberadaan stream, FPS, dan durasi. Target selisih akhir paling banyak satu frame pada timeline, dengan memperhitungkan padding encoder audio. Simpan manifest produksi, log, dan hasil; dashboard menampilkan status dan hasil valid terakhir.

## 4. Tahapan dan kriteria selesai

| Tahap | Lingkup | Kriteria selesai |
| --- | --- | --- |
| 0. Rencana (sekarang) | Inventaris lingkungan, arsitektur, tahapan | Hanya dokumen ini dibuat; tunggu persetujuan |
| 1. Uji jalur produksi lokal | Siapkan environment dan Blender LTS setelah persetujuan. Uji dengan satu scene sederhana dan audio uji non-AI, tanpa dashboard | Blender berjalan headless, pipeline bisa mengulang produksi, MP4 terbaca, dan sinkronisasi memenuhi target; catat runtime serta jalur CPU/GPU yang berhasil |
| 2. Proyek, episode, dan job | Dashboard, data SQLite, direktori artefak, status per tahap, retry, halaman hasil | Pengguna bisa membuat proyek/episode, menjalankan job, membaca kesalahan, dan membuka MP4; kegagalan tidak menimpa hasil valid |
| 3. Provider, model, suara, dan naskah | Tambah/edit/hapus/uji provider, pilihan model lima kategori sesuai kemampuan provider, suara per karakter, generator cerita/dialog dan tinjau naskah. Hubungkan teks dan TTS lebih dulu; kategori lain belum menjalankan generasi | Naskah valid dan dapat diedit; TTS memakai suara yang dipilih; penghapusan provider yang masih dirujuk ditolak sampai rujukan diganti; kunci API tidak muncul di UI atau log |
| 4. MVP episode otomatis | Tiga karakter dan aksi dasar; pipeline naskah disetujui hingga MP4, progres audio/render/ekspor | Satu episode 15–30 detik dengan tiga karakter dapat diproduksi dari dashboard; pergantian dialog dan aksi mengikuti audio; retry berhasil pada kegagalan teruji |
| 5. Perluasan media dan kualitas | Aktifkan integrasi gambar untuk aset pendukung, musik dan efek suara untuk mixing; tambah variasi adegan setelah pipeline stabil | Episode tetap bisa selesai tanpa media opsional; sumber dan lisensi aset tercatat; mixing tidak menutupi dialog atau mengubah timing |

## 5. Dependensi dan batas MVP

- **Perlu setelah persetujuan:** Blender LTS untuk render dan Flask untuk dashboard (baru tahap 2). Buat virtual environment dan kunci versi setelah uji kompatibilitas. FFmpeg, ffprobe, dan SQLite sudah tersedia. Mulai dari HTTP stdlib untuk adapter AI; tambah SDK hanya jika kebutuhan provider membenarkannya.
- **Belum perlu:** React, Redis, Celery, PostgreSQL, Docker, worker paralel, login multi-user, lip-sync fonem, dan generasi model 3D. Ukur hambatan sebelum menambah komponen.
- **Risiko awal:** biaya dan batas request provider, kompatibilitas Python 3.14, serta render headless dan VRAM. Uji provider dengan permintaan kecil; catat batas biaya, waktu render, dan penggunaan disk sebelum memperpanjang episode. Konfirmasi hak penggunaan suara, musik, dan aset untuk publikasi.

**Keputusan berikutnya:** persetujuan rencana membuka tahap 1 saja. Pemilihan versi Blender dan cara pemasangannya dibahas sebelum instalasi. Dashboard dan integrasi AI menunggu hasil uji jalur produksi lokal.