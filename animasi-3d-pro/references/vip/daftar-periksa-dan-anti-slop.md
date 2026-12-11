# Daftar periksa dan tanda "video AI asal-asalan" (VIP)

## Jangan diserahkan bila ada ini (hapus unsurnya)
Dirangkum dari daftar "never ship" Motionmaxxing dan aturan Remotion, disesuaikan dengan video cerita 3D:
1. Teks/HUD tempelan: nama film di pojok, penghitung "02 / ADEGAN", timecode, bilah progres.
2. Subtitle atau tulisan di luar zona aman (tengah ±75% tinggi untuk 9:16; sisi atas/bawah tertutup UI platform).
3. Pembukaan datar tanpa gerak di 0,5 detik pertama; penutup berupa kartu logo + URL yang ditahan lama.
4. Latar polos satu warna tanpa kedalaman (selalu ada tanah, langit, kabut, bayangan).
5. Gerak linear; semua objek masuk bersamaan; hanya fade tanpa gerak.
6. Klaim/angka karangan yang ditampilkan seolah nyata.
7. Naskah slogan: "Bukan sekadar X, tapi Y", daftar tiga kata, "masa depan dari".
8. Emoji sebagai ikon (warna platform memecah palet); gambar glyph sendiri atau teks.
9. Video yang belum dilihat: render berjalan, lalu LIHAT framenya.

## Palet dan teks
Satu warna dasar + satu warna andalan + satu aksen + netral (60/30/10). Warna andalan maksimal satu elemen per frame; kilau hanya pada elemen itu. Teks utama tebal (≥600), jarak antarbaris dalam px bukan em.

## Daftar periksa sebelum menyerahkan
- [ ] Tidak ada gerak linear; masuk = 2–3 properti, bertahap; keluar lebih cepat dari masuk
- [ ] Ada ≥3 momen diam; ada hantaman dengan SFX 2 frame lebih awal
- [ ] Kamera punya alasan di tiap shot; tidak semua `wide` atau semua `close`
- [ ] `look`/`cahaya` dipilih sengaja (bukan bawaan tanpa niat) bila film sinematik
- [ ] `verify_video.py` lolos: tidak ada layar hitam/beku, puncak ≤ −1 dBTP, kenyaringan wajar
- [ ] Lembar kontak dilihat satu per satu: teks tidak terpotong, karakter tidak tembus satu sama lain, senjata tidak melayang
- [ ] Render ulang setelah perbaikan, bukan menilai berkas lama (`--out` folder baru)

## Alur kerja (rencana → bangun → periksa)
1. Tentukan satu ide dan satu keyakinan yang dibeli tiap beat (kait, balik arah, bukti, penutup); beat tanpa tujuan dibuang.
2. Tulis story.json; `validate_story.py`.
3. Render draf (`--draft`), `verify_video.py`, lihat lembar kontak.
4. Perbaiki yang tampak; render ulang; baru render final.
