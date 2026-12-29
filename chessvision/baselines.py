"""Small, non-neural reference methods for the physical pilot.

These methods use no knowledge of the evaluated position. An empty-board
template comes from the session's initial frame; only ranks 3–6 are empty
there. Squares on the other ranks borrow the nearest empty square of the same
checkerboard colour. This is deliberately a weak reference baseline.
"""

import cv2
import numpy as np

from chessvision.change import correct_lighting, fit_lighting
from chessvision.config import SQUARE_PX


def _tiles(value):
    value = np.asarray(value)
    if value.shape != (64, SQUARE_PX, SQUARE_PX, 3):
        raise ValueError("Expected 64 BGR square crops")
    return value


def empty_reference(start_squares):
    """Make 64 empty templates without consulting the evaluated labels."""
    start = _tiles(start_squares)
    empty = np.arange(16, 48)  # ranks 3–6 in a1–h8 order
    result = start.copy()
    for square in np.r_[0:16, 48:64]:
        same = empty[((empty // 8 + empty % 8) % 2) ==
                     ((square // 8 + square % 8) % 2)]
        distance = (same // 8 - square // 8) ** 2 + (same % 8 - square % 8) ** 2
        result[square] = start[same[np.argmin(distance)]]
    return result


def lighting_corrected(start_squares, now_squares):
    """Fit board-background colour without using current occupancy labels."""
    start, now = _tiles(start_squares), _tiles(now_squares)
    # Corner patches are mostly board surface even when a piece fills the centre.
    width = 12
    corners = ((slice(0, width), slice(0, width)),
               (slice(0, width), slice(-width, None)),
               (slice(-width, None), slice(0, width)),
               (slice(-width, None), slice(-width, None)))
    def background(tiles):
        samples = np.concatenate([tiles[:, y, x].reshape(64, -1, 3) for y, x in corners], axis=1)
        median = np.median(samples, axis=1).astype(np.uint8)
        return np.broadcast_to(median[:, None, None], tiles.shape)
    gain, offset, error = fit_lighting(background(start), background(now), np.arange(16, 48))
    if not np.isfinite(error):
        return now.astype(np.float32), error
    return correct_lighting(now, gain, offset), error


def difference_scores(now_corrected, reference):
    """Mean central BGR difference for every square, in reference light."""
    now, ref = _tiles(now_corrected), _tiles(reference)
    centre = slice(SQUARE_PX // 5, 4 * SQUARE_PX // 5)
    return np.abs(now[:, centre, centre].astype(np.float32) -
                  ref[:, centre, centre].astype(np.float32)).mean(axis=(1, 2, 3))


def occupied_by_difference(now_corrected, reference, threshold):
    """Classify occupancy from an empty template and a validation-set threshold."""
    if not np.isfinite(threshold) or threshold < 0:
        raise ValueError("Expected a nonnegative finite threshold")
    return difference_scores(now_corrected, reference) > threshold


def colour_by_brightness(square, empty_same_colour, *, mask_threshold=12):
    """Return 0 for a bright (white) piece, 1 for a dark (black) piece.

    The supplied empty tile is the known light/dark board-colour reference.
    Threshold foreground brightness and close small gaps before comparing its
    median brightness to that tile. This requires an occupied target square.
    """
    if not 0 <= mask_threshold <= 255:
        raise ValueError("Invalid foreground threshold")
    square = np.asarray(square)
    background = np.asarray(empty_same_colour)
    if square.shape != (SQUARE_PX, SQUARE_PX, 3) or background.shape != square.shape:
        raise ValueError("Expected matching BGR square crops")
    gray = cv2.cvtColor(np.clip(square, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)
    bg = float(np.median(cv2.cvtColor(np.clip(background, 0, 255).astype(np.uint8),
                                         cv2.COLOR_BGR2GRAY)))
    centre = gray[20:80, 20:80]
    delta = centre.astype(np.float32) - bg
    mask = (np.abs(delta) > mask_threshold).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    foreground = delta[mask.astype(bool)]
    if foreground.size < 20:
        foreground = delta.ravel()[np.argsort(np.abs(delta.ravel()))[-200:]]
    return int(np.median(foreground) < 0)
