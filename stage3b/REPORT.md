# Stage 3B — Checkpoint 1: dependency và support matrix

**PARTIAL PASS — BLOCKED: chưa có môi trường Windows native và Linux clean OS.**
Ngày audit: 2026-12-21 (đồng hồ host). Không chuyển sang Tahap 2 tự động.

## Phạm vi và thay đổi

Chỉ thêm bốn file trong `stage3b/`:

| File | Mục đích |
|---|---|
| `package-candidates.json` | Danh mục ứng viên x64: URL phiên bản cố định, kích thước, SHA-256, nguồn hash, loại gói, layout executable, wheel ABI và allowlist HTTPS |
| `test_candidates.py` | Kiểm tra manifest, đủ bộ wheel đúng requirements cho hai OS và byte cache |
| `provider.example.json` | Mẫu cấu hình endpoint, provider mặc định `9router`, tùy chọn `openai-compatible`, chỉ tham chiếu tên biến chứa secret |
| `REPORT.md` | Bằng chứng và quyết định checkpoint |

Không sửa file có sẵn, kể cả kế hoạch, requirements, Stage 1–3A. Không thêm
bootstrap, UI, adapter platform, API client GPT hoặc tích hợp Stage 4. Không
đổi `.venv` production, Python hệ thống, PATH global, driver hoặc cấu hình VM.

## 1. Package matrix

Ứng viên CPython thường (không free-threaded), x86_64, Python 3.14.4; Blender
luôn 4.5.18 LTS. Bản Linux production hiện tại giữ nguyên. Python nội bộ Blender
3.11.15 không dùng cho dependency Flask.

| Thành phần | Linux | Windows x64 |
|---|---|---|
| Python | Astral python-build-standalone `3.14.4+20260408` (install_only) | Installer python.org `3.14.4-amd64.exe` |
| Blender | `blender-4.5.18-linux-x64.tar.xz` | `blender-4.5.18-windows-x64.zip` |
| FFmpeg/ffprobe | FFmpeg-Builds `n8.0.1-66-g27b8d1a017`, tag `autobuild-2026-02-28-12-59` | Gyan `8.0.1-essentials_build.zip`, tag `8.0.1` |
| Dependency app | 7 wheel đúng `requirements.txt`, MarkupSafe cp314 manylinux x86_64 | 7 wheel đúng versions trên, MarkupSafe cp314 win_amd64 |

FFmpeg Linux ứng viên là build snapshot nhánh 8.0, **không phải build Ubuntu
8.0.1-3ubuntu2** hiện chạy. Không tự thay runtime đang chạy. Gyan và FFmpeg-Builds
được liệt kê trên https://ffmpeg.org/download.html. Python managed Linux là
build bên thứ ba, không phải installer binary chính thức của PSF; dùng release
digest pin của dự án. Python Windows có SHA-256 chính thức và Sigstore bundle
được liệt kê trong release metadata; chưa xác minh Sigstore/Authenticode.

Nguồn hash: Blender official checksum file và release directory; Python
official release-file API; GitHub release asset SHA-256 từ repository publisher
cho Python Linux/FFmpeg; wheel theo `https://pypi.org/pypi/<name>/<version>/json`,
không yanked. Không tạo hash dự kiến từ chính byte download. Mọi file thực tế
được stream kiểm tra kích thước/hash rồi mới đổi tên từ `.part`. Blender Linux
tái sử dụng file cache Stage 1 và kiểm tra lại theo checksum chính thức.

Kết quả: **14/14** gói (6 runtime, 8 wheel gồm hai ABI MarkupSafe) khớp cả SHA-256
và kích thước. Không còn `.part`. Cache khoảng 1,1 GiB, giữ nguyên để tái sử dụng.
Danh mục là **CANDIDATES_NOT_APPROVED_FOR_INSTALLATION**: hash khớp không chứng
minh tương thích, không phải bảo đảm an toàn tuyệt đối, và chưa phải manifest
release đã duyệt. Trước phân phối cần review provenance/signature khi có,
security advisory, layout extraction, phụ thuộc OS và license/source offer.

### License sơ bộ

- Blender: GPL-2.0-or-later và license third-party trong archive; giữ notice.
- CPython: PSF và third-party licenses; dự án build standalone MPL-2.0.
- FFmpeg Linux: `ffmpeg -L` GPL-3.0-or-later; Windows archive chứa GPL v3.
  Cần xác nhận build Windows native, thành phần liên kết và đầy đủ nghĩa vụ
  phân phối source trước khi đóng gói phát hành.
- blinker MIT; click, Flask, itsdangerous, Jinja2, MarkupSafe, Werkzeug BSD-3-Clause,
  từ metadata/license text. Wheel đều chứa file license. pip MIT; giữ license
  đi kèm interpreter. Không bổ sung dependency ngoài runtime đã pin.

## 2. Môi trường thử và kiểm tra ứng viên

Host: Ubuntu 26.04.1 LTS x86_64, CPython 3.14.4, NVIDIA RTX 3050. Root thử
riêng mode 0700:

`/var/www/Project/testing/ai-creator-stage3b-phase1.9SBTu5/`

Cache ở thư mục `cache/` trong root này; không nằm dưới data hoặc baseline.
Tạo hai venv mới độc lập, không sửa venv production. Test offline qua network
namespace `unshare -Urn`, pip `--isolated --no-index --only-binary=:all:`
và `--require-hashes`, lock riêng từng platform sinh từ hash manifest.

