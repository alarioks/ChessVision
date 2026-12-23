"""Measure local board motion against a textured patch fixed to the table."""

import cv2
import numpy as np

from chessvision.board import detect_markers


class TableBump:
    def __init__(self, frame, roi, threshold=1.0):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        x, y, w, h = roi
        radius = 16
        if (min(w, h) < 8 or x < radius or y < radius or
                x + w + radius > gray.shape[1] or y + h + radius > gray.shape[0]):
            raise ValueError("Tape patch needs at least 8x8 pixels and a 16-pixel search margin.")
        self.template = gray[y:y+h, x:x+w].copy()
        if self.template.std() < 8:
            raise ValueError("Choose a textured patch on the tape.")
        self.search = np.s_[y-radius:y+h+radius, x-radius:x+w+radius]
        self.radius = radius
        marker = detect_markers(frame).get(0)
        if marker is None:
            raise ValueError("Marker 0 must be visible to establish the reference.")
        self.origin = marker.mean(axis=0)
        self.threshold = threshold
        self.streak = 0
        self.triggered = False

    def update(self, frame):
        """Return (new alarm, relative shift in px); None means unobservable."""
        gray = cv2.cvtColor(frame[self.search], cv2.COLOR_BGR2GRAY)
        scores = cv2.matchTemplate(gray, self.template, cv2.TM_CCOEFF_NORMED)
        _, score, _, (x, y) = cv2.minMaxLoc(scores)
        marker = detect_markers(frame).get(0)
        if (marker is None or score < 0.9 or min(x, y) == 0 or
                x == scores.shape[1]-1 or y == scores.shape[0]-1):
            self.streak = 0
            return False, None

        # Interpolate the peak along each axis for subpixel displacement.
        def offset(left, right):
            curvature = left + right - 2 * score
            return (left - right) / (2 * curvature) if curvature < -1e-7 else 0.

        tape = np.array([x + offset(scores[y, x-1], scores[y, x+1]),
                         y + offset(scores[y-1, x], scores[y+1, x])]) - self.radius
        distance = float(np.linalg.norm(marker.mean(axis=0) - self.origin - tape))
        self.streak = self.streak + 1 if distance > self.threshold else 0
        alarm = self.streak >= 3 and not self.triggered
        self.triggered |= alarm
        return alarm, distance
