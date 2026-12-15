# Riset web untuk gerakan dan benda (VIP)

Saat permintaan butuh gerakan atau benda yang belum ada, cari referensinya di web dulu, lalu ubah jadi angka. Skill ini memakai pencarian web dan pembacaan halaman (WebSearch, WebFetch, image_search). Kendali browser langsung (klik, login) tidak termasuk dan bergantung paket; riset tidak membutuhkannya.

## Cara mencari

1. Cari dengan 3 sudut: cara melakukannya (`cara <gerakan> yang benar`, `<gerakan> step by step`), animasinya (`<gerakan> animation reference frames`, `<gerakan> keyframe timing`), dan fakta angka (`<benda> dimensions cm`, `<benda> ukuran standar`).
2. Baca minimal dua halaman berbeda dengan WebFetch (panduan olahraga/etiket/kerajinan, tutorial animasi, katalog produk). Bandingkan: ambil angka yang sama-sama muncul, abaikan yang menyimpang jauh.
3. Gambar referensi (image_search) hanya untuk dilihat bentuk dan siluetnya; jangan menyalin karya orang.
4. Catat sumbernya. Tanpa dua tautan https, `riset_gerak.py` menolak catatan.

## Yang harus diambil dari riset gerakan

- Fase berurutan: aba-aba (gerak kecil ke arah berlawanan), aksi utama, tahan, kembali.
- Sudut puncak per bagian tubuh dalam derajat (badan, lengan, kepala) dan durasi tiap fase dalam detik.
- Bagian mana yang mulai lebih dulu (pinggul, lalu badan, lalu kepala; tangan menyusul).

Tanpa angka pasti: pakai rentang wajar (lambaian 1-2 detik, hormat 1,5-2,5 detik, loncat 0,6-0,9 detik) dan tandai sebagai perkiraan di catatan.

## Dari catatan ke gerakan

1. Tulis `catatan.json` (format ada di kepala `scripts/riset_gerak.py`): nama, durasi, dua sumber atau lebih, dan fase berisi `detik` dengan sudut `_deg`.
2. `python3 scripts/riset_gerak.py catatan.json --ke story.json` mengubah derajat menjadi nilai engine (bungkuk positif = ke depan), memeriksa batas wajar, menambah titik awal dan akhir nol, lalu menggabungkannya ke `gerak_baru`.
3. Uji dengan `python3 scripts/uji.py gerak story.json nama`, bandingkan lembarnya dengan deskripsi di sumber, perbaiki angkanya, ulangi. Lanjut ke alur di `adaptasi-dan-riset.md`.

## Catatan riset yang disertakan saat kirim hasil

Dua baris: apa yang dibuat, dan tautan sumber utama. Bila ada angka yang diperkirakan, katakan.
