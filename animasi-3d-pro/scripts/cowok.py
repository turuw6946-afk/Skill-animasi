"""Male character ("cowok"): outfit colours and natural face tracks.

Pure Python, no Blender or browser. make.py resolves outfits and builds one value
per video frame for blinking and mouth movement, then writes them into
timeline.json, so every renderer plays exactly the same face.
"""
from __future__ import annotations

import json
import random
import re
import zlib
from pathlib import Path
from typing import Any

MODELS = {"chibi", "cowok", "cewek"}
DOLL_MODELS = ("cowok", "cewek")
PANTS_STYLES = {"panjang": False, "long": False, "pendek": True, "short": True, "shorts": True}

# Indonesian names first; common English names work too.
COLORS = {
    "merah": "#d93a3a", "red": "#d93a3a",
    "maroon": "#7a1f2b", "merah tua": "#7a1f2b",
    "oranye": "#f08a24", "jingga": "#f08a24", "orange": "#f08a24",
    "kuning": "#f2c230", "yellow": "#f2c230",
    "hijau": "#2e9e5b", "green": "#2e9e5b",
    "hijau tua": "#1f6b3f", "hijau muda": "#8fd68f", "olive": "#6b7a3a", "zaitun": "#6b7a3a",
    "tosca": "#25b5a7", "teal": "#25b5a7",
    "biru": "#2f6fdb", "blue": "#2f6fdb",
    "biru muda": "#7db8f0", "biru tua": "#1f2f5c", "navy": "#1f2f5c",
    "jeans": "#3f5f8a", "denim": "#3f5f8a",
    "ungu": "#8a4fd1", "purple": "#8a4fd1",
    "pink": "#f27fa8", "merah muda": "#f27fa8",
    "coklat": "#7a4a2a", "brown": "#7a4a2a", "coklat tua": "#51341f",
    "krem": "#e8d5a8", "cream": "#e8d5a8", "khaki": "#c9b27c", "cokelat": "#7a4a2a",
    "putih": "#f4f4f2", "white": "#f4f4f2",
    "abu": "#9e9e9e", "abu abu": "#9e9e9e", "gray": "#9e9e9e", "grey": "#9e9e9e",
    "abu tua": "#444444",
    "hitam": "#222222", "black": "#222222",
    # Hair-only shades
    "pirang": "#d9b35c", "blonde": "#d9b35c", "uban": "#cfcfcf",
}
SKIN_TONES = {
    "terang": "#ffdaba", "light": "#ffdaba",
    "langsat": "#f0c99a", "kuning langsat": "#f0c99a",
    "sawo": "#c98f5a", "sawo matang": "#c98f5a", "tan": "#c98f5a",
    "gelap": "#8d5a3a", "dark": "#8d5a3a",
}
# The model as supplied (grey shirt, dark-grey trousers, brown shoes and hair).
DEFAULTS = {
    "shirt": "#9e9e9e", "pants": "#444444", "shoes": "#51341f",
    "skin": "#ffdaba", "hair": "#63421f",
}
# The female model as supplied (grey long-sleeved top, blue trousers, black shoes, brown hair).
DEFAULTS_BY_MODEL = {
    "cowok": DEFAULTS,
    "cewek": {"shirt": "#595959", "pants": "#47527b", "shoes": "#131313", "skin": "#ffcea3", "hair": "#634224"},
}
SLEEVE_STYLES = {"panjang": False, "long": False, "pendek": True, "short": True}
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _key(value: str) -> str:
    return re.sub(r"[\s_\-]+", " ", value.strip().lower())


def resolve_color(value: Any, extra: dict[str, str] | None = None) -> str | None:
    """Name or #RRGGBB -> lowercase hex, or None when it is not a known colour."""
    if not isinstance(value, str):
        return None
    if _HEX.match(value.strip()):
        return value.strip().lower()
    key = _key(value)
    if extra and key in extra:
        return extra[key]
    return COLORS.get(key)


