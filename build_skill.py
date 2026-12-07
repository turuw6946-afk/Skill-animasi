#!/usr/bin/env python3
"""Build Claude-uploadable ZIP and backward-compatible .skill archive."""
from __future__ import annotations

import argparse
import stat
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL_DIR = ROOT / "animasi-3d-pro"
ARCHIVES = (ROOT / "animasi-3d-pro.zip", ROOT / "animasi-3d-pro.skill")
EXCLUDED_DIRS = {
    ".git", ".venv", "venv", "node_modules", "out", "build", "dist",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "tts_test",
}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".mp4", ".wav", ".mp3", ".jpg", ".jpeg", ".png", ".zip", ".skill"}


def included_files() -> list[Path]:
    files = []
    for path in SKILL_DIR.rglob("*"):
        if not path.is_file():
            continue
        relative_parts = path.relative_to(SKILL_DIR).parts
        if any(part in EXCLUDED_DIRS for part in relative_parts):
            continue
        if path.suffix.lower() in EXCLUDED_SUFFIXES or path.name == ".DS_Store":
            continue
        files.append(path)
    return sorted(files, key=lambda item: item.relative_to(SKILL_DIR).as_posix())


def build_archive(destination: Path, files: list[Path]) -> None:
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            relative = path.relative_to(SKILL_DIR).as_posix()
            name = f"animasi-3d-pro/{relative}"
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 5, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o755 if path.name == "setup.sh" or path.suffix in {".py", ".mjs"} else 0o644
            info.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def archive_is_current(destination: Path, files: list[Path]) -> bool:
    """True when the archive holds exactly the current source files.

    Contents are compared, not bytes: compressed bytes differ between Python/zlib
    versions even when every file is identical.
    """
    if not destination.is_file():
        return False
    expected = {f"animasi-3d-pro/{path.relative_to(SKILL_DIR).as_posix()}": path.read_bytes() for path in files}
    with zipfile.ZipFile(destination) as archive:
        if set(archive.namelist()) != set(expected):
            return False
        return all(archive.read(name) == data for name, data in expected.items())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bangun ZIP Claude dan arsip .skill dari animasi-3d-pro/.")
    parser.add_argument("--check", action="store_true", help="hanya periksa apakah arsip sesuai dengan sumber; keluar 1 bila usang")
    options = parser.parse_args(argv)
    if not (SKILL_DIR / "SKILL.md").is_file():
        raise SystemExit(f"SKILL.md tidak ditemukan di {SKILL_DIR}")
    files = included_files()
    if not files:
        raise SystemExit("Tidak ada file skill untuk dikemas.")
    if options.check:
        stale = [destination.name for destination in ARCHIVES if not archive_is_current(destination, files)]
        if stale:
            print(f"Arsip usang: {', '.join(stale)}. Jalankan: python3 build_skill.py", file=sys.stderr)
            return 1
        print("Arsip sesuai dengan sumber.")
        return 0
    for destination in ARCHIVES:
        build_archive(destination, files)
        print(f"Dibuat: {destination.name} ({destination.stat().st_size:,} byte, {len(files)} file)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
