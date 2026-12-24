"""Loopback-only ChArUco preview. Forward Pi port 8080 over SSH."""

import argparse
from collections import deque
from contextlib import closing
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import secrets
from threading import Lock
import time

import cv2

from chessvision.camera import PiCamera
from tools.calibrate_camera import target

PAGE = Path(__file__).resolve().parents[1] / "preview/charuco.html"
LIMIT = 25


class Session:
    def __init__(self, camera, folder):
        self.camera = camera
        self.folder = folder
        self.board = target()
        self.detector = cv2.aruco.CharucoDetector(self.board)
        self.frames = deque(maxlen=6)
        self.lock = Lock()
        self.count = 0
        self.last = None
        self.focus = camera.settings()["LensPosition"]
        folder.mkdir(parents=True, exist_ok=False)
        (folder / "camera.json").write_text(json.dumps(camera.settings(), indent=2))

    def preview(self):
        frame, metadata = self.camera.capture_with_metadata()
        lens = metadata.get("LensPosition")
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, _, _ = self.detector.detectBoard(gray)
        n = 0 if ids is None else len(ids)
        reason = ""
        if self.count >= LIMIT:
            reason = "Session complete"
        elif lens is None or not math.isclose(lens, self.focus, abs_tol=0.02):
            reason = "Focus not confirmed"
        elif n < 6 or self.board.checkCharucoCornersCollinear(ids):
            reason = "Need more visible corners"
        small = cv2.resize(frame, (960, 540), interpolation=cv2.INTER_AREA)
        if n:
            for x, y in corners.reshape(-1, 2) * (960 / frame.shape[1]):
                point = (round(float(x)), round(float(y)))
                cv2.circle(small, point, 4, (18, 50, 32), -1)
                cv2.circle(small, point, 3, (77, 255, 92), -1)
        token = secrets.token_hex(16)
        if not reason:
            self.frames.append((token, time.monotonic(), frame))
        return jpeg(small), dict(token=token, corners=n, lens=lens, focus=self.focus,
                                 count=self.count, limit=LIMIT, folder=self.folder.name,
                                 reason=reason)

    def save(self, token):
        # Save exactly the displayed frame, never a later sample or the overlay.
        for key, stamp, frame in self.frames:
            if key == token and time.monotonic() - stamp < 5 and self.count < LIMIT:
                break
        else:
            raise ValueError("Frame expired. Wait for the next clear view.")
        name = f"view_{self.count:02d}.png"
        thumbnail = jpeg(cv2.resize(frame, (960, 540), interpolation=cv2.INTER_AREA))
        temp = self.folder / ".capture.tmp"
        try:
            temp.write_bytes(cv2.imencode(".png", frame)[1].tobytes())
            temp.replace(self.folder / name)
        finally:
            temp.unlink(missing_ok=True)
        self.last = thumbnail
        self.count += 1
        self.frames.clear()
        print(f"Saved {self.folder / name}", flush=True)
        return name


def jpeg(image):
    return cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, mime="text/plain", status=200, info=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Frame-Options", "DENY")
        if info:
            self.send_header("X-Frame", json.dumps(info))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        session = self.server.session
        if self.path == "/":
            self.reply(PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/frame.jpg":
            with session.lock:
                image, info = session.preview()
            self.reply(image, "image/jpeg", info=info)
        elif self.path.startswith("/last.jpg?") and session.last:
            self.reply(session.last, "image/jpeg")
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/capture":
            return self.send_error(404)
        if self.headers.get("Origin") != "http://" + self.headers.get("Host", ""):
            return self.send_error(403)
        session = self.server.session
        try:
            with session.lock:
                name = session.save(self.headers.get("X-Capture"))
        except ValueError as exc:
            return self.reply(str(exc).encode(), status=409)
        except (OSError, cv2.error) as exc:
            print(exc, flush=True)
            return self.reply(b"Save failed. Check Pi storage.", status=500)
        self.reply(name.encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", type=Path,
                        default=Path("data/setup/specs-30deg/camera.json"))
    args = parser.parse_args()
    focus = float(json.loads(args.settings.read_text())["LensPosition"])
    folder = Path("data/calibration") / datetime.now().strftime("live-%Y%m%d-%H%M%S")
    with ThreadingHTTPServer(("127.0.0.1", 8080), Handler) as server:
        with closing(PiCamera(lens_position=focus)) as camera:
            server.session = Session(camera, folder)
            print(f"Live on Pi localhost:8080; saving to {folder}", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