| Test | Kết quả | Log trong root thử |
|---|---|---|
| Source/hash và byte download | PASS 14/14 | `package-download.log`, `candidate-check.log` |
| Fresh venv từ Python host + wheelhouse offline | PASS, pip check/import | `wheel-install.log` |
| Managed CPython từ archive đã xác minh, venv offline | PASS, Python 3.14.4, SQLite 3.50.4, OpenSSL 3.5.5, ensurepip 26.0.1 | `managed-python.log` |
| FFmpeg Linux portable | PASS, version/license, libx264/AAC, encode, ffprobe JSON, full decode | `candidate-ffmpeg.log` |
| Stage 3 với managed Python + FFmpeg portable | ALL STAGE3 CHECKS PASSED | `candidate-stage3.log`, `candidate-stage3-status.log` |
| Windows cp314 wheel resolution offline | PASS dry-run, **không phải chạy Windows** | `windows-wheel-resolution.log` |
| Fresh Linux OS / bootstrap khi không có Python | NOT TESTED | Chưa có VM/PC sạch |
| Windows native | BLOCKED / NOT TESTED | Chưa có môi trường thử được xác nhận |

Đã có VirtualBox VM tên `windows`, đang saved từ 2026-11-16, guest OS chưa
xác minh, ISO đã đăng ký không truy cập được, `/dev/vboxdrv` root-only, host
lúc audit còn khoảng 3,9 GiB RAM khả dụng. Không resume, discard saved state,
đổi VM, mount data production, hoặc nâng quyền. Cần Windows 11 x64 test VM/PC
riêng có quyền truy cập hợp lệ và đủ tài nguyên; clean Ubuntu x64 VM/PC riêng.
Venv sạch trên host không tương đương OS sạch. Windows render Blender, FFmpeg,
worker, SQLite/lock/security, backup/restore hai chiều đều chưa được kiểm thử.

## 3. Regresi Stage 1–3

Chạy lại suite gốc với runtime Linux hiện hành; Stage 1 sử dụng hai source
file copy nguyên vẹn vào root thử, Stage 2 dùng network namespace riêng và
STUDIO_DATA riêng do suite tạo; Stage 3 fixture riêng. Không chạm data thật.

| Suite | Kết quả |
|---|---|
| Stage 1 CUDA | PASS, exit 0, render 27.37 s |
| Stage 1 CPU | PASS, exit 0, render 52.756 s |
| Stage 2 | ALL CHECKS PASSED, exit 0 (CUDA/CPU, AV, retry, HTTP, lock, crash recovery) |
| Stage 3 | ALL STAGE3 CHECKS PASSED, exit 0 (asset formats, quota, symlink, CSRF, concurrency, failure injection, orphan) |

Bằng chứng `regression-status.log`, `stage1-CUDA.log`, `stage1-CPU.log`,
`stage2.log`, `stage3.log`. Stage 1–2 chưa chạy toàn suite với runtime managed
mới; giữ trạng thái ứng viên và yêu cầu gate đầy đủ trước activation.

Kiểm tra bảo vệ production: `final-integrity.log` xác nhận 186 file Stage 1,
66 artefact production, source Stage 1–3A, session key, backup DB và manifest
asset đều không đổi. So sánh projects/episodes/jobs/schema với backup trước
upload; DB `integrity_check=ok`, FK rỗng, WAL, 25 ID asset cùng kích thước,
checksum gốc, và tên asset đã rename khớp bằng chứng Stage 3A.
Lần đối chiếu đầu nhầm backup trước upload (0 asset) với dữ liệu sau upload
(25 asset); log `integrity-first-comparison.log` giữ lại. Đối chiếu lại bằng
manifest và ID thực tế Stage 3A thành công, không sửa dữ liệu để đạt PASS.
Flask PID 896410, worker PID 891709 không restart; HTTP dashboard 200.

## 4. GPT configuration only

Mẫu JSON chọn `9router` là provider hiện hành, `openai-compatible` là tùy chọn.
`base_url: null` có chủ ý vì endpoint thực tế không được cung cấp trong repo
hoặc yêu cầu; không đoán URL hoặc thay đổi endpoint đang sử dụng bên ngoài app.
Khi cấu hình thật: lưu URL bên ngoài source/frontend, cấm credential nằm trong
URL, chỉ lưu tham chiếu secret riêng (mẫu dùng tên biến môi trường), không
serialize/log giá trị secret. Mẫu không chứa key, không được app load, không
có request GPT, provider SDK, endpoint test hay Stage 4.

## 5. Checkpoint decision

Linux hiện hành: **PASS regression; production giữ nguyên**. Linux managed:
**component checks PASS, chưa READY cho clean-machine**. Windows: **NOT READY /
NOT TESTED**. Chưa phát hiện nhu cầu sửa nội bộ Stage 1; wrapper test Windows
sẽ cần xử lý `/usr/bin/time` mà không chỉnh baseline; nếu không thể đáp ứng,
dừng và xin quyết định. Windows còn thiếu process-tree/lock, `prlimit`, ACL,
reparse point và đường dẫn portable. Các thay đổi đó thuộc Tahap 3, chưa thực hiện.

Thiếu môi trường clean OS và review license/provenance/signature hoàn chỉnh
là điều kiện giữ checkpoint. Cần cung cấp Windows native và Linux sạch hoặc
thống nhất phạm vi checkpoint Linux-only tạm thời (không tuyên bố Windows READY).
Không bắt đầu Tahap 2, activation hoặc Stage 4 khi chưa có quyết định tiếp.

---

# Checkpoint 2 — Linux-first (2026-12-21, waktu host)

**PASS untuk setup kandidat Linux terisolasi; PARTIAL PASS untuk rencana Tahap 2.**
Pengguna menyetujui opsi B, bukan aktivasi atau pengabaian kriteria Windows.
Windows **NOT READY**. Tidak ada perubahan source Stage 1–3A atau konfigurasi
produksi. Tidak ada integrasi GPT/TTS, Stage 4, atau pekerjaan adapter Tahap 3.

## File

| File baru/diubah | Alasan |
|---|---|
| `/var/www/Project/testing/ai-creator-studio/stage3b/bootstrap.sh` (baru) | Entry point Linux non-root, independen Flask dan venv produksi |
| `/var/www/Project/testing/ai-creator-studio/stage3b/setup_linux.py` (baru) | Check/cache/setup/repair offline, lock, ekstraksi aman, venv pada path final, inventory, laporan |
| `/var/www/Project/testing/ai-creator-studio/stage3b/test_setup_linux.py` (baru) | Pengujian negatif lokal, termasuk cache rusak dan integritas runtime |
| `/var/www/Project/testing/ai-creator-studio/stage3b/REPORT.md` (append) | Bukti dan batas checkpoint |

