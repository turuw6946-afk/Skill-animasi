# Panduan `story.json`

`make.py` membaca satu JSON. Gunakan tanda petik ganda JSON (bukan Python), warna hex enam digit, dan angka koordinat dalam meter. Validasi dengan `python3 scripts/validate_story.py story.json` sebelum render.

## Struktur minimum

```json
{
  "title": "Bobi dan Kue yang Kabur",
  "env": "day",
  "mood": "fun",
  "voice": "ardi",
  "narrator": "bobi",
  "cast": {
    "bobi": {"c": "#ff7a59", "hat": "cap", "hc": "#ffd54a", "at": [-1.9, 0.8]}
  },
  "props": {
    "kue": {"k": "cake", "at": [-1.9, 0.8], "s": 0.6, "hide": true}
  },
  "shots": [
    {
      "say": "Hari ini Bobi punya satu tugas sederhana: mengantar kue dengan selamat.",
      "cam": "wide +cut",
      "do": ["bobi pop", "bobi hold kue", "kue pop", "bobi wave @tugas"]
    }
  ]
}
```

## Properti tingkat atas

| Kunci | Nilai | Default / catatan |
|---|---|---|
| `title` | string | Wajib; dipakai untuk judul dan nama folder output. |
| `env` | `day`, `sunset`, `night`, `candy`, `snow`, `gorebox` (arena sandbox abu-abu: tembok beton, peti kayu, tong, ramp, garis lantai), `gorebox_void` (lantai grid kosong), `gorebox_plains` (padang rumput), `gorebox_desert`, `gorebox_snow`, `gorebox_dock` (dermaga di atas air), `gorebox_pillars` (pilar-pilar); semua gaya GoreBox, properti penuh hanya di WebGL | `day`. |
| `music` | `true`/`false` | `false`; musik latar mati secara bawaan (tanpa dengung/nada "tit tit"). SFX memakai bunyi benturan/derau lembut, bukan nada. |
| `mood` | `fun`, `calm`, `epic`, `spooky` | `fun`; skor musik prosedural, dipakai hanya bila `music` bernilai `true`. |
| `caption_style` | `classic`, `mascot` | `classic`; `mascot` memakai caption putih tebal huruf kapital, outline hitam kuat, dan label nama pembicara. |
| `font` | nama font terpasang | `Arial`, atau `Impact` untuk `mascot`; pilih font yang tersedia di mesin render. |
| `voice` | `ardi`, `gadis`, `eleven:<voice_id>`, atau nama suara `...Neural` | `ardi`; suara fallback/global dan dasar profil otomatis pertama. |
| `voices` | object `{namaKarakter: voice}` | Opsional; override suara otomatis per karakter. Gunakan `_` untuk suara global/fallback. |
| `narrator` | nama karakter dari `cast` | Opsional; karakter default yang bicara dan mulutnya bergerak. |
| `rate` / `pitch` | `+4%`, `-5%`, `+0Hz` | Pengaturan TTS Edge; default `+4%` / `+0Hz`. |
| `fps` | integer 12–60 | `30`; `--draft` memaksa 24. |
| `cast` | object karakter | Wajib, sedikitnya satu. |
| `props` | object properti | Opsional. Nama tidak boleh sama dengan nama karakter. |
| `shots` | array shot | Wajib. Satu shot biasanya satu kalimat/aksi. Maksimal 120 shot. |

Total durasi video maksimal 120 detik. Validator hanya memperkirakannya; renderer menolak hasil TTS yang melebihi 2 menit.

### Suara otomatis per karakter

