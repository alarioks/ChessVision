"""Publish the latest camera frame in RAM for the preview container."""

import sys
import time
from contextlib import closing
from pathlib import Path

import cv2

from chessvision.camera import PiCamera


def publish(folder: Path):
    temporary = folder / "next.jpg"
    with closing(PiCamera()) as camera:
        while True:
            start = time.monotonic()
            frame = cv2.resize(camera.capture(), (960, 540), interpolation=cv2.INTER_AREA)
            if not cv2.imwrite(str(temporary), frame, [cv2.IMWRITE_JPEG_QUALITY, 80]):
                raise OSError("Failed to encode preview")
            temporary.replace(folder / "frame.jpg")
            time.sleep(max(0, 0.1 - (time.monotonic() - start)))


if __name__ == "__main__":
    publish(Path(sys.argv[1]))
