from pathlib import Path

import cv2
import numpy as np

from chessvision.config import BOARD_MM, MARKER_CORNERS_MM, MARKER_GAP_MM, MARKER_MM, SQUARE_MM


def make_flat_board(px_per_mm: float = 4):
    """Return the marked board image and a board-mm to image-pixel converter."""
    square_px = round(SQUARE_MM * px_per_mm)
    if square_px < 1:
        raise ValueError("Each square must span at least one pixel")

    board = np.empty((8 * square_px, 8 * square_px), dtype=np.uint8)
    for row in range(8):
        for column in range(8):
            top = row * square_px
            left = column * square_px
            shade = 220 if (row + column) % 2 == 0 else 60
            board[top : top + square_px, left : left + square_px] = shade

    scale = square_px / SQUARE_MM
    frame_px = round((MARKER_GAP_MM + MARKER_MM + 10) * scale)
    page = np.pad(board, frame_px, constant_values=255)

    def mm_to_flat_px(points_mm):
        points = np.asarray(points_mm, dtype=np.float32).copy()
        points[..., 1] = BOARD_MM - points[..., 1]
        # Pixel centres are integers, so a drawn square starts at a half-pixel edge.
        return points * scale + frame_px - 0.5

    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    for marker_id, corners in MARKER_CORNERS_MM.items():
        pixels = np.rint(mm_to_flat_px(corners) + 0.5).astype(int)
        left, top = pixels[0]
        right, bottom = pixels[2]
        size = right - left
        if min(size, bottom - top) < 6:
            raise ValueError("Increase px_per_mm so each marker cell spans a pixel")
        marker = cv2.aruco.generateImageMarker(dictionary, marker_id, size)
        page[top:bottom, left:right] = cv2.resize(
            marker, (size, bottom - top), interpolation=cv2.INTER_NEAREST
        )
    return page, mm_to_flat_px


def fake_camera_view(flat, H_true, size, supersample=4):
    """Project the flat image into a camera frame of size (width, height)."""
    if not isinstance(supersample, int) or supersample < 1:
        raise ValueError("supersample must be a positive integer")
    if supersample == 1:
        return cv2.warpPerspective(flat, H_true, size, borderValue=180)

    # Align each output pixel centre with the centre of its block of samples.
    offset = (supersample - 1) / 2
    scale = np.array([[supersample, 0, offset], [0, supersample, offset], [0, 0, 1]])
    large_size = (size[0] * supersample, size[1] * supersample)
    large = cv2.warpPerspective(flat, scale @ H_true, large_size, borderValue=180)
    return cv2.resize(large, size, interpolation=cv2.INTER_AREA)


def make_synthetic_view(supersample=4):
    """Return an angled grayscale image and its marker corners in camera pixels."""
    flat, mm_to_flat_px = make_flat_board()
    board_mm = [(0, BOARD_MM), (BOARD_MM, BOARD_MM), (BOARD_MM, 0), (0, 0)]
    target = np.float32([(220, 150), (820, 115), (880, 660), (140, 695)])
    H_true = cv2.getPerspectiveTransform(mm_to_flat_px(board_mm), target)
    view = fake_camera_view(flat, H_true, (1024, 800), supersample)
    corners = {}
    for marker_id, points_mm in MARKER_CORNERS_MM.items():
        flat_points = mm_to_flat_px(points_mm)
        corners[marker_id] = cv2.perspectiveTransform(flat_points[None], H_true)[0]
    return view, corners


if __name__ == "__main__":
    output_dir = Path("results/step-4-board-geometry/synthetic")
    output_dir.mkdir(parents=True, exist_ok=True)
    for factor, filename in [(1, "synthetic_view_1x.png"), (4, "synthetic_view.png")]:
        image, _ = make_synthetic_view(factor)
        path = output_dir / filename
        if not cv2.imwrite(str(path), image):
            raise OSError(f"Could not save {path}")
