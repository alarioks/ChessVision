import csv
import json
import sys

import cv2
import numpy as np
import pytest

from chessvision.change import (
    References, StillnessDetector, change_scores, changed_squares, correct_lighting,
    fit_lighting, lighting_ok,
)
from chessvision.config import BORDER_PX, WARP_SIZE, square_index
from chessvision.squares import all_squares
from tests.synthetic import make_synthetic_view
from tools import plot_motion, record_still


def board(gray=0):
    return np.full((WARP_SIZE, WARP_SIZE, 3), gray, dtype=np.uint8)


def test_stillness_uses_elapsed_time_and_consecutive_observations():
    detector = StillnessDetector(threshold=3, duration_s=0.5)
    assert detector.update(board(10), 0) == (None, False)
    assert detector.update(board(12), 0.1) == (2, False)
    assert detector.update(board(14), 0.599) == (2, False)
    assert detector.update(board(16), 0.6) == (2, True)
    # Equality with the threshold counts as motion, even when intensity falls.
    assert detector.update(board(13), 0.7) == (3, False)
    assert detector.update(board(13), 0.8) == (0, False)
    assert detector.update(board(13), 1.3) == (0, True)


def test_score_uses_grayscale_playing_area_and_not_the_marker_border():
    detector = StillnessDetector()
    image = board()
    detector.update(image, 0)
    image[:BORDER_PX] = 255
    image[:, -BORDER_PX:] = 255
    assert detector.update(image, 0.1) == (0, False)
    image[:, :WARP_SIZE // 2] = [0, 0, 255]
    # Half the playing area goes from black to red (76 grayscale levels).
    assert detector.update(image, 0.2) == (38, False)
    assert detector.update(board(), 0.3) == (38, False)


def test_missing_alignment_and_long_pause_break_continuity():
    detector = StillnessDetector(duration_s=0.25, max_gap_s=0.4)
    image = board()
    detector.update(image, 0)
    detector.update(image, 0.1)
    assert detector.update(image, 0.4).still
    assert detector.update(None, 0.45) == (None, False)
    assert detector.update(image, 0.5) == (None, False)
    assert detector.update(image, 0.6) == (0, False)
    assert detector.update(image, 2.0) == (None, False)
    assert detector.update(image, 2.1) == (0, False)
    assert detector.update(image, 2.4).still
    detector.reset()
    assert detector.update(image, 0) == (None, False)


@pytest.mark.parametrize("options", [
    {"threshold": 0}, {"threshold": float("nan")}, {"duration_s": -1},
    {"max_gap_s": float("inf")}, {"max_gap_s": 0},
])
def test_invalid_settings(options):
    with pytest.raises(ValueError):
        StillnessDetector(**options)


def test_invalid_timestamps_and_frames_do_not_corrupt_the_previous_view():
    detector = StillnessDetector()
    image = board(50)
    detector.update(image, 1)
    for timestamp in (1, 0.5, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            detector.update(board(10), timestamp)
    with pytest.raises(ValueError):
        detector.update(image[:100], 1.1)
    assert detector.update(image, 1.1) == (0, False)


@pytest.fixture
def recording(tmp_path, monkeypatch):
    """Drive the actual 5.1 writer with known times, motion and a missing marker."""
    monkeypatch.chdir(tmp_path)
    gray, _ = make_synthetic_view(supersample=1)
    frame = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    moved = frame.copy()
    moved[300:550, 350:650] = 0
    frames = iter([frame] * 30 + [frame, frame, frame, frame, moved, None, moved, moved])

    class Camera:
        time = 0.0

        def capture(self):
            self.time += 0.25
            image = next(frames)
            return image if image is not None else np.zeros_like(frame)

        def capture_with_metadata(self):
            return self.capture(), {}

        def settings(self):
            return {}

        def close(self):
            pass

    camera = Camera()
    monkeypatch.setattr(record_still, "PiCamera", lambda: camera)
    monkeypatch.setattr(record_still, "monotonic", lambda: camera.time)
    record_still.PROFILE.parent.mkdir(parents=True)
    record_still.save_json(record_still.PROFILE, {
        "image_size": [1024, 800], "dist": [0] * 5,
        "K": [[1200, 0, 512], [0, 1200, 400], [0, 0, 1]],
    })
    record_still.record("test-run", 2, 1)
    return tmp_path / "data/experiments/test-run"


@pytest.mark.parametrize("alignment", ["fixed", "updated"])
def test_recorder_to_detector(recording, alignment):
    rows = plot_motion.replay(recording, StillnessDetector(), alignment)
    assert [row.elapsed_s for row in rows] == [0.25 * i for i in range(1, 9)]
    assert [row.state for row in rows] == [
        "reference", "settling", "settling", "still", "moving", "skipped", "reference", "settling",
    ]
    assert rows[4].motion > 3
    assert rows[5].motion is None and rows[6].motion is None


def test_recording_geometry_mismatch_is_not_silent(recording):
    path = recording / "board.json"
    data = json.loads(path.read_text())
    data["geometry"]["square_mm"] = 55
    record_still.save_json(path, data)
    with pytest.raises(ValueError, match="Marker geometry"):
        plot_motion.replay(recording, StillnessDetector())


def test_plot_and_csv(recording, tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    output = tmp_path / "results/motion.png"
    monkeypatch.setattr(sys, "argv", ["plot_motion", str(recording), "--out", str(output)])
    plot_motion.main()
    image = cv2.imread(str(output))
    assert image is not None and image.std() > 1
    with output.with_suffix(".csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert rows[3]["state"] == "still"
    assert rows[5]["state"] == "skipped" and rows[5]["motion"] == ""


def test_references_only_change_on_acceptance():
    frame = all_squares(board(40))
    references = References(frame)
    frame.fill(80)
    assert np.all(references.squares == 40)
    assert not references.squares.flags.writeable

    e2, e4 = square_index("e2"), square_index("e4")
    frame[e4] = 120
    references.update(frame, [e4, e2])
    frame.fill(0)
    expected = all_squares(board(40))
    expected[e2] = 80
    expected[e4] = 120
    np.testing.assert_array_equal(references.squares, expected)

    references.update(frame)
    frame.fill(200)
    assert np.all(references.squares == 0)
    references.update(frame, [])
    assert np.all(references.squares == 0)
    mask = np.arange(64) == 63
    references.update(frame, mask)
    assert np.all(references.squares[63] == 200)
    assert np.all(references.squares[:63] == 0)


def test_invalid_reference_update_preserves_last_position():
    references = References(all_squares(board(30)))
    frame = all_squares(board(80))
    for which in ([0, -1], [2, 64], [1.5], [True, False]):
        with pytest.raises(ValueError):
            references.update(frame, which)
    with pytest.raises(ValueError):
        references.update(frame[:-1])
    with pytest.raises(ValueError):
        references.update(None)
    with pytest.raises(ValueError):
        references.update(frame.astype(np.float32), [0])
    assert np.all(references.squares == 30)


@pytest.fixture
def squares():
    crops = all_squares(board())
    light = np.indices((8, 8)).sum(axis=0).ravel() % 2 == 1
    crops[light] = [120, 140, 160]
    crops[~light] = [40, 60, 80]
    return crops


def test_lighting_recovers_synthetic_exposure(squares):
    now = np.rint(1.3 * squares + 10).astype(np.uint8)
    a, b, error = fit_lighting(squares, now, range(16, 48))
    np.testing.assert_allclose(a, [1.3] * 3)
    np.testing.assert_allclose(b, [10] * 3)
    assert error < 1e-6
    corrected = correct_lighting(now, a, b)
    np.testing.assert_allclose(corrected, squares, atol=2e-5)
    assert not np.shares_memory(now, corrected)


def test_lighting_uses_empty_centres_and_independent_bgr_channels(squares):
    empty = np.zeros(64, dtype=bool)
    empty[16:48] = True
    now = squares * [0.5, 1.25, 1.0] + [15, -5, 8]
    now[~empty] = 255
    now[:, :20] = 0
    now[:, 80:] = 0
    now[:, :, :20] = 0
    now[:, :, 80:] = 0
    now[:, 40:60, 40:60] = 0  # A minority of each centre is obscured.
    a, b, error = fit_lighting(squares, now, empty)
    np.testing.assert_allclose(a, [0.5, 1.25, 1.0])
    np.testing.assert_allclose(b, [15, -5, 8])
    assert error < 1e-6
    corrected = correct_lighting(now, a, b)
    assert corrected[16, 0, 0, 0] == -30
    np.testing.assert_allclose(corrected[empty, 30, 30], squares[empty, 30, 30])


def test_unidentifiable_lighting_cannot_explain_a_frame(squares):
    flat_channel = squares.copy()
    flat_channel[..., 0] = 90
    squares[9] += 1  # Variation within a single board colour cannot supply both anchors.
    for ref, now, empty in [
        (squares, squares, []),
        (squares, squares, [0, 2, 9]),
        (flat_channel, squares, range(64)),
        (squares, flat_channel, range(64)),
        (squares, 255 - squares, range(64)),
    ]:
        a, b, error = fit_lighting(ref, now, empty)
        assert np.isinf(error)
        assert not lighting_ok(error, np.zeros(64), empty)
        np.testing.assert_array_equal(correct_lighting(now, a, b), now)
    with pytest.raises(ValueError):
        correct_lighting(squares, [1, 0, 1], [0, 0, 0])


@pytest.mark.parametrize("region", ["whole", "centre", "base"])
def test_only_a_new_piece_is_flagged_after_lighting_correction(squares, region):
    references = References(squares)
    empty = range(16, 48)
    now = np.rint(1.3 * squares + 10).astype(np.uint8)
    destination = square_index("e4")
    cv2.circle(now[destination], (50, 50), 15, (20, 20, 20), -1)

    a, b, error = fit_lighting(references.squares, now, empty)
    corrected = correct_lighting(now, a, b)
    scores = change_scores(references.squares, corrected, region)
    assert scores.shape == (64,)
    assert lighting_ok(error, scores, empty)
    assert changed_squares(scores, empty, k=4) == [destination]
    np.testing.assert_array_equal(references.squares, squares)
    references.update(now)
    assert changed_squares(change_scores(references.squares, now, region), empty) == []


def test_regions_and_unsigned_subtraction(squares):
    now = squares.copy()
    # Remove one red pixel at the corner, inside the centre, and on the base.
    now[0, 0, 0, 2] = 0
    now[1, 20, 20, 2] = 0
    now[2, 50, 50, 2] = 0
    whole = change_scores(squares, now, "whole")
    centre = change_scores(squares, now, "centre")
    base = change_scores(squares, now, "base")
    np.testing.assert_allclose(whole[:3], np.array([80, 160, 80]) / (100 * 100 * 3))
    np.testing.assert_allclose(centre[:3], np.array([0, 160, 80]) / (60 * 60 * 3))
    assert np.flatnonzero(base).tolist() == [2]
    assert base[2] > centre[2]
    np.testing.assert_array_equal(change_scores(now, squares, "whole"), whole)
    with pytest.raises(ValueError, match="region"):
        change_scores(squares, now, "unknown")


def test_zero_noise_ignores_fit_roundoff_but_preserves_one_pixel(squares):
    light = squares[:, 0, 0, 0] == 120
    squares[light] = 180
    squares[~light] = 40
    squares[0] = [0, 30, 90]
    now = squares * 1.3 + 10
    empty = range(16, 48)
    a, b, _ = fit_lighting(squares, now, empty)
    corrected = correct_lighting(now, a, b)
    scores = change_scores(squares, corrected, "whole")
    assert changed_squares(scores, empty) == []
    corrected[1, 0, 0, 0] += 1
    scores = change_scores(squares, corrected, "whole")
    assert scores[1] == pytest.approx(1 / 30000)
    assert changed_squares(scores, empty) == [1]


def test_threshold_uses_only_empty_scores_and_flags_both_kinds_of_square():
    scores = np.full(64, 5.96)
    empty = np.arange(64) < 7
    scores[empty] = [1, 2, 2, 3, 3, 4, 10]  # Median 3, MAD 1.
    scores[63] = 5.97
    assert changed_squares(scores, empty, k=2) == [6, 63]
    assert lighting_ok(0, scores, empty, k=2)
    assert not lighting_ok(0, scores, empty, k=0)
    scores.fill(3)
    assert changed_squares(scores, empty, k=4) == []


def test_lighting_rejects_large_residual_even_if_nothing_is_flagged(squares):
    now = squares.copy()
    now[:32] += 8
    now[32:] -= 8
    empty = range(64)
    a, b, error = fit_lighting(squares, now, empty)
    assert error == pytest.approx(8)
    scores = change_scores(squares, correct_lighting(now, a, b), "centre")
    assert changed_squares(scores, empty) == []
    assert not lighting_ok(error, scores, empty)
    assert lighting_ok(error, scores, empty, max_fit_error=9)


def test_lighting_rejects_many_changed_empty_squares_but_allows_occupied_changes():
    scores = np.zeros(64)
    scores[:32] = 30
    assert lighting_ok(0, scores, range(32, 64))
    scores[32:40] = 30
    assert not lighting_ok(0, scores, range(32, 64))
    assert lighting_ok(0, scores, range(32, 64), max_changed_fraction=0.25)


def test_invalid_scores_and_missing_controls_cannot_silently_pass():
    scores = np.zeros(64)
    assert not lighting_ok(np.inf, scores, range(64))
    assert not lighting_ok(0, scores, [])
    with pytest.raises(ValueError):
        changed_squares(scores, [])
    with pytest.raises(ValueError):
        changed_squares(scores, range(64), k=-1)
    for invalid in (np.nan, np.inf, -1):
        scores[0] = invalid
        assert not lighting_ok(0, scores, range(16, 48))
        with pytest.raises(ValueError):
            changed_squares(scores, range(16, 48))