VIP_FIELDS = ("kacamata", "luka", "hidung", "hantu")
NOSES = {"bulat": (1.0, 1.0, 1.0), "kecil": (.7, .75, .7), "mancung": (.85, 1.45, 2.0), "lebar": (1.6, 1.0, 1.1), "pesek": (1.25, .7, .6)}
WOUNDS = {"": 0, "tidak": 0, "ringan": 1, "sedang": 2, "parah": 3}


VIP_PROPS = ("pistol_berat", "revolver", "revolver_kecil", "pistol_suar", "shotgun", "smg", "smg_ringan", "senapan_1", "senapan_2",
             "senapan_3", "senapan_4", "senapan_5", "senapan_mesin", "sniper", "sniper_militer", "sniper_ringan", "sniper_berat",
             "rpg", "peluncur_granat", "granat", "golok", "bat", "linggis", "kapak", "beliung", "wajan", "perisai", "robot")

ATMOS_PROPS = ("gerbang_desa", "rumah_tua", "sumur", "ayunan", "pohon_mati", "nisan", "pagar_rusak", "lampu_minyak", "batu_besar")
VIP_ALL_PROPS = VIP_PROPS + ATMOS_PROPS


def edition() -> str:
    """'vip' or 'free' from edition.json at the skill root (anything unreadable counts as free)."""
    try:
        data = json.loads((Path(__file__).resolve().parent.parent / "edition.json").read_text(encoding="utf-8"))
        return "vip" if data.get("edition") == "vip" else "free"
    except (OSError, ValueError, AttributeError):
        return "free"


def uses_vip(cast: dict[str, Any]) -> bool:
    return any(isinstance(c, dict) and c.get("model") in DOLL_MODELS and c.get("kacamata") for c in cast.values())


def resolve_outfit(config: dict[str, Any]) -> dict[str, Any]:
    """Resolved colours + shorts flag for one cast entry (invalid values fall back to defaults)."""
    def pick(field: str, default: str, extra: dict[str, str] | None = None) -> str:
        return resolve_color(config.get(field), extra) or default

    style = config.get("pants_style", "panjang")
    sleeve = config.get("sleeves", "panjang" if config.get("model") == "cewek" else "pendek")
    defaults = DEFAULTS_BY_MODEL.get(config.get("model", "cowok"), DEFAULTS)
    vip = {}
    if edition() == "vip":
        glasses = config.get("kacamata")
        if glasses:
            vip["glasses"] = (resolve_color(glasses) if isinstance(glasses, str) else None) or "#1c1c1c"
        wound = config.get("luka")
        vip["wound"] = 3 if wound is True else WOUNDS.get(_key(wound) if isinstance(wound, str) else "", 0)
        nose = config.get("hidung", "bulat")
        vip["nose"] = list(NOSES.get(_key(nose) if isinstance(nose, str) else "", NOSES["bulat"]))
        if config.get("hantu") is True:        # preset hantu: kulit pucat, pakaian putih lusuh, rambut hitam, mata merah menyala
            vip["eye"] = "#ff2a1a"
            vip["ghost"] = 1
            ghost = {"shirt": "#c4c6d0", "pants": "#b8bac6", "shoes": "#a9abb8", "skin": "#bfc3d0", "hair": "#07070a"}
            return {**vip, **ghost, "shorts": False, "short_sleeve": False}
    return {
        **vip,
        "shirt": pick("shirt", defaults["shirt"]),
        "pants": pick("pants", defaults["pants"]),
        "shoes": pick("shoes", defaults["shoes"]),
        "skin": pick("skin", defaults["skin"], SKIN_TONES),
        "hair": pick("hair_c", defaults["hair"]),
        "shorts": bool(PANTS_STYLES.get(_key(style) if isinstance(style, str) else "", False)),
        "short_sleeve": bool(SLEEVE_STYLES.get(_key(sleeve) if isinstance(sleeve, str) else "", False)),
    }


