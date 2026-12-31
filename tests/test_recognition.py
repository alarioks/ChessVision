from unittest.mock import patch

import numpy as np
import pytest

from chessvision.recognition import predict_board


def selected(role):
    return {"role": role, "sha256": role, "crop": "flat", "width": 96, "height": 128}


class FakeModels:
    def __init__(self):
        self.items = {"visibility": selected("visibility"),
                      "occupancy": selected("occupancy"),
                      "piece": selected("piece"), "all13": None}

    def status(self):
        return self.items

    def predict(self, role, images):
        assert len(images) == 64
        if role == "visibility":
            return np.tile([.01, .99], (64, 1))
        if role == "occupancy":
            return np.tile([.3, .7], (64, 1))
        return np.tile([1 / 12] * 12, (64, 1))


def test_combines_occupancy_and_piece_probabilities():
    models = FakeModels()
    markers = {i: np.zeros((4, 2), dtype=np.float32) for i in range(4)}
    board = np.zeros((900, 900, 3), dtype=np.uint8)
    with patch("chessvision.recognition.detect_markers", return_value=markers), \
         patch("chessvision.recognition.compute_homography", return_value=(np.eye(3), 0)), \
         patch("chessvision.recognition.warp", return_value=board):
        probs, visible, result, _ = predict_board(board, models)
    assert probs.shape == (64, 13)
    np.testing.assert_allclose(probs.sum(axis=1), 1)
    np.testing.assert_allclose(probs[:, 0], .3)
    np.testing.assert_allclose(visible, .99)


def test_requires_visibility_model():
    models = FakeModels()
    models.items["visibility"] = None
    with pytest.raises(ValueError, match="visibility"):
        predict_board(np.zeros((10, 10, 3), dtype=np.uint8), models)
