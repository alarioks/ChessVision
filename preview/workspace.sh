#!/bin/sh
# Run from the computer with the browser. Choose local LAN SSH or Tailscale.
set -eu
mode=${1:-}
case "$mode" in
    "")
        if [ -t 0 ]; then
            printf 'SSH route: [1] local network  [2] Tailscale (default 1): '
            read -r choice
            case "$choice" in
                ""|1|local) mode=local ;;
                2|tailscale) mode=tailscale ;;
                *) echo "Choose 1 or 2." >&2; exit 2 ;;
            esac
        else
            mode=local
        fi
        ;;
    --local|local) mode=local ;;
    --tailscale|tailscale) mode=tailscale ;;
    *) echo "Usage: sh preview/workspace.sh [--local|--tailscale]" >&2; exit 2 ;;
esac

if [ "$mode" = local ]; then
    pi=cv-pi-lan
    m1=cv-m1-lan
else
    pi=cv-pi
    m1=cv-m1
fi

echo "Using $mode SSH for Pi and M1."
ssh -o ConnectTimeout=8 "$pi" 'cd ~/ChessVision && sh preview/live.sh'
if ! ssh -o BatchMode=yes -o ConnectTimeout=5 "$m1" "cd ~/ChessVision && CHESSVISION_PI_SSH_HOST=$pi sh preview/publisher.sh restart"; then
    echo "M1 unavailable. Capture, review and analysis still work. Run this command again to connect M1." >&2
fi
echo "Open http://localhost:8096"
if curl -fsS --max-time 3 http://localhost:8096/options 2>/dev/null | grep -q '"tests"'; then
    echo "Using the existing tunnel."
    exit 0
fi
echo "Keep this terminal open. Press Ctrl+C to close the tunnel."
exec ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=3 \
    -L localhost:8096:127.0.0.1:8096 "$pi"