- Isi `who` pada shot dialog agar karakter itu yang bicara dan mulutnya tersinkron. Satu shot memakai satu pembicara.
- Renderer memilih profil yang stabil menurut urutan `cast`: karakter pertama memakai `voice` (default Ardi), karakter kedua memakai suara Neural Indonesia lain (Ardi/Gadis), lalu karakter tambahan diberi variasi pitch/kecepatan. Ini pemilihan dari suara tersedia, bukan pembuatan atau kloning suara baru. Pakai `voices` untuk override manual; override mempertahankan rate/pitch global.
- Shot tanpa `who` memakai profil `narrator` bila ada; tanpa `narrator`, memakai `voice` global tanpa gerak mulut karakter.
- Edge TTS memerlukan internet dan pilihan otomatis bawaan terbatas pada Ardi/Gadis; karakter tambahan berbagi dua timbre itu dengan variasi prosodi. eSpeak lokal memakai satu suara Indonesia sintetis dan hanya dapat meniru perbedaan pitch/kecepatan.
- Provider `auto` mencoba ElevenLabs hanya jika suara berupa `eleven:<voice_id>` dan `ELEVEN_API_KEY` tersedia, lalu fallback ke Edge, eSpeak, dan `silent` jika tahap sebelumnya gagal. ElevenLabs tidak memakai variasi rate/pitch ini; untuk timbre berbeda, atur `voices` dengan ID unik untuk setiap karakter. Provider yang dipaksa (`edge`, `eleven`, `espeak`, `silent`) tidak mencoba provider cadangan.

## Karakter dan properti

Nama karakter/properti adalah ID huruf kecil yang diawali huruf dan hanya memakai `a-z`, `0-9`, `_`, `-` (maksimal 32 karakter).

Karakter:

```json
"bobi": {"model":"cowok", "shirt":"jingga", "pants":"jeans", "hat":"cap", "hc":"#ffd54a", "at":[-1, 0.5], "s":1, "hide":true, "face":"happy"}
```

- `model`: `cowok` (bawaan bila dikosongkan) atau `cewek`. Keduanya boneka manusia 3D gaya Gorebox; karakter kartun lama (`chibi`) sudah dihapus dan ditolak validator. `hc`: warna aksesori topi; `hair_c`: warna rambut `#RRGGBB`. Pakaian dan kulit diatur lewat `shirt`, `pants`, `shoes`, `skin` (lihat bagian boneka di bawah).
- `hat`: `none`, `cap`, `crown`, `tuft`, `antenna`, `bow`, `party`, `cat`, `bunny`.
- `at`: posisi awal `[x,z]`. `x` positif ke kanan frame, `z` mendekat ke kamera.
- `s`: skala positif; `hide:true` menyembunyikan karakter sampai aksi `show` atau `pop`.
- `face`: ekspresi awal opsional.

Properti:

```json
"bola": {"k":"ball", "at":[2.2, 1.8], "s":1, "c":"#ffd23f", "hide":true}
```

`k` mendukung `ball`, `crate`, `tree`, `rock`, `house`, `cake`, `balloon`, `star`, `coin`, `flower`, `mushroom`, `gift`, `heart`, `sign`, `cloud`. Untuk `at`, gunakan `[x,z]` atau `[x,y,z]`. Posisi lantai yang nyaman biasanya `x=-3..3`, `z=-1..2`.

### Benda sesuai bentuk aslinya

Benda tidak lagi bergaya voxel/balon lembek. Kotak dan papan punya sisi rata dengan pinggiran kecil (peti dari papan, rangka, dan palang miring; blok beton), dan benda bundar dibuat dengan bentuk putar yang halus: tong (`barrel`, dengan lingkar besi), jamur (tudung dan batang), balon berbentuk tetesan, koin dengan tepi, hati, dan silinder bersisi rata. Properti baru: `"k": "barrel"` (warna lewat `c`). Arena gorebox memakai peti dan tong yang sama.

### Pohon low-poly

Properti `"k": "tree"` dan pohon dekor lingkungan memakai model `assets/pohon.json` (batang + daun, daun mengikuti warna lingkungan atau `c` pada properti). Dibuat ulang dengan `python3 scripts/build_tree.py --obj assets/source/Lowpoly_tree_sample.obj`. Contoh: `examples/pohon-demo.json`. Tanpa berkas itu, renderer memakai pohon bola lama.

### Rumput dan tanah

Lingkungan berumput (`day`, `sunset`, `night`, `gorebox_plains`) memakai tanah dengan variasi nyata: rumput bercorak (bagian kering, gerombol gelap, serat daun), bercak tanah coklat berkerikil, relief mikro yang menangkap cahaya, dan ribuan helai rumput 3D low-poly. Arena beton, dermaga, dan salju tetap bersih tanpa rumput. Hanya WebGL.

### Gerak karakter