def validate_cast_entry(name: str, config: dict[str, Any]) -> list[str]:
    """Errors for the male-model fields of one cast entry; [] when fine."""
    errors: list[str] = []
    model = config.get("model", "chibi")
    if not isinstance(model, str) or model not in MODELS:
        errors.append(f"cast.{name}.model tidak dikenal. Pilih: {', '.join(sorted(MODELS))}.")
        return errors
    if model not in DOLL_MODELS:
        for field in ("shirt", "pants", "pants_style", "shoes", "skin", "sleeves"):
            if field in config:
                errors.append(f"cast.{name}.{field} hanya berlaku untuk \"model\": \"cowok\" atau \"cewek\".")
        return errors
    for field in VIP_FIELDS:
        if field in config and edition() != "vip":
            errors.append(f"cast.{name}.{field} adalah fitur Animasi Rebox VIP. Pasang skill versi VIP atau hapus field ini.")
    if edition() == "vip":
        if "kacamata" in config and not (isinstance(config["kacamata"], bool) or (isinstance(config["kacamata"], str) and resolve_color(config["kacamata"]) is not None)):
            errors.append(f"cast.{name}.kacamata harus true/false atau warna bingkai (mis. 'hitam', 'merah', '#RRGGBB').")
        if "luka" in config and not (isinstance(config["luka"], bool) or (isinstance(config["luka"], str) and _key(config["luka"]) in WOUNDS)):
            errors.append(f"cast.{name}.luka harus true/false atau 'ringan', 'sedang', 'parah'.")
        if "hantu" in config and not isinstance(config["hantu"], bool):
            errors.append(f"cast.{name}.hantu harus true atau false.")
        if "hidung" in config and (not isinstance(config["hidung"], str) or _key(config["hidung"]) not in NOSES):
            errors.append(f"cast.{name}.hidung harus salah satu: {', '.join(NOSES)}.")
    if "sleeves" in config and (not isinstance(config["sleeves"], str) or _key(config["sleeves"]) not in SLEEVE_STYLES):
        errors.append(f"cast.{name}.sleeves harus 'panjang' atau 'pendek'.")
    for field in ("shirt", "pants", "shoes"):
        if field in config and resolve_color(config[field]) is None:
            errors.append(f"cast.{name}.{field} bukan warna yang dikenal. Pakai nama seperti 'merah', 'biru tua', 'jeans', atau hex '#RRGGBB'.")
    if "skin" in config and resolve_color(config["skin"], SKIN_TONES) is None:
        errors.append(f"cast.{name}.skin harus 'terang', 'langsat', 'sawo', 'gelap', atau hex '#RRGGBB'.")
    if "hair_c" in config and resolve_color(config["hair_c"]) is None:
        errors.append(f"cast.{name}.hair_c bukan warna yang dikenal. Pakai nama seperti 'hitam', 'coklat', 'pirang', atau hex '#RRGGBB'.")
    if "pants_style" in config:
        style = config["pants_style"]
        if not isinstance(style, str) or _key(style) not in PANTS_STYLES:
            errors.append(f"cast.{name}.pants_style harus 'panjang' atau 'pendek'.")
    if "hair" in config:
        errors.append(f"cast.{name}.hair (gaya rambut) tidak berlaku untuk model cowok/cewek; rambutnya sudah ada di model. Atur warnanya dengan hair_c.")
    return errors


