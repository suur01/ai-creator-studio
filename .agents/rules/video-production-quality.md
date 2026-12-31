

# STANDAR KUALITAS PRODUKSI VIDEO
## AI Creator Studio — Universal Production Engine

**Versi:** Revisi 2.0  
**Status:** Dokumen standar dan acuan audit teknis  
**Prioritas produksi awal:** Video Shorts 60–200 detik  
**Ketentuan:** Audit dan perencanaan terlebih dahulu. Implementasi memerlukan persetujuan terpisah.

---

## 1. Tujuan dan Prinsip Produksi

AI Creator Studio dikembangkan sebagai platform produksi video universal yang mampu menghasilkan video dari berbagai genre dengan kualitas yang layak dipublikasikan.

Studio bukan sekadar alat untuk menyusun gambar menjadi video. Studio harus memiliki kemampuan mengelola proses produksi secara menyeluruh, mulai dari input kreatif, persiapan aset, audio, storyboard, scene, animasi, rendering, finishing, sampai pemeriksaan kualitas hasil akhir.

### Pembagian tanggung jawab

**AI sebagai Creative Assistant**
- Membantu mengembangkan ide dan konsep.
- Menyusun cerita, naskah, storyboard, dialog, dan arahan visual.
- Membantu menyiapkan Production Blueprint.
- Memberikan rekomendasi dan mendeteksi kekurangan materi produksi.

**AI Creator Studio sebagai Production Engine**
- Memvalidasi materi produksi.
- Mengelola aset, audio, scene, kamera, animasi, dan timeline.
- Menentukan kebutuhan renderer.
- Menjalankan proses produksi secara otomatis.
- Mengelola preview, rendering, finishing, dan QC.
- Menghasilkan video final beserta bukti hasil produksinya.

**Python**
- Bertindak sebagai orchestrator.
- Mengatur proses produksi, validasi, job, integrasi renderer, dan pemulihan proses.

**Blender**
- Menjadi salah satu visual rendering engine untuk produksi 3D.
- Tidak boleh menjadi satu-satunya renderer untuk semua genre.

**FFmpeg**
- Digunakan untuk finishing audio-video, encoding, penggabungan, dan pemeriksaan media.

External AI provider boleh digunakan sebagai layanan tambahan, misalnya untuk TTS, ilustrasi, tekstur, atau kemampuan lain yang belum tersedia secara internal. Penggunaan layanan eksternal tidak boleh menjadi ketergantungan wajib untuk seluruh proses produksi.

---

## 2. Prioritas Produksi Awal: Video Shorts

Pada tahap awal pengembangan dan pembuktian kemampuan Studio, produksi difokuskan pada video Shorts.

### 2.1 Target durasi

Durasi video awal harus berada dalam rentang:

**60–200 detik.**

Studio harus mendukung pemilihan durasi di dalam rentang tersebut. Durasi aktual harus mengikuti kebutuhan cerita dan materi produksi, bukan dipaksakan agar semua video memiliki durasi yang sama.

Durasi ini merupakan prioritas profil produksi awal, bukan batas kemampuan permanen Studio.

### 2.2 Profil output awal

| Parameter | Target awal |
|---|---|
| Jenis konten | Video Shorts |
| Durasi | 60–200 detik |
| Orientasi | Vertikal 9:16 |
| Resolusi target | 1080 × 1920 |
| Frame rate | 30 FPS |
| Format akhir | MP4 |
| Video codec | H.264 atau codec lain yang sesuai |
| Audio | AAC |
| Audio sample rate | 48 kHz |
| Output | Siap diputar dan dipublikasikan |

Apabila perangkat atau renderer tidak mampu mencapai konfigurasi final secara stabil, Studio harus memberikan informasi yang jelas dan menyediakan pengaturan preview atau fallback. Jangan menyatakan hasil memenuhi target apabila spesifikasinya tidak terpenuhi.

### 2.3 Pengembangan profil berikutnya

Setelah produksi Shorts terbukti stabil, Studio dapat dikembangkan untuk:
- Video berdurasi panjang.
- Video edukasi.
- Video cerita berseri.
- Video arsitektur dan konstruksi.
- Video animasi kendaraan.
- Video simulasi.
- Format horizontal dan rasio lainnya.

Profil output harus terpisah dari genre konten.

---

## 3. Dua Jalur Input Produksi

Studio wajib mendukung dua jalur input utama.

