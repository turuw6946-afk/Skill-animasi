#!/usr/bin/env python3
"""Convert a Prisma3D project (.proj) of the low-poly female character into assets/cewek.json.

Usage:
  python3 scripts/build_prisma.py --proj Female.proj [--out assets/cewek.json]

The .proj is a MessagePack scene: objects with a transform hierarchy, bones, and
rigid box meshes parented to the bones. This script:
  * decodes the scene (pure Python, no extra libraries),
  * keeps only the body: skin, hair, shirt, sleeves, trousers, shoes. Loose gore
    pieces, expression sprites, glasses and other props that sit next to the body
    in the project are left out,
  * bakes every mesh into world space in the T-pose and mirrors it to the engine's
    right-handed axes (Y up, face towards +Z),
  * groups the triangles into body parts with their joint pivots, so the renderer
    can bend elbows and knees as well as shoulders and hips,
  * tags every triangle with an outfit region (skin, hair, shirt, sleeve, pants,
    pants_lower, shoes, trim) so colours can be changed without textures,
  * scales the model to a fixed height and writes flat-shaded vertex data.

Needs numpy. Not needed at render time: the renderers only read the JSON.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any

import numpy as np

HEIGHT = 2.0
DEFAULT_OUTPUT = Path(__file__).resolve().parent.parent / "assets" / "cewek.json"
REGIONS = ["skin", "hair", "shirt", "sleeve", "pants", "pants_lower", "shoes", "trim"]
PARTS = ["torso", "head", "arm_l", "arm_l_low", "arm_r", "arm_r_low", "leg_l", "leg_l_low", "leg_r", "leg_r_low"]

# Source material colours (RGB 0-255) -> region.
COLOR_ROLES = {
    (255, 206, 163): "skin",
    (200, 161, 127): "skin",
    (99, 66, 36): "hair",
    (89, 89, 89): "shirt",
    (71, 82, 123): "pants",
    (19, 19, 19): "trim",
}
BODY_NAME = re.compile(r"^(RPG_Character_Mesh( \d+)?|FemaleHair|_3DClothing\w*|Wobble)$")


# ---------------------------------------------------------------- MessagePack
def _decode(buf: bytes, pos: int = 0):
    code = buf[pos]
    pos += 1
    if code <= 0x7F:
        return code, pos
    if code >= 0xE0:
        return code - 256, pos
    if 0x80 <= code <= 0x8F:
        return _map(buf, pos, code & 15)
    if 0x90 <= code <= 0x9F:
        return _array(buf, pos, code & 15)
    if 0xA0 <= code <= 0xBF:
        n = code & 31
        return buf[pos:pos + n].decode("utf-8", "replace"), pos + n
    simple = {0xC0: None, 0xC2: False, 0xC3: True}
    if code in simple:
        return simple[code], pos
    if code in (0xC4, 0xC5, 0xC6):
        width = {0xC4: 1, 0xC5: 2, 0xC6: 4}[code]
        n = int.from_bytes(buf[pos:pos + width], "big")
        pos += width
        return bytes(buf[pos:pos + n]), pos + n
    if code in (0xC7, 0xC8, 0xC9):
        width = {0xC7: 1, 0xC8: 2, 0xC9: 4}[code]
        n = int.from_bytes(buf[pos:pos + width], "big")
        return None, pos + width + 1 + n
    if code == 0xCA:
        return struct.unpack_from(">f", buf, pos)[0], pos + 4
    if code == 0xCB:
        return struct.unpack_from(">d", buf, pos)[0], pos + 8
    ints = {0xCC: (">B", 1), 0xCD: (">H", 2), 0xCE: (">I", 4), 0xCF: (">Q", 8),
            0xD0: (">b", 1), 0xD1: (">h", 2), 0xD2: (">i", 4), 0xD3: (">q", 8)}
    if code in ints:
        fmt, n = ints[code]
        return struct.unpack_from(fmt, buf, pos)[0], pos + n
    if code in (0xD4, 0xD5, 0xD6, 0xD7, 0xD8):
        n = {0xD4: 1, 0xD5: 2, 0xD6: 4, 0xD7: 8, 0xD8: 16}[code]
        return None, pos + 1 + n
    if code in (0xD9, 0xDA, 0xDB):
        width = {0xD9: 1, 0xDA: 2, 0xDB: 4}[code]
        n = int.from_bytes(buf[pos:pos + width], "big")
        pos += width
        return buf[pos:pos + n].decode("utf-8", "replace"), pos + n
    if code in (0xDC, 0xDD):
        width = 2 if code == 0xDC else 4
        return _array(buf, pos + width, int.from_bytes(buf[pos:pos + width], "big"))
    if code in (0xDE, 0xDF):
        width = 2 if code == 0xDE else 4
        return _map(buf, pos + width, int.from_bytes(buf[pos:pos + width], "big"))
    raise ValueError(f"MessagePack tidak dikenal: byte {code:#x} di posisi {pos - 1}")


def _array(buf: bytes, pos: int, n: int):
    out = []
    for _ in range(n):
        value, pos = _decode(buf, pos)
        out.append(value)
    return out, pos


def _map(buf: bytes, pos: int, n: int):
    out = {}
    for _ in range(n):
        key, pos = _decode(buf, pos)
        value, pos = _decode(buf, pos)
        out[key if isinstance(key, (str, int)) else repr(key)] = value
    return out, pos


# ---------------------------------------------------------------- scene
def _json(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


def _component(obj: list, name: str) -> dict[str, Any] | None:
    for comp in obj[2]:
        if comp[0] == name:
            return {item[0]: item[1] for item in comp[1]}
    return None


def _rotation(euler_deg: dict[str, float]) -> np.ndarray:
    """Unity-style Euler angles: Z first, then X, then Y."""
    x, y, z = (np.radians(euler_deg[axis]) for axis in "xyz")
    rx = np.array([[1, 0, 0], [0, np.cos(x), -np.sin(x)], [0, np.sin(x), np.cos(x)]])
    ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    rz = np.array([[np.cos(z), -np.sin(z), 0], [np.sin(z), np.cos(z), 0], [0, 0, 1]])
    return ry @ rx @ rz


def load_scene(path: Path):
    data = path.read_bytes()
    try:
        scene, end = _decode(data, 4)
    except (ValueError, IndexError, struct.error) as exc:
        raise SystemExit(f"GAGAL: {path.name} bukan proyek Prisma3D yang dikenal ({exc}).")
    if not isinstance(scene, list) or len(scene) < 4:
        raise SystemExit("GAGAL: struktur proyek Prisma3D tidak sesuai.")
    _header, objects, materials, meshes = scene[:4]
    by_id = {obj[0]: obj for obj in objects}
    world: dict[int, np.ndarray] = {}

    def world_matrix(i: int) -> np.ndarray:
        if i in world:
            return world[i]
        obj = by_id[i]
        tr = _component(obj, "PTransform") or {}
        pos = _json(tr.get("localPosition", '{"x":0,"y":0,"z":0}'))
        eul = _json(tr.get("localEulerAnglesHint", '{"x":0,"y":0,"z":0}'))
        scl = _json(tr.get("localScale", '{"x":1,"y":1,"z":1}'))
        local = np.eye(4)
        local[:3, :3] = _rotation(eul) @ np.diag([scl["x"], scl["y"], scl["z"]])
        local[:3, 3] = [pos["x"], pos["y"], pos["z"]]
        world[i] = local if obj[3] not in by_id else world_matrix(obj[3]) @ local
        return world[i]

    for i in by_id:
        world_matrix(i)
    return by_id, world, materials, meshes


def _material_color(materials: list, mat_id: int) -> tuple[int, int, int] | None:
    for mat in materials:
        if mat[0] == mat_id:
            props = {item[0]: item[1] for item in mat[2]}
            if props.get("texture"):
                return None
            c = _json(props["color"])
            return tuple(int(round(c[k] * 255)) for k in "rgb")  # type: ignore[return-value]
    return None


def _bone_of(by_id: dict, i: int) -> str:
    while i in by_id:
        obj = by_id[i]
        if _component(obj, "PBone") is not None:
            return obj[1]
        i = obj[3]
    return ""


def _part_for_bone(bone: str, side_x: float) -> str:
    name = bone.replace("B_", "")
    if name.startswith(("Head", "Neck")):
        return "head"
    side = "l" if side_x > 0 else "r"  # after mirroring: +x is the character's "l" part
    if name.startswith(("L_", "R_")):
        name = name[2:]
    if name.startswith("UpperArm"):
        return f"arm_{side}"
    if name.startswith(("Forearm", "Hand", "Finger")):
        return f"arm_{side}_low"
    if name.startswith("Thigh"):
        return f"leg_{side}"
    if name.startswith(("Calf", "Foot", "Toe")):
        return f"leg_{side}_low"
    return "torso"


def _region(obj_name: str, bone: str, color: tuple[int, int, int] | None) -> str | None:
    if obj_name.startswith("_3DClothing"):
        return "sleeve" if "Long" in obj_name else "shirt"
    if color is None:
        return None
    nearest = min(COLOR_ROLES, key=lambda ref: sum((a - b) ** 2 for a, b in zip(ref, color)))
    if sum((a - b) ** 2 for a, b in zip(nearest, color)) > 12:
        raise SystemExit(f"GAGAL: warna material {color} pada '{obj_name}' belum dikenal; tambahkan ke COLOR_ROLES.")
    role = COLOR_ROLES[nearest]
    if role == "trim" and ("Foot" in bone or "Toe" in bone):
        return "shoes"
    if role == "pants" and "Calf" in bone:
        return "pants_lower"
    return role


def convert(proj: Path) -> dict[str, Any]:
    by_id, world, materials, meshes = load_scene(proj)
    pieces: list[tuple[str, str, np.ndarray, str]] = []  # (bone, region, tri_vertices(n,3,3), name)
    for obj in by_id.values():
        renderer = _component(obj, "PMeshRenderer")
        if not renderer or not BODY_NAME.match(obj[1]):
            continue
        mesh = meshes[_json(renderer["pMesh"])["id"]]
        verts = np.array(mesh[6], float).reshape(-1, 3)
        indices = [int(i) for i in mesh[4]]
        sizes = [int(s) for s in mesh[2]]
        if sum(sizes) != len(indices):
            continue
        tris, k = [], 0
        for n in sizes:
            face = indices[k:k + n]
            k += n
            tris.extend((face[0], face[j], face[j + 1]) for j in range(1, n - 1))
        if not tris or max(max(t) for t in tris) >= len(verts):
            continue
        mat_ids = _json(renderer["materials"])["ids"]
        color = _material_color(materials, mat_ids[0]) if mat_ids else None
        bone = _bone_of(by_id, obj[3])
        region = _region(obj[1], bone, color)
        if region is None:
            continue
        w = world[obj[0]]
        pts = (w[:3, :3] @ verts.T).T + w[:3, 3]
        pts[:, 0] *= -1  # Unity is left-handed; mirror to the engine's right-handed axes
        pieces.append((bone, region, pts[np.array(tris)], obj[1]))

    if not pieces:
        raise SystemExit("GAGAL: tidak ada mesh badan yang cocok di proyek ini.")

    bone_pos: dict[str, np.ndarray] = {}
    for obj in by_id.values():
        if _component(obj, "PBone") is not None:
            p = world[obj[0]][:3, 3].copy()
            p[0] *= -1
            bone_pos[obj[1]] = p

    allv = np.concatenate([p[2].reshape(-1, 3) for p in pieces])
    floor = allv[:, 1].min()
    scale = HEIGHT / (allv[:, 1].max() - floor)

    def norm(v: np.ndarray) -> np.ndarray:
        out = (v - np.array([0.0, floor, 0.0])) * scale
        return out

    def anchor(bone: str) -> np.ndarray:
        return norm(bone_pos[bone])

    pivots = {
        "torso": np.zeros(3),
        "head": anchor("B_Head"),
        "arm_l": anchor("B_L_UpperArm"), "arm_l_low": anchor("B_L_Forearm"),
        "arm_r": anchor("B_R_UpperArm"), "arm_r_low": anchor("B_R_Forearm"),
        "leg_l": anchor("B_L_Thigh"), "leg_l_low": anchor("B_L_Calf"),
        "leg_r": anchor("B_R_Thigh"), "leg_r_low": anchor("B_R_Calf"),
    }
    # The Unity "L" bones sit at -x, which mirrored becomes +x. Pivot sides must agree with part names.
    for left, right in (("arm_l", "arm_r"), ("arm_l_low", "arm_r_low"), ("leg_l", "leg_r"), ("leg_l_low", "leg_r_low")):
        if pivots[left][0] < pivots[right][0]:
            raise SystemExit(f"GAGAL: sisi {left}/{right} terbalik setelah dicerminkan.")

    parts: dict[str, dict[str, Any]] = {p: {"pivot": [round(float(x), 5) for x in pivots[p]], "meshes": {}} for p in PARTS}
    counts: dict[str, int] = {}
    for bone, region, tris, name in pieces:
        centre_x = norm(tris.reshape(-1, 3)).mean(0)[0]
        part = _part_for_bone(bone, centre_x if abs(centre_x) > 1e-4 else 1.0)
        if name.startswith("_3DClothing"):  # sleeves hang off the arm bones
            part = _part_for_bone(bone, centre_x)
        tv = norm(tris)
        centroid = tv.reshape(-1, 3).mean(0)
        normals = np.cross(tv[:, 1] - tv[:, 0], tv[:, 2] - tv[:, 0])
        length = np.linalg.norm(normals, axis=1)
        keep = length > 1e-12
        tv, normals, length = tv[keep], normals[keep], length[keep]
        normals = normals / length[:, None]
        outward = np.einsum("ij,ij->i", normals, tv.mean(1) - centroid)
        if (outward < 0).sum() > (outward >= 0).sum():  # winding was inverted: flip the whole piece
            tv = tv[:, [0, 2, 1]]
            normals = -normals
        pv = tv - pivots[part]
        slot = parts[part]["meshes"].setdefault(region, {"p": [], "n": []})
        slot["p"].extend(round(float(x), 5) for x in pv.reshape(-1))
        slot["n"].extend(round(float(x), 4) for x in np.repeat(normals, 3, axis=0).reshape(-1))
        counts[part] = counts.get(part, 0) + len(tv)
    for part in PARTS:
        if part not in counts:
            raise SystemExit(f"GAGAL: bagian {part} kosong; periksa pengelompokan tulang.")

    head = [p for p in pieces if p[3] == "RPG_Character_Mesh 56"]
    if not head:
        raise SystemExit("GAGAL: kotak kepala (RPG_Character_Mesh 56) tidak ditemukan.")
    hv = norm(head[0][2].reshape(-1, 3)) - pivots["head"]
    hair = [norm(p[2].reshape(-1, 3)) - pivots["head"] for p in pieces if p[1] == "hair"]
    hair_top = max(float(h[:, 1].max()) for h in hair) if hair else float(hv[:, 1].max())
    shoulder, hip, knee, elbow = anchor("B_L_UpperArm"), anchor("B_L_Thigh"), anchor("B_L_Calf"), anchor("B_L_Forearm")
    reach = float(max(norm(t.reshape(-1, 3))[:, 0].max() for b, r, t, n in pieces if "arm" in _part_for_bone(b, 1.0)) - shoulder[0])
    return {
        "name": "cewek", "version": 1, "height": HEIGHT,
        "regions": REGIONS, "parts": parts,
        "face": {
            "plane_z": round(float(hv[:, 2].max()), 5),
            "width": round(float(hv[:, 0].max() - hv[:, 0].min()), 5),
            "skin_bottom": round(float(hv[:, 1].min()), 5),
            "skin_top": round(float(hv[:, 1].max()), 5),
            "head_top": round(hair_top, 5),
        },
        "joints": {
            "shoulder_y": round(float(shoulder[1]), 5), "shoulder_x": round(float(shoulder[0]), 5),
            "elbow_len": round(float(abs(elbow[0] - shoulder[0])), 5),
            "hip_y": round(float(hip[1]), 5), "knee_y": round(float(knee[1]), 5),
            "hand_reach": round(reach, 5),
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--proj", required=True, type=Path, help="berkas .proj Prisma3D")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    options = ap.parse_args(argv)
    asset = convert(options.proj)
    options.out.parent.mkdir(parents=True, exist_ok=True)
    options.out.write_text(json.dumps(asset, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    tri = {p: sum(len(m["p"]) // 9 for m in asset["parts"][p]["meshes"].values()) for p in PARTS}
    print(f"Dibuat {options.out} ({options.out.stat().st_size:,} byte). Segitiga per bagian: {tri}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
