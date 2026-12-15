#!/usr/bin/env python3
"""Ubah catatan riset gerakan (sudut dalam derajat, waktu dalam detik) menjadi gerak_baru siap pakai.

  python3 scripts/riset_gerak.py catatan.json                 # cetak potongan gerak_baru
  python3 scripts/riset_gerak.py catatan.json --ke story.json # gabungkan ke story (membuat cadangan .bak)

Format catatan.json (hasil riset web; wajib minimal dua sumber https):
{
  "gerak": "hormat", "dur": 2.2,
  "sumber": ["https://contoh.org/etiket-hormat", "https://contoh.org/prinsip-animasi"],
  "fase": [
    {"detik": 0.0,  "lean_deg": 0},
    {"detik": 0.66, "lean_deg": 25, "arms_deg": 10},
    {"detik": 1.43, "lean_deg": 25, "arms_deg": 10},
    {"detik": 2.2,  "lean_deg": 0}
  ]
}
Bidang berakhiran _deg: lean (positif = membungkuk ke depan), arm/arml (angkat lengan ke depan-atas),
arms/armls (lengan membuka ke samping), pitch/yaw/roll. Bidang tanpa _deg: y, x (meter), sq, mouth, eyeOpen, eye, bY, bT.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cowok  # noqa: E402

DEG_FIELDS = {"lean", "arm", "arml", "arms", "armls", "pitch", "yaw", "roll"}
PLAIN_FIELDS = {"y", "x", "sq", "mouth", "eyeOpen", "eye", "bY", "bT"}
LIMITS = {"lean": 70, "arm": 170, "arml": 170, "arms": 100, "armls": 100, "pitch": 45, "yaw": 60, "roll": 45}


def konversi(catatan: dict) -> tuple[str, dict]:
    errors: list[str] = []
    nama = catatan.get("gerak")
    if not isinstance(nama, str) or not re.match(r"^[a-z][a-z0-9_]{1,29}$", nama):
        errors.append("'gerak' harus nama huruf kecil/angka/_ (2-30 karakter).")
    dur = catatan.get("dur")
    if not isinstance(dur, (int, float)) or isinstance(dur, bool) or not 0.2 <= dur <= 8:
        errors.append("'dur' harus 0,2 sampai 8 detik.")
    sumber = catatan.get("sumber")
    if not isinstance(sumber, list) or len([s for s in sumber if isinstance(s, str) and s.startswith("https://")]) < 2:
        errors.append("'sumber' harus berisi minimal dua tautan https hasil riset.")
    fase = catatan.get("fase")
    if not isinstance(fase, list) or len(fase) < 2:
        errors.append("'fase' harus berisi minimal dua titik waktu.")
    if errors:
        raise ValueError("\n".join(errors))
    tracks: dict[str, list[list[float]]] = {}
    last = -1.0
    for i, titik in enumerate(fase):
        t = titik.get("detik")
        if not isinstance(t, (int, float)) or not 0 <= t <= dur or t <= last:
            raise ValueError(f"fase[{i}].detik harus naik dan berada di 0 sampai {dur}.")
        last = t
        for key, value in titik.items():
            if key == "detik":
                continue
            base = key[:-4] if key.endswith("_deg") else key
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError(f"fase[{i}].{key} harus angka.")
            if key.endswith("_deg") and base in DEG_FIELDS:
                if abs(value) > LIMITS[base]:
                    raise ValueError(f"fase[{i}].{key}={value} di luar batas wajar (+-{LIMITS[base]} derajat).")
                rad = math.radians(value)
                v = -rad / 1.3 if base == "lean" else rad
            elif key in PLAIN_FIELDS:
                v = float(value)
            else:
                raise ValueError(f"fase[{i}]: bidang '{key}' tidak dikenal.")
            tracks.setdefault(base, []).append([round(t / dur, 4), round(v, 4) + 0.0])
    for base, keys in tracks.items():
        if keys[0][0] > 0:
            keys.insert(0, [0.0, 0.0])
        if keys[-1][0] < 1:
            keys.append([1.0, 0.0])
        if len(keys) > 16:
            raise ValueError(f"bidang {base} punya lebih dari 16 kunci; sederhanakan.")
    return nama, {"dur": float(dur), "kunci": tracks, "sumber": sumber}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("catatan")
    ap.add_argument("--ke", help="story.json tujuan; gerak_baru digabung di sini")
    args = ap.parse_args()
    if cowok.edition() != "vip":
        raise SystemExit("Alat riset gerak adalah fitur Animasi Rebox VIP.")
    try:
        nama, gerak = konversi(json.loads(Path(args.catatan).read_text(encoding="utf-8")))
    except ValueError as exc:
        raise SystemExit(f"Catatan riset belum benar:\n{exc}")
    bersih = {"dur": gerak["dur"], "kunci": gerak["kunci"]}   # sumber disimpan di catatan, bukan di story
    if args.ke:
        path = Path(args.ke)
        shutil.copyfile(path, path.with_suffix(path.suffix + ".bak"))
        story = json.loads(path.read_text(encoding="utf-8"))
        story.setdefault("gerak_baru", {})[nama] = bersih
        path.write_text(json.dumps(story, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"gerak_baru.{nama} digabung ke {path} (cadangan: {path.name}.bak). Pakai aksi: <karakter> {nama}")
    else:
        print(json.dumps({"gerak_baru": {nama: bersih}}, ensure_ascii=False, indent=1))
    print(f"Sumber riset ({len(gerak['sumber'])}): " + ", ".join(gerak["sumber"]), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
