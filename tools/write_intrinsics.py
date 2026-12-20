"""Estimate Camera Module 3 Standard intrinsics from its specifications."""

import json
from pathlib import Path


FOCAL_LENGTH_MM = 4.74
PIXEL_SIZE_MM = 0.0014
SENSOR_WIDTH, SENSOR_HEIGHT = 4608, 2592
IMAGE_WIDTH, IMAGE_HEIGHT = 2304, 1296  # Match PiCamera in chessvision/camera.py.
OUTPUT_PATH = Path("data/camera/intrinsics.json")


def intrinsics_from_specs() -> dict:
    # Assume the capture scales the full sensor image without cropping it.
    focal_px = FOCAL_LENGTH_MM / PIXEL_SIZE_MM
    fx = focal_px * IMAGE_WIDTH / SENSOR_WIDTH
    fy = focal_px * IMAGE_HEIGHT / SENSOR_HEIGHT
    cx = IMAGE_WIDTH / 2
    cy = IMAGE_HEIGHT / 2

    return {
        "K": [
            [fx, 0.0, cx],
            [0.0, fy, cy],
            [0.0, 0.0, 1.0],
        ],
        "dist": [0.0] * 5,  # Assume no distortion until we measure it.
        "image_size": [IMAGE_WIDTH, IMAGE_HEIGHT],
        "source": "from specs",
    }


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as file:
        json.dump(intrinsics_from_specs(), file, indent=4)
        file.write("\n")
    print(f"Saved camera intrinsics to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
