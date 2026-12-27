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


def record_frames(camera, folder, image_size, seconds, every, *, on_first=None, on_frame=None,
                  stop=None, on_interruption=None):
    """Sample camera reads, not a presumed frame rate. Keep read 0, N, 2N, ..."""
    frames = folder / "frames"
    frames.mkdir()
    captured = saved = 0
    with (folder / "frames.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["frame", "file", "capture_index", "elapsed_s", "sensor_timestamp_ns"])
        print(f"Recording for {seconds:g} s, keeping every {every} frame(s).", flush=True)
        start = monotonic()
        while monotonic() - start < seconds and not (stop and stop.is_set()):
            index = captured
            captured += 1
            if index % every:
                camera.capture()
                continue
            try:
                frame, metadata = camera.capture_with_metadata()
            except (OSError, RuntimeError, cv2.error):
                if not saved or not on_interruption:
                    raise
                on_interruption("The camera stopped sending frames.")
                break
            elapsed = monotonic() - start
            if list(frame.shape[:2][::-1]) != image_size:
                raise ValueError("Frame size changed during recording")
            if shutil.disk_usage(folder).free < RESERVE_BYTES + frame.nbytes:
                if saved and on_interruption:
                    on_interruption("Recording stopped to keep 1 GiB free on the Pi.")
                    break
                raise OSError("Stopping to keep 1 GiB of disk space free")
            if not saved and on_first:
                on_first(frame)
            path = frames / f"frame_{saved:06d}.png"
            if not cv2.imwrite(str(path), frame):
                raise OSError(f"Could not write {path}")
            writer.writerow([saved, path.relative_to(folder).as_posix(), index,
                             f"{elapsed:.6f}", metadata.get("SensorTimestamp")])
            stream.flush()
            saved += 1
            if on_frame:
                # This callback sees only frames that made it to the recording.
                on_frame(frame, saved, elapsed)
    if not saved:
        raise ValueError("No frames recorded")
    return saved


def recording_paths(name, seconds, every):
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

    return folder, partial


def record_open_camera(camera, paths, seconds, every, *, on_lock=None, on_first=None, on_frame=None,
                       stop=None, experiment=None):
    """Share a camera with live inspection without opening a second camera stream."""
    folder, partial = paths
    intrinsics = json.loads(PROFILE.read_text())
    print("Locking board from 30 frames. Keep the board clear and steady.", flush=True)

    def observations():
        for i, image in enumerate(capture_frames(camera, intrinsics["image_size"]), 1):
            if on_lock:
                on_lock(image, i)
            yield image

    board = lock(observations(), intrinsics["K"], intrinsics["dist"])
    board["time"] = datetime.now().astimezone().isoformat()
    board["recording"] = {"seconds": seconds, "every": every}
    board["geometry"] = {
        "square_mm": config.SQUARE_MM, "king_height_mm": config.KING_HEIGHT_MM,
        "marker_corners_mm": {k: v.tolist() for k, v in config.MARKER_CORNERS_MM.items()},
        "square_px": config.SQUARE_PX, "border_px": config.BORDER_PX,
    }
    if stop and stop.is_set():
        raise InterruptedError("Setup stopped before recording.")
    # Only expose a publishable collection after all images and the CSV are closed.
    partial.mkdir(parents=True)
    print(f"Recording in {partial} until complete.", flush=True)
    save_json(partial / "board.json", board)
    save_json(partial / "camera.json", camera.settings())
    save_json(partial / "intrinsics.json", intrinsics)
    interruptions = []
    try:
        count = record_frames(camera, partial, intrinsics["image_size"], seconds, every,
                              on_first=on_first, on_frame=on_frame, stop=stop,
                              on_interruption=interruptions.append if experiment is not None else None)
    except Exception:
        # A cancelled setup has no footage. Preserve anything that reached disk.
        if experiment is not None and not any((partial / "frames").glob("*.png")):
            shutil.rmtree(partial)
        raise
    if experiment is not None:
        save_json(partial / "experiment.json", dict(
            experiment, captured_at=board["time"], frames=count,
            interruption=" ".join(interruptions),
            stopped_early=bool(interruptions or (stop and stop.is_set()))))
    partial.rename(folder)
    print(f"Saved {count} frames and metadata in {folder}")
    return folder


def record(name, seconds, every):
    paths = recording_paths(name, seconds, every)
    with closing(PiCamera()) as camera:
        record_open_camera(camera, paths, seconds, every)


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
