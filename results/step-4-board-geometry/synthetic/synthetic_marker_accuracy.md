# Step 4.5 — Synthetic marker accuracy

The [original view](synthetic_view_1x.png) missed the target on three corners.
The [4× view](synthetic_view.png) met both targets with the same detector.

| Samples per axis | Mean corner error (px) | Worst corner (px) | Corners ≥ 0.5 px | Mean reprojection error (warped px) |
|---:|---:|---:|---:|---:|
| 1 | 0.416 | 1.165 | 3/16 | 0.542 |
| 2 | 0.227 | 0.487 | 0/16 | 0.300 |
| 3 | 0.203 | 0.313 | 0/16 | 0.277 |
| 4 | 0.200 | 0.297 | 0/16 | 0.276 |

For each factor 1–4, call `make_synthetic_view(supersample=factor)` in
[the generator](../../tests/synthetic.py). OpenCV 5.1.0 projected the same flat board
at each scale. At 4× it rendered 4096 × 3200 and area-averaged each 4 × 4 block
to one pixel. All outputs share the same 1024 × 800 geometry and reference points.

We used ArUco subpixel refinement throughout. Corner error measures Euclidean
distance to the known projection in camera pixels. Reprojection error measures
the mean distance from the 16 detected corners transformed by the fitted
homography to their destinations in the 900 × 900 output.

Use 4× for the strict accuracy test. Retain 1× to check orientation under aliasing.
Both placed the outside corner of a1 within 0.5 warped pixels of (50, 850).
The original view still fails both marker accuracy targets. These measurements
cover one simulated perspective. Real camera accuracy needs the physical board
checks in Steps 4.7 and 4.10.

The measurements and PNGs above used `SQUARE_MM = 50` at commit `679a871`.
The current 55 mm setting changes the marker size relative to the playing area.
With the original measurements, run `python -m tests.synthetic` to recreate the two PNGs and
`python -m pytest tests/test_board.py -v` to check alignment and rotation.
