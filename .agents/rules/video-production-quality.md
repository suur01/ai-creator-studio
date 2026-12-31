---
trigger: model_decision
description: Apply whenever planning, writing script.json, generating visuals/audio, or producing videos in AI Creator Studio.
---

# Standar Kualitas Produksi Video — AI Creator Studio

1. **Alur Audio First:**
   - Selalu kunci naskah per segmen (~5–10 detik/shot) dan sintesis/muat audio terlebih dahulu (`audio_pipeline.py`) agar `scene.json` mengunci durasi frame yang presisi sebelum visual dirender.
   - Untuk narasi Bahasa Indonesia komersial/natural, gunakan `"tts_provider": "arbotts"` (`"tts_voice": "nina-v3"` atau `"omar-v3"`) atau rekaman suara asli (`"audio_file"` per shot, `"tts_provider": "custom"`). Hindari mengklaim Piper `id_ID-news_tts-medium` aman untuk komersial (lisensi CC BY-NC-SA 4.0).

2. **Konsistensi Visual & Storyboard Grid:**
   - Untuk adegan berurutan dengan karakter/lokasi sama, gunakan **Storyboard Grid (`2x2` atau `3x2`)** atau satu gambar referensi utama agar pencahayaan, warna, dan bentuk tetap seragam.
   - Manfaatkan field `"grid": {"rows": 2, "cols": 2, "index": 0..3}` di `script.json` atau `split_storyboard_grid()` agar panel di-crop dan di-upscale rapi ke 1080p.
   - Jangan memakai kotak/primitif Blender sederhana untuk subjek fotorealistis; gunakan foto berizin, aset AI Image/Video (`asset_file` / `video_file`), atau model 3D detail.

3. **Prompting Sinematografi & Kontrol Gerak:**
   - Hindari kata kosong (*"hyperrealistic, 8k, masterpiece"*). Gunakan detail kamera & cahaya nyata (`35mm/50mm lens`, `shallow depth of field`, `golden hour / overcast daylight`, `soft shadows`, `slight film grain`, `natural motion blur`).
   - Untuk klip video (`video_file` / Image-to-Video), batasi **1 aksi utama + 1 gerakan kamera pelan** dan lakukan pergantian shot di jeda kalimat (*intentional cut* + *cross-dissolve* 8 frame).

4. **Grading, Sound Design & Quality Control:**
   - Jaga konsistensi warna antar-shot (`grade`: `daylight`, `golden_hour`, `deep_blue`) dan tambahkan `ambience` + `sfx` sinkron per timestamp bila relevan.
   - Selalu lakukan pemeriksaan `preview_storyboard.jpg`, `ffprobe`, full decode FFmpeg, dan pemutaran aktual video+audio sebelum menyatakan produksi selesai.
   - Simpan semua proyek/episode di luar repo (`../proyek-ai-creator-studio/<nama-proyek>/<bab>/`) dan jangan menimpa baseline versi sebelumnya.



# LOCAL PRODUCTION ENGINE RULES
# AI Creator Studio

## 5. Local Rendering Architecture

- Python bertindak sebagai production orchestrator.
- Blender bertindak sebagai visual rendering engine.
- FFmpeg bertindak sebagai audio/video finishing engine.
- Semua proses harus dapat dijalankan secara otomatis melalui Python.
- Blender dijalankan melalui background mode untuk rendering otomatis.
- Jangan bergantung pada layanan cloud untuk proses rendering lokal.
- TTS cloud diperbolehkan sebagai provider opsional.
- Sediakan dukungan custom audio dan local TTS.
- Validasi lisensi dan hak komersial setiap provider dan aset.

## 6. Adaptive Rendering

- Eevee menjadi renderer default untuk produksi reguler.
- Cycles digunakan secara selektif untuk kebutuhan visual tertentu.
- Gunakan render preview sebelum final rendering.
- Preview dan final harus menggunakan scene configuration
  dan asset yang sama.
- Resolusi final mengikuti profil produksi.
- Gunakan GPU jika tersedia dan stabil.
- Sediakan fallback CPU jika GPU gagal.
- Batasi penggunaan VRAM dan RAM.
- Jangan menjalankan banyak Blender render process
  secara bersamaan tanpa pengukuran kapasitas.

## 7. Asset Quality & Consistency

- Hindari primitive geometry untuk objek kompleks.
- Gunakan model 3D, PBR material, texture, atau
  aset visual yang sesuai dengan genre.
- Setiap karakter dan objek utama harus mempunyai
  identitas visual yang konsisten.