- **Memegang barang** (`hold`/`drop`): barang terbang melengkung ke tangan, lengan terangkat ke depan dengan siku menekuk dan ayunannya mengecil. `drop` menjatuhkan barang ke tanah, dan karakter lain bisa langsung `hold` barang yang sama. Contoh: `examples/ambil-barang-demo.json`.
- **Postur diam:** berat badan bergeser ke satu kaki (lutut lain menekuk), badan bernapas, dan kepala sedikit bergoyang.
- **Bicara:** lengan bebas ikut memberi isyarat kecil mengikuti suara. Pendengar menoleh ke pembicara dan pembicara menoleh ke lawan bicara terdekat.
- **Posisi:** karakter yang diam dan terlalu dekat otomatis bergeser pelan supaya tidak menumpuk.

Jalan/lari memakai profil kecepatan trapesium: langsung berangkat, melaju stabil, lalu mengerem singkat (tidak ada start lambat yang terlihat ragu). Badan langsung menghadap arah jalan; lutut dan siku sedikit menekuk saat diam.

### Model cowok dan cewek (karakter 3D)

Tambahkan `"model": "cowok"` (laki-laki, `assets/cowok.json`) atau `"model": "cewek"` (perempuan, `assets/cewek.json`) pada karakter. Hanya renderer WebGL yang mendukungnya, dan itu otomatis dipilih.

- `shirt`: warna baju. `pants`: warna celana. `pants_style`: `panjang` (default) atau `pendek` (celana pendek, betis tampak kulit). `shoes`: warna sepatu. `skin`: `terang`, `langsat`, `sawo`, `gelap`, atau `#RRGGBB`. `hair_c`: warna rambut.
- Khusus cewek: `sleeves`: `panjang` (default) atau `pendek`. Cewek punya siku dan lutut yang menekuk saat jalan. Contoh: `examples/cowok-cewek-demo.json`; model dibuat ulang dengan `python3 scripts/build_prisma.py --proj assets/source/Female.proj`.
- Warna boleh nama (`merah`, `biru tua`, `hijau muda`, `jeans`, `khaki`, `hitam`, `putih`, `pink`, ...) atau hex `#RRGGBB`.
- Mata berkedip sendiri secara acak (kadang dua kali, sering sesaat sebelum bicara). Mulut mengikuti suara per suku kata: terbuka, melebar, atau membulat, lalu menutup di antara kata.
- `face`, `look`, `wave`, `nod`, `go`, `run`, dan aksi lain bekerja seperti karakter biasa. `hair` (gaya rambut) tidak berlaku; rambut sudah bagian model.
- Gerak halus: sendi bergerak lewat pegas (tidak patah), badan atas berputar berlawanan dengan pinggul saat jalan, napas dan geser berat badan saat diam, kepala menoleh dengan jeda kecil.
- Contoh: `examples/cowok-demo.json`. Untuk mengganti model, jalankan `python3 scripts/build_character.py --fbx assets/source/GoreDoll.fbx --texture assets/source/newDoll.png`.

## Shot, dialog, aksi

- `say`: teks narasi/dialog dalam bahasa yang didukung suara. Satu kalimat per shot memudahkan sinkronisasi. Durasi akhir mengikuti audio TTS aktual.
- `who`: karakter yang bicara pada shot tersebut; override `narrator` dan menggerakkan mulut. TTS memakai `voices[who]` bila ada, jika tidak memilih profil otomatis karakter.
- `cam`: kamera awal shot; kamera pertama otomatis cut. Shot tanpa `cam` kembali ke `wide`, jadi tulis `cam` lagi bila ingin mempertahankan sudut sebelumnya.
- `dur`: durasi minimum shot dalam detik. Untuk shot tanpa `say`, default dua detik.
- `do`: array perintah aksi, biasanya satu atau dua aksi utama.

Format aksi: `"<subjek> <aksi> [argumen] [@kata|@detik]"`. Aksi mengikuti waktu audio shot. `@kata` menempatkan aksi saat kata tersebut terdengar; `@1.2` menempatkan aksi 1,2 detik setelah awal shot. Awalan `=` pada argumen angka berarti durasi sampai kata itu, misalnya `kue arc -0.6 1.3 3.5 =BRUK 0 @menginjak`.

Contoh:

