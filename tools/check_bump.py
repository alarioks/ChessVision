"""Check a locked board once per second for ten minutes, then after a nudge."""
import argparse
import json
import time
from contextlib import closing
from pathlib import Path

from chessvision.board import check_bump
from chessvision.camera import PiCamera


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path, help="Current session's board.json")
    locked = json.loads(parser.parse_args().board.read_text())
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
