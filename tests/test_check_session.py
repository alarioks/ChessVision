import chess
import numpy as np
import pytest

from chessvision.labels import labels_for_fen
from tools import check_session as sync
from tools.lab import games, library
from tests.test_record_game import SETUP, act, rig, start, take


def draw(labels):
    board = np.empty((64, 100, 100, 3), np.uint8)
    for i, label in enumerate(labels):
        board[i] = 80 if (i // 8 + i % 8) % 2 else 150
        if label:
            board[i, 20:90, 20:80] = 8 + 4 * label
    return board


def test_all_pilot_moves_detected_and_missed_move_reported():
    for _, _, steps in games.pilots().values():
        before = labels_for_fen(steps[0]["fen"])
        for step in steps[1:]:
            after = labels_for_fen(step["fen"])
            reference, current = draw(before), draw(after)
            assert sync.differences(before, after, reference, current) == []
            assert sync.differences(before, after, reference, reference) == [
                "Missing " + ", ".join(sorted(step["changed"]))]
            before = after
    assert sync.differences(after, after, current, current) == []
    img = current.copy()
    img[chess.A1] = 240
    assert sync.differences(after, after, current, img) == ["Extra a1"]


def test_paused_review_skip_and_invalidation(rig):
    studio, _ = rig
    key = start(rig, dict(SETUP, pgn="1. e4 e5 *", lighting="daylight"))
    take(rig)
    act(studio, "accept")
    act(studio, "skip")
    take(rig)
    act(studio, "accept")
    act(studio, "pause")
    session = games.Session.load(key)
    report = sync.run(session)
    assert [row["issues"] for row in report["rows"]] == [
        [], ["Skipped position"], ["No reliable preceding photo"]]
    assert report["rows"][0]["diagnostics"] == ["Verify starting position"]
    with pytest.raises(ValueError, match="resolve"):
        sync.require_review(session)
    for i, choice in enumerate(("retain", "exclude", "retain")):
        sync.review(session, dict(row=i, choice=choice, note="Reviewed image or gap",
                                  version=library.digest(sync.current(session))))
    sync.require_review(session)
    assert len(sync.run(session)["reviews"]) == 3
    session.undo()
    assert sync.current(session) is None
    assert [d["ply"] for d in session.meta["decisions"]] == [0, 1]


def test_detector_nuisance_is_visible_but_not_a_label_error():
    assert not sync.blocking("Extra a1, b2")
    assert not sync.blocking("Uncertain lighting")
    assert not sync.blocking("Verify starting position")
    assert sync.blocking("Missing e2, e4")
    assert sync.blocking("Uncertain board geometry")
