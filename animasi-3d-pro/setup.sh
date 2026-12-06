#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
INSTALL_WEBGL="${INSTALL_WEBGL:-1}"
need_cmd() {
  command -v "$1" >/dev/null 2>&1 || { echo "Perintah '$1' tidak ditemukan." >&2; return 1; }
}

need_cmd python3
if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v ffprobe >/dev/null 2>&1; then
  echo "FFmpeg + ffprobe belum terpasang. Instal paket FFmpeg lengkap terlebih dahulu:" >&2
  case "$(uname -s)" in
    Linux*)  echo "  Ubuntu/Debian: sudo apt update && sudo apt install ffmpeg" >&2 ;;
    Darwin*) echo "  macOS: brew install ffmpeg" >&2 ;;
    MINGW*|MSYS*|CYGWIN*) echo "  Windows PowerShell: winget install Gyan.FFmpeg.Shared" >&2 ;;
    *)       echo "  Unduh build FFmpeg resmi: https://ffmpeg.org/download.html" >&2 ;;
  esac
  echo "Pastikan perintah ffmpeg dan ffprobe tersedia di PATH, lalu jalankan setup lagi." >&2
  exit 1
fi
if [[ "$INSTALL_WEBGL" != "0" ]]; then
  need_cmd node
  need_cmd npm
fi
python3 - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("Animasi 3D Pro memerlukan Python 3.10 atau lebih baru.")
PY

FFMPEG_ENCODERS="$(ffmpeg -hide_banner -encoders 2>&1)"
FFMPEG_FILTERS="$(ffmpeg -hide_banner -filters 2>&1)"
if [[ "$FFMPEG_ENCODERS" != *libx264* ]]; then
  echo "FFmpeg ini tidak memiliki encoder libx264; pasang build FFmpeg lengkap." >&2
  exit 1
fi
if ! grep -Eq '[[:space:]]ass[[:space:]]' <<< "$FFMPEG_FILTERS"; then
  echo "FFmpeg ini tidak memiliki filter subtitle ass/libass; pasang build FFmpeg lengkap." >&2
  exit 1
fi

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

BLENDER="${BLENDER_PATH:-$(command -v blender || true)}"
if [[ "$INSTALL_WEBGL" != "0" ]]; then
  npm install --no-audit --no-fund
  if [[ -z "${CHROME_PATH:-}" ]]; then
    for browser in chromium chromium-browser google-chrome google-chrome-stable chrome; do
      if command -v "$browser" >/dev/null 2>&1; then
        export CHROME_PATH="$(command -v "$browser")"
        break
      fi
    done
  fi
  if [[ -z "${CHROME_PATH:-}" ]]; then
    npx playwright install chromium
  fi
fi

if [[ -n "$BLENDER" ]]; then
  "$BLENDER" --background --python scripts/blender_render.py -- --doctor
elif [[ "$INSTALL_WEBGL" != "0" ]]; then
  node scripts/render.mjs --doctor
else
  echo "Blender tidak ditemukan. Set BLENDER_PATH atau instal Blender Desktop." >&2
  exit 1
fi
.venv/bin/python scripts/validate_story.py examples/bobi-kue.json
cat <<'EOF'

Setup selesai.
Render MP4 (Blender otomatis dipilih jika tersedia):
  .venv/bin/python scripts/make.py examples/bobi-kue.json

Blender saja, tanpa pemasangan Node/Playwright:
  INSTALL_WEBGL=0 bash setup.sh
EOF
