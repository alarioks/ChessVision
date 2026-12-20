"""Stream the newest JPEG to each browser, skipping frames for slow clients."""

import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FRAME = Path("/frames/frame.jpg")


class Preview(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/stream.mjpg"):
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.end_headers()
        self.connection.settimeout(5)
        last = None
        try:
            while True:
                time.sleep(0.04)
                try:
                    with FRAME.open("rb") as source:
                        stamp = os.fstat(source.fileno()).st_mtime_ns
                        if time.time_ns() - stamp > 5_000_000_000:
                            return
                        if stamp == last:
                            continue
                        data = source.read()
                        last = stamp
                except FileNotFoundError:
                    continue
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n")
                self.wfile.write(f"Content-Length: {len(data)}\r\n\r\n".encode())
                self.wfile.write(data + b"\r\n")
        except (ConnectionError, TimeoutError):
            return


ThreadingHTTPServer(("0.0.0.0", 8080), Preview).serve_forever()
