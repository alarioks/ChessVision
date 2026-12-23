"""Compare fixed and per-frame board alignment on a labeled image pair."""

import argparse
from pathlib import Path

import cv2
import numpy as np

from chessvision.board import compute_homography, detect_markers
from chessvision.config import square_name
from chessvision.squares import all_squares, warp

TAPE_DRIFT = (Path(__file__).resolve().parents[1] / "results" /
              "step-4-board-geometry" / "tape-drift-20261222-183302")


def square_scores(reference, candidate):
    """Mean absolute grayscale difference per square, in intensity levels."""
    difference = cv2.absdiff(reference, candidate)
    return all_squares(difference).mean(axis=(1, 2, 3))


def read_frame(path):
    image = cv2.imread(path)
    if image is None:
        raise ValueError(f"Cannot read {path}")
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def report(label, scores, expected, threshold):
    ranked = sorted(range(64), key=lambda i: scores[i], reverse=True)
    flagged = {square_name(i) for i in ranked if scores[i] >= threshold}
    print(f"{label}: flagged={', '.join(sorted(flagged)) or 'none'}")
    print(f"  false positives: {', '.join(sorted(flagged - expected)) or 'none'}")
    print(f"  missed squares:  {', '.join(sorted(expected - flagged)) or 'none'}")
    print("  top scores: " + ", ".join(f"{square_name(i)}={scores[i]:.2f}" for i in ranked[:5]))


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, epilog="Without image paths, replay the saved tape-drift pair.")
    parser.add_argument("reference", nargs="?")
    parser.add_argument("candidate", nargs="?")
    parser.add_argument("--threshold", type=float,
                        help="Same grayscale difference threshold for both methods (0-255)")
    parser.add_argument("--expected", nargs="*",
                        choices=[square_name(i) for i in range(64)],
                        help="Squares known to have changed; pass with no names for a still pair")
    args = parser.parse_args()
    if args.reference is None and args.candidate is None:
        if args.expected:
            parser.error("The saved tape-drift pair has no expected square changes")
        args.reference = str(TAPE_DRIFT / "start.png")
        args.candidate = str(TAPE_DRIFT / "end.png")
        if not all(Path(path).is_file() for path in (args.reference, args.candidate)):
            parser.error("Saved pair missing. Fetch it with: python3 -m tools.storage fetch "
                         "results/step-4-board-geometry/tape-drift-20261222-183302")
        args.expected = []
        if args.threshold is None:
            args.threshold = 5
        print(f"Saved tape-drift pair: start.png -> end.png (threshold {args.threshold:g})")
    elif args.candidate is None or args.expected is None or args.threshold is None:
        parser.error("Custom comparisons require both image paths, --threshold and --expected")
    if not 0 < args.threshold <= 255:
        parser.error("--threshold must be greater than 0 and at most 255")
    try:
        reference, candidate = map(read_frame, (args.reference, args.candidate))
        if reference.shape != candidate.shape:
            raise ValueError("Use frames with the same resolution")
        locked, error = compute_homography(detect_markers(reference))
    except ValueError as exc:
        parser.error(f"Cannot set reference: {exc}")
    reference_warp = warp(reference, locked)
    expected = set(args.expected)
    print(f"Reference fit error: {error:.2f} warped px")
    report("Fixed", square_scores(reference_warp, warp(candidate, locked)),
           expected, args.threshold)
    try:
        updated, error = compute_homography(detect_markers(candidate))
    except ValueError as exc:
        print(f"Updated: unobservable ({exc})")
        return
    print(f"Candidate fit error: {error:.2f} warped px")
    report("Updated", square_scores(reference_warp, warp(candidate, updated)),
           expected, args.threshold)


if __name__ == "__main__":
    main()
