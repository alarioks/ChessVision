"""The three training tasks must keep distinct, correctly sized output heads."""

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torchvision")

from chessvision.models import square_model
from tools.train import FrameBatchSampler


@pytest.mark.parametrize("task,shape", [("occupancy", (2, 2)), ("all13", (2, 13))])
def test_single_head_shapes(task, shape):
    model = square_model("debug_cnn", task=task)
    assert tuple(model(torch.zeros(2, 3, 128, 96)).shape) == shape


def test_piece_type_and_colour_heads():
    model = square_model("debug_cnn", task="piece")
    piece_type, colour = model(torch.zeros(2, 3, 128, 96))
    assert tuple(piece_type.shape) == (2, 6)
    assert tuple(colour.shape) == (2, 2)


def test_frame_batches_keep_one_source_image():
    class Samples:
        items = [(0, i, 0) for i in range(5)] + [(1, i, 0) for i in range(5)]

    batches = list(FrameBatchSampler(Samples(), 3, shuffle=False, seed=1))
    assert batches == [[0, 1, 2], [3, 4], [5, 6, 7], [8, 9]]
