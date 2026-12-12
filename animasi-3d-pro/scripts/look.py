"""Tampilan film (VIP): grade warna, grain, vignette, glow, getar kamera, dan preset cahaya.

Field story (hanya edisi VIP):
  "look":   {"grade": "netral|hangat|dingin|sinema|gelap|pudar", "grain": 0-1, "vignette": 0-1, "glow": 0-1, "handheld": 0-1}
  "cahaya": "siang|hangat|senja|dingin|horor|studio"     (mengubah matahari/langit/kabut env yang dipilih)

`ffmpeg_filter(look)` -> rangkaian filter ffmpeg yang dipasang sebelum subtitle (dipakai jalur WebGL dan Blender).
`light_spec(name)` -> kamus yang dibaca engine.html (spec.light).
Urutan tumpukan mengikuti panduan: grade -> glow -> vignette -> grain paling atas (grain/vignette selalu terakhir).
"""
from __future__ import annotations
from typing import Any

GRADES = {
    "netral": "",
    "hangat": "colorbalance=rs=.04:gs=.01:bs=-.05:rm=.05:bm=-.05:rh=.04:bh=-.04,eq=saturation=1.06",
    "dingin": "colorbalance=rs=-.04:bs=.06:rm=-.03:bm=.05:bh=.03,eq=saturation=.96",
    "sinema": "colorbalance=bs=.07:gs=.01:rs=-.03:rh=.06:bh=-.05,eq=contrast=1.08:saturation=1.05",
    "gelap": "eq=brightness=-.05:contrast=1.14:saturation=.88",
    "pudar": "eq=contrast=.92:saturation=.78:brightness=.02,colorbalance=rm=.02:bm=-.02",
}
LIGHTS = {
    "siang": {},
    "hangat": {"sun": "#ffd9a0", "si": 1.05, "sky": "#f3d2a8", "ai": .95, "hor": "#f6dcb8", "fog": 1.0},
    "senja": {"sun": "#ffb070", "si": .95, "sky": "#d2a8b8", "ai": .9, "hor": "#f0b890", "zen": "#6a5ab0", "dir": [-.8, .3, .5], "fog": 1.1},
    "dingin": {"sun": "#cfe0ff", "si": .9, "sky": "#9db8e0", "ai": .9, "hor": "#cddcf0", "fog": 1.1},
    "horor": {"sun": "#b8c4e8", "si": .55, "sky": "#3b4668", "ai": .5, "hor": "#2a3250", "zen": "#10142a", "dir": [-.3, .45, .6], "fog": 3.0},
    "studio": {"sun": "#ffffff", "si": 1.1, "sky": "#e6ebf2", "ai": 1.0, "hor": "#e9edf2", "fog": .5, "dir": [.45, .75, .5]},
}


def _num(value: Any, default: float) -> float:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else default


def validate(look: Any, cahaya: Any) -> list[str]:
    errors: list[str] = []
    if look is not None:
        if not isinstance(look, dict):
            return ["'look' harus berupa objek."]
        unknown = set(look) - {"grade", "grain", "vignette", "glow", "handheld"}
        if unknown:
            errors.append(f"look: field tidak dikenal: {', '.join(sorted(unknown))}.")
        if "grade" in look and look["grade"] not in GRADES:
            errors.append(f"look.grade harus salah satu: {', '.join(GRADES)}.")
        for key in ("grain", "vignette", "glow", "handheld"):
            if key in look and not (isinstance(look[key], (int, float)) and not isinstance(look[key], bool) and 0 <= look[key] <= 1):
                errors.append(f"look.{key} harus angka 0 sampai 1.")
    if cahaya is not None and cahaya not in LIGHTS:
        errors.append(f"'cahaya' harus salah satu: {', '.join(LIGHTS)}.")
    return errors


def ffmpeg_filter(look: dict[str, Any] | None) -> str:
    if not look:
        return ""
    chain: list[str] = []
    grade = GRADES.get(look.get("grade", "netral"), "")
    if grade:
        chain.append(grade)
    glow = _num(look.get("glow"), 0)
    if glow > 0:
        # blur terang yang di-screen-blend: kilau lembut di area terang saja
        chain.append(f"split[o][g];[g]eq=brightness=-.32:contrast=1.6,gblur=sigma=14[h];[o][h]blend=all_mode=screen:all_opacity={min(.4, .4 * glow):.2f}")
    vig = _num(look.get("vignette"), 0)
    if vig > 0:
        chain.append(f"vignette=angle={0.35 + 0.45 * vig:.2f}:mode=backward")
    grain = _num(look.get("grain"), 0)
    if grain > 0:
        chain.append(f"noise=alls={int(round(4 + 14 * grain))}:allf=t")
    return ",".join(chain)


def light_spec(name: str | None) -> dict[str, Any] | None:
    if not name or name == "siang":
        return None
    return dict(LIGHTS[name])


def event_filter(events: list[dict[str, Any]] | None) -> str:
    """Efek singkat berbasis waktu dari 'fx kejut' dan 'fx kilat': pecah warna + kilatan terang (kejut), kilatan ganda (kilat)."""
    chain: list[str] = []
    for event in events or []:
        if event.get("who") != "fx" or not event.get("a"):
            continue
        kind, t = event["a"][0], float(event.get("t", 0))
        if kind == "kejut":
            chain.append(f"rgbashift=rh=-14:bh=14:gv=4:bv=-4:enable='between(t,{t:.3f},{t + .5:.3f})'")
            chain.append(f"eq=brightness=.28:contrast=1.25:enable='between(t,{t:.3f},{t + .07:.3f})'")
        elif kind == "kilat":
            chain.append(f"eq=brightness=.38:contrast=1.1:enable='between(t,{t:.3f},{t + .06:.3f})+between(t,{t + .14:.3f},{t + .2:.3f})'")
    return ",".join(chain)
