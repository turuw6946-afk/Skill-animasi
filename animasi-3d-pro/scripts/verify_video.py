#!/usr/bin/env python3
"""Gerbang pemeriksa video (VIP): jangan menyerahkan video yang belum dilihat.

Pakai:  python3 scripts/verify_video.py hasil.mp4 [--sheet lembar.png]

Memeriksa dengan ffmpeg/ffprobe (angka, bukan klaim):
  * ada video dan audio, durasi wajar
  * tidak ada layar hitam panjang (blackdetect) dan tidak ada bagian beku panjang (freezedetect)
  * kenyaringan terukur (ebur128): sasaran -14 LUFS +-2 (peringatan), puncak sebenarnya <= -1 dBTP (gagal bila lewat)
  * membuat lembar kontak 6 frame (--sheet) untuk dilihat langsung
Kode keluar 0 = lolos, 1 = ada temuan.
"""
from __future__ import annotations
import argparse, json, re, subprocess, sys
from pathlib import Path


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--sheet")
    ap.add_argument("--max-black", type=float, default=1.0, help="detik hitam beruntun yang masih diizinkan")
    ap.add_argument("--max-freeze", type=float, default=3.0, help="detik beku beruntun yang masih diizinkan")
    a = ap.parse_args()
    path = Path(a.video)
    if not path.exists():
        print("GAGAL: berkas tidak ada:", path); return 1
    findings: list[str] = []
    warnings: list[str] = []
    probe = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    info = json.loads(probe.stdout or "{}")
    kinds = {s.get("codec_type") for s in info.get("streams", [])}
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    print(f"Durasi {dur:.2f} s; stream: {', '.join(sorted(k for k in kinds if k))}")
    if "video" not in kinds: findings.append("tidak ada stream video")
    if "audio" not in kinds: findings.append("tidak ada stream audio (video bisu)")
    if dur < 1: findings.append("durasi kurang dari 1 detik")

    bd = run(["ffmpeg", "-hide_banner", "-i", str(path), "-vf", "blackdetect=d=0.2:pix_th=0.10", "-an", "-f", "null", "-"]).stderr
    for m in re.finditer(r"black_duration:([\d.]+)", bd):
        if float(m.group(1)) > a.max_black: findings.append(f"layar hitam {float(m.group(1)):.1f} s")
    fz = run(["ffmpeg", "-hide_banner", "-i", str(path), "-vf", "freezedetect=n=-60dB:d=1", "-an", "-f", "null", "-"]).stderr
    for m in re.finditer(r"freeze_duration: ([\d.]+)", fz):
        if float(m.group(1)) > a.max_freeze: findings.append(f"gambar beku {float(m.group(1)):.1f} s")

    if "audio" in kinds:
        eb = run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-vn", "-f", "null", "-"]).stderr
        i = re.findall(r"I:\s+(-?[\d.]+) LUFS", eb); p = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", eb)
        if i:
            lufs = float(i[-1]); print(f"Kenyaringan {lufs:.1f} LUFS")
            if not -16 <= lufs <= -12:
                warnings.append(f"kenyaringan {lufs:.1f} LUFS di luar -14 +-2 (wajar bila klip hanya efek suara pendek tanpa narasi; dengan narasi harus masuk)")
        if p:
            peak = float(p[-1]); print(f"Puncak sebenarnya {peak:.1f} dBTP")
            if peak > -1: findings.append(f"puncak {peak:.1f} dBTP melebihi -1")

    if a.sheet and dur > 0:
        fps = 6 / dur
        r = run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(path), "-vf", f"fps={fps:.4f},scale=360:-1,tile=6x1:padding=2:margin=2", "-frames:v", "1", a.sheet])
        print("Lembar kontak:", a.sheet if r.returncode == 0 else "gagal dibuat")
    if warnings:
        print("PERINGATAN:"); [print(" -", w) for w in warnings]
    if findings:
        print("TEMUAN:"); [print(" -", f) for f in findings]; return 1
    print("LOLOS semua gerbang. Tetap lihat lembar kontaknya sebelum menyerahkan."); return 0


if __name__ == "__main__":
    sys.exit(main())
