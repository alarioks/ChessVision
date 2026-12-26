import csv
import json
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from chessvision.camera import FolderCamera
from chessvision.config import SQUARE_MM
from tests.synthetic import make_synthetic_view
from tools import record_still as recorder


class FakeCamera:
    def __init__(self):
        image, _ = make_synthetic_view(supersample=1)
        self.image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        self.reads = 0
        self.closed = False

    def capture(self):
        self.reads += 1
        self.image[0, 0] = [self.reads, 20, 200]
        return self.image

    def capture_with_metadata(self):
        return self.capture(), {"SensorTimestamp": self.reads * 250_000_000}

    def settings(self):
        return {"LensPosition": 0.85}

    def close(self):
        self.closed = True


@pytest.fixture
def camera(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    recorder.PROFILE.parent.mkdir(parents=True)
    recorder.PROFILE.write_text(json.dumps({
        "image_size": [1024, 800], "dist": [0] * 5,
        "K": [[1200, 0, 512], [0, 1200, 400], [0, 0, 1]],
    }))
    camera = FakeCamera()
    monkeypatch.setattr(recorder, "PiCamera", lambda: camera)
    monkeypatch.setattr(recorder, "monotonic", lambda: camera.reads * 0.25)
    monkeypatch.setattr(recorder.shutil, "disk_usage", lambda _: SimpleNamespace(free=2**32))
    return camera


def test_record_and_replay(camera):
    recorder.record("sample", seconds=1.5, every=2)
    assert camera.closed and camera.reads == 30 + 6
    folder = Path("data/experiments/sample")
    board = json.loads((folder / "board.json").read_text())
    assert board["geometry"]["square_mm"] == SQUARE_MM
    assert np.shape(board["H"]) == (3, 3)
    assert json.loads((folder / "camera.json").read_text()) == camera.settings()
    profile = json.loads(recorder.PROFILE.read_text())
    assert json.loads((folder / "intrinsics.json").read_text()) == profile
    with (folder / "frames.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert [int(row["capture_index"]) for row in rows] == [0, 2, 4]
    assert [float(row["elapsed_s"]) for row in rows] == [0.25, 0.75, 1.25]
    replay = FolderCamera(folder / "frames")
    for i, row in enumerate(rows):
        assert (folder / row["file"]).is_file()
        assert int(row["sensor_timestamp_ns"]) == (31 + 2 * i) * 250_000_000
        expected = camera.image.copy()
        expected[0, 0, 0] = 31 + 2 * i
        np.testing.assert_array_equal(replay.capture(), expected)
    with pytest.raises(EOFError):
        replay.capture()
    with pytest.raises(FileExistsError):
        recorder.record("sample", 1, 1)


def test_failed_lock_does_not_reserve_name(camera):
    camera.image.fill(0)
    with pytest.raises(ValueError, match="Marker"):
        recorder.record("retry", 1, 1)
    assert camera.closed
    assert not recorder.ROOT.exists()


def test_failed_write_keeps_only_successful_rows(camera, monkeypatch):
    write = cv2.imwrite
    monkeypatch.setattr(cv2, "imwrite", lambda p, im: camera.reads == 31 and write(p, im))
    with pytest.raises(OSError, match="Could not write"):
        recorder.record("broken", 2, 1)
    assert camera.closed and not (recorder.ROOT / "broken").exists()
    with (recorder.ROOT / ".broken.partial/frames.csv").open() as stream:
        assert len(list(csv.DictReader(stream))) == 1
    with pytest.raises(FileExistsError):
        recorder.record("broken", 2, 1)


def test_low_space_stops_recording(camera, monkeypatch):
    monkeypatch.setattr(recorder.shutil, "disk_usage", lambda _: SimpleNamespace(free=2**30))
    with pytest.raises(OSError, match="disk space"):
        recorder.record("full", 1, 1)
    assert camera.closed and not (recorder.ROOT / "full").exists()


@pytest.mark.parametrize("name,seconds,every", [
    ("../bad", 1, 1), ("x.dvc", 1, 1), ("x", 0, 1), ("x", float("nan"), 1), ("x", 1, 0),
])
def test_invalid_arguments_rejected_before_camera(name, seconds, every, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError):
        recorder.record(name, seconds, every)


def test_registered_experiment_cannot_be_reused(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    recorder.ROOT.mkdir(parents=True)
    (recorder.ROOT / "registered.dvc").touch()
    with pytest.raises(FileExistsError):
        recorder.record("registered", 1, 1)
