import numpy as np
import pytest

from chessvision.baselines import (colour_by_brightness, empty_reference,
                                   occupied_by_difference)


def test_empty_reference_uses_middle_ranks_and_matching_board_colour():
    tiles = np.zeros((64, 100, 100, 3), dtype=np.uint8)
    for square in range(64):
        tiles[square] = 80 if (square // 8 + square % 8) % 2 else 180
    tiles[:16] = 0  # occupied initial ranks cannot supply an empty template
    tiles[48:] = 0
    reference = empty_reference(tiles)
    assert np.all(reference[0] == 180)
    assert np.all(reference[1] == 80)
    assert np.all(reference[63] == 180)


def test_occupancy_and_brightness_follow_known_examples():
    empty = np.full((64, 100, 100, 3), 100, np.uint8)
    now = empty.copy()
    now[0, 20:80, 20:80] = 220
    now[1, 20:80, 20:80] = 25
    assert occupied_by_difference(now, empty, 20)[:3].tolist() == [True, True, False]
    assert colour_by_brightness(now[0], empty[0]) == 0
    assert colour_by_brightness(now[1], empty[1]) == 1
    with pytest.raises(ValueError):
        occupied_by_difference(now, empty, -1)
