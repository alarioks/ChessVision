from pathlib import Path

import cv2
import numpy as np


IMAGE_PATH = Path(__file__).with_name("chessboard-aruco.png")
OUTPUT_PATH = Path(__file__).with_name("chessboard_manual_warp.png")


def main() -> None:
    image = cv2.imread(str(IMAGE_PATH))
    if image is None:
        raise FileNotFoundError(f"Could not read image: {IMAGE_PATH}")

    source_corners = np.array(
        [(170, 235), (1175, 230), (1195, 1240), (165, 1250)],
        dtype=np.float32,
    )
    destination_corners = np.array(
        [(0, 0), (399, 0), (399, 399), (0, 399)],
        dtype=np.float32,
    )

    transform = cv2.getPerspectiveTransform(source_corners, destination_corners)
    warped = cv2.warpPerspective(image, transform, (400, 400))
    cv2.imwrite(str(OUTPUT_PATH), warped)
    print(f"Saved manual warp to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
