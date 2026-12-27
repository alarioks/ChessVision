from collections.abc import Iterable
from pathlib import Path
import cv2
import numpy as np

from chessvision.config import (
    BORDER_PX, MARKER_CORNERS_MM, MARKER_LAYOUT, SQUARE_MM, SQUARE_PX,
)

IMAGE_PATH = Path(__file__).resolve().parents[1] / "results/step-4-board-geometry/synthetic/synthetic_view.png"

def detect_markers(image: np.ndarray) -> dict[int, np.ndarray]:
    """Return detected board markers by ID, each with four (x, y) image corners."""
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    parameters = cv2.aruco.DetectorParameters()
    parameters.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    detector = cv2.aruco.ArucoDetector(dictionary, parameters)
    corners, ids, _ = detector.detectMarkers(gray)

    markers = {}
    if ids is not None:
        for marker_id, points in zip(ids.ravel(), corners):
            if marker_id in MARKER_LAYOUT:
                markers[int(marker_id)] = points.reshape(4, 2).astype(np.float32, copy=False)
    return markers


def mm_to_warp_px(points_mm: np.ndarray, *, square_mm=SQUARE_MM) -> np.ndarray:
    """Map board millimetres (y up) to straightened image pixels (y down)."""
    points = np.array(points_mm, dtype=np.float32, copy=True)
    points[..., 1] = 8 * square_mm - points[..., 1]
    return BORDER_PX + points * (SQUARE_PX / square_mm)


def compute_homography(markers: dict[int, np.ndarray], *, corners_mm=MARKER_CORNERS_MM,
                       square_mm=SQUARE_MM) -> tuple[np.ndarray, float]:
    """Return the camera-to-board transform and mean error in warped pixels."""
    missing = corners_mm.keys() - markers.keys()
    if missing:
        raise ValueError(f"Missing marker IDs: {sorted(missing)}")

    image_points = np.vstack([markers[i] for i in corners_mm])
    warp_points = mm_to_warp_px(np.vstack(list(corners_mm.values())), square_mm=square_mm)
    H, _ = cv2.findHomography(image_points, warp_points)
    if H is None or not np.isfinite(H).all():
        raise ValueError("Cannot estimate board transform from marker corners")

    projected = cv2.perspectiveTransform(image_points[None], H)[0]
    errors = np.linalg.norm(projected - warp_points, axis=1)
    return H, float(errors.mean())


def lock(frames: Iterable[np.ndarray], K: np.ndarray, dist: np.ndarray) -> dict:
    """Estimate a fixed board transform and camera pose from a stationary sequence."""
    observations = {marker_id: [] for marker_id in MARKER_CORNERS_MM}
    for frame in frames:
        for marker_id, corners in detect_markers(frame).items():
            observations[marker_id].append(corners)

    median_corners = {}
    corner_jitter = {}
    for marker_id, samples in observations.items():
        if len(samples) < 3:
            raise ValueError(f"Marker {marker_id} appeared in only {len(samples)} frames. "
                             "Keep all four markers visible and retry.")
        median = np.median(samples, axis=0)
        median_corners[marker_id] = median
        # Each distance is in camera pixels, one per observation and corner.
        distances = np.linalg.norm(np.asarray(samples) - median, axis=2)
        corner_jitter[marker_id] = np.median(distances, axis=0)

    H, warp_error = compute_homography(median_corners)
    board_xy = np.vstack(list(MARKER_CORNERS_MM.values()))
    object_points = np.column_stack((board_xy, np.zeros(len(board_xy))))
    image_points = np.vstack(list(median_corners.values())).astype(np.float64)
    K = np.asarray(K, dtype=np.float64)
    dist = np.asarray(dist, dtype=np.float64)
    ok, rvec, tvec = cv2.solvePnP(object_points, image_points, K, dist,
                                   flags=cv2.SOLVEPNP_IPPE)
    if not ok or not np.isfinite(rvec).all() or not np.isfinite(tvec).all():
        raise ValueError("Cannot estimate the camera pose from the detected corners")

    rotation = cv2.Rodrigues(rvec)[0]
    centre_mm = (-rotation.T @ tvec).ravel()
    if centre_mm[2] <= 0:
        raise ValueError("Estimated camera is below the board. Check marker placement.")
    # The third row of R is the camera's viewing direction in board coordinates.
    tilt_deg = np.degrees(np.arccos(np.clip(-rotation[2, 2], -1, 1)))
    projected, _ = cv2.projectPoints(object_points, rvec, tvec, K, dist)
    pose_error = np.linalg.norm(projected.reshape(-1, 2) - image_points, axis=1).mean()

    return {
        "H": H.tolist(), "rvec": rvec.ravel().tolist(), "tvec": tvec.ravel().tolist(),
        "camera_centre_mm": centre_mm.tolist(), "height_mm": float(centre_mm[2]),
        "tilt_deg": float(tilt_deg), "homography_error_warp_px": warp_error,
        "pose_error_px": float(pose_error),
        "median_corners": {i: v.tolist() for i, v in median_corners.items()},
        "corner_jitter_px": {i: v.tolist() for i, v in corner_jitter.items()},
        "jitter_px": float(np.median(list(corner_jitter.values()))),
        "observations_per_marker": {i: len(v) for i, v in observations.items()},
    }


def check_bump(image, locked):
    """Return movement and mean corner displacement in camera pixels."""
    markers = detect_markers(image)
    if MARKER_CORNERS_MM.keys() - markers.keys():
        return False, None
    # JSON stores the numeric marker IDs as strings.
    reference = {int(i): corners for i, corners in locked["median_corners"].items()}
    offsets = np.vstack([markers[i] - reference[i] for i in MARKER_CORNERS_MM])
    distance = float(np.linalg.norm(offsets, axis=1).mean())
    return distance > max(2.5, 3 * locked["jitter_px"]), distance


if __name__ == "__main__":
    image = cv2.imread(str(IMAGE_PATH))
    if image is None:
        raise FileNotFoundError(f"Could not read image: {IMAGE_PATH}")
    corners = detect_markers(image)
    print(f"Detected {len(corners)} markers: {list(corners.values())}")
