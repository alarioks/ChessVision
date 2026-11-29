def square_bounds(row: int, col: int, square_size: int) -> tuple[int, int, int, int]:
    """Return pixel bounds for board square (row, col), with exclusive end bounds.""" 
    if row < 0 or col < 0 or row >= 8 or col >= 8:
        raise ValueError("Invalid row or column index")

    if square_size <= 0:
        raise ValueError("Square size must be positive")

    return (row * square_size, (row + 1) * square_size, col * square_size, (col + 1) * square_size)

def board_bounds(square_size: int) -> list[tuple[int, int, int, int]]:
    """Return bounds for all 64 squares, ordered row by row."""
    return [square_bounds(row, col, square_size) for row in range(8) for col in range(8)]


if __name__ == "__main__":
    print("Test cases")
    #Test cases
    assert square_bounds(0, 0, 50) == (0, 50, 0, 50)
    assert square_bounds(1, 2, 50) == (50, 100, 100, 150)
    assert square_bounds(7, 7, 50) == (350, 400, 350, 400)
    print("All test cases passed")

    edge_cases = [(-1, 2, 50), (8, 2, 50), (1, 8, 50), (1, 2, 0)]

    for row, col, square in edge_cases:
        try:
            square_bounds(row, col, square)
            print(f"Square ({row}, {col}) bounds: ({square_bounds(row, col, square)})")
        except ValueError:
            print(f"ValueError: Invalid row or column index for square ({row}, {col})")
        else:
            raise AssertionError("Expected ValueError for a negative row")

    print("Board bounds test cases")
    bounds = board_bounds(50)

    assert len(bounds) == 64
    assert bounds[0] == (0, 50, 0, 50)
    assert bounds[1] == (0, 50, 50, 100)
    assert bounds[-1] == (350, 400, 350, 400)
    print("All board bounds test cases passed")
