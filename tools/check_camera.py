"""Measure brightness on a stationary scene with a red object in view."""

import argparse
from contextlib import closing, nullcontext
from pathlib import Path

import cv2

from chessvision.camera import FolderCamera, PiCamera


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, help="Replay 100 saved frames instead of using the Pi")
    parser.add_argument("--out", type=Path, default=Path("data/camera/check.png"))
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)

    brightness = []
    try:
        source = nullcontext(FolderCamera(args.folder)) if args.folder else closing(PiCamera())
        with source as camera:
            if isinstance(camera, PiCamera):
                print("Locked settings:", camera.settings())
            for number in range(1, 101):
                frame = camera.capture()
                if number == 1:
                    if not cv2.imwrite(str(args.out), frame):
                        raise OSError(f"Could not save {args.out}")
                    print(f"Check that the red object looks red in {args.out}")
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                brightness.append(float(gray.mean()))
                print(f"Frame {number:3d}: {brightness[-1]:.4f}")
    except EOFError:
        raise SystemExit(f"Expected 100 frames, found {len(brightness)}") from None
    except (ImportError, OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    spread = max(brightness) - min(brightness)
    print(f"Brightness range (max - min): {spread:.4f} grey levels")
    if spread >= 1:
        raise SystemExit("Brightness varied by at least one grey level")
    print("Brightness check passed.")


if __name__ == "__main__":
    main()
