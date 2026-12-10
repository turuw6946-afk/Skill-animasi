#!/usr/bin/env python3
"""Convert the low-poly "GoreDoll" FBX into assets/cowok.json for the renderers.

Usage:
  python3 scripts/build_character.py --fbx "GoreDoll.fbx" --texture newDoll.png

The FBX is a skinned T-pose mesh with a 4x4 flat-colour palette texture and no
face. This script:
  * reads the binary FBX (no Blender or extra FBX library needed),
  * assigns every triangle to a body part from the skin weights
    (head, torso, arm_l, arm_r, leg_l, leg_r),
  * tags every triangle with an outfit region from its palette colour
    (skin, hair, shirt, pants, pants_lower, shoes), so the renderers can recolour
    shirt, long pants, shorts and shoes without a texture,
  * converts to the engine's axes (Y up, face towards +Z) and scales the model
    to a fixed height,
  * writes flat-shaded vertex data and the anchors used to place eyes and mouth.

Needs numpy and Pillow (Pillow only to read the palette PNG). Not needed at render
time: the renderers only read the generated JSON.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import zlib
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np

HEIGHT = 2.0  # engine units for the full model (top of the hair)
DEFAULT_OUTPUT = Path(__file__).resolve().parent.parent / "assets" / "cowok.json"

# Flat colours of the source palette -> outfit role. Fails loudly on a new colour.
PALETTE_ROLES = {
    (255, 218, 186): "skin",
    (99, 66, 36): "hair",
    (158, 158, 158): "shirt",
    (68, 68, 68): "pants",
    (81, 52, 35): "shoes",
}
REGIONS = ["skin", "hair", "shirt", "pants", "pants_lower", "shoes"]
PARTS = ["torso", "head", "arm_l", "arm_l_low", "arm_r", "arm_r_low", "leg_l", "leg_l_low", "leg_r", "leg_r_low"]


# ---------------------------------------------------------------- FBX reader
class Node:
    __slots__ = ("name", "props", "children")

    def __init__(self, name: str):
        self.name = name
        self.props: list[Any] = []
        self.children: list[Node] = []

    def find(self, name: str) -> list["Node"]:
        return [child for child in self.children if child.name == name]


def _read_props(buf: bytes, pos: int, count: int) -> tuple[list[Any], int]:
    props: list[Any] = []
    scalars = {"Y": "<h", "C": "<?", "I": "<i", "F": "<f", "D": "<d", "L": "<q"}
    arrays = {"f": "<f4", "d": "<f8", "i": "<i4", "l": "<i8", "b": "?"}
    for _ in range(count):
        kind = chr(buf[pos])
        pos += 1
        if kind in scalars:
            fmt = scalars[kind]
            props.append(struct.unpack_from(fmt, buf, pos)[0])
            pos += struct.calcsize(fmt)
        elif kind in arrays:
            length, encoding, size = struct.unpack_from("<III", buf, pos)
            pos += 12
            raw = buf[pos:pos + size]
            pos += size
            if encoding == 1:
                raw = zlib.decompress(raw)
            props.append(np.frombuffer(raw, dtype=arrays[kind], count=length))
        elif kind in "SR":
            size = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
            raw = buf[pos:pos + size]
            pos += size
            props.append(raw.decode("utf-8", "replace") if kind == "S" else raw)
        else:
            raise ValueError(f"Tipe properti FBX tidak dikenal: {kind!r}")
    return props, pos


def _read_node(buf: bytes, pos: int, wide: bool) -> tuple[Node | None, int]:
    head = "<QQQ" if wide else "<III"
    end, count, _ = struct.unpack_from(head, buf, pos)
    pos += struct.calcsize(head)
    name_length = buf[pos]
    pos += 1
    if end == 0:
        return None, pos
    node = Node(buf[pos:pos + name_length].decode("ascii", "replace"))
    pos += name_length
    node.props, pos = _read_props(buf, pos, count)
    while pos < end:
        child, pos = _read_node(buf, pos, wide)
        if child is None:
            break
        node.children.append(child)
    return node, end


def parse_fbx(path: Path) -> dict[str, Node]:
    buf = path.read_bytes()
    if not buf.startswith(b"Kaydara FBX Binary"):
        raise ValueError("Berkas ini bukan FBX biner (Kaydara FBX Binary).")
    version = struct.unpack_from("<I", buf, 23)[0]
    pos, top = 27, {}
    while pos < len(buf):
        node, pos = _read_node(buf, pos, version >= 7500)
        if node is None:
            break
        top[node.name] = node
    return top


# ------------------------------------------------------------ model loading
def _clean(value: Any) -> str:
    return str(value).split("\x00")[0]


def load_model(fbx_path: Path):
    top = parse_fbx(fbx_path)
    objects = top["Objects"]
    names: dict[int, str] = {}
    kinds: dict[int, tuple[str, str]] = {}
    for node in objects.children:
        if node.props and isinstance(node.props[0], (int, np.integer)):
            uid = int(node.props[0])
            names[uid] = _clean(node.props[1]) if len(node.props) > 1 else ""
            kinds[uid] = (node.name, _clean(node.props[2]) if len(node.props) > 2 else "")
    connections = [(_clean(c.props[0]), int(c.props[1]), int(c.props[2])) for c in top["Connections"].children if c.props]

    geometry = next(node for node in objects.children if node.name == "Geometry")
    vertices = geometry.find("Vertices")[0].props[0].reshape(-1, 3).astype(float)
    polygon_index = geometry.find("PolygonVertexIndex")[0].props[0]
    polygons: list[list[int]] = []
    current: list[int] = []
    for index in polygon_index:
        if index < 0:
            current.append(int(~index))
            polygons.append(current)
            current = []
        else:
            current.append(int(index))
    layer = geometry.find("LayerElementUV")[0]
    uv = layer.find("UV")[0].props[0].reshape(-1, 2)
    uv_index = layer.find("UVIndex")[0].props[0]

    clusters: dict[int, tuple[np.ndarray, np.ndarray, np.ndarray | None]] = {}
    for node in objects.children:
        if node.name == "Deformer" and _clean(node.props[2]) == "Cluster":
            indexes = node.find("Indexes")
            weights = node.find("Weights")
            link = node.find("TransformLink")
            clusters[int(node.props[0])] = (
                indexes[0].props[0] if indexes else np.array([], dtype=int),
                weights[0].props[0] if weights else np.array([]),
                link[0].props[0].reshape(4, 4)[3, :3].astype(float) if link else None,
            )
    bone_of_cluster: dict[int, str] = {}
    for _kind, child, parent in connections:
        if parent in clusters and child in kinds and kinds[child][0] == "Model":
            bone_of_cluster[parent] = names[child]
    weights_by_vertex: dict[int, dict[str, float]] = defaultdict(dict)
    bone_positions: dict[str, np.ndarray] = {}
    for cluster_id, (indexes, weights, position) in clusters.items():
        bone = bone_of_cluster.get(cluster_id)
        if bone is None:
            continue
        if position is not None:
            bone_positions[bone] = position  # bind pose; already Y up, +Z forward
        for index, weight in zip(indexes, weights):
            weights_by_vertex[int(index)][bone] = float(weight)
    dominant = {vertex: max(bones.items(), key=lambda item: item[1])[0] for vertex, bones in weights_by_vertex.items()}
    missing = len(vertices) - len(dominant)
    if missing:
        raise ValueError(f"{missing} simpul tidak memiliki bobot skin; model tidak sesuai harapan.")
    return vertices, polygons, uv, uv_index, dominant, bone_positions


def bone_part(bone: str) -> str:
    name = bone.removeprefix("B_")
    side = "l" if name.startswith("L_") else "r" if name.startswith("R_") else ""
    if side:
        name = name[2:]
    if name.startswith(("Head", "Neck")):
        return "head"
    if name.startswith("UpperArm") and side:
        return f"arm_{side}"
    if name.startswith(("Forearm", "Hand", "Finger")) and side:
        return f"arm_{side}_low"  # elbow and below
    if name.startswith("Thigh") and side:
        return f"leg_{side}"
    if name.startswith(("Calf", "Foot", "Toe")) and side:
        return f"leg_{side}_low"  # knee and below
    return "torso"


def palette_role(texture: Path):
    from PIL import Image  # only needed by this converter

    image = Image.open(texture).convert("RGB")

    def role(u: float, v: float) -> str:
        cell_x = int(np.clip(u * 4, 0, 3.999))
        cell_y = int(np.clip((1.0 - v) * 4, 0, 3.999))
        color = image.getpixel((cell_x * image.width // 4 + image.width // 8, cell_y * image.height // 4 + image.height // 8))
        if color not in PALETTE_ROLES:
            raise ValueError(f"Warna palet {color} tidak dikenal; perbarui PALETTE_ROLES di build_character.py.")
        return PALETTE_ROLES[color]

    return role


# --------------------------------------------------------------- conversion
def convert(fbx_path: Path, texture_path: Path) -> dict[str, Any]:
    vertices, polygons, uv, uv_index, dominant, bones = load_model(fbx_path)
    role_of = palette_role(texture_path)

    # Source axes: Z up, character faces -Y, character's left is +X.
    # Engine axes: Y up, character faces +Z, left stays +X. Proper rotation, so
    # triangle winding is preserved.
    scale = HEIGHT / float(vertices[:, 2].max())
    engine = np.stack([vertices[:, 0], vertices[:, 2], -vertices[:, 1]], axis=1) * scale

    for needed in ("B_Neck", "B_L_UpperArm", "B_L_Forearm", "B_L_Thigh", "B_L_Calf"):
        if needed not in bones:
            raise ValueError(f"Tulang {needed} tidak ditemukan di FBX.")
    neck = bones["B_Neck"] * scale
    shoulder = bones["B_L_UpperArm"] * scale
    hip = bones["B_L_Thigh"] * scale
    knee = bones["B_L_Calf"] * scale
    elbow = bones["B_L_Forearm"] * scale

    triangles = defaultdict(lambda: defaultdict(list))  # part -> region -> list of (a, b, c)
    offset = 0
    for polygon in polygons:
        count = len(polygon)
        votes = Counter(bone_part(dominant[v]) for v in polygon)
        part = votes.most_common(1)[0][0]
        calf_votes = sum(1 for v in polygon if dominant[v].removeprefix("B_")[2:].startswith(("Calf", "Foot", "Toe")) and part.startswith("leg"))
        roles = Counter(role_of(*uv[uv_index[offset + k]]) for k in range(count))
        offset += count
        role = roles.most_common(1)[0][0]
        if role == "shoes" and part.startswith("arm"):
            role = "skin"  # dark palette cell on the hands: keep them skin-coloured
        if role == "pants" and part.startswith("leg") and calf_votes * 2 >= count:
            role = "pants_lower"
        for k in range(1, count - 1):  # fan triangulation
            triangles[part][role].append((polygon[0], polygon[k], polygon[k + 1]))

    pivots = {
        "torso": np.zeros(3),
        "head": np.array([0.0, neck[1], 0.0]),
        "arm_l": np.array([shoulder[0], shoulder[1], 0.0]),
        "arm_r": np.array([-shoulder[0], shoulder[1], 0.0]),
        "leg_l": np.array([hip[0], hip[1], 0.0]),
        "leg_r": np.array([-hip[0], hip[1], 0.0]),
        "arm_l_low": np.array([elbow[0], elbow[1], 0.0]),
        "arm_r_low": np.array([-elbow[0], elbow[1], 0.0]),
        "leg_l_low": np.array([knee[0], knee[1], 0.0]),
        "leg_r_low": np.array([-knee[0], knee[1], 0.0]),
    }

    def flat(tris: list[tuple[int, int, int]], pivot: np.ndarray):
        positions, normals = [], []
        for a, b, c in tris:
            pa, pb, pc = engine[a] - pivot, engine[b] - pivot, engine[c] - pivot
            normal = np.cross(pb - pa, pc - pa)
            length = np.linalg.norm(normal)
            normal = normal / length if length > 1e-12 else np.array([0.0, 1.0, 0.0])
            for point in (pa, pb, pc):
                positions.extend(point.tolist())
                normals.extend(normal.tolist())
        return positions, normals

    # Winding check: normals should point away from the part centre.
    outward = inward = 0
    for part, regions in triangles.items():
        centre = np.mean([engine[v] for tris in regions.values() for t in tris for v in t], axis=0)
        for tris in regions.values():
            for a, b, c in tris:
                normal = np.cross(engine[b] - engine[a], engine[c] - engine[a])
                if float(np.dot(normal, engine[[a, b, c]].mean(axis=0) - centre)) >= 0:
                    outward += 1
                else:
                    inward += 1
    flip = inward > outward

    parts: dict[str, Any] = {}
    for part in PARTS:
        meshes = {}
        for region in REGIONS:
            tris = triangles[part].get(region)
            if not tris:
                continue
            if flip:
                tris = [(a, c, b) for a, b, c in tris]
            positions, normals = flat(tris, pivots[part])
            meshes[region] = {"p": [round(v, 5) for v in positions], "n": [round(v, 4) for v in normals]}
        parts[part] = {"pivot": [round(v, 5) for v in pivots[part].tolist()], "meshes": meshes}

    head_ids = [v for v, bone in dominant.items() if bone_part(bone) == "head"]
    arm_ids = [v for v, bone in dominant.items() if bone_part(bone) in ("arm_l", "arm_l_low")]
    head = engine[head_ids]
    head_skin = [v for tris in [triangles["head"].get("skin", [])] for t in tris for v in t]
    skin_points = engine[head_skin]
    front_z = float(skin_points[:, 2].max())
    width = float(skin_points[:, 0].max() - skin_points[:, 0].min())
    bottom_y = float(skin_points[:, 1].min())
    top_y = float(skin_points[:, 1].max())
    pivot_y = float(pivots["head"][1])

    asset = {
        "name": "cowok",
        "version": 1,
        "height": HEIGHT,
        "regions": REGIONS,
        "parts": parts,
        "face": {  # head-local (relative to the neck pivot), engine units
            "plane_z": round(front_z, 5),
            "width": round(width, 5),
            "skin_bottom": round(bottom_y - pivot_y, 5),
            "skin_top": round(top_y - pivot_y, 5),
            "head_top": round(float(head[:, 1].max()) - pivot_y, 5),
        },
        "joints": {
            "hand_reach": round(float(np.abs(engine[arm_ids, 0]).max() - shoulder[0]), 5),
            "hip_y": round(float(hip[1]), 5),
            "knee_y": round(float(knee[1]), 5),
            "shoulder_y": round(float(shoulder[1]), 5),
            "shoulder_x": round(float(shoulder[0]), 5),
            "elbow_len": round(float(abs(elbow[0] - shoulder[0])), 5),
        },
    }
    return asset


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ubah GoreDoll.fbx menjadi assets/cowok.json.")
    parser.add_argument("--fbx", required=True, type=Path, help="jalur berkas .fbx")
    parser.add_argument("--texture", required=True, type=Path, help="jalur palet PNG 4x4")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    options = parser.parse_args(argv)
    try:
        asset = convert(options.fbx, options.texture)
    except (OSError, ValueError, KeyError, StopIteration, ImportError) as exc:
        print(f"GAGAL: {exc}", file=sys.stderr)
        return 1
    options.out.parent.mkdir(parents=True, exist_ok=True)
    options.out.write_text(json.dumps(asset, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    triangles = sum(len(mesh["p"]) // 9 for part in asset["parts"].values() for mesh in part["meshes"].values())
    print(f"Dibuat {options.out} ({options.out.stat().st_size:,} byte, {triangles} segitiga)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
