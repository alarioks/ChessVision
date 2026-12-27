#!/bin/sh
# Run on the computer with the browser, with cv-pi and cv-m1 in ~/.ssh/config.
set -eu
ssh -o ConnectTimeout=8 cv-pi 'cd ~/ChessVision && sh preview/live.sh'
if ! ssh -o BatchMode=yes -o ConnectTimeout=5 cv-m1 'cd ~/ChessVision && sh preview/publisher.sh'; then
    echo "M1 unavailable. Capture, review and analysis still work. Run this command again to connect M1." >&2
fi
echo "Open http://localhost:8096"
if curl -fsS --max-time 3 http://localhost:8096/options 2>/dev/null | grep -q '"tests"'; then
    echo "Using the existing tunnel."
    exit 0
fi
echo "Keep this terminal open. Press Ctrl+C to close the tunnel."
exec ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=3 \
    -L localhost:8096:127.0.0.1:8096 cv-pi