Manifest kandidat tidak berubah; SHA-256 `bf099f3d50ab9bdadbd3bcf030c69c10fdca9ed4a76e3cf96109238215fea21a`
dipin di manager. Verifikasi ulang Tahap 1: 14/14 paket PASS. Tidak ada download
ulang atau request download baru. Status manifest tetap
`CANDIDATES_NOT_APPROVED_FOR_INSTALLATION`. Consent hanya untuk eksperimen
isolasi; manifest distribusi belum disetujui.

## Cara menggunakan (kandidat, bukan production)

Gunakan path workspace absolut baru atau workspace kandidat yang sudah punya
marker. Workspace harus milik user dengan mode 0700. Jangan memilih direktori
instalasi aplikasi, data, backup, atau cache sumber sebagai workspace.

```sh
S=/var/www/Project/testing/ai-creator-studio/stage3b/bootstrap.sh
C=/var/www/Project/testing/ai-creator-stage3b-phase1.9SBTu5/cache
W=/var/www/Project/testing/ai-creator-stage3b-phase2.W6vYzE/workspace
sh "$S" check --workspace "$W" --cache "$C"
sh "$S" cache --workspace "$W" --cache "$C"
sh "$S" setup --workspace "$W" --cache "$C" --accept-candidates
# Setelah cache privat lengkap, tidak perlu cache sumber:
sh "$S" repair --workspace "$W" --accept-candidates
```

`check`/`cache` melaporkan kondisi cache, OS, arsitektur, disk dan tool OS;
`check` memverifikasi inventory kandidat yang tercatat. `setup` memakai ulang
kandidat dengan inventory identik, lalu menjalankan probe ulang. `repair`
selalu membuat kandidat baru, bukan memperbaiki file kandidat lama in-place.
Tidak ada pointer aktif. `--accept-candidates` adalah persetujuan eksplisit
setup/repair. Tidak ada pilihan jaringan; seluruh install wheel menggunakan
lock hash, `--no-index`, wheels-only dan environment lokal yang dibatasi.

Cache privat menggunakan direktori SHA-256, salinan `.part` diverifikasi
sebelum publish. Cache sumber read-only. Kandidat lengkap ditandai receipt
inventory file/link plus hasil probe. Kandidat gagal atau partial dipertahankan.
Cache privat rusak ditolak; gunakan workspace baru dengan cache sumber
terverifikasi. Tidak ada penghapusan otomatis. Log progress di stdout,
laporan JSON per transaksi di `reports/setup-*/environment.json`. Output
mentah subprocess tidak disimpan oleh manager untuk mengurangi risiko secret.

## Hasil test

Root bukti mode 0700:
`/var/www/Project/testing/ai-creator-stage3b-phase2.W6vYzE/`.

| Pengujian | Hasil | Bukti relatif terhadap root bukti |
|---|---|---|
| Deteksi host, cache Linux 10/10 | PASS | `check.log`, `check-final.log` |
| Setup offline namespace tanpa jaringan, UID non-root | PASS, exit 0 | `setup.log`, `setup.exit` |
| Python 3.14.4, venv akhir, 7 wheel pin, pip check, import | PASS | `setup.log` |
| Blender 4.5.18 LTS, internal Python 3.11.15, headless | PASS | `setup.log` |
| FFmpeg/ffprobe n8.0.1-66-g27b8d1a017-20260228, H.264/AAC encode, probe, full decode | PASS | `setup.log` |
| Reinstall idempotent | PASS, `reused: true` | `reuse.log` |
| Repair kandidat baru, kandidat awal tidak diganti | PASS | `repair.log`, `recovery-status.log` |
| Repair hanya cache internal tanpa `--cache`, tanpa jaringan | PASS | `cache-only-repair.log`, `cache-only-status.log` |
| Cache kosong ditolak sebelum membuat workspace | PASS, exit 1, 10 paket dilaporkan | `missing-cache.log` |
| Cache salah hash dengan ukuran benar, `.part`, simulasi ENOSPC dan recovery | PASS | `negative-final2.log` |
| Traversal, path absolut, device, hardlink, symlink keluar, ancestor symlink | PASS | `negative-final2.log` |
| Lock ganda, batas disk, proteksi path produksi, environment child | PASS | `negative-final2.log` |
| Runtime/receipt rusak ditolak, fixture dipertahankan | PASS | `negative-final2.log` |
| Inventory 3 kandidat (12.963 entry masing-masing), cache privat 10/10 | PASS | pemeriksaan ulang inventory |

Semua kandidat tersimpan di `workspace/runtime/` dengan ID
`3.14.4-4.5.18-8.0.1-5fhi8f4n`, `3.14.4-4.5.18-8.0.1-yy1q_6c7`,
`3.14.4-4.5.18-8.0.1-i7jptgk7`. Cache privat `workspace/installer-cache/`.
Tidak ada `.part` di workspace selesai; partial fixture negatif sengaja disimpan.

## Regression

| Suite | Runtime lama | Managed candidate |
|---|---|---|
| Stage 1 CUDA | PASS, 22.919 s render | PASS, 28.37 s render |
| Stage 1 CPU | PASS, 53.72 s render | PASS, 56.083 s render |
| Stage 2 | ALL CHECKS PASSED | ALL CHECKS PASSED (Python/FFmpeg managed, Blender path lama) |
| Stage 3 | ALL STAGE3 CHECKS PASSED | ALL STAGE3 CHECKS PASSED |

Log `regression/` dan `managed-regression/`, masing-masing `status.log`,
`stage1-CUDA.log`, `stage1-CPU.log`, `stage2.log`, `stage3.log`. Semua exit 0.
Stage 1 memakai source copy identik, Stage 2 network namespace terpisah dengan
loopback dan database test, Stage 3 data fixture terpisah. Stage 2 tidak
memakai Blender managed karena runner lama masih menunjuk executable absolut
produksi; tidak diubah pada Tahap 2. SQLite managed 3.50.4, berbeda dari SQLite
produksi 3.46.1. Ini bukan sertifikasi migrasi database antar-runtime.

