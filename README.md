# Animasi 3D Pro — Claude Skill

Paket Claude untuk membuat cerita animasi 3D orisinal dan merender MP4 HD dengan karakter manusia 3D gaya Gorebox. Folder sumber, renderer WebGL, contoh, validator, dan setup ada di `animasi-3d-pro/`.

## Unduh

- **ZIP Claude Skill:** [`animasi-3d-pro.zip`](animasi-3d-pro.zip)
- **Arsip kompatibel:** [`animasi-3d-pro.skill`](animasi-3d-pro.skill)
- **Prompt ringkas Android:** [`PROMPT-ANDROID.md`](animasi-3d-pro/PROMPT-ANDROID.md)

## Catatan Android Free

Claude Free di Android tidak bisa menjalankan Chromium, FFmpeg, atau TTS di ponsel. Gunakan Claude untuk membuat satu `story.json` yang hemat token, lalu pindahkan ZIP dan JSON ke komputer untuk render MP4 dengan suara. Baca `animasi-3d-pro/README.md` untuk setup. Jika Claude Code atau sesi lain punya akses shell pada komputer, skill dapat menjalankan render langsung di sana.

## Bangun ulang ZIP

```bash
python3 build_skill.py          # bangun animasi-3d-pro.zip dan animasi-3d-pro.skill
python3 build_skill.py --check  # periksa apakah arsip masih sesuai dengan sumber
```

Setiap mengubah isi `animasi-3d-pro/`, bangun ulang arsip sebelum commit. GitHub Actions (`.github/workflows/tests.yml`) menjalankan tes dan gagal bila arsip usang.

Paket tidak memuat FFmpeg, file MP4 hasil render, atau cache; perangkat render dipasang terpisah.
