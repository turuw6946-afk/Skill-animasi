#!/usr/bin/env python3
"""Senjata (polygon-guns.zip) dan robot (robot-observer.zip) -> assets/vip/senjata.json dan assets/vip/robot.json.

Pakai:
  python3 scripts/build_senjata.py --obj "Nuevo Proyecto 37 (1).obj" --palette PolygonBattleRoyale_Texture_01_C.png
  python3 scripts/build_senjata.py --robot "Robot observer.obj" --robot-tex IMG.jpg

Senjata: bagian-bagiannya digabung per senjata, warna diambil dari palet tekstur (UV), dikelompokkan jadi <=5 warna.
Tiap senjata diputar/digeser ke satu konvensi: laras menghadap +z, atas = +y, titik pegang (pelatuk/gagang) di titik asal.
Robot: satu mesh, warna per segitiga dari tekstur, tinggi 1.0.
Butuh numpy dan Pillow; tidak dibutuhkan saat render.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent

def parse_obj(path):
    V, VT, objs, cur = [], [], [], None
    for ln in open(path, encoding="utf-8", errors="ignore"):
        if ln.startswith("v "): V.append(ln.split()[1:4])
        elif ln.startswith("vt "): VT.append(ln.split()[1:3])
        elif ln.startswith("o "):
            cur = {"n": ln.split(None, 1)[1].strip(), "f": []}; objs.append(cur)
        elif ln.startswith("f "):
            if cur is None: cur = {"n": "x", "f": []}; objs.append(cur)
            cur["f"].append([tuple(int(i) - 1 if i else -1 for i in (t.split("/") + ["", ""])[:2]) for t in ln.split()[1:]])
    return np.array(V, float), np.array(VT, float) if VT else np.zeros((0, 2)), objs

def tri_data(V, VT, objs, names, tex):
    """-> positions (n,3,3), uv colours (n,3) for the named objects."""
    P, C = [], []
    H, W = tex.shape[:2] if tex is not None else (1, 1)
    for o in objs:
        if o["n"] not in names: continue
        for f in o["f"]:
            for j in range(1, len(f) - 1):
                t = (f[0], f[j], f[j + 1])
                P.append([V[a] for a, _ in t])
                if tex is not None and len(VT):
                    uv = np.mean([VT[b] for _, b in t], 0)
                    x = int(np.clip(uv[0] % 1.0 * (W - 1), 0, W - 1)); y = int(np.clip((1 - uv[1] % 1.0) * (H - 1), 0, H - 1))
                    C.append(tex[y, x])
                else: C.append([128, 128, 128])
    return np.array(P), np.array(C, float)

def kmeans(C, k, it=12):
    k = min(k, len(np.unique(C.round(-1), axis=0)))
    cen = C[np.linspace(0, len(C) - 1, k).astype(int)].copy()
    for _ in range(it):
        lab = np.argmin(((C[:, None] - cen[None]) ** 2).sum(2), 1)
        for i in range(k):
            if (lab == i).any(): cen[i] = C[lab == i].mean(0)
    return lab, cen

def flat_normals(T):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); l = np.linalg.norm(n, axis=1, keepdims=True); l[l == 0] = 1
    return n / l

def encode(T, s=1):
    """Posisi dalam milimeter (bilangan bulat); normal datar dihitung ulang oleh renderer dari segitiganya."""
    return {"p": [int(round(float(x) * 1000)) for x in T.reshape(-1)]}

def hexc(c): return "#%02x%02x%02x" % tuple(int(max(0, min(255, round(v)))) for v in c)

# id -> (objek, [bagian], jenis). jenis: gun = laras +z & titik pegang di pelatuk; melee = pegangan di bawah; shield.
W = lambda *n: ["SM_Wep_" + x for x in n]
WEAPONS = {
 "pistol_berat": (W("Pistol_Heavy_01","Pistol_Heavy_Mag_01","Pistol_Heavy_Slide_01","Pistol_Heavy_Hammer_01","Pistol_Heavy_Trigger_01"), "gun", "Pistol_Heavy_Trigger_01"),
 "revolver": (W("Pistol_Revolver_01","Pistol_Revolver_Cylinder_01","Pistol_Revolver_Hammer_01","Pistol_Revolver_Trigger_01"), "gun", "Pistol_Revolver_Trigger_01"),
 "revolver_kecil": (W("Revolver_Snub_01","Revolver_Snub_Cylinder_01","Revolver_Snub_Hammer_01","Revolver_Snub_Trigger_01"), "gun", "Revolver_Snub_Trigger_01"),
 "pistol_suar": (W("Pistol_Flare_01","Pistol_Flare_Break_01","Pistol_Flare_Trigger_01","Pistol_Hammer_01"), "gun", "Pistol_Flare_Trigger_01"),
 "shotgun": (W("Shotgun_01","Shotgun_Pump_01","Shotgun_Slide_01","Shotgun_Stock_01","Shotgun_StockPad_01","Shotgun_Trigger_01"), "gun", "Shotgun_Trigger_01"),
 "smg": (W("SubMGun_01","SubMGun_Mag_01","SubMGun_Slide_01","SubMGun_Trigger_01"), "gun", "SubMGun_Trigger_01"),
 "smg_ringan": (W("SubMGun_Lite_01","SubMGun_Lite_Grip_01","SubMGun_Lite_Mag_01","SubMGun_Lite_Slide_01","SubMGun_Lite_Stock_01","SubMGun_Lite_Trigger_01"), "gun", "SubMGun_Lite_Trigger_01"),
 "senapan_1": (W("Rifle_Assault_01","Rifle_Assault_Flash_01","Rifle_Assault_Mag_01","Rifle_Assault_Sight_01","Rifle_Assault_Sight_02","Rifle_Assault_Slide_01","Rifle_Assault_Stock_01","Rifle_Assault_Trigger_01"), "gun", "Rifle_Assault_Trigger_01"),
 "senapan_2": (W("Rifle_Assault_02","Rifle_Assault_Flash_02","Rifle_Assault_Lever_02","Rifle_Assault_Mag_02","Rifle_Assault_Slide_02","Rifle_Assault_Trigger_02"), "gun", "Rifle_Assault_Trigger_02"),
 "senapan_3": (W("Rifle_Assault_03","Rifle_Assault_Flash_03","Rifle_Assault_Mag_03","Rifle_Assault_Slide_03","Rifle_Assault_Trigger_03"), "gun", "Rifle_Assault_Trigger_03"),
 "senapan_4": (W("Rifle_Assault_04","Rifle_Assault_Flash_04","Rifle_Assault_Mag_04","Rifle_Assault_Slide_04","Rifle_Assault_Stock_04","Rifle_Assault_Trigger_04"), "gun", "Rifle_Assault_Trigger_04"),
 "senapan_5": (W("Rifle_Assault_05","Rifle_Assault_Mag_05","Rifle_Assault_Slide_05","Rifle_Assault_Stock_05","Rifle_Assault_Trigger_05"), "gun", "Rifle_Assault_Trigger_05"),
 "senapan_mesin": (W("MachineGun_01","MachineGun_Handle_01","MachineGun_Mag_01","MachineGun_Slide_01","MachineGun_Stock_01","MachineGun_Top_01","MachineGun_Scope_01","MachineGun_Trigger_01"), "gun", "MachineGun_Trigger_01"),
 "sniper": (W("Sniper_01","Sniper_Mag_01","Sniper_Scope_01","Sniper_Slide_01","Sniper_Stock_01","Sniper_Trigger_01"), "gun", "Sniper_Trigger_01"),
 "sniper_militer": (W("Sniper_Mil_01","Sniper_Mil_Bolt_01","Sniper_Mil_Scope_01","Sniper_Mil_Stock_01","Sniper_Mil_Trigger_01"), "gun", "Sniper_Mil_Trigger_01"),
 "sniper_ringan": (W("Sniper_Lite_01","Sniper_Lite_Flash_01","Sniper_Lite_Mag_01","Sniper_Lite_Scope_01","Sniper_Lite_Slide_01","Sniper_Lite_Trigger_01"), "gun", "Sniper_Lite_Trigger_01"),
 "sniper_berat": (W("Sniper_Heavy_01","Sniper_Heavy_Bipod_01","Sniper_Heavy_Bipod_02","Sniper_Heavy_Mag_01","Sniper_Heavy_Scope_01","Sniper_Heavy_Slide_01","Sniper_Heavy_Trigger_01"), "gun", "Sniper_Heavy_Trigger_01"),
 "rpg": (W("RPG_01","RPG_Rocket_01","RPG_Sight_01","RPG_Sight_02","RPG_Trigger_01","RPG_Trigger_02"), "gun", "RPG_Trigger_01"),
 "peluncur_granat": (W("Grenade_Launcher_01","Grenade_Launcher_Front_01","Grenade_Launcher_Cylinder_01","Grenade_Launcher_Scope_Base_01","Grenade_Launcher_Scope_01","Grenade_Launcher_Stock_01","Grenade_Launcher_Trigger_01"), "gun", "Grenade_Launcher_Trigger_01"),
 "granat": (W("Grenade_01","Grenade_Clip_01","Grenade_Pin_01"), "item", None),
 "golok": (W("Machete_01"), "melee", None),
 "bat": (W("Bat_01"), "melee", None),
 "linggis": (W("Crowbar_01"), "melee", None),
 "kapak": (W("Fireaxe_01"), "melee", None),
 "beliung": (W("Pickaxe_01"), "melee", None),
 "wajan": (W("Pan_01"), "melee", None),
 "perisai": (W("RiotShield_01"), "shield", None),
}

def build_weapons(obj, pal):
    tex = np.array(Image.open(pal).convert("RGB"))
    V, VT, objs = parse_obj(obj)
    out = {}
    for wid, (names, kind, trig) in WEAPONS.items():
        T, C = tri_data(V, VT, objs, set(names), tex)
        if len(T) == 0: print("LEWAT", wid); continue
        if kind == "melee":      # sumbu terpanjang -> +y, bagian yang lebih berat (kepala) di atas, pegangan di bawah
            ext = T.reshape(-1, 3).max(0) - T.reshape(-1, 3).min(0); ax = int(np.argmax(ext))
            if ax == 0: T = np.stack([-T[..., 1], T[..., 0], T[..., 2]], -1)
            elif ax == 2: T = np.stack([T[..., 0], T[..., 2], -T[..., 1]], -1)
            pts = T.reshape(-1, 3); lo, hi = pts.min(0), pts.max(0)
            mid = (lo[1] + hi[1]) / 2; wide = lambda m: np.ptp(pts[m][:, [0, 2]], axis=0).sum() if m.any() else 0
            if wide(pts[:, 1] < mid) > wide(pts[:, 1] >= mid): T = np.stack([-T[..., 0], -T[..., 1], T[..., 2]], -1); pts = T.reshape(-1, 3); lo, hi = pts.min(0), pts.max(0)
            o = np.array([(lo[0] + hi[0]) / 2, lo[1] + (hi[1] - lo[1]) * .2, (lo[2] + hi[2]) / 2])
        else:
            lo, hi = T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0)
            if trig:
                tt, _ = tri_data(V, VT, objs, {"SM_Wep_" + trig}, None)
                g = tt.reshape(-1, 3).mean(0)
                o = np.array([(lo[0] + hi[0]) / 2, g[1] + .045, g[2] - .03])    # tangan tepat di atas pelatuk
            else: o = (lo + hi) / 2
        T = T - o
        lab, cen = kmeans(C, 5)
        groups = []
        for i in range(len(cen)):
            m = lab == i
            if m.any(): groups.append({"c": hexc(cen[i]), **encode(T[m])})
        ext = T.reshape(-1, 3).max(0) - T.reshape(-1, 3).min(0)
        out[wid] = {"jenis": kind, "tri": int(len(T)), "ukuran": [round(float(x), 3) for x in ext], "grup": groups}
        print(f"{wid}: {len(T)} segitiga, {len(groups)} warna, ukuran {out[wid]['ukuran']}")
    return out

def build_robot(obj, tex_path):
    tex = np.array(Image.open(tex_path).convert("RGB"))
    V, VT, objs = parse_obj(obj)
    T, C = tri_data(V, VT, objs, {o["n"] for o in objs}, tex)
    lo, hi = T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0)
    T = (T - np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])) / (hi[1] - lo[1])
    C = np.clip(C * 2.6 + 18, 0, 255)             # tekstur aslinya sangat gelap; terangkan agar terbaca
    lab, cen = kmeans(C, 5)
    groups = [{"c": hexc(cen[i]), **encode(T[lab == i])} for i in range(len(cen)) if (lab == i).any()]
    print(f"robot: {len(T)} segitiga, tinggi asli {hi[1]-lo[1]:.2f}")
    return {"jenis": "robot", "tri": int(len(T)), "grup": groups}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--obj"); ap.add_argument("--palette")
    ap.add_argument("--robot"); ap.add_argument("--robot-tex")
    a = ap.parse_args()
    out = ROOT / "assets" / "vip"; out.mkdir(parents=True, exist_ok=True)
    if a.obj:
        d = build_weapons(a.obj, a.palette); (out / "senjata.json").write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
        print("Dibuat", out / "senjata.json", (out / "senjata.json").stat().st_size, "byte")
    if a.robot:
        d = build_robot(a.robot, a.robot_tex); (out / "robot.json").write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
        print("Dibuat", out / "robot.json", (out / "robot.json").stat().st_size, "byte")

if __name__ == "__main__":
    main()