Kedua jalur harus dapat digunakan secara mandiri dan berakhir pada pipeline produksi yang sama.

### 3.1 Jalur A — Audio First

ID jalur: `audio_first`

Jalur ini digunakan ketika pengguna memulai produksi dari ide, cerita, naskah, atau materi audio.

Alur:

1. Pengguna memasukkan ide, cerita, atau naskah.
2. AI membantu mengembangkan konsep dan naskah.
3. Naskah dibagi menjadi segmen atau shot.
4. Audio narasi, dialog, musik, dan SFX disiapkan.
5. Studio menganalisis durasi dan segmentasi audio.
6. Storyboard dan timing visual disusun berdasarkan audio.
7. Scene, objek, kamera, dan animasi disiapkan.
8. Visual disinkronkan dengan audio.
9. Preview diproduksi.
10. Pengguna melakukan review dan persetujuan.
11. Rendering final dan finishing.
12. QC akhir dan pengiriman video.

Audio First tetap menjadi jalur produksi yang didukung penuh.

### 3.2 Jalur B — Blueprint dan Asset First

ID jalur: `blueprint_asset_first`

Jalur ini digunakan ketika pengguna sudah memiliki paket produksi, misalnya ZIP / Folder yang berisi:
- Brief.
- Storyboard.
- Production Blueprint.
- `script.json`.
- `scene.json`.
- Gambar referensi.
- Model 3D.
- Texture.
- Audio narasi.
- Dialog.
- Musik.
- SFX.
- Aset produksi lainnya.

Alur:

1. Pengguna mengimpor ZIP atau paket produksi.
2. Studio membaca struktur paket.
3. Studio memvalidasi file dan dependensi.
4. Studio memeriksa Blueprint dan kompatibilitas schema.
5. Studio mengidentifikasi audio, storyboard, dan aset yang tersedia.
6. Studio mengidentifikasi kebutuhan yang belum terpenuhi.
7. Studio menyusun Execution Plan.
8. Studio mempersiapkan hanya materi yang memang belum tersedia.
9. Studio menjalankan produksi.
10. Preview, review, persetujuan, rendering final, dan QC.

Pengguna tidak boleh dipaksa mengulang seluruh proses kreatif jika paket yang diimpor sudah menyediakan materi yang diperlukan.

### 3.3 Aturan adaptasi input

| Kondisi input | Perilaku Studio |
|---|---|
| Audio tersedia | Gunakan audio sebagai referensi timing |
| Audio tidak tersedia | Siapkan audio sesuai kebutuhan proyek |
| Storyboard tersedia | Gunakan storyboard yang diberikan |
| Storyboard tidak tersedia | Siapkan storyboard berdasarkan Blueprint |
| Aset lengkap | Gunakan aset yang tersedia |
| Aset belum lengkap | Identifikasi dan siapkan kebutuhan yang kurang |
| Blueprint valid | Lanjutkan penyusunan Execution Plan |
| Blueprint tidak valid | Hentikan sebelum produksi dan tampilkan kesalahan |
| Aset rusak atau hilang | Tampilkan laporan dan jangan melanjutkan secara diam-diam |

### 3.4 Konvergensi kedua jalur

Kedua jalur harus berakhir pada fondasi yang sama:

`Input Adapter → Validator → Universal Production Blueprint → Execution Plan → Shared Production Engine → Renderer → Finishing → QC → Final Output`

Tidak boleh ada dua mesin produksi yang berjalan sendiri-sendiri.

---

## 4. Pemisahan Genre, Renderer, dan Output Profile

Studio harus memisahkan tiga konsep berikut.

### Genre

Menjelaskan jenis atau tema konten:
- Coloring.
- Architecture.
- Vehicle.
- 2D / Stickman.
- 3D Cartoon.
- Blocky / Game-style.
- Simulation.

### Renderer

Menjelaskan teknologi atau metode yang digunakan untuk menghasilkan visual.

Renderer dapat berupa:
- 2D renderer.
- 2D/2.5D renderer.
- Blender 3D renderer.
- Vehicle animation renderer.
- Simulation renderer.
- Renderer lain yang dapat ditambahkan melalui registry.

### Output Profile

Menjelaskan spesifikasi hasil video:
- Shorts.
- Full Video.
- Horizontal.
- Vertical.
- Resolusi.
- FPS.
- Durasi.
- Codec.

Contoh:

Tema mobil dapat diproduksi sebagai:
- Video mewarnai mobil.
- Ilustrasi 2D mobil.
- Animasi 3D kendaraan.
- Simulasi kendaraan.

Karena itu, genre tidak boleh dipetakan secara kaku ke satu renderer.

Renderer Registry harus mendeskripsikan kemampuan renderer, kebutuhan aset, batasan, dan kompatibilitasnya.

---

## 5. Universal Production Blueprint

Production Blueprint merupakan dokumen yang menyimpan maksud dan keputusan kreatif proyek.

Blueprint bukan Execution Plan.

Blueprint harus dapat memuat informasi seperti:
- Identitas proyek.
- Genre dan tema.
- Tujuan video.
- Target penonton.
- Durasi target.
- Output profile.
- Gaya visual.
- Referensi visual.
- Naskah.
- Dialog.
- Storyboard.
- Scene.
- Shot.
- Audio.
- Aset.
- Transisi.
- Arahan kamera.
- Gerakan objek.
- Ketentuan kontinuitas.

Blueprint harus memiliki schema dan versi yang jelas.

### Kompatibilitas format lama

Studio harus mempertahankan kemampuan membaca format lama yang menggunakan:
- `shots`
- `scenes`

Perbedaan struktur tersebut harus ditangani melalui adapter atau normalizer.

Jangan mengharuskan semua proyek lama diubah secara langsung tanpa pemeriksaan kompatibilitas dan perlindungan data.

---

## 6. Execution Plan

Execution Plan merupakan hasil terjemahan Blueprint menjadi instruksi teknis yang dapat dieksekusi secara konsisten.

Execution Plan harus mencakup:
- Renderer yang dipilih.
- Aset yang digunakan.
- Aset yang perlu disiapkan.
- Timeline.
- Frame range.
- Durasi setiap shot.
- Konfigurasi scene.
- Kamera.
- Animasi.
- Audio.
- Transisi.
- Resolusi.
- FPS.
- Pengaturan render.
- Urutan job.
- Dependensi.
- Ketentuan finishing.
- QC requirements.

Execution Plan harus bersifat deterministik selama Blueprint, aset, konfigurasi, dan versi dependensi tidak berubah.

### Persyaratan penting

Web UI dan CLI harus menghasilkan Execution Plan yang sama dari input Blueprint dan konfigurasi yang sama.

Web dan CLI tidak boleh memiliki logika produksi berbeda yang menghasilkan output atau timeline berbeda tanpa alasan yang terdokumentasi.

Registry saja tidak cukup untuk menyelesaikan perbedaan ini. Orchestration dan Execution Plan harus menjadi sumber instruksi produksi bersama.

---

## 7. Standar Audio First dan Audio Production

Untuk jalur Audio First:

- Naskah dibagi menjadi segmen yang sesuai dengan kebutuhan cerita.
- Segmen sekitar 5–10 detik dapat digunakan sebagai panduan awal, bukan aturan mutlak.
- Audio disiapkan sebelum visual yang membutuhkan timing audio dikunci.
- Durasi audio digunakan untuk menentukan durasi scene dan frame.
- Dialog antar karakter harus dapat dipisahkan berdasarkan karakter.
- Musik, ambience, dan SFX harus memiliki timing yang jelas.

Untuk jalur Blueprint Asset First, audio yang sudah tersedia harus dipertahankan dan digunakan sesuai spesifikasi paket.

### TTS

Provider TTS harus bersifat modular.

Untuk narasi Bahasa Indonesia, provider yang telah tersedia dan lolos pengujian dapat digunakan, termasuk:
- `arbotts` dengan voice yang didukung.
- Rekaman suara asli.
- Custom audio.
- Local TTS.

Jangan menganggap provider tertentu selalu tersedia atau memiliki hak komersial yang aman.

Setiap provider dan aset harus diperiksa:
- Lisensi.
- Hak penggunaan komersial.
- Batasan penggunaan.
- Biaya.
- Ketersediaan.
- Kebijakan penyimpanan data.

Hindari mengklaim Piper `id_ID-news_tts-medium` aman untuk komersial tanpa verifikasi lisensi yang sesuai.

---

## 8. Konsistensi Visual dan Storyboard

Untuk adegan berurutan dengan karakter atau lokasi yang sama, Studio harus menjaga kontinuitas visual.

Gunakan:
- Storyboard Grid 2×2 atau 3×2 jika sesuai.
- Gambar referensi utama.
- Character reference.
- Object reference.
- Environment reference.
- Material reference.
- Lighting reference.