## Dampak produksi

`final-integrity-verified.log`: 2.180 file baseline identik (termasuk DB
produksi, session key, backup DB, source, venv, cache Tahap 1). Manifest asli
membuktikan 186 file Stage 1, 66 artefak produksi, 50 file aset/preview (25
aset) identik tanpa tambahan/pengurangan. DB integrity `ok`, FK kosong, header
WAL tetap, project/episode/asset 1/1/25, job #1 Completed 100 CUDA.
MP4 lama tetap SHA-256
`c66c8a4af2cddced764790b86e6a7c401e9fe0062d946657bc80ed04849f770e`.
PID Flask 896410 dan worker 891709 tidak restart. Dashboard dan gallery HTTP
200. Log aktif `normal-app.log` bertambah dua baris GET dari pemeriksaan HTTP;
bukan perubahan data/backup DB. Pemeriksaan awal `final-integrity.log` memiliki
ketidakcocokan filter `.log` antara baseline dan daftar file, lalu diverifikasi
ulang dengan manifest Stage 1 dan Stage 3A asli. Tidak ada perubahan data untuk
membuat test lulus. Tidak ada rollback, penghapusan data, perubahan sistem atau
aktivasi runtime.

## Risiko, batas dan keputusan

- Linux pada host ini: `CANDIDATE_PASS` untuk candidate setup dan probe,
  regression PASS. Bukan `READY_CPU`/`READY_CUDA` untuk release/clean OS.
- Bootstrap masih memerlukan `/usr/bin/python3` dengan `tarfile.data_filter`;
  Linux tanpa Python masih BLOCKED. Fresh Linux OS belum diuji (B02/B07 parsial).
- Audit signature publisher, advisory, provenance dan kewajiban source/license
  distribusi belum selesai. Download, redirect HTTPS dan retry jaringan belum
  diimplementasikan/diuji; tetap dinonaktifkan (B05/B09 parsial). ENOSPC dan
  interupsi copy diuji dengan fixture, bukan filesystem terisi penuh/SIGKILL
  installer nyata. Batas ekspansi tersedia; seluruh batas belum diuji.
- Prioritas reuse baru berlaku untuk kandidat managed dengan receipt valid;
  deteksi kompatibilitas runtime sistem yang lengkap, pilihan reuse OS, probe
  GPU dalam manager, DB/storage/port checks lengkap, dan koordinasi dengan
  lifecycle produksi masih tertunda (B01/B10/B21 parsial). Report probe tidak
  mengklaim kesiapan aplikasi. Mode check hanya membaca inventory kandidat,
  bukan menjalankan probe ulang. Receipt lokal bukan tanda tangan release.
- Manager dirancang untuk workspace privat tepercaya, bukan sandbox untuk
  menghadapi penyerang dengan UID sama. Tidak memasang paket dari manifest
  yang diubah. Tidak mendukung arsip Windows; case collision Linux seperti
  terminfo memang ada dan tidak boleh diasumsikan portable. Windows native
  tetap NOT READY. Backup/restore antar-PC, ACL, reparse point, adapter dan
  activation belum masuk lingkup. B19 regresi Linux PASS; B03/B16/B20/B22
  belum terpenuhi. Keseluruhan 22 kriteria belum lulus.

Berhenti di checkpoint Tahap 2. Tidak mulai Tahap 3 tanpa persetujuan pengguna.

# Checkpoint 3 — Runtime Integration & Platform Adapter

Persetujuan Tahap 3 diterima. PASS integrasi Linux terisolasi (managed dan
legacy); PARTIAL PASS terhadap rencana portability keseluruhan. Windows NOT
READY. Tidak ada deployment/activation. Worker aktif memuat runner dari disk
per job; perubahan integrasi langsung di source live berisiko mengubah pipeline
tanpa restart. Karena itu seluruh perubahan kode berada pada salinan kandidat
privat, bukan pada source production. Stage 1 asli dan salinan identik.

Root evidence mode 0700:
`/var/www/Project/testing/ai-creator-stage3b-phase3.yVRKP0/`.
Source kandidat `source/`; `integration.patch` berisi diff lengkap terhadap
source live, lolos `patch --dry-run -p1`, belum diterapkan. File baru:
`source/stage3b/runtime.py`, `source/stage3b/test_runtime.py`. File diubah hanya
pada salinan: `app.py`, `worker.py`, `stage2/production_runner.py`,
`stage2/test_stage2.py`, `stage3/validation.py`. Dalam source live hanya laporan
ini ditambahkan. Tahap 1/2 installer dan cache tidak diubah.

## Audit dan perubahan

- Worker lama memakai sys.executable, inherited environment, fcntl.flock,
  pass_fds, start_new_session, killpg. Recovery menandai Processing sebagai
  Failed setelah memperoleh lock; semantik tersebut dipertahankan.
- Runner lama mengikat executable Blender pada snapshot stage2-1 dan PATH
  untuk ffmpeg/ffprobe. Adapter memisahkan resolusi host dari kontrak snapshot;
  seluruh equality check setting pipeline tetap berlaku. Path lama tidak
  menjadi input perintah. `runtime.json` mencatat executable aktual.
- Managed selection eksplisit `STUDIO_MANAGED_CANDIDATE`, hanya pada source copy
  bertanda dan root privat, STUDIO_DATA di bawah tmp test. Pin manifest,
  workspace dan receipt inventory diperiksa, venv kandidat wajib dipakai.
  Tidak ada fallback diam-diam jika kandidat invalid. Tanpa opt-in jalur legacy
  tetap tersedia. Child env managed allowlist, cwd source copy, HOME/TMPDIR
  test, executable absolut. Tidak mengubah PATH global.
