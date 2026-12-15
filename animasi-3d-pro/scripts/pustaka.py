"""Pustaka VIP: benda dan gerakan siap pakai (assets/vip/pustaka.json).

Cerita cukup menyebut nama (props k atau aksi do); expand() menyalinnya ke benda_baru/gerak_baru
bila belum didefinisikan sendiri oleh cerita. Hanya aktif di edisi VIP.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import cowok

FILE = Path(__file__).resolve().parents[1] / "assets" / "vip" / "pustaka.json"


@lru_cache(maxsize=1)
def load() -> dict:
    if not FILE.exists():
        return {"benda": {}, "gerak": {}}
    return json.loads(FILE.read_text(encoding="utf-8"))


def names() -> tuple[list[str], list[str]]:
    data = load()
    return sorted(data.get("benda", {})), sorted(data.get("gerak", {}))


def expand(story) -> None:
    """Tambahkan item pustaka yang dipakai cerita ke benda_baru / gerak_baru (mengubah story di tempat)."""
    if not isinstance(story, dict) or cowok.edition() != "vip":
        return
    lib = load()
    benda, gerak = lib.get("benda", {}), lib.get("gerak", {})
    props = story.get("props")
    used_props = {p["k"] for p in props.values() if isinstance(p, dict) and isinstance(p.get("k"), str)} if isinstance(props, dict) else set()
    used_acts: set[str] = set()
    for shot in story.get("shots") or []:
        if isinstance(shot, dict) and isinstance(shot.get("do"), list):
            for cmd in shot["do"]:
                if isinstance(cmd, str) and len(cmd.split()) >= 2:
                    used_acts.add(cmd.split()[1])
    have_b = story.get("benda_baru") if isinstance(story.get("benda_baru"), dict) else {}
    have_g = story.get("gerak_baru") if isinstance(story.get("gerak_baru"), dict) else {}
    add_b = {n: benda[n] for n in used_props if n in benda and n not in have_b}
    add_g = {n: gerak[n] for n in used_acts if n in gerak and n not in have_g}
    if add_b:
        story["benda_baru"] = {**have_b, **add_b}
    if add_g:
        story["gerak_baru"] = {**have_g, **add_g}