```json
"do": [
  "bobi go -0.6 1.3 2.6 @mulai",
  "bola pop @bola",
  "kue arc -0.6 1.3 3.5 =BRUK 0 @menginjak",
  "sfx whoosh @terbang",
  "fx confetti bobi @seru",
  "cam close bobi +cut @BRUK"
]
```

### Aksi karakter

| Aksi | Contoh | Efek |
|---|---|---|
| Jalan/lari | `bobi go x z [detik]`, `bobi run x z [detik]` | Bergerak ke koordinat x,z. |
| Lompat | `bobi jump [tinggi]`, `bobi hop [jumlah]`, `bobi flip`, `bobi spin` | Lompat, loncat berulang, salto, atau berputar. |
| Gestur/reaksi | `wave`, `nod`, `shake`, `point x z`, `shock`, `laugh`, `sad`, `bonk`, `fall`, `up`, `dance [detik]` | Gerakan dan ekspresi kartun. |
| Arah/ekspresi | `look mimi`, `look cam`, `look off`, `face happy` | Ekspresi: `neutral`, `happy`, `sad`, `angry`, `shock`, `sleepy`, `love`, `smug`, `evil`. |
| Properti yang dipegang | `hold kue`, `drop` | Pegang/lepas properti. |
| Visibilitas | `pop`, `hide`, `show`, `sparkle` | Muncul, hilang, tampil, atau berkilau. |

### Aksi properti

- Gerak: `bola to x y z [detik]`; lintasan: `kue arc x z tinggi detik [yAkhir]`.
- Efek: `spin [rad/detik]`, `stop`, `bob`, `shake`, `grow skala`.
- Visibilitas: `pop`, `hide`, `show`.

### Efek/SFX

- `fx confetti <target>`, `fx sparkle <target>`, `fx puff <target>`.
- `sfx jump|land|pop|bonk|whoosh|shock|ding|confetti [volume]`.
- Volume opsional biasanya 0.4–1.2.

### Kamera

Pilih satu mode: `wide`, `med <target>`, `close <target>`, `low <target>`, `two <karakterA> <karakterB>`, `over <A> <B>`, `follow <target>`, `top`.

Modifier: `+cut` (hard cut), `+orbit`, `+push`, `+pull`, `+up`, `+down`, `+tilt`, `+fast`. Contoh: `med bobi +push`, `two bobi mimi`, `cam close bobi +cut @BRUK`.

## Render dan keluaran

```bash
python3 scripts/validate_story.py story.json
python3 scripts/make.py story.json [--draft] [--landscape] [--provider auto|edge|eleven|espeak|silent]
```

Default menghasilkan vertikal 1080×1920 @30 fps, H.264/AAC, subtitle tertanam, dan MP4 tanpa teks. Renderer satu-satunya adalah WebGL (`--renderer webgl`, juga default). `--draft` memakai 540×960 @24 fps dan sampel draf. `--landscape` menghasilkan 1920×1080. `--crf 18` adalah kualitas bawaan; angka lebih kecil memberi kualitas lebih tinggi dan file lebih besar.

Render tidak berjalan di aplikasi Claude Android. Gunakan Android untuk membuat `story.json`, lalu render di komputer yang memasang Python, Node, Chromium, dan FFmpeg (`bash setup.sh`).

Berkas berada di `out/<slug-judul>/`: MP4, versi tanpa teks, `captions.srt`, `naskah.txt`, `voice.wav`, `mix.wav`, `timeline.json`, `kontak.jpg`, dan cache TTS. Jangan memasukkan hasil render/cache ke paket skill atau Git kecuali diminta.

### Gerak alami tambahan (cowok dan cewek, Free dan VIP)

- **Lompat:** menekuk lutut dan mengayun lengan ke belakang sebelum lepas landas, lengan terlempar ke atas dan kaki ditekuk saat naik, kaki dijulurkan turun saat turun, lalu lutut menekuk meredam saat mendarat dan pulih pelan.
- **Berbalik:** kepala mendahului badan saat berputar ke arah baru, dada menyusul sedikit kemudian.
- **Skala "squash":** pada model cowok/cewek dibuat kecil (22%) supaya badan tidak terlihat seperti karet.
- **Penghalusan langkah:** tinggi badan mengikuti kaki terendah dengan penyaring (tidak ada patahan saat dua kaki bersilang), pinggul berputar berlawanan dengan dada, kepala menahan putaran itu supaya pandangan tetap stabil, dan lengan menyusul kaki sedikit terlambat (follow-through). Pegas kepala dan lengan dibuat sedikit lebih hidup (redaman 0,72–0,85) sehingga berhenti dengan melambung kecil, bukan mati mendadak.

