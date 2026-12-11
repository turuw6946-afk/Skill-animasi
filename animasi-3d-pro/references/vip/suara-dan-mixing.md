# Suara dan mixing (VIP)

Dari panduan Remotion (desain suara, loudnorm dua tahap) dan Motionmaxxing (suara berfase, SFX per kejadian), dengan keadaan nyata Rebox: SFX dan musik dibuat prosedural (bebas lisensi), suara bicara dari TTS.

## Aturan
1. Suara ≈ separuh kualitas yang dirasakan; jangan menyerahkan video bisu kecuali diminta.
2. **SFX mulai ±2 frame sebelum visualnya mendarat** (terasa sinkron; terlambat terasa rusak). Paket VIP menggeser semua SFX 0,06 detik lebih awal.
3. **Diam sebelum hantaman.** Sekitar 0,1–0,3 detik hening sebelum letusan/benturan membuatnya terasa keras tanpa menaikkan volume.
4. **Satu kejadian, satu bunyi** yang cocok: letusan (`tembak`) = retakan + dentum rendah + gema pendek; benturan/mendarat = "duk" rendah; ayunan = `whoosh`; klik halus untuk `pop`. Tidak ada nada sinus murni ("tit tit") atau dengung.
5. Musik latar mati secara bawaan (`"music": true` untuk menyalakan). Bila menyala, harus lebih pelan 10–15 dB dari narasi dan menunduk (ducking) di bawah suara, bukan sebaliknya.
6. **Kenyaringan:** sasaran −14 LUFS terintegrasi, puncak sebenarnya ≤ −1 dBTP. Paket VIP menormalkan dua tahap (kompresor ringan → ukur → terapkan linear → limiter), karena satu tahap `loudnorm` meleset ±2 LU pada klip pendek. Klip yang hanya berisi beberapa letusan tanpa narasi memang sulit mencapai −14 LUFS (integrasi terukur rendah); puncak tetap dijaga di bawah −1 dBTP.

## Verifikasi
`python3 scripts/verify_video.py hasil.mp4 --sheet lembar.png` mengukur kenyaringan dan puncak, mendeteksi layar hitam dan gambar beku, dan membuat lembar kontak 6 frame. Hasilnya angka, bukan klaim.
