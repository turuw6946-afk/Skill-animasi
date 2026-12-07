# Animasi 3D Pro — Claude Skill

Skill ringkas berbahasa Indonesia untuk membuat cerita animasi kartun 3D dan merender MP4 HD. Renderer utama Blender menghasilkan model/adegan 3D prosedural; WebGL adalah fallback. Teks skill dioptimalkan agar Claude Free tidak mengulang kode atau penjelasan panjang.

## Penting untuk Claude Free di Android

Claude Android tidak dapat menjalankan Blender, FFmpeg, TTS, atau skrip lokal di ponsel. ZIP ini bisa dipakai sebagai instruksi/contoh; ketersediaan fitur Custom Skills bergantung pada akun dan aplikasi. Jika fitur Skills tidak muncul, tempel prompt di `PROMPT-ANDROID.md` dan lampirkan `SPEC.md` atau contoh JSON agar formatnya tepat.

Alur yang realistis:
1. Minta Claude membuat satu `story.json` ringkas di Android.
2. Simpan/unduh ZIP skill dan JSON.
3. Pindahkan ke komputer yang memiliki Blender dan FFmpeg, lalu jalankan render MP4 di bawah.

Jika sesi Claude menyediakan shell/tool render pada komputer, skill mengarahkan Claude untuk menjalankan renderer dan memberikan MP4. Jangan menyebut MP4 sudah jadi sebelum file benar-benar dirender.

## Renderer Blender HD

Butuh Blender Desktop 3.6 LTS atau 4.x, FFmpeg dengan `libx264` + filter `ass/libass`, Python 3.10+, dan paket Python. Blender memilih Eevee Next/Eevee bila tersedia (64 sampel final, 20 draf), atau Cycles dengan denoising (48 final, 16 draf). Output default vertikal 1080×1920 @30 fps dengan material kartun 3D, soft lighting, bayangan, depth-of-field selektif, dan AgX. Frame sementara dibersihkan setelah mux MP4.

```bash
# Blender saja — tidak memasang Node/Playwright
INSTALL_WEBGL=0 bash setup.sh

# Validasi cerita, lalu render HD memakai Blender
.venv/bin/python scripts/validate_story.py story.json
.venv/bin/python scripts/make.py story.json --renderer blender
```

Jika Blender ada di luar PATH, set `BLENDER_PATH=/path/ke/blender`. Renderer otomatis (`--renderer auto`) memakai Blender bila ditemukan. Gunakan `--renderer webgl` untuk memaksa engine lama.

### Pasang FFmpeg

- Ubuntu/Debian: `sudo apt update && sudo apt install ffmpeg`
- macOS (Homebrew): `brew install ffmpeg`
- Windows (winget): `winget install Gyan.FFmpeg.Shared`, lalu buka ulang terminal

Perlu build FFmpeg lengkap yang memuat encoder `libx264` dan filter `ass`. Periksa dengan `ffmpeg -encoders` dan `ffmpeg -filters`.

### Setup WebGL fallback (opsional)

Linux/macOS:

```bash
bash setup.sh
```

Windows PowerShell:

```powershell
.\setup.ps1
```

Mode ini memasang Node.js 18+, Playwright dan Chromium, selain paket Python. Chromium lokal dapat ditunjuk melalui `CHROME_PATH`. Untuk Blender saja di Windows, atur `$env:INSTALL_WEBGL = '0'` sebelum menjalankan `setup.ps1`.

## Buat MP4

Contoh yang disertakan:

```bash
.venv/bin/python scripts/validate_story.py examples/bobi-kue.json
.venv/bin/python scripts/make.py examples/bobi-kue.json --renderer auto
```

Output berada di `out/<slug-judul>/`: MP4 H.264/AAC bersubtitle, MP4 tanpa teks, `captions.srt`, naskah, suara, mix audio, timeline, dan `kontak.jpg`.

Opsi singkat:

```bash
.venv/bin/python scripts/make.py story.json --draft            # draf cepat 540x960 @24fps
.venv/bin/python scripts/make.py story.json --landscape         # 1920x1080
.venv/bin/python scripts/make.py story.json --renderer blender  # paksa Blender
.venv/bin/python scripts/make.py story.json --no-clean --crf 18
```

Gunakan `--help` untuk opsi durasi, TTS, dan render. Blender memakai frame JPEG sementara; pastikan ruang disk cukup, khususnya untuk video panjang.

Di Windows, ganti `.venv/bin/python` dengan `.venv\Scripts\python.exe` pada semua perintah di atas. Cache suara disimpan per kalimat di `out/<slug>/tts/` dan aman dipakai ulang antara `--draft` dan render final; pakai `--force-tts` bila ingin membuat ulang semua suara.

## Jalankan tes

```bash
python3 -m pip install numpy pytest
python3 -m pytest tests
```

Tes tidak membutuhkan Blender, FFmpeg, atau internet.

## Token, suara, dan privasi

Mode hemat token: satu cerita pendek, satu JSON, satu validasi, satu render, jawaban akhir ringkas. Hindari meminta Claude mengulang kode engine besar.

### Suara otomatis per karakter

Isi `who` pada shot dialog, misalnya `"who":"mimi"`; saat render, profil suara dipilih otomatis per karakter dan bibirnya ikut tersinkron. Urutan `cast` menentukan assignment stabil: karakter pertama memakai `voice` (default Ardi), karakter kedua memakai suara Neural Indonesia lain, lalu karakter tambahan memakai variasi pitch/kecepatan. Ini bukan voice cloning: pilihan otomatis bawaan terbatas pada dua timbre Edge Neural (`Ardi`/`Gadis`). Override manual tetap tersedia, misalnya `"voices":{"bobi":"ardi","mimi":"gadis"}`. Shot tanpa `who` memakai profil `narrator` bila disetel, selain itu suara global.

Provider `auto` memakai Edge TTS (butuh internet), lalu mencoba eSpeak dan `silent` bila layanan/dependensi gagal; ia mencoba ElevenLabs lebih dulu hanya untuk `eleven:<voice_id>` dengan `ELEVEN_API_KEY`. eSpeak lokal terdengar sintetis, memakai satu timbre Indonesia, dan hanya membedakan karakter lewat pitch/kecepatan. Untuk ElevenLabs, tetapkan ID unik di `voices` untuk setiap karakter yang perlu timbre berbeda; satu ID global tidak membuat suara baru, dan ElevenLabs mengabaikan variasi rate/pitch otomatis. Provider yang dipaksa dengan `--provider` tidak fallback ke provider lain. Edge/ElevenLabs mengirim teks ke layanan mereka. Untuk naskah privat gunakan `--provider espeak` atau `silent`. Jangan pernah menaruh kunci API dalam story JSON/Git.

## Paket ZIP

Folder sumber ada di `animasi-3d-pro/`. Dari root repo, bangun ZIP Claude dan arsip `.skill` dengan:

```bash
python3 build_skill.py
```

Arsip tidak memuat Blender, FFmpeg, virtualenv, hasil video, atau cache suara karena harus dipasang per sistem operasi.
