"""Loopback-only API. Every job and every readable file has an explicit route."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import re
import threading
from urllib.parse import parse_qs, urlsplit

from chessvision.squares import warp
from chessvision.live_models import MAX_MODEL_BYTES
from tools.lab import analysis, archive, bridge, catalog, games, library, protocols
from tools.lab.studio import Busy, jpeg
from tools.plot_motion import load_lock


WEB = Path(__file__).resolve().parents[2] / "preview"
ASSETS = {"": "live.html", "lab.css": "lab.css", "app.js": "app.js",
          "workspace.css": "workspace.css", "workspace.js": "workspace.js",
          "collect.css": "collect.css", "collect.js": "collect.js", "replay.js": "replay.js", "game.js": "game.js", "deployment.js": "deployment.js",
          "ui.js": "ui.js", "review.js": "review.js", "capture.js": "capture.js",
          "player.js": "player.js", "results.js": "results.js", "archive.js": "archive.js",
          "catalog.js": "catalog.js", "manage.js": "manage.js"}
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".csv": "text/csv; charset=utf-8",
         ".md": "text/markdown; charset=utf-8", ".json": "application/json",
         ".svg": "image/svg+xml", ".png": "image/png"}


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        pass

    def send(self, body, mime, status=200, download=None):
        self.send_response(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", mime)
        self.send_header("X-Content-Type-Options", "nosniff")
        policy = ("default-src 'self'; img-src 'self' blob: data:; object-src 'none'; "
                  "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if mime == TYPES[".svg"]:
            policy = "default-src 'none'; sandbox; frame-ancestors 'none'"
        self.send_header("Content-Security-Policy", policy)
        self.send_header("Content-Length", str(len(body)))
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()
        self.wfile.write(body)

    def json(self, data, status=200):
        self.send(json.dumps(data, allow_nan=False).encode(), TYPES[".json"], status)

    def get(self, path):
        studio = self.server.studio
        if path == "game":
            return self.json(studio.game.status())
        if path == "game/pgn":
            return self.send(studio.game.pgn().encode(), "application/x-chess-pgn; charset=utf-8",
                             download="chessvision-game.pgn")
        if path == "deployment":
            return self.json({"active": studio.models.status(), "versions": studio.models.versions()})
        if path == "deployment/m1":
            with bridge.connect({"op": "model-list"}, timeout=30) as stream:
                return self.json(bridge.receive(stream))
        if path in ASSETS:
            asset = WEB / ASSETS[path]
            return self.send(asset.read_bytes(), TYPES[asset.suffix])
        if path == "status":
            return self.json(studio.status())
        if path == "options":
            return self.json(dict(tests=protocols.TESTS, tools=protocols.TOOLS,
                                  labels=protocols.LABELS, board=games.measurements()))
        if path == "sessions":
            return self.json(games.listing())
        if path in ("camera.jpg", "board.jpg"):
            with studio.lock:
                data = studio.pictures.get(path[:-4])
            if data is None:
                return self.send(b"", "image/jpeg", 204)
            return self.send(data, "image/jpeg")
        params = parse_qs(urlsplit(self.path).query)
        if path in ("experiments", "experiments/"):
            return self.json(archive.listing(force=params.get("refresh") == ["1"],
                                             quick=params.get("quick") == ["1"]))
        parts = path.split("/")
        if parts[0] == "sessions" and len(parts) >= 2:
            key = parts[1]
            if len(parts) == 2:
                return self.json(studio.guided.detail(key))
            if (len(parts) == 4 and parts[2] in ("frame", "board", "candidate")
                    and re.fullmatch(r"[0-9]{1,6}", parts[3])):
                ticket = params.get("ticket", [""])[0]
                data = studio.guided.image(key, parts[2], int(parts[3]), ticket)
                return self.send(data, TYPES[".svg"] if parts[2] == "board" else "image/jpeg")
            raise FileNotFoundError
        if len(parts) >= 2 and parts[0] == "archive":
            key = catalog.checked(parts[1])
            if len(parts) == 2:
                return self.json(archive.detail(key))
            if len(parts) != 4 or parts[2] != "files" or not re.fullmatch("[0-9a-f]{24}", parts[3]):
                raise FileNotFoundError
            download = params.get("download") == ["1"]
            descriptor, data = bridge.artifact(key, parts[3], preview=not download)
            name = descriptor["name"]
            if (not re.fullmatch(r"[a-zA-Z0-9_.-]+", name) or Path(name).suffix not in catalog.EXTENSIONS
                    or descriptor["id"] != parts[3]):
                raise ValueError("Unexpected M1 result.")
            mime = TYPES[".json" if descriptor.get("table") else Path(name).suffix]
            return self.send(data, mime, download=f"{key}-{name}" if download else None)
        if len(parts) < 2 or parts[0] != "experiments":
            raise FileNotFoundError
        # A detail link can refer to any ID returned by the unified list.
        # Playback, local reports and mutations below still require a Pi lab ID.
        if len(parts) == 2:
            key = catalog.checked(parts[1])
            if (not library.RUN_ID.fullmatch(key) or
                    (not library.raw(key).is_dir() and not (library.folder(key) / "capture.json").exists())):
                return self.json(dict(archive.detail(key), local=False))
            meta = library.describe(key, detail=True)
            meta["review_digest"] = library.digest(meta["review"])
            return self.json(meta)
        key = library.checked_id(parts[1])
        if len(parts) == 4 and parts[2] in ("frame", "board") and re.fullmatch(r"\d{1,6}", parts[3]):
            index = int(parts[3])
            if index >= library.capture(key)["frames"]:
                raise FileNotFoundError
            frame = analysis.image_at(key, index)
            if parts[2] == "board":
                frame = warp(frame, load_lock(library.raw(key), "fixed"))
                return self.send(jpeg(frame, (720, 720)), "image/jpeg")
            return self.send(jpeg(frame, (960, 540)), "image/jpeg")
        if len(parts) == 4:
            version, name = parts[2:]
            asset = library.export_file(key, version, name)
            return self.send(asset.read_bytes(), TYPES[asset.suffix],
                             download=f"{key}-{version}-{name}" if name != "analysis.json" else None)
        raise FileNotFoundError

    def post(self, path):
        if self.headers.get("Origin") != "http://" + self.headers.get("Host", ""):
            return self.json({"error": "Use the local ChessVision page to make changes."}, 403)
        if path == "deployment/upload":
            if self.server.studio.automatic:
                raise Busy("Turn off automatic recognition before changing a model.")
            if (self.server.studio.status().get("job") or {}).get("state") == "running":
                raise Busy("Wait for the current capture or analysis to finish.")
            if self.headers.get_content_type() != "application/octet-stream" or self.headers.get("Transfer-Encoding"):
                raise ValueError("Choose an ONNX model.")
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_MODEL_BYTES:
                raise ValueError("Model file must be up to 64 MiB.")
            params = parse_qs(urlsplit(self.path).query)
            config = {key: params.get(key, [""])[0] for key in ("role", "name", "layout", "normalization", "crop", "output")}
            config.update(width=int(params.get("width", [0])[0]), height=int(params.get("height", [0])[0]))
            data = self.rfile.read(size)
            if len(data) != size:
                raise ValueError("Model upload was interrupted.")
            result = self.server.studio.models.install(config, data)
            self.server.studio.game.invalidate()
            return self.json(result)
        if (self.headers.get_content_type() != "application/json" or self.headers.get("Transfer-Encoding")
                or not 0 < int(self.headers.get("Content-Length", "0")) <= 65536):
            raise ValueError("Expected a small JSON request.")
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not isinstance(body, dict):
            raise ValueError("Expected an object.")
        studio = self.server.studio
        if path == "deployment/import":
            if studio.automatic:
                raise Busy("Turn off automatic recognition before changing a model.")
            with bridge.connect({"op": "model-file", "path": body.get("path")}, timeout=120) as stream:
                _, data = bridge.receive(stream, binary=True)
            result = studio.models.install(body.get("config", {}), data)
            studio.game.invalidate()
            return self.json(result)
        if path == "game/automatic":
            return self.json(studio.set_automatic(body.get("enabled")))
        if path == "deployment/activate":
            if studio.automatic:
                raise Busy("Turn off automatic recognition before changing a model.")
            result = studio.models.activate(body.get("role"), body.get("sha256"))
            studio.game.invalidate()
            return self.json(result)
        if path.startswith("game/") and path.count("/") == 1:
            return self.json(studio.game.action(path.split("/")[1], body))
        if path == "sessions":
            return self.json(studio.guided.start(body), 202)
        if path.startswith("sessions/") and path.count("/") == 2:
            _, key, action = path.split("/")
            library.session(key)
            if action == "resume-relock":
                return self.json(studio.guided.start(body, key, relock=True), 202)
            if action == "resume":
                return self.json(studio.guided.start(body, key), 202)
            if action in ("publish", "remove", "sync", "review"):
                return self.json(studio.submit("session-" + action, key, body), 202)
            return self.json(studio.guided.action(key, action, body))
        if path in ("reference", "capture", "refresh"):
            return self.json(studio.submit(path, body=body), 202)
        if path.startswith("archive/") and path.count("/") == 2:
            _, key, action = path.split("/")
            catalog.checked(key)
            if action in ("rename", "trash", "restore"):
                return self.json(studio.manage(key, action, body))
            if action == "analyze":
                return self.json(studio.submit("replay", key, body), 202)
            if action == "stop":
                studio.stop(key, body.get("token"))
                return self.json({"stopping": True})
        if path.startswith("experiments/") and path.count("/") == 2:
            _, key, action = path.split("/")
            library.checked_id(key)
            if action == "stop":
                studio.stop(key, body.get("token"))
                return self.json({"stopping": True})
            if action in ("review", "analyze", "publish", "remove"):
                return self.json(studio.submit(action, key, body), 200 if action == "review" else 202)
        raise FileNotFoundError

    def dispatch(self):
        host = self.headers.get("Host", "")
        try:
            if not re.fullmatch(r"(?:localhost|127\.0\.0\.1|\[::1\])(?::\d{1,5})?", host):
                return self.json({"error": "Open this app through localhost."}, 403)
            path = urlsplit(self.path).path.removeprefix("/")
            return self.get(path) if self.command == "GET" else self.post(path)
        except (ConnectionError, TimeoutError):
            return
        except FileNotFoundError:
            self.json({"error": "Recording or resource unavailable."}, 404)
        except bridge.Offline as exc:
            self.json({"error": str(exc)}, 503)
        except Busy as exc:
            self.json({"error": str(exc)}, 409)
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            self.json({"error": str(exc)}, 400)
        except Exception:
            logging.exception("Lab request failed")
            self.json({"error": "Could not process the request. Check the experiment and Pi storage."}, 500)

    do_GET = do_POST = dispatch


def server_for(studio, port=8096):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.studio = studio
    return server


def serve(studio, port=8096):
    with server_for(studio, port) as server:
        camera = threading.Thread(target=studio.camera_loop, daemon=True)
        camera.start()
        try:
            server.serve_forever()
        finally:
            studio.shutdown.set()
            studio.stop_capture.set()
            studio.stop_replay.set()
            camera.join(timeout=5)
