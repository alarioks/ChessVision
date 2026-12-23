"""Create a printable A4 page containing ArUco markers 0–3."""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image


PAGE_WIDTH_PX = 2480
PAGE_HEIGHT_PX = 3508
DPI = 300
MARKER_SIZE_MM = 30
MARKER_SIZE_PX = round(MARKER_SIZE_MM / 25.4 * DPI)  # 354 px
OUTPUT_PATH = Path("results/step-4-board-geometry/print-targets/markers_a4_300dpi.png")


def make_page() -> np.ndarray:
    """Return a white A4 page with markers 0–3 and their ID labels."""
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    page = np.full((PAGE_HEIGHT_PX, PAGE_WIDTH_PX), 255, dtype=np.uint8)

    # A 4×4 marker has a one-cell black border, so its printed grid is 6 cells wide.
    # Keep at least one cell of clear white paper around every marker.
    cell_px = MARKER_SIZE_PX / 6
    white_margin_px = int(np.ceil(cell_px))

    label_gap_px = white_margin_px
    label_width_px = 180
    block_width_px = MARKER_SIZE_PX + label_gap_px + label_width_px
    block_height_px = MARKER_SIZE_PX + 2 * white_margin_px
    column_gap_px = 220
    row_gap_px = 260

    grid_width_px = 2 * block_width_px + column_gap_px
    grid_height_px = 2 * block_height_px + row_gap_px
    left_px = (PAGE_WIDTH_PX - grid_width_px) // 2
    top_px = (PAGE_HEIGHT_PX - grid_height_px) // 2

    for marker_id in range(4):
        row, column = divmod(marker_id, 2)
        block_x = left_px + column * (block_width_px + column_gap_px)
        block_y = top_px + row * (block_height_px + row_gap_px)
        marker_x = block_x
        marker_y = block_y + white_margin_px

        marker = cv2.aruco.generateImageMarker(
            dictionary, marker_id, MARKER_SIZE_PX
        )
        page[
            marker_y : marker_y + MARKER_SIZE_PX,
            marker_x : marker_x + MARKER_SIZE_PX,
        ] = marker

        label_origin = (
            marker_x + MARKER_SIZE_PX + label_gap_px,
            marker_y + MARKER_SIZE_PX // 2 + 24,
        )
        cv2.putText(
            page,
            f"ID {marker_id}",
            label_origin,
            cv2.FONT_HERSHEY_SIMPLEX,
            2.0,
            0,
            5,
            cv2.LINE_AA,
        )

    return page


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    page = make_page()
    Image.fromarray(page).save(OUTPUT_PATH, dpi=(DPI, DPI))
    print(f"Saved {OUTPUT_PATH} ({PAGE_WIDTH_PX}×{PAGE_HEIGHT_PX} px at {DPI} DPI)")


if __name__ == "__main__":
    main()
