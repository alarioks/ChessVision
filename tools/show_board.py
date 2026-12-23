"""Straighten a board photograph and optionally overlay the grid and square names."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from chessvision.board import compute_homography, detect_markers
from chessvision.config import BORDER_PX, SQUARE_PX, square_box_px, square_name
from chessvision.squares import box_crop, box_crop_transforms, projected_boxes, warp


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True, help="Input photograph")
    parser.add_argument("--out", type=Path, required=True, help="Output image path")
    parser.add_argument("--grid", action="store_true", help="Draw square boundaries")
    parser.add_argument("--names", action="store_true", help="Label all 64 squares")
    parser.add_argument("--boxes", action="store_true", help="Draw 3D boxes on the camera image")
    parser.add_argument("--board", type=Path, help="Locked board.json for this camera position")
    parser.add_argument("--intrinsics", type=Path, default=Path("data/camera/intrinsics.json"))
    parser.add_argument("--mosaic", type=Path,
                        default=Path("results/step-4-board-geometry/camera-setup/box_crops.png"))
    args = parser.parse_args()
    if args.boxes and (args.board is None or args.grid or args.names):
        parser.error("--boxes requires --board and uses the original camera view. "
                     "Use --grid and --names in a separate run.")
    if args.boxes and args.out.resolve() == args.mosaic.resolve():
        parser.error("--out and --mosaic must be different paths")
    return args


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


def save_image(path, image):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(path), image):
        raise SystemExit(f"Could not save {path}")
    print(f"Saved {path}")


def show_boxes(image, args):
    board = json.loads(args.board.read_text())
    camera = json.loads(args.intrinsics.read_text())
    if camera["image_size"] != list(image.shape[:2][::-1]):
        raise SystemExit("Image dimensions differ from the camera intrinsics")
    pose = (board["rvec"], board["tvec"], camera["K"], camera["dist"])
    transforms = box_crop_transforms(*pose)
    crops = [box_crop(image, transforms, i) for i in range(64)]
    rows = [np.hstack(crops[start:start + 8]) for start in range(56, -1, -8)]
    save_image(args.mosaic, np.vstack(rows))

    overlay = image.copy()
    corners, _ = projected_boxes(*pose)
    for box in np.rint(corners).astype(np.int32):
        cv2.polylines(overlay, [box[:4]], True, (0, 200, 0), 1, cv2.LINE_AA)
        cv2.polylines(overlay, [box[4:]], True, (0, 180, 255), 1, cv2.LINE_AA)
        for base, top in zip(box[:4], box[4:]):
            cv2.line(overlay, base, top, (255, 180, 0), 1, cv2.LINE_AA)
    save_image(args.out, overlay)


def main() -> None:
    args = parse_args()
    image = cv2.imread(str(args.image))
    if image is None:
        raise SystemExit(f"Could not read {args.image}")

    if args.boxes:
        show_boxes(image, args)
        return

    markers = detect_markers(image)
    try:
        H, error = compute_homography(markers)
    except ValueError as exc:
        raise SystemExit(f"{args.image}: {exc}") from exc
    print(f"Mean reprojection error: {error:.3f} warped pixels")

    warped = warp(image, H)
    if args.grid:
        draw_grid(warped)
    if args.names:
        draw_names(warped)

    save_image(args.out, warped)


if __name__ == "__main__":
    main()