## Fitur VIP (hanya paket Animasi Rebox VIP)

Paket VIP = paket Free + tambahan di bawah. Edisi ditentukan oleh `edition.json` (`"free"` atau `"vip"`). Di edisi Free, field ini ditolak oleh validator dengan pesan "fitur VIP".
Berlaku untuk `model` `cowok` dan `cewek` di `cast`:

| Field | Nilai | Efek |
|---|---|---|
| `kacamata` | `true` atau warna bingkai (`hitam`, `merah`, `#RRGGBB`) | Kacamata asli dari model Female.proj (180 segitiga), mengikuti kepala. |
| `luka` | `true`, `ringan`, `sedang`, `parah` | Luka dan noda darah di wajah/dada; makin parah makin banyak. |
| `hidung` | `bulat` (bawaan), `kecil`, `mancung`, `lebar`, `pesek` | Bentuk hidung. |

Contoh: `examples/vip-demo.json`. Aset ada di `assets/vip/aksesori.json` (dibuat oleh `scripts/build_vip.py`).

### Senjata dan robot VIP (props)

Di edisi VIP, `props.<nama>.k` menerima model asli (warna dari palet tekstur, ukuran sesuai dunia nyata, laras menghadap +z, titik pegang di titik asal):

- Pistol: `pistol_berat`, `revolver`, `revolver_kecil`, `pistol_suar`
- Senapan: `shotgun`, `smg`, `smg_ringan`, `senapan_1`..`senapan_5`, `senapan_mesin`, `sniper`, `sniper_militer`, `sniper_ringan`, `sniper_berat`
- Berat: `rpg`, `peluncur_granat`, `granat`
- Jarak dekat: `golok`, `bat`, `linggis`, `kapak`, `beliung`, `wajan`, `perisai`
- `robot` (Robot Observer, tinggi ±1,9 m; bisa diatur dengan `s`)

Dengan `hold`, senjata api dipegang dengan lengan terulur ke depan dan laras mengikuti arah badan; senjata jarak dekat dipegang seperti barang biasa. Contoh: `examples/senjata-demo.json`. Di edisi Free `k` ini ditolak (fitur VIP). Aset dibuat oleh `scripts/build_senjata.py`.

### Aksi VIP: bidik, tembak, ayun

| Aksi | Contoh | Efek |
|---|---|---|
| `aim` / `aim off` | `rafi aim` | Mengangkat senjata api yang sedang dipegang (`hold`) ke posisi bidik: lengan terulur, tangan penyangga menyilang, badan sedikit memutar. `aim off` menurunkannya. |
| `shoot [jumlah] [jeda]` | `rafi shoot 3 .4` | Menembak: hentakan lengan dan badan, kilatan di moncong, suara letusan (`tembak`). Otomatis membidik. |
| `swing` | `rafi swing` | Mengayunkan senjata jarak dekat (bat, golok, kapak, dll): angkat ke atas kepala lalu menghantam turun, dengan puntiran badan. |

Hanya edisi VIP; di Free ditolak. Contoh: `examples/tembak-demo.json`. Aksi ini bisa dijalankan sambil `go`/`run`.

### Tampilan film dan cahaya VIP

| Field story | Nilai | Efek |
|---|---|---|
| `look.grade` | `netral`, `hangat`, `dingin`, `sinema`, `gelap`, `pudar` | Grade warna (ffmpeg) di jalur WebGL |
| `look.grain`, `look.vignette`, `look.glow` | 0 sampai 1 | Butiran film, gelap tepi, kilau lembut area terang |
| `look.handheld` | 0 sampai 1 | Getar kamera halus sepanjang video (0,2–0,4 disarankan) |
| `cahaya` | `siang`, `hangat`, `senja`, `dingin`, `horor`, `studio` | Mengubah matahari, langit, dan kabut env yang dipilih |

