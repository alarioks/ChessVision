from chessvision.config import square_box_px, square_index, square_name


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
