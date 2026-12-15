#!/usr/bin/env python3
"""Alat uji Animasi Rebox VIP: render beberapa frame dari benda_baru / gerak_baru lalu susun jadi lembar foto.

  python3 scripts/uji.py benda story.json nama_benda [--out folder]
  python3 scripts/uji.py gerak story.json nama_gerak [--out folder]

Hasilnya lembar.jpg (benda: empat sisi + dekat + rendah, dengan karakter sebagai ukuran pembanding;
gerak: lima titik waktu dari depan dan dari samping). Lihat gambarnya, perbaiki story, ulangi sampai puas.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cowok  # noqa: E402
import pustaka  # noqa: E402


def _run(cmd: list[str]) -> None:
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit((done.stderr or done.stdout).strip()[-1500:] or "perintah gagal")


def _stills(story: dict, work: Path, name: str, frames_fn) -> tuple[list[Path], dict]:
    work.mkdir(parents=True, exist_ok=True)
    story_path = work / f"{name}.json"
    story_path.write_text(json.dumps(story, ensure_ascii=False), encoding="utf-8")
    _run([sys.executable, str(HERE / "make.py"), str(story_path), "--draft", "--provider", "silent", "--timeline-only", "--out", str(work / name)])
    timeline = next((work / name).rglob("timeline.json"))
    spec = json.loads(timeline.read_text(encoding="utf-8"))
    frames = frames_fn(spec)
    still_dir = work / f"{name}_frames"
    _run(["node", str(HERE / "render.mjs"), str(timeline), "--stills", ",".join(str(f) for f in frames), "--still-dir", str(still_dir)])
    return [still_dir / f"f_{f}.jpg" for f in frames], spec


def _sheet(rows: list[list[Path]], out: Path, width: int = 480) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    inputs, filters, labels = [], [], []
    for r, row in enumerate(rows):
        for c, img in enumerate(row):
            idx = len(inputs) // 2
            inputs += ["-i", str(img)]
            filters.append(f"[{idx}:v]scale={width}:-2[v{idx}]")
            labels.append(f"[v{idx}]")
    # xstack butuh tinggi tetap: hitung dari gambar pertama
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(rows[0][0])], capture_output=True, text=True).stdout.strip().split(",")
    h = round(int(probe[1]) * width / int(probe[0]) / 2) * 2
    layout = "|".join(f"{c * width}_{r * h}" for r in range(len(rows)) for c in range(len(rows[r])))
    graph = ";".join(filters) + f";{''.join(labels)}xstack=inputs={len(labels)}:layout={layout}[o]"
    _run(cmd + inputs + ["-filter_complex", graph, "-map", "[o]", "-frames:v", "1", "-q:v", "3", str(out)])


def _base(story: dict) -> dict:
    keep = ("env", "cuaca", "suasana", "bulan", "look", "benda_baru", "gerak_baru", "format", "fps")
    base = {k: story[k] for k in keep if k in story}
    base.setdefault("env", "day")
    base["title"] = "Uji VIP"
    base["voice"] = "ardi"
    return base


def uji_benda(story: dict, nama: str, work: Path) -> Path:
    if nama not in (story.get("benda_baru") or {}):
        raise SystemExit(f"benda_baru.{nama} tidak ada di story.")
    t = _base(story)
    t["cast"] = {"skala": {"model": "cowok", "at": [-1.3, 0], "yaw": 0.5}}
    t["props"] = {f"b{i}": {"k": nama, "at": [-0.2 + i * 1.0, 0.3 * (i % 2)], "ry": i * math.pi / 2} for i in range(4)}
    t["props"]["dekat"] = {"k": nama, "at": [0, 4], "ry": 0.6}
    t["shots"] = [
        {"cam": "two skala b1 +cut", "dur": 1.5, "do": ["skala face happy"]},
        {"cam": "close dekat +cut", "dur": 1.5, "do": []},
        {"cam": "close b2 +cut", "dur": 1.5, "do": []},
        {"cam": "wide +cut", "say": "Uji selesai.", "do": []},
    ]
    paths, spec = _stills(t, work, "benda", lambda sp: [int(sp["fps"] * 1.2), int(sp["fps"] * 2.7), int(sp["fps"] * 4.2)])
    out = work / "lembar.jpg"
    _sheet([paths], out, 540)
    return out


def uji_gerak(story: dict, nama: str, work: Path) -> Path:
    spec_g = (story.get("gerak_baru") or {}).get(nama)
    if not spec_g:
        raise SystemExit(f"gerak_baru.{nama} tidak ada di story.")
    dur = float(spec_g["dur"])
    model = next((c.get("model", "cowok") for c in (story.get("cast") or {}).values() if isinstance(c, dict)), "cowok")
    rows = []
    for tag, yaw in (("depan", 0.0), ("samping", math.pi / 2)):
        t = _base(story)
        t["cast"] = {"uji": {"model": model, "at": [0, 0], "yaw": yaw}}
        t["props"] = {}
        t["shots"] = [{"cam": "med uji +cut", "dur": dur + 1.6, "do": [f"uji {nama}"]}, {"cam": "med uji +cut", "say": "Uji selesai.", "do": []}]
        marks = [0.3 + dur * 0.9 * k for k in (0.0, 0.25, 0.5, 0.75, 1.0)]
        paths, _ = _stills(t, work, f"gerak_{tag}", lambda sp, m=marks: [int(x * sp["fps"]) for x in m])
        rows.append(paths)
    out = work / "lembar.jpg"
    _sheet(rows, out, 360)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("benda", "gerak"))
    ap.add_argument("story")
    ap.add_argument("nama")
    ap.add_argument("--out", default="uji_out")
    args = ap.parse_args()
    if cowok.edition() != "vip":
        raise SystemExit("Alat uji adalah fitur Animasi Rebox VIP.")
    story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    lib = pustaka.load()
    if args.nama in lib["benda"] and args.mode == "benda":
        story.setdefault("benda_baru", {}).setdefault(args.nama, lib["benda"][args.nama])
    if args.nama in lib["gerak"] and args.mode == "gerak":
        story.setdefault("gerak_baru", {}).setdefault(args.nama, lib["gerak"][args.nama])
    work = Path(args.out)
    out = (uji_benda if args.mode == "benda" else uji_gerak)(story, args.nama, work)
    print(f"Lembar uji: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
