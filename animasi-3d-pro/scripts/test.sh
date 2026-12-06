#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/validate_story.py examples/bobi-kue.json

if command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1; then
  echo "FFmpeg ditemukan; tes encode MP4 dijalankan bersama test suite."
else
  echo "FFmpeg/ffprobe tidak ada di PATH; tes integrasi FFmpeg dilewati. Lihat README.md untuk instalasi." >&2
fi
