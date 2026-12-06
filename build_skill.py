#!/usr/bin/env python3
"""Build Claude-uploadable ZIP and backward-compatible .skill archive."""
from __future__ import annotations

import stat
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
            mode = 0o755 if path.name in {"setup.sh", "test.sh"} or path.suffix in {".py", ".mjs"} else 0o644
            info.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def main() -> int:
    if not (SKILL_DIR / "SKILL.md").is_file():
        raise SystemExit(f"SKILL.md tidak ditemukan di {SKILL_DIR}")
    files = included_files()
    if not files:
        raise SystemExit("Tidak ada file skill untuk dikemas.")
    for destination in ARCHIVES:
        build_archive(destination, files)
        print(f"Dibuat: {destination.name} ({destination.stat().st_size:,} byte, {len(files)} file)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
