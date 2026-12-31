import json
import time
from unittest.mock import Mock, patch

import chess
import numpy as np
import pytest

from chessvision.live_game import CLASSES, LiveGame


def observation(board):
    result = np.full((64, 13), .00001)
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        index = CLASSES.index(piece.symbol() if piece else "empty")
        result[square, index] = 1 - .00001 * 12
    return result


def test_manual_game_persists_and_exports_pgn(tmp_path):
    game = LiveGame(tmp_path)
    with pytest.raises(ValueError):
        game.action("start", {"confirmed": False})
    game.action("start", {"confirmed": True, "headers": {"White": "Alice", "Black": "Bob"}})
    game.action("move", {"move": "e4"})
    game.action("move", {"move": "e7e5"})
    with pytest.raises(ValueError):
        game.action("move", {"move": "e2e5"})
    restored = LiveGame(tmp_path)
    assert [x["san"] for x in restored.status()["moves"]] == ["e4", "e5"]
    assert "Manually recorded" in restored.pgn()
    assert len(list((tmp_path / "games").glob("*.pgn"))) == 1
    restored.action("undo", {})
    restored.action("finish", {})
    restored.action("start", {"confirmed": True})
    assert len(list((tmp_path / "games").glob("*.pgn"))) == 2


def test_automatic_move_needs_two_readable_fresh_frames(tmp_path):
    game = LiveGame(tmp_path)
    game.action("start", {"confirmed": True})
    initial = game.status()
    clear = np.ones(64)
    args = (initial["fen"], initial["generation"])
    assert game.observe(observation(game.board), clear, 1, *args)["state"] == "confirming"
    assert game.observe(observation(game.board), clear, 1, *args)["state"] == "confirming"
    assert game.observe(observation(game.board), clear, 2, *args)["state"] == "verified"
    moved = game.board.copy()
    moved.push_san("e4")
    assert game.observe(observation(moved), clear, 3, *args)["state"] == "confirming"
    obscured = clear.copy()
    obscured[chess.E4] = .1
    assert game.observe(observation(moved), obscured, 4, *args)["state"] == "waiting"
    assert not game.status()["moves"]
    assert game.observe(observation(moved), clear, 5, *args)["state"] == "confirming"
    assert game.observe(observation(moved), clear, 6, *args)["state"] == "accepted"
    assert game.status()["moves"][0]["san"] == "e4"
    assert game.status()["moves"][0]["source"] == "automatic"
    assert game.observe(observation(moved), clear, 7, *args)["state"] == "waiting"


def test_uncertain_observation_never_advances_game(tmp_path):
    game = LiveGame(tmp_path)
    game.action("start", {"confirmed": True})
    status = game.status()
    probs = np.full((64, 13), 1 / 13)
    result = game.observe(probs, np.ones(64), 1, status["fen"], status["generation"])
    assert result["state"] == "uncertain"
    assert game.status()["moves"] == []
    json.dumps(result, allow_nan=False)


def test_failed_second_lighting_check_blocks_confirmation(tmp_path):
    game = LiveGame(tmp_path)
    game.action("start", {"confirmed": True})
    status = game.status()
    result = game.observe(observation(game.board), np.ones(64), 1, status["fen"],
                          status["generation"], lambda before, after: False)
    assert result["state"] == "waiting"
    assert game.status()["moves"] == []


def test_live_inspection_updates_reference_only_after_confirmed_move(tmp_path, monkeypatch):
    from tools.lab.studio import Studio
    monkeypatch.chdir(tmp_path)
    studio = Studio(Mock(), None)
    studio.game.action("start", {"confirmed": True})
    studio.automatic = True
    studio.live = {"still": True, "reference": True, "lighting_ok": True, "updated_at": time.time()}
    board_image = np.zeros((900, 900, 3), dtype=np.uint8)
    markers = {i: np.zeros((4, 2), dtype=np.float32) for i in range(4)}
    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    initial = studio.game.status()
    initial_probs = observation(studio.game.board)
    studio.pipeline.reference = Mock()
    studio.pipeline.reference.squares = np.zeros((64, 100, 100, 3), dtype=np.uint8)
    with patch("tools.lab.studio.compare_squares", return_value={"lighting_ok": True}), \
         patch("tools.lab.studio.predict_board", return_value=(initial_probs, np.ones(64), board_image, markers)):
        studio._inspect(frame, 1, initial, 0)
        studio._inspect(frame, 2, initial, 0)
    assert studio.recognition["state"] == "verified"
    moved = studio.game.board.copy()
    moved.push_san("e4")
    with patch("tools.lab.studio.compare_squares", return_value={"lighting_ok": True}), \
         patch("tools.lab.studio.predict_board", return_value=(observation(moved), np.ones(64), board_image, markers)):
        studio._inspect(frame, 3, initial, 0)
        assert studio.game.status()["moves"] == []
        studio._inspect(frame, 4, initial, 0)
    assert studio.game.status()["moves"][0]["san"] == "e4"
    assert chess.E2 in studio.pipeline.empty
    assert chess.E4 not in studio.pipeline.empty
    assert studio.pipeline.reference is not None


def test_movement_during_inference_discards_the_observation(tmp_path, monkeypatch):
    from tools.lab.studio import Studio
    monkeypatch.chdir(tmp_path)
    studio = Studio(Mock(), None)
    studio.game.action("start", {"confirmed": True})
    studio.automatic = True
    studio.live = {"still": True, "reference": True, "lighting_ok": True, "updated_at": time.time()}
    studio.motion_generation = 1
    status = studio.game.status()
    result = (observation(studio.game.board), np.ones(64),
              np.zeros((900, 900, 3), dtype=np.uint8),
              {i: np.zeros((4, 2), dtype=np.float32) for i in range(4)})
    with patch("tools.lab.studio.predict_board", return_value=result):
        studio._inspect(np.zeros((10, 10, 3), dtype=np.uint8), 1, status, 0)
    assert studio.recognition["state"] == "waiting"
    assert studio.game.status()["moves"] == []
