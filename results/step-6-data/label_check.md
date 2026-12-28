# Step 6.2 · Labels from a known chess position

On 28 December 2026 the [M1 replay check](check_labels.py) matched the expected
changed squares on all 50 moves in the [Step 5.9 guide](../../storage/catalog/data/experiments/moves-35mm-20261224-163633.json).
The starting frame and 50 active captures yielded **3,264 square labels**,
including 1,887 empty squares and 1,377 pieces. Four withdrawn retakes were excluded.

| Squares changed | Moves | Example |
|---:|---:|---|
| 2 | 47 | A capture changes the destination's identity even when it stays occupied. |
| 3 | 1 | On move 15, a5 and b5 became empty and b6 gained a white pawn. |
| 4 | 2 | Castling moves both king and rook. |

The check replayed the active moves from the starting position, compared both
FENs and the saved change list for each move, and verified every frame against
the M1 inventory. It checked each label against the replayed position and each
crop against that square's pixel bounds on the aligned board.

This verifies indexing and agreement with the guide. It cannot tell if a
person placed the correct piece or if the camera could see it. Move 15 spans
the [physical rebuild](../step-5-change-detection/change_moves.md). Keep these
previously inspected frames for development only.

## Using the targets

For a frame with `n` pieces, `labels_for_fen(fen)` and `occupancy(labels)`
both return 64 integers, ordered from a1 through h8. Use
`crops[np.flatnonzero(labels)]` with `colour(labels)` and `piece_type(labels)`.
Each has exactly `n` entries in the same order. Retain the full FEN separately
for game history. A placement string alone is sufficient for image labels.

## Reproduce

From the repository root with the project environment active, run the unit
tests anywhere and the second command on M1 with access to the DVC archive.

```sh
python -m pytest -q tests/test_labels.py
PYTHONPATH=. python results/step-6-data/check_labels.py
```

The unit tests also cover promotion and capture with underpromotion, neither
of which occurs in the guide. The replay used chess 1.11.2 and NumPy 2.5.5.