- Helper immutable Stage 1 probe/cue memakai subprocess tanpa pass_fds.
  Runner membungkus referensi subprocess pada modul helper di memori saja,
  menambahkan resolusi absolut, inherited lock dan timeout. Tidak monkeypatch
  modul subprocess global; tidak mengubah file Stage 1.
- Lock worker O_NOFOLLOW, regular file, close tanpa LOCK_UN. FD tetap hidup
  selama runner/child bekerja, SIGTERM lalu SIGKILL untuk group, recovery tidak
  mengadopsi hasil parsial. Stage 3 bounded decode melalui adapter tetap
  memakai /usr/bin/prlimit (AS 1 GiB, CPU timeout, output 4 MiB), upload lock
  dan storage containment asli tetap berlaku.

## Regression dan bukti

Kandidat digunakan: `3.14.4-4.5.18-8.0.1-i7jptgk7` dari workspace Tahap 2.
Managed Python 3.14.4, Blender 4.5.18 LTS, internal Python 3.11.15,
FFmpeg/FFprobe n8.0.1-66-g27b8d1a017-20260228. Inventory valid sebelum/sesudah.

| Suite | Legacy | Managed |
|---|---|---|
| Stage 1 CUDA | PASS 25.014 s | PASS 24.966 s |
| Stage 1 CPU | PASS 54.011 s | PASS 52.350 s |
| Stage 2 CUDA | PASS 23.964 s | PASS 24.812 s |
| Stage 2 CPU | PASS 52.403 s | PASS 53.302 s |
| Stage 2 regression | ALL CHECKS PASSED | ALL CHECKS PASSED |
| Stage 3 regression | ALL STAGE3 CHECKS PASSED | ALL STAGE3 CHECKS PASSED |

Waktu di atas adalah render, bukan durasi suite. Stage 2 test HTTP berjalan
di network namespace terisolasi dengan loopback; UID non-root dipetakan ulang
setelah setup namespace. Stage 2 fixture FFmpeg gagal exit 42 sengaja memilih
legacy untuk uji PATH injection lama; job Completed dan job render crash
memakai managed dalam suite managed. Seluruh suite asli lainnya tetap.
Stage 3 upload 9 extension, preview, decoder guard, CSRF, quota, failure,
concurrency, crash/recovery lulus. Warning orphan dari fixture diharapkan.
Adapter check: data non-isolated ditolak, kandidat invalid ditolak, PATH
injection tidak memilih executable managed, secret tidak diwariskan, FD lock
tetap dipegang child. `ALL RUNTIME ADAPTER CHECKS PASSED`.
Setup negative dan cache 14/14 diverifikasi ulang, PASS.

Log: `regression/{managed,legacy}/status.log`, `stage1-{CPU,CUDA}.log`,
`stage2.log`, `stage3.log`, `regression/adapter.log`,
`regression/setup-negative.log`, `regression/cache.log`.
`regression/run.sh` menyimpan perintah test yang digunakan. Managed data:
`tmp/ai-creator-stage2-test-f_ksoucu/`. Job #1 CUDA dan #3 CPU Completed,
50 frame, 1280x720, AV delta 0.033333 s, full decode PASS. `runtime.json`
menunjuk ke keempat executable managed; `render_resources.txt` mencatat
command Blender managed aktual. CUDA devices NVIDIA GeForce RTX 3050.
`historical-config.json` dibaca read-only dari job production #1; config_json
fixture job #1 byte-identik (SHA-256
7481883505d678c0de5b44823f3e754c0ade8b494a879db00780a322abcfc4c7).
Manifest fixture #1 juga byte-identik dengan manifest production lama.
Tidak mengubah snapshot lama untuk memilih Blender baru. Retry membuat job
baru; hasil job sebelumnya tetap valid. Test bukan migrasi DB production.

## Integritas production

`final-integrity.log` PASS: 2180 baseline lama identik; satu perbedaan log HTTP
yang sudah diketahui dari Tahap 2. Manifest asli memverifikasi 186 Stage 1,
66 artefak, 50 original/preview aset identik tanpa tambahan/pengurangan.
DB/session key/backup/cache Tahap 1/venv/source live identik. DB read-only
integrity ok, FK kosong, WAL/SHM tidak ada saat pemeriksaan; project/episode/
asset 1/1/25, job #1 Completed 100 CUDA. MP4 SHA-256 tetap
c66c8a4af2cddced764790b86e6a7c401e9fe0062d946657bc80ed04849f770e.
PID dan process start-time worker 891709 / Flask 896410 identik sebelum/sesudah;
Flask masih listen localhost:5000. Tidak melakukan GET tambahan pada production
atau restart. Semua proses test selesai. Backup dan hasil test dipertahankan.

## Batas

- Linux kandidat PASS pada host saat ini; bukan release-ready. Snapshot baru
  masih memakai kontrak stage2-1, identitas runtime aktual dicatat saat execute,
  bukan kontrak runtime-at-enqueue baru. Tidak mengklaim semua path snapshot
  lintas-host didukung. Tidak ada pemilihan runtime per job atau aktivasi live.
- Privileged OS tool tidak dipasang; /usr/bin/time dan prlimit tetap dependency
  Linux. Folder privat tepercaya, bukan sandbox dari UID sama. Inventory gate
  bukan tanda tangan release dan tidak melindungi perubahan setelah validasi.
- Windows NOT READY: desain seam LinuxRuntime, worker_lock, process lifecycle,
  bounded guard; butuh native Job Object dengan spawn/assign race tertutup,
  lock lifetime setara, ACL/reparse point/atomic publish dan resource limits.
  Upload lock/filesystem Stage 3 masih Linux. Tidak ada dummy Windows fallback.
- Uji crash worker saat render PASS; crash setiap titik helper, process group
  escape, timeout ekstrem belum dicakup seluruhnya. Audit dependency, clean OS,
  bootstrap tanpa Python, download HTTPS dan portabilitas DB belum selesai.
- Namespace percobaan awal dengan UID non-root tidak punya izin menaikkan lo;
  setup network namespace lalu pemetaan UID non-root berhasil. Tidak ada test
  kritis regression gagal. Tidak ada eskalasi privilege host.
