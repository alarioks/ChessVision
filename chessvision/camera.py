"""Capture OpenCV BGR frames from a Camera Module 3 or a recorded session."""

from __future__ import annotations

import re
import time
from pathlib import Path

import cv2
import numpy as np


class PiCamera:
    """Start the camera, let automatic controls settle, then lock them."""

    def __init__(self, *, lens_position=None):
        # Keep folder playback usable on computers without the Pi camera stack.
        from libcamera import controls
        from picamera2 import Picamera2

        camera = Picamera2()
        try:
            config = camera.create_still_configuration(
                main={"size": (2304, 1296), "format": "RGB888"},
                controls={"AfMode": controls.AfModeEnum.Continuous},
            )
            camera.configure(config)
            camera.start()
            time.sleep(2)
            metadata = camera.capture_metadata()
            self._settings = {
                "ExposureTime": metadata["ExposureTime"],
                "AnalogueGain": metadata["AnalogueGain"],
                "ColourGains": tuple(metadata["ColourGains"]),
                "LensPosition": metadata["LensPosition"] if lens_position is None else lens_position,
            }
            camera.set_controls({
                "AeEnable": False,
                "AwbEnable": False,
                "AfMode": controls.AfModeEnum.Manual,
                **self._settings,
            })
            # Control updates take several frames to reach the sensor.
            for _ in range(5):
                camera.capture_metadata()
        except BaseException:
            camera.close()
            raise
        self._camera = camera

    def capture(self) -> np.ndarray:
        """Return one H × W × 3 uint8 frame. Picamera2 RGB888 stores BGR bytes."""
        return self._camera.capture_array("main")

    def capture_with_metadata(self):
        """Pair pixels and settings from the same completed request."""
        request = self._camera.capture_request()
        try:
            return request.make_array("main").copy(), request.get_metadata()
        finally:
            request.release()

    def settings(self) -> dict:
        """Return the four requested manual values for camera.json."""
        return self._settings.copy()

    def close(self) -> None:
        self._camera.close()


class FolderCamera:
    """Replay numbered snapshots in order, raising EOFError after the last one."""

    def __init__(self, folder: str | Path):
        paths = [
            path for path in Path(folder).iterdir()
            if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png"}
        ]
        if not paths:
            raise ValueError(f"No JPEG or PNG frames found in {folder}")

        def frame_order(path):
            return [int(part) if part.isdigit() else part
                    for part in re.split(r"(\d+)", path.name)]

        self._frames = iter(sorted(paths, key=frame_order))

    def capture(self) -> np.ndarray:
        path = next(self._frames, None)
        if path is None:
            raise EOFError("End of recorded frames")
        frame = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if frame is None:
            raise OSError(f"Could not read frame {path}")
        return frame
