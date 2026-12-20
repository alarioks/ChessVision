#!/bin/sh
# Run from the project root on the Pi with: sh preview/run.sh
set -eu
name=chessvision-preview
frames="/dev/shm/$name-$(id -u)"
if [ "${1:-}" = stop ]; then
    sudo systemctl stop "$name.service" || true
    sudo docker stop "$name"
    rm -f "$frames/frame.jpg" "$frames/next.jpg"
    exit
fi
mkdir -p -m 700 "$frames"
sudo docker run -d --rm --name "$name" --read-only --cap-drop ALL \
    --user "$(id -u):$(id -g)" -p 127.0.0.1:8080:8080 \
    -v "$frames:/frames:ro" -v "$PWD/preview/server.py:/server.py:ro" \
    python:3.13-alpine python /server.py
if ! sudo systemd-run --collect --unit="$name" --uid="$(id -un)" \
    --working-directory="$PWD" "$PWD/.venv/bin/python" -m tools.preview_camera "$frames"; then
    sudo docker stop "$name"
    exit 1
fi
