import unittest
from unittest.mock import patch
import numpy as np
from tools.live_preview import Pipeline, empty_indices


class LiveTest(unittest.TestCase):
    def test_controls_require_valid_names_and_both_colours(self):
        self.assertEqual(empty_indices('a3 b3 a3'), [16, 17])
        for text in ('', 'a3', 'a9 b3', 'a3 bad'):
            with self.assertRaises(ValueError):
                empty_indices(text)

    @patch('tools.live_preview.detect_markers', return_value={})
    def test_missing_markers_cannot_accept_reference(self, detect):
        pipeline = Pipeline()
        status, board = pipeline.update(np.zeros((100, 100, 3), np.uint8), 1, [16,17])
        self.assertIsNone(board)
        self.assertIsNone(pipeline.reference)
        self.assertIn('error', status)

    def test_manual_reference_and_missing_frame_reset(self):
        board = np.zeros((900,900,3), np.uint8)
        for rank in range(8):
            for file in range(8):
                board[50+rank*100:150+rank*100,50+file*100:150+file*100] = 50+100*((rank+file)%2)
        markers = {i: np.zeros((4,2), np.float32) for i in range(4)}
        pipeline = Pipeline()
        with patch('tools.live_preview.detect_markers', return_value=markers), patch('tools.live_preview.compute_homography', return_value=(np.eye(3), 0)), patch('tools.live_preview.warp', side_effect=lambda *args: board.copy()):
            for stamp in (1,1.2,1.4,1.8):
                status, _ = pipeline.update(board, stamp)
            self.assertTrue(status['still'])
            self.assertIsNone(pipeline.reference)
            status, _ = pipeline.update(board, 2, [16,17])
            self.assertTrue(status['reference'])
            reference = pipeline.reference.squares.copy()
            board[50:150,50:150] = 230
            pipeline.update(board, 2.2)
            np.testing.assert_array_equal(reference, pipeline.reference.squares)
        with patch('tools.live_preview.detect_markers', return_value={}):
            pipeline.update(board, 2.4)
        self.assertIsNone(pipeline.motion._previous)


if __name__ == '__main__':
    unittest.main()
