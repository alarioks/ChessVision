import numpy as np
import pytest

from chessvision.metrics import balanced_accuracy, board_accuracy, confusion, recall_per_class


def test_confusion_recall_and_balanced_accuracy_by_hand():
    true = [0, 0, 1, 1, 2]
    pred = [0, 1, 1, 0, 2]
    counts = confusion(true, pred, 4)
    np.testing.assert_array_equal(counts, [[1, 1, 0, 0], [1, 1, 0, 0],
                                          [0, 0, 1, 0], [0, 0, 0, 0]])
    assert counts.dtype.kind in "iu"
    np.testing.assert_allclose(recall_per_class(counts)[:3], [0.5, 0.5, 1.0])
    assert np.isnan(recall_per_class(counts)[3])
    assert balanced_accuracy(counts) == pytest.approx(2 / 3)


def test_board_accuracy_requires_all_64_squares():
    true = np.zeros((2, 64), dtype=np.int64)
    pred = true.copy()
    pred[0, 17] = 1
    assert board_accuracy(true, pred) == 0.5
    pred[0, 17] = 0
    assert board_accuracy(true, pred) == 1.0
    pred[1, 63] = 1
    assert board_accuracy(true, pred) == 0.5
    assert confusion(true, pred, 2).tolist() == [[127, 1], [0, 0]]


def test_invalid_inputs_do_not_produce_scores():
    with pytest.raises(ValueError):
        confusion([0, 1], [0], 2)
    with pytest.raises(ValueError):
        confusion([0.0], [0.0], 2)
    with pytest.raises(ValueError):
        confusion([2], [0], 2)
    with pytest.raises(ValueError):
        confusion([], [], 2)
    with pytest.raises(ValueError):
        balanced_accuracy(np.zeros((2, 2), dtype=int))
    with pytest.raises(ValueError):
        board_accuracy(np.zeros(64, dtype=int), np.zeros(64, dtype=int))
    with pytest.raises(ValueError):
        board_accuracy(np.full((1, 64), -1), np.zeros((1, 64), dtype=int))
