# Animasi 3D Pro — Claude Skill

Skill ringkas berbahasa Indonesia untuk membuat cerita animasi kartun 3D dan merender MP4 HD. Karakter adalah boneka manusia 3D gaya Gorebox (cowok/cewek) yang dirender oleh engine WebGL. Teks skill dioptimalkan agar Claude Free tidak mengulang kode atau penjelasan panjang.

## Penting untuk Claude Free di Android

Claude Android tidak dapat menjalankan Chromium, FFmpeg, TTS, atau skrip lokal di ponsel. ZIP ini bisa dipakai sebagai instruksi/contoh; ketersediaan fitur Custom Skills bergantung pada akun dan aplikasi. Jika fitur Skills tidak muncul, tempel prompt di `PROMPT-ANDROID.md` dan lampirkan `SPEC.md` atau contoh JSON agar formatnya tepat.

Alur yang realistis:
1. Minta Claude membuat satu `story.json` ringkas di Android.
2. Simpan/unduh ZIP skill dan JSON.
3. Pindahkan ke komputer yang memiliki Node.js, Chromium, dan FFmpeg, lalu jalankan render MP4 di bawah.

Jika sesi Claude menyediakan shell/tool render pada komputer, skill mengarahkan Claude untuk menjalankan renderer dan memberikan MP4. Jangan menyebut MP4 sudah jadi sebelum file benar-benar dirender.

## Renderer WebGL HD

Butuh Node.js 18+, Chromium (Playwright), FFmpeg dengan `libx264` + filter `ass/libass`, Python 3.10+, dan paket Python. Output default vertikal 1080x1920.

```bash
bash setup.sh
.venv/bin/python scripts/validate_story.py story.json
.venv/bin/python scripts/make.py story.json
```

### Pasang FFmpeg

- Ubuntu/Debian: `sudo apt update && sudo apt install ffmpeg`
- macOS (Homebrew): `brew install ffmpeg`
- Windows (winget): `winget install Gyan.FFmpeg.Shared`, lalu buka ulang terminal

Perlu build FFmpeg lengkap yang memuat encoder `libx264` dan filter `ass`. Periksa dengan `ffmpeg -encoders` dan `ffmpeg -filters`.

### Setup

Linux/macOS:

```bash
bash setup.sh
```

Windows PowerShell:

```powershell
.\setup.ps1
```

Mode ini memasang Node.js 18+, Playwright dan Chromium, selain paket Python. Chromium lokal dapat ditunjuk melalui `CHROME_PATH`.

## Buat MP4

Contoh yang disertakan:

```bash
.venv/bin/python scripts/validate_story.py examples/bobi-kue.json
.venv/bin/python scripts/make.py examples/bobi-kue.json --renderer webgl
```

Output berada di `out/<slug-judul>/`: MP4 H.264/AAC bersubtitle, MP4 tanpa teks, `captions.srt`, naskah, suara, mix audio, timeline, dan `kontak.jpg`.

Opsi singkat:

```bash
.venv/bin/python scripts/make.py story.json --draft            # draf cepat 540x960 @24fps
.venv/bin/python scripts/make.py story.json --landscape         # 1920x1080
.venv/bin/python scripts/make.py story.json --no-clean --crf 18
```

Gunakan `--help` untuk opsi durasi, TTS, dan render.

Di Windows, ganti `.venv/bin/python` dengan `.venv\Scripts\python.exe` pada semua perintah di atas. Cache suara disimpan per kalimat di `out/<slug>/tts/` dan aman dipakai ulang antara `--draft` dan render final; pakai `--force-tts` bila ingin membuat ulang semua suara.

## Jalankan tes

```bash
python3 -m pip install numpy pytest
python3 -m pytest tests
```

Tes tidak membutuhkan Chromium, FFmpeg, atau internet.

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

Arsip tidak memuat FFmpeg, virtualenv, hasil video, atau cache suara karena harus dipasang per sistem operasi.
