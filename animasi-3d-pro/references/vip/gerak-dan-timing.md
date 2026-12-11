# Gerak dan timing (VIP)

Angka di bawah diambil dari panduan Motionmaxxing (pengukuran frame demi frame pada karya profesional, @30 fps; 1 frame = 0,033 s) dan Remotion Motion Graphics, lalu dipetakan ke aksi Rebox. Tanpa informasi lain, gunakan nilai tengahnya.

## Durasi bawaan (nilai tengah terukur)
| Gerakan | Frame @30 | Detik |
|---|---|---|
| Masuk/geser/skala | 12 | 0,40 |
| Opasitas masuk | 6 | 0,20 |
| Keluar (geser) | 13–14 | ±0,45 |
| Keluar (skala) | 10 | 0,33 |
| Penutup/CTA, gerak pendukung | 6 | 0,20 |
Batas wajar: 6 frame (cepat) sampai 24 frame (lambat). Semua gerak 20–30 frame = lebih lambat dari rata-rata profesional, terasa "berat dan ragu".

## Kurva
- **Mendarat melambat, pergi menambah cepat.** 58% pendaratan memakai ease-out; 37% keluaran memakai ease-in. Benda yang "dibuang" keluar frame harus berakselerasi dan berakhir di kecepatan puncak.
- **Tidak pernah linear** untuk gerak organik. Rebox sudah memakai pegas (spring) teredam untuk sendi; jangan menambah interpolasi linear di aksi baru.
- **Masuk dengan bergerak**, bukan hanya fade: kombinasi 2–3 properti (posisi + skala + opasitas). Fade murni = tanda "video AI".
- **Stagger:** beberapa objek masuk beruntun dengan jeda 1–3 frame (56% jeda terukur 1 frame, 13% 2 frame); jangan semua serentak. Di Rebox: beri `pop` pada karakter/benda dengan selang 0,05–0,15 s.

## Prinsip animasi yang dipakai karakter
1. **Antisipasi** sebelum aksi. `swing` memakai angkat–hantam; untuk aksi lain beri jeda kecil (0,1–0,2 s) atau `idle` sebelum aksi besar.
2. **Busur** — lengan dan kaki mengikuti lengkung, bukan garis lurus (siku/lutut sudah terpisah dari bahu/pinggul).
3. **Tumpang tindih** — bagian yang lebih jauh dari pusat tertinggal sedikit (tangan setelah lengan, kepala setelah badan; hentakan `shoot` merambat dari lengan ke badan).
4. **Berat lewat jarak antar pose**: telapak kaki selalu menapak, badan turun-naik mengikuti langkah, condong ke depan saat lari.
5. **Idle halus** — napas, geser berat, kedip; jangan berlebihan.
6. **Overshoot kecil** hanya untuk aksen (±12% gerak), tidak pada penutup.

## Ritme
- Ada sesuatu yang bergerak dalam 0,5 detik pertama; jangan lebih dari 3 detik tanpa elemen visual baru.
- **Tahan** (diam total) 0,5–0,7 s sebelum momen penting. Gerak terus-menerus terkesan amatir; kontras gerak–diam terkesan mahal. Minimal tiga momen diam per video 30 detik.
- **Potong saat bergerak, bukan saat diam.** Shot baru dimulai sudah bergerak; penutup lebih kecil/pelan daripada pembuka.
- Struktur 30 detik: 0–1,5 s kait (aksi paling kuat), 1,5–3 s konteks, 3–22 s isi (3–4 beat: hantam → tahan → bangun), 22–27 s puncak/hasil, 27–30 s penutup tenang.
- Satu benda "disorot" per frame; jangan semua beat jadi titik penting (maks. seperempat).

## Pemetaan ke Rebox
`go`/`run` dengan durasi eksplisit untuk irama; `jump`/`hop` untuk aksen; `aim`, `shoot`, `swing` (VIP); `look`/`face` menyusul gerak badan 0,1–0,2 s kemudian agar mata mendahului kepala.
