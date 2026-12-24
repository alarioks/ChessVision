import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from tools.charuco_live import LIMIT, Session, target


class TestLiveCapture(unittest.TestCase):
    def settings(self):
        return {"LensPosition": 0.85}

    def capture_with_metadata(self):
        return self.frame.copy(), {"LensPosition": self.lens}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.frame = np.full((1296, 2304, 3), 220, dtype=np.uint8)
        pattern = target().generateImage((700, 1000))
        self.frame[148:1148, 802:1502] = pattern[..., None]
        self.lens = 0.85
        self.session = Session(self, Path(folder.name) / "run")

    def test_exact_frame_without_overlay(self):
        original = self.frame.copy()
        _, info = self.session.preview()
        self.assertEqual(info["corners"], 54)
        self.frame.fill(0)
        self.session.preview()
        name = self.session.save(info["token"])
        self.assertEqual(name, "view_00.png")
        np.testing.assert_array_equal(cv2.imread(str(self.session.folder / name)), original)
        with self.assertRaises(ValueError):
            self.session.save(info["token"])
        self.assertEqual(self.session.count, 1)
        with self.assertRaises(FileExistsError):
            Session(self, self.session.folder)

    def test_reject_unusable_and_stale_frames(self):
        _, info = self.session.preview()
        with patch("tools.charuco_live.time.monotonic", return_value=float("inf")):
            with self.assertRaises(ValueError):
                self.session.save(info["token"])
        for lens, count in [(2.6, 0), (0.85, LIMIT), (0.85, 0)]:
            self.lens = lens
            self.session.count = count
            if lens == 0.85 and not count:
                self.frame.fill(0)
            _, info = self.session.preview()
            self.assertTrue(info["reason"])
            with self.assertRaises(ValueError):
                self.session.save(info["token"])
