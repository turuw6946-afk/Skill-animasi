#!/usr/bin/env python3
"""Ekstrak aksesori VIP (kacamata) dari Female.proj -> assets/vip/aksesori.json.

Pakai:  python3 scripts/build_vip.py [--proj assets/source/Female.proj]
Mesh kacamata dipusatkan: x di tengah, y di tengah bingkai, z=0 di sisi depan (gagang ke arah -z),
dan diskalakan ke 1.0 satuan lebar sehingga renderer tinggal mengalikan dengan lebar wajah.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_prisma as bp

ROOT = Path(__file__).resolve().parent.parent

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--proj", default=str(ROOT / "assets/source/Female.proj"))
    ap.add_argument("--out", default=str(ROOT / "assets/vip/aksesori.json"))
    a = ap.parse_args()
    by, world, mats, meshes = bp.load_scene(Path(a.proj))
    obj = next((o for o in by.values() if o[1] == "GlasssesFrame"), None)
    if obj is None:
        raise SystemExit("GAGAL: objek GlasssesFrame tidak ada di proyek.")
    r = bp._component(obj, "PMeshRenderer")
    m = meshes[bp._json(r["pMesh"])["id"]]
    v = np.array(m[6], float).reshape(-1, 3)
    idx = [int(i) for i in m[4]]; sizes = [int(s) for s in m[2]]
    tris, k = [], 0
    for n in sizes:
        f = idx[k:k + n]; k += n
        tris.extend((f[0], f[j], f[j + 1]) for j in range(1, n - 1))
    w = world[obj[0]]
    p = (w[:3, :3] @ v.T).T + w[:3, 3]
    p[:, 0] *= -1
    lo, hi = p.min(0), p.max(0)
    ctr = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2]])
    s = 1.0 / (hi[0] - lo[0])
    q = (p - ctr) * s
    T = q[np.array(tris)]                     # (n,3,3)
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    ln = np.linalg.norm(nrm, axis=1, keepdims=True); ln[ln == 0] = 1; nrm = nrm / ln
    # make normals point away from the frame centre (winding is not reliable after the mirror)
    cen = T.mean(1); flip = (nrm * (cen - cen.mean(0))).sum(1) < 0
    nrm[flip] *= -1
    P = [round(float(x), 5) for x in T.reshape(-1)]
    N = [round(float(x), 4) for x in np.repeat(nrm, 3, axis=0).reshape(-1)]
    out = {"kacamata": {"p": P, "n": N, "depth": round(float(-(q[:, 2].min())), 4), "height": round(float(q[:, 1].max() - q[:, 1].min()), 4)}}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"Dibuat {a.out}: {len(tris)} segitiga, kedalaman {out['kacamata']['depth']}, tinggi {out['kacamata']['height']}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
