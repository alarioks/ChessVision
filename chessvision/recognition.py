"""Create 64 square predictions from user-selected ONNX models."""

from pathlib import Path
import json

import cv2
import numpy as np

from chessvision.board import compute_homography, detect_markers
from chessvision.config import MARKER_CORNERS_MM
from chessvision.squares import all_squares, box_crop, box_crop_transforms, warp


def predict_board(frame, models, profile=Path("data/camera/intrinsics.json")):
    selected = models.status()
    if not selected["visibility"] or not (selected["all13"] or
                                          (selected["occupancy"] and selected["piece"])):
        raise ValueError("Select visibility and either all13 or occupancy plus piece models.")
    markers = detect_markers(frame)
    if len(markers) != 4:
        raise ValueError("All four markers must be visible.")
    H, error = compute_homography(markers)
    if error > 5:
        raise ValueError("Board alignment is uncertain.")
    board = warp(frame, H)
    names = ["visibility"] + (["all13"] if selected["all13"] else ["occupancy", "piece"])
    crop_cache = {}
    pose = None
    def crops(role):
        nonlocal pose
        config = selected[role]
        key = (config["crop"], config["width"], config["height"])
        if key not in crop_cache:
            if config["crop"] == "flat":
                images = all_squares(board)
            else:
                if pose is None:
                    camera = json.loads(profile.read_text())
                    if list(frame.shape[:2][::-1]) != camera["image_size"]:
                        raise ValueError("Camera image size differs from calibration.")
                    object_points = np.column_stack((np.vstack(list(MARKER_CORNERS_MM.values())),
                                                     np.zeros(16)))
                    image_points = np.vstack([markers[i] for i in MARKER_CORNERS_MM]).astype(float)
                    ok, rvec, tvec = cv2.solvePnP(object_points, image_points,
                                                  np.asarray(camera["K"], dtype=float),
                                                  np.asarray(camera["dist"], dtype=float),
                                                  flags=cv2.SOLVEPNP_IPPE)
                    if not ok or not np.isfinite(rvec).all() or not np.isfinite(tvec).all():
                        raise ValueError("Cannot estimate the board pose.")
                    pose = (rvec, tvec, camera["K"], camera["dist"])
                width, height = config["width"], config["height"]
                transforms = box_crop_transforms(*pose, width, height)
                images = [box_crop(frame, transforms, square, width, height) for square in range(64)]
            crop_cache[key] = [cv2.cvtColor(image, cv2.COLOR_BGR2RGB) for image in images]
        return crop_cache[key]
    readable = models.predict("visibility", crops("visibility"))[:, 1]
    if "all13" in names:
        probabilities = models.predict("all13", crops("all13"))
    else:
        occupancy = models.predict("occupancy", crops("occupancy"))
        piece = models.predict("piece", crops("piece"))
        probabilities = np.column_stack((occupancy[:, 0], occupancy[:, 1, None] * piece))
    if any((models.status().get(role) or {}).get("sha256") != selected[role]["sha256"] for role in names):
        raise ValueError("Selected models changed during inspection.")
    return probabilities, readable, board, markers
