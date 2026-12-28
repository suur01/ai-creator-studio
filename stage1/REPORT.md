# Tahap 1 — Uji jalur produksi lokal

Status: **LULUS**. Tahap 2 belum dimulai.

## Environment dan instalasi

- Ubuntu 26.04.1 LTS x86_64, 16 CPU logis, NVIDIA RTX 3050 6 GiB, driver 595.112.07.
- Blender 4.5.18 LTS, build `4b433dc91dcc`, Python internal 3.11.15. Rilis patch terbaru pada cabang 4.5 saat pemeriksaan indeks resmi.
- Python sistem 3.14.4 menjalankan Blender melalui `subprocess`, tanpa `shell=True` atau impor `bpy` dari Python sistem.
- FFmpeg/ffprobe 8.0.1, H.264/AAC tersedia.
- `venv` dengan `ensurepip` berhasil diuji pada direktori sementara (pip 25.1.1); environment uji otomatis dihapus. Tidak ada paket aplikasi yang dipasang. Python sistem tetap tanpa pip.

Instalasi Blender memakai arsip resmi [Linux x64](https://download.blender.org/release/Blender4.5/blender-4.5.18-linux-x64.tar.xz), tanpa sudo atau perubahan PATH global. Arsip 377.791.068 byte lolos pemeriksaan [SHA-256 resmi](https://download.blender.org/release/Blender4.5/blender-4.5.18.sha256):

```text
1109ac2261edee8d1074283ddefc6f150a7590e1d6c73ac00144ce64cc81ffad
```

Binary: `/home/suur/.local/opt/blender-4.5.18-linux-x64/blender` (instalasi 1,2 GiB). `ldd` tidak melaporkan pustaka hilang. Panduan: [Installing on Linux](https://docs.blender.org/manual/en/4.5/getting_started/installing/linux.html).

## Ulangi pengujian

```bash
python3 /var/www/Project/testing/ai-creator-studio/stage1/run_test.py --device CUDA
python3 /var/www/Project/testing/ai-creator-studio/stage1/run_test.py --device CPU
```

Gunakan `--blender /path/ke/blender` jika lokasi binary berbeda. Setiap percobaan membuat direktori baru di `/var/www/Project/testing/ai-creator-studio/stage1/runs/`. Log dan artefak tetap tersedia bila pengujian gagal. `result.json` berstatus PASS hanya setelah semua pemeriksaan berhasil.

## Scene dan audio-first

Kubus oranye melompat tiga kali di atas plane, dengan kamera ortografis dan lampu area. Audio sintetis non-AI: tiga nada pada 0,25; 1,00; dan 1,75 detik. WAV PCM 16-bit mono, 48 kHz, 98.400 sampel (2,05 detik). Durasi dan frame dihitung setelah WAV dibaca ulang. `ceil(98400 × 24 / 48000) = 50` frame. Puncak lompatan dijadwalkan di frame 7, 25, 43 (frame 1 = waktu 0).

Render Cycles 8 samples tanpa denoising, 1280×720, 24 fps, PNG. Kedua percobaan memakai `--background`, startup pabrik, tanpa DISPLAY dan WAYLAND_DISPLAY. FFmpeg menggabungkan semua frame dengan audio, tanpa `-shortest`, supaya akhir audio tidak terpotong.

## Hasil pengukuran

| Metrik | CUDA RTX 3050 | CPU (8 thread) |
|---|---:|---:|
| Render termasuk startup dan penyimpanan scene | 25,515 s | 54,007 s |
| Rata-rata waktu render per frame | 0,510 s | 1,080 s |
| Encoding MP4 | 0,415 s | 0,366 s |
| Decoding penuh | 0,114 s | 0,114 s |
| Peak RSS Blender (RAM) | 548 MiB | 404 MiB |
| CPU rata-rata (100% = satu CPU logis) | 111% | 743% |
| Swap | 0 | 0 |
| Ruang disk per percobaan | ~54 MiB | ~54 MiB |
| MP4 | 259.746 byte | 260.509 byte |

CUDA sekitar 2,12 kali lebih cepat. Peak alokasi perangkat pada log Cycles: 371,73 M (bukan pengukuran total peak VRAM driver). PNG sendiri memakai sekitar 53 MiB per percobaan. Angka ini hanya untuk scene uji, bukan estimasi karakter atau episode final.

Pengulangan pipeline CUDA dengan pemeriksaan cue otomatis terintegrasi juga PASS: render 24,464 s, encoding 0,366 s, 50 frame, durasi dan hasil sinkronisasi identik. Total direktori `stage1` setelah tiga percobaan sekitar 161 MiB.

## Validasi MP4

Kedua hasil: H.264, yuv420p, 1280×720, 24 fps, 50 frame; AAC mono 48 kHz. Stream mulai pada 0 detik. Durasi audio 2,050000 s, video 2,083333 s. Selisih 33,333 ms < satu frame (41,667 ms). Audio sumber tidak dipotong. Decoding AAC menghasilkan 99.328 sampel termasuk padding akhir (928 sampel lebih dari sumber); stream MP4 mencatat durasi audio yang benar.

Pemeriksaan tambahan pada MP4 ter-decode: lacak posisi warna kubus dan onset nada memakai ambang amplitudo. Kedua percobaan menghasilkan:

| Cue | Puncak visual | Onset audio terukur | Selisih |
|---|---:|---:|---:|
| 0,25 s | Frame 7 | 0,251375 s | 1,375 ms |
| 1,00 s | Frame 25 | 1,001146 s | 1,146 ms |
| 1,75 s | Frame 43 | 1,751000 s | 1,000 ms |

FFmpeg decoding penuh dengan `-xerror` berhasil; ffplay dengan driver SDL dummy dan `-autoexit -nodisp` juga keluar dengan kode 0 pada kedua video. Pemutaran fisik melalui layar/speaker tidak diuji. Frame 7 CUDA diperiksa secara visual; kubus, bayangan dan pencahayaan terlihat.

## Artefak

- CUDA: `/var/www/Project/testing/ai-creator-studio/stage1/runs/test-0hp3hedr/result.mp4`
- CPU: `/var/www/Project/testing/ai-creator-studio/stage1/runs/test-bm1tbvdn/result.mp4`
- CUDA pengulangan: `/var/www/Project/testing/ai-creator-studio/stage1/runs/test-p487vcps/result.mp4`

Masing-masing direktori berisi `audio.wav`, `timeline.json`, `test_scene.blend`, `frames/`, `audio_probe.json`, `video_probe.json`, `render_resources.txt`, `render.log`, `encode.log`, `decode.log`, dan `result.json`.

## Kendala dan rekomendasi

- Tidak ada blocker jalur produksi lokal. Python sistem tidak memiliki pip, tetapi pembuatan venv dengan pip berhasil. Kompatibilitas Flask belum diuji karena di luar Tahap 1.
- Pilih Cycles CUDA sebagai jalur awal, CPU sebagai fallback. Pertahankan satu worker render. Uji OptiX, denoising dan penggunaan VRAM aktual pada scene lebih kompleks nanti; belum ada benchmark kualitas produksi.
- Pertahankan timeline berbasis sampel, pemeriksaan stream/durasi, log dan artefak tiap percobaan. Ukur lagi kebutuhan penyimpanan saat episode diperpanjang; PNG mendominasi penggunaan disk.
- Jangan lanjut ke dashboard, integrasi AI atau karakter produksi sebelum persetujuan Tahap 2.