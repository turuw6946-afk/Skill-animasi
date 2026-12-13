#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
INSTALL_WEBGL="${INSTALL_WEBGL:-1}"
need_cmd() {
  command -v "$1" >/dev/null 2>&1 || { echo "Perintah '$1' tidak ditemukan." >&2; return 1; }
}

need_cmd python3
need_cmd ffmpeg
need_cmd ffprobe
if true; then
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

if true; then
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

node scripts/render.mjs --doctor
.venv/bin/python scripts/validate_story.py examples/bobi-kue.json
cat <<'EOF'

Setup selesai.
Render MP4:
  .venv/bin/python scripts/make.py examples/bobi-kue.json

EOF
