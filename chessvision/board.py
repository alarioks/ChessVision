from pathlib import Path
import cv2
import numpy as np

from chessvision.config import MARKER_LAYOUT

IMAGE_PATH = Path(__file__).parent / "../results/synthetic_view.png"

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

if __name__ == "__main__":
    image = cv2.imread(str(IMAGE_PATH))
    if image is None:
        raise FileNotFoundError(f"Could not read image: {IMAGE_PATH}")
    corners = detect_markers(image)
    print(f"Detected {len(corners)} markers: {list(corners.values())}")