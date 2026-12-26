"""Replay a fixed-position board-area check on the Pi."""
import argparse
import csv
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from chessvision.board import compute_homography, detect_markers
from chessvision.config import BORDER_PX, SQUARE_PX

# Final position from the guided game. No chess moves occur in this recording.
POSITION = '6k1/r1Nn1ppp/nq1B2b1/4p3/4P1P1/Q2P1N1P/5P2/2R3K1'


def controls():
    squares = ''.join('.' * int(c) if c.isdigit() else c for c in POSITION if c != '/')
    return np.array([i for i, c in enumerate(squares) if c == '.'])


def tiles(image, transform):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    board = cv2.warpPerspective(gray, transform, (256, 256), flags=cv2.INTER_LINEAR)
    return board.reshape(8, 32, 8, 32).transpose(0, 2, 1, 3).reshape(64, 32, 32)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('recording', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(2)
    with (args.recording / 'frames.csv').open() as f:
        rows = list(csv.DictReader(f))
    reference = min(rows, key=lambda r: abs(float(r['seconds']) - 2))
    image = cv2.imread(str(args.recording / reference['file']))
    H, _ = compute_homography(detect_markers(image))
    scale = 32 / SQUARE_PX
    shift = -scale * BORDER_PX + (scale - 1) / 2
    transform = np.array([[scale, 0, shift], [0, scale, shift], [0, 0, 1]]) @ H
    initial = tiles(image, transform).astype(np.float32)
    empty = controls()
    parity = (empty // 8 + empty % 8) % 2
    groups = [empty[parity == c] for c in (0, 1)]
    def levels(squares):
        medians = np.median(squares[empty, 8:24, 8:24], axis=(1, 2))
        return np.array([np.median(medians[parity == c]) for c in (0, 1)])
    assert all(len(g) for g in groups)
    base = levels(initial)
    with args.output.open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['seconds', 'file', 'peak_square_error', 'gain', 'offset', 'elapsed_ms'])
        for row in rows:
            frame = cv2.imread(str(args.recording / row['file']))
            start = perf_counter()
            now = tiles(frame, transform)
            observed = levels(now)
            gain = (observed[1] - observed[0]) / (base[1] - base[0])
            offset = observed[0] - gain * base[0]
            peak = (np.abs((now - offset) / gain - initial).mean(axis=(1, 2)).max()
                    if gain > 0.05 else float('inf'))
            writer.writerow([max(0, float(row['seconds'])), row['file'], peak, gain,
                             offset, (perf_counter() - start) * 1000])


if __name__ == '__main__':
    main()
