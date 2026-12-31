"""Step 6.4 contracts. Use a synthetic camera and an isolated temporary working tree."""

import csv
from http.client import HTTPConnection
import json
import threading
import time
from unittest.mock import Mock
from xml.etree import ElementTree

import chess
import cv2
import numpy as np
import pytest

from tests.synthetic import make_synthetic_view
from tools import record_game, record_still, storage
from tools.lab import games, library, publisher
from tools.lab.studio import Busy, Studio
from tools.lab.web import server_for
from tools.live_preview import Pipeline


SETUP = dict(name="Daylight 01", file="train_01.pgn", confirmed=True, position="Fixed", set="35 mm board")
INTRINSICS = {"image_size": [1024, 800], "dist": [0] * 5,
              "K": [[1200, 0, 512], [0, 1200, 400], [0, 0, 1]]}


class Camera:
    def __init__(self):
        self.frame = cv2.cvtColor(make_synthetic_view(1)[0], cv2.COLOR_GRAY2BGR)

    def capture(self):
        return self.frame.copy()

    def settings(self):
        return {"LensPosition": 1.25}


@pytest.fixture
def rig(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    library.save(record_still.PROFILE, INTRINSICS)
    camera = Camera()
    studio = Studio(Pipeline(), None)
    studio.preview(camera.capture())
    return studio, camera


def start(rig, body=SETUP, key=None):
    studio, camera = rig
    studio.preview(camera.capture())
    job = studio.guided.start(body, key)
    kind, prepared = studio.commands.get_nowait()
    assert kind == "guided" and job["phase"] == "lock"
    studio.guided.begin(camera, prepared)
    return job["id"]


def act(studio, command, **overrides):
    job = studio.job
    body = dict(job, confirmed=True)
    body.update(overrides)
    return studio.guided.action(job["id"], command, body)


def take(rig):
    studio, camera = rig
    act(studio, "capture")
    image = camera.capture()
    studio.guided.sample(image, studio.preview(image))
    assert studio.job["phase"] == "review"
    return studio.job["candidate"]


def read_rows(folder):
    with (folder / "frames.csv").open() as f:
        return list(csv.DictReader(f))


def test_all_pilot_instructions_and_split_assignment_follow_moves():
    pilots = games.pilots()
    assert len(pilots) == 6
    assert sum(len(steps)-1 for _, _, steps in pilots.values()) == 349
    for item, source, steps in pilots.values():
        meta, _, same = games.prepare(dict(SETUP, file="renamed.pgn", pgn=source))
        assert (meta["split"], meta["lighting"], meta["file"]) == (item["split"], item["lighting"], item["file"])
        assert meta["game_id"] == item["game_id"] and same == steps
        board = chess.Board()
        for step in steps[1:]:
            move = board.parse_uci(step["uci"])
            if board.is_castling(move):
                assert len(step["changed"]) == 4
                rook = "h" if board.is_kingside_castling(move) else "a"
                assert "rook from " + rook in step["instruction"]
            if board.is_en_passant(move):
                assert len(step["changed"]) == 3
                assert "Remove the pawn on " + step["uci"][2] + step["uci"][1] in step["instruction"]
            if move.promotion:
                assert chess.piece_name(move.promotion) in step["instruction"]
            board.push(move)
            assert board.fen() == step["fen"]
    step = pilots["train_04.pgn"][2][63]
    assert "white knight" in step["instruction"] and "rook on f8" in step["instruction"]
    assert "rook from a1 to d1" in pilots["train_03.pgn"][2][23]["instruction"]
    assert "rook from a8 to d8" in pilots["train_02.pgn"][2][24]["instruction"]


@pytest.mark.parametrize("change", [
    {"confirmed": 1}, {"file": "../train_01.pgn"}, {"samples": True}, {"samples": 4},
    {"set": ""}, {"position": "one\ntwo"}, {"lighting": "room"}, {"pgn": "1. e4 -- *"},
    {"pgn": "1. e4 e5 *\n\n1. d4 *"}, {"pgn": "1. e5 *"},
    {"pgn": '[FEN "8/8/8/8/8/8/K7/7k w - - 0 1"]\n\n1. Kb3 *'}
])
def test_invalid_guides_rejected(change):
    with pytest.raises(ValueError):
        games.prepare(dict(SETUP, **change))


def test_setup_screening_uses_same_colour_middle_squares_only():
    from chessvision.config import square_box_px, square_index
    image = np.zeros((900, 900, 3), np.uint8)
    for i in range(64):
        x, y, right, bottom = square_box_px(i)
        image[y:bottom, x:right] = 185 if (i//8 + i%8)%2 else 70
    lock = {"H": np.eye(3)}
    assert games.check_middle(image, lock) == []
    for square in ["c2", "d5", "e3"]:
        x, y, *_ = square_box_px(square_index(square))
        image[y+19:y+81, x+19:x+81] = 245
    assert games.check_middle(image, lock) == ["d5", "e3"]


def test_controls_guard_the_camera_and_the_exact_reviewed_photo(rig):
    studio, camera = rig
    key = start(rig)
    folder = library.session(key)
    with pytest.raises(Busy):
        studio.submit("refresh", body={})
    with pytest.raises(Busy):
        studio.guided.start(SETUP)
    with pytest.raises(ValueError):
        act(studio, "skip")
    with pytest.raises(ValueError):
        act(studio, "accept")
    ticket = take(rig)
    previous = studio.job.copy()
    photo = studio.guided.image(key, "candidate", 0, ticket)
    assert read_rows(folder) == []
    assert not list((folder / "frames").iterdir())
    with pytest.raises(ValueError):
        act(studio, "accept", confirmed=False)
    with pytest.raises(ValueError):
        act(studio, "accept", candidate="wrong")
    act(studio, "retake")
    with pytest.raises(FileNotFoundError):
        studio.guided.image(key, "candidate", 0, ticket)
    camera.frame[320:390, 490:550] = 65
    ticket = take(rig)
    with pytest.raises(ValueError, match="another tab"):
        studio.guided.action(key, "accept", dict(previous, confirmed=True))
    correct = studio.guided.image(key, "candidate", 0, ticket)
    assert correct != photo
    old = act(studio, "accept")
    assert old["ply"] == 1 and old["message"] == "1. b3"
    with pytest.raises(ValueError):
        act(studio, "accept")
    assert (folder / "frames/0000.jpg").read_bytes() == correct == studio.guided.image(key, "frame", 0)
    assert cv2.imread(str(folder / "frames/0000.jpg")).shape == camera.frame.shape
    assert library.read(folder / "intrinsics.json") == INTRINSICS
    assert library.read(folder / "camera.json") == camera.settings()
    board = library.read(folder / "board.json")
    assert board["geometry"]["marker_gap_mm"] == 4 and board["image_size"] == [1024, 800]
    assert read_rows(folder)[0]["fen"] == chess.STARTING_FEN


def test_burst_skip_undo_and_restart_do_not_shift_later_labels(rig):
    studio, camera = rig
    key = start(rig, dict(SETUP, pgn="1. e4 e5 *", lighting="lamp", samples=3))
    folder = library.session(key)

    def burst():
        act(studio, "capture")
        for i in range(3):
            studio.guided.next_sample = 0
            studio.guided.sample(camera.capture(), studio.live)
            if i < 2:
                assert studio.job["phase"] == "sampling"
                with pytest.raises(ValueError):
                    act(studio, "accept")
                studio.guided.sample(camera.capture(), studio.live)
                assert len(studio.guided.photos) == i+1
        act(studio, "accept")

    burst()
    burst()
    act(studio, "undo")
    assert len(read_rows(folder)) == 3
    with pytest.raises(FileNotFoundError):
        studio.guided.image(key, "frame", 3)
    act(studio, "skip")
    act(studio, "pause")
    studio = Studio(Pipeline(), None)
    assert studio.guided.detail(key)["skipped"] == [1]
    start((studio, camera), key=key)
    assert studio.job["ply"] == 2 and studio.job["message"] == "1...e5"
    burst()
    assert studio.job["phase"] == "end"
    act(studio, "finish")
    rows = read_rows(folder)
    assert [int(r["frame"]) for r in rows] == [0, 1, 2, 6, 7, 8]
    assert [r["ply"] for r in rows] == ["0"]*3 + ["2"]*3
    expected = chess.Board()
    expected.push_san("e4")
    expected.push_san("e5")
    assert all(r["fen"] == expected.fen() and r["move_uci"] == "e7e5" for r in rows[3:])
    assert games.listing()["sessions"][0]["complete"]
    with pytest.raises(ValueError, match="finished"):
        studio.guided.start({}, key)


def test_missing_markers_bump_and_low_storage_preserve_progress(rig, monkeypatch):
    studio, camera = rig
    key = start(rig)
    for image in (np.zeros_like(camera.frame), np.roll(camera.frame, 9, axis=1)):
        act(studio, "capture")
        studio.guided.sample(image, studio.preview(image))
        assert studio.job["phase"] == "live" and studio.job["problem"]
        assert not studio.guided.photos
    take(rig)
    monkeypatch.setattr(games.shutil, "disk_usage", lambda _: Mock(free=1))
    with pytest.raises(ValueError, match="storage"):
        act(studio, "accept")
    assert studio.job["phase"] == "review"
    assert not read_rows(library.session(key))


def test_interrupted_or_unverified_publication_preserves_the_pi_copy(rig, monkeypatch):
    studio, _ = rig
    key = start(rig, dict(SETUP, pgn="1. e4 *", lighting="lamp"))
    with pytest.raises(Busy):
        studio.submit("session-publish", key, {"confirm": key})
    act(studio, "pause")
    with pytest.raises(ValueError, match="finished"):
        studio.submit("session-publish", key, {"confirm": key})
    start(rig, key=key)
    for _ in range(2):
        take(rig)
        act(studio, "accept")
    act(studio, "finish")
    meta = games.Session.load(key).meta
    with pytest.raises(ValueError):
        studio.submit("session-remove", key, {"confirm": key})
    source = library.session(key)
    for exchange in [Mock(side_effect=OSError("disconnected")), Mock(return_value={"raw": "changed"})]:
        monkeypatch.setattr(publisher, "exchange", exchange)
        with pytest.raises((ValueError, OSError)):
            studio.archive_session("session-publish", meta)
        assert source.exists() and not games.receipt_path(key).exists()
    digest = library.digest(storage.inventory(source))
    monkeypatch.setattr(publisher, "exchange", Mock(return_value={"raw": digest}))
    studio.archive_session("session-publish", meta)
    assert games.receipt_path(key).is_file()
    addition = source / "unexpected.txt"
    addition.write_text("after publication")
    with pytest.raises(ValueError):
        studio.archive_session("session-remove", meta)
    assert source.exists()
    addition.unlink()
    studio.archive_session("session-remove", meta)
    assert not source.exists()
    assert not studio.guided.detail(key)["local"] and games.listing()["sessions"][0]["published"]


def test_workspace_navigation_and_session_routes(rig):
    studio, camera = rig
    with server_for(studio, port=0) as server:
        host = f"127.0.0.1:{server.server_port}"
        app = threading.Thread(target=server.serve_forever, daemon=True)
        app.start()

        def http(path, body=None, origin=None):
            conn = HTTPConnection(host, timeout=5)
            try:
                conn.request("GET" if body is None else "POST", "/" + path,
                             None if body is None else json.dumps(body),
                             {"Content-Type": "application/json", "Origin": origin or "http://" + host})
                response = conn.getresponse()
                return response.status, response.read()
            finally:
                conn.close()

        try:
            for asset in ("", "workspace.js", "workspace.css", "collect.js", "collect.css", "replay.js"):
                assert http(asset)[0] == 200
            assert json.loads(http("options")[1])["board"]["square_mm"] == 35
            assert len(json.loads(http("sessions")[1])["games"]) == 6
            assert http("sessions", SETUP, "http://external.example")[0] == 403
            assert http("sessions/../frame/0")[0] == 400
            assert http("sessions", dict(SETUP, file="../games/train_01.pgn"))[0] == 400
            status, data = http("sessions", SETUP)
            assert status == 202
            job = json.loads(data)
            path = "sessions/" + job["id"]
            assert json.loads(http(path)[1])["job"]["phase"] == "lock"
            studio.guided.begin(camera, studio.commands.get_nowait()[1])
            assert http(path + "/board/99999")[0] == 404
            assert ElementTree.fromstring(http(path + "/board/0")[1]).tag.endswith("svg")
            ticket = take(rig)
            assert http(path + "/candidate/0")[0] == 404
            assert http(path + "/candidate/0?ticket=" + ticket)[1].startswith(b"\xff\xd8")
            assert http(path + "/accept", job)[0] == 400
            accepted = dict(studio.job, confirmed=True)
            assert http(path + "/accept", accepted)[0] == 200
            assert http(path + "/accept", accepted)[0] == 400
            assert http(path + "/frame/0")[1].startswith(b"\xff\xd8")
            assert http(path + "/frame/1")[0] == 404
            assert http(path + "/frame/../0")[0] == 404
            assert http(path + "/pause", studio.job)[0] == 200
            assert json.loads(http(path)[1])["processed"] == 1
            assert http(path + "/sync", {})[0] == 202
            deadline = time.monotonic() + 10
            while studio.job["state"] == "running" and time.monotonic() < deadline:
                time.sleep(0.02)
            detail = json.loads(http(path)[1])
            assert detail["sync"]["rows"][0]["issues"] == []
            assert detail["sync"]["rows"][0]["diagnostics"] == ["Verify starting position"]
            decision = dict(row=0, choice="retain", note="Inspected setup", version=detail["sync_version"])
            assert http(path + "/review", decision)[0] == 202
            assert http(path + "/review", decision)[0] == 400
            assert json.loads(http(path)[1])["sync"]["reviews"]["0"]["choice"] == "retain"
        finally:
            server.shutdown()
            app.join(timeout=3)


def test_terminal_and_browser_use_the_same_decisions(rig, monkeypatch, capsys):
    studio, camera = rig
    key = start(rig, dict(SETUP, pgn="1. e4 *", lighting="room"))
    responses = iter(["", "r", "", "y", "", "y", "f", "y"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(responses))

    def call(route, body=None):
        if route == "status":
            if studio.job["phase"] == "sampling":
                studio.guided.sample(camera.capture(), studio.live)
            return studio.status()
        if body is None:
            return studio.guided.detail(key)
        return studio.guided.action(key, route.split("/")[-1], body)

    monkeypatch.setattr(record_game, "request", call)
    record_game.guide(studio.job.copy())
    assert studio.guided.detail(key)["complete"]
    assert len(read_rows(library.session(key))) == 2
    terminal = capsys.readouterr().out
    assert "1. e4" in terminal and "White pawn from e2 to e4" in terminal


def test_publish_rechecks_journal_and_photo_completeness(rig):
    studio, _ = rig
    key = start(rig, dict(SETUP, pgn="1. b3 *", lighting="daylight"))
    take(rig)
    act(studio, "accept")
    act(studio, "skip")
    act(studio, "finish")
    folder = library.session(key)
    mapping = folder / "frames.csv"
    original = mapping.read_bytes()
    mapping.write_text("frame,ply,move_uci,fen,time\n")
    with pytest.raises(ValueError, match="journal"):
        studio.submit("session-publish", key, {"confirm": key})
    mapping.write_bytes(original)
    (folder / "frames/0000.jpg").write_bytes(b"truncated")
    with pytest.raises(ValueError, match="incomplete"):
        studio.submit("session-publish", key, {"confirm": key})
    assert not games.receipt_path(key).exists()


def test_archive_accepts_finished_session_before_label_review(rig, monkeypatch):
    studio, _ = rig
    key = start(rig, dict(SETUP, pgn="1. e4 *", lighting="daylight"))
    take(rig)
    act(studio, "accept")
    act(studio, "skip")
    act(studio, "finish")
    monkeypatch.setattr(studio, "execute", lambda *args: None)
    assert studio.submit("session-publish", key, {"confirm": key})["state"] == "running"


def test_relock_active_and_paused_keeps_old_frames_and_ply(rig):
    studio, camera = rig
    key = start(rig)
    take(rig)
    act(studio, "accept")
    original = games.Session.load(key).board
    for paused in (False, True):
        if paused:
            act(studio, "pause")
            studio.guided.start({}, key, relock=True)
        else:
            act(studio, "relock")
        kind, prepared = studio.commands.get_nowait()
        assert (kind, prepared) == ("guided", "relock")
        studio.guided.begin(camera, prepared)
        session = games.Session.load(key)
        assert session.ply == 1 and session.board_for_frame(0) == original
        assert session.board_for_frame(1) == session.meta["relocks"][-1]["board"]
        assert studio.job["phase"] == "live"
