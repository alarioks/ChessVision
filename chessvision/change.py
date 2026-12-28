"""Motion and square changes between observations of an aligned chessboard."""

from __future__ import annotations

import math
from typing import NamedTuple

import cv2
import numpy as np

from chessvision import config
from chessvision.config import BORDER_PX, SQUARE_PX, WARP_SIZE


class MotionSample(NamedTuple):
    motion: float | None
    still: bool


class StillnessDetector:
    """Measure motion, not hand presence or changes to the accepted position."""

    def __init__(self, threshold=config.MOTION_THRESHOLD,
                 duration_s=config.STILL_DURATION_S, max_gap_s=0.5):
        if not 0 < threshold <= 255:
            raise ValueError("Motion threshold must be in (0, 255]")
        if not math.isfinite(duration_s) or duration_s <= 0:
            raise ValueError("Still duration must be positive and finite")
        if not math.isfinite(max_gap_s) or max_gap_s <= 0:
            raise ValueError("Maximum frame gap must be positive and finite")
        self.threshold = threshold
        self.duration_s = duration_s
        self.max_gap_s = max_gap_s
        self.reset()

    def reset(self):
        """Start a new session or discard the old view after a geometry change."""
        self._previous = None
        self._last_time = None
        self._quiet_since = None

    def update(self, warped: np.ndarray | None, timestamp_s: float) -> MotionSample:
        """Pass a BGR board warp or None for an unusable observation.

        The first valid frame seeds the comparison. The first low score starts
        the timer. Missing data is not a measurement of zero motion.
        """
        if not math.isfinite(timestamp_s) or timestamp_s < 0:
            raise ValueError("Timestamp must be finite and nonnegative")
        if self._last_time is not None and timestamp_s <= self._last_time:
            raise ValueError("Timestamps must be strictly increasing")
        if warped is None:
            self.reset()
            self._last_time = timestamp_s
            return MotionSample(None, False)
        if warped.shape != (WARP_SIZE, WARP_SIZE, 3) or warped.dtype != np.uint8:
            raise ValueError(f"Expected a {WARP_SIZE} x {WARP_SIZE} uint8 BGR warp")

        end = BORDER_PX + 8 * SQUARE_PX
        board = warped[BORDER_PX:end, BORDER_PX:end]
        gray = cv2.cvtColor(board, cv2.COLOR_BGR2GRAY)
        current = cv2.resize(gray, (112, 112), interpolation=cv2.INTER_AREA)

        previous, last_time = self._previous, self._last_time
        self._previous, self._last_time = current, timestamp_s
        if previous is None or timestamp_s > last_time + self.max_gap_s:
            self._quiet_since = None
            return MotionSample(None, False)

        motion = float(cv2.absdiff(current, previous).mean())
        if motion >= self.threshold:
            self._quiet_since = None
        elif self._quiet_since is None:
            self._quiet_since = timestamp_s
        still = self._quiet_since is not None and timestamp_s >= self._quiet_since + self.duration_s
        return MotionSample(motion, still)


class EdgeSample(NamedTuple):
    score: float
    arm_present: bool
    clear: bool


