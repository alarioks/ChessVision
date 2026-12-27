"""Pi-only guided labelling for Step 5.9. Run with python -m tools.guided_moves."""
import argparse
import csv
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import shutil
import threading
import time
import uuid

import chess
import cv2
import numpy as np

from chessvision.board import detect_markers, compute_homography
from chessvision.camera import PiCamera
from chessvision.squares import warp, all_squares

LINE = """e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d3 O-O a4 d6 a5 b5 axb6 axb6 c3 Bg4 h3 Bh5 b4 Bxb4 cxb4 Nxb4 Rxa8 Qxa8 g4 Bg6 Nc3 c6 Bg5 Nd7 Be7 Re8 Bxd6 Na6 Qb3 b5 Bxb5 cxb5 Nxb5 Qb7 Rb1 Qc6 Qa3 Ra8 Rc1 Qb6 Nc7 Ra7"""
HTML = Path(__file__).resolve().parents[1] / "preview" / "moves.html"


def itinerary():
    board = chess.Board()
    steps = []
    for san in LINE.split():
        move = board.parse_san(san)
        side = "White" if board.turn else "Black"
        piece = chess.piece_name(board.piece_type_at(move.from_square))
        dest = move.to_square
        note = "Move the " + piece + " to the highlighted square."
        if board.is_castling(move):
            rank = move.uci()[1]
            note = f"Castle short. Also move the rook from h{rank} to f{rank}."
        elif board.is_en_passant(move):
            taken = chess.square_name(dest + (-8 if board.turn else 8))
            note = f"En passant. Remove the pawn on {taken}."
        elif board.is_capture(move):
            taken = chess.piece_name(board.piece_type_at(dest))
            note = f"Capture the {taken} on {chess.square_name(dest)}."
        before = board.fen()
        old = board.piece_map()
        step = dict(side=side, piece=piece, san=board.san(move), uci=move.uci(),
                    note=note, before=before)
        board.push(move)
        changed = [sq for sq in chess.SQUARES if board.piece_at(sq) != old.get(sq)]
        step.update(after=board.fen(), changed=changed)
        steps.append(step)
    return steps


def read_board(frame):
    markers = detect_markers(frame)
    if len(markers) != 4:
        return None
    H, _ = compute_homography(markers)
    return warp(frame, H)


def gray_tiles(board):
    return cv2.cvtColor(all_squares(board).reshape(6400, 100, 3),
                        cv2.COLOR_BGR2GRAY).reshape(64, 100, 100)


def evaluate(reference, tiles, step):
    # Advisory only. Don't select the dataset by the detector under study.
    delta = cv2.absdiff(reference.reshape(-1, 100), tiles.reshape(-1, 100))
    scores = delta.reshape(64, -1).mean(axis=1)
    limit = max(3.0, float(np.median(scores)) + 1.5)
    weak = [chess.square_name(i) for i in step["changed"] if scores[i] < limit]
    return weak, float(scores.max())