- B12/B19 Linux PASS, B13/B14/B18 Linux subset PASS, lintas-OS masih parsial.
  B03/B16/B20/B22 belum terpenuhi. Tidak ada sertifikasi seluruh B01–B22.

Berhenti di checkpoint Tahap 3. Tahap 4 (backup/restore antar-PC), GPT, TTS,
Stage 4 dan activation tidak dimulai. Deployment patch memerlukan persetujuan
dan maintenance gate tersendiri.

# Checkpoint — Tahap 4: Backup & Restore antar-PC

**Linux isolated backup/restore PASS — overall portability PARTIAL PASS.**
Tahap 4 disetujui pengguna. Tidak ada deployment, production maintenance,
activation, restart, atau Tahap 5. Windows NOT READY.

Workspace privat 0700:
`/var/www/Project/testing/ai-creator-stage3b-phase4.M041f5/` (E).
Source disalin dari kandidat Tahap 3, tanpa perubahan file existing dalam
source tersebut. Hanya empat file baru pada `E/source/stage3b/`:
`backup.py`, `test_backup.py`, `test_restored_app.py`, `BACKUP.md`.
Audit `E/AUDIT.md`, regression driver `E/regression/run.sh`, fixture, bundle,
restore, log, dan checksum berada di E. Project utama hanya laporan ini.
Patch Tahap 3 tetap tidak diterapkan; dry-run ulang PASS.

## Audit dan kontrak

Schema production cocok dengan DDL saat ini, application_id/user_version 0/0.
DB WAL menyimpan project, episode, job/retry, asset, dan sqlite_sequence.
Path media relatif; `config_json` dan `manifest.json` menyimpan path Blender
historis. `projects/` berisi video, WAV, scene, frame, log, probe, metadata
runtime; `assets/` berisi original/preview dan staging. Session key 64 byte
mode 0600. Tidak ada file konfigurasi pengguna terpisah lain pada data root.
Runtime/venv/cache, executable host, dan lock aktif bukan data portable.

Salinan awal 117 file dibuat setelah cek hash terhadap baseline/manifest lama,
WAL/SHM absent, lalu hash sumber dan salinan diperiksa kembali. Production
tetap berjalan; ini bukan klaim backup online. Command baru menolak path
production dan hanya diizinkan di root tmp workspace test privat.

Bundle direktori format `ai-creator-studio-data-1`: `data/`, `manifest.json`,
`VERIFIED` (SHA-256 manifest). Manifest mencatat ukuran/hash semua file,
direktori kosong, kompatibilitas schema/snapshot/source release, platform/SQLite,
jumlah row dan file unreferenced. Backup offline memerlukan konfirmasi
`--offline`, worker/upload lock eksklusif dan SQLite BEGIN IMMEDIATE; Backup API
melalui koneksi reader terpisah menyertakan transaksi WAL committed. Output DB
journal DELETE standalone; tidak membawa WAL/SHM. Asset original dibanding
size/hash DB, preview divalidasi lokasi/keberadaan, Completed artifact diperiksa
kelengkapan, integrity/FK/schema diperiksa sebelum init_db. Pending/Processing,
snapshot tak dikenal, file tak dikenal pada data root ditolak.

Restore ke direktori baru eksklusif, termasuk bila target existing kosong
(ditolak). Tidak ada merge/overwrite/rollback DB otomatis. Copy diverifikasi
ulang, marker ditulis terakhir, file/directory fsync. Output gagal ditahan
tanpa marker valid; retry dengan nama baru. Orphan/staging tetap disalin.
Session key plaintext dilindungi mode 0600 dalam root privat 0700; transfer
memerlukan media terpercaya/volume terenkripsi. SHA-256 bukan autentikasi.

## Hasil pengujian backup dan restore

| Bundle di E/tmp | File | Byte payload | Data | Hasil |
|---|---:|---:|---|---|
| backup-first | 117 | 55,921,398 | 1 project, 1 episode, 1 job, 25 asset | PASS |
| history-bundle | 214 | 168,187,939 | 8 job (2 Completed, 6 Failed) | PASS |
| model-bundle | 130 | 56,321,167 | 32 asset, 9 extension, 3 unreferenced file | PASS |

Restore masing-masing `restore-new-location`, `history-restore`, `model-restore`.
Seluruh row (termasuk sequence, retry ID dan snapshot) dibanding, seluruh file
non-DB byte-identik; DB hasil Backup API tidak dituntut identik secara fisik
dengan DB sumber. 116 file non-DB production cocok dengan bundle pertama.
WAL committed real fixture (autocheckpoint disabled) terambil, transaksi belum
committed tidak disalin karena writer aktif ditolak. SQLite 3.46.1 system dan
3.50.4 managed: backup/restore dua arah Linux PASS; bukan migrasi schema.
Evidence `regression/sqlite-compat.log`, `regression/verified-bundles.log`.

`regression/backup-tests-sidecar.log`: ALL BACKUP CHECKS PASSED.
Penolakan worker/upload/DB writer aktif, path production, target existing,
nested destination, unknown format, checksum, traversal, reserved name,
case collision, symlink/hardlink, key permission, corrupt DB, FK, schema,
pending job, snapshot mismatch, missing frame, asset hash mismatch. Injected
ENOSPC saat copy backup/restore setelah staging tercipta: FAIL-safe, output
tanpa marker, sumber/target existing tetap, retry nama baru. Sidecar symlink
juga ditolak sebelum membuka DB. Semua fixture gagal dipertahankan.

`regression/model-smoke.log` dan `history-smoke.log`: ALL RESTORED APP CHECKS
PASSED. Restore copy terpisah dibuka dengan app kandidat managed, dashboard,
project, episode, galeri, semua 32 unduhan original/preview, video full decode
PASS. Dua Completed job historis dapat dibuka/diunduh dan full decode. Retry
Failed #2 dengan CPU menghasilkan #9 Completed; seluruh 8 row job lama,
snapshot dan file lama identik. Runtime aktual menunjuk ke empat executable
managed lokal. Snapshot asli tidak diubah. Ini uji path baru di host sama,
bukan perpindahan fisik host/username atau Windows.

