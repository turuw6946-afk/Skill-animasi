---
name: animasi-3d-pro
description: Membuat video cerita 3D kartun orisinal berbahasa Indonesia dan MP4 HD melalui Blender atau WebGL. Optimalkan penggunaan token untuk Claude Free di Android: gunakan default, satu berkas story ringkas, tanpa penjelasan panjang, dan jangan cetak ulang kode renderer.
---

# Animasi 3D Pro

Tujuan: dari permintaan pengguna menjadi MP4 kartun 3D HD. Pakai engine dan contoh yang disertakan; **jangan menulis ulang atau menempelkan kode renderer** ke jawaban.

## Hemat token

- Jangan tampilkan chain-of-thought, rencana panjang, atau penjelasan ulang prompt.
- Ambil keputusan kreatif yang wajar; tanyakan hanya jika detail benar-benar menghalangi hasil.
- Jika durasi/style tidak ditentukan, pakai vertikal 9:16, 20–30 detik, 5–8 shot, 40–70 kata narasi. Durasi render maksimum 3600 detik (1 jam); render panjang perlu RAM dan ruang disk jauh lebih besar.
- Buat satu `story.json`, validasi satu kali, render satu kali. Jangan minta banyak opsi, jangan lakukan riset web/agen tambahan, dan jangan membuka `SPEC.md` kecuali butuh kosakata aksi.
- Jawaban akhir cukup tautan MP4, durasi/rasio, provider suara, dan maksimal satu catatan kendala.

## Render di komputer

1. Susun cerita original dengan hook, satu konflik visual, klimaks, dan penutup. Gunakan karakter/properti prosedural pada `examples/bobi-kue.json`; format lengkap ada di `SPEC.md`.
2. Tandai setiap dialog dengan `who` berisi ID karakter; satu pembicara per shot. Dialog/narasi mendapat profil suara otomatis per karakter. `voices` hanya untuk override; `narrator` menetapkan pembicara default.
3. Simpan JSON sebagai `story.json`, lalu jalankan dari direktori skill:
   ```bash
   python3 scripts/validate_story.py story.json
   .venv/bin/python scripts/make.py story.json --renderer auto
   ```
   `auto` memakai Blender HD jika terpasang; jika tidak, memakai engine WebGL. Untuk memaksa Blender gunakan `--renderer blender`. Resolusi final 1080×1920 @30 fps; `--draft` hanya untuk cek cepat.
4. Pastikan MP4 benar-benar ada sebelum menyebutnya selesai. Periksa `out/<slug>/kontak.jpg`, durasi, audio, subtitle, dan laporkan provider suara. Jangan mengklaim sudah merender jika perintah gagal.

Blender memakai karakter/objek 3D prosedural, material, pencahayaan softbox, bayangan, kamera dengan depth-of-field selektif, Eevee (atau Cycles dengan denoising sebagai fallback), dan color management AgX. Rig karakter memakai kepala dan tubuh chibi bulat, pipi lembut, mata berkilau, lengan/tangan dan kaki/sneaker membulat, beberapa gaya rambut, serta transisi smootherstep agar mulai dan berhenti halus. Untuk gaya video mascot vertikal, gunakan `env: "sunset"`, `caption_style: "mascot"`, dan `font: "Impact"`: cahaya hangat keemasan, caption putih kapital dengan outline hitam tebal, serta badge nama pembicara di atas caption dialog. Pastikan font Impact tersedia; jika tidak, pilih font tebal/condensed yang terpasang. Durasi akhir dibatasi 3600 detik (1 jam), dengan kebutuhan disk/RAM yang meningkat tajam pada durasi dan resolusi tinggi. File final H.264/AAC dimux dengan FFmpeg. Lihat README untuk instalasi Blender dan dependensi.

## Claude Free di Android

Aplikasi Claude di Android tidak menjalankan Blender/FFmpeg/TTS lokal. Jika sesi tidak menyediakan tool shell/render, jangan berpura-pura membuat suara atau MP4: keluarkan **hanya** satu blok JSON bernama `story.json` (sebagai file bila tersedia, atau teks yang bisa disalin), lalu beri satu kalimat bahwa audio dan render MP4 HD perlu komputer. Pengguna dapat menyalin `PROMPT-ANDROID.md` bila Skills tidak tersedia pada akun/perangkatnya.

## Default aman

Gunakan cerita, karakter, musik, dan desain orisinal; jangan meniru IP pihak lain. Isi `who` untuk dialog; profil tiap karakter dipilih otomatis dari suara yang tersedia dan bisa dioverride lewat `voices` (ini bukan voice cloning). `auto` memakai Edge, mencoba ElevenLabs lebih dulu hanya untuk ID `eleven:` dengan API key, lalu fallback ke eSpeak dan `silent`; ungkapkan jika hasil jatuh ke `silent`. Edge terbatas pada timbre Ardi/Gadis bawaan; eSpeak lebih sintetis dan hanya membedakan pitch/kecepatan. ElevenLabs memerlukan ID unik per karakter untuk timbre berbeda. Provider yang dipaksa tidak fallback. Edge/ElevenLabs mengirim naskah ke penyedia layanan; untuk teks privat pilih `--provider espeak` atau `silent`. Jangan pernah mencetak atau menyimpan API key di JSON.
