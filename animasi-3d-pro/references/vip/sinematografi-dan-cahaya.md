# Sinematografi dan cahaya (VIP)

Ringkasan praktis dari panduan Blender Skills (kamera, pencahayaan, compositing), disesuaikan dengan field Animasi Rebox. Baca sebelum menulis `cam` tiap shot dan sebelum memilih `env`/`cahaya`/`look`.

## Kamera: niat dulu, baru gerak
| Perasaan | Pakai di Rebox | Catatan |
|---|---|---|
| Pembukaan / skala | `wide`, `wide +push` | Tunjukkan tempat dan jarak antar karakter sebelum dekat |
| Percakapan | `med <nama>`, `two a b`, `over` | Ganti pembicara = ganti shot; jangan lompat tanpa alasan |
| Emosi / reaksi | `close <nama>` | Simpan untuk satu momen penting, jangan tiap kalimat |
| Ketegangan | `wide +push` pelan, `low` | Dolly masuk = tekanan naik |
| Kekuatan / ancaman | `low` (kamera rendah) | Subjek tampak besar |
| Tidak stabil / dokumenter | `"look": {"handheld": 0.3}` | Getar halus seluruh video; 0.2–0.4 saja |

Aturan komposisi: subjek terbaca dari siluetnya; beri ruang di arah pandang/laras; cakrawala lurus kecuali disengaja; hindari garis latar yang menempel di kepala; ada depan–tengah–belakang. Jangan memakai satu jenis shot untuk semua; setiap shot punya alasan. Cek framing di awal, tengah, dan akhir gerak kamera.

Getar saat menembak: setiap `shoot` mengguncang kamera otomatis (peluruh ±0,1 detik); beberapa tembakan beruntun menumpuk, dibatasi agar tidak mabuk.

## Cahaya
- Tiga titik: kunci (sekitar 45° di atas, 30° ke samping), isi (sisi berlawanan, setengah sampai seperempat terang), tepi (belakang, memisahkan subjek dari latar). Engine memakai satu matahari + langit; pilih `env` dan `cahaya` untuk mengarahkan suasananya.
- Suhu warna: lilin/senja hangat ≈ 1800–3200 K (oranye), siang ≈ 5500 K (netral), mendung ≈ 6500 K, bulan ≥ 8000 K (biru).
- `"cahaya"`: `siang` (bawaan env), `hangat`, `senja`, `dingin`, `horor` (gelap, kabut tebal, satu sumber), `studio` (bersih, terang merata).
- Horor: kontras tinggi, bayangan dalam, kabut, jangan terang rata. Sumber tunggal yang termotivasi.

## Tumpukan akhir (`look`)
Urutan: grade → glow → vignette → grain (grain dan vignette selalu paling atas).
- `grade`: `netral`, `hangat`, `dingin`, `sinema` (bayangan kebiruan, cahaya terang kehangatan), `gelap`, `pudar`.
- `glow` 0–1: kilau lembut hanya di area terang. Jangan membuat semua piksel terang berkilau.
- `vignette` 0–1: gelap halus di tepi. `grain` 0–1: butiran film; 0.2–0.5 cukup, mencegah kesan "mulus plastik".
- Perbaiki eksposur dulu, baru grade kreatif; jangan menghancurkan hitam untuk menutupi cahaya yang buruk.

Contoh: `examples/look-demo.json`.