Field seperti berikut dapat digunakan jika sesuai dengan schema proyek:

`grid: {"rows": 2, "cols": 2, "index": 0}`

Fungsi pemotongan storyboard harus memastikan panel diambil secara benar dan tidak merusak komposisi.

Jangan menggunakan geometri primitif Blender sederhana sebagai pengganti objek kompleks atau visual fotorealistis.

Gunakan aset yang sesuai dengan genre:
- Model 3D.
- PBR material.
- Texture.
- Ilustrasi.
- Foto berizin.
- Aset AI.
- Footage asli.

Gerakan gambar statis tidak boleh dianggap sebagai animasi objek 3D yang sesungguhnya jika brief meminta gerakan fisik nyata.

---

## 9. Prompting Sinematografi dan Kontrol Gerak

Prompt visual harus menjelaskan kebutuhan visual secara konkret.

Hindari hanya menggunakan kata-kata seperti:
- Hyperrealistic.
- 8K.
- Masterpiece.
- Ultra quality.

Arahan visual harus menjelaskan:
- Subjek.
- Lingkungan.
- Komposisi.
- Kamera.
- Lensa.
- Pencahayaan.
- Material.
- Arah gerakan.
- Kecepatan gerakan.
- Hubungan objek dengan lingkungan.

Contoh parameter sinematografi:
- 35mm / 50mm lens.
- Shallow depth of field.
- Golden hour.
- Overcast daylight.
- Soft shadows.
- Natural motion blur.

Untuk klip video atau Image-to-Video:
- Utamakan satu aksi utama dalam satu shot.
- Gerakan kamera harus terkontrol.
- Hindari gerakan berlebihan.
- Pergantian shot mengikuti struktur cerita dan audio.
- Gunakan cut atau cross-dissolve jika sesuai kebutuhan visual.

Transisi tidak boleh diterapkan secara otomatis hanya karena tersedia.

---

## 10. Local Production Engine

Python menjadi production orchestrator.

Blender menjadi renderer 3D.

FFmpeg menjadi finishing engine.

Semua proses yang memungkinkan harus dapat dijalankan secara otomatis melalui Python.

### Ketentuan

- Blender dijalankan melalui background mode untuk rendering otomatis.
- Rendering lokal tidak boleh bergantung pada layanan cloud.
- TTS cloud boleh digunakan sebagai provider opsional.
- Custom audio dan local TTS harus didukung.
- Provider harus dapat diganti tanpa mengubah business logic utama.
- API key hanya dikelola di backend.
- API key tidak boleh ditampilkan pada frontend atau log.
- Biaya dan penggunaan provider harus dapat dipantau.

### Adaptive Rendering

- Eevee menjadi pilihan default untuk produksi reguler jika sesuai.
- Cycles digunakan untuk kebutuhan visual tertentu.
- Gunakan preview sebelum final rendering.
- Preview dan final harus menggunakan konfigurasi scene dan aset yang sama.
- Resolusi final mengikuti Output Profile.
- Gunakan GPU jika tersedia dan stabil.
- Sediakan fallback CPU jika GPU gagal.
- Batasi penggunaan VRAM dan RAM.
- Jangan menjalankan banyak proses Blender secara bersamaan tanpa pengukuran kapasitas.

Optimasi tidak boleh merusak kualitas visual yang sudah disetujui.

---

## 11. Asset Quality dan Consistency

Studio harus menyediakan sistem pengelolaan aset yang dapat digunakan kembali.

Setiap aset penting harus memiliki metadata:
- ID aset.
- Nama.
- Jenis.
- Sumber.
- Lisensi.
- Versi.
- Resolusi atau spesifikasi teknis.
- Dependensi.
- Status persetujuan.

Karakter dan objek utama harus memiliki identitas visual konsisten.

Jangan mengganti aset yang telah disetujui tanpa proses persetujuan atau regenerasi yang sesuai.

Aset kompleks tidak boleh digantikan dengan primitive geometry sederhana hanya demi mempercepat render.

---

## 12. Camera dan Animation

Setiap shot yang memerlukan kamera harus memiliki camera configuration yang jelas.

Informasi kamera dapat mencakup:
- Focal length.
- Position.
- Rotation.
- Target.
- Movement.
- Depth of field.
- Framing.

Setiap animasi harus memiliki:
- Start frame.
- End frame.
- Keyframe.
- Interpolasi.
- Arah gerakan.
- Hubungan dengan timeline.

