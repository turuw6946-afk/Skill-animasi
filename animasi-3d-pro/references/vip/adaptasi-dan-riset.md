# Adaptasi VIP: riset, rakit, uji, baru kirim

Dipakai saat permintaan butuh **benda atau gerakan yang belum ada** di skill (mis. payung, gitar, sepeda, gerakan hormat, menyapu). Jangan menolak dan jangan asal menebak: kerjakan seperti animator senior yang teliti. Semua dikerjakan lewat story (`benda_baru`, `gerak_baru`) sehingga engine tidak perlu diubah.

## Alur wajib

1. **Cek dulu yang sudah ada.** Benda bawaan: daftar `props` di SPEC.md ditambah senjata, robot, dan properti desa. Aksi bawaan: `walk`, `jump`, `wave`, `hold`, `drop`, `aim`, `shoot`, `swing`, dst. Pakai yang ada bila sudah cukup.
2. **Riset di web (WebSearch, WebFetch, image_search).** Skill ini tidak mengendalikan browser; yang dipakai pencarian dan pembacaan halaman. Kumpulkan:
   - Benda: ukuran asli (cm), bagian-bagian utama, bahan dan warna, siluet dari tiga sisi, ciri yang membuatnya langsung dikenali.
   - Gerakan: bagaimana orang sungguhan melakukannya, urutan fase (aba-aba, aksi, tahan, kembali), durasi wajar, bagian tubuh mana yang bergerak lebih dulu.
   Tulis catatan singkat (ukuran, fase, tautan sumber) sebelum merakit. Cantumkan sumber di jawaban akhir. Jangan menyalin gambar ber-hak-cipta; yang diambil hanya fakta bentuk dan ukuran.
3. **Rakit.**
   - Benda: 1 satuan = 1 meter. Bagian = bentuk dasar (`box`, `cyl`, `sph`, `ico`, `cone` runcing ke atas, `gable` atap pelana, `dia` berlian). `pos` = titik tengah bagian (y diukur dari tanah), `ukuran` = setengah panjang tiap sumbu (kotak 0,2 x 0,1 x 0,1 m ditulis `[0.1, 0.05, 0.05]`), `rot` = `[rx, ry, rz]` radian. Mulai dari bagian terbesar, lalu bagian kecil yang memberi karakter (gagang, kancing, lekukan). Bahan: `matte` kayu/kain, `shiny` logam/plastik, `soft` kain lembut, `glow` lampu.
   - Gerakan: bagi menjadi fase (aba-aba kecil berlawanan arah, aksi utama, tahan, kembali). Tiap bidang gerak berisi pasangan `[waktu 0-1, nilai]`. Gerak dihaluskan otomatis antar kunci. Nilai pada akhir kunci sebaiknya kembali ke 0 agar karakter pulih.
4. **Uji sampai memuaskan.**
   - Benda: `python3 scripts/uji.py benda story.json nama --out uji` lalu lihat `uji/lembar.jpg`: empat sisi dengan karakter sebagai pembanding ukuran, close-up, dan sisi belakang.
   - Gerakan: `python3 scripts/uji.py gerak story.json nama --out uji`: lima titik waktu, dari depan (baris atas) dan dari samping (baris bawah).
   - Periksa daftar di bawah. Jika ada yang gagal, ubah story dan uji lagi. Minimal dua putaran perbaikan untuk hal baru; jangan kirim putaran pertama.
5. **Uji dalam adegan nyata.** Render `--draft` cerita sebenarnya, jalankan `python3 scripts/verify_video.py hasil.mp4 --sheet lembar.png`, dan lihat lembarnya.
6. **Baru kirim.** Kirim video, lembar uji, dan ringkasan dua baris: apa yang dibuat dan sumber referensinya. Sebutkan batas jujur bila ada.

## Daftar periksa benda

- Siluet dikenali dari jauh (tanpa label).
- Ukuran masuk akal dibanding karakter (tinggi boneka sekitar 1,75 m).
- Tidak ada bagian melayang, menembus, atau menggantung tanpa penyangga.
- Warna dan bahan sesuai aslinya; ada satu detail kecil yang memberi karakter.
- Tidak lebih dari 250 bagian; bagian kecil sekali tidak terlihat di layar HP, jadi buang.

## Daftar periksa gerakan

- Ada aba-aba (gerak kecil berlawanan sebelum aksi) dan penutup yang tidak berhenti mendadak.
- Puncak gerak jelas di titik tengah lembar uji, dari depan dan dari samping.
- Sudut masuk akal: badan membungkuk lebih dari sekitar 45 derajat terlihat berlebihan kecuali memang disengaja.
- Durasi sesuai riset (hormat 1,5-2,5 detik, lambaian 1-2 detik).
- Kaki tetap menapak; kepala dan alis ikut bergerak bila perlu (`bY`, `pitch`).

## Bidang gerak (`gerak_baru.nama.kunci`)

| bidang | arti | rentang wajar |
|---|---|---|
| `arm`, `arml` | lengan kanan / kiri terangkat ke depan-atas | 0 sampai 3 |
| `arms`, `armls` | lengan kanan / kiri membuka ke samping | 0 sampai 2 |
| `lean` | badan condong; negatif = membungkuk ke depan | -1 sampai 0,6 |
| `pitch`, `yaw`, `roll` | seluruh badan menunduk, menoleh, miring | -0,8 sampai 0,8 |
| `y`, `x` | badan naik (loncat kecil) / bergeser samping | -0,3 sampai 0,6 |
| `sq` | remuk-regang (negatif = jongkok) | -0,3 sampai 0,3 |
| `mouth`, `eyeOpen`, `eye` | mulut terbuka, kelopak terbuka, ukuran mata | 0 sampai 1 / 1,5 |
| `bY`, `bT` | alis naik / alis miring (marah negatif) | -1,5 sampai 1,5 |

Contoh lengkap: `examples/adaptasi-demo.json` (payung + gerakan hormat).

## Batas jujur

Hanya bentuk dasar tanpa tekstur atau transparansi, jadi benda sangat organik (rambut, kain jatuh) hanya didekati. Benda yang bergerak sendiri (roda berputar) diatur lewat aksi properti (`spin`, `bob`, `to`). Gerakan memakai bidang di tabel; jari dan ekspresi mikro tidak bisa diatur satu per satu.
