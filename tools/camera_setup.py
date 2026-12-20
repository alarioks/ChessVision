"""Capture and compare one fixed camera position for Step 4.13."""
import argparse
import json
from contextlib import closing
from pathlib import Path

import cv2
import numpy as np

from chessvision.board import compute_homography, detect_markers, lock
from chessvision.camera import PiCamera
from chessvision.config import MARKER_LAYOUT
from chessvision.squares import warp
from tools.lock_board import capture_frames
from tools.show_board import save_image, show_boxes


def compare_warps(frames, H):
    """Average differences on consecutive pairs observable by both methods."""
    previous = None
    totals = np.zeros(2)
    visible = pairs = count = 0
    for frame in frames:
        count += 1
        markers = detect_markers(frame)
        if markers.keys() != MARKER_LAYOUT.keys():
            previous = None
            continue
        visible += 1
        current_H, _ = compute_homography(markers)
        current = (warp(frame, H), warp(frame, current_H))
        if previous is not None:
            for index in range(2):
                totals[index] += cv2.absdiff(previous[index], current[index]).mean()
            pairs += 1
        previous = current
    means = totals / pairs if pairs else (None, None)
    return dict(frames=count, all_markers_visible=visible, consecutive_pairs=pairs,
                locked_mean_difference=means[0], per_frame_mean_difference=means[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="New output directory for this angle and lens profile")
    args = parser.parse_args()
    args.run.mkdir(parents=True, exist_ok=False)
    args.intrinsics = args.run / "intrinsics.json"
    profile = Path("data/camera/intrinsics.json").read_text()
    args.intrinsics.write_text(profile)
    intrinsics = json.loads(profile)
    args.board = args.run / "board.json"
    with closing(PiCamera()) as camera:
        input("Set up the starting position and steady the camera, then press Enter. ")
        board = lock(capture_frames(camera, intrinsics["image_size"]), intrinsics["K"], intrinsics["dist"])
        args.board.write_text(json.dumps(board, indent=2))
        (args.run / "camera.json").write_text(json.dumps(camera.settings(), indent=2))
        for position in ("starting", "middlegame"):
            if position == "middlegame":
                input("Arrange a crowded middlegame without moving the board, then press Enter. ")
            image = camera.capture()
            save_image(args.run / f"{position}.png", image)
            args.out = args.run / f"{position}_boxes.png"
            args.mosaic = args.run / f"{position}_crops.png"
            show_boxes(image, args)
        print("Keep the board still for 50 frames.")
        def record():
            for number in range(50):
                frame = camera.capture()
                path = args.run / f"still_{number:02}.png"
                if not cv2.imwrite(str(path), frame):
                    raise OSError(f"Could not save {path}")
                yield frame
        metrics = compare_warps(record(), board["H"])
        report = json.dumps(metrics, indent=2)
        (args.run / "comparison.json").write_text(report)
        print(report)


if __name__ == "__main__":
    main()
