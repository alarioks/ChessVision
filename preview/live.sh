#!/bin/sh
# Run from the project root on the Pi. Keep one owner of the physical camera.
set -eu
unit=chessvision-live.service
action=${1:-start}
case "$action" in
    start|stop|restart) ;;
    *) echo "Usage: sh preview/live.sh [start|stop|restart]" >&2; exit 2 ;;
esac
if systemctl --user is-active --quiet "$unit"; then
    if [ "$action" = start ]; then
        echo "ChessVision is already running on the Pi."
        exit 0
    fi
    # Avoid interrupting a recording, analysis or transfer on a routine restart.
    python3 - <<'PY'
import json
from urllib.request import urlopen

with urlopen("http://127.0.0.1:8096/status", timeout=5) as response:
    job = json.load(response).get("job")
if job and job["state"] == "running":
    raise SystemExit("Wait for the current job to finish or stop recording in the browser.")
PY
    systemctl --user stop "$unit"
fi
if [ "$action" = stop ]; then exit 0; fi
test -x .venv/bin/python || { echo "Run from the Pi's ChessVision project root." >&2; exit 1; }
# Stop only this user's ordinary preview publisher, which owns the camera.
pkill -u "$(id -u)" -f '[p]ython -m tools.preview_camera' || true
systemd-run --user --collect --unit="$unit" \
    --working-directory="$PWD" "$PWD/.venv/bin/python" -u -m tools.live_preview
