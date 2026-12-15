# Pustaka VIP: benda dan gerakan siap pakai

Dibuat otomatis oleh `scripts/build_pustaka.py` (jangan diubah tangan). Isi: 105 benda dan 52 gerakan di `assets/vip/pustaka.json`.

## Cara memakai

Cukup sebut namanya di story; tidak perlu `benda_baru` atau `gerak_baru`. Saat story dibaca, bagian yang dipakai disalin otomatis (hanya edisi VIP).

```json
"props": {"s1": {"k": "sofa", "at": [1.5, 0]}},
"shots": [{"cam": "med budi", "do": ["budi show", "budi tepuk_tangan"]}]
```

- Tinggi dan lebar di bawah memakai skala 1 (1 satuan = 1 meter). Atur dengan `"s"` pada props.
- Bila story punya `benda_baru`/`gerak_baru` bernama sama, milik story yang dipakai (jadi bisa menimpa dan menyempurnakan).
- Nama pustaka tidak bentrok dengan benda atau aksi bawaan; validator menolak nama yang bentrok pada `benda_baru`/`gerak_baru`.
- Hasil kurang pas? Salin entri ke `benda_baru`/`gerak_baru`, ubah, lalu uji dengan `scripts/uji.py` (lihat `adaptasi-dan-riset.md`).
- Gerakan bertumpu pada pose badan atas; benda yang dipegang tetap lewat `hold`/`take` seperti biasa.

## Benda (105)

