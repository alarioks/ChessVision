from chessvision.config import BOARD_MM, MARKER_CORNERS_MM, square_box_px, square_index, square_name


def test_markers_are_outside_playing_area():
    assert set(MARKER_CORNERS_MM) == {0, 1, 2, 3}
    for marker_id, corners in MARKER_CORNERS_MM.items():
        assert corners.shape == (4, 2)
        x, y = corners.T
        outside = x.max() < 0 or x.min() > BOARD_MM or y.max() < 0 or y.min() > BOARD_MM
        assert outside, f"Marker {marker_id} touches or overlaps the playing area"


def test_square_name_rejects_invalid_index():
    try:
        square_name(-1)
    except ValueError as e:
        assert str(e) == "Square index must be an integer from 0 to 63"
    else:
        raise AssertionError("Expected ValueError for an invalid square index")


def test_square_name_corners_and_file_end():
    assert square_name(0) == "a1"
    assert square_name(7) == "h1"
    assert square_name(63) == "h8"


def test_square_index_round_trip():
    for i in range(64):
        assert square_index(square_name(i)) == i


def test_square_box_corners():
    assert square_box_px(0) == (50, 750, 150, 850)
    assert square_box_px(63) == (750, 50, 850, 150)
