# Step 6.4 · Guided recorder and workspace checks

**The recorder passed a simulated game.** A person still needs to play and
check [train_01](../../games/train_01.pgn) in daylight. Keep that first session
on the Pi for the Step 6.5 sync check before collecting the other five games.

## What was tested

| Check | Evidence |
|---|---|
| Pilot instructions | Replayed all 349 plies in the [six PGNs](../../games/pilot.csv). Checked FEN after every move, both rook squares, en passant removals and the promoted piece. |
| Browser session | On a synthetic marker board, recorded setup and all 50 plies of train_01 through the browser. The 51 active CSV rows matched the expected frame index, ply, UCI move and FEN. |
| Review | Reloaded an unaccepted photo, retook it, accepted moves, skipped a ply, undid the skip, changed sections, paused and resumed. The next prompt was still Black's knight from g8 to f6. Checked previous and next photo navigation. |
| Terminal | On M1 a test workspace recorded the starting position, e4 and e5 with two photos each. Six files mapped to plies 0, 0, 1, 1, 2, 2. Within-pair intervals were 1.022, 1.206 and 1.012 seconds. |
| Storage | The final 1024 × 800 test session contained 51 JPEGs and six metadata files, 3,627,546 bytes in total. The directory occupied 3.6 MiB on the test Mac. |
| Publication | The isolated workspace on the Pi sent the 57 files to a separate M1 DVC store. A fresh cache restored and verified them. The browser opened the M1 entry, removed the verified test copy on the Pi and retained the receipt. |
| Navigation | Checked all 11 sections at widths of 320, 390, 1024, 1120 and 1440 pixels. Checked the recorder at 1280 × 800 and the setup layout at 1487 × 1058. |
| Regression tests | 153 passed on the Pi and 153 on M1. All 20 recorder tests passed on the M4. Its full suite also had one existing Linux-only report staging failure (`/dev/shm`) and one optional plotting skip. |

The simulated camera used the same empty synthetic board throughout. These
checks exercise the controls, frame indexing, file integrity and recovery.
They cannot establish that the pieces in a real photo match its label.
Production images use the Pi's calibrated resolution. Measure the physical
session separately before estimating the storage needed for more games.

## Capture contract

The browser and [terminal](../../tools/record_game.py) share the Pi's single
camera loop. Photos are encoded at JPEG quality 95 and stay in memory until
confirmed. A burst is one decision. A stale confirmation cannot accept a new
candidate. Manual capture can bypass a motion warning. Missing markers,
unreliable alignment, a displaced board and a changed resolution prevent a
new photo. A same-colour comparison of square centres on ranks 3–6 only asks
the operator to inspect outliers. Its thresholds are provisional.

Read active samples from `frames.csv` and preserve the PGN, geometry,
calibration and `session.json` alongside them. Record skipped plies explicitly.
Withdrawn photos are kept out of the active CSV. Retakes and resumed segments
retain the same game ID and assigned split. Publishing archives the original
recording. Dataset release requires separate checks.

## Reproduce

From a project environment with chess, NumPy, OpenCV and pytest, run

```sh
python -m pytest -q tests/test_record_game.py tests/test_pick_games.py tests/test_labels.py
python -m pytest -q tests
```

The [recorder tests](../../tests/test_record_game.py) use temporary files and
a synthetic camera. They exercise the same-origin API, label mapping, capture,
review, interruption and storage safeguards. The separate two-host check used
disposable Pi and M1 workspaces. Follow the [operator guide](../../preview/README.md#record-a-guided-game)
for physical capture. Check the actual directory size on the Pi with
`du -sh data/sessions/<id>`.
