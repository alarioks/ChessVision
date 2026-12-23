import json

import cv2
import numpy as np

from chessvision.board import check_bump, compute_homography, detect_markers
from tests.synthetic import make_synthetic_view
from tools.camera_setup import compare_warps
from chessvision.table_bump import TableBump


def test_table_bump_ignores_common_motion_and_latches_once():
    image, _ = make_synthetic_view()
    image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    roi = (20, 20, 32, 32)
    tape = np.random.default_rng(5).integers(0, 256, (32, 32, 3), dtype=np.uint8)
    image[20:52, 20:52] = tape
    tracker = TableBump(image, roi)
    shifted = np.roll(image, 4, axis=1)
    event, distance = tracker.update(shifted)
    assert not event and distance < 0.3
    shifted[20:52, 20:52] = tape
    assert not tracker.update(shifted)[0]
    assert tracker.update(np.zeros_like(image)) == (False, None)
    assert [tracker.update(shifted)[0] for _ in range(5)] == [False, False, True, False, False]


def test_bump_and_missing_markers():
    image, _ = make_synthetic_view()
    markers = detect_markers(image)
    locked = json.loads(json.dumps(dict(median_corners={i: v.tolist() for i, v in markers.items()},
                                        jitter_px=0.1)))
    assert check_bump(image, locked) == (False, 0.0)
    moved, distance = check_bump(np.roll(image, 3, axis=1), locked)
    assert moved and abs(distance - 3) < 0.05
    blank = np.zeros_like(image)
    assert check_bump(blank, locked) == (False, None)
    H, _ = compute_homography(markers)
    report = compare_warps([image, image, blank, image], H)
    assert report['consecutive_pairs'] == 1 and report['all_markers_visible'] == 3
    assert report['locked_mean_difference'] == report['per_frame_mean_difference'] == 0