| nama | tinggi kira-kira (m) | lebar kira-kira (m) | bagian |
|---|---|---|---|
| `apel` | 0.10 | 0.08 | 3 |
| `api_unggun` | 0.55 | 0.84 | 13 |
| `ayam` | 0.43 | 0.38 | 7 |
| `bangku_halte` | 1.14 | 1.80 | 5 |
| `bangku_taman` | 0.92 | 1.50 | 4 |
| `bantal_kotak` | 0.14 | 0.40 | 1 |
| `batang_kayu` | 0.75 | 0.89 | 2 |
| `bola_kristal` | 0.34 | 0.28 | 2 |
| `botol` | 0.30 | 0.08 | 3 |
| `buku` | 0.04 | 0.22 | 3 |
| `cangkir` | 0.08 | 0.10 | 3 |
| `cangkul` | 1.00 | 0.18 | 2 |
| `cermin` | 1.70 | 0.70 | 3 |
| `drone_mainan` | 0.12 | 0.40 | 7 |
| `drum` | 0.52 | 0.52 | 3 |
| `drum_biru` | 0.93 | 0.58 | 2 |
| `ember` | 0.37 | 0.30 | 3 |
| `gawang` | 1.23 | 2.46 | 4 |
| `gazebo` | 3.00 | 3.00 | 6 |
| `gelas` | 0.12 | 0.06 | 2 |
| `gergaji` | 0.27 | 0.62 | 2 |
| `gerobak` | 0.70 | 2.10 | 5 |
| `gitar` | 1.39 | 0.38 | 5 |
| `globe` | 0.53 | 0.37 | 5 |
| `gubuk_seng` | 2.40 | 3.60 | 12 |
| `hidran` | 0.78 | 0.32 | 4 |
| `jam_dinding` | 0.16 | 0.54 | 4 |
| `jembatan_kecil` | 1.00 | 2.60 | 17 |
| `jendela` | 1.20 | 0.90 | 4 |
| `kaleng` | 0.12 | 0.06 | 2 |
| `kamera` | 0.17 | 0.20 | 3 |
| `kardus` | 0.41 | 0.52 | 3 |
| `karpet` | 0.03 | 1.80 | 2 |
| `karung_goni` | 0.72 | 0.52 | 3 |
| `keranjang_buah` | 0.26 | 0.38 | 4 |
| `keyboard_musik` | 0.77 | 1.10 | 10 |
| `kompor` | 0.93 | 0.60 | 10 |
| `koper` | 0.75 | 0.56 | 4 |
| `kotak_pos` | 1.00 | 0.40 | 3 |
| `kristal` | 0.60 | 0.42 | 3 |
| `kulkas` | 1.70 | 0.67 | 4 |
| `kunci_inggris` | 0.30 | 0.08 | 3 |
| `kursi` | 0.97 | 0.44 | 6 |
| `lampu_berdiri` | 1.81 | 0.44 | 3 |
| `lampu_jalan` | 3.02 | 0.70 | 5 |
| `lampu_meja` | 0.51 | 0.28 | 3 |
| `laptop` | 0.24 | 0.34 | 3 |
| `lemari` | 1.90 | 1.10 | 5 |
| `mahkota` | 0.15 | 0.25 | 8 |
| `meja_kecil` | 0.47 | 0.60 | 3 |
| `meja_kerja` | 0.77 | 1.40 | 4 |
| `meja_makan` | 0.77 | 1.60 | 5 |
| `menara_air` | 4.00 | 1.90 | 6 |
| `mikrofon` | 1.49 | 0.30 | 3 |
| `mobil_kecil` | 0.76 | 1.92 | 9 |
| `motor` | 0.97 | 1.94 | 7 |
| `obor` | 0.82 | 0.10 | 4 |
| `obor_dinding` | 0.53 | 0.19 | 3 |
| `pagar_kayu` | 0.90 | 1.90 | 9 |
| `palu` | 0.33 | 0.14 | 2 |
| `panci` | 0.26 | 0.38 | 4 |
| `panci_hitam` | 0.32 | 0.53 | 3 |
| `papan_iklan` | 2.60 | 2.00 | 4 |
| `papan_pengepul` | 2.30 | 2.00 | 4 |
| `papan_tulis` | 1.60 | 1.80 | 5 |
| `payung` | 1.45 | 1.24 | 4 |
| `pedang_kayu` | 0.65 | 0.14 | 3 |
| `perahu` | 1.50 | 2.48 | 5 |
| `peti_harta` | 0.58 | 0.58 | 5 |
| `piala` | 0.33 | 0.25 | 5 |
| `pintu` | 2.05 | 1.00 | 3 |
| `piring` | 0.02 | 0.24 | 2 |
| `ponsel` | 0.01 | 0.14 | 2 |
| `pot_tanaman` | 0.51 | 0.32 | 6 |
| `rak_buku` | 1.80 | 1.00 | 12 |
| `rak_dapur_seng` | 1.72 | 1.40 | 5 |
| `raket` | 0.43 | 0.36 | 2 |
| `rambu_stop` | 2.00 | 0.60 | 3 |
| `ranjang` | 1.10 | 2.06 | 5 |
| `roti` | 0.10 | 0.24 | 2 |
| `sekop` | 0.94 | 0.18 | 3 |
| `selimut_kotak` | 0.12 | 1.24 | 1 |
| `semak` | 0.51 | 1.12 | 3 |
| `senter` | 0.23 | 0.08 | 3 |
| `sepeda` | 0.76 | 1.74 | 9 |
| `skateboard` | 0.11 | 0.80 | 5 |
| `sofa` | 0.80 | 1.96 | 6 |
| `speaker` | 0.70 | 0.39 | 3 |
| `talenan` | 0.04 | 0.40 | 2 |
| `tali_gulung` | 0.08 | 0.20 | 2 |
| `tangga` | 1.80 | 0.45 | 8 |
| `tas_ransel` | 0.45 | 0.34 | 4 |
| `teko` | 0.21 | 0.35 | 4 |
| `tembok_seng` | 2.10 | 3.10 | 2 |
| `tenda` | 1.00 | 1.81 | 2 |
| `tikar_pandan` | 0.03 | 2.20 | 2 |
| `timbangan` | 1.24 | 0.70 | 4 |
| `toko_sembako` | 3.05 | 4.60 | 7 |
| `tong_sampah` | 0.75 | 0.44 | 3 |
| `tongkat_sihir` | 0.92 | 0.10 | 2 |
| `trotoar_kota` | 0.14 | 5.00 | 3 |
| `tumpukan_buku` | 0.16 | 0.24 | 4 |
| `tumpukan_kaleng` | 0.07 | 0.49 | 18 |
| `tv` | 0.82 | 1.10 | 4 |
| `vas_bunga` | 0.65 | 0.16 | 7 |

## Gerakan (52)

