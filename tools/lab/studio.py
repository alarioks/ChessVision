"""Single camera owner and background jobs shared by all browser tabs."""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import logging
import queue
from secrets import token_hex
import shutil
import threading
import time

import cv2
import chess
import numpy as np

from tools import check_session, record_still, storage
from tools.lab import analysis, archive, bridge, games, library, protocols, publisher, reanalysis
from chessvision.live_game import LiveGame
from chessvision.live_models import LiveModels
from chessvision.change import References, compare_squares
from chessvision.recognition import predict_board
from chessvision.squares import all_squares
from tools.lab.guided import Guided


class Busy(RuntimeError):
    pass


def jpeg(frame, size):
    small = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
    ok, jpg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        raise OSError("Camera preview encoding failed.")
    return jpg.tobytes()


class Studio:
    def __init__(self, pipeline, camera_factory):
        self.lock = threading.RLock()
        self.pipeline = pipeline
        self.camera_factory = camera_factory
        self.commands = queue.Queue()
        self.shutdown = threading.Event()
        self.stop_capture = threading.Event()
        self.stop_replay = threading.Event()
        self.job = None
        self.managing = False
        self.live = {"state": "Starting camera"}
        self.pictures = {}
        self.guided = Guided(self)
        self.game = LiveGame()
        self.models = LiveModels()
        self.recognition = {"state": "waiting", "reason": "Select models to enable automatic recognition."}
        self.automatic = False
        self.inspect_running = False
        self.inspect_at = 0.0
        self.motion_generation = 0

    def status(self):
        with self.lock:
            return dict(self.live, job=self.job.copy() if self.job else None,
                        fresh=time.time() - self.live.get("updated_at", 0) < 3,
                        publisher=publisher.available(), free=shutil.disk_usage(".").free,
                        game=self.game.status(), models=self.models.status(),
                        recognition=dict(self.recognition), automatic=self.automatic)

    def set_automatic(self, enabled):
        if type(enabled) is not bool:
            raise ValueError("Choose whether automatic recognition is enabled.")
        with self.lock:
            selected = self.models.status()
            if enabled and not (selected["visibility"] and (selected["all13"] or
                                     (selected["occupancy"] and selected["piece"]))):
                raise ValueError("Select a visibility model and either all13 or occupancy plus piece models.")
            self.automatic = enabled
            self.game.invalidate()
            self.recognition = {"state": "waiting", "reason": "Checking the recorded position." if enabled
                                else "Automatic recognition is off."}
            return {"enabled": enabled}

    def _inspect(self, frame, timestamp, game, motion_generation):
        try:
            probabilities, readable, board, markers = predict_board(frame, self.models)
            with self.lock:
                if (not self.automatic or self.motion_generation != motion_generation or
                        not self.live.get("still") or not self.live.get("reference") or
                        not self.live.get("lighting_ok") or
                        time.time() - self.live.get("updated_at", 0) > 3):
                    self.game.cancel_pending()
                    self.recognition = {"state": "waiting", "reason": "The scene changed during inspection."}
                    return
                def lighting_check(before, after):
                    if self.pipeline.reference is None:
                        return False
                    empty_both = [square for square in chess.SQUARES
                                  if not before.piece_at(square) and not after.piece_at(square)]
                    if len({(square // 8 + square % 8) % 2 for square in empty_both}) < 2:
                        return False
                    measurement = compare_squares(self.pipeline.reference.squares,
                                                  all_squares(board), empty_both)
                    return bool(measurement["lighting_ok"])
                result = self.game.observe(probabilities, readable, timestamp,
                                           game["fen"], game["generation"], lighting_check)
                self.recognition = result
                if result["state"] == "accepted":
                    position = chess.Board(self.game.status()["fen"])
                    self.pipeline.reference = References(all_squares(board))
                    self.pipeline.empty = [square for square in chess.SQUARES if not position.piece_at(square)]
                    self.pipeline.corners = np.vstack([markers[i] for i in sorted(markers)]).copy()
        except Exception as exc:
            logging.exception("Live model inspection failed")
            with self.lock:
                self.game.cancel_pending()
                self.recognition = {"state": "error", "reason": str(exc)[:240] or "Model inference failed."}
        finally:
            with self.lock:
                self.inspect_running = False

    def idle(self):
        if self.managing or (self.job and self.job["state"] == "running"):
            raise Busy("Another job is running. Wait until it finishes.")

    def manage(self, key, action, body):
        with self.lock:
            self.idle()
            self.managing = True
        try:
            archive.manage(key, action, body)
            return {"saved": True}
        finally:
            with self.lock:
                self.managing = False

    def submit(self, kind, key=None, body=None):
        if kind == "replay":
            # Never hold the camera lock during an SSH round trip.
            with self.lock:
                self.idle()
            meta = archive.detail(key)
            if meta.get("trashed"):
                raise ValueError("Restore this experiment from Trash first.")
            if not meta["online"]:
                raise bridge.Offline(bridge.OFFLINE)
            if body.get("fingerprint") != meta.get("fingerprint"):
                raise ValueError("The recording changed. Refresh the catalog.")
            payload = reanalysis.options(meta, body)
        with self.lock:
            self.idle()
            if kind == "replay":
                self.stop_replay.clear()
            elif kind == "refresh":
                if not self.status()["fresh"]:
                    raise ValueError("The camera is already reconnecting. Wait for the feed to return.")
                payload = None
            elif kind in ("session-sync", "session-review"):
                session = games.Session.load(key)
                if kind == "session-review":
                    return check_session.review(session, body)
                meta, payload = session.meta, session
            elif kind in ("session-publish", "session-remove"):
                session = games.Session.load(key)
                meta = session.meta
                if not meta["complete"] or body.get("confirm") != key:
                    raise ValueError("Confirm the finished session first.")
                if kind == "session-remove" and not games.receipt_path(key).is_file():
                    raise ValueError("Verify this session on M1 before removing the Pi copy.")
                session.check_files()
                payload = None
            elif kind in ("reference", "capture"):
                live = self.status()
                if (not live["fresh"] or not live.get("still") or len(live.get("markers", [])) != 4
                        or live.get("alignment_error", 6) > 5):
                    raise ValueError("Keep all four markers visible and wait for the board to settle.")
                if kind == "capture":
                    if not record_still.PROFILE.is_file():
                        raise ValueError("The Pi needs data/camera/intrinsics.json before recording.")
                    if live["free"] <= record_still.RESERVE_BYTES + 10 * 1024**2:
                        raise ValueError("Free some disk space on the Pi before starting.")
                    payload = protocols.setup(body)
                    self.stop_capture.clear()
                    key = payload["id"]
                else:
                    if body.get("known_game") is True:
                        game = self.game.status()
                        if game["state"] not in ("active", "paused"):
                            raise ValueError("Start a game before using its empty squares.")
                        position = chess.Board(game["fen"])
                        payload = [square for square in chess.SQUARES if not position.piece_at(square)]
                        if len({(square // 8 + square % 8) % 2 for square in payload}) < 2:
                            raise ValueError("Choose known empty squares of both colours.")
                    else:
                        payload = protocols.empty_indices(body.get("empty"))
                    self.game.invalidate()
            else:
                meta = library.describe(key, detail=True)
                if meta["trashed"]:
                    raise ValueError("Restore this experiment from Trash first.")
                if not meta["local"]:
                    raise ValueError("Open the M1 catalog to reanalyze this recording.")
                if kind == "review":
                    if body.get("previous") != library.digest(meta["review"]):
                        raise Busy("This review changed in another tab. Refresh before editing.")
                    review = protocols.review(body, meta["times"])
                    library.save(library.folder(key) / "review.json", review)
                    return {"saved": True, "digest": library.digest(review)}
                if kind == "analyze":
                    payload = protocols.analysis_options(body, meta["frames"])
                elif kind in ("publish", "remove"):
                    if kind == "publish" and meta["stale"]:
                        raise ValueError("Run analysis again to include your latest review.")
                    if kind == "remove" and (not meta["published"] or body.get("confirm") != key):
                        raise ValueError("Confirm removal only after publishing the latest results.")
                    payload = None
                else:
                    raise ValueError("Unknown operation.")

            job = {"kind": kind, "id": key, "token": token_hex(8), "state": "running",
                   "message": "Starting…", "done": 0, "total": 1}
            if kind == "replay":
                job["options"] = payload
            if kind == "capture":
                job.update(phase="lock", name=payload["name"], steps=payload["steps"], move=payload["move"],
                           seconds=payload["seconds"], elapsed=0, saved=0)
            self.job = job
            if kind in ("capture", "reference", "refresh"):
                self.commands.put((kind, payload))
            else:
                threading.Thread(target=self.execute, args=(kind, meta, payload), daemon=True).start()
            return job.copy()

    def stop(self, key, token):
        with self.lock:
            job = self.job
            if (not job or job["kind"] not in ("capture", "replay") or job.get("saving")
                    or (job["state"], job["id"], job["token"]) != ("running", key, token)):
                raise Busy("This job can no longer be stopped.")
            if job["kind"] == "replay":
                self.stop_replay.set()
            else:
                self.stop_capture.set()

    def progress(self, message, done, total, **fields):
        with self.lock:
            if fields.get("saving") and self.stop_replay.is_set():
                raise reanalysis.Cancelled
            self.job.update(message=message, done=done, total=total, **fields)

    def finish(self, message, state="complete", **fields):
        with self.lock:
            self.job.update(state=state, message=message, **fields)

    def execute(self, kind, meta, payload):
        try:
            if kind == "session-sync":
                check_session.run(payload, self.progress)
                self.finish("Sync check saved.")
            elif kind == "replay":
                version = reanalysis.run(meta, payload, self.progress, self.stop_replay)
                archive.invalidate()
                self.finish("New results saved on M1.", version=version)
            elif kind == "analyze":
                version = analysis.analyze(meta, payload, self.progress)
                self.finish("Analysis saved.", version=version)
            elif kind in ("session-publish", "session-remove"):
                self.archive_session(kind, meta)
            else:
                self.archive(kind, meta)
        except reanalysis.Cancelled:
            self.finish("Reanalysis stopped. Previous reports are unchanged.", "cancelled")
        except Exception as exc:
            logging.exception("Experiment job failed")
            self.finish(str(exc) or "Operation failed. Retry from the experiment.", "failed")

    def archive_session(self, kind, meta):
        key = meta["id"]
        source = library.session(key)
        receipt = games.receipt_path(key)
        self.progress("Checking the guided session", 0, 4)
        digest = library.digest(storage.inventory(source))
        if kind == "session-remove":
            verified = library.read(receipt)
            if verified.get("raw") != digest or not verified.get("verified_at"):
                raise ValueError("Session changed since verification. Kept the Pi copy.")
            shutil.rmtree(source)
            library.save(receipt, dict(verified, released_at=games.now()))
            self.finish("Pi copy removed. The verified session is on M1.")
            return
        reply = publisher.exchange(dict(op="publish-session", id=key, name=meta["name"], raw=digest),
                                   self.progress)
        if reply.get("raw") != digest:
            raise ValueError("Archive mismatch. Kept the Pi copy.")
        library.save(receipt, dict(reply, summary=games.summary(meta), verified_at=games.now()))
        archive.invalidate()
        self.finish("Guided session verified with a fresh DVC restore on M1.")

    def archive(self, kind, meta):
        key, receipt = meta["id"], meta["receipt"]
        source = library.raw(key)
        if kind not in ("publish", "remove"):
            raise ValueError("Open the M1 catalog to reanalyze recordings.")
        self.progress("Checking files on the Pi", 0, 4)
        raw_digest = library.digest(storage.inventory(source))
        reports = library.digest(storage.inventory(library.folder(key)))
        if kind == "remove":
            if raw_digest != receipt["raw"] or reports != receipt["reports"]:
                raise ValueError("Files changed since publishing. Keep this copy and check the archive.")
            # The operator explicitly confirmed removal. Keep only the tiny
            # capture setup (for Repeat test) and the verification receipt.
            shutil.rmtree(source)
            for version in library.versions(key):
                shutil.rmtree(library.folder(key) / version)
            (library.folder(key) / "review.json").unlink(missing_ok=True)
            library.save(library.receipt_path(key), dict(receipt, released_at=datetime.now(timezone.utc).isoformat()))
            archive.invalidate()
            self.finish("Pi recording removed. Open the results on M1 for reanalysis.")
            return
        reply = publisher.exchange({"op": "publish", "id": key, "raw": raw_digest,
                                    "reports": reports, "name": library.display(key).get("name")}, self.progress)
        if reply.get("raw") != raw_digest or reply.get("reports") != reports:
            raise ValueError("Archive mismatch. Kept the Pi copy.")
        library.save(library.receipt_path(key), dict(
            reply, analysis=meta["latest"], review=library.digest(meta["review"]),
            verified_at=datetime.now(timezone.utc).isoformat()))
        archive.invalidate()
        # Also remember the new collection for an offline catalog after removal.
        archive.snapshot(force=True)
        self.finish("Published to M1 and verified with a fresh DVC restore.")

    def preview(self, frame, controls=None):
        start = time.monotonic()
        with self.lock:
            status, board = self.pipeline.update(frame, start, controls)
        pictures = {"camera": jpeg(frame, (960, 540))}
        if board is not None:
            pictures["board"] = jpeg(board, (720, 720))
        with self.lock:
            self.live = dict(status, processing_ms=(time.monotonic() - start) * 1000,
                             updated_at=time.time(), has_board=board is not None)
            self.pictures = pictures
            if (not status.get("still") or len(status.get("markers", [])) != 4 or
                    not status.get("reference") or not status.get("lighting_ok")):
                self.motion_generation += 1
                self.game.cancel_pending()
            game = self.game.status()
            if (self.automatic and game["state"] == "active" and status.get("still")
                    and status.get("reference") and status.get("lighting_ok") is True
                    and (not self.job or self.job["state"] != "running")
                    and not self.inspect_running and start - self.inspect_at >= 3):
                self.inspect_running = True
                self.inspect_at = start
                threading.Thread(target=self._inspect,
                                 args=(frame.copy(), start, game, self.motion_generation),
                                 daemon=True).start()
        return status

    def capture(self, camera, setup):
        key = setup["id"]
        seconds = setup["seconds"]
        paths = record_still.recording_paths(key, seconds, 1)
        controls = protocols.empty_indices(" ".join(setup["empty"]))

        def locking(image, count):
            if self.stop_capture.is_set():
                raise InterruptedError("Stopped before capture. No frames saved.")
            if count % 3 == 0:
                self.preview(image)
            self.progress("Locking the board. Keep your hands clear.", count, 30)

        def confirm_reference(image):
            if self.preview(image, controls).get("error"):
                raise ValueError("Setup changed before the first frame. Check the board and retry.")

        def recording(image, saved, elapsed):
            # Leave analysis for replay, so disk writes get priority and the raw pixels stay untouched.
            camera_jpg = jpeg(image, (960, 540))
            with self.lock:
                self.live = {"updated_at": time.time(), "state": "Recording", "recording": True}
                self.pictures = {"camera": camera_jpg}
                self.progress("Recording", min(seconds, elapsed), seconds, saved=saved,
                              phase="capture", elapsed=elapsed)

        record_still.record_open_camera(camera, paths, seconds, 1, on_lock=locking,
                                        on_first=confirm_reference, on_frame=recording,
                                        stop=self.stop_capture, experiment=setup)
        meta = library.index_recording(key)
        self.finish(f"Saved {meta['frames']} frames.", phase="saved")

    def camera_loop(self):
        refreshing = False
        while not self.shutdown.is_set():
            try:
                with closing(self.camera_factory()) as camera:
                    self.pipeline.reset()
                    while not self.shutdown.is_set():
                        try:
                            kind, payload = self.commands.get_nowait()
                        except queue.Empty:
                            kind, payload = None, None
                        if kind == "refresh":
                            with self.lock:
                                self.live = {"state": "Resetting focus, exposure and white balance…"}
                                self.pictures = {}
                                self.progress(self.live["state"], 0, 1)
                            refreshing = True
                            break  # Close the old camera before reopening and locking the controls.
                        if kind == "guided":
                            try:
                                self.guided.begin(camera, payload)
                            except Exception as exc:
                                logging.exception("Guided setup stopped")
                                with self.lock:
                                    self.guided.close(str(exc), "failed")
                            continue
                        if kind == "capture":
                            try:
                                self.capture(camera, payload)
                            except Exception as exc:
                                logging.exception("Capture failed")
                                self.finish(str(exc), "failed")
                            continue
                        started = time.monotonic()
                        frame = camera.capture()
                        status = self.preview(frame, payload)
                        self.guided.sample(frame, status)
                        if refreshing:
                            refreshing = False
                            self.finish("Camera reset. Set a new live reference when the board settles.")
                        if kind == "reference":
                            if "error" in status:
                                self.finish(status["error"], "failed")
                            else:
                                self.finish("Reference set. Inspect the aligned board for changes.")
                        self.shutdown.wait(max(0, .2 - (time.monotonic() - started)))
            except Exception:
                refreshing = False
                logging.exception("Camera disconnected")
                with self.lock:
                    self.live = {"state": "Camera unavailable. Close any other camera app. Retrying…"}
                    self.pictures = {}
                    if (self.job and self.job["state"] == "running"
                            and self.job["kind"] in ("reference", "capture", "refresh", "guided")):
                        if not self.commands.empty():
                            self.commands.get_nowait()
                        if self.guided.active():
                            self.guided.close("Camera disconnected. Saved sessions can be resumed.", "failed")
                        else:
                            self.finish("The camera was disconnected. Check it and try again.", "failed")
                self.shutdown.wait(3)
