"""Record a timed sequence of raw board views for Step 5 replay."""

import argparse
import csv
from contextlib import closing
from datetime import datetime
import json
import math
from pathlib import Path
import shutil
from time import monotonic

import cv2

from chessvision import config
from chessvision.board import lock
from chessvision.camera import PiCamera
from tools.lock_board import capture_frames
from tools.storage import target


ROOT = Path("data/experiments")
PROFILE = Path("data/camera/intrinsics.json")
RESERVE_BYTES = 1024**3


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def record_frames(camera, folder, image_size, seconds, every):
    """Sample camera reads, not a presumed frame rate. Keep read 0, N, 2N, ..."""
    frames = folder / "frames"
    frames.mkdir()
    captured = saved = 0
    with (folder / "frames.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["frame", "file", "capture_index", "elapsed_s", "sensor_timestamp_ns"])
        print(f"Recording for {seconds:g} s, keeping every {every} frame(s).", flush=True)
        start = monotonic()
        while monotonic() - start < seconds:
            index = captured
            captured += 1
            if index % every:
                camera.capture()
                continue
            frame, metadata = camera.capture_with_metadata()
            elapsed = monotonic() - start
            if list(frame.shape[:2][::-1]) != image_size:
                raise ValueError("Frame size changed during recording")
            if shutil.disk_usage(folder).free < RESERVE_BYTES + frame.nbytes:
                raise OSError("Stopping to keep 1 GiB of disk space free")
            path = frames / f"frame_{saved:06d}.png"
            if not cv2.imwrite(str(path), frame):
                raise OSError(f"Could not write {path}")
            writer.writerow([saved, path.relative_to(folder).as_posix(), index,
                             f"{elapsed:.6f}", metadata.get("SensorTimestamp")])
            stream.flush()
            saved += 1
    if not saved:
        raise ValueError("No frames recorded")
    return saved


def record(name, seconds, every):
    if not math.isfinite(seconds) or seconds <= 0 or every < 1:
        raise ValueError("--seconds must be positive and finite; --every must be at least 1")
    folder = target(f"{ROOT}/{name}")
    if folder.parent != ROOT or name.endswith(".dvc"):
        raise ValueError("Use one experiment name, not a path or DVC pointer")
    partial = ROOT / f".{name}.partial"
    for path in (folder, partial, ROOT / f"{name}.dvc",
                 Path("storage/catalog") / ROOT / f"{name}.json"):
        if path.exists():
            raise FileExistsError(f"{path} already exists. Choose a new --name.")

    intrinsics = json.loads(PROFILE.read_text())
    with closing(PiCamera()) as camera:
        print("Locking board from 30 frames. Keep the board clear and steady.", flush=True)
        frames = capture_frames(camera, intrinsics["image_size"])
        board = lock(frames, intrinsics["K"], intrinsics["dist"])
        board["time"] = datetime.now().astimezone().isoformat()
        board["recording"] = {"seconds": seconds, "every": every}
        board["geometry"] = {
            "square_mm": config.SQUARE_MM, "king_height_mm": config.KING_HEIGHT_MM,
            "marker_corners_mm": {k: v.tolist() for k, v in config.MARKER_CORNERS_MM.items()},
            "square_px": config.SQUARE_PX, "border_px": config.BORDER_PX,
        }
        # Only expose a publishable collection after all images and the CSV are closed.
        partial.mkdir(parents=True)
        print(f"Recording in {partial} until complete.", flush=True)
        save_json(partial / "board.json", board)
        save_json(partial / "camera.json", camera.settings())
        save_json(partial / "intrinsics.json", intrinsics)
        count = record_frames(camera, partial, intrinsics["image_size"], seconds, every)
    partial.rename(folder)
    print(f"Saved {count} frames and metadata in {folder}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="New experiment ID under data/experiments")
    parser.add_argument("--seconds", required=True, type=float, help="Duration after board lock")
    parser.add_argument("--every", type=int, default=1, metavar="N",
                        help="Keep the first frame and every Nth frame thereafter (default: 1)")
    args = parser.parse_args()
    try:
        record(args.name, args.seconds, args.every)
    except KeyboardInterrupt:
        raise SystemExit("Recording interrupted. Any partial files were kept.") from None
    except (ValueError, OSError, ImportError, RuntimeError, cv2.error) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
