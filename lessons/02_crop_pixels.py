import importlib.util
from pathlib import Path

import numpy as np


# The numbered filename cannot be used in a normal import statement.
_bounds_path = Path(__file__).with_name("01_square_bounds.py")
_bounds_spec = importlib.util.spec_from_file_location("square_bounds", _bounds_path)
_square_bounds = importlib.util.module_from_spec(_bounds_spec)
_bounds_spec.loader.exec_module(_square_bounds)
board_bounds = _square_bounds.board_bounds


def crop_pixels(
    image: np.ndarray,
    bounds: tuple[int, int, int, int],
) -> np.ndarray:
    """Extract rows and columns within the supplied pixel bounds."""
    cropped_image = []
    row_pixels = []
    for row in range(bounds[0], bounds[1]):
        for col in range(bounds[2], bounds[3]):
            row_pixels.append(image[row][col])
        cropped_image.append(row_pixels)
        row_pixels = []
    return np.array(cropped_image)


def crop_pixels_sliced(
    image: np.ndarray,
    bounds: tuple[int, int, int, int],
) -> np.ndarray:
    """Extract rows and columns within the supplied pixel bounds."""
    return image[bounds[0]:bounds[1], bounds[2]:bounds[3]]


def crop_board(image: np.ndarray, square_size: int) -> list[np.ndarray]:
    """Return 64 square crops in row-by-row order."""
    expected_image_size = 8 * square_size
    if len(image) != expected_image_size:
        raise ValueError(f"Image must be {expected_image_size}x{expected_image_size}")

    for row in image:
        if len(row) != expected_image_size:
            raise ValueError(f"Image must be {expected_image_size}x{expected_image_size}")

    return [crop_pixels_sliced(image, bound) for bound in board_bounds(square_size)]
