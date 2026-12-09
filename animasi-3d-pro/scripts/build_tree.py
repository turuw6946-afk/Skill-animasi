#!/usr/bin/env python3
"""Convert the low-poly tree OBJ into assets/pohon.json (bark + leaves, flat shaded).

Usage:
  python3 scripts/build_tree.py --obj assets/source/Lowpoly_tree_sample.obj [--out assets/pohon.json]

Materials named like "Bark" become the bark region and everything else the leaves region,
so the renderer can tint the foliage per environment. The tree is centred on its
trunk, stands on y=0 and is scaled to height 1.0. Needs numpy; not needed at render time.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

DEFAULT_OUTPUT = Path(__file__).resolve().parent.parent / "assets" / "pohon.json"


def parse_obj(path: Path):
    verts: list[list[float]] = []
    faces: dict[str, list[list[int]]] = {}
    material = "leaves"
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "v":
            verts.append([float(x) for x in parts[1:4]])
        elif parts[0] == "usemtl":
            material = "bark" if "bark" in parts[1].lower() or "trunk" in parts[1].lower() else "leaves"
        elif parts[0] == "f":
            idx = []
            for token in parts[1:]:
                i = int(token.split("/")[0])
                idx.append(i - 1 if i > 0 else len(verts) + i)
            faces.setdefault(material, []).append(idx)
    return np.array(verts, float), faces


def convert(obj: Path) -> dict:
    verts, faces = parse_obj(obj)
    if not len(verts) or not faces:
        raise SystemExit("GAGAL: OBJ kosong atau tidak punya wajah.")
    used = np.unique([i for fs in faces.values() for f in fs for i in f])
    low, high = verts[used].min(0), verts[used].max(0)
    bark_idx = np.unique([i for f in faces.get("bark", []) for i in f]) if "bark" in faces else used
    base = verts[bark_idx]
    base = base[base[:, 1] < low[1] + (high[1] - low[1]) * 0.08]
    cx, cz = (base[:, 0].mean(), base[:, 2].mean()) if len(base) else ((low[0] + high[0]) / 2, (low[2] + high[2]) / 2)
    scale = 1.0 / (high[1] - low[1])
    meshes = {}
    for region, fs in faces.items():
        tris = []
        for f in fs:
            tris.extend((f[0], f[k], f[k + 1]) for k in range(1, len(f) - 1))
        tv = (verts[np.array(tris)] - np.array([cx, low[1], cz])) * scale
        normals = np.cross(tv[:, 1] - tv[:, 0], tv[:, 2] - tv[:, 0])
        length = np.linalg.norm(normals, axis=1)
        keep = length > 1e-12
        tv, normals, length = tv[keep], normals[keep], length[keep]
        normals = normals / length[:, None]
        axis = np.array([0.0, tv[:, :, 1].mean(), 0.0])  # outward = away from the trunk axis
        outward = np.einsum("ij,ij->i", normals, tv.mean(1) - axis)
        if (outward < 0).sum() > (outward >= 0).sum():
            tv, normals = tv[:, [0, 2, 1]], -normals
        meshes[region] = {
            "p": [round(float(x), 5) for x in tv.reshape(-1)],
            "n": [round(float(x), 4) for x in np.repeat(normals, 3, axis=0).reshape(-1)],
        }
    width = float(max(high[0] - low[0], high[2] - low[2]) * scale)
    return {"name": "pohon", "version": 1, "height": 1.0, "width": round(width, 4), "regions": list(meshes), "meshes": meshes}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--obj", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    options = ap.parse_args(argv)
    asset = convert(options.obj)
    options.out.parent.mkdir(parents=True, exist_ok=True)
    options.out.write_text(json.dumps(asset, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    counts = {k: len(v["p"]) // 9 for k, v in asset["meshes"].items()}
    print(f"Dibuat {options.out} ({options.out.stat().st_size:,} byte). Segitiga: {counts}, lebar {asset['width']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
