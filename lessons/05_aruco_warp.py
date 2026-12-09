from pathlib import Path

import cv2
import numpy as np


IMAGE_PATH = Path(__file__).with_name("chessboard-aruco.png")
MARKERS_OUTPUT_PATH = Path(__file__).with_name("chessboard_with_aruco.png")
WARP_OUTPUT_PATH = Path(__file__).with_name("chessboard_aruco_warp.png")


def detect_inward_marker_corners(image: np.ndarray) -> np.ndarray:
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    detector = cv2.aruco.ArucoDetector(
        dictionary,
        cv2.aruco.DetectorParameters(),
    )
    marker_corners, marker_ids, _ = detector.detectMarkers(image)

    if marker_ids is None or len(marker_corners) != 4:
        raise RuntimeError("Expected four ArUco markers")

    marked_image = image.copy()
    cv2.aruco.drawDetectedMarkers(marked_image, marker_corners, marker_ids)
    cv2.imwrite(str(MARKERS_OUTPUT_PATH), marked_image)

    marker_centers = [marker[0].mean(axis=0) for marker in marker_corners]
    board_center = np.mean(marker_centers, axis=0)
    inward_corners = []

    for marker in marker_corners:
        points = marker[0]
        distances = np.linalg.norm(points - board_center, axis=1)
        inward_corners.append(points[np.argmin(distances)])

    corners_by_quadrant = {
        "top_left": None,
        "top_right": None,
        "bottom_right": None,
        "bottom_left": None,
    }

    for center, inward_corner in zip(marker_centers, inward_corners):
        x, y = center
        if x < board_center[0] and y < board_center[1]:
            corners_by_quadrant["top_left"] = inward_corner
        elif x > board_center[0] and y < board_center[1]:
            corners_by_quadrant["top_right"] = inward_corner
        elif x > board_center[0] and y > board_center[1]:
            corners_by_quadrant["bottom_right"] = inward_corner
        else:
            corners_by_quadrant["bottom_left"] = inward_corner

    return np.array(
        [
            corners_by_quadrant["top_left"],
            corners_by_quadrant["top_right"],
            corners_by_quadrant["bottom_right"],
            corners_by_quadrant["bottom_left"],
        ],
        dtype=np.float32,
    )


def main() -> None:
    image = cv2.imread(str(IMAGE_PATH))
    if image is None:
        raise FileNotFoundError(f"Could not read image: {IMAGE_PATH}")

    source_corners = detect_inward_marker_corners(image)
    destination_corners = np.array(
        [(0, 0), (399, 0), (399, 399), (0, 399)],
        dtype=np.float32,
    )
    transform = cv2.getPerspectiveTransform(source_corners, destination_corners)
    warped = cv2.warpPerspective(image, transform, (400, 400))
    cv2.imwrite(str(WARP_OUTPUT_PATH), warped)
    print(f"Ordered marker corners:\n{source_corners}")
    print(f"Saved ArUco warp to {WARP_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
