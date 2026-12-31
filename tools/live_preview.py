"""Pi-only live inspection and experiment workspace."""

import cv2
import numpy as np

from chessvision.board import compute_homography, detect_markers
from chessvision.camera import PiCamera
from chessvision.change import EdgeBand, References, StillnessDetector, compare_squares
from chessvision.config import square_box_px, square_name
from chessvision.squares import all_squares, warp
from tools.lab.protocols import empty_indices as empty_indices  # Existing live-preview API.
from tools.lab.studio import Studio
from tools.lab.web import serve


class Pipeline:
    def __init__(self):
        self.reset()

    def reset(self):
        self.motion = StillnessDetector(max_gap_s=2)
        self.reference = None
        self.edge = None
        self.corners = None
        self.empty = []

    def update(self, frame, stamp, controls=None):
        status = {'state': 'Waiting for four markers', 'reference': self.reference is not None}
        markers = detect_markers(frame)
        status['markers'] = sorted(markers)
        # Each marker has four (x, y) corners in camera-image pixels.
        status['marker_positions'] = {str(i): np.asarray(markers[i]).round(1).tolist()
                                      for i in sorted(markers)}
        if len(markers) != 4:
            self.motion.update(None, stamp)
            if controls is not None:
                status['error'] = 'Reference not set: all four markers must be visible.'
            return status, None
        try:
            H, error = compute_homography(markers)
        except ValueError:
            self.motion.update(None, stamp)
            status['state'] = 'Cannot align this frame. Check the markers.'
            if controls is not None:
                status['error'] = status['state']
            return status, None
        board = warp(frame, H)
        sample = self.motion.update(board, stamp)
        points = np.vstack([markers[i] for i in sorted(markers)])
        drift = 0.0 if self.corners is None else float(np.linalg.norm(points-self.corners, axis=1).mean())
        status.update(motion=sample.motion, still=sample.still, alignment_error=error, drift_px=drift)
        status['state'] = 'Still — visibility unverified' if sample.still else 'Moving / settling'
        if controls is not None:
            if not sample.still or error > 5:
                status['error'] = 'Reference not set: wait for stillness and alignment error below 5 warp pixels.'
            else:
                self.reference = References(all_squares(board))
                self.empty = controls
                self.corners = points.copy()
                self.edge = EdgeBand(H, frame, max_gap_s=2)
                status['reference'] = True
                drift = status['drift_px'] = 0.0
        if self.reference is None:
            status['state'] += ' — set a clear reference'
            return status, board
        if drift > 2.5 or error > 5:
            status['state'] = 'Geometry changed — check placement and set a new reference'
            return status, board
        now = all_squares(board)
        status.update(compare_squares(self.reference.squares, now, self.empty))
        edge = self.edge.update(frame, stamp, still=sample.still, square_changed=None)
        status.update(edge_score=edge.score, edge_warning=bool(edge.arm_present),
                      empty_controls=[square_name(i) for i in self.empty])
        if sample.still:
            status["state"] = ("Candidates ready for inspection" if status["lighting_ok"]
                               else "Lighting uncertain — inspect controls")
        for i in range(64):
            x, y, right, bottom = square_box_px(i)
            color = (0, 100, 255) if square_name(i) in status["candidates"] else (80, 150, 80)
            cv2.rectangle(board, (x, y), (right, bottom), color, 3)
            cv2.putText(board, square_name(i), (x+4, y+20), cv2.FONT_HERSHEY_SIMPLEX, .5,
                        (255, 255, 255), 1)
        return status, board


def main():
    cv2.setNumThreads(2)
    serve(Studio(Pipeline(), PiCamera))


if __name__ == "__main__":
    main()
