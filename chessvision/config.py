import numpy as np


# Final straightened image. Its scale is SQUARE_PX / SQUARE_MM.
SQUARE_PX = 100  # Side of each square in the warped image.
BORDER_PX = 50  # Margin on each side of the playing area.
WARP_SIZE = 900  # 8 * SQUARE_PX + 2 * BORDER_PX

# Step 5.13 comparison settings. Neither visibility check authorizes a move.
MOTION_THRESHOLD = 3.0
STILL_DURATION_S = 0.5
EDGE_THRESHOLD = 8.0
EDGE_QUIET_THRESHOLD = 3.0
EDGE_UPDATE_S = 3.0
CHANGE_K = 4.0
CHANGE_REGION = "whole"
MAX_FIT_ERROR = 5.0
MAX_CHANGED_FRACTION = 0.20

# Physical measurements in millimetres. Geometry uses the eight-square grid.
BOARD_TOTAL_MM = None  # Outer dimensions of this board have yet to be measured.
SQUARE_MM = 35
BOARD_MM = 8 * SQUARE_MM  # 280 mm playing span
MARKER_MM = 30
MARKER_GAP_MM = 4
KING_HEIGHT_MM = 65
MARKER_LAYOUT = {0: "a8", 1: "h8", 2: "h1", 3: "a1"}


CLASSES = ["empty", "P", "N", "B", "R", "Q", "K", "p", "n", "b", "r", "q", "k"]


def marker_corners_mm(*, square_mm=SQUARE_MM, marker_mm=MARKER_MM,
                      gap_mm=MARKER_GAP_MM) -> dict[int, np.ndarray]:
    """Return each upright marker's corners in board millimetres, in OpenCV order."""
    corners = {}
    for marker_id, position in MARKER_LAYOUT.items():
        file, rank = position
        # The bottom-left corner of a1 is the origin. Board y increases upwards.
        x0 = -gap_mm - marker_mm if file == "a" else 8 * square_mm + gap_mm
        y0 = -gap_mm - marker_mm if rank == "1" else 8 * square_mm + gap_mm
        x1 = x0 + marker_mm
        y1 = y0 + marker_mm

        corners[marker_id] = np.array(
            [
                (x0, y1),  # Top-left
                (x1, y1),  # Top-right
                (x1, y0),  # Bottom-right
                (x0, y0),  # Bottom-left
            ],
            dtype=np.float32,
        )
    return corners


MARKER_CORNERS_MM = marker_corners_mm()


def square_name(index: int) -> str:
    """Return the algebraic name for a square index, from a1 (0) to h8 (63)."""
    if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < 64:
        raise ValueError("Square index must be an integer from 0 to 63")

    file = chr(ord("a") + index % 8)
    rank = index // 8 + 1
    return f"{file}{rank}"


def square_index(name: str) -> int:
    """Return the square index for an algebraic square name such as ``a1``."""
    if not isinstance(name, str) or len(name) != 2:
        raise ValueError("Square name must be a file and rank, such as 'a1'")

    file, rank = name
    if file not in "abcdefgh" or rank not in "12345678":
        raise ValueError("Square name must be from a1 to h8")

    return (ord(rank) - ord("1")) * 8 + (ord(file) - ord("a"))


def square_box_px(index: int) -> tuple[int, int, int, int]:
    """Return exclusive pixel bounds ``(x0, y0, x1, y1)`` in the warped image."""
    square_name(index)  # Validate the index and retain one source of truth.

    file = index % 8
    rank = index // 8
    x0 = BORDER_PX + file * SQUARE_PX
    y0 = BORDER_PX + (7 - rank) * SQUARE_PX
    return (x0, y0, x0 + SQUARE_PX, y0 + SQUARE_PX)
