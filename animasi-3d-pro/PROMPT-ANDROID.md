# Prompt ringkas Claude Free di Android

Salin prompt ini setelah mengunggah skill. Jika Skills tidak tersedia, tempel prompt dan lampirkan `SPEC.md` atau `examples/bobi-kue.json` agar format JSON tepat:

> Buat cerita animasi 3D orisinal (karakter manusia gaya Gorebox) tentang: **[ide saya]**. Hemat token: hasilkan satu `story.json` ringkas untuk engine Animasi 3D Pro, vertikal 9:16, 20–30 detik, 5–8 shot, narasi Bahasa Indonesia, WebGL HD. Tandai dialog dengan `who` (satu pembicara per shot) agar profil suara tiap karakter dipilih otomatis saat render; gunakan `narrator` untuk narasi. Ini memakai suara yang tersedia, bukan membuat voice clone. Jangan isi `voices` kecuali ada pilihan khusus. Jangan cetak kode renderer, rencana, atau penjelasan panjang. Jika kamu tidak punya tool shell/render, jangan klaim MP4 jadi: berikan JSON saja dan sebutkan satu kalimat bahwa render MP4 perlu dijalankan di komputer dengan Blender.

**Catatan:** Claude Free di Android tidak dapat menjalankan Chromium/FFmpeg di ponsel. Unduh ZIP skill dan pindahkan ke komputer untuk membuat MP4. Format cerita ada di `SPEC.md`; contoh lengkap ada di `examples/bobi-kue.json`.
