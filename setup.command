#!/usr/bin/env bash
# =============================================================================
#  Voice Cloner - ONE-TIME SETUP  (macOS Apple Silicon / Linux)
#  Double-click on Mac, or run:  bash setup.command
#  After this finishes once, you just use run.command to start the app.
# =============================================================================
set -e
cd "$(dirname "$0")"

APPLIO_REPO="https://github.com/IAHispano/Applio.git"
APPLIO_COMMIT="8c3616d6a2e9378ccdf4095e5854219a87e8409a"   # pinned known-good version

echo ""
echo "==================================================="
echo "   Voice Cloner - setup"
echo "==================================================="

# --- 1. Python 3.12 (the engine needs 3.12+) ---
PY=""
for c in python3.12 python3.13 python3; do
  if command -v "$c" >/dev/null 2>&1; then
    v=$("$c" -c 'import sys;print(sys.version_info[0]*100+sys.version_info[1])')
    if [ "$v" -ge 312 ]; then PY="$c"; break; fi
  fi
done
if [ -z "$PY" ]; then
  echo "ERROR: Python 3.12+ not found."
  echo "   Mac:   brew install python@3.12"
  echo "   Linux: sudo apt install python3.12 python3.12-venv"
  exit 1
fi
echo "-> Python: $($PY --version)"

# --- 2. ffmpeg (audio conversion) ---
if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "-> ffmpeg not found, installing..."
  if command -v brew >/dev/null 2>&1; then brew install ffmpeg
  elif command -v apt >/dev/null 2>&1; then sudo apt-get install -y ffmpeg
  else echo "ERROR: please install ffmpeg, then re-run."; exit 1; fi
fi
echo "-> ffmpeg: OK"

# --- 3. Get the Applio engine at the pinned version ---
if [ ! -f engines/applio/core.py ]; then
  echo "-> Downloading the engine (Applio)..."
  mkdir -p engines
  rm -rf engines/applio
  git clone "$APPLIO_REPO" engines/applio
  git -C engines/applio checkout "$APPLIO_COMMIT"
else
  echo "-> Engine already present."
fi

# --- 4. Virtual environment ---
echo "-> Creating virtual environment (.venv-engine)..."
"$PY" -m venv .venv-engine
# shellcheck disable=SC1091
source .venv-engine/bin/activate
python -m pip install --upgrade pip >/dev/null

# --- 5. Install libraries (AI stack + our app). Downloads a few GB - be patient. ---
echo "-> Installing AI libraries (this downloads several GB, please wait)..."
pip install -r engines/applio/requirements.txt
echo "-> Installing app libraries..."
pip install -r requirements-app.txt

# --- 6. Download the voice models (rmvpe, embedder, pretrained) ---
echo "-> Downloading voice models..."
( cd engines/applio && python core.py prerequisites || true )

echo ""
echo "==================================================="
echo "   SETUP COMPLETE!"
echo "   Start the app:  double-click  run.command"
echo "   (or run:  bash run.command )"
echo "==================================================="
echo ""
