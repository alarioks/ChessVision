#!/bin/sh
# Run from repository root on Pi. The live app owns the camera.
set -eu
unit=chessvision-live
if [ "${1:-}" = stop ]; then
    systemctl --user stop "$unit.service"
    exit
fi
# Stop only this user's ordinary preview publisher, which owns the camera.
pkill -u "$(id -u)" -f '[p]ython -m tools.preview_camera' || true
systemd-run --user --collect --unit="$unit" \
    --working-directory="$PWD" "$PWD/.venv/bin/python" -m tools.live_preview
