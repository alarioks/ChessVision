"""Print a ChArUco target, capture views or estimate Camera Module 3 intrinsics."""
import argparse
import json
from contextlib import closing
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from chessvision.camera import PiCamera
from tools.make_markers import DPI, PAGE_WIDTH_PX, PAGE_HEIGHT_PX

SQUARE_MM = 25
COLUMNS, ROWS = 7, 10
RESULTS = Path("results/step-4-board-geometry/print-targets")
PROFILE = Path("data/camera/intrinsics.json")


def target():
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    return cv2.aruco.CharucoBoard((COLUMNS, ROWS), SQUARE_MM, 18, dictionary)


def make_page():
    square_px = round(SQUARE_MM * DPI / 25.4)
    size = (COLUMNS * square_px, ROWS * square_px)
    page = Image.new("L", (PAGE_WIDTH_PX, PAGE_HEIGHT_PX), 255)
    page.paste(Image.fromarray(target().generateImage(size)),
               ((page.width-size[0])//2, (page.height-size[1])//2))
    path = RESULTS / "charuco_a4_300dpi.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    page.save(path, dpi=(DPI, DPI))
    print(f"Print {path} at actual size. Check that seven squares span 175 mm.")


def capture(folder):
    folder.mkdir(parents=True, exist_ok=False)
    with closing(PiCamera()) as camera:
        (folder / "camera.json").write_text(json.dumps(camera.settings(), indent=2))
        for i in range(25):
            if input(f"View {i+1}: change target position or tilt, Enter to capture, q to finish: ").lower() == "q":
                break
            if not cv2.imwrite(str(folder / f"view_{i:02}.png"), camera.capture()):
                raise OSError("Could not save calibration image")


def calibrate(folder, out):
    board = target()
    detector = cv2.aruco.CharucoDetector(board)
    objects, images = [], []
    size = None
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            continue
        gray = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if gray is None:
            raise ValueError(f"Unreadable image {path}")
        if size and gray.shape[::-1] != size:
            raise ValueError(f"Resolution changed at {path}")
        size = gray.shape[::-1]
        corners, ids, _, _ = detector.detectBoard(gray)
        if ids is None or len(ids) < 6 or board.checkCharucoCornersCollinear(ids):
            print(f"Skipping {path.name} (insufficient usable corners)")
            continue
        obj, img = board.matchImagePoints(corners, ids)
        objects.append(obj)
        images.append(img)
    if len(images) < 15:
        raise ValueError(f"Found {len(images)} usable views. Collect at least 15.")
    rms, K, dist, _, _ = cv2.calibrateCamera(objects, images, size, None, None)
    print(f"{len(images)} views, RMS reprojection error {rms:.3f} px")
    if not np.isfinite(rms) or rms >= 0.5:
        raise ValueError("RMS missed the 0.5 px target. Check target flatness, focus and view coverage.")
    profile = dict(K=K.tolist(), dist=dist.ravel().tolist(), image_size=size,
                   source="ChArUco calibration", rms_px=rms, views=len(images))
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix(".tmp")
    temp.write_text(json.dumps(profile, indent=2, allow_nan=False) + "\n")
    temp.replace(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("target")
    sub.add_parser("capture").add_argument("folder", type=Path)
    fit = sub.add_parser("fit")
    fit.add_argument("folder", type=Path)
    fit.add_argument("--out", type=Path, default=PROFILE)
    args = parser.parse_args()
    if args.action == "target":
        make_page()
    elif args.action == "capture":
        capture(args.folder)
    else:
        calibrate(args.folder, args.out)


if __name__ == "__main__":
    main()
