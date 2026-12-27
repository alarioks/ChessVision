# Step 5.9 · 50 guided moves

24 December 2026 · Pi 5 capture · M1 replay · 35 mm board

**Whole-square scores ranked all changed squares ahead of all untouched
squares in each of 49 comparisons without a board rebuild.** The existing
lighting check still rejected eight of those comparisons. A separate offline
fit using both positions accepted all 49, but only five produced exactly
the expected set of squares. Keep the distinction between ranking, flagging
and accepting a move when choosing settings.

![Weakest true and strongest untouched scores per move](change_moves.png)

## Capture audit

The [recording](../../storage/catalog/data/experiments/moves-35mm-20261224-163633.json)
contains 62 files verified on transfer to the M1 and stored in DVC.
Use 002.png as the initial position and the 50 distinct active records in
guided.json. Four withdrawn retakes were excluded. All labels matched the
legal sequence replayed with python-chess. I inspected the [before and after
crops](change_moves_audit.png) of the labelled changes, the rebuilt position
and final board. Each row shows pairs of crops in ascending square index.
Both castles changed four squares. Move 15 cleared a5 and b5 and put the
white pawn on b6. Black recaptured on b6 on move 16.

**Move 15 spans a rebuild.** Its preceding image is 26 minutes older, with
different lighting and piece placements. No fresh pre-move reference was
recorded. Keep this comparison in the plot and CSVs, separate from the
49 ordinary comparisons. Whole-square scoring ranked untouched b2 above
changed b6 under both fits. The before fit rejected the frame, with 14
extra flags before rejection. The stable fit accepted it with 10 extra
flags. A continuous en passant recording is still needed to assess that move.

## Results for the 49 comparisons without a rebuild

There were 102 changed squares. All 102 exceeded the adaptive threshold
before rejection in each configuration. A rejection skips the entire frame.
The last two columns count only accepted frames. Exact means no extra or
missing flags. A flag is a candidate for inspection, not a recorded move.

| Lighting fit | Region | Correctly ranked frames | Rejected | Extra flags before gate | Extra flags after gate | Exact accepted frames |
|---|---|---:|---:|---:|---:|---:|
| Before | Whole | 49 | 8 | 244 | 123 | 10 |
| Before | Centre | 48 | 10 | 358 | 171 | 10 |
| Before | Base | 47 | 10 | 413 | 212 | 8 |
| Stable | Whole | 49 | 0 | 150 | 150 | 5 |
| Stable | Centre | 48 | 0 | 169 | 169 | 7 |
| Stable | Base | 47 | 0 | 268 | 268 | 2 |

- The before fit rejected Black's castling and moves 14 and 18 for residuals
  above 5. Moves 34, 36, 38, 42 and 44 exceeded the 20% empty-square flag
  limit. All eight were Black moves. Only 84 of 102 expected squares made
  it through the whole-square gate.
- Both whole-square fits had their smallest margin on move 49, b5 to c7.
  With the stable fit, b5 scored 19.61 and the untouched bishop on d6
  scored 16.29. Centre and base both misranked move 5, where the f2 pawn
  moved within its square. Base also misranked move 49.
- A single fixed threshold cannot separate all 49 comparisons. With the
  stable fit, the lowest true whole-square score was 9.89 across the run,
  below the largest untouched score of 16.29 on another move.
- Among accepted whole-square frames, the median, 95th percentile and
  maximum candidate counts were 5, 10 and 15 for before, and 5, 9.6 and
  13 for stable. Different acceptance counts matter when comparing totals.

## Lighting comparison

Use per-frame four-marker alignment on all 51 images. Homography fit errors
ranged from 1.51 to 1.63 warped pixels. For each consecutive pair, fit
per-channel gains and offsets using either all previously empty squares
or their intersection with squares still empty afterward. The second fit
uses the known move and serves as an offline benchmark. Both fits used
the same previously empty squares for threshold estimation at k = 4.
All 100 fits had both square colours and finite errors.

On 1,771 stable empty square observations, the pooled mean absolute error
of corrected centre medians across BGR fell from 1.606 to 0.582 levels,
and the median fell from 0.891 to 0.428. These are in-sample residuals.
For the stable fit, median whole-square scores were 1.57 on 525 empty
controls beside a king or queen in either position, 1.57 on the other
1,246 empty controls and 1.79 on 1,263 unchanged occupied squares.

Keep whole squares as the leading candidate. Test a way to exclude newly
occupied squares without knowing the move, then validate on separate
recordings before changing defaults. This was one guided sequence.

[Per-move decisions](change_moves.csv) · [All 19,200 scores](change_moves_scores.csv) · [Paired lighting residuals](change_moves_residuals.csv)
