#!/usr/bin/env bash
# =============================================================================
#  Voice Cloner - START THE APP  (macOS / Linux)
#  Double-click on Mac, or run:  bash run.command
#  Keep this window open while using the app.  Run setup.command first (once).
# =============================================================================
cd "$(dirname "$0")"

echo ""
echo "==================================================="
echo "   VOICE CLONER  -  keep this window open"
echo "   App:  http://127.0.0.1:8000"
echo "==================================================="
echo ""

if [ ! -x .venv-engine/bin/python ]; then
  echo "Not set up yet. Run setup.command first."
  read -r -p "Press Enter to close..."
  exit 1
fi

# Free port 8000 if an old server is stuck
lsof -ti tcp:8000 2>/dev/null | xargs kill -9 2>/dev/null || true

# Open the browser once, after the server has had time to boot
( sleep 15
  if command -v open >/dev/null 2>&1; then open "http://127.0.0.1:8000"
  elif command -v xdg-open >/dev/null 2>&1; then xdg-open "http://127.0.0.1:8000"; fi ) &

# shellcheck disable=SC1091
source .venv-engine/bin/activate

# Auto-restart if the server ever stops
while true; do
  echo "-> Starting server..."
  python app/server.py
  echo "-> Server stopped. Restarting in 3s...  (close this window to quit)"
  sleep 3
done