# ------------------------------------------------------------------ face tracks
def _smooth(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def blink_schedule(seed: int, duration: float, speech_starts: list[float] | None = None) -> list[tuple[float, float]]:
    """Deterministic [(start, length)] blinks: irregular gaps, occasional double
    blinks, and a blink just before some sentences, as people do."""
    rng = random.Random(seed)
    starts: list[float] = []
    t = rng.uniform(0.5, 2.4)
    while t < duration:
        starts.append(t)
        if rng.random() < 0.18:
            starts.append(t + rng.uniform(0.26, 0.36))
        t += rng.uniform(2.2, 5.4)
    for begin in speech_starts or []:
        if rng.random() < 0.55:
            starts.append(max(0.0, begin - rng.uniform(0.08, 0.2)))
    starts.sort()
    spaced: list[float] = []
    for start in starts:
        if not spaced or start - spaced[-1] >= 0.26:  # longest blink is 0.22 s: never overlap
            spaced.append(start)
    return [(start, rng.uniform(0.15, 0.22)) for start in spaced if start < duration]


def blink_amount(blinks: list[tuple[float, float]], t: float) -> float:
    """0 = open, 1 = closed. Closes quickly (38%), opens a little slower."""
    for start, length in blinks:
        u = t - start
        if 0 <= u <= length:
            close = length * 0.38
            return _smooth(u / close) if u < close else 1.0 - _smooth((u - close) / (length - close))
    return 0.0


def mouth_track(envelope_by_frame: list[float], seed: int, fps: int) -> tuple[list[float], list[float]]:
    """Mouth opening (0..1) and width factor per frame from a speech envelope.

    Opening: gated so the lips close between words, lifted so quiet syllables still
    read, smoothed with fast attack and slower release. Width: every syllable
    picks a rounded (o/u), open (a) or spread (e/i) shape and the width glides
    towards it, instead of the mouth only scaling up and down.
    """
    rng = random.Random(seed)
    shapes = (0.74, 0.9, 1.0, 1.14)
    opening: list[float] = []
    width: list[float] = []
    level = 0.0
    current_width = 1.0
    target_width = 1.0
    above = False
    for raw in envelope_by_frame:
        gated = 0.0 if raw < 0.06 else min(1.0, (raw ** 0.72) * 1.22)
        level += (gated - level) * (0.62 if gated > level else 0.34)
        if level < 0.02:
            level = 0.0
        if level > 0.45 and not above:  # a new syllable peak: pick its mouth shape
            above = True
            target_width = rng.choice(shapes)
        elif level < 0.3 and above:     # dipped between syllables
            above = False
        if level < 0.12:
            target_width = 1.0          # lips at rest between words
        current_width += (target_width - current_width) * 0.38
        opening.append(round(level, 3))
        width.append(round(1.0 - (1.0 - current_width) * min(1.0, level * 1.6), 3))
    return opening, width


def build_face_tracks(
    cast: dict[str, Any],
    speech: list[dict[str, Any]],
    fps: int,
    duration: float,
    title: str = "",
) -> dict[str, dict[str, list[float]]]:
    """{name: {"blink": [...], "open": [...], "wide": [...]}} for every cowok character."""
    frames = int(round(duration * fps)) + 1
    tracks: dict[str, dict[str, list[float]]] = {}
    for name, config in cast.items():
        if not isinstance(config, dict) or config.get("model") not in DOLL_MODELS:
            continue
        seed = zlib.crc32(f"{title}:{name}".encode("utf-8"))
        lines = [line for line in speech if line.get("who") == name and line.get("env")]
        envelope = [0.0] * frames
        for line in lines:
            first = int(round(float(line["t"]) * fps))
            for offset, value in enumerate(line["env"]):
                frame = first + offset
                if 0 <= frame < frames and value > envelope[frame]:
                    envelope[frame] = float(value)
        blinks = blink_schedule(seed, duration, [float(line["t"]) for line in lines])
        opening, width = mouth_track(envelope, seed ^ 0x5F3759DF, fps)
        tracks[name] = {
            "blink": [round(blink_amount(blinks, frame / fps), 3) for frame in range(frames)],
            "open": opening,
            "wide": width,
        }
    return tracks


def doll_models(cast: dict[str, Any]) -> set[str]:
    """Names of the 3D doll models (cowok, cewek) used by the cast."""
    return {c["model"] for c in cast.values() if isinstance(c, dict) and c.get("model") in DOLL_MODELS}


def uses_cowok(cast: dict[str, Any]) -> bool:
    return bool(doll_models(cast))