Gerakan objek harus sesuai dengan lingkungan dan hukum gerak yang relevan.

### Ketentuan kendaraan

Animasi kendaraan harus memperhatikan:
- Rotasi roda.
- Steering.
- Ground contact.
- Shadow.
- Akselerasi.
- Deselerasi.
- Hubungan gerakan roda dengan perpindahan kendaraan.

Kendaraan tidak boleh terlihat melayang atau meluncur tanpa hubungan fisik yang sesuai.

---

## 13. Scene Isolation dan Recovery

Setiap shot atau unit render harus memiliki output dan metadata tersendiri jika diperlukan oleh renderer.

Simpan:
- Scene configuration.
- Render metadata.
- Asset dependency.
- Frame range.
- Status job.
- Error log.
- Waktu render.

Gunakan checkpoint untuk pemulihan proses.

Render yang sudah valid tidak boleh diulang tanpa alasan.

Jika terjadi kegagalan:
1. Identifikasi shot yang gagal.
2. Periksa dependensi.
3. Pertahankan hasil render yang valid.
4. Lanjutkan dari unit terakhir yang belum valid.
5. Catat error dan proses recovery.

Jangan menimpa baseline atau hasil produksi lama.

---

## 14. Validasi Sebelum Produksi (Preflight)

Studio wajib menjalankan validasi sebelum memulai proses yang memerlukan biaya atau waktu besar.

Preflight harus memeriksa:
- Blueprint schema.
- Ketersediaan renderer.
- Kesesuaian renderer dengan kebutuhan.
- Aset yang hilang.
- File yang rusak.
- Dependensi.
- Audio.
- Timeline.
- Frame range.
- Output profile.
- Kapasitas penyimpanan.
- Konfigurasi render.
- Kebutuhan provider eksternal.
- Potensi biaya eksternal.

Jika renderer belum tersedia, Studio harus mendeteksinya sebelum proses TTS atau rendering yang tidak perlu dijalankan.

Jika aset wajib belum tersedia, tampilkan laporan kekurangan.

Jika konfigurasi tidak valid, hentikan proses dan berikan pesan kesalahan yang dapat ditindaklanjuti.

Jangan menganggap produksi berhasil hanya karena job berhasil dibuat.

---

## 15. Preview dan Persetujuan Produksi

Preview merupakan tahap pemeriksaan sebelum final rendering.

Preview harus menggunakan Blueprint, aset, scene, dan Execution Plan yang sama dengan produksi final, kecuali terdapat perbedaan kualitas render yang memang dirancang dan didokumentasikan.

Preview harus memungkinkan pemeriksaan:
- Alur cerita.
- Urutan shot.
- Komposisi.
- Karakter dan objek.
- Gerakan.
- Audio.
- Timing.
- Transisi.
- Kontinuitas.

Pengguna harus dapat:
- Menyetujui preview.
- Meminta revisi.
- Mengganti aset.
- Mengubah scene.
- Memperbaiki audio.
- Meminta regenerasi bagian tertentu.

Jika aset, timeline, Blueprint, atau konfigurasi berubah setelah persetujuan preview, bagian yang terdampak harus melalui review ulang.

Persetujuan preview tidak otomatis berarti hasil final sudah lulus QC.

---

## 16. Audio dan Video Finishing

Semua audio harus mengikuti timeline produksi.

Studio harus mendukung:
- Audio transition.
- Crossfade jika diperlukan.
- Musik latar.
- Ambience.
- SFX.
- Dialog.
- Narasi.

Periksa:
- Clipping.
- Silence yang tidak disengaja.
- Audio terpotong.
- Audio terlalu keras atau terlalu pelan.
- Ketidaksesuaian durasi.
- Sinkronisasi audio-video.

FFmpeg harus menghasilkan output sesuai Output Profile.

Codec, resolusi, FPS, sample rate, dan spesifikasi audio harus diperiksa kembali setelah encoding.

---

## 17. Automated Quality Control

QC harus dilakukan pada hasil produksi final.

Pemeriksaan teknis wajib mencakup:

1. Preview storyboard validation.
2. Frame count validation.
3. Black frame detection.
4. Missing asset validation.
5. Audio duration validation.
6. FFprobe metadata validation.
7. Full FFmpeg decode validation.
8. Audio-video synchronization validation.
9. Actual playback validation.
10. Final output integrity validation.