Setiap `shoot` mengguncang kamera secara otomatis. Di edisi VIP semua SFX digeser 0,06 s lebih awal, dan mix suara dinormalkan dua tahap (−14 LUFS, puncak ≤ −1,5 dBTP). Contoh: `examples/look-demo.json`.

### Pemeriksa video VIP

`python3 scripts/verify_video.py hasil.mp4 --sheet lembar.png` memeriksa stream, layar hitam, gambar beku, kenyaringan, puncak sebenarnya, dan membuat lembar kontak. Panduan kerja ada di `references/vip/` (sinematografi dan cahaya, gerak dan timing, suara dan mixing, daftar periksa) dengan sumber di `references/vip/CREDITS.md`.

### Gerak halus 30 fps VIP

- VIP selalu 30 fps, termasuk `--draft` (Free tetap 24 fps untuk draf). Simulasi gerak dihitung 6 langkah per frame (Free: 2), jadi pegas badan, kepala, lengan, dan kamera lebih mulus.
- `blur`: jumlah sampel motion blur per frame, 1 sampai 4, atau `false`. Bawaan 2 untuk render final dan 1 untuk `--draft`. Sampel lebih banyak = gerak lebih lembut tetapi render lebih lama (kira-kira sebanyak sampel kali lipat).
- Wajah alami (otomatis): mata bergerak kecil (sakade) dan lebih tenang saat bicara, kelopak turun sedikit saat melirik ke bawah, alis naik mengikuti tekanan suara, kepala mengangguk halus saat bicara.

### Adaptasi VIP: benda_baru dan gerak_baru

Untuk benda atau gerakan yang belum ada, rakit langsung di story tanpa mengubah engine (panduan alur riset dan uji: `references/vip/adaptasi-dan-riset.md`, contoh: `examples/adaptasi-demo.json`).

- `benda_baru`: `{"payung": {"bagian": [{"bentuk": "cyl", "pos": [0, .55, 0], "ukuran": [.018, .55, .018], "warna": "#3a2a1c", "bahan": "matte", "rot": [0, 0, 0]}]}}`. Bentuk: `box cyl sph ico cone gable dia`; bahan: `matte shiny clay soft glow`; `ukuran` = setengah panjang per sumbu; `rot` = `[rx, ry, rz]` radian (opsional). Maksimal 250 bagian. Setelah itu dipakai seperti properti biasa: `"props": {"p1": {"k": "payung", "at": [1, 0]}}`.
- `gerak_baru`: `{"hormat": {"dur": 2.2, "kunci": {"lean": [[0, 0], [.3, -.32], [.65, -.32], [1, 0]]}}}`. Waktu 0-1 (naik), nilai bebas sampai 6; antar kunci dihaluskan. Bidang: `arm arml arms armls lean pitch yaw roll y x sq eye eyeOpen mouth bY bT`. Dipakai seperti aksi karakter: `"budi hormat"`.
- Riset web: panduan `references/vip/riset-web.md`; `python3 scripts/riset_gerak.py catatan.json --ke story.json` mengubah catatan riset (sudut derajat, waktu detik, minimal dua sumber https) menjadi `gerak_baru`.
- Alat uji: `python3 scripts/uji.py benda story.json nama` atau `... gerak story.json nama` menghasilkan `lembar.jpg` (benda: empat sisi, close-up, belakang, dengan karakter sebagai pembanding ukuran; gerak: lima titik waktu dari depan dan samping).
- `make.py --timeline-only` hanya menulis timeline.json; `render.mjs timeline.json --stills 10,40 --still-dir dir` menyimpan frame tertentu.

### Suasana dan pencahayaan sinematik VIP

- Env VIP baru: `kampung_senja`, `kampung_siang`, `kota_senja` (tanah pasir/beton, cahaya hangat) dan `ruangan` (dalam rumah; pakai benda `ruang_tamu` untuk lantai kayu, dinding, jendela, bingkai).
- Pencahayaan sinematik otomatis di VIP (matikan dengan `"sinematik": false`): tepi benda sedikit menonjol, dasar benda lebih gelap (menempel ke tanah), noda warna halus, bayangan sejuk dan sorotan hangat, serta cahaya pinggir.
- Bahan bertekstur untuk `benda_baru`: seng, tikar, kotak, kayu, beton, goni.

### Dunia realistis ala game (VIP)

