# Step 7 physical validation baselines

Release `physical-pilot-v1`; 106 validation frames and 6784 squares.
The occupancy threshold was chosen **on these same validation frames**. These are development scores, not held-out accuracy.

| Measure | Result |
| --- | ---: |
| Occupancy threshold | 24 mean BGR levels |
| Occupancy balanced accuracy | 0.996 |
| Colour balanced accuracy, true occupied squares only | 0.767 |
| Joint empty/white/black balanced accuracy | 0.842 |
| Exact three-class board accuracy | 0.000 |

Occupancy confusion (true rows, predicted columns): `[[4004, 34], [0, 2746]]`.
Conditional colour confusion: `[[736, 640], [0, 1370]]`.
Joint confusion: `[[4004, 0, 34], [0, 736, 640], [0, 0, 1370]]`.

| Hard case | Correct colour / true occupied | Correct joint class |
| --- | ---: | ---: |
| white on light | 30 / 590 | 30 / 590 |
| black on dark | 587 / 587 | 587 / 587 |

Nonfinite lighting fits: 0 frames.
The method uses the session's initial empty middle ranks and nearest same-colour square for occupied starting ranks. Lighting is fitted from board-corner pixels, without current-position labels. Colour uses a brightness mask closed morphologically against the known board shade.
It cannot distinguish piece types. Perspective, shadows and white pieces on light or black pieces on dark squares remain limitations.
The saved `scores.csv` contains per-square truth, score and colour prediction; `baselines.json` pins hashes, tuning candidates and confusion matrices.