def persist(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


class Session:
    def __init__(self, folder):
        self.folder = folder
        self.path = folder / "guided.json"
        self.steps = itinerary()
        self.lock = threading.Lock()
        self.sample = None
        self.error = None
        self.key = secrets.token_hex(16)
        self.settings = json.loads((folder / "camera.json").read_text())
        if self.path.exists():
            self.data = json.loads(self.path.read_text())
            if self.data["steps"] != self.steps:
                raise ValueError("The saved move list differs from this guide")
        else:
            with (folder / "captures.csv").open() as f:
                rows = list(csv.DictReader(f))
            if [r["label"] for r in rows[-2:]] != ["e2e4", "e7e5"]:
                raise ValueError("Expected verified opening e4 e5")
            records = [dict(file=r["file"], time=r["time"], sensor_ns=int(r["sensor_ns"]),
                            uci=r["label"]) for r in rows[-2:]]
            self.data = dict(steps=self.steps, start=rows[-3]["file"], records=records,
                             withdrawn=[], revision=0, finished=False)
            persist(self.path, self.data)
        self.reference = self.load_ref(self.data["records"][-1])

    def load_ref(self, record):
        im = cv2.imread(str(self.folder / record["file"]))
        return gray_tiles(read_board(im))

    def status(self):
        n = len(self.data["records"])
        s = dict(n=n, revision=self.data["revision"], finished=self.data["finished"],
                 ready=False, weak=[], message="Starting camera", key=self.key)
        if s["finished"]:
            s["message"] = "All 50 captures saved"
        elif n == len(self.steps):
            s["message"] = "Review the last move, then finish"
        elif self.error:
            s["message"] = self.error
        elif self.sample:
            ts, _, _, tiles, steady, _ = self.sample
            if time.monotonic() - ts > 2:
                s["message"] = "Waiting for live image"
            elif tiles is None:
                s["message"] = "Uncover all four markers"
            elif not steady:
                s["message"] = "Waiting for a still board"
            else:
                weak, peak = evaluate(self.reference, tiles, self.steps[n])
                if peak < 3:
                    s["message"] = "Waiting for your move"
                else:
                    s.update(ready=True, weak=weak, message=(
                        "Check " + ", ".join(weak) if weak else "Board still · ready to save"))
        return s

    def act(self, action, revision):
        # Called with the lock held so the saved image is the assessed sample.
        s = self.status()
        if revision != s["revision"] or s["finished"]:
            raise ValueError("Progress changed. Refresh the preview.")
        records = self.data["records"]
        n = len(records)
        update = dict(self.data, revision=revision + 1)
        ref = self.reference
        if action == "undo" and n > 2:
            ref = self.load_ref(records[-2])
            update.update(records=records[:-1], withdrawn=self.data["withdrawn"] + records[-1:])
        elif action == "finish" and n == len(self.steps):
            update["finished"] = True
        elif action in ("save", "confirm") and s["ready"]:
            if s["weak"] and action != "confirm":
                raise ValueError("Check the highlighted squares first.")
            if shutil.disk_usage(self.folder).free < 1024**3:
                raise ValueError("Less than 1 GiB free on the Pi")
            _, frame, meta, ref, _, _ = self.sample
            file = f"move-{n+1:02}-{uuid.uuid4().hex[:10]}.png"
            if not cv2.imwrite(str(self.folder / file), frame):
                raise OSError("Image write failed")
            record = dict(file=file, uci=self.steps[n]["uci"], weak=s["weak"], **meta)
            update["records"] = records + [record]
        else:
            raise ValueError(s["message"])
        persist(self.path, update)
        self.data, self.reference = update, ref

    def camera_loop(self):
        cam = None
        try:
            cam = PiCamera(lens_position=self.settings["LensPosition"])
            # Resume with the opening's settings, even if room light changed.
            cam._camera.set_controls({**self.settings, "ColourGains": tuple(self.settings["ColourGains"])})
            for _ in range(8):
                cam.capture()
            previous = None
            still_since = time.monotonic()
            while not self.data["finished"]:
                frame, m = cam.capture_with_metadata()
                now = time.monotonic()
                meta = dict(time=datetime.now().astimezone().isoformat(),
                            sensor_ns=m["SensorTimestamp"], exposure_us=m["ExposureTime"],
                            gain=m["AnalogueGain"], colour_gains=m["ColourGains"],
                            lens=m["LensPosition"])
                board = read_board(frame)
                tiles = gray_tiles(board) if board is not None else None
                if tiles is None or previous is None or np.abs(
                        tiles.astype(np.int16) - previous).mean(axis=(1, 2)).max() > 6:
                    still_since = now
                previous = tiles
                view = board[50:850, 50:850] if board is not None else frame
                jpg = cv2.imencode(".jpg", cv2.resize(view, (640, 640),
                                   interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 88])[1]
                with self.lock:
                    self.sample = (now, frame, meta, tiles, now-still_since >= .7, jpg.tobytes())
                time.sleep(.08)
        except Exception as exc:
            self.error = f"Camera stopped · {exc}"
            raise
        finally:
            if cam:
                cam.close()


def serve(session, port):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_body(self, body, kind, code=200):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def reply(self, data, code=200):
            self.send_body(json.dumps(data).encode(), "application/json", code)

        def do_GET(self):
            route = self.path.split("?")[0]
            if route == "/":
                return self.send_body(HTML.read_bytes(), "text/html; charset=utf-8")
            if route == "/moves":
                return self.reply(session.steps)
            if route == "/frame":
                sample = session.sample
                if sample:
                    return self.send_body(sample[-1], "image/jpeg")
                return self.send_error(503)
            if route == "/state":
                with session.lock:
                    state = session.status()
                return self.reply(state)
            self.send_error(404)

        def do_POST(self):
            if self.path != "/action" or self.headers.get("X-Guide") != session.key:
                return self.send_error(403)
            try:
                data = json.loads(self.rfile.read(min(1024, int(self.headers["Content-Length"]))))
                with session.lock:
                    session.act(data["action"], data["revision"])
                    result = session.status()
                self.reply(result)
            except (KeyError, TypeError, ValueError, OSError, cv2.error) as exc:
                self.reply({"error": str(exc)}, 409)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    if not session.data["finished"]:
        threading.Thread(target=session.camera_loop, daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--port", type=int, default=8095)
    args = parser.parse_args()
    serve(Session(args.folder), args.port)
