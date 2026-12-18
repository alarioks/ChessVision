import numpy as np

from chessvision.board import detect_markers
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
