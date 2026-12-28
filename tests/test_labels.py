import chess
import numpy as np
import pytest

from chessvision.config import CLASSES, square_index, square_name
from chessvision.labels import colour, labels_for_fen, occupancy, piece_type


def test_starting_position_in_crop_order():
    labels = labels_for_fen(chess.STARTING_FEN)
    assert labels.shape == (64,)
    assert labels.dtype == np.int64
    assert CLASSES[labels[square_index("a1")]] == "R"
    expected = (
        [4, 2, 3, 5, 6, 3, 2, 4] + [1] * 8 + [0] * 32
        + [7] * 8 + [10, 8, 9, 11, 12, 9, 8, 10]
    )
    np.testing.assert_array_equal(labels, expected)
    np.testing.assert_array_equal(occupancy(labels), [1] * 16 + [0] * 32 + [1] * 16)
    np.testing.assert_array_equal(colour(labels), [0] * 16 + [1] * 16)
    back_rank = [3, 1, 2, 4, 5, 2, 1, 3]
    np.testing.assert_array_equal(piece_type(labels), back_rank + [0] * 16 + back_rank)


def test_piece_targets_follow_occupied_squares_even_when_colours_interleave():
    placement = "4k3/8/8/4P3/8/2n5/8/K7"
    labels = labels_for_fen(placement)
    np.testing.assert_array_equal(labels, labels_for_fen(placement + " b - - 3 42"))
    squares = [square_name(int(i)) for i in np.flatnonzero(occupancy(labels))]
    assert squares == ["a1", "c3", "e5", "e8"]
    np.testing.assert_array_equal(colour(labels), [0, 1, 0, 1])
    np.testing.assert_array_equal(piece_type(labels), [5, 1, 0, 5])


@pytest.mark.parametrize("fen, uci, expected", [
    (chess.STARTING_FEN, "e2e4", {"e2": "empty", "e4": "P"}),
    ("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 2", "e4d5", {"e4": "empty", "d5": "P"}),
    ("4k3/8/8/8/8/8/8/4K2R w K - 0 1", "e1g1",
     {"e1": "empty", "f1": "R", "g1": "K", "h1": "empty"}),
    ("r3k3/8/8/8/8/8/8/4K3 b q - 0 1", "e8c8",
     {"a8": "empty", "c8": "k", "d8": "r", "e8": "empty"}),
    ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 3", "e5d6",
     {"e5": "empty", "d5": "empty", "d6": "P"}),
    ("4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8q", {"a7": "empty", "a8": "Q"}),
    ("4k3/8/8/8/8/8/1p6/R3K3 b - - 0 1", "b2a1n", {"b2": "empty", "a1": "n"}),
])
def test_exact_changes_after_move(fen, uci, expected):
    board = chess.Board(fen)
    before = labels_for_fen(fen)
    board.push_uci(uci)
    after = labels_for_fen(board.fen())
    changes = {square_name(i): CLASSES[label] for i, label in enumerate(after)
               if label != before[i]}
    assert changes == expected


def test_empty_position_has_no_piece_targets():
    labels = labels_for_fen("8/8/8/8/8/8/8/8")
    assert not occupancy(labels).any()
    assert colour(labels).shape == piece_type(labels).shape == (0,)


@pytest.mark.parametrize("fen", [None, "", "8/8/8/8/8/8/8", "8/8/8/8/8/8/8/7X"])
def test_missing_or_malformed_position_is_rejected(fen):
    with pytest.raises(ValueError):
        labels_for_fen(fen)


@pytest.mark.parametrize("targets", [occupancy, colour, piece_type])
def test_invalid_labels_cannot_become_training_targets(targets):
    for invalid in (np.zeros(63, dtype=int), np.zeros(64), np.full(64, -1), np.full(64, 13)):
        with pytest.raises(ValueError):
            targets(invalid)