## Regression ulang Stage 1–3

| Suite | Legacy | Managed |
|---|---|---|
| Stage 1 CUDA | PASS 24.165 s | PASS 23.562 s |
| Stage 1 CPU | PASS 53.013 s | PASS 52.651 s |
| Stage 2 CUDA | PASS 23.020 s | PASS 24.008 s |
| Stage 2 CPU | PASS 52.653 s | PASS 63.306 s |
| Stage 2 full | PASS | PASS |
| Stage 3 full | PASS | PASS |

Waktu render, bukan durasi suite; managed CPU overlap dengan retry smoke.
`regression/driver.log`: ALL_REGRESSIONS_PASSED; status dan log per suite
tersimpan. Adapter check PASS, cache 14/14 PASS. Setup negative Tahap 3 tetap
tersimpan, tidak diulang karena tidak ada perubahan setup. Stage 1 source
immutable, Stage 2/3 regression memakai source kandidat Tahap 3 tanpa edit.

## Integritas dan batas penerimaan

`E/final-integrity-verified.log` PASS: 2180 file baseline identik, perbedaan
tunggal log HTTP lama sudah diketahui. Pemeriksaan pertama `final-integrity.log`
memakai subset baseline Tahap 2 untuk count Stage 1 (177 vs manifest resmi 186),
assertion berhenti; pemeriksaan ulang dengan manifest yang benar PASS, log
pertama dipertahankan. 186 file Stage 1, 66 artifact, 50 file asset tree
(49 original/preview + upload lock) identik, tanpa tambah/hapus. DB, key,
source, cache, backup lama identik. DB integrity ok, FK kosong, WAL/SHM absent,
project/episode/asset 1/1/25, job #1 Completed 100 CUDA. Historical config SHA
7481883505d678c0de5b44823f3e754c0ade8b494a879db00780a322abcfc4c7,
MP4 SHA c66c8a4af2cddced764790b86e6a7c401e9fe0062d946657bc80ed04849f770e.
Worker 891709 dan Flask 896410 PID/start time tidak berubah, port localhost
5000 sama. Tidak ada request tambahan atau perubahan pada service production.

- B15/B17 Linux isolated offline PASS; B18 Linux subset PASS; B19 PASS.
- B16 lintas-PC/OS belum terpenuhi. Windows VM tidak berjalan, tidak diresume.
  Format portable subset ASCII, bukan sertifikasi ACL/junction/long path
  Windows. Windows adapter/clean OS/bootstrap tanpa Python tetap BLOCKED.
- Backup tidak otomatis menutup admission app; perlu maintenance operator.
  Lock/SQLite menahan writer aplikasi saat ini, bukan arbitrary same-UID edits.
  Marker/hash mampu mendeteksi korupsi, bukan menjamin keaslian atau mendeteksi
  seluruh kerusakan sebelum backup. No embedded encryption, no archive, no
  merge, no live backup, no automatic activation. Native security gates belum
  setara. ENOSPC injection bukan simulasi power loss seluruh titik fsync.
- Kontrak hanya schema saat ini dan snapshot stage2-1 yang cocok persis.
  Tidak ada snapshot runtime-at-enqueue baru, migrasi schema, atau generic
  remap path snapshot. Path executable lokal dipilih adapter Tahap 3.
- Manifest paket tetap CANDIDATES_NOT_APPROVED_FOR_INSTALLATION; audit
  provenance/signature/advisory/license dan HTTPS belum selesai. Seluruh
  batas Tahap 1–3 yang tidak diuji ulang tetap berlaku. B22 belum dilakukan.

Petunjuk CLI di `E/source/stage3b/BACKUP.md`. Bundle asli, restore verified,
smoke copy, failed output dan evidence Tahap 1–4 dipertahankan. Tidak ada
cleanup. Berhenti pada checkpoint Tahap 4; Tahap 5, GPT, TTS, Stage 4 aplikasi,
dan production activation tidak dimulai. Persetujuan baru diperlukan.

# Checkpoint — Tahap 5: Launcher & Environment Status

Disetujui pengguna; implementasi dan pengujian pada Linux host, tanpa deployment.
Workspace privat `N=/var/www/Project/testing/ai-creator-stage3b-phase5.Rp0CCi`
(sekitar 3.1 GiB), source copy Tahap 4. Tahap 1–4 evidence tetap dipertahankan.
Log aktual Tahap 4 dibaca: backup, restore model/history, SQLite round-trip,
adapter, cache, regression legacy/managed dan integrity marker sesuai laporan.

## Audit dan implementasi

Audit `N/AUDIT.md`, konfigurasi `N/launcher.json` (0600). File baru pada
`N/source`: `stage3b/launch.sh`, `stage3b/launcher_linux.py`,
`stage3b/test_launcher.py`, `stage3b/LAUNCHER.md`, `templates/environment.html`.
File berubah hanya `stage3b/runtime.py` (reuse validasi kandidat sebelum
eksekusi interpreter) dan `templates/base.html` (link environment bersyarat).
Diff `N/source-diff.log`. Tidak mengubah Stage 1, worker, app, backup, setup,
schema, assets atau pipeline. Tidak menerapkan patch integrasi ke production.

- CLI start/status/stop/restart/logs/check, setup check/cache/setup/repair,
  backup/verify/restore. Setup dan backup menggunakan implementasi terdahulu.
  Setup/restore tidak mengubah pilihan runtime/data; tidak fallback.
- Lock operasi launcher, worker lock asli (inherited), identitas PID/boot/start
  record dan Linux pidfd. Unknown process tidak disignal. Stop menutup Flask
  synchronous setelah request diterima selesai, drain Pending/Processing lalu
  SIGTERM worker. Timeout tidak force-kill. Crash recovery tetap kontrak Tahap 3.
