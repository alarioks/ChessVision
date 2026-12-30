#!/bin/sh
# Run from the repository root on the M1 Asahi host.
set -eu
unit=chessvision-publisher.service
action=${1:-start}
pi_ssh_host=${CHESSVISION_PI_SSH_HOST:-cv-pi}
case "$action" in
    start|stop|restart) ;;
    *) echo "Usage: sh preview/publisher.sh [start|stop|restart]" >&2; exit 2 ;;
esac
if systemctl --user is-active --quiet "$unit"; then
    if [ "$action" = start ]; then
        echo "The M1 publisher is already running."
        exit 0
    fi
    systemctl --user stop "$unit"
fi
if [ "$action" = stop ]; then exit 0; fi

export PATH="$HOME/.local/bin:$PATH"
for name in dvc rsync ssh git python3; do
    command -v "$name" >/dev/null || { echo "$name is missing on the M1." >&2; exit 1; }
done
test -f tools/lab/publisher.py || { echo "Run from the ChessVision project root." >&2; exit 1; }
store=$(dvc config remote.m1.url)
case "$store" in
    /*) test -d "$store" || { echo "The DVC store directory is unavailable." >&2; exit 1; } ;;
    *) echo "Configure the local m1 DVC store first." >&2; exit 1 ;;
esac
dataset_python=${CHESSVISION_DATASET_PYTHON:-"$PWD/.venv/bin/python"}
if ! test -x "$dataset_python"; then dataset_python="$HOME/Desktop/Programming/ChessVision/.venv/bin/python"; fi
systemd-run --user --collect --unit="$unit" --setenv="PATH=$PATH" \
    --setenv="CHESSVISION_DATASET_PYTHON=$dataset_python" \
    --setenv="CHESSVISION_PI_SSH_HOST=$pi_ssh_host" \
    --working-directory="$PWD" "$(command -v python3)" -u -m tools.lab.publisher worker
