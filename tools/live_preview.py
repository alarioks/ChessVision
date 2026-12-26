"""Pi-only diagnostic app. References require human confirmation; no game inference."""
import json
import math
import queue
import threading
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np

from chessvision.board import compute_homography, detect_markers
from chessvision.camera import PiCamera
from chessvision.change import (EdgeBand, References, StillnessDetector, change_scores,
                                changed_squares, correct_lighting, fit_lighting, lighting_ok)
from chessvision.squares import all_squares, warp


def empty_indices(text):
    names = text.lower().replace(',', ' ').split()
    if not names or any(len(s) != 2 or s[0] not in 'abcdefgh' or s[1] not in '12345678' for s in names):
        raise ValueError('Enter empty square names, for example a3 b3 c3.')
    indices = sorted({(int(s[1]) - 1) * 8 + ord(s[0]) - ord('a') for s in names})
    if len({(i // 8 + i % 8) % 2 for i in indices}) < 2:
        raise ValueError('Include empty squares of both colours.')
    return indices


class Pipeline:
    def __init__(self):
        self.motion = StillnessDetector(max_gap_s=2)
        self.reference = None
        self.edge = None
        self.corners = None
        self.empty = []

    def update(self, frame, stamp, controls=None):
        status = {'state': 'Waiting for four markers', 'reference': self.reference is not None}
        markers = detect_markers(frame)
        status['markers'] = sorted(markers)
        if len(markers) != 4:
            self.motion.update(None, stamp)
            if controls is not None:
                status['error'] = 'Reference not set: all four markers must be visible.'
            return status, None
        H, error = compute_homography(markers)
        board = warp(frame, H)
        sample = self.motion.update(board, stamp)
        points = np.vstack([markers[i] for i in sorted(markers)])
        drift = 0.0 if self.corners is None else float(np.linalg.norm(points-self.corners, axis=1).mean())
        status.update(motion=sample.motion, still=sample.still, alignment_error=error, drift_px=drift)
        status['state'] = 'Still — visibility unverified' if sample.still else 'Moving / settling'
        if controls is not None:
            if not sample.still or error > 5:
                status['error'] = 'Reference not set: wait for stillness and alignment error below 5 warp pixels.'
            else:
                self.reference = References(all_squares(board))
                self.empty = controls
                self.corners = points.copy()
                self.edge = EdgeBand(H, frame, max_gap_s=2)
                status['reference'] = True
        if self.reference is None:
            status['state'] += ' — set a clear reference'
            return status, board
        if drift > 2.5 or error > 5:
            status['state'] = 'Geometry changed — check placement and set a new reference'
            return status, board
        now = all_squares(board)
        a, b, residual = fit_lighting(self.reference.squares, now, self.empty)
        scores = change_scores(self.reference.squares, correct_lighting(now, a, b), 'whole')
        flags = changed_squares(scores, self.empty)
        health = lighting_ok(residual, scores, self.empty)
        # No recognition: never claim no piece change or automatically learn the edge.
        edge = self.edge.update(frame, stamp, still=sample.still, square_changed=None)
        status.update(fit_error=residual if math.isfinite(residual) else None,
                      lighting_ok=health, edge_score=edge.score,
                      edge_warning=edge.arm_present, scores=scores.tolist(),
                      candidates=['abcdefgh'[i % 8] + str(i // 8 + 1) for i in flags],
                      empty_controls=['abcdefgh'[i % 8] + str(i // 8 + 1) for i in self.empty])
        if sample.still:
            status['state'] = 'Candidates ready for inspection' if health else 'Lighting uncertain — inspect controls'
        for i in range(64):
            x, y = 50 + (i % 8)*100, 50 + (7-i//8)*100
            cv2.rectangle(board, (x, y), (x+100, y+100), (0, 80, 255) if i in flags else (80, 150, 80), 3)
            cv2.putText(board, 'abcdefgh'[i % 8]+str(i//8+1), (x+4,y+20), cv2.FONT_HERSHEY_SIMPLEX, .5, (255,255,255), 1)
        return status, board


def main():
    shared = {'status': {'state': 'Starting camera'}, 'camera': None, 'board': None}
    guard = threading.Lock()
    commands = queue.Queue(maxsize=1)
    page = (Path(__file__).resolve().parents[1] / 'preview/live.html').read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, data, kind, code=200):
            self.send_response(code)
            self.send_header('Content-Type', kind)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split('?')[0]
            with guard:
                if path == '/':
                    data, kind = page, 'text/html; charset=utf-8'
                elif path == '/status':
                    data, kind = json.dumps(shared['status'], allow_nan=False).encode(), 'application/json'
                elif path in ('/camera.jpg', '/board.jpg'):
                    data, kind = shared[path[1:-4]], 'image/jpeg'
                else:
                    self.send_error(404)
                    return
            if data is None:
                self.send_error(503)
            else:
                self.reply(data, kind)

        def do_POST(self):
            if self.path != '/reference':
                self.send_error(404)
                return
            if self.headers.get('Origin') != 'http://' + self.headers.get('Host', ''):
                self.send_error(403)
                return
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= 2048:
                    raise ValueError('Invalid request length')
                controls = empty_indices(json.loads(self.rfile.read(size))['empty'])
                commands.put_nowait(controls)
            except (ValueError, KeyError, TypeError, queue.Full) as exc:
                self.reply(str(exc).encode(), 'text/plain', 400)
                return
            self.reply(b'Reference requested. Check the status below.', 'text/plain')

    server = ThreadingHTTPServer(('127.0.0.1', 8096), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    pipeline = Pipeline()
    try:
        with closing(PiCamera()) as camera:
            while True:
                start = time.monotonic()
                frame = camera.capture()
                try:
                    controls = commands.get_nowait()
                except queue.Empty:
                    controls = None
                status, board = pipeline.update(frame, time.monotonic(), controls)
                status['processing_ms'] = (time.monotonic()-start)*1000
                status['updated_at'] = time.time()
                encoded = {}
                for name, img in (('camera', frame), ('board', board)):
                    if img is None:
                        encoded[name] = None
                    else:
                        size = (960, 540) if name == 'camera' else (720, 720)
                        ok, jpg = cv2.imencode('.jpg', cv2.resize(img, size))
                        if not ok:
                            raise OSError('JPEG encoding failed')
                        encoded[name] = jpg.tobytes()
                with guard:
                    shared.update(encoded, status=status)
                time.sleep(max(0, .2-(time.monotonic()-start)))
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
