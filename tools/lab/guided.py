"""Guided capture inside the workspace's one camera loop. No second camera or auto-accept."""

from __future__ import annotations

from secrets import token_hex
import time

import cv2

from chessvision.board import check_bump, lock
from tools import check_session, record_still
from tools.lab import games, library
from tools.lock_board import capture_frames


class Guided:
    def __init__(self, studio):
        self.studio = studio
        self.session = None
        self.photos = []
        self.next_sample = 0.0

    def active(self, key=None):
        job = self.studio.job
        return (job is not None and job["kind"] == "guided" and job["state"] == "running"
                and (key is None or job["id"] == key))

    def start(self, body, key=None, *, relock=False):
        """Queue locking on the camera thread. Never let browser labels determine a ply."""
        with self.studio.lock:
            self.studio.idle()
            status = self.studio.status()
            if not status["fresh"] or len(status.get("markers", [])) != 4 or status.get("alignment_error", 6) > 5:
                raise ValueError("Show all four markers with alignment error at most 5 px.")
            if not record_still.PROFILE.is_file():
                raise ValueError("The Pi needs data/camera/intrinsics.json before recording.")
            if status["free"] <= record_still.RESERVE_BYTES + 10 * 1024**2:
                raise ValueError("Free some disk space on the Pi before starting.")
            if key is None:
                prepared = games.prepare(body)
                meta = prepared[0]
                key = meta["id"]
                self.session = None
            else:
                self.session = games.Session.load(key)
                meta = self.session.meta
                if meta["complete"] or games.receipt_path(key).exists():
                    raise ValueError("A finished session cannot be resumed.")
                prepared = "relock" if relock else None
            self.photos = []
            self.studio.stop_capture.clear()
            self.studio.job = dict(kind="guided", id=key, token=token_hex(8), version=0, state="running",
                                   phase="lock", name=meta["name"], message="Checking the board lock",
                                   done=0, total=30 if prepared else 1, ply=len(meta["decisions"]))
            self.studio.commands.put(("guided", prepared))
            return self.studio.job.copy()

    def begin(self, camera, prepared):
        studio = self.studio
        intrinsics = library.read(record_still.PROFILE)
        frames = capture_frames(camera, intrinsics["image_size"])
        relocking = prepared == "relock"
        if not prepared or relocking:
            session = self.session
            if library.read(session.path / "intrinsics.json") != intrinsics:
                raise ValueError("Calibration changed. Use the original calibration or start a new session.")
            if library.digest(session.board["geometry"]) != library.digest(games.measurements()):
                raise ValueError("Board settings changed. Restore them before resuming.")
        if prepared:
            def observations():
                for n, frame in enumerate(frames, 1):
                    if studio.stop_capture.is_set() or studio.shutdown.is_set():
                        raise InterruptedError("Setup cancelled before recording.")
                    if n % 3 == 0:
                        studio.preview(frame)
                    studio.progress("Locking the board. Keep your hands clear.", n, 30)
                    yield frame

            board = lock(observations(), intrinsics["K"], intrinsics["dist"])
            board["image_size"] = intrinsics["image_size"]
            if board["homography_error_warp_px"] > 5:
                raise ValueError("The board lock is inaccurate. Check the markers and try again.")
            image = camera.capture()
            self.check_frame(image, board)
        else:
            image = next(frames)
            self.check_frame(image, session.board)

        with studio.lock:
            if studio.stop_capture.is_set():
                raise InterruptedError("Setup cancelled.")
            if relocking:
                board.update(time=games.now(), geometry=games.measurements())
                entry = dict(first_frame=session.meta.get("next_frame", 0), board=board)
                session.commit(relocks=[*session.meta.get("relocks", []), entry])
            elif prepared:
                self.session = games.Session.create(prepared, board, intrinsics, camera.settings())
            else:
                resume = dict(time=games.now(), ply=session.ply, camera=camera.settings())
                session.commit(resumes=[*session.meta["resumes"], resume])
            # Step 5's live reference may predate a board move. Don't draw its overlays here.
            studio.pipeline.reset()
            self.advance()
            if not self.session.ply:
                studio.job["suspect"] = games.check_middle(image, self.session.board)

    @staticmethod
    def check_frame(image, board):
        if list(image.shape[:2][::-1]) != board["image_size"]:
            raise ValueError("Capture size differs from the board lock.")
        moved, drift = check_bump(image, board)
        if drift is None:
            raise ValueError("Show all four markers and try again.")
        if moved:
            raise ValueError(f"Board moved by {drift:.1f} px. Restore the locked position before capture.")

    def phase(self, name, message, **extra):
        job = self.studio.job
        job.update(phase=name, message=message, version=job["version"] + 1, **extra)

    def advance(self, problem=""):
        self.photos = []
        index = self.session.ply
        steps = self.session.steps
        done = index == len(steps)
        self.phase("end" if done else "live",
                   "Review the session" if done else steps[index]["san"], ply=index,
                   done=index, total=len(steps), candidate=None, suspect=[], problem=problem, moving=False)

    def sample(self, frame, status):
        """Only the camera thread calls this. A burst stays in RAM until reviewed."""
        with self.studio.lock:
            job = self.studio.job
            if not self.active() or job["phase"] != "sampling" or time.monotonic() < self.next_sample:
                return
            try:
                timestamp = games.now()
                self.check_frame(frame, self.session.board)
                if status.get("alignment_error", 6) > 5:
                    raise ValueError("Check alignment before capturing this position.")
                ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
                if not ok:
                    raise ValueError("Unable to encode this frame.")
                self.photos.append((timestamp, encoded.tobytes()))
                self.next_sample = time.monotonic() + 1.0
                job["moving"] |= not status.get("still", False)
                if not self.session.ply:
                    job["suspect"] = sorted(set(job["suspect"]) | set(games.check_middle(frame, self.session.board)))
                if len(self.photos) == self.session.meta["samples"]:
                    self.phase("review", "Inspect the captured position", candidate=token_hex(8))
                else:
                    job["message"] = f"Captured {len(self.photos)}. Keep the position clear."
            except (ValueError, cv2.error) as exc:
                self.advance(str(exc))

    def action(self, key, action, body):
        with self.studio.lock:
            job = self.studio.job
            if (not self.active(key) or body.get("token") != job["token"]
                    or body.get("version") != job["version"]):
                raise ValueError("This session changed in another tab. Check the current position.")
            phase = job["phase"]
            if action == "relock" and phase == "live":
                self.phase("lock", "Relocking the board", done=0, total=30)
                self.studio.commands.put(("guided", "relock"))
            elif action == "pause":
                if phase == "lock":
                    self.studio.stop_capture.set()
                else:
                    self.close("Session paused. Saved positions are on the Pi.")
            elif action == "capture" and phase == "live":
                if not self.studio.status()["fresh"]:
                    raise ValueError("Wait for the Pi camera to reconnect.")
                self.next_sample = 0
                self.phase("sampling", "Capturing a position", problem="", suspect=[])
            elif action == "retake" and phase in ("sampling", "review"):
                self.advance()
            elif body.get("confirmed") is not True:
                raise ValueError("Confirm the decision before changing the session.")
            elif action == "accept" and phase == "review" and body.get("candidate") == job["candidate"]:
                self.session.decide(self.photos)
                self.advance()
            elif action == "skip" and phase == "live":
                self.session.decide([])
                self.advance()
            elif action == "undo" and phase in ("live", "end"):
                self.session.undo()
                self.advance()
            elif action == "finish" and phase == "end":
                self.session.finish()
                self.close("Session saved. Review the recorded positions.")
            else:
                raise ValueError("This action is no longer available. Check the current position.")
            return job.copy()

    def close(self, message, state="complete"):
        self.photos = []
        self.session = None
        self.studio.finish(message, state, phase="closed", candidate=None)

    def detail(self, key):
        library.session(key)
        with self.studio.lock:
            if self.active(key):
                job = self.studio.job.copy()
                if job["phase"] == "lock":
                    return dict(id=key, name=job["name"], job=job)
                return dict(self.session.describe(), job=job)
            if not library.session(key).exists():
                if games.receipt_path(key).is_file():
                    return dict(library.read(games.receipt_path(key))["summary"], published=True, local=False)
                last = self.studio.job
                if last and last["kind"] == "guided" and last["id"] == key:
                    return dict(id=key, job=last.copy())
                raise FileNotFoundError
        session = games.Session.load(key)
        report = check_session.current(session)
        return dict(session.describe(), sync=report, sync_version=library.digest(report))

    def image(self, key, kind, index, candidate=None):
        folder = library.session(key)
        with self.studio.lock:
            if kind == "candidate":
                if (not self.active(key) or self.studio.job.get("candidate") != candidate
                        or index >= len(self.photos)):
                    raise FileNotFoundError
                return self.photos[index][1]
            session = self.session if self.active(key) else None
        if session is None:
            session = games.Session.load(key)
        if kind == "board" and index < len(session.steps):
            return games.position_svg(session.steps[index])
        if kind == "frame" and any(index == p["frame"] for d in session.meta["decisions"] for p in d["frames"]):
            return games.frame_path(folder, index).read_bytes()
        raise FileNotFoundError
