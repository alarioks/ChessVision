"""Extract flat square images in chess order from a camera frame."""

import cv2
import numpy as np

from chessvision.config import BORDER_PX, KING_HEIGHT_MM, SQUARE_MM, SQUARE_PX, WARP_SIZE, square_box_px


def warp(image: np.ndarray, H: np.ndarray) -> np.ndarray:
    """Straighten the board using the camera-to-board homography."""
    return cv2.warpPerspective(image, np.asarray(H, dtype=np.float64), (WARP_SIZE, WARP_SIZE))


def all_squares(warped: np.ndarray) -> np.ndarray:
    """Return 64 BGR crops ordered a1, b1, ..., h8, keeping each crop upright."""
    if warped.shape != (WARP_SIZE, WARP_SIZE, 3):
        raise ValueError(f"Expected a {WARP_SIZE} × {WARP_SIZE} BGR board image")

    end = BORDER_PX + 8 * SQUARE_PX
    board = warped[BORDER_PX:end, BORDER_PX:end]
    rows = board.reshape(8, SQUARE_PX, 8, SQUARE_PX, 3)
    tiles = rows.transpose(0, 2, 1, 3, 4)  # board row, file, pixel row, pixel column, BGR
    return tiles[::-1].reshape(64, SQUARE_PX, SQUARE_PX, 3)


def tight_crop_transforms(H, out_w=96, out_h=128):
    """Map each board-plane square directly from the camera into a tight crop."""
    if min(out_w, out_h) < 2:
        raise ValueError("Crop dimensions must each be at least two pixels")
    H = np.asarray(H, dtype=np.float64)
    if H.shape != (3, 3):
        raise ValueError("H must be a 3 x 3 camera-to-board homography")
    matrices = []
    destination = np.float32([[0, 0], [out_w, 0], [out_w, out_h], [0, out_h]])
    for square in range(64):
        left, top, right, bottom = square_box_px(square)
        source = np.float32([[left, top], [right, top], [right, bottom], [left, bottom]])
        board_to_crop = cv2.getPerspectiveTransform(source, destination)
        matrices.append(board_to_crop @ H)
    return np.stack(matrices)


def projected_boxes(rvec, tvec, K, dist):
    """Project eight corners and two centre points per square, in a1–h8 order."""
    corners = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=float)
    points = []
    for square in range(64):
        origin = np.array([square % 8, square // 8])
        xy = (origin + corners) * SQUARE_MM
        base = np.column_stack((xy, np.zeros(4)))
        top = base + [0, 0, 1.1 * KING_HEIGHT_MM]
        points.extend(np.vstack((base, top, base.mean(axis=0), top.mean(axis=0))))

    pixels, _ = cv2.projectPoints(np.asarray(points), np.asarray(rvec, dtype=float),
                                  np.asarray(tvec, dtype=float), np.asarray(K, dtype=float),
                                  np.asarray(dist, dtype=float))
    pixels = pixels.reshape(64, 10, 2)
    return pixels[:, :8], pixels[:, 8:]


def box_crop_transforms(rvec, tvec, K, dist, out_w=96, out_h=128):
    """Compute one camera-to-crop matrix per square for a fixed camera pose."""
    if min(out_w, out_h) < 2:
        raise ValueError("Crop dimensions must each be at least two pixels")
    corners, centres = projected_boxes(rvec, tvec, K, dist)
    # Map rectangle edges to pixel edges so the scale is equal on both axes.
    output = np.float32([[0, 0], [out_w, 0], [out_w, out_h], [0, out_h]]) - 0.5
    matrices = []
    for box, (base, top) in zip(corners, centres):
        down = base - top
        length = np.linalg.norm(down)
        # Directly beneath the lens, the projected centres can coincide.
        down = down / length if length > 1e-6 else np.array([0., 1.])
        right = np.array([down[1], -down[0]])
        axes = np.column_stack((right, down))
        aligned = box @ axes
        low, high = aligned.min(axis=0), aligned.max(axis=0)
        centre = (low + high) / 2
        scale = max((high[0] - low[0]) / out_w, (high[1] - low[1]) / out_h)
        rectangle = centre + (output + 0.5 - [out_w / 2, out_h / 2]) * scale
        source = (rectangle @ axes.T).astype(np.float32)
        matrices.append(cv2.getPerspectiveTransform(source, output))
    return np.stack(matrices)


def box_crop(image, transforms, square, out_w=96, out_h=128):
    """Extract one upright crop using the same dimensions as its transform."""
    if not 0 <= square < 64:
        raise ValueError("Square index must be from 0 to 63")
    return cv2.warpPerspective(image, transforms[square], (out_w, out_h))
