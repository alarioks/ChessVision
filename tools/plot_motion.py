"""Replay a Step 5.1 recording and save a motion plot and per-frame CSV."""

import argparse
import csv
import json
from pathlib import Path
from typing import NamedTuple, Optional

import cv2
import numpy as np

from chessvision import config
from chessvision.board import compute_homography, detect_markers
from chessvision.change import StillnessDetector
from chessvision.squares import warp


class Reading(NamedTuple):
    frame: int
    elapsed_s: float
    motion: Optional[float]
    state: str


def load_lock(folder, alignment):
    return lock_properties(json.loads((folder / "board.json").read_text()), alignment)


def lock_properties(board, alignment):
    """Validate a saved board lock from disk or a verified M1 recording."""
    locked = np.asarray(board["H"], dtype=float)
    if locked.shape != (3, 3) or not np.isfinite(locked).all() or np.linalg.matrix_rank(locked) != 3:
        raise ValueError("Invalid homography in board.json")
    geometry = board["geometry"]
    if geometry["border_px"] != config.BORDER_PX or geometry["square_px"] != config.SQUARE_PX:
        raise ValueError("The recorded warp size differs from the current grid")
    # The marker fitter uses the active board dimensions, unlike the saved H.
    corners = {str(k): v.tolist() for k, v in config.MARKER_CORNERS_MM.items()}
    if alignment == "updated" and (geometry["marker_corners_mm"] != corners
                                   or geometry["square_mm"] != config.SQUARE_MM):
        raise ValueError("Marker geometry differs from the recording. Use --alignment fixed.")
    return locked


def align(image, locked, alignment):
    """Use the same visibility requirement for both alignment experiments."""
    markers = detect_markers(image)
    if len(markers) != 4:
        return None
    if alignment == "fixed":
        return warp(image, locked)
    try:
        H, _ = compute_homography(markers)
    except ValueError:
        return None
    return warp(image, H)


def replay(folder, detector, alignment="updated"):
    """Stream PNGs in recorded order. Keep only scalar readings for the plot."""
    locked = load_lock(folder, alignment)
    size = json.loads((folder / "intrinsics.json").read_text())["image_size"]
    detector.reset()
    readings = []
    with (folder / "frames.csv").open(newline="") as stream:
        rows = csv.DictReader(stream)
        for i, row in enumerate(rows):
            timestamp = float(row["elapsed_s"])
            path = Path(row["file"])
            if int(row["frame"]) != i or path.parent != Path("frames") or path.suffix != ".png":
                raise ValueError(f"Invalid frame number or PNG path at CSV line {rows.line_num}")
            image = cv2.imread(str(folder / path))
            if image is None or list(image.shape[:2][::-1]) != size:
                raise ValueError(f"Unreadable or wrong-sized frame: {path}")
            board = align(image, locked, alignment)
            motion, still = detector.update(board, timestamp)
            if board is None:
                state = "skipped"
            elif motion is None:
                state = "reference"
            elif motion >= detector.threshold:
                state = "moving"
            else:
                state = "still" if still else "settling"
            readings.append(Reading(i, timestamp, motion, state))
    if not readings:
        raise ValueError("No frames in frames.csv")
    return readings


def plot(readings, detector, title, output):
    from matplotlib.figure import Figure

    figure = Figure(figsize=(10, 4), layout="constrained")
    ax = figure.subplots()
    times = [r.elapsed_s for r in readings]
    # None breaks the line: no score is available across a lost observation.
    ax.plot(times, [r.motion for r in readings], ".-", color="#245296",
            linewidth=1.3, markersize=4, label="Motion")
    ax.axhline(detector.threshold, linestyle="--", color="#ba4919",
               label=f"Threshold {detector.threshold:g}")
    start = None
    for i, row in enumerate(readings):
        if row.state == "still":
            if start is None:
                start = row.elapsed_s
            if i == len(readings) - 1 or readings[i + 1].state != "still":
                ax.axvspan(start, row.elapsed_s, color="#2b9366", alpha=0.18)
                start = None
    # A single confirmed sample has no width to shade.
    still = [r for r in readings if r.state == "still"]
    ax.scatter([r.elapsed_s for r in still], [r.motion for r in still], s=12,
               color="#16754b", label=f"Still after {detector.duration_s:g} s", zorder=3)
    skipped = [r.elapsed_s for r in readings if r.state == "skipped"]
    if skipped:
        ax.scatter(skipped, [0.95] * len(skipped), transform=ax.get_xaxis_transform(),
                   marker="x", color="#903559", label="Skipped")
    ax.set(title=title, xlabel="Elapsed time (s)", ylabel="Mean absolute difference (gray levels)")
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", alpha=0.2)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.1), ncol=4, frameon=False)
    figure.savefig(output, dpi=150)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path, help="Experiment directory containing frames.csv")
    parser.add_argument("--alignment", choices=["updated", "fixed"], default="updated")
    parser.add_argument("--threshold", type=float, default=3.0, help="Gray levels (default: 3)")
    parser.add_argument("--duration", type=float, default=0.5, help="Seconds below threshold")
    parser.add_argument("--max-gap", type=float, default=0.5, help="Longest allowed frame interval in seconds")
    parser.add_argument("--out", type=Path, help="Output .png path; also writes a matching .csv")
    args = parser.parse_args()
    folder = args.recording
    output = args.out or Path("results/step-5-change-detection") / f"{folder.name}_{args.alignment}.png"
    if output.suffix != ".png" or folder.resolve() in output.resolve().parents:
        parser.error("Choose a .png output path outside the recording")
    try:
        detector = StillnessDetector(args.threshold, args.duration, args.max_gap)
        readings = replay(folder, detector, args.alignment)
        output.parent.mkdir(parents=True, exist_ok=True)
        plot(readings, detector, f"{folder.name} ({args.alignment} alignment)", output)
        with output.with_suffix(".csv").open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(Reading._fields)
            writer.writerows(readings)
    except (ValueError, KeyError, TypeError, OSError, ImportError, cv2.error) as exc:
        parser.error(str(exc))
    print(f"{len(readings)} frames, {sum(r.motion is not None for r in readings)} comparisons, "
          f"{sum(r.state == 'skipped' for r in readings)} skipped, "
          f"{sum(r.state == 'still' for r in readings)} still")
    print(f"Saved {output} and {output.with_suffix('.csv')}")


if __name__ == "__main__":
    main()