Env `desa_realistis` (langit berawan, rumput tinggi, tanah kering) dengan benda: `jalan_aspal` (garis putih, trotoar), `rumah_kpr`, `tembok_garasi` (pintu rolling biru), `papan_tanah`, `ekskavator`, `tripod_ukur`, `kamar_tidur` (kasur belang, jendela berkain kuning), `pohon_pisang`, `rumput_tinggi`, `mobil_sedan`. Bahan `benda_baru` tambahan: `cat` (seng bercat bersih) dan `aspal`. Contoh: `examples/desa-realistis-demo.json`. Malam hujan: env `malam_hujan`.

### Ketajaman HD VIP (supersampling)

Story VIP boleh memakai `"ss": 1.5` (1 sampai 2): engine merender lebih besar lalu diperkecil halus (lanczos) dengan penajaman ringan, sehingga tepi bersih dan rumput tidak berkedip. Harganya waktu render sekitar 3 sampai 5 kali lebih lama dan berkas lebih besar, jadi bawaannya mati (1). Render akhir VIP memakai CRF 17; draf tidak terpengaruh.

### Pustaka VIP: 116 benda dan 52 gerakan siap pakai

Sebut namanya saja di story; tidak perlu `benda_baru`/`gerak_baru`. Daftar lengkap dengan ukuran: `references/vip/pustaka.md` (dibuat otomatis oleh `scripts/build_pustaka.py` dari `assets/vip/pustaka.json`). Contoh: `examples/pustaka-demo.json`.

- Benda: perabot (sofa, ranjang, lemari, meja_makan...), dapur (panci, kompor, kulkas...), alat (palu, sekop, tangga, obor...), kendaraan (sepeda, mobil_kecil, perahu...), kota (lampu_jalan, bangku_halte, hidran...), musik (gitar, drum...), fantasi (peti_harta, kristal, tongkat_sihir...).
- Gerakan: hormat_dalam, salam_tangan, tepuk_tangan, berpikir, kaget_mundur, marah_besar, tertawa_lepas, tinju_atas, minum, makan, menyapu, memukul_palu, angkat_beban, berdoa, mengintip, menggigil, lompat_girang, senam_pagi, dan lainnya.
- Entri `benda_baru`/`gerak_baru` di story dengan nama sama menimpa pustaka (untuk menyempurnakan). Uji satu entri: `python3 scripts/uji.py benda story.json sofa`.

### Kit Atmosfer VIP (horor, malam, cuaca, POV)

Semua di bawah ini hanya untuk Animasi Rebox VIP (Free menolaknya dengan pesan jelas). Contoh lengkap: `examples/horor-demo.json`.

- `env`: `malam_hujan` (biru gelap, bulan, pohon mati, tanpa bunga/awan) dan `malam_kabut`.
- `cuaca`: `{"jenis": "hujan|salju|kabut", "kuat": 0-1}`. Hujan = garis hujan + cipratan di tanah, salju = butiran jatuh, kabut = memperpekat kabut. Env malam sudah punya cuaca bawaan. `bulan`: arah bulan `[x,y,z]` (bawaan `[-.35,.42,-.83]`, di depan kamera standar).
- `suasana`: alas suara tanpa nada `{"hujan":0-1,"angin":0-1,"jantung":0-1}`.
- Properti desa: `gerbang_desa`, `rumah_tua`, `sumur`, `ayunan` (berayun sendiri), `pohon_mati`, `nisan`, `pagar_rusak`, `lampu_minyak`, `batu_besar`.
- Kamera `pov <nama>`: sudut pandang orang pertama dari kepala karakter, ikut jalan (goyang kepala, miring), tubuh karakter disembunyikan. Pakai `+cut` saat berpindah kamera agar tidak meluncur menembus benda.
- Efek tanpa target: `fx kejut` (zoom hentak, getar, pecah warna, kilatan terang, SFX) dan `fx kilat` (dua kilatan + guntur menyusul 0,35 s). SFX baru: `kejut`, `guntur`, `derit`.
- `caption_style: "sinema"`: subtitle serif satu baris, tanpa sorotan kata, muncul dan hilang halus.
- Batas jujur: engine tanpa alpha blending, jadi hujan berupa garis tegas dan tidak ada bayangan kabut volumetrik.