class EdgeBand:
    """Initialize once with a known-clear BGR frame and its camera-to-warp H."""

    size = (320, 180)

    def __init__(self, H, clear_frame, *, threshold=config.EDGE_THRESHOLD,
                 quiet_threshold=config.EDGE_QUIET_THRESHOLD,
                 duration_s=config.EDGE_UPDATE_S, max_gap_s=0.5):
        for value in (threshold, quiet_threshold, duration_s, max_gap_s):
            if not math.isfinite(value) or value <= 0:
                raise ValueError("Edge-band settings must be finite and positive")
        self.threshold = threshold
        self.quiet_threshold = quiet_threshold
        self.duration_s = duration_s
        self.max_gap_s = max_gap_s
        self.shape = clear_frame.shape
        height, width = self.shape[:2]
        inverse = np.linalg.inv(np.asarray(H, dtype=float))
        mask = np.zeros(self.size[::-1], dtype=np.uint8)
        span = 8 * SQUARE_PX
        for margin, color in ((0.05 * span, 1), (0, 0)):
            lo, hi = BORDER_PX - margin, BORDER_PX + span + margin
            corners = np.float32([[(lo, lo), (hi, lo), (hi, hi), (lo, hi)]])
            points = cv2.perspectiveTransform(corners, inverse)[0]
            points *= (self.size[0] / width, self.size[1] / height)
            cv2.fillConvexPoly(mask, np.rint(points).astype(np.int32), color)
        self.mask = mask.astype(bool)
        if not self.mask.any():
            raise ValueError("No edge band visible in the camera frame")
        self.reference = self._pixels(clear_frame)
        self.previous = self.reference
        self.last_time = None
        self.quiet_since = None

    def _pixels(self, frame):
        if frame.shape != self.shape or frame.ndim != 3 or frame.shape[2] != 3 or frame.dtype != np.uint8:
            raise ValueError("Expected a uint8 BGR frame at the session resolution")
        small = cv2.resize(frame, self.size, interpolation=cv2.INTER_LINEAR)
        return cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)[self.mask].astype(np.float32)

    def update(self, frame, timestamp_s, *, still, square_changed):
        """Pass square_changed=False only after checking the squares.

        None denotes unknown square status and prevents reference learning.
        """
        if not math.isfinite(timestamp_s) or timestamp_s < 0 or (
            self.last_time is not None and timestamp_s <= self.last_time
        ):
            raise ValueError("Expected increasing finite nonnegative timestamps")
        pixels = self._pixels(frame)
        median = float(np.median(pixels))
        reference_median = float(np.median(self.reference))
        # With a black median the illumination ratio is undefined.
        corrected = pixels * (reference_median / median) if min(median, reference_median) > 0 else pixels
        score = float(np.abs(corrected - self.reference).mean())
        arm = score > self.threshold
        quiet = float(np.abs(pixels - self.previous).mean()) < self.quiet_threshold
        continuous = self.last_time is not None and timestamp_s <= self.last_time + self.max_gap_s
        if arm and square_changed is not None and not square_changed and quiet and continuous:
            if self.quiet_since is None:
                self.quiet_since = timestamp_s
            if timestamp_s >= self.quiet_since + self.duration_s:
                self.reference = pixels
                self.quiet_since = None
                arm = False
                score = 0.0
        else:
            self.quiet_since = None
        self.previous = pixels
        self.last_time = timestamp_s
        return EdgeSample(score, arm, bool(still and not arm))


def _check_squares(squares: np.ndarray) -> None:
    shape = (64, SQUARE_PX, SQUARE_PX, 3)
    if not isinstance(squares, np.ndarray) or squares.shape != shape or squares.dtype.kind not in "uif":
        raise ValueError(f"Expected numeric BGR square crops with shape {shape}")
    if squares.dtype.kind == "f" and not np.isfinite(squares).all():
        raise ValueError("Square pixels must be finite")


def _square_indices(selection) -> np.ndarray:
    """Accept chess indices or a 64-element boolean mask, counting each square once."""
    indices = np.asarray(selection)
    if indices.dtype == bool and indices.shape == (64,):
        return np.flatnonzero(indices)
    if indices.ndim != 1 or (indices.size and indices.dtype.kind not in "ui"):
        raise ValueError("Expected a list of square indices or a 64-element boolean mask")
    if np.any(indices < 0) or np.any(indices >= 64):
        raise ValueError("Square indices must be from 0 to 63")
    return np.unique(indices.astype(np.intp, copy=False))


class References:
    """Snapshot of the last accepted clear position in a1–h8 order."""

    def __init__(self, squares: np.ndarray):
        self.update(squares)

    def update(self, squares: np.ndarray, which=None) -> None:
        """Take a full set of crops and refresh all or just the selected squares."""
        _check_squares(squares)
        if which is None:
            updated = squares.copy()
        else:
            indices = _square_indices(which)
            if not indices.size:
                return
            if squares.dtype != self.squares.dtype:
                raise ValueError("Partial updates must use the reference pixel type")
            updated = self.squares.copy()
            updated[indices] = squares[indices]
        updated.flags.writeable = False
        self.squares = updated


