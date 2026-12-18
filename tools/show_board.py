"""Straighten a board photograph and optionally overlay the grid and square names."""

import argparse
from pathlib import Path

import cv2
import numpy as np

from chessvision.board import compute_homography, detect_markers
from chessvision.config import BORDER_PX, SQUARE_PX, WARP_SIZE, square_box_px, square_name


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True, help="Input photograph")
    parser.add_argument("--out", type=Path, required=True, help="Output image path")
    parser.add_argument("--grid", action="store_true", help="Draw square boundaries")
    parser.add_argument("--names", action="store_true", help="Label all 64 squares")
    return parser.parse_args()


def draw_grid(image: np.ndarray) -> None:
    start = BORDER_PX
    end = start + 8 * SQUARE_PX
    color = (255, 210, 0)
    for i in range(9):
        pos = start + i * SQUARE_PX
        cv2.line(image, (pos, start), (pos, end), color, 1, cv2.LINE_AA)
        cv2.line(image, (start, pos), (end, pos), color, 1, cv2.LINE_AA)


def draw_names(image: np.ndarray) -> None:
    font = cv2.FONT_HERSHEY_SIMPLEX
    for index in range(64):
        left, top, _, _ = square_box_px(index)
        origin = (left + 7, top + 22)
        name = square_name(index)
        # Outline the text so it stays readable on both light and dark squares.
        cv2.putText(image, name, origin, font, 0.55, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(image, name, origin, font, 0.55, (255, 255, 255), 1, cv2.LINE_AA)


def main() -> None:
    args = parse_args()
    image = cv2.imread(str(args.image))
    if image is None:
        raise SystemExit(f"Could not read {args.image}")

    markers = detect_markers(image)
    try:
        H, error = compute_homography(markers)
    except ValueError as exc:
        raise SystemExit(f"{args.image}: {exc}") from exc
    print(f"Mean reprojection error: {error:.3f} warped pixels")

    warped = cv2.warpPerspective(image, H, (WARP_SIZE, WARP_SIZE))
    if args.grid:
        draw_grid(warped)
    if args.names:
        draw_names(warped)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(args.out), warped):
        raise SystemExit(f"Could not save {args.out}")
    print(f"Saved {args.out}")


if __name__ == "__main__":
    main()
