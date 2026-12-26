"""Time EdgeBand.update on synthetic camera-size frames, excluding capture and setup."""

import platform
from time import perf_counter_ns

import cv2
import numpy as np

from chessvision.change import EdgeBand


def main():
    frame = np.full((1296, 2304, 3), 100, np.uint8)
    camera = np.float32([(700, 240), (1600, 240), (1850, 1100), (450, 1100)])
    board = np.float32([(50, 50), (850, 50), (850, 850), (50, 850)])
    detector = EdgeBand(cv2.getPerspectiveTransform(camera, board), frame)
    covered = frame.copy()
    covered[450:850, 400:800] = 25
    times = []
    for i in range(550):
        image = covered if i % 2 else frame
        start = perf_counter_ns()
        detector.update(image, i / 30, still=True, square_changed=None)
        if i >= 50:
            times.append((perf_counter_ns() - start) / 1e6)
    print(f"{platform.node()}, OpenCV {cv2.__version__}, {len(times)} frames: "
          f"median {np.median(times):.3f} ms, p95 {np.percentile(times, 95):.3f} ms")


if __name__ == "__main__":
    main()