- Gunakan reusable asset library.
- Simpan asset metadata, source, license dan version.
- Jangan mengganti aset yang sudah disetujui
  tanpa persetujuan atau proses regenerasi.

## 8. Camera & Animation

- Setiap shot wajib memiliki camera configuration.
- Tentukan focal length, camera position,
  rotation, target dan movement.
- Gunakan prinsip sinematografi sesuai jenis konten.
- Setiap animasi harus memiliki start frame,
  end frame, dan interpolasi yang jelas.
- Hindari gerakan objek yang tidak memiliki
  hubungan fisik dengan lingkungan.
- Kendaraan wajib memperhatikan rotasi roda,
  steering, ground contact dan shadow.
- Hindari gerakan kamera berlebihan.

## 9. Scene Isolation & Recovery

- Setiap shot memiliki output render tersendiri.
- Simpan scene configuration dan render metadata.
- Gunakan checkpoint setiap selesai render.
- Render yang sudah valid tidak boleh diulang
  tanpa alasan.
- Jika terjadi kegagalan, lanjutkan dari shot
  terakhir yang belum valid.
- Jangan menimpa baseline atau hasil produksi lama.
- Catat error dan waktu render setiap shot.

## 10. Audio & Video Finishing

- Semua audio harus mengikuti timeline scene.
- Gunakan crossfade untuk audio transition jika diperlukan.
- Periksa clipping, silence yang tidak disengaja,
  dan audio yang terpotong.
- Gunakan ambience dan SFX secara proporsional.
- Pastikan loudness dan peak audio terkendali.
- FFmpeg harus menghasilkan output sesuai profil
  codec, resolution, FPS dan audio specification.

## 11. Automated Quality Control

Wajib menjalankan:

1. preview_storyboard.jpg validation.
2. Frame count validation.
3. Black frame detection.
4. Missing asset validation.
5. Audio duration validation.
6. FFprobe metadata validation.
7. Full FFmpeg decode validation.
8. Audio-video synchronization validation.
9. Actual playback validation.
10. Final output integrity validation.

Status produksi hanya boleh PASS jika seluruh
pemeriksaan wajib berhasil.

## 12. Production Storage

- Simpan proyek di luar repository.
- Struktur proyek dipisahkan per project dan episode.
- Simpan source, asset, scene, audio, render,
  preview dan final secara terorganisasi.
- Jangan menghapus cache, baseline, fixture,
  atau evidence selama tahap pengembangan
  dan validasi masih berlangsung.


proyek-ai-creator-studio/
└── [nama proyek]/
    └── bab-01/
        ├── project.json
        ├── script/
        │   ├── script.json
        │   └── scene.json
        ├── assets/
        │   ├── models/
        │   ├── textures/
        │   ├── environments/
        │   └── audio/
        ├── storyboard/
        ├── audio/
        │   ├── narration/
        │   ├── sfx/
        │   └── ambience/
        ├── blender/
        │   ├── scenes/
        │   └── scripts/
        ├── render/
        │   ├── preview/
        │   ├── frames/
        │   └── shots/
        ├── output/
        │   └── final.mp4
        ├── qc/
        │   ├── ffprobe.json
        │   ├── qc_report.json
        │   └── preview_storyboard.jpg
        └── logs/



# PHOTOREALISTIC PRODUCTION STANDARD

1. Photorealism must be achieved through actual
   3D geometry, physically based materials,
   realistic lighting and camera configuration.

2. Do not rely on render settings alone to
   compensate for low-quality 3D assets.

3. Use Blender Cycles for photorealistic final
   shots whenever hardware resources permit.

4. Use physically based materials:
   Base Color, Roughness, Metallic,
   Normal, Displacement and Clearcoat
   where applicable.

5. Use HDRI environment lighting and physically
   plausible light sources.

6. Use realistic camera focal lengths,
   depth of field, exposure and motion blur.

7. Environment assets must include realistic
   terrain, vegetation, ground materials,
   atmospheric depth and natural shadows.

8. Maintain object proportions and visual
   identity throughout every shot.

9. Use cinematic color grading consistently.

10. Avoid excessive sharpening, artificial
    reflections and unrealistic saturation.

11. Run preview renders and inspect material,
    lighting, shadow, geometry and camera quality
    before final production.

12. Use adaptive render quality according to
    available GPU VRAM and system RAM.

13. Never claim photorealistic quality based
    solely on the selected render engine.
    Quality must be evaluated from actual output.
