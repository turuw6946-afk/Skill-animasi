#!/usr/bin/env python3
"""Turn one story JSON into a complete MP4 animation and its deliverables.

Example:
  python scripts/make.py examples/bobi-kue.json
  python scripts/make.py story.json --draft
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SKILL_ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from validate_story import load_story, validate_story  # noqa: E402
import cowok
import look as rebox_look  # noqa: E402


def parser_for_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Buat animasi 3D kartun, narasi, musik, subtitle, dan MP4 dari satu story JSON."
    )
    parser.add_argument("story", help="jalur story.json")
    parser.add_argument("--draft", action="store_true", help="draf 540x960 @24fps yang lebih cepat")
    parser.add_argument("--landscape", action="store_true", help="render 1920x1080 alih-alih vertikal")
    parser.add_argument("--out", default="out", help="folder keluaran (default: out)")
    parser.add_argument("--no-clean", action="store_true", help="lewati MP4 alternatif tanpa subtitle")
    parser.add_argument("--renderer", choices=("auto", "blender", "webgl"), default="auto", help="auto: Blender HD jika terpasang, selain itu WebGL")
    parser.add_argument(
        "--provider",
        choices=("auto", "edge", "eleven", "espeak", "silent"),
        default="auto",
        help="provider suara (default: auto: edge -> espeak -> silent)",
    )
    parser.add_argument("--crf", type=int, default=18, help="kualitas H.264 0-51; nilai lebih kecil lebih tinggi")
    parser.add_argument("--min", dest="minimum", type=float, default=20, help="batas bawah durasi untuk peringatan (detik)")
    parser.add_argument("--max", dest="maximum", type=float, default=120, help="batas atas durasi untuk peringatan (detik); hard limit tetap 120")
    parser.add_argument("--strict-duration", action="store_true", help="hentikan render jika durasi di luar --min/--max")
    parser.add_argument("--force-tts", action="store_true", help="buat ulang semua suara dan abaikan cache TTS")
    parser.add_argument("--skip-doctor", action="store_true", help="lewati pemeriksaan awal Blender atau WebGL")
    return parser


def slugify(title: str) -> str:
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")
    return slug or "animasi-3d"


_AUTO_RATE_STEPS = (0, 3, -3, 6, -6)
_AUTO_PITCH_STEPS = (0, 8, -8, 16, -16)


def _voice_alias(voice: str) -> str | None:
    if voice in {"ardi", "id-ID-ArdiNeural"}:
        return "ardi"
    if voice in {"gadis", "id-ID-GadisNeural"}:
        return "gadis"
    return None


def _shift_voice_setting(value: str, suffix: str, offset: int, minimum: int, maximum: int) -> str:
    match = re.fullmatch(rf"([+-])(\d+){re.escape(suffix)}", value)
    if not match or offset == 0:
        return value
    base = int(match.group(1) + match.group(2))
    shifted = max(minimum, min(maximum, base + offset))
    return f"{shifted:+d}{suffix}"


def build_voice_profiles(
    cast: dict[str, Any],
    voices: dict[str, str],
    default_voice: str = "ardi",
    rate: str = "+4%",
    pitch: str = "+0Hz",
    provider: str = "auto",
) -> dict[str, dict[str, str]]:
    """Resolve a stable, distinct TTS profile for every named character.

    ``voices`` explicitly overrides automatic assignment without changing the
    story-wide rate/pitch. The top-level voice seeds automatic assignment. Forced
    ElevenLabs uses supplied IDs as-is; unique IDs must be configured per speaker.
    """
    configured = voices if isinstance(voices, dict) else {}
    default_voice = configured.get("_", default_voice)
    if provider == "eleven":
        return {
            name: {"voice": configured.get(name, default_voice), "rate": rate, "pitch": pitch}
            for name in cast
        }

    first_voice = default_voice
    first_alias = _voice_alias(first_voice) or "ardi"
    second_voice = "gadis" if first_alias == "ardi" else "ardi"
    def profile_key(profile: dict[str, str]) -> tuple[str, str, str]:
        # Treat an alias and its full Edge Neural name as the same voice.
        voice = profile["voice"]
        return (_voice_alias(voice) or voice, profile["rate"], profile["pitch"])

    profiles: dict[str, dict[str, str]] = {}
    used_profiles: set[tuple[str, str, str]] = set()
    for name in cast:
        if name in configured:
            profile = {"voice": configured[name], "rate": rate, "pitch": pitch}
            profiles[name] = profile
            used_profiles.add(profile_key(profile))

    style_count = len(_AUTO_RATE_STEPS) * len(_AUTO_PITCH_STEPS)
    for index, name in enumerate(cast):
        if name in profiles:
            continue
        base_voice = first_voice if index % 2 == 0 else second_voice
        start_variant = index // 2
        profile = None
        for attempt in range(style_count):
            variant = (start_variant + attempt) % style_count
            rate_offset = _AUTO_RATE_STEPS[(variant // len(_AUTO_PITCH_STEPS)) % len(_AUTO_RATE_STEPS)]
            pitch_offset = _AUTO_PITCH_STEPS[variant % len(_AUTO_PITCH_STEPS)]
            candidate = {
                "voice": base_voice,
                "rate": _shift_voice_setting(rate, "%", rate_offset, -99, 99),
                "pitch": _shift_voice_setting(pitch, "Hz", pitch_offset, -1000, 1000),
            }
            if profile_key(candidate) not in used_profiles:
                profile = candidate
                break
        if profile is None:
            profile = candidate
        profiles[name] = profile
        used_profiles.add(profile_key(profile))
    return profiles


def require_commands(commands: list[str]) -> None:
    missing = [command for command in commands if not shutil.which(command)]
    if missing:
        names = ", ".join(missing)
        raise RuntimeError(f"Perintah wajib belum tersedia: {names}. Lihat README.md untuk langkah instalasi.")


def check_ffmpeg_features() -> None:
    try:
        encoder_result = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], check=True, text=True, capture_output=True)
        filter_result = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], check=True, text=True, capture_output=True)
        encoders = encoder_result.stdout + encoder_result.stderr
        filters = filter_result.stdout + filter_result.stderr
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"Tidak dapat memeriksa fitur FFmpeg: {exc.stderr.strip()}") from exc
    if "libx264" not in encoders:
        raise RuntimeError("FFmpeg harus memiliki encoder libx264. Pasang build FFmpeg lengkap.")
    if not re.search(r"\bass\b", filters):
        raise RuntimeError("FFmpeg harus dibangun dengan filter subtitle ass/libass.")


def run_checked(command: list[str], *, cwd: Path | None = None) -> None:
    try:
        subprocess.run(command, cwd=str(cwd) if cwd else None, check=True)
    except FileNotFoundError as exc:
        raise RuntimeError(f"Program tidak ditemukan: {command[0]}. Periksa dependensi pada README.md.") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"Perintah gagal (kode {exc.returncode}): {' '.join(command)}") from exc


def normalize_word(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    return re.sub(r"[^\w]", "", value, flags=re.UNICODE)


def timestamp(seconds: float, separator: str = ",") -> str:
    milliseconds = max(0, int(round(seconds * 1000)))
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    whole_seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02}{separator}{milliseconds:03}"


def escape_ass_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")


def filter_path(value: str | Path) -> str:
    """Escape a filename for an FFmpeg libavfilter option string."""
    result = Path(value).resolve().as_posix()
    for char in ("\\", "'", ":", ",", "[", "]"):
        result = result.replace(char, "\\" + char)
    return "'" + result + "'"


def blender_binary() -> str | None:
    configured = os.environ.get("BLENDER_PATH")
    if configured and Path(configured).is_file():
        return configured
    return shutil.which("blender")


def run_blender(command: list[str]) -> None:
    try:
        result = subprocess.run(command, text=True, capture_output=True)
    except FileNotFoundError as exc:
        raise RuntimeError("Blender tidak ditemukan. Pasang Blender Desktop atau set BLENDER_PATH.") from exc
    if result.returncode:
        log = (result.stdout + "\n" + result.stderr).strip().splitlines()
        details = "\n".join(log[-24:])
        raise RuntimeError(f"Blender gagal (kode {result.returncode}). Log terakhir:\n{details}")
    # Blender emits one status line per frame; keep it out of the chat context.
    print("Blender merender frame HD (log rinci disembunyikan agar hemat keluaran).")


def blender_sfx(events: list[dict[str, Any]], duration: float) -> list[dict[str, Any]]:
    """Create light, deterministic SFX cues without launching a second renderer."""
    cues: list[dict[str, Any]] = []

    def add(time: float, kind: str, volume: float = 1.0) -> None:
        if kind in {"jump", "land", "pop", "bonk", "whoosh", "shock", "ding", "confetti", "tembak", "kejut", "guntur", "derit"} and 0 <= time < duration:
            cues.append({"t": round(time, 3), "k": kind, "v": max(0.0, min(2.0, volume))})

    for event in events:
        time = float(event.get("t", 0))
        who = event.get("who")
        verb = event.get("v")
        args = event.get("a", [])
        if who == "sfx" and args:
            add(time, str(args[0]), float(args[1]) if len(args) > 1 else 1.0)
        elif who == "fx" and args:
            if args[0] == "confetti":
                add(time, "confetti", 0.9)
            elif args[0] == "sparkle":
                add(time, "ding", 0.8)
            elif args[0] == "kejut":
                add(time, "kejut", 1.0)
            elif args[0] == "kilat":
                add(time + 0.35, "guntur", 0.9)
        elif who and verb == "jump":
            height = float(args[0]) if args else 1.1
            airtime = 2 * (2 * height / 24) ** 0.5
            add(time + 0.14, "jump", 0.9)
            add(time + 0.14 + airtime, "land", 0.8)
        elif who and verb == "hop":
            count = max(1, int(float(args[0])) if args else 3)
            for index in range(count):
                add(time + index * 0.5 + 0.06, "jump", 0.65)
                add(time + index * 0.5 + 0.46, "land", 0.55)
        elif who and verb in {"spin", "flip"}:
            add(time, "whoosh", 0.75)
        elif who and verb in {"bonk", "fall"}:
            add(time, "bonk", 0.8)
        elif who and verb == "shock":
            add(time, "shock", 0.8)
        elif who and verb == "pop":
            add(time, "pop", 0.75)
        elif who and verb == "sparkle":
            add(time, "ding", 0.8)
        elif who and verb == "arc":
            add(time, "whoosh", 0.65)
            arc_duration = float(args[3]) if len(args) > 3 else 1.0
            add(time + arc_duration, "land", 0.65)
    return sorted(cues, key=lambda cue: cue["t"])


def mux_blender_frames(frames_dir: Path, audio_path: Path, ass_path: Path, output: Path, clean: Path | None, fps: int, crf: int) -> None:
    sequence = frames_dir / "frame_%04d.jpg"
    args = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-framerate", str(fps), "-start_number", "1", "-i", str(sequence),
        "-i", str(audio_path),
    ]
    video = ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p", "-profile:v", "high", "-r", str(fps), "-movflags", "+faststart"]
    sound = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-af", "alimiter=limit=0.84:level=disabled" if os.environ.get("REBOX_AUDIO_DONE") else "loudnorm=I=-14:TP=-1.5:LRA=9"]
    if clean:
        font_dir = Path(os.environ.get("FONTS_DIR", "/usr/share/fonts"))
        if os.name == "nt":
            font_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        elif sys.platform == "darwin":
            font_dir = Path("/System/Library/Fonts")
        ass_filter = f"ass=filename={filter_path(ass_path)}"
        if font_dir.exists():
            ass_filter += f":fontsdir={filter_path(font_dir)}"
        look_vf = os.environ.get("REBOX_LOOK_VF", "")
        pre = f"{look_vf}," if look_vf else ""
        args.extend(["-filter_complex", f"[0:v]{pre}split=2[captioned_in][plain];[captioned_in]{ass_filter}[captioned]"])
        for video_map, destination in (("[captioned]", output), ("[plain]", clean)):
            args.extend(["-map", video_map, "-map", "1:a:0", *video, *sound, "-shortest", str(destination)])
    else:
        ass_filter = f"ass=filename={filter_path(ass_path)}"
        look_vf = os.environ.get("REBOX_LOOK_VF", "")
        args.extend(["-vf", f"{look_vf},{ass_filter}" if look_vf else ass_filter, "-map", "0:v:0", "-map", "1:a:0", *video, *sound, "-shortest", str(output)])
    run_checked(args)


def write_captions(output_dir: Path, title: str, story: dict[str, Any], timeline: list[dict[str, Any]], width: int, height: int) -> tuple[Path, Path, Path]:
    words: list[tuple[float, float, str, int]] = []
    for shot in timeline:
        result = shot["tts"]
        if not result:
            continue
        for word in result["words"]:
            words.append(
                (
                    shot["t0"] + shot["lead"] + float(word["t0"]),
                    shot["t0"] + shot["lead"] + float(word["t1"]),
                    str(word["w"]),
                    shot["i"],
                )
            )

    chunks: list[list[tuple[float, float, str, int]]] = []
    current: list[tuple[float, float, str, int]] = []
    for word in words:
        current.append(word)
        visible = " ".join(item[2] for item in current)
        if len(current) >= 4 or re.search(r"[.!?,;:]$", word[2]) or (len(visible) > 26 and len(current) >= 2):
            chunks.append(current)
            current = []
    if current:
        chunks.append(current)

    srt_path = output_dir / "captions.srt"
    with srt_path.open("w", encoding="utf-8") as target:
        for number, chunk in enumerate(chunks, 1):
            start = max(0.0, chunk[0][0])
            end = max(start + 0.12, chunk[-1][1] + 0.15)
            text = " ".join(item[2] for item in chunk)
            target.write(f"{number}\n{timestamp(start)} --> {timestamp(end)}\n{text}\n\n")

    script_path = output_dir / "naskah.txt"
    with script_path.open("w", encoding="utf-8") as target:
        target.write(f"{title.strip()}\n\n")
        for shot in timeline:
            say = shot["source"].get("say")
            if say:
                speaker = shot["speaker"]
                label = f"{speaker}: " if shot["source"].get("who") else ""
                target.write(f"[{timestamp(shot['t0'] + shot['lead'], '.')[:-4]}] {label}{say}\n")

    caption_style = story.get("caption_style", "classic")
    mascot_style = caption_style == "mascot"
    cine_style = caption_style == "sinema" and cowok.edition() == "vip"
    font_size = int(height * ((0.05 if mascot_style else 0.037) if height > width else (0.075 if mascot_style else 0.06)))
    margin_v = int(height * (0.27 if height > width else 0.1))
    font_name = str(story.get("font", "Impact" if mascot_style else ("DejaVu Serif" if cine_style else "Arial"))).replace(",", "")
    outline = max(5, font_size // 7) if mascot_style else max(4, font_size // 11)
    shadow = max(3, font_size // 18) if mascot_style else max(2, font_size // 25)
    ass = (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {width}\nPlayResY: {height}\n"
        "[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
        f"Style: D,{font_name},{font_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,{outline},{shadow},2,40,40,{margin_v},1\n"
        + (f"Style: Tag,Arial,{max(16, int(font_size * 0.48))},&H00000000,&H00000000,&H00FFFFFF,&H00FFFFFF,1,0,0,0,100,100,0,0,3,2,0,2,40,40,0,1\n" if mascot_style else "")
        + "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )
    for chunk in chunks:
        if cine_style:      # gaya film: satu baris utuh, huruf biasa, tanpa sorotan kata, muncul/hilang halus
            line = " ".join(escape_ass_text(item[2]) for item in chunk)
            line = line[:1].upper() + line[1:]
            ass += f"Dialogue: 0,{timestamp(chunk[0][0], '.')[:-1]},{timestamp(chunk[-1][1] + 0.3, '.')[:-1]},D,,0,0,0,,{{\\fad(150,250)}}{line}\n"
            continue
        for index, word in enumerate(chunk):
            end = chunk[index + 1][0] if index + 1 < len(chunk) else word[1] + 0.25
            displayed = [escape_ass_text(item[2]).upper() for item in chunk]
            if not mascot_style:
                displayed[index] = r"{\c&H4DE1FF&\fscx112\fscy112}" + displayed[index] + r"{\r}"
            text = " ".join(displayed)
            speaker = timeline[chunk[0][3]]["source"].get("who")
            if mascot_style and speaker:
                text = "{\\rTag\\an2}" + escape_ass_text(str(speaker)).upper() + "{\\rD\\an2}\\N" + text
            ass += f"Dialogue: 0,{timestamp(word[0], '.')[:-1]},{timestamp(max(word[0] + 0.04, end), '.')[:-1]},D,,0,0,0,,{text}\n"
    ass_path = output_dir / "captions.ass"
    ass_path.write_text(ass, encoding="utf-8")
    return srt_path, script_path, ass_path


def probe_video(path: Path, expected_width: int, expected_height: int) -> dict[str, Any]:
    command = [
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,codec_name,width,height,r_frame_rate,duration:format=duration,size",
        "-of", "json", str(path),
    ]
    try:
        result = subprocess.run(command, check=True, text=True, capture_output=True)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"ffprobe gagal memeriksa MP4: {exc.stderr.strip()}") from exc
    payload = json.loads(result.stdout)
    streams = payload.get("streams", [])
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    if not video or video.get("codec_name") != "h264":
        raise RuntimeError("QC gagal: aliran video H.264 tidak ditemukan.")
    if (video.get("width"), video.get("height")) != (expected_width, expected_height):
        raise RuntimeError(f"QC gagal: dimensi video {video.get('width')}x{video.get('height')} tidak sesuai target.")
    if not audio or audio.get("codec_name") != "aac":
        raise RuntimeError("QC gagal: aliran audio AAC tidak ditemukan di MP4.")
    return payload


def main() -> int:
    args = parser_for_cli().parse_args()
    story_path = Path(args.story).expanduser().resolve()
    try:
        story = load_story(story_path)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Gagal membaca story JSON: {exc}", file=sys.stderr)
        return 2
    errors = validate_story(story)
    if errors:
        print("Story belum valid:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 2
    if args.crf < 0 or args.crf > 51:
        print("Nilai --crf harus antara 0 dan 51.", file=sys.stderr)
        return 2
    if args.minimum < 0 or args.maximum <= args.minimum:
        print("Rentang --min/--max tidak valid.", file=sys.stderr)
        return 2

    width, height = (1920, 1080) if args.landscape else (1080, 1920)
    fps = 24 if args.draft else int(story.get("fps", 30))
    if args.draft:
        width //= 2
        height //= 2
    title = str(story.get("title", "Animasi 3D"))
    slug = slugify(title)
    output_dir = Path(args.out).expanduser().resolve() / slug
    output_dir.mkdir(parents=True, exist_ok=True)
    render_script = HERE / "render.mjs"
    blender_script = HERE / "blender_render.py"
    timeline_path = output_dir / "timeline.json"
    sfx_path = output_dir / "sfx.json"
    blender_path = blender_binary()
    has_cowok = cowok.uses_cowok(story["cast"])
    # Model cowok (wajah berkedip + mulut bicara) hanya ada di renderer WebGL.
    renderer = args.renderer if args.renderer != "auto" else ("blender" if blender_path and not has_cowok else "webgl")
    if has_cowok and renderer == "blender":
        print("GAGAL: model cowok belum didukung renderer Blender. Pakai --renderer webgl (default untuk cerita cowok).", file=sys.stderr)
        return 2
    print(f"== {title} | {width}x{height} @{fps} fps | renderer: {renderer}")

    try:
        required = ["ffmpeg", "ffprobe"] + (["node"] if renderer == "webgl" else [])
        require_commands(required)
        if renderer == "blender" and not blender_path:
            raise RuntimeError("Blender tidak ditemukan. Pasang Blender atau set BLENDER_PATH, atau gunakan --renderer webgl.")
        check_ffmpeg_features()
        import numpy as np  # noqa: F401
        import audio
        import tts

        if not args.skip_doctor:
            if renderer == "blender":
                run_blender([blender_path, "--background", "--factory-startup", "--python", str(blender_script), "--", "--doctor"])
            else:
                print("Memeriksa Chromium/WebGL...")
                run_checked(["node", str(render_script), "--doctor"])

        default_voice = story.get("voice", "ardi")
        voice_map = {"_": default_voice, **story.get("voices", {})}
        voice_profiles = build_voice_profiles(
            story["cast"], story.get("voices", {}), default_voice,
            story.get("rate", "+4%"), story.get("pitch", "+0Hz"), args.provider,
        )
        narrator = story.get("narrator")
        shots: list[dict[str, Any]] = story["shots"]
        cursor = 0.3
        timeline: list[dict[str, Any]] = []
        for index, source in enumerate(shots):
            speaker = source.get("who") or (narrator if source.get("say") else None)
            profile = voice_profiles.get(speaker) if speaker else None
            voice = profile["voice"] if profile else (voice_map.get(speaker, voice_map["_"]) if speaker else voice_map["_"])
            voice_rate = profile["rate"] if profile else story.get("rate", "+4%")
            voice_pitch = profile["pitch"] if profile else story.get("pitch", "+0Hz")
            if source.get("say"):
                result = tts.synth(
                    source["say"], voice, str(output_dir / "tts"), fps,
                    voice_rate, voice_pitch,
                    None if args.provider == "auto" else args.provider,
                    force=args.force_tts,
                )
            else:
                result = None
            lead = 0.12 if result else 0.0
            voice_duration = float(result["dur"]) if result else 0.0
            minimum_length = lead + voice_duration + (0.3 if result else 0.0)
            default_length = 0.0 if result else 2.0
            length = max(minimum_length, float(source.get("dur", default_length)))
            if index == len(shots) - 1:
                length += 1.2
            timeline.append(
                {
                    "i": index,
                    "t0": cursor,
                    "len": length,
                    "lead": lead,
                    "tts": result,
                    "speaker": speaker,
                    "source": source,
                }
            )
            cursor += length
        total = cursor
        if total > 120:
            raise RuntimeError(f"Durasi render {total:.1f} detik melebihi batas maksimum 120 detik (2 menit). Kurangi dialog atau jumlah shot.")
        providers = sorted({shot["tts"]["provider"] for shot in timeline if shot["tts"]})
        provider_line = ", ".join(providers) if providers else "tanpa narasi"
        print(f"Durasi perkiraan: {total:.1f} detik | provider suara: {provider_line}")
        if "silent" in providers:
            print("PERINGATAN: sebagian narasi tidak memiliki audio suara (provider silent).", file=sys.stderr)
        if not (args.minimum <= total <= args.maximum):
            message = f"Durasi {total:.1f}s di luar rentang {args.minimum:.0f}-{args.maximum:.0f}s."
            if args.strict_duration:
                raise RuntimeError(message + " Render dihentikan karena --strict-duration aktif.")
            print("PERINGATAN: " + message)
        if total <= 0:
            raise RuntimeError("Durasi video harus lebih besar dari nol.")

        def find_word(key: str, start_index: int) -> float | None:
            wanted = normalize_word(key)
            if not wanted:
                return None
            for candidate in timeline[start_index : start_index + 4]:
                result = candidate["tts"]
                if not result:
                    continue
                for word in result["words"]:
                    if normalize_word(str(word["w"])).startswith(wanted):
                        return max(candidate["t0"], candidate["t0"] + candidate["lead"] + float(word["t0"]) - 0.04)
            return None

        def anchor(token: str, line: dict[str, Any]) -> float | None:
            if not token.startswith("@"):
                return None
            value = token[1:]
            try:
                return line["t0"] + float(value)
            except ValueError:
                return find_word(value, line["i"]) or (line["t0"] + line["lead"])

        events: list[dict[str, Any]] = []
        speech: list[dict[str, Any]] = []
        for line in timeline:
            source = line["source"]
            camera = source.get("cam", "wide")
            if camera or line["i"] == 0:
                events.append(
                    {
                        "t": round(line["t0"], 3),
                        "cam": camera.replace("+cut", "").strip(),
                        "len": round(line["len"], 3),
                        "cut": int(line["i"] == 0 or "+cut" in camera),
                    }
                )
            for command in source.get("do", []):
                tokens = command.split()
                anchors = [token for token in tokens if token.startswith("@")]
                tokens = [token for token in tokens if not token.startswith("@")]
                if not tokens:
                    continue
                event_time = anchor(anchors[0], line) if anchors else line["t0"] + 0.05
                if event_time is None:
                    event_time = line["t0"] + line["lead"]
                subject = tokens[0]
                verb = tokens[1] if len(tokens) > 1 else "idle"
                action_args = tokens[2:]
                resolved_args: list[str] = []
                for item in action_args:
                    if item.startswith("="):
                        end = find_word(item[1:], line["i"])
                        resolved_args.append(str(round(max(0.2, (end if end is not None else event_time + 1.0) - event_time), 3)))
                    else:
                        resolved_args.append(item)
                if subject == "cam":
                    camera_action = " ".join(tokens[1:])
                    events.append(
                        {
                            "t": round(event_time, 3),
                            "cam": camera_action.replace("+cut", "").strip(),
                            "len": round(max(0.2, line["t0"] + line["len"] - event_time), 3),
                            "cut": int("+cut" in camera_action),
                        }
                    )
                    continue
                if subject in {"fx", "sfx"}:
                    resolved_args = [verb, *resolved_args]
                    verb = subject
                events.append({"t": round(event_time, 3), "who": subject, "v": verb, "a": resolved_args})
            result = line["tts"]
            if result and line["speaker"]:
                speech.append(
                    {
                        "t": round(line["t0"] + line["lead"], 3),
                        "who": line["speaker"],
                        "n": len(result["env"]),
                        "env": result["env"],
                    }
                )
        events.sort(key=lambda event: event["t"])
        cast_spec = json.loads(json.dumps(story["cast"]))
        faces: dict[str, Any] = {}
        models: dict[str, Any] = {}
        if cowok.uses_cowok(cast_spec):
            for model in sorted(cowok.doll_models(cast_spec)):
                asset = SKILL_ROOT / "assets" / f"{model}.json"
                if not asset.exists():
                    raise RuntimeError(f"Model {model} tidak ditemukan: {asset}")
                models[model] = json.loads(asset.read_text(encoding="utf-8"))
            for config in cast_spec.values():
                if config.get("model") in cowok.DOLL_MODELS:
                    config["outfit"] = cowok.resolve_outfit(config)
            faces = cowok.build_face_tracks(cast_spec, speech, fps, total, title)
        vip_asset = SKILL_ROOT / "assets" / "vip" / "aksesori.json"
        if cowok.edition() == "vip" and vip_asset.exists():
            models["aksesori"] = json.loads(vip_asset.read_text(encoding="utf-8"))
        if cowok.edition() == "vip":
            used = {p.get("k") for p in (story.get("props") or {}).values() if isinstance(p, dict)} & set(cowok.VIP_PROPS)
            gun_file = SKILL_ROOT / "assets" / "vip" / "senjata.json"
            if used - {"robot"} and gun_file.exists():
                allg = json.loads(gun_file.read_text(encoding="utf-8"))
                models["senjata"] = {k: allg[k] for k in used if k in allg}
            robot_file = SKILL_ROOT / "assets" / "vip" / "robot.json"
            if "robot" in used and robot_file.exists():
                models["robot"] = json.loads(robot_file.read_text(encoding="utf-8"))
        tree_asset = SKILL_ROOT / "assets" / "pohon.json"
        if tree_asset.exists():
            models["pohon"] = json.loads(tree_asset.read_text(encoding="utf-8"))
        spec = {
            "fps": fps,
            "w": width,
            "h": height,
            "env": story.get("env", "day"),
            **({"light": rebox_look.light_spec(story.get("cahaya"))} if cowok.edition() == "vip" and rebox_look.light_spec(story.get("cahaya")) else {}),
            **({"cuaca": ({"jenis": story["cuaca"]["jenis"], "kuat": story["cuaca"].get("kuat", .8)})} if cowok.edition() == "vip" and isinstance(story.get("cuaca"), dict) else {}),
            **({"bulan": story["bulan"]} if cowok.edition() == "vip" and story.get("bulan") else {}),
            **({"handheld": float((story.get("look") or {}).get("handheld", 0))} if cowok.edition() == "vip" and (story.get("look") or {}).get("handheld") else {}),
            "cast": cast_spec,
            "models": models,
            "faces": faces,
            "props": story.get("props", {}),
            "events": events,
            "speech": speech,
            "duration": round(total, 3),
            "draft": bool(args.draft),
        }
        timeline_path.write_text(json.dumps(spec, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        if cowok.edition() == "vip":
            _vf = [x for x in (rebox_look.ffmpeg_filter(story.get("look")), rebox_look.event_filter(events)) if x]
            os.environ["REBOX_LOOK_VF"] = ",".join(_vf)
        _, _, ass_path = write_captions(output_dir, title, story, timeline, width, height)

        if renderer == "webgl":
            run_checked(["node", str(render_script), str(timeline_path), "--events", str(sfx_path)])
            sound_events = json.loads(sfx_path.read_text(encoding="utf-8"))
        else:
            sound_events = blender_sfx(events, total)
            sfx_path.write_text(json.dumps(sound_events, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        voice = np.zeros(int(total * audio.SR) + audio.SR, dtype=np.float32)
        for line in timeline:
            result = line["tts"]
            if result:
                samples = tts._load(result["wav"])
                first = int((line["t0"] + line["lead"]) * audio.SR)
                last = min(len(voice), first + len(samples))
                if first < len(voice) and last > first:
                    voice[first:last] += samples[: last - first]
        tts.save_wav(output_dir / "voice.wav", voice[: int(total * audio.SR)])
        if cowok.edition() == "vip":      # SFX mulai 2 frame lebih awal dari visualnya: terasa sinkron (lebih lambat terasa rusak)
            sound_events = [{**ev, "t": max(0.0, round(float(ev["t"]) - 0.06, 3))} if isinstance(ev, dict) and "t" in ev else ev for ev in sound_events]
        audio.mix(voice, sound_events, total, (story.get("mood", "fun") if story.get("music") is True else "none"), str(output_dir / "mix.wav"), amb=(story.get("suasana") if cowok.edition() == "vip" else None))
        if cowok.edition() == "vip":
            if audio.loudnorm_two_pass(str(output_dir / "mix.wav")):
                os.environ["REBOX_AUDIO_DONE"] = "1"      # sudah dinormalisasi dua tahap; encoder tidak perlu loudnorm lagi

        main_video = output_dir / f"{slug}.mp4"
        clean_video = output_dir / f"{slug}_tanpa_teks.mp4"
        if renderer == "webgl":
            command = [
                "node", str(render_script), str(timeline_path),
                "--audio", str(output_dir / "mix.wav"),
                "--out", str(main_video), "--ass", str(ass_path),
                "--crf", str(args.crf),
            ]
            if not args.no_clean:
                command.extend(["--clean", str(clean_video)])
            if args.draft:
                command.extend(["--preset", "ultrafast"])
            run_checked(command)
        else:
            with tempfile.TemporaryDirectory(prefix="blender-frames-", dir=str(output_dir)) as frame_path:
                frames_dir = Path(frame_path)
                frame_count = max(1, int(round(total * fps)))
                blender_command = [
                    blender_path, "--background", "--factory-startup", "--threads", str(max(1, min(16, os.cpu_count() or 4))),
                    "--python", str(blender_script), "--", str(timeline_path), str(frames_dir),
                ]
                run_blender(blender_command)
                first_frame = frames_dir / "frame_0001.jpg"
                last_frame = frames_dir / f"frame_{frame_count:04d}.jpg"
                if not first_frame.exists() or not last_frame.exists():
                    raise RuntimeError("Blender tidak menghasilkan urutan frame lengkap. Periksa log Blender/ruang disk.")
                mux_blender_frames(
                    frames_dir, output_dir / "mix.wav", ass_path, main_video,
                    None if args.no_clean else clean_video, fps, args.crf,
                )

        report = probe_video(main_video, width, height)
        duration = float(report.get("format", {}).get("duration", total))
        contact_source = clean_video if clean_video.exists() else main_video
        sample_frames = sorted({max(0, min(int(total * fps) - 1, int(total * fps * part))) for part in (0.04, 0.2, 0.36, 0.52, 0.68, 0.9)})
        selection = "+".join(f"eq(n\\,{frame})" for frame in sample_frames)
        contact_path = output_dir / "kontak.jpg"
        run_checked(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(contact_source),
                "-vf", f"select={selection},scale=360:-1,tile=6x1:padding=2:margin=2",
                "-frames:v", "1", str(contact_path),
            ]
        )
        print(f"\nSELESAI — {main_video}")
        print(f"Durasi MP4: {duration:.1f}s | {width}x{height} @ {fps} fps | renderer: {renderer} | provider: {provider_line}")
        print(f"Subtitle: {output_dir / 'captions.srt'} | Naskah: {output_dir / 'naskah.txt'} | QC: {contact_path}")
        if not args.no_clean:
            print(f"Versi tanpa teks: {clean_video}")
        return 0
    except ImportError as exc:
        missing = exc.name or str(exc)
        print(
            f"\nGAGAL: paket Python '{missing}' belum terpasang. "
            "Jalankan setup.sh / setup.ps1, atau: python3 -m pip install -r requirements.txt",
            file=sys.stderr,
        )
        return 1
    except (RuntimeError, subprocess.CalledProcessError, OSError, ValueError, KeyError) as exc:
        print(f"\nGAGAL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
