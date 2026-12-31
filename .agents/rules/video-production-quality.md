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




# ADVANCED VISUAL QUALITY & ANIMATION STANDARD

## 13. Geometry & Asset Validation

- All major objects must use appropriate 3D geometry.
- Model proportions must match the intended real-world
  object or approved stylized design.
- Validate mesh topology, normals, UV mapping
  and material assignments.
- Use suitable polygon density based on camera distance.
- Avoid visible geometry artifacts, intersections
  and missing surfaces.
- Texture resolution must be appropriate for
  the final output resolution and camera distance.
- Validate all external asset dependencies.

## 14. Physically Based Rendering

- Use physically plausible material properties.
- Validate roughness, metallic, transmission,
  normal and displacement settings.
- Glass, rubber, metal, paint and terrain
  must have different material characteristics.
- Avoid excessive metallic values and artificial
  reflections.
- Use consistent exposure and color management.
- Preserve natural highlight and shadow details.

## 15. Environment & Lighting

- Environment must have appropriate spatial depth.
- Use realistic terrain, vegetation and ground details.
- Avoid repetitive asset placement that creates
  an artificial appearance.
- Lighting direction must remain consistent
  within continuous scenes.
- Use HDRI and additional lights appropriately.
- Validate contact shadows and object grounding.
- Use atmospheric effects only when appropriate.

## 16. Motion & Physical Continuity

- Use actual 3D animation for moving subjects.
- Object movement must follow the scene timeline.
- Maintain correct spatial relationships.
- Validate acceleration, deceleration and rotation.
- Vehicles must maintain ground contact.
- Wheel rotation must correspond to vehicle movement.
- Camera motion must remain intentional and smooth.
- Avoid using static image movement as a substitute
  for actual animation when object motion is required.

## 17. Visual Continuity

- Preserve character and object identity.
- Preserve material and environment configuration.
- Maintain lighting continuity across connected shots.
- Use shot-to-shot visual references.
- Prevent sudden changes in object scale,
  proportions, colors and positions.
- Validate continuity before final assembly.

## 18. Technical & Visual Quality Gates

Technical QC:
- Resolution and frame rate.
- Video and audio codec.
- Frame count and duration.
- Missing or corrupted frames.
- Full media decode.
- Audio-video synchronization.
- Output file integrity.

Visual QC:
- Geometry and material integrity.
- Lighting and shadow quality.
- Camera composition.
- Animation continuity.
- Object identity consistency.
- Texture and asset integrity.
- Visible rendering artifacts.

Technical QC and Visual QC must be reported
separately.

A technically valid video must not automatically
be considered visually approved.

## 19. Render Optimization

- Use render profiling before final production.
- Monitor VRAM, RAM and render time.
- Use adaptive samples and denoising where suitable.
- Apply texture optimization without destroying
  visible detail.
- Use render layers and collections where useful.
- Reuse validated assets and scene configurations.
- Preserve final quality when optimizing performance.
