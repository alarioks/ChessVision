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


def test_lock_recovers_camera_pose_from_rendered_board():
    from chessvision.board import lock
    from chessvision.config import BOARD_MM
    from tests.synthetic import fake_camera_view, make_flat_board

    flat, mm_to_flat = make_flat_board()
    xy = np.float32([[0, 0], [BOARD_MM, 0], [BOARD_MM, BOARD_MM], [0, BOARD_MM]])
    xyz = np.column_stack((xy, np.zeros(4)))
    K = np.array([[1200., 0., 512.], [0., 1200., 400.], [0., 0., 1.]])
    dist = np.zeros(5)
    # Point the camera 30 degrees from vertical, towards the centre of the board.
    rvec = np.array([np.deg2rad(150), 0., 0.])
    rotation = cv2.Rodrigues(rvec)[0]
    tvec = np.array([0., 0., 960.]) - rotation @ [BOARD_MM / 2, BOARD_MM / 2, 0.]
    image_xy = cv2.projectPoints(xyz, rvec, tvec, K, dist)[0].reshape(4, 2)
    H = cv2.getPerspectiveTransform(mm_to_flat(xy), image_xy.astype(np.float32))
    frame = fake_camera_view(flat, H, (1024, 800))
    # Shift two observations equally in opposite directions and include one outlier.
    offsets = [-1, 0, 1, 0, 12]
    frames = (np.roll(frame, dx, axis=1) for dx in offsets)
    board = lock(frames, K, dist)
    assert board["height_mm"] == pytest.approx(960 * np.cos(np.deg2rad(30)), abs=3)
    assert board["tilt_deg"] == pytest.approx(30, abs=0.3)
    assert board["pose_error_px"] < 1
    assert board["homography_error_warp_px"] < 1
    assert board["jitter_px"] == pytest.approx(1, abs=0.05)