| nama | durasi (detik) | bidang gerak yang dipakai |
|---|---|---|
| `angguk_setuju` | 1.4 | bY, pitch |
| `angkat_beban` | 2.6 | arm, arml, bT, lean, mouth, sq |
| `angkat_tangan` | 1.6 | arm, lean |
| `bangga` | 2.2 | armls, arms, bY, lean, mouth, pitch |
| `berdoa` | 3.0 | arm, arml, bY, eyeOpen, lean, pitch |
| `berlutut` | 2.4 | arm, lean, pitch, sq |
| `berpikir` | 2.6 | arm, bY, eyeOpen, pitch, yaw |
| `bersandar` | 3.0 | arm, pitch, roll, x |
| `bersembunyi_takut` | 2.4 | arm, arml, bY, eyeOpen, lean, sq, x |
| `geleng_kecewa` | 2.0 | bT, bY, mouth, pitch, yaw |
| `hormat_dalam` | 2.4 | armls, arms, bY, lean |
| `isyarat_diam` | 2.0 | arm, bY, eye, lean |
| `jongkok` | 1.8 | arm, arml, lean, sq |
| `kaget_mundur` | 1.4 | arm, arml, armls, arms, bY, eye, lean, mouth, y |
| `ketuk_pintu` | 1.8 | arm, lean, yaw |
| `lambai_besar` | 2.0 | arm, arml, bY, mouth |
| `lap_keringat` | 2.2 | arm, eyeOpen, lean, mouth, pitch |
| `lompat_girang` | 1.8 | arm, arml, mouth, sq, y |
| `makan` | 3.0 | arm, lean, mouth, pitch |
| `marah_besar` | 2.0 | armls, arms, bT, bY, lean, mouth, pitch, roll |
| `melempar` | 1.2 | arm, lean, yaw |
| `memanggil` | 2.0 | arm, bY, lean, mouth |
| `memeluk_diri` | 2.6 | arm, arml, armls, arms, pitch, sq |
| `memukul_palu` | 2.0 | arm, lean, mouth |
| `menangkap` | 1.2 | arm, arml, eye, lean |
| `menari_santai` | 4.0 | arm, arml, mouth, roll, y, yaw |
| `menarik` | 2.0 | arm, arml, bT, lean, mouth |
| `mencari` | 3.0 | arm, eye, lean, pitch, yaw |
| `mendorong` | 2.0 | arm, arml, bT, lean, mouth |
| `menggigil` | 2.4 | arm, arml, armls, arms, mouth, sq, x |
| `mengintai` | 2.8 | arm, bT, lean, sq, yaw |
| `mengintip` | 2.2 | eye, lean, pitch, x, yaw |
| `menguap` | 2.4 | arm, eyeOpen, lean, mouth, pitch |
| `meniup` | 1.6 | eye, lean, mouth, pitch |
| `menoleh_cepat` | 1.5 | bY, eye, pitch, yaw |
| `menunjuk_jauh` | 1.6 | arm, lean, yaw |
| `menyapu` | 3.0 | arm, arml, lean, pitch, x, yaw |
| `meregang` | 2.6 | arm, arml, eyeOpen, lean, mouth, pitch |
| `minum` | 2.4 | arm, eyeOpen, lean, pitch |
| `pose_superhero` | 2.4 | armls, arms, bT, bY, lean, pitch |
| `salam_tangan` | 1.8 | arm, bY, lean |
| `sedih_menunduk` | 3.0 | arms, bT, bY, eyeOpen, lean, pitch |
| `selamat_tinggal` | 3.0 | arm, bY, mouth, pitch |
| `sempoyongan` | 3.0 | armls, arms, eyeOpen, roll, x, yaw |
| `senam_pagi` | 4.0 | armls, arms, lean, mouth, roll |
| `tarik_napas` | 3.6 | armls, arms, eyeOpen, lean, pitch, y |
| `tepuk_tangan` | 2.0 | arm, arml, mouth, y |
| `tertawa_lepas` | 2.2 | arm, eyeOpen, lean, mouth, pitch, y |
| `tinju_atas` | 1.4 | arm, lean, mouth, y |
| `tinju_depan` | 1.0 | arm, bT, lean, yaw |
| `tos` | 1.2 | arm, lean, mouth |
| `tutup_telinga` | 2.2 | arm, arml, eyeOpen, mouth, roll, sq |
