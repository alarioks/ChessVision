from pathlib import Path

import cv2


IMAGE_PATH = Path(__file__).with_name("chessboard-aruco.png")


def load_image():
    image = cv2.imread(str(IMAGE_PATH))
    if image is None:
        raise FileNotFoundError(f"Could not read image: {IMAGE_PATH}")
    return image


if __name__ == "__main__":
    image = load_image()
    print(f"Image shape: {image.shape}")
