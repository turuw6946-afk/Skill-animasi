#!/usr/bin/env python3
"""Validate a story JSON file for the Animasi 3D Pro renderer.

Usage: python3 scripts/validate_story.py story.json
The validator intentionally uses only Python's standard library.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cowok  # noqa: E402
import pustaka  # noqa: E402

ENVIRONMENTS = {"day", "sunset", "night", "candy", "snow", "gorebox", "gorebox_void", "gorebox_plains", "gorebox_desert", "gorebox_snow", "gorebox_dock", "gorebox_pillars", "malam_hujan", "malam_kabut", "kampung_senja", "kampung_siang", "kota_senja", "ruangan", "desa_realistis"}
VIP_ENVS = {"malam_hujan", "malam_kabut", "kampung_senja", "kampung_siang", "kota_senja", "ruangan", "desa_realistis"}
VIP_CAMERAS = {"pov"}
VIP_FX = {"kejut", "kilat"}
WEATHER = {"hujan", "salju", "kabut"}
MOODS = {"fun", "calm", "epic", "spooky"}
HATS = {"none", "cap", "crown", "tuft", "antenna", "bow", "party", "cat", "bunny"}
PROPS = {
    "ball", "crate", "barrel", "tree", "rock", "house", "cake", "balloon", "star",
    "coin", "flower", "mushroom", "gift", "heart", "sign", "cloud",
}
CAMERAS = {"wide", "med", "close", "low", "two", "over", "follow", "top"}
CAMERA_MODIFIERS = {"cut", "orbit", "push", "pull", "up", "down", "tilt", "fast"}
CHAR_ACTIONS = {
    "go", "run", "jump", "hop", "flip", "spin", "wave", "nod", "shake",
    "point", "shock", "laugh", "sad", "bonk", "fall", "up", "dance", "look",
    "face", "hold", "drop", "pop", "hide", "show", "sparkle", "say", "idle",
}
VIP_ACTIONS = {"aim", "shoot", "swing"}
CUSTOM_SHAPES = {"box", "cyl", "sph", "ico", "cone", "gable", "dia"}
CUSTOM_MATS = {"matte", "shiny", "clay", "soft", "glow", "seng", "tikar", "kotak", "kayu", "beton", "goni", "cat", "aspal"}
CUSTOM_FIELDS = {"arm", "arms", "arml", "armls", "y", "x", "roll", "pitch", "yaw", "sq", "eye", "mouth", "bY", "bT", "eyeOpen", "lean"}
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,29}$")


def _vec3(value, low, high):
    return isinstance(value, list) and len(value) == 3 and all(_number(v) and low <= v <= high for v in value)


def validate_adaptation(data, errors):
    """benda_baru (properti dari bentuk dasar) dan gerak_baru (kunci waktu) khusus VIP."""
    benda, gerak = data.get("benda_baru"), data.get("gerak_baru")
    if benda is None and gerak is None:
        return
    if cowok.edition() != "vip":
        errors.append("'benda_baru' dan 'gerak_baru' adalah fitur Animasi Rebox VIP.")
        return
    taken = set(PROPS) | set(cowok.VIP_ALL_PROPS) | CHAR_ACTIONS | VIP_ACTIONS | PROP_ACTIONS
    if benda is not None:
        if not isinstance(benda, dict):
            errors.append("'benda_baru' harus objek {nama: {\"bagian\": [...]}}.")
        else:
            for name, spec in benda.items():
                if not NAME_RE.match(str(name)) or name in taken:
                    errors.append(f"benda_baru.{name}: nama harus huruf kecil/angka/_ (2-30 karakter) dan tidak sama dengan benda atau aksi bawaan.")
                    continue
                parts = spec.get("bagian") if isinstance(spec, dict) else None
                if not isinstance(parts, list) or not 1 <= len(parts) <= 250:
                    errors.append(f"benda_baru.{name}.bagian harus daftar 1 sampai 250 bagian.")
                    continue
                for i, part in enumerate(parts):
                    where = f"benda_baru.{name}.bagian[{i}]"
                    if not isinstance(part, dict) or part.get("bentuk") not in CUSTOM_SHAPES:
                        errors.append(f"{where}.bentuk harus salah satu dari: {', '.join(sorted(CUSTOM_SHAPES))}.")
                        continue
                    if not _vec3(part.get("pos"), -20, 20):
                        errors.append(f"{where}.pos harus [x, y, z] angka -20 sampai 20 (y = tinggi tengah bagian, meter).")
                    if not _vec3(part.get("ukuran"), 0.0001, 20):
                        errors.append(f"{where}.ukuran harus [sx, sy, sz] setengah-ukuran positif (maks 20).")
                    if not _color(part.get("warna")):
                        errors.append(f"{where}.warna harus hex seperti '#8a6a3a'.")
                    if part.get("bahan", "matte") not in CUSTOM_MATS:
                        errors.append(f"{where}.bahan harus salah satu dari: {', '.join(sorted(CUSTOM_MATS))}.")
                    if "rot" in part and not _vec3(part["rot"], -7, 7):
                        errors.append(f"{where}.rot harus [rx, ry, rz] dalam radian.")
                    extra = set(part) - {"bentuk", "pos", "ukuran", "warna", "bahan", "rot"}
                    if extra:
                        errors.append(f"{where}: field tidak dikenal {sorted(extra)}.")
    if gerak is not None:
        if not isinstance(gerak, dict):
            errors.append("'gerak_baru' harus objek {nama: {\"dur\": detik, \"kunci\": {...}}}.")
        else:
            for name, spec in gerak.items():
                if not NAME_RE.match(str(name)) or name in taken or (isinstance(benda, dict) and name in benda):
                    errors.append(f"gerak_baru.{name}: nama harus huruf kecil/angka/_ (2-30 karakter) dan tidak sama dengan benda atau aksi bawaan.")
                    continue
                if not isinstance(spec, dict) or not (_number(spec.get("dur")) and 0.2 <= spec["dur"] <= 8):
                    errors.append(f"gerak_baru.{name}.dur harus 0,2 sampai 8 detik.")
                    continue
                tracks = spec.get("kunci")
                if not isinstance(tracks, dict) or not tracks:
                    errors.append(f"gerak_baru.{name}.kunci harus objek berisi minimal satu bidang gerak.")
                    continue
                for field, keys in tracks.items():
                    where = f"gerak_baru.{name}.kunci.{field}"
                    if field not in CUSTOM_FIELDS:
                        errors.append(f"{where}: bidang tidak dikenal. Pilih: {', '.join(sorted(CUSTOM_FIELDS))}.")
                        continue
                    ok = isinstance(keys, list) and 2 <= len(keys) <= 16 and all(isinstance(k, list) and len(k) == 2 and _number(k[0]) and _number(k[1]) and abs(k[1]) <= 6 for k in keys)
                    if not ok:
                        errors.append(f"{where} harus daftar 2 sampai 16 pasangan [waktu 0-1, nilai].")
                    elif any(not 0 <= k[0] <= 1 for k in keys) or any(keys[i][0] >= keys[i + 1][0] for i in range(len(keys) - 1)):
                        errors.append(f"{where}: waktu harus naik dan berada di 0 sampai 1.")
PROP_ACTIONS = {"to", "arc", "spin", "stop", "bob", "pop", "hide", "show", "shake", "grow"}
FACES = {"neutral", "happy", "sad", "angry", "shock", "sleepy", "love", "smug", "evil"}
SFX = {"jump", "land", "pop", "bonk", "whoosh", "shock", "ding", "confetti", "tembak", "kejut", "guntur", "derit"}
FX = {"confetti", "sparkle", "puff"}
ID_RE = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _id(value: Any) -> bool:
    return isinstance(value, str) and bool(ID_RE.fullmatch(value))


def _color(value: Any) -> bool:
    return isinstance(value, str) and bool(HEX_RE.fullmatch(value))


def _camera(value: str, known: set[str], where: str, errors: list[str]) -> None:
    parts = value.split()
    if not parts:
        errors.append(f"{where}: kamera tidak boleh kosong.")
        return
    mode = parts[0]
    if mode in VIP_CAMERAS and cowok.edition() != "vip":
        errors.append(f"{where}: kamera '{mode}' adalah fitur Animasi Rebox VIP.")
        return
    if mode not in CAMERAS and mode not in VIP_CAMERAS:
        errors.append(f"{where}: kamera '{mode}' tidak dikenal. Pilih: {', '.join(sorted(CAMERAS))}.")
        return
    args = [part for part in parts[1:] if not part.startswith("+")]
    modifiers = [part[1:] for part in parts[1:] if part.startswith("+")]
    for modifier in modifiers:
        if modifier not in CAMERA_MODIFIERS:
            errors.append(f"{where}: modifier kamera '+{modifier}' tidak dikenal.")
    expected = {"wide": 0, "top": 0, "med": 1, "close": 1, "low": 1, "follow": 1, "two": 2, "over": 2, "pov": 1}[mode]
    if len(args) != expected:
        errors.append(f"{where}: kamera '{mode}' memerlukan {expected} target; ditemukan {len(args)}.")
    for target in args:
        if target not in known:
            errors.append(f"{where}: target kamera '{target}' tidak ada di cast/props.")


def validate_story(data: Any) -> list[str]:
    """Return a list of validation errors (empty means valid)."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["Akar story harus berupa objek JSON."]
    cowok.normalize_cast(data)
    pustaka.expand(data)

    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("'title' wajib berupa teks yang tidak kosong.")

    env = data.get("env", "day")
    if not isinstance(env, str) or env not in ENVIRONMENTS:
        errors.append(f"'env' harus salah satu dari: {', '.join(sorted(ENVIRONMENTS))}.")
    elif env in VIP_ENVS and cowok.edition() != "vip":
        errors.append(f"env '{env}' adalah fitur Animasi Rebox VIP.")
    for field in ("cuaca", "suasana", "bulan"):
        if field in data and cowok.edition() != "vip":
            errors.append(f"'{field}' adalah fitur Animasi Rebox VIP.")
    validate_adaptation(data, errors)
    if "ss" in data:
        if cowok.edition() != "vip":
            errors.append("'ss' (supersampling) hanya tersedia di Animasi Rebox VIP.")
        elif not (isinstance(data["ss"], (int, float)) and not isinstance(data["ss"], bool) and 1 <= data["ss"] <= 2):
            errors.append("'ss' harus angka 1 sampai 2 (bawaan 1 = mati; 1.5 jauh lebih tajam tapi render sekitar 3-5 kali lebih lama).")
    if "blur" in data:
        blur = data["blur"]
        if cowok.edition() != "vip":
            errors.append("'blur' adalah fitur Animasi Rebox VIP.")
        elif blur is not False and not (isinstance(blur, int) and not isinstance(blur, bool) and 1 <= blur <= 4):
            errors.append("'blur' harus false atau bilangan bulat 1 sampai 4 (jumlah sampel gerak halus).")
    cuaca = data.get("cuaca")
    if cuaca is not None and cowok.edition() == "vip":
        if not isinstance(cuaca, dict) or cuaca.get("jenis") not in WEATHER or not all(k in {"jenis", "kuat"} for k in cuaca) or ("kuat" in cuaca and not (_number(cuaca["kuat"]) and 0 <= cuaca["kuat"] <= 1)):
            errors.append("'cuaca' harus {\"jenis\": \"hujan|salju|kabut\", \"kuat\": 0-1}.")
    suasana = data.get("suasana")
    if suasana is not None and cowok.edition() == "vip":
        if not isinstance(suasana, dict) or not all(k in {"hujan", "angin", "jantung"} and _number(v) and 0 <= v <= 1 for k, v in suasana.items()):
            errors.append("'suasana' harus objek dengan hujan/angin/jantung berisi angka 0 sampai 1.")
    bulan = data.get("bulan")
    if bulan is not None and cowok.edition() == "vip":
        if not (isinstance(bulan, list) and len(bulan) == 3 and all(_number(v) for v in bulan)):
            errors.append("'bulan' harus arah [x, y, z] berisi tiga angka.")
    if "music" in data and not isinstance(data["music"], bool):
        errors.append("'music' harus true atau false.")
    if "look" in data or "cahaya" in data:
        if cowok.edition() != "vip":
            errors.append("'look' dan 'cahaya' adalah fitur Animasi Rebox VIP.")
        else:
            import look as rebox_look
            errors.extend(rebox_look.validate(data.get("look"), data.get("cahaya")))
    mood = data.get("mood", "fun")
    if not isinstance(mood, str) or mood not in MOODS:
        errors.append(f"'mood' harus salah satu dari: {', '.join(sorted(MOODS))}.")
    caption_style = data.get("caption_style", "classic")
    allowed_caps = {"classic", "mascot"} | ({"sinema"} if cowok.edition() == "vip" else set())
    if not isinstance(caption_style, str) or caption_style not in allowed_caps:
        errors.append("'caption_style' harus 'classic' atau 'mascot'" + (" atau 'sinema'." if cowok.edition() == "vip" else "."))
    if "font" in data and (not isinstance(data["font"], str) or not data["font"].strip() or "," in data["font"]):
        errors.append("'font' harus nama font teks yang tidak kosong dan tanpa koma.")

    fps = data.get("fps", 30)
    if not isinstance(fps, int) or isinstance(fps, bool) or not 12 <= fps <= 60:
        errors.append("'fps' harus bilangan bulat antara 12 dan 60.")

    cast = data.get("cast")
    if not isinstance(cast, dict) or not cast:
        errors.append("'cast' wajib berupa objek dengan minimal satu karakter.")
        cast = {}
    for name, character in cast.items():
        if not _id(name):
            errors.append(f"Nama karakter '{name}' harus berupa ID huruf kecil (a-z, 0-9, _ atau -), diawali huruf.")
        if not isinstance(character, dict):
            errors.append(f"cast.{name} harus berupa objek.")
            continue
        if "hc" in character and not _color(character["hc"]):
            errors.append(f"cast.{name}.hc harus warna hex seperti '#ffd54a'.")
        if "hat" in character and (not isinstance(character["hat"], str) or character["hat"] not in HATS):
            errors.append(f"cast.{name}.hat tidak dikenal. Pilih: {', '.join(sorted(HATS))}.")
        if "face" in character and (not isinstance(character["face"], str) or character["face"] not in FACES):
            errors.append(f"cast.{name}.face tidak dikenal. Pilih: {', '.join(sorted(FACES))}.")
        errors.extend(cowok.validate_cast_entry(name, character))
        at = character.get("at", [0, 0])
        if not isinstance(at, list) or len(at) != 2 or not all(_number(v) for v in at):
            errors.append(f"cast.{name}.at harus [x, z] berisi dua angka.")
        if "s" in character and (not _number(character["s"]) or character["s"] <= 0):
            errors.append(f"cast.{name}.s harus angka lebih besar dari 0.")

    props = data.get("props", {})
    if not isinstance(props, dict):
        errors.append("'props' harus berupa objek JSON.")
        props = {}
    for name, prop in props.items():
        if not _id(name):
            errors.append(f"Nama properti '{name}' harus berupa ID huruf kecil (a-z, 0-9, _ atau -), diawali huruf.")
        if not isinstance(prop, dict):
            errors.append(f"props.{name} harus berupa objek.")
            continue
        kind = prop.get("k", "ball")
        if isinstance(kind, str) and kind in cowok.VIP_ALL_PROPS and cowok.edition() != "vip":
            errors.append(f"props.{name}.k='{kind}' adalah fitur Animasi Rebox VIP (senjata dan robot).")
            continue
        if not isinstance(kind, str) or (kind not in PROPS and not (cowok.edition() == "vip" and (kind in cowok.VIP_ALL_PROPS or (isinstance(data.get("benda_baru"), dict) and kind in data["benda_baru"])))):
            errors.append(f"props.{name}.k='{kind}' tidak dikenal. Pilih: {', '.join(sorted(PROPS))}.")
        at = prop.get("at", [0, 0])
        if not isinstance(at, list) or len(at) not in (2, 3) or not all(_number(v) for v in at):
            errors.append(f"props.{name}.at harus [x, z] atau [x, y, z] berisi angka.")
        if "c" in prop and not _color(prop["c"]):
            errors.append(f"props.{name}.c harus warna hex seperti '#ffd23f'.")
        if "s" in prop and (not _number(prop["s"]) or prop["s"] <= 0):
            errors.append(f"props.{name}.s harus angka lebih besar dari 0.")

    narrator = data.get("narrator")
    if narrator is not None and (not isinstance(narrator, str) or narrator not in cast):
        errors.append("'narrator' harus memakai nama karakter yang ada di 'cast'.")

    voices = data.get("voices", {})
    if not isinstance(voices, dict):
        errors.append("'voices' harus berupa objek seperti {\"bobi\": \"gadis\"}.")
        voices = {}
    valid_voice = lambda v: isinstance(v, str) and (v in {"ardi", "gadis"} or (v.startswith("eleven:") and bool(v.split(":", 1)[1].strip())) or (v.endswith("Neural") and bool(v.strip())))
    if "voice" in data and not valid_voice(data["voice"]):
        errors.append("'voice' harus 'ardi', 'gadis', 'eleven:<voice_id>', atau nama suara Neural.")
    for speaker, voice in voices.items():
        if speaker != "_" and speaker not in cast:
            errors.append(f"'voices.{speaker}' merujuk karakter yang tidak ada di cast.")
        if not valid_voice(voice):
            errors.append(f"'voices.{speaker}' harus nama voice yang didukung.")

    rate = data.get("rate", "+4%")
    if not isinstance(rate, str) or not re.fullmatch(r"[+-]\d{1,3}%", rate):
        errors.append("'rate' harus format seperti '+4%' atau '-5%'.")
    pitch = data.get("pitch", "+0Hz")
    if not isinstance(pitch, str) or not re.fullmatch(r"[+-]\d{1,4}Hz", pitch):
        errors.append("'pitch' harus format seperti '+0Hz' atau '-5Hz'.")

    # make.py resolves a subject as a character first, so a prop with the same
    # name would be silently unreachable from "do" actions.
    for name in sorted(set(cast) & set(props)):
        errors.append(f"Nama '{name}' dipakai oleh karakter (cast) dan properti (props); gunakan nama berbeda.")

    known = set(cast) | set(props)
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        errors.append("'shots' wajib berupa daftar dengan minimal satu shot.")
        return errors
    if len(shots) > 120:
        errors.append("Jumlah shot maksimal 120 agar proses render tetap terkelola.")

    has_speech = False
    estimated_duration = 1.5  # opening lead + closing hold
    for index, shot in enumerate(shots, 1):
        where = f"shots[{index - 1}]"
        if not isinstance(shot, dict):
            errors.append(f"{where} harus berupa objek.")
            continue
        say = shot.get("say")
        if say is not None:
            if not isinstance(say, str) or not say.strip():
                errors.append(f"{where}.say harus teks yang tidak kosong jika diisi.")
            else:
                has_speech = True
        speaker = shot.get("who")
        if speaker is not None and (not isinstance(speaker, str) or speaker not in cast):
            errors.append(f"{where}.who='{speaker}' tidak ada di cast.")
        if "cam" in shot:
            if not isinstance(shot["cam"], str):
                errors.append(f"{where}.cam harus berupa teks kamera.")
            else:
                _camera(shot["cam"], known, f"{where}.cam", errors)
        if "dur" in shot and (not _number(shot["dur"]) or shot["dur"] < 0):
            errors.append(f"{where}.dur harus angka nol atau lebih.")
        specified = shot.get("dur", 2.0 if not say else 0.0)
        speech_estimate = (len(say.strip()) / 12.5 + 0.42) if isinstance(say, str) and say.strip() else 0.0
        if _number(specified) and specified >= 0:
            estimated_duration += max(float(specified), speech_estimate)

        actions = shot.get("do", [])
        if not isinstance(actions, list):
            errors.append(f"{where}.do harus berupa daftar teks aksi.")
            continue
        for action_index, action in enumerate(actions, 1):
            action_where = f"{where}.do[{action_index - 1}]"
            if not isinstance(action, str) or not action.strip():
                errors.append(f"{action_where} harus teks aksi yang tidak kosong.")
                continue
            parts = action.split()
            parts = [part for part in parts if not part.startswith("@")]
            if len(parts) < 2:
                errors.append(f"{action_where} tidak lengkap. Contoh: 'bobi jump' atau 'fx confetti bobi'.")
                continue
            subject, verb, *args = parts
            if subject == "cam":
                _camera(" ".join([verb, *args]), known, action_where, errors)
            elif subject == "sfx":
                if verb not in SFX:
                    errors.append(f"{action_where}: SFX '{verb}' tidak dikenal.")
                if len(args) > 1 or (args and not _is_numeric_token(args[0])):
                    errors.append(f"{action_where}: volume SFX opsional harus satu angka.")
            elif subject == "fx":
                if verb in VIP_FX:
                    if cowok.edition() != "vip":
                        errors.append(f"{action_where}: efek '{verb}' adalah fitur Animasi Rebox VIP.")
                    continue
                if verb not in FX:
                    errors.append(f"{action_where}: efek '{verb}' tidak dikenal.")
                if not args:
                    errors.append(f"{action_where}: efek '{verb}' memerlukan target karakter/properti.")
                elif len(args) == 1 and args[0] not in known:
                    errors.append(f"{action_where}: target efek '{args[0]}' tidak ada di cast/props.")
                elif len(args) == 2 and not all(_is_numeric_token(token) for token in args):
                    errors.append(f"{action_where}: posisi efek harus target, atau dua koordinat angka (x z).")
                elif len(args) > 2:
                    errors.append(f"{action_where}: target efek cukup satu nama atau dua angka koordinat.")
            elif subject in cast:
                if verb in VIP_ACTIONS and cowok.edition() != "vip":
                    errors.append(f"{action_where}: aksi '{verb}' adalah fitur Animasi Rebox VIP.")
                    continue
                if verb not in CHAR_ACTIONS and verb not in VIP_ACTIONS and not (cowok.edition() == "vip" and isinstance(data.get("gerak_baru"), dict) and verb in data["gerak_baru"]):
                    errors.append(f"{action_where}: aksi karakter '{verb}' tidak dikenal.")
                    continue
                if verb == "face" and (len(args) != 1 or args[0] not in FACES):
                    errors.append(f"{action_where}: face memerlukan satu ekspresi: {', '.join(sorted(FACES))}.")
                if verb == "hold" and (len(args) != 1 or args[0] not in props):
                    errors.append(f"{action_where}: hold memerlukan satu properti yang terdaftar.")
                if verb in {"go", "run"}:
                    if len(args) not in (2, 3) or not all(_is_numeric_token(token) for token in args[:2]) or (len(args) == 3 and not _is_number_or_until(args[2])):
                        errors.append(f"{action_where}: {verb} memerlukan x z dan durasi opsional dalam angka/detik.")
                if verb == "jump" and (len(args) > 1 or (args and (not _is_numeric_token(args[0]) or float(args[0]) <= 0))):
                    errors.append(f"{action_where}: jump menerima tinggi positif opsional.")
                if verb == "hop" and (len(args) > 1 or (args and (not _is_numeric_token(args[0]) or not float(args[0]).is_integer() or float(args[0]) <= 0))):
                    errors.append(f"{action_where}: hop menerima jumlah loncatan bulat positif opsional.")
                if verb == "dance" and (len(args) > 1 or (args and (not _is_number_or_until(args[0]) or (not args[0].startswith("=") and float(args[0]) <= 0)))):
                    errors.append(f"{action_where}: dance menerima durasi positif opsional.")
                if verb in {"look", "point"}:
                    if verb == "look" and len(args) == 1 and args[0] in {"off", "cam"}:
                        pass
                    elif len(args) == 1 and args[0] in known:
                        pass
                    elif len(args) == 2 and all(_is_numeric_token(token) for token in args):
                        pass
                    else:
                        errors.append(f"{action_where}: {verb} memerlukan target yang ada atau koordinat x z.")
                no_argument_actions = {"wave", "nod", "shake", "shock", "laugh", "sad", "bonk", "fall", "up", "spin", "flip", "drop", "pop", "hide", "show", "sparkle", "say", "idle"}
                if verb in no_argument_actions and args:
                    errors.append(f"{action_where}: aksi {verb} tidak menerima argumen.")
            elif subject in props:
                if verb not in PROP_ACTIONS:
                    errors.append(f"{action_where}: aksi properti '{verb}' tidak dikenal.")
                    continue
                if verb == "to" and (len(args) not in (3, 4) or not all(_is_numeric_token(token) for token in args[:3]) or (len(args) == 4 and (not _is_numeric_token(args[3]) or float(args[3]) <= 0))):
                    errors.append(f"{action_where}: to memerlukan x y z dan durasi positif opsional.")
                if verb == "arc" and (len(args) not in (3, 4, 5) or not all(_is_numeric_token(token) for token in args[:3]) or (len(args) >= 4 and not _is_number_or_until(args[3])) or (len(args) == 5 and not _is_numeric_token(args[4]))):
                    errors.append(f"{action_where}: arc memerlukan x z tinggi, durasi opsional, dan y-akhir opsional.")
                if verb == "spin" and (len(args) > 1 or (args and not _is_numeric_token(args[0]))):
                    errors.append(f"{action_where}: spin menerima kecepatan angka opsional.")
                if verb == "grow" and (len(args) != 1 or not _is_numeric_token(args[0]) or float(args[0]) <= 0):
                    errors.append(f"{action_where}: grow memerlukan satu skala positif.")
                if verb in {"stop", "bob", "pop", "hide", "show", "shake"} and args:
                    errors.append(f"{action_where}: aksi properti {verb} tidak menerima argumen.")
            else:
                errors.append(f"{action_where}: subjek '{subject}' tidak dikenal; gunakan nama karakter/properti, 'cam', 'fx', atau 'sfx'.")

    if not has_speech:
        errors.append("Tambahkan setidaknya satu 'say' agar video memiliki narasi dan subtitle.")
    if estimated_duration > 120:
        errors.append(f"Durasi perkiraan {estimated_duration:.1f} detik melebihi batas maksimum 120 detik (2 menit).")
    return errors


def _is_numeric_token(value: str) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _is_number_or_until(value: str) -> bool:
    return _is_numeric_token(value) or (value.startswith("=") and bool(value[1:]))


def load_story(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as source:
        return json.load(source, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(f"Nilai JSON tidak valid: {value}")))


def main() -> int:
    parser = argparse.ArgumentParser(description="Validasi berkas story.json untuk Animasi 3D Pro.")
    parser.add_argument("story", help="jalur ke story.json")
    args = parser.parse_args()
    try:
        story = load_story(args.story)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Gagal membaca story JSON: {exc}", file=sys.stderr)
        return 2
    errors = validate_story(story)
    if errors:
        print("Story belum valid:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    print(f"Story valid: {story.get('title', 'Tanpa judul')} ({len(story['shots'])} shot).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
