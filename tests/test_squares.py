import cv2
import numpy as np

from chessvision.board import compute_homography, detect_markers
from chessvision.config import WARP_SIZE, square_box_px
from chessvision.squares import all_squares, box_crop, tight_crop_transforms, warp
from tests.synthetic import make_synthetic_view


def test_flat_squares_from_camera_view():
    gray, _ = make_synthetic_view()
    image = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    H, _ = compute_homography(detect_markers(image))
    crops = all_squares(warp(image, H))
    assert crops.shape == (64, 100, 100, 3)
    assert abs(crops[0].mean() - 60) < 5  # a1 is dark
    assert abs(crops[7].mean() - 220) < 5  # h1 is light


def test_every_crop_matches_its_square_pixel_for_pixel():
    rng = np.random.default_rng(0)
    board = rng.integers(256, size=(WARP_SIZE, WARP_SIZE, 3), dtype=np.uint8)
    for index, crop in enumerate(all_squares(board)):
        left, top, right, bottom = square_box_px(index)
        np.testing.assert_array_equal(crop, board[top:bottom, left:right])


def test_tight_crop_transform_selects_only_the_target_square():
    image = np.zeros((WARP_SIZE, WARP_SIZE, 3), dtype=np.uint8)
    for square in range(64):
        left, top, right, bottom = square_box_px(square)
        image[top:bottom, left:right] = square + 1
    transforms = tight_crop_transforms(np.eye(3))
    assert transforms.shape == (64, 3, 3)
    for square in range(64):
        crop = box_crop(image, transforms, square)
        assert crop.shape == (128, 96, 3)
        assert np.all(crop[2:-2, 2:-2] == square + 1)


def test_upright_crops_contain_the_box_at_multiple_angles():
    from chessvision.config import SQUARE_MM, KING_HEIGHT_MM
    from chessvision.squares import box_crop_transforms, box_crop

    K = np.array([[1200., 0., 640.], [0., 1200., 480.], [0., 0., 1.]])
    dist = np.zeros(5)
    for tilt in (0, 30, 45):
        rvec = np.array([np.deg2rad(180 - tilt), 0., 0.])
        rotation = cv2.Rodrigues(rvec)[0]
        # Look directly at the centre of d4 to exercise the overhead fallback.
        tvec = [0, 0, 960.] - rotation @ [3.5 * SQUARE_MM, 3.5 * SQUARE_MM, 0.]
        transforms = box_crop_transforms(rvec, tvec, K, dist)
        assert transforms.shape == (64, 3, 3)
        for square in range(64):
            x, y = square % 8, square // 8
            points = np.array([[(x + dx) * SQUARE_MM, (y + dy) * SQUARE_MM, z]
                               for z in (0, 1.1 * KING_HEIGHT_MM)
                               for dx, dy in ((0, 0), (1, 0), (1, 1), (0, 1), (0.5, 0.5))])
            pixels, _ = cv2.projectPoints(points, rvec, tvec, K, dist)
            local = cv2.perspectiveTransform(pixels, transforms[square]).reshape(-1, 2)
            assert np.all(local >= -0.501) and np.all(local <= [95.501, 127.501])
            assert local[4, 1] >= local[9, 1] - 1e-5  # base below tip
        image = np.full((960, 1280, 3), 125, np.uint8)
        crop = box_crop(image, transforms, 27)
        assert crop.shape == (128, 96, 3) and np.all(crop == 125)
