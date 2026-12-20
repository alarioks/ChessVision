"""Lock the board geometry for a stationary Raspberry Pi camera session."""

import json
from contextlib import closing
from datetime import datetime
from pathlib import Path

from chessvision.board import lock
from chessvision.camera import PiCamera


def capture_frames(camera, image_size):
    for _ in range(30):
        frame = camera.capture()
        if list(frame.shape[:2][::-1]) != image_size:
            raise ValueError("Capture size differs from the intrinsics image size")
        yield frame


def main() -> None:
    intrinsics = json.loads(Path("data/camera/intrinsics.json").read_text())
    with closing(PiCamera()) as camera:
        settings = camera.settings()
        frames = capture_frames(camera, intrinsics["image_size"])
        board = lock(frames, intrinsics["K"], intrinsics["dist"])

    now = datetime.now().astimezone()
    board["time"] = now.isoformat()
    session = Path("data/sessions") / now.strftime("%Y%m%d-%H%M")
    if session.exists():
        session = session.with_name(now.strftime("%Y%m%d-%H%M%S-%f"))
    session.mkdir(parents=True)
    for name, data in [("board", board), ("camera", settings)]:
        (session / f"{name}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")

    print(f"Saved board and camera settings in {session}")
    print(f"Height {board['height_mm']:.1f} mm, tilt {board['tilt_deg']:.2f} degrees")
    print(f"Corner jitter {board['jitter_px']:.3f} camera px")
    print(f"Homography error {board['homography_error_warp_px']:.3f} warped px")
    print(f"Pose error {board['pose_error_px']:.3f} camera px")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, ImportError) as exc:
        raise SystemExit(str(exc)) from exc
