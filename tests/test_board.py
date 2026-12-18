import cv2
import numpy as np
import pytest

from chessvision.board import compute_homography, detect_markers
from chessvision.config import WARP_SIZE, square_box_px
from tests.synthetic import make_synthetic_view


def test_detected_marker_corners_match_synthetic_positions():
    image, expected = make_synthetic_view()
    detected = detect_markers(image)

    assert set(expected) == {0, 1, 2, 3}
    assert set(detected) == set(expected)
    for marker_id in sorted(expected):
        assert detected[marker_id].shape == (4, 2)
        errors = np.linalg.norm(detected[marker_id] - expected[marker_id], axis=1)
        assert np.all(errors < 0.5), (
            f"Marker {marker_id} corner errors (pixels): {errors}"
        )


@pytest.mark.parametrize("turns", [0, 1, 2, 3])
def test_board_alignment_after_rotation(turns):
    image, _ = make_synthetic_view()
    # Track the outer a1 corner chosen in make_synthetic_view through each rotation.
    x, y = 140, 695
    for _ in range(turns):
        x, y = y, image.shape[1] - 1 - x
        image = cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)

    H, error = compute_homography(detect_markers(image))
    assert error < 0.5
    a1 = cv2.perspectiveTransform(np.float32([[[x, y]]]), H)[0, 0]
    assert np.linalg.norm(a1 - [50, 850]) < 0.5

    warped = cv2.warpPerspective(image, H, (WARP_SIZE, WARP_SIZE))
    for index, shade in [(0, 60), (7, 220)]:
        left, top, right, bottom = square_box_px(index)
        assert abs(warped[top:bottom, left:right].mean() - shade) < 5


def test_original_view_preserves_board_orientation():
    image, _ = make_synthetic_view(supersample=1)
    H, _ = compute_homography(detect_markers(image))
    a1 = cv2.perspectiveTransform(np.float32([[[140, 695]]]), H)[0, 0]
    assert np.linalg.norm(a1 - [50, 850]) < 0.5


def test_missing_marker_prevents_board_transform():
    _, markers = make_synthetic_view()
    del markers[3]
    with pytest.raises(ValueError, match="Missing marker IDs"):
        compute_homography(markers)
