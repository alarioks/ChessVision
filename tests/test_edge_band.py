import cv2
import numpy as np
import pytest

from chessvision.change import EdgeBand


@pytest.fixture
def session():
    frame = np.full((180, 320, 3), 100, np.uint8)
    camera = np.float32([(85, 35), (235, 35), (270, 145), (50, 145)])
    board = np.float32([(50, 50), (850, 50), (850, 850), (50, 850)])
    band = EdgeBand(cv2.getPerspectiveTransform(camera, board), frame)
    return band, frame


def test_projected_band_and_clear_rule(session):
    band, frame = session
    assert band.mask[33, 160] and band.mask[148, 160]
    assert not band.mask[36, 160] and not band.mask[160, 160]
    frame[:30] = 0
    frame[65:100, 120:180] = 0
    frame[band.mask] = 150
    assert band.update(frame, 0, still=False, square_changed=None) == (0, False, False)
    assert band.update(frame, .1, still=True, square_changed=None).clear
    frame[band.mask & (np.indices(band.mask.shape)[1] < 140)] = 20
    score, arm, clear = band.update(frame, .2, still=True, square_changed=True)
    assert score > band.threshold and arm and not clear


@pytest.mark.parametrize("interruption", ["gap", "changed", "unknown", "motion"])
def test_reference_requires_consecutive_quiet_unchanged_observations(session, interruption):
    band, frame = session
    frame[band.mask & (np.indices(band.mask.shape)[1] < 140)] = 20

    def observe(t, changed=False):
        return band.update(frame, t, still=True, square_changed=changed)

    for t in np.arange(0, 3, .5):
        assert observe(t).arm_present
    if interruption == "motion":
        frame[frame == 20] = 55
    t = 3.5 if interruption == "gap" else 3
    assert observe(t, {"changed": True, "unknown": None}.get(interruption, False)).arm_present
    for offset in np.arange(.5, 3.5, .5):
        assert observe(t + offset).arm_present
    assert observe(t + 3.5).clear
    assert observe(t + 4).score == 0


def test_black_band_cannot_hide_local_change(session):
    band, frame = session
    dark = np.zeros_like(frame)
    band = EdgeBand(np.diag([5., 5., 1.]), dark)
    dark[band.mask & (np.indices(band.mask.shape)[0] < 50)] = 255
    assert band.update(dark, 0, still=True, square_changed=None).arm_present
