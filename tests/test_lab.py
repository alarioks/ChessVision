"""Experiment contracts tested without hardware, credentials or a real archive."""

import csv
import http.client
import socket
import time
import threading
from unittest.mock import Mock
from xml.etree import ElementTree

import cv2
import pytest

from tests.synthetic import make_synthetic_view
from tools import record_still
from tools.lab import analysis, library, protocols, publisher
from tools.lab.studio import Busy, Studio
from tools.lab.web import server_for
from tools.live_preview import Pipeline


SETUP = {"name": "Hand over d4", "test": "hand", "confirmed": True, "empty": "a3 b3 g6 h6"}


class RecordingCamera:
    def __init__(self):
        self.clear = cv2.cvtColor(make_synthetic_view(1)[0], cv2.COLOR_GRAY2BGR)
        self.ticks = 0

    def capture(self):
        self.ticks += 1
        return self.clear.copy()

    def capture_with_metadata(self):
        frame = self.capture()
        if 36 <= self.ticks < 42:
            frame[320:520, 410:610] = (15, 40, 120)
        if self.ticks == 42:
            frame[:] = 127  # no markers
        return frame, {"SensorTimestamp": self.ticks * 200000000}

    def settings(self):
        return {"LensPosition": 1}


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    record_still.PROFILE.parent.mkdir(parents=True)
    library.save(record_still.PROFILE, {"image_size": [1024, 800], "dist": [0] * 5,
                 "K": [[1200, 0, 512], [0, 1200, 400], [0, 0, 1]]})
    camera = RecordingCamera()
    monkeypatch.setattr(record_still, "monotonic", lambda: camera.ticks / 5)
    setup = protocols.setup(SETUP)
    key = setup["id"]
    callbacks = []
    record_still.record_open_camera(camera, record_still.recording_paths(key, 4, 1), 4, 1,
                                    experiment=setup,
                                    on_frame=lambda _frame, n, t: callbacks.append((n, t)))
    meta = library.experiments()["items"][0]  # also recovers a missing index after restart
    assert meta["id"] == key
    assert callbacks[-1] == (20, 4)
    return key


def test_real_pipeline_uses_timestamps_motion_labels_and_frozen_reference(session):
    key = session
    meta = library.capture(key)
    review = protocols.review({"intervals": [
        {"start": 1.21, "end": 2.2, "label": "obstructed", "squares": "d4 e4"},
        {"start": 2.4, "end": 4, "label": "unchanged"},
    ]}, meta["times"])
    library.save(library.folder(key) / "review.json", review)
    version = analysis.analyze(meta, protocols.analysis_options({"tools": list(protocols.TOOLS)}, 20), Mock())
    result = library.read(library.export_file(key, version, "analysis.json"))
    rows = result["rows"]
    assert [r["seconds"] for r in rows] == meta["times"]
    plot = ElementTree.parse(library.export_file(key, version, "plot.svg"))
    assert len(plot.findall(".//{*}path[@stroke='#006f63']")) == 5
    assert result["name"] == SETUP["name"] and result["exports"] == sorted(library.EXPORTS)
    assert rows[0]["still"] is None
    assert rows[10]["still"] and "d4" in rows[10]["candidates"]
    assert not rows[10]["pilot_clear"]
    assert not rows[11]["aligned"] and "scores" not in rows[11]
    assert rows[12]["still"] is None and rows[-1]["still"]
    assert rows[-1]["candidates"] == []
    assert result["summary"]["skipped"] == 1
    assert result["summary"]["windows"][0]["complete"] == [5, 5]
    with library.export_file(key, version, "scores.csv").open() as f:
        assert len(list(csv.DictReader(f))) == 20
    selected = protocols.analysis_options({"tools": ["motion"], "alignment": "fixed"}, 20)
    new = analysis.analyze(meta, selected, Mock())
    assert new != version and len(library.versions(key)) == 2
    fixed = library.read(library.export_file(key, new, "analysis.json"))
    assert fixed["rows"][11]["aligned"] and fixed["rows"][11]["markers"] == 0
    assert "scores" not in fixed["rows"][0] and "peak" not in fixed["rows"][0]
    assert not library.describe(key)["stale"]
    library.save(library.folder(key) / "review.json", dict(review, notes="new evidence"))
    assert library.describe(key)["stale"]