### Technical QC

Memeriksa:
- Resolusi.
- FPS.
- Codec.
- Frame count.
- Durasi.
- Integritas file.
- Audio-video synchronization.
- Decode error.
- Audio specification.

### Visual QC

Memeriksa:
- Geometry.
- Material.
- Lighting.
- Shadow.
- Camera composition.
- Animation continuity.
- Character consistency.
- Object consistency.
- Texture.
- Rendering artifacts.
- Kesesuaian dengan brief dan storyboard.

Technical QC dan Visual QC harus dilaporkan secara terpisah.

Video yang dapat diputar belum tentu memiliki kualitas visual yang baik.

Status PASS hanya boleh diberikan jika seluruh pemeriksaan wajib yang berlaku telah berhasil.

Jika ada pemeriksaan yang tidak dapat dilakukan, status harus menyebutkan keterbatasannya dan tidak boleh menyamarkan hasilnya sebagai PASS.

---

## 18. Visual Quality dan Motion Continuity

Semua objek utama harus memiliki geometri yang sesuai dengan desain.

Validasi:
- Mesh topology.
- Normals.
- UV mapping.
- Material assignment.
- Polygon density.
- Texture resolution.
- External dependencies.

Material harus memiliki karakteristik yang sesuai:
- Metal.
- Glass.
- Rubber.
- Paint.
- Wood.
- Concrete.
- Terrain.

Lighting harus menjaga konsistensi antar-shot.

Gerakan objek harus:
- Mengikuti timeline.
- Memiliki hubungan spasial yang benar.
- Memiliki akselerasi dan deselerasi yang masuk akal.
- Menjaga kontak dengan lingkungan.
- Tidak mengalami perubahan posisi atau skala yang tidak disengaja.

Karakter, objek, material, dan lingkungan harus tetap konsisten pada adegan yang berhubungan.

---

## 19. Render Optimization

Studio harus mengukur kemampuan perangkat sebelum menentukan konfigurasi final.

Pengukuran meliputi:
- VRAM.
- RAM.
- CPU.
- GPU.
- Render time.
- Disk usage.
- Ukuran aset.
- Beban proses bersamaan.

Optimasi dapat menggunakan:
- Adaptive samples.
- Denoising.
- Texture optimization.
- Render layers.
- Collections.
- Asset reuse.
- Checkpoint.
- Incremental rendering.

Jangan mengorbankan detail visual penting hanya demi mempercepat render.

---

## 20. Production Storage dan Struktur Proyek

Semua proyek dan episode harus disimpan di luar repository aplikasi.

Lokasi contoh:

`../proyek-ai-creator-studio/<nama-proyek>/<bab>/`

Struktur proyek harus berisi data dan hasil produksi, bukan source code pipeline utama.

Contoh struktur:

```text
proyek-ai-creator-studio/
└── nama-proyek/
    └── bab-01/
        ├── project.json
        ├── brief/
        │   └── BRIEF.md
        ├── blueprint/
        │   └── production_blueprint.json
        ├── execution/
        │   └── execution_plan.json
        ├── script/
        │   ├── script.json
        │   └── scene.json
        ├── assets/
        │   ├── models/
        │   ├── textures/
        │   ├── environments/
        │   └── references/
        ├── storyboard/
        ├── audio/
        │   ├── narration/
        │   ├── dialogue/
        │   ├── music/
        │   ├── sfx/
        │   └── ambience/
        ├── render/
        │   ├── preview/
        │   ├── frames/
        │   └── shots/
        ├── output/
        │   └── final.mp4
        ├── qc/
        │   ├── ffprobe.json
        │   ├── qc_report.json
        │   ├── visual_qc.json
        │   └── preview_storyboard.jpg
        └── logs/
```

Python pipeline, renderer logic, camera module, asset preparation module, dan reusable production code harus berada dalam source code aplikasi, bukan di folder tema atau folder hasil produksi.

Folder proyek hanya menyimpan data, konfigurasi, aset, dan hasil produksi.

Jangan menghapus cache, baseline, fixture, runtime, workspace, atau evidence selama proses pengembangan dan validasi masih berlangsung.

---

## 21. Integrasi dan Reuse Antar Genre

Setiap genre dapat menggunakan renderer yang berbeda, tetapi harus menggunakan fondasi produksi bersama.

