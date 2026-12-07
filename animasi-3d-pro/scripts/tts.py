#!/usr/bin/env python3
"""Indonesian TTS with approximate word timings and mouth-animation envelope.

Automatic order: ElevenLabs when explicitly requested/configured, Edge TTS,
local espeak-ng/espeak, then silent fallback. TTS audio is normalized to mono
44.1 kHz PCM using FFmpeg.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import wave
from pathlib import Path
from typing import Any

import numpy as np

SR = 44_100
VOICES = {"ardi": "id-ID-ArdiNeural", "gadis": "id-ID-GadisNeural"}
PROVIDERS = {"auto", "edge", "eleven", "espeak", "silent"}


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def _load(path: str | Path) -> np.ndarray:
    with wave.open(str(path), "rb") as source:
        channels = source.getnchannels()
        width = source.getsampwidth()
        if width != 2:
            raise ValueError(f"Audio {path} bukan PCM 16-bit.")
        raw = np.frombuffer(source.readframes(source.getnframes()), dtype=np.int16)
        if channels > 1:
            raw = raw.reshape(-1, channels).astype(np.float32).mean(axis=1)
        return raw.astype(np.float32) / 32768.0


def save_wav(path: str | Path, samples: np.ndarray) -> None:
    x = np.nan_to_num(np.asarray(samples, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    with wave.open(str(path), "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(SR)
        target.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def est_words(text: str, duration: float, t_off: float = 0.0) -> list[dict[str, Any]]:
    """Estimate word start/end positions when a provider lacks alignment."""
    tokens = re.findall(r"\S+", text)
    if not tokens or duration <= 0:
        return []
    weights = [
        len(re.sub(r"\W", "", token, flags=re.UNICODE))
        + 1
        + (3 if re.search(r"[,;:]$", token) else 0)
        + (5 if re.search(r"[.!?]$", token) else 0)
        for token in tokens
    ]
    total = sum(weights) or len(tokens)
    cursor = t_off
    result = []
    for token, weight in zip(tokens, weights):
        length = duration * weight / total
        result.append({"w": token, "t0": round(cursor, 3), "t1": round(cursor + length * 0.92, 3)})
        cursor += length
    return result


def _edge(text: str, voice: str, rate: str, pitch: str, mp3: str) -> list[dict[str, Any]]:
    import edge_tts

    words: list[dict[str, Any]] = []

    async def run() -> None:
        # A retry restarts the stream from zero; drop boundaries from a failed attempt.
        words.clear()
        try:
            communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
        except TypeError:
            communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
        with open(mp3, "wb") as target:
            async for chunk in communicate.stream():
                if chunk.get("type") == "audio":
                    target.write(chunk["data"])
                elif chunk.get("type") == "WordBoundary":
                    offset = chunk.get("offset", 0) / 10_000_000
                    length = chunk.get("duration", 0) / 10_000_000
                    words.append({"w": chunk.get("text", ""), "t0": offset, "t1": offset + length})

    for attempt in range(3):
        try:
            asyncio.run(run())
            break
        except Exception:
            if attempt == 2:
                raise
    return words


def _eleven(text: str, voice_id: str, mp3: str) -> list[dict[str, Any]]:
    key = os.environ.get("ELEVEN_API_KEY")
    if not key:
        raise RuntimeError("ELEVEN_API_KEY belum diatur di environment.")
    body = json.dumps(
        {
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "language_code": "id",
            "voice_settings": {
                "stability": 0.45,
                "similarity_boost": 0.8,
                "style": 0.35,
                "use_speaker_boost": True,
            },
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps",
        data=body,
        headers={"xi-api-key": key, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        payload = json.load(response)
    Path(mp3).write_bytes(base64.b64decode(payload["audio_base64"]))

    alignment = payload.get("alignment") or payload.get("normalized_alignment")
    if not alignment:
        return []
    chars = alignment.get("characters", [])
    starts = alignment.get("character_start_times_seconds", [])
    ends = alignment.get("character_end_times_seconds", [])
    words: list[dict[str, Any]] = []
    current = ""
    start = 0.0
    end = 0.0
    for char, t0, t1 in zip(chars, starts, ends):
        if char.isspace():
            if current:
                words.append({"w": current, "t0": start, "t1": end})
                current = ""
        else:
            if not current:
                start = float(t0)
            current += char
            end = float(t1)
    if current:
        words.append({"w": current, "t0": start, "t1": end})
    return words


def envelope(samples: np.ndarray, fps: int, count: int | None = None) -> list[float]:
    """RMS envelope sampled per frame; never emits NaN/Infinity or empty-frame RMS."""
    if fps <= 0:
        raise ValueError("fps harus lebih besar dari nol.")
    x = np.asarray(samples, dtype=np.float32).reshape(-1)
    hop = SR / fps
    frame_count = count if count is not None else max(1, int(np.ceil(len(x) / hop)))
    rms = np.zeros(frame_count, dtype=np.float32)
    for frame in range(frame_count):
        start = int(frame * hop)
        end = min(len(x), max(start + 1, int(np.ceil((frame + 1) * hop))))
        if start < len(x) and end > start:
            segment = x[start:end]
            rms[frame] = float(np.sqrt(np.mean(segment * segment)))
    peak = float(np.percentile(rms, 95)) if rms.size else 0.0
    if not np.isfinite(peak) or peak < 1e-8:
        return [0.0] * frame_count
    energy = np.clip(rms / peak, 0, 1) ** 0.8
    output = np.zeros_like(energy)
    value = 0.0
    for index, sample in enumerate(energy):
        value = float(sample) if sample > value else value + (float(sample) - value) * 0.45
        output[index] = value
    return [round(float(np.clip(value, 0, 1)), 3) for value in output]


def fake_env(words: list[dict[str, Any]], fps: int, duration: float) -> list[float]:
    count = max(1, int(np.ceil(duration * fps)))
    values = np.zeros(count, dtype=np.float32)
    for word in words:
        first = max(0, int(float(word["t0"]) * fps))
        last = min(count, int(np.ceil(float(word["t1"]) * fps)) + 1)
        for frame in range(first, last):
            values[frame] = 0.35 + 0.65 * abs(np.sin((frame / fps - float(word["t0"])) * 17))
    return [round(float(value), 3) for value in values]


def frame_env(samples: np.ndarray, words: list[dict[str, Any]], provider: str, fps: int) -> list[float]:
    """Mouth envelope with one value per video frame at ``fps``."""
    if provider == "silent":
        return fake_env(words, fps, len(samples) / SR)
    return envelope(samples, fps)


def _provider_order(requested: str, voice: str) -> list[str]:
    if requested not in PROVIDERS:
        raise ValueError(f"Provider '{requested}' tidak dikenal; pilih {', '.join(sorted(PROVIDERS))}.")
    if requested != "auto":
        return [requested]
    order: list[str] = []
    if voice.startswith("eleven:") and os.environ.get("ELEVEN_API_KEY"):
        order.append("eleven")
    order.extend(["edge", "espeak", "silent"])
    return order


def _espeak_controls(rate: str, pitch: str, voice: str = "ardi") -> tuple[int, int]:
    """Translate Edge-style settings to eSpeak, approximating Ardi/Gadis pitch."""
    rate_match = re.fullmatch(r"([+-])(\d{1,3})%", rate)
    pitch_match = re.fullmatch(r"([+-])(\d{1,4})Hz", pitch)
    rate_percent = int((rate_match.group(1) if rate_match else "+") + (rate_match.group(2) if rate_match else "0"))
    pitch_hz = int((pitch_match.group(1) if pitch_match else "+") + (pitch_match.group(2) if pitch_match else "0"))
    if voice in {"gadis", "id-ID-GadisNeural"}:
        pitch_hz += 10
    speed = max(80, min(450, round(155 * (1 + rate_percent / 100))))
    pitch_value = max(0, min(99, round(50 + pitch_hz / 2)))
    return speed, pitch_value


def _resample_to_wav(source: str, destination: str) -> None:
    _ff("-i", source, "-vn", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", destination)


def synth(
    text: str,
    voice: str,
    out_dir: str,
    fps: int = 30,
    rate: str = "+4%",
    pitch: str = "+0Hz",
    provider: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Synthesize one line and return its WAV path, timing and frame envelope."""
    requested = provider or "auto"
    if requested not in PROVIDERS:
        raise ValueError(f"Provider '{requested}' tidak dikenal.")
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(f"{text}|{voice}|{rate}|{pitch}|{requested}".encode("utf-8")).hexdigest()[:16]
    wav_path = os.path.join(out_dir, f"{digest}.wav")
    meta_path = os.path.join(out_dir, f"{digest}.json")
    mp3_path = os.path.join(out_dir, f"{digest}.mp3")

    if not force and os.path.isfile(wav_path) and os.path.isfile(meta_path):
        try:
            cached = json.loads(Path(meta_path).read_text(encoding="utf-8"))
            used = cached.get("provider")
            if (requested == "auto" and used != "silent") or requested == used:
                if cached.get("fps") != fps:
                    # The mouth envelope is per frame. A cache made for another fps
                    # (e.g. a --draft run at 24) would desync lips in the final render.
                    cached["env"] = frame_env(_load(wav_path), cached["words"], used, fps)
                    cached["fps"] = fps
                    Path(meta_path).write_text(json.dumps(cached, ensure_ascii=False, allow_nan=False), encoding="utf-8")
                cached["wav"] = wav_path
                return cached
        except (OSError, json.JSONDecodeError, KeyError, ValueError):
            pass

    errors: list[str] = []
    used_provider: str | None = None
    words: list[dict[str, Any]] = []
    for current in _provider_order(requested, voice):
        try:
            if current == "eleven":
                if not voice.startswith("eleven:"):
                    raise RuntimeError("Gunakan voice 'eleven:<voice_id>' untuk provider ElevenLabs.")
                words = _eleven(text, voice.split(":", 1)[1], mp3_path)
                _resample_to_wav(mp3_path, wav_path)
            elif current == "edge":
                import edge_tts  # noqa: F401

                edge_voice = VOICES.get(voice, voice if voice.endswith("Neural") else VOICES["ardi"])
                words = _edge(text, edge_voice, rate, pitch, mp3_path)
                _resample_to_wav(mp3_path, wav_path)
            elif current == "espeak":
                executable = shutil.which("espeak-ng") or shutil.which("espeak")
                if not executable:
                    raise RuntimeError("espeak-ng/espeak tidak terpasang.")
                espeak_wav = f"{wav_path}.espeak.wav"
                speed, pitch_value = _espeak_controls(rate, pitch, voice)
                subprocess.run([executable, "-v", "id", "-s", str(speed), "-p", str(pitch_value), "-w", espeak_wav, text], check=True)
                _resample_to_wav(espeak_wav, wav_path)
                try:
                    os.remove(espeak_wav)
                except OSError:
                    pass
                words = []
            elif current == "silent":
                duration = max(0.4, 0.075 * len(text) + 0.3)
                save_wav(wav_path, np.zeros(int(duration * SR), dtype=np.float32))
                words = []
            used_provider = current
            break
        except Exception as exc:
            errors.append(f"{current}: {str(exc)[:180]}")
            for stale in (wav_path, mp3_path):
                try:
                    os.remove(stale)
                except OSError:
                    pass
            if requested != "auto":
                break

    if used_provider is None:
        message = "; ".join(errors) if errors else "provider tidak tersedia"
        raise RuntimeError(f"Gagal membuat suara ({message}). Periksa dependensi/koneksi atau gunakan --provider auto.")
    if errors:
        print("  [tts] fallback: " + "; ".join(errors), file=sys.stderr)

    samples = _load(wav_path)
    if used_provider != "silent":
        non_silent = np.flatnonzero(np.abs(samples) > 0.01)
        if non_silent.size:
            start = max(0, int(non_silent[0]) - int(0.04 * SR))
            end = min(len(samples), int(non_silent[-1]) + int(0.12 * SR))
            samples = samples[start:end]
            lead_trim = start / SR
            save_wav(wav_path, samples)
            words = [
                {"w": word.get("w", ""), "t0": max(0.0, float(word.get("t0", 0)) - lead_trim), "t1": max(0.0, float(word.get("t1", 0)) - lead_trim)}
                for word in words
            ]
    duration = len(samples) / SR
    if not words:
        words = est_words(text, duration)
    else:
        last_time = max(float(words[-1].get("t1", 0)), 1e-3)
        scale = duration / last_time
        if 0.8 < scale < 1.2 and abs(scale - 1) > 0.03:
            words = [{"w": word["w"], "t0": word["t0"] * scale, "t1": word["t1"] * scale} for word in words]
        words = [
            {"w": str(word["w"]), "t0": max(0.0, float(word["t0"])), "t1": max(0.0, float(word["t1"]))}
            for word in words
            if str(word.get("w", "")).strip()
        ]
    env = frame_env(samples, words, used_provider, fps)
    metadata = {
        "dur": round(duration, 4),
        "words": [{"w": word["w"], "t0": round(word["t0"], 3), "t1": round(word["t1"], 3)} for word in words],
        "env": env,
        "fps": fps,
        "provider": used_provider,
        "requested_provider": requested,
    }
    Path(meta_path).write_text(json.dumps(metadata, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    metadata["wav"] = wav_path
    return metadata


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Pakai: python scripts/tts.py 'Teks narasi' [ardi|gadis]")
    result = synth(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "ardi", "tts_test")
    print(result["provider"], round(result["dur"], 2), "s", result["words"][:3])