def test_manual_windows_exclude_unknowns_and_do_not_treat_missing_data_as_a_pass():
    rows = [{"seconds": i, "aligned": True, "markers": 4, "lighting_ok": health,
             "candidates": candidates, "pilot_clear": cleared}
            for i, (health, candidates, cleared) in enumerate([
                (True, ["d4"], False), (False, [], False), (True, ["e2", "e4"], True),
                (True, ["a1"], None), (True, [], False), (True, [], True)])]
    review = {"intervals": [
        {"start": 0, "end": 1, "label": "obstructed", "squares": "d4"},
        {"start": 2, "end": 2, "label": "move", "squares": ""},
        {"start": 3, "end": 3, "label": "uncertain", "squares": ""},
        {"start": 4, "end": 5, "label": "unchanged", "squares": ""},
    ]}
    report = analysis.summarize(rows, review, "e2e4")
    first, move, uncertain, last = report["windows"]
    assert first["coverage"] == [1, 1] and first["usable"] == 1
    assert move["coverage"] == [2, 2] and move["pilot_clear_delay"] == 0
    assert "coverage" not in uncertain and last["false_candidates"] == [0, 2]
    assert report["pilot"] == [2, 5]
    assert report["visibility"]["pilot_clear"] == {"false_clear": [0, 2], "missed_readable": [1, 3]}
    assert rows[2]["affected"] == "e2 e4"


@pytest.mark.parametrize("changes", [
    {"confirmed": False}, {"test": "../"}, {"test": "custom", "seconds": 0},
    {"empty": "a3 c3"}, {"test": "move", "move": "e2 a3"}, {"test": "pause", "move": "e2e2"},
])
def test_unsafe_setups_are_rejected(changes):
    with pytest.raises(ValueError):
        protocols.setup(dict(SETUP, **changes))


def test_review_concurrency_and_disjoint_labels(session):
    studio = Studio(Pipeline(), None)
    review = {"intervals": [{"start": 0, "end": 1, "label": "uncertain"}],
              "previous": library.digest(library.annotations(session))}
    studio.submit("review", session, review)
    with pytest.raises(Busy):
        studio.submit("review", session, review)
    with pytest.raises(ValueError, match="overlap"):
        protocols.review({"intervals": review["intervals"] * 2}, [0.5])
    with pytest.raises(ValueError, match="available"):
        protocols.analysis_options({"tools": ["shutdown"]}, 20)
    with pytest.raises(ValueError):
        library.raw("../lab-123")


def test_unverified_cleanup_fails_and_changed_files_survive(session, monkeypatch):
    studio = Studio(Pipeline(), None)
    studio.job = {}
    meta = library.describe(session, detail=True)
    with pytest.raises(ValueError):
        studio.submit("remove", session, {"confirm": session})
    monkeypatch.setattr(publisher, "exchange", lambda req, _: {"raw": "wrong"})
    with pytest.raises(ValueError):
        studio.archive("publish", meta)
    assert not library.receipt_path(session).exists()
    monkeypatch.setattr(publisher, "exchange", lambda req, _: {**req, "files": 25})
    studio.archive("publish", meta)
    meta = library.describe(session, detail=True)
    assert meta["published"]
    source = library.raw(session)
    extra = source / "late.txt"
    extra.write_text("A new observation")
    with pytest.raises(ValueError, match="changed"):
        studio.archive("remove", meta)
    assert extra.exists()
    extra.unlink()
    studio.archive("remove", meta)
    assert not source.exists()
    assert library.describe(session)["published"]
    assert library.capture(session)["frames"] == 20


def test_browser_origin_and_frame_access(session):
    with server_for(Studio(Pipeline(), None), port=0) as server:
        host = f"127.0.0.1:{server.server_port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def request(method, path, origin="http://" + host):
            conn = http.client.HTTPConnection(host, timeout=2)
            try:
                conn.request(method, path, "{}", {"Content-Type": "application/json", "Origin": origin})
                response = conn.getresponse()
                return response.status, response.read()
            finally:
                conn.close()
        try:
            assert request("POST", "/capture", "http://attacker.example")[0] == 403
            assert request("POST", "/capture")[0] == 400  # no fresh frame
            assert request("GET", "/experiments/../frame/0")[0] == 400
            path = f"/experiments/{session}"
            status, body = request("GET", path + "/frame/1")
            assert status == 200 and body.startswith(b"\xff\xd8")
            assert request("GET", path + "/frame/20")[0] == 404
            assert request("GET", path + "/../camera.json")[0] == 400
            assert request("GET", "/experiments")[0] == 200
        finally:
            server.shutdown()


def test_recovery_clock_starts_at_first_readable_frame_after_transition():
    rows = [{"seconds": t, "aligned": True, "markers": 4, "pilot_clear": clear}
            for t, clear in enumerate([True, True, False, False, True])]
    review = protocols.review({"intervals": [
        {"start": 0, "end": 0, "label": "obstructed"},
        {"start": 1, "end": 2, "label": "uncertain"},
        {"start": 3, "end": 4, "label": "move"},
    ]}, [0, 1, 2, 3, 4])
    result = analysis.summarize(rows, review)
    assert result["visibility"] == {"pilot_clear": {"false_clear": [1, 1], "missed_readable": [1, 2]}}
    assert result["windows"][-1]["pilot_clear_delay"] == 1


