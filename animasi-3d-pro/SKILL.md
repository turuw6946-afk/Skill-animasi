---
name: animasi-3d-pro
description: Membuat video cerita animasi 3D kartun orisinal berbahasa Indonesia, dari ide menjadi story.json lalu MP4 HD (WebGL) dengan suara, musik, dan subtitle. Gunakan saat pengguna meminta animasi atau video cerita 3D, short kartun, atau story.json untuk animasi.
---

# Animasi 3D Pro

Tujuan: dari permintaan pengguna menjadi MP4 kartun 3D HD. Pakai engine dan contoh yang disertakan; **jangan menulis ulang atau menempelkan kode renderer** ke jawaban.

## Hemat token

- Jangan tampilkan chain-of-thought, rencana panjang, atau penjelasan ulang prompt.
- Ambil keputusan kreatif yang wajar; tanyakan hanya jika detail benar-benar menghalangi hasil.
- Jika durasi/style tidak ditentukan, pakai vertikal 9:16, 20–30 detik, 5–8 shot, 40–70 kata narasi. Durasi render maksimum 120 detik (2 menit); kurangi teks/shot bila estimasi melewati batas.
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
   Renderer satu-satunya adalah WebGL (Chromium + FFmpeg). Resolusi final 1080×1920 @30 fps; `--draft` hanya untuk cek cepat.
   Jika `.venv` belum ada (misalnya di sandbox), jalankan `python3 -m pip install -r requirements.txt` lalu pakai `python3` sebagai ganti `.venv/bin/python`. Di Windows jalur interpreter adalah `.venv\Scripts\python.exe`.
4. Pastikan MP4 benar-benar ada sebelum menyebutnya selesai. Periksa `out/<slug>/kontak.jpg`, durasi, audio, subtitle, dan laporkan provider suara. Jangan mengklaim sudah merender jika perintah gagal.

Karakter selalu boneka manusia 3D gaya Gorebox (`cowok` atau `cewek`; tanpa `model` otomatis `cowok`): pose dihitung dari anatomi, wajah berkedip dan mulut bicara, pakaian dan rambut bisa diatur. Gerak berangkat dan berhenti dibuat halus. Untuk gaya video mascot vertikal, gunakan `env: "sunset"`, `caption_style: "mascot"`, dan `font: "Impact"`: cahaya hangat keemasan, caption putih kapital dengan outline hitam tebal, serta badge nama pembicara di atas caption dialog. Pastikan font Impact tersedia; jika tidak, pilih font tebal/condensed yang terpasang. Durasi akhir dibatasi 120 detik. File final H.264/AAC dimux dengan FFmpeg. Lihat README untuk instalasi dependensi.

## Claude Free di Android

Aplikasi Claude di Android tidak menjalankan Chromium/FFmpeg/TTS lokal. Jika sesi tidak menyediakan tool shell/render, jangan berpura-pura membuat suara atau MP4: keluarkan **hanya** satu blok JSON bernama `story.json` (sebagai file bila tersedia, atau teks yang bisa disalin), lalu beri satu kalimat bahwa audio dan render MP4 HD perlu komputer. Pengguna dapat menyalin `PROMPT-ANDROID.md` bila Skills tidak tersedia pada akun/perangkatnya.

## Default aman

Gunakan cerita, karakter, musik, dan desain orisinal; jangan meniru IP pihak lain. Isi `who` untuk dialog; profil tiap karakter dipilih otomatis dari suara yang tersedia dan bisa dioverride lewat `voices` (ini bukan voice cloning). `auto` memakai Edge, mencoba ElevenLabs lebih dulu hanya untuk ID `eleven:` dengan API key, lalu fallback ke eSpeak dan `silent`; ungkapkan jika hasil jatuh ke `silent`. Edge terbatas pada timbre Ardi/Gadis bawaan; eSpeak lebih sintetis dan hanya membedakan pitch/kecepatan. ElevenLabs memerlukan ID unik per karakter untuk timbre berbeda. Provider yang dipaksa tidak fallback. Edge/ElevenLabs mengirim naskah ke penyedia layanan; untuk teks privat pilih `--provider espeak` atau `silent`. Jangan pernah mencetak atau menyimpan API key di JSON.

## Karakter cowok

Untuk tokoh laki-laki pakai `"model": "cowok"`, untuk perempuan `"model": "cewek"` (tambahan `sleeves`: `panjang`/`pendek`) dengan `shirt`, `pants`, `pants_style` (`panjang`/`pendek`), `shoes`, `skin`, `hair_c`. Kedip dan gerak mulut saat bicara otomatis. Lihat SPEC.md bagian "Model cowok" dan `examples/cowok-demo.json`. Hanya WebGL.

## Fitur VIP
Paket VIP menambah di `cast` cowok/cewek: `kacamata`, `luka` (ringan/sedang/parah), `hidung` (kecil/mancung/lebar/pesek). Di paket Free field ini ditolak. Lihat SPEC.md bagian Fitur VIP dan `examples/vip-demo.json`.
Senjata dan robot (VIP): `props.k` = `revolver`, `shotgun`, `senapan_1..5`, `sniper`, `rpg`, `golok`, `bat`, `kapak`, `perisai`, `robot`, dll. Daftar lengkap di SPEC.md; contoh `examples/senjata-demo.json`.
Aksi VIP: `aim`, `shoot [n] [jeda]`, `swing` (lihat SPEC.md, contoh `examples/tembak-demo.json`).
Paket VIP juga punya `look`/`cahaya`, `scripts/verify_video.py`, dan panduan di `references/vip/`. Alur wajib: baca `references/vip/daftar-periksa-dan-anti-slop.md`, render draf, jalankan `verify_video.py`, LIHAT lembar kontaknya, baru render final.
Kit Atmosfer VIP: `env` `malam_hujan`/`malam_kabut`, `cuaca`, `suasana`, properti desa horor, kamera `pov nama`, `fx kejut`/`fx kilat`, `caption_style: "sinema"`. Lihat SPEC.md bagian Kit Atmosfer VIP dan `examples/horor-demo.json`.
Gerak halus VIP: selalu 30 fps (juga draf), langkah simulasi 6 per frame, `blur` 1-4 (motion blur), dan wajah alami (mata sakade, alis mengikuti suara, kepala mengangguk saat bicara). Lihat SPEC.md bagian Gerak halus 30 fps VIP.
Adaptasi VIP: bila permintaan butuh benda/gerakan yang belum ada, jangan menolak. Ikuti `references/vip/adaptasi-dan-riset.md`: riset web (WebSearch/WebFetch) untuk ukuran dan cara nyata, rakit lewat `benda_baru`/`gerak_baru`, uji dengan `scripts/uji.py` dan perbaiki minimal dua putaran, uji di adegan dengan `--draft` + `verify_video.py`, baru kirim hasil beserta sumber.
Riset gerakan/benda: cari di web (WebSearch/WebFetch, minimal dua sumber), ikuti `references/vip/riset-web.md`, ubah catatan jadi `gerak_baru` dengan `scripts/riset_gerak.py`, lalu uji.
Kebebasan kreatif VIP: Claude bebas menambah benda, gerakan, lingkungan, kamera, dan suara yang jelas dibutuhkan, berpikir sebagai animator senior yang kreatif dan teliti, tanpa bertanya untuk hal kecil. Catat keputusan sendiri di `asumsi` dan ringkas di jawaban; permintaan eksplisit pengguna menang; batas hak cipta/orang nyata tetap. Lihat `references/vip/kreatif-senior.md`.
