import importlib.util
from pathlib import Path

# "01_square_bounds" cannot appear in an import: the leading 01 is a numeric literal.
# Loading defines square_bounds and board_bounds. Lesson 01's tests stay under __main__.
_bounds_path = Path(__file__).with_name("01_square_bounds.py")
_bounds_spec = importlib.util.spec_from_file_location("square_bounds", _bounds_path)
_square_bounds = importlib.util.module_from_spec(_bounds_spec)
_bounds_spec.loader.exec_module(_square_bounds)
board_bounds = _square_bounds.board_bounds

image = [
    [10, 11, 12, 13],
    [20, 21, 22, 23],
    [30, 31, 32, 33],
    [40, 41, 42, 43],
]

def crop_pixels(image: list[list[int]],
                bounds: tuple[int, int, int, int]) -> list[list[int]]:
    """Extract rows and columns within the supplied pixel bounds."""
    cropped_image = []
    row_pixels = []
    for row in range(bounds[0], bounds[1]):
        for col in range(bounds[2], bounds[3]):
            row_pixels.append(image[row][col])
        cropped_image.append(row_pixels)
        row_pixels = []
    return cropped_image

def crop_pixels_sliced(image: list[list[int]],
                bounds: tuple[int, int, int, int]) -> list[list[int]]:
    """Extract rows and columns within the supplied pixel bounds."""
    return [row[bounds[2]:bounds[3]] for row in image[bounds[0]:bounds[1]]]

assert crop_pixels(image, (0, 2, 2, 4)) == [
    [12, 13],
    [22, 23],
]

def crop_board(image: list[list[int]], square_size: int) -> list[list[list[int]]]:
    """Return 64 square crops in row-by-row order."""
    expected_image_size = 8 * square_size
    if len(image) != expected_image_size:
        raise ValueError(f"Image must be {expected_image_size}x{expected_image_size}")
    
    for row in image:
        if len(row) != expected_image_size:
            raise ValueError(f"Image must be {expected_image_size}x{expected_image_size}")

    return [crop_pixels_sliced(image, bound) for bound in board_bounds(square_size)]


bounds = (1, 3, 0, 2)

assert crop_pixels_sliced(image, bounds) == crop_pixels(image, bounds)
assert crop_pixels_sliced(image, bounds) == [[20, 21], [30, 31]]

board_image = [
    [ 0,  1,  2,  3,  4,  5,  6, 7],
    [ 8,  9, 10, 11, 12, 13, 14, 15],
    [16, 17, 18, 19, 20, 21, 22, 23],
    [24, 25, 26, 27, 28, 29, 30, 31],
    [32, 33, 34, 35, 36, 37, 38, 39],
    [40, 41, 42, 43, 44, 45, 46, 47],
    [48, 49, 50, 51, 52, 53, 54, 55],
    [56, 57, 58, 59, 60, 61, 62, 63],
]
crops = crop_board(board_image, 1)

assert len(crops) == 64
assert crops[0] == [[0]]
assert crops[8] == [[8]]
assert crops[-1] == [[63]]