Komponen bersama minimal:
- Input Adapter.
- Blueprint Validator.
- Execution Plan Builder.
- Asset Management.
- Timeline Management.
- Audio Pipeline.
- Job Orchestrator.
- Renderer Registry.
- Preview.
- Finishing.
- QC.
- Output Delivery.

Jangan membuat pipeline terpisah untuk setiap tema.

Jangan membuat renderer khusus untuk satu tema apabila kemampuan tersebut sebenarnya dapat digunakan kembali.

### Pembuktian reuse

Kemampuan reuse harus dibuktikan melalui proyek yang berbeda.

Contoh pengujian:

1. Coloring sebagai baseline.
2. 2D/2.5D sebagai baseline.
3. Architecture rumah 10×15 sebagai pengujian campuran.
4. Architecture kedua dengan layout dan urutan berbeda untuk membuktikan reuse renderer.
5. Vehicle dengan animasi atau simulasi kendaraan yang sesungguhnya.

Video mewarnai mobil tidak boleh dianggap sebagai bukti bahwa renderer animasi atau simulasi kendaraan sudah berhasil.

---

## 22. Klasifikasi Status Kemampuan

Setiap fitur dan kemampuan harus memiliki klasifikasi yang jelas:

| Status | Arti |
|---|---|
| Proven by Output | Sudah terbukti menghasilkan output dan evidence |
| Exists in Code but Untested | Kode tersedia tetapi belum dibuktikan melalui produksi |
| Not Integrated | Kemampuan ada, tetapi belum terhubung ke pipeline utama |
| Not Available | Belum tersedia |

Jangan menyatakan suatu fitur sudah selesai hanya karena ada file Python atau fungsi yang namanya sesuai.

Keberadaan kode tidak sama dengan keberhasilan produksi.

Bukti keberhasilan harus mencakup hasil video, laporan QC, dan bukti pengujian yang relevan.

---

## 23. Strategi Pengujian

Pengujian dilakukan bertahap.

### Tahap A — Baseline

- Audit Coloring.
- Audit 2D/2.5D.
- Pastikan hasil lama tetap berfungsi.
- Jangan merusak baseline yang sudah ada.

### Tahap B — Keseragaman Eksekusi

- Uji input Blueprint yang sama melalui Web.
- Uji input Blueprint yang sama melalui CLI.
- Bandingkan Execution Plan.
- Pastikan hasil perencanaan dan konfigurasi produksinya konsisten.

### Tahap C — Architecture

Gunakan proyek rumah 10×15 sebagai pengujian campuran.

Periksa:
- Layout.
- Objek 3D.
- Kamera.
- Animasi.
- Audio.
- Transisi.
- Timeline.
- Final video.

### Tahap D — Architecture Reuse

Gunakan proyek rumah kedua dengan layout dan urutan yang berbeda.

Tujuannya membuktikan renderer Architecture dapat digunakan kembali tanpa menambahkan source code khusus tema.

### Tahap E — Vehicle

Uji produksi kendaraan dengan jenis pekerjaan yang jelas, misalnya animasi kendaraan atau simulasi.

Pastikan pengujian tidak hanya berupa video mewarnai mobil.

### Tahap F — Multi-Input

Uji kedua jalur:

- Audio First.
- Blueprint Asset First melalui ZIP.

Pastikan keduanya masuk ke shared pipeline yang sama.

---

## 24. Kriteria Penerimaan Produksi

Produksi dapat dinyatakan berhasil jika:

1. Input berhasil dibaca dan divalidasi.
2. Blueprint valid.
3. Execution Plan berhasil dibentuk.
4. Renderer yang dibutuhkan tersedia.
5. Aset wajib tersedia.
6. Preview berhasil diproduksi.
7. Preview telah melalui proses review.
8. Final render berhasil.
9. Finishing berhasil.
10. Technical QC lulus.
11. Visual QC lulus.
12. Video dapat diputar sampai selesai.
13. Durasi dan spesifikasi output sesuai profil.
14. Evidence dan laporan produksi tersimpan.
15. Tidak ada kerusakan terhadap baseline proyek sebelumnya.

Hasil yang hanya berupa gambar, storyboard, atau file MP4 yang dapat diputar tidak otomatis memenuhi seluruh kriteria penerimaan.

---

## 25. Instruksi Audit untuk Cline

Dokumen ini menjadi standar yang harus digunakan ketika mengaudit dan menyusun rencana pengembangan AI Creator Studio.

### Ruang lingkup pekerjaan saat ini

Cline hanya diminta melakukan:

1. Membaca dan memahami dokumen standar ini.
2. Mengaudit implementasi AI Creator Studio yang sudah ada.
3. Mengidentifikasi komponen yang sudah tersedia.
4. Mengidentifikasi komponen yang belum terintegrasi.
5. Memeriksa perbedaan jalur Web dan CLI.
6. Memeriksa kompatibilitas `shots` dan `scenes`.
7. Memeriksa implementasi Audio First.
8. Menilai kesiapan Blueprint Asset First.
9. Memeriksa renderer dan registry.
10. Menilai kesiapan shared Execution Plan.
11. Menilai kesiapan Preview, Approval, dan QC.
12. Menyusun rencana teknis bertahap.

### Temuan yang harus diperiksa secara khusus

Periksa kemungkinan masalah berikut dan verifikasi langsung terhadap kode aktual:

- `produce.py` menjalankan audio sebelum pemilihan renderer.
- `audio_pipeline.py` membaca `spec['shots']`, sementara Blueprint lain menggunakan `scenes`.
- `creative_service.py` menggunakan registry berbeda dari CLI.
- Web dan CLI memiliki jalur penyusunan timeline atau finishing yang berbeda.
- Renderer Architecture belum benar-benar terintegrasi.
- Kode helper Blender masih terikat pada tema tertentu.
- Belum tersedia normalisasi Blueprint universal.
- Belum tersedia Execution Plan bersama yang digunakan Web dan CLI.
- Validasi sebelum TTS atau rendering belum lengkap.
- QC teknis dan visual belum sepenuhnya terpisah.

Semua poin di atas adalah target pemeriksaan, bukan kesimpulan yang boleh diterima tanpa verifikasi.

### Dokumen hasil audit

Cline harus membuat dokumen audit yang memuat:

- Struktur aplikasi saat ini.
- Arsitektur aktual.
- Daftar modul dan tanggung jawab.
- Kondisi setiap renderer.
- Kondisi Audio First.
- Kondisi Blueprint Asset First.
- Kondisi Web dan CLI.
- Kondisi Execution Plan.
- Kondisi Preview dan Approval.
- Kondisi QC.
- Masalah dan risiko.
- Bukti file dan lokasi kode.
- Klasifikasi status kemampuan.
- Rencana perbaikan.
- Tahapan implementasi.
- Strategi pengujian.
- Kriteria penerimaan.

Setiap rekomendasi harus menyebutkan komponen yang akan dipertahankan, diperbaiki, diintegrasikan, atau dibuat baru.

Hindari membuat ulang komponen yang sebenarnya sudah tersedia.

---

## 26. Batasan Pekerjaan dan Perlindungan Proyek

**Persetujuan untuk membaca dokumen dan menyusun audit bukan persetujuan untuk implementasi.**

Sebelum ada persetujuan terpisah, Cline dilarang:

- Mengubah source code.
- Membuat atau menjalankan migrasi database.
- Memindahkan file.
- Menghapus file.
- Menghapus workspace.
- Menghapus cache.
- Menghapus runtime.
- Menghapus fixture.
- Menghapus baseline.
- Menghapus evidence.
- Melakukan cleanup.
- Mengubah provider atau API key.
- Menjalankan produksi atau final render.
- Mengubah konfigurasi produksi.

Semua workspace dan hasil pengujian lama harus dipertahankan.

Jika ditemukan masalah, dokumentasikan terlebih dahulu. Jangan memperbaiki secara langsung sebelum rencana diperiksa dan disetujui.

---

## 27. Instruksi Akhir

Prioritas utama bukan menambah banyak fitur atau renderer baru.

Prioritas utama adalah membangun fondasi produksi yang benar-benar terintegrasi.

AI Creator Studio harus mampu menerima dua jenis input, mengubahnya menjadi Blueprint yang terstandar, membentuk Execution Plan yang konsisten, menjalankan produksi melalui engine bersama, dan menghasilkan video final dengan kualitas yang dapat dibuktikan.

Mulai dari produksi Shorts 60–200 detik sebagai target pembuktian awal.

Jangan mengorbankan arsitektur universal demi membuat satu demo yang tampak berhasil.

Jangan mengklaim kemampuan yang belum dibuktikan melalui output dan evidence.

**Tugas saat ini: audit menyeluruh dan susun rencana teknis. Berhenti setelah dokumen rencana selesai dan menunggu persetujuan pengguna. Jangan melakukan implementasi.**