- Runtime eksplisit candidate, CPU/CUDA, data, port, backup, setup workspace.
  Report JSON/TXT terpisah dan halaman read-only Environment, bukan status live.
  Tidak ada maintenance melalui HTTP. Port 15005 khusus kandidat.
- READY hanya setelah real import/pip/codec/full decode, CPU render dan CUDA
  render jika dipilih, inventory, DB schema/integrity/FK/snapshot, storage,
  lock/port dan backup verify. NEEDS_SETUP untuk kandidat hilang, NOT_READY
  untuk gate gagal, MAINTENANCE_REQUIRED untuk proses/lock atau backup belum
  terverifikasi. Backup freshness tidak diperiksa. CPU-only membatasi admission
  CUDA dan menolak CUDA Pending; jalur CPU-only launcher belum diuji end-to-end.

## Evidence aktual

Seluruh log di `N/regression/` kecuali laporan environment di
`N/tmp/launcher/check-_gp41v1c/environment.{json,txt}`. Final report READY,
READY_CUDA untuk host Ubuntu 26.04.1 x86_64; Python managed 3.14.4,
SQLite managed 3.50.4/bootstrap 3.46.1, Blender 4.5.18 LTS, FFmpeg/FFprobe
8.0.1, tujuh dependency pinned/import/pip check PASS. RTX 3050 6144 MiB,
driver 595.112.07; CPU render 54.511 s, CUDA 24.760 s, full decode/AV PASS.
Storage bebas 468323594240 byte. DB fixture 1 project, 1 episode, 25 asset,
3 job (2 Completed, 1 Failed akibat crash injection); integrity/FK PASS.

| Test | Hasil | Evidence |
|---|---|---|
| Start/status/log/HTTP Environment, worker ganda | PASS | launcher-tests.log, launcher/01–03 |
| Stop aktif, drain timeout aman, restart | PASS | launcher/04–06, launcher-tests.log |
| Worker SIGKILL fixture, inherited lock, recovery setelah runner selesai | PASS | launcher/07–09 |
| Flask crash, stop worker, backup/restore/verify, existing target ditolak | PASS | launcher/10–16 |
| Historical row/file termasuk session key tetap identik | PASS | launcher-tests.log |
| Missing/invalid candidate, occupied port, worker lock | PASS | readiness-negative.log |
| Setup check cache, setup negative, runtime adapter | PASS | setup-check.log, setup-negative.log, adapter.log |
| Backup WAL, negative, ENOSPC | PASS | backup-tests.log |
| Restore model, 32 asset, orphan/staging | PASS | model-smoke.log |
| Restore history, 2 MP4 full decode, retry #9 Completed, 8 job lama utuh | PASS | history-smoke.log |
| Final source start, Environment page, stop, no remaining lock | PASS | final-start.log, final-smoke.log |

Setup manager check didelegasikan ke source Tahap 2; setup/repair instal ulang
tidak dijalankan pada Tahap 5. Semua paket cache Tahap 1 14/14 hash dan
inventory runtime kandidat cocok saat pemeriksaan ulang. Tidak ada cleanup.

| Regression render (detik) | Legacy | Managed |
|---|---:|---:|
| Stage 1 CUDA | 22.809 | 24.163 |
| Stage 1 CPU | 53.155 | 52.510 |
| Stage 2 CUDA | 25.411 | 24.017 |
| Stage 2 CPU | 53.561 | 53.512 |
| Stage 2 full | PASS | PASS |
| Stage 3 full | PASS | PASS |

`driver.log`: ALL_REGRESSIONS_PASSED dan ALL_RESTORATION_CHECKS_PASSED.
Stage 2 HTTP port 5000 diuji di network namespace terpisah; production tetap
port 5000. Tidak ada test process/service kandidat tertinggal pada checkpoint.

## Integritas production

`N/final-integrity-verified.log`: 2205/2206 file baseline bit-identik. Satu
perbedaan `normal-app.log` live production: append 2762 byte, prefix awal
identik, GET dashboard/asset/static saja (asal client tidak dipastikan). Tidak
ada request production yang disengaja oleh suite launcher/regression. First
strict comparison gagal pada log tersebut; hasil cek ulang dan log awal
dipertahankan. 186 Stage 1, 66 output, 50 asset tree, DB/session key/source
dan data/backup/cache baseline identik; tidak ada tambahan file production
sebelum checkpoint dokumentasi ini. SQLite integrity/FK PASS, job #1 Completed
100 CUDA, historical snapshot dan MP4 SHA-256 sama dengan Tahap 4.
PID 891709 worker dan 896410 Flask, start time dan localhost:5000 unchanged.
Tidak dilakukan restart, deployment atau maintenance production.

## Batas dan keputusan

Tahap 5 Linux isolated PASS, overall portability PARTIAL PASS. B13/B21 Linux
subset PASS; B19 PASS; B16 lintas-PC, B20 native Windows belum terpenuhi.
Windows NOT READY; clean Linux, bootstrap tanpa Python OS, Windows filesystem
security/lifecycle, provenance/signature/advisory/license/HTTPS tetap belum
selesai. Paket CANDIDATES_NOT_APPROVED_FOR_INSTALLATION. Same-UID trusted
operator, bukan jaminan terhadap direct/manual writer; server synchronous
dan laporan point-in-time. Stop timeout dapat membutuhkan intervensi operator
tanpa kill paksa. Probe CPU-only admission, crash launcher saat setup/probe,
shutdown upload aktif melalui launcher belum diuji end-to-end; tidak klaim
coverage tersebut. Storage reserve 6 GiB untuk launcher; bukan quota baru.
Backup plaintext privat dan freshness/keaslian tidak dijamin. Tidak ada
perubahan snapshot historis, format backup, atau automatic activation.

Berhenti di checkpoint Tahap 5. B22 production activation NOT PERFORMED,
Tahap 6 NOT STARTED. GPT/TTS/AI Story Generator/Stage 4 tidak dimulai.
Persetujuan pengguna diperlukan untuk tahap berikutnya.