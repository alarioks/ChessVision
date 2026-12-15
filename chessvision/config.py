SQUARE_PX = 100
BORDER_PX = 50
WARP_SIZE = 900

CLASSES = ["empty", "P", "N", "B", "R", "Q", "K", "p", "n", "b", "r", "q", "k"]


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
