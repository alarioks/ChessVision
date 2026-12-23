"""Check a locked board once per second for ten minutes, then after a nudge."""
import argparse
import json
import time
from contextlib import closing
from pathlib import Path

from chessvision.board import check_bump
from chessvision.camera import PiCamera
from chessvision.table_bump import TableBump


def table_trial(camera, roi):
    tracker = TableBump(camera.capture(), roi)
    skipped = over = 0
    start = time.monotonic()
    for tick in range(1, 601):
        time.sleep(max(0, start + tick - time.monotonic()))
        alarm, distance = tracker.update(camera.capture())
        skipped += distance is None
        over += distance is not None and distance > tracker.threshold
        if alarm:
            print(f"Bump event at {tick}s; relative shift {distance:.3f} px", flush=True)
        if tick % 60 == 0:
            print(f"{tick}/600: {over} above threshold, {skipped} skipped", flush=True)
    if tracker.triggered:
        print("Still test failed; acquire a new lock before testing a nudge.")
        return
    input("Nudge the board, remove your hand, then press Enter. ")
    for _ in range(5):
        _, distance = tracker.update(camera.capture())
        print(f"After nudge: relative shift {distance} px, event latched={tracker.triggered}")
        time.sleep(0.2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path, nargs="?", help="Current session's board.json")
    parser.add_argument("--table-roi", type=int, nargs=4, metavar=("X", "Y", "W", "H"),
                        help="Use a fresh reference and a textured patch on the stationary table")
    args = parser.parse_args()
    if (args.board is None) == (args.table_roi is None):
        parser.error("Choose either a board.json or --table-roi X Y W H")
    if args.table_roi is not None:
        with closing(PiCamera()) as camera:
            table_trial(camera, args.table_roi)
        return
    locked = json.loads(args.board.read_text())
    with closing(PiCamera()) as camera:
        alarms = skipped = 0
        start = time.monotonic()
        for tick in range(1, 601):
            time.sleep(max(0, start + tick - time.monotonic()))
            moved, distance = check_bump(camera.capture(), locked)
            alarms += moved
            skipped += distance is None
        print(f"Still test: {alarms} alarms, {skipped} skipped, {600-skipped} checked")
        input("Nudge the board about 1 mm, remove your hand, then press Enter. ")
        moved, distance = check_bump(camera.capture(), locked)
        print(f"After nudge: moved={moved}, mean displacement={distance} px")


if __name__ == "__main__":
    main()