def test_no_concurrent_job_or_stale_stop_token(session):
    studio = Studio(Pipeline(), None)
    studio.live = dict(updated_at=time.time(), still=True, alignment_error=1, markers=[0, 1, 2, 3])
    job = studio.submit("capture", body=SETUP)
    with pytest.raises(Busy):
        studio.submit("analyze", session, {"tools": ["motion"]})
    with pytest.raises(Busy):
        studio.stop(job["id"], "expired")
    assert not studio.stop_capture.is_set()
    studio.stop(job["id"], job["token"])
    assert studio.stop_capture.is_set()


def test_capture_interruption_preserves_completed_frames(session, monkeypatch):
    camera = RecordingCamera()
    monkeypatch.setattr(record_still, "monotonic", lambda: camera.ticks / 5)
    original = camera.capture_with_metadata

    def disconnect():
        if camera.ticks >= 33:
            raise OSError("Unplugged")
        return original()

    monkeypatch.setattr(camera, "capture_with_metadata", disconnect)
    capture = protocols.setup(SETUP)
    key = capture["id"]
    paths = record_still.recording_paths(key, 4, 1)
    record_still.record_open_camera(camera, paths, 4, 1, experiment=capture)
    meta = library.capture(key)
    assert meta["frames"] == 3 and meta["stopped_early"] and meta["interruption"]
    assert analysis.image_at(key, 2).shape == (800, 1024, 3)
    assert not paths[1].exists()


def test_bad_reference_leaves_no_empty_experiment(session, monkeypatch):
    camera = RecordingCamera()
    monkeypatch.setattr(record_still, "monotonic", lambda: camera.ticks / 5)
    capture = protocols.setup(SETUP)
    paths = record_still.recording_paths(capture["id"], 3, 1)
    with pytest.raises(ValueError, match="Unsteady"):
        record_still.record_open_camera(camera, paths, 3, 1, experiment=capture,
                                        on_first=Mock(side_effect=ValueError("Unsteady")))
    assert not any(path.exists() for path in paths)


def test_old_restore_request_cannot_materialize_an_archive(session, monkeypatch):
    studio = Studio(Pipeline(), None)
    studio.job = {}
    monkeypatch.setattr(publisher, "exchange", lambda req, _: req)
    studio.archive("publish", library.describe(session, detail=True))
    studio.archive("remove", library.describe(session, detail=True))
    meta = library.describe(session, detail=True)
    staging = library.STATE / f"restore-{session}"
    staging.mkdir()
    (staging / "partial.png").write_bytes(b"incomplete")
    with pytest.raises(ValueError, match="M1 catalog"):
        studio.archive("restore", meta)
    with pytest.raises(ValueError, match="Unknown archive operation"):
        publisher.perform({"op": "restore", "id": session}, Mock())
    assert not library.raw(session).exists() and library.receipt_path(session).exists()


def test_publisher_releases_a_silent_link_even_while_copying(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(publisher, "EXPIRE", .4)
    publisher.SOCKET.parent.mkdir(parents=True)
    with socket.socket(socket.AF_UNIX) as server, socket.socket(socket.AF_UNIX) as browser:
        server.bind(str(publisher.SOCKET))
        server.listen(1)
        m1, pi = socket.socketpair()
        with m1, pi, pi.makefile("wb") as out:
            m1.settimeout(2)
            browser.settimeout(2)
            thread = threading.Thread(target=publisher.forward, args=(server, pi, out), daemon=True)
            thread.start()
            browser.connect(str(publisher.SOCKET))
            browser.sendall(b'{"op":"publish"}\n')
            assert m1.recv(200) == b'{"op":"publish"}\n'
            m1.sendall(b'{"heartbeat":true}\n{"step":1,')
            m1.sendall(b'"total":4}\n{"heartbeat":true}\n')
            assert browser.recv(200) == b'{"step":1,"total":4}\n'
            assert publisher.available()
            # Keep TCP open but send no more traffic, as when a laptop sleeps.
            thread.join(2)
            assert not thread.is_alive()
            assert browser.recv(200) == b""
            assert not publisher.available()


def test_reset_camera_reopens_and_clears_reference_without_mutating_capture(session):
    events = []
    reopened = threading.Event()

    class Camera(RecordingCamera):
        def __init__(self):
            super().__init__()
            events.append("open")

        def close(self):
            events.append("close")

    class TestStudio(Studio):
        def finish(self, message, *args, **kwargs):
            super().finish(message, *args, **kwargs)
            if self.job["kind"] == "refresh":
                reopened.set()

    studio = TestStudio(Pipeline(), Camera)
    with pytest.raises(ValueError):
        studio.submit("refresh")
    thread = threading.Thread(target=studio.camera_loop, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 8
        while not studio.status()["fresh"]:
            if time.monotonic() > deadline:
                pytest.fail("camera startup timed out")
            studio.shutdown.wait(.02)
        studio.submit("refresh")
        assert reopened.wait(5)
        status = studio.status()
        assert events == ["open", "close", "open"]
        assert status["fresh"] and not status["reference"] and status["job"]["state"] == "complete"
        assert library.capture(session)["frames"] == 20
    finally:
        studio.shutdown.set()
        thread.join(2)
    assert events[-1] == "close"