_CENTRE = slice(SQUARE_PX // 5, 4 * SQUARE_PX // 5)
_PIXEL_EPSILON = np.spacing(np.float32(255))


def fit_lighting(ref: np.ndarray, now: np.ndarray, empty) -> tuple[np.ndarray, np.ndarray, float]:
    """Fit now ≈ a * ref + b per BGR channel on previously empty squares.

    Use the median across squares of the mean absolute channel residual in
    reference units. An unidentifiable fit returns identity and infinite
    error so lighting_ok rejects the observation.
    """
    _check_squares(ref)
    _check_squares(now)
    indices = _square_indices(empty)
    colours = (indices // 8 + indices % 8) % 2
    if np.unique(colours).size < 2:
        return np.ones(3), np.zeros(3), math.inf

    before = np.median(ref[indices, _CENTRE, _CENTRE], axis=(1, 2))
    after = np.median(now[indices, _CENTRE, _CENTRE], axis=(1, 2))
    if np.any(np.ptp(before, axis=0) <= _PIXEL_EPSILON):
        return np.ones(3), np.zeros(3), math.inf

    a, b = np.array([np.polyfit(x, y, 1) for x, y in zip(before.T, after.T)]).T
    if np.any(a <= 1e-6) or not np.isfinite([a, b]).all():
        return np.ones(3), np.zeros(3), math.inf
    residuals = np.abs((after - b) / a - before)
    return a, b, float(np.median(residuals.mean(axis=1)))


def correct_lighting(now: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Invert the BGR fit, retaining fractional and out-of-range intensities."""
    _check_squares(now)
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    if a.shape != (3,) or b.shape != (3,) or not np.isfinite([a, b]).all() or np.any(a <= 0):
        raise ValueError("Expected three positive gains and three finite offsets")
    corrected = np.subtract(now, b, dtype=np.float32)
    corrected /= a
    return corrected


# In the board-plane warp a centred piece rests near the centre of its square,
# regardless of the direction in which its top projects.
_OFFSET = np.arange(SQUARE_PX) - (SQUARE_PX - 1) / 2
_BASE = _OFFSET[:, None] ** 2 + _OFFSET[None, :] ** 2 <= (SQUARE_PX / 4) ** 2
_REGIONS = {
    "whole": np.s_[:],
    "centre": np.s_[:, _CENTRE, _CENTRE],
    "base": np.s_[:, _BASE],
}


def change_scores(ref: np.ndarray, now_corrected: np.ndarray, region: str) -> np.ndarray:
    """Mean absolute BGR difference per square for whole, centre or base."""
    _check_squares(ref)
    _check_squares(now_corrected)
    if region not in _REGIONS:
        raise ValueError("Expected region 'whole', 'centre' or 'base'")
    area = _REGIONS[region]
    difference = np.subtract(now_corrected[area], ref[area], dtype=np.float32)
    np.abs(difference, out=difference)
    scores = difference.reshape(64, -1).mean(axis=1)
    # At zero MAD even float32 roundoff can flag an unchanged piece. One
    # intensity step in one channel of one pixel still scores 1/30000.
    scores[scores <= _PIXEL_EPSILON] = 0
    return scores


def _valid_scores(scores: np.ndarray) -> bool:
    return scores.shape == (64,) and bool(np.isfinite(scores).all() and np.all(scores >= 0))


def _threshold(empty_scores: np.ndarray, k: float) -> float:
    if not math.isfinite(k) or k < 0:
        raise ValueError("k must be finite and nonnegative")
    if not empty_scores.size:
        raise ValueError("Need empty squares to estimate the noise level")
    noise = np.median(empty_scores)
    spread = 1.4826 * np.median(np.abs(empty_scores - noise))
    return float(noise + k * spread)


def changed_squares(scores: np.ndarray, empty, k: float = config.CHANGE_K) -> list[int]:
    """Use the empty squares to set the threshold, then check all 64 squares."""
    scores = np.asarray(scores, dtype=float)
    if not _valid_scores(scores):
        raise ValueError("Expected 64 finite, nonnegative square scores")
    threshold = _threshold(scores[_square_indices(empty)], k)
    return np.flatnonzero(scores > threshold).tolist()


def lighting_ok(fit_error: float, scores: np.ndarray, empty, *, k: float = config.CHANGE_K,
                max_fit_error: float = config.MAX_FIT_ERROR,
                max_changed_fraction: float = config.MAX_CHANGED_FRACTION) -> bool:
    """Trust a fit only if its residual and fraction of flagged empties are small."""
    if not math.isfinite(max_fit_error) or max_fit_error < 0 or not 0 <= max_changed_fraction <= 1:
        raise ValueError("Expected a nonnegative error limit and a fraction between 0 and 1")
    if not 0 <= fit_error <= max_fit_error:
        return False
    scores = np.asarray(scores, dtype=float)
    if not _valid_scores(scores):
        return False
    controls = scores[_square_indices(empty)]
    if not controls.size:
        return False
    flagged = controls > _threshold(controls, k)
    return bool(flagged.mean() <= max_changed_fraction)


def compare_squares(reference, current, empty, region=config.CHANGE_REGION):
    """Return the same corrected measurements in live inspection and replay."""
    from chessvision.config import square_name

    a, b, error = fit_lighting(reference, current, empty)
    scores = change_scores(reference, correct_lighting(current, a, b), region)
    return {
        "fit_error": error if math.isfinite(error) else None,
        "lighting_ok": lighting_ok(error, scores, empty),
        "candidates": [square_name(i) for i in changed_squares(scores, empty)],
        "scores": scores.tolist(),
    }
