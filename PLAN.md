# ChessVision — Project Plan and Checklist

A research-driven project: analyse existing chess-vision work, then design, build and
measure our own system that records a physical chess game as a PGN, running entirely on a
Raspberry Pi 5 (8 GB).

Check items off (`- [x]`) as they are completed. Record evidence (images, measurements,
run IDs) next to completion checks.

## How we work

- **Research → decide → build → measure.** Each design decision is made after comparing
  approaches from the literature, and is confirmed or revised with our own measurements.
- **Read just in time.** Read before decisions that are expensive to undo (rig, data
  recording); for cheap, reversible steps, build first and read when a problem appears.
- **Label the work:**
  - **[N] New:** our own design or improvement.
  - **[R] Reference:** follows the Wallbridge report / Mulac code, kept as a comparison baseline.
  - **[B] Baseline:** a deliberately simple method to learn from and compare against.
  - **[P] Pi:** deployment measurement and optimisation on the target device.
- **No claims without measurement.** Accuracy and Pi performance are only reported after
  measuring on an appropriate held-out set or on the actual Pi.

## References

| Short name | Work |
|---|---|
| Wallbridge 2022 | *Chessboard State Prediction with Multitask Learning* (local PDF); code: https://github.com/Mulac/chess-vision |
| Bakken & Bæck 2019 | *Convert a physical chessboard into a digital one*: https://bakkenbaeck.com/tech/chessvision |
| Full reading list | See [Reading list](#reading-list) at the end |

## System overview

```text
overhead camera (locked exposure / white balance / focus)
  → undistort (if needed)
  → locked homography from ArUco markers → top-down board
  → 64 crops (grid + outward margin), crop index ↔ chess square via marker IDs
  → motion gate: wait for a stable board
  → per-square change detection vs. last accepted position
       (empty-square lighting correction, adaptive threshold)
  → models on changed squares only: occupancy, piece type/colour
  → candidate legal moves scored against predictions
       → accept (two-frame confirmation, provisional until next move)
       → or wait
  → periodic full 64-square occupancy check against the trusted board
       → mismatch: depth 2–3 legal search (incl. takebacks)
       → unresolved: player restores the shown board; restored pieces verified
  → PGN, with comments on inferred moves
```

## Design decisions so far

| Area | Decision | Type | Reason |
|---|---|---|---|
| Board localisation | ArUco markers with roles (IDs → board corners), fixed corner index per marker | R | Fast, precise, gives orientation |
| Homography | Fit to all 16 marker corners, median over ~30 startup frames, then **locked** | N | Identical crops for an unmoved board; tolerates one hidden marker |
| Drift | Re-detect markers on stable frames; >~1 px movement → re-lock, full check, new references | N | Mulac never detects a bumped camera/board |
| Camera | Overhead, centred, mounted as high as practical; standard lens or calibrated + undistorted | R | Minimal occlusion; best for segmentation and change detection |
| Camera settings | Exposure, white balance, focus locked (Picamera2) | N | Auto settings make every square look changed |
| Crops | Grid plus outward margin increasing towards the edges | N | Overhead lean points outward from the centre |
| Change detection | Per-square difference vs. last accepted position; low threshold | N | Missed changes are expensive; false changes are filtered by models |
| Lighting | Empty squares (known from trusted board) fit per-channel gain/offset; adaptive threshold; health signal; optional input normalisation | N | Robust to lighting; threshold follows real noise |
| Recognition | Models only on changed squares; full check at startup, periodically and on failure | N | Less Pi compute; redundant evidence against rules |
| Colour | Learned head on shared backbone; Bakken & Bæck-style thresholding as baseline | R + B | Labels free from PGN; baseline tests whether learning is needed |
| Square colour | From position: (file + rank) % 2 | N | Orientation already known |
| Move acceptance | Candidate scoring with margin, two-frame confirmation, provisional moves | N | Mulac requires an exact match and stalls on noise |
| Desync detection | Full occupancy check vs. trusted board | N | Every move empties its source square |
| Recovery | Depth 2–3 legal search incl. takebacks, then "restore the board" + piece verification | N | Simple; no input device needed |
| Piece model role | Mostly verification of expected pieces + promotion | N | Tolerates similar top-down pieces |
| PGN | Comments mark inferred / corrected moves | N | Uncertainty visible in the output |

---

## Phase 0 — Foundations (done)

- [x] Evaluation lesson: square accuracy vs. balanced accuracy vs. exact-board accuracy (`01_evaluation.py`)
- [x] Square bounds and cropping (`01_square_bounds.py`, `02_crop_pixels.py`)
- [x] Real image loading (`03_load_image.py`)
- [x] Manual perspective warp (`04_manual_warp.py`)
- [x] ArUco detection and warp (`05_aruco_warp.py`)
- [x] 64 square crops from a warped board (`06_crop_warped_board.py`)
- [x] Conceptual comparison: Mulac/Wallbridge vs. Bakken & Bæck (localisation, models, colour, data, tracking)
- [x] Design discussion: change detection, lighting reference, camera angle, desync, recovery
- [x] Project plan (this file)

### Housekeeping

- [ ] Remove stale unpadded crop files (`crop_0.png` … ) or write crops to a fresh folder per run
- [ ] Add a `.gitignore` for images, crops, datasets, checkpoints and run outputs
- [ ] Update storage figures in `AGENTS.md` (M1 Asahi now has ~137 GB free)
- [ ] Create `literature/` with one note per paper and a comparison matrix file

---

## R0 — Literature skim (before building further)

Pass 1 only (~10 min each): title, abstract, intro, headings, figures, conclusion.
Fill one row of the comparison matrix per paper; note anything that contradicts our plan.

- [ ] Wallbridge 2022 (pass 1 refresh)
- [ ] Bakken & Bæck 2019 (pass 1 refresh)
- [ ] Wölflein & Arandjelović 2021, *Determining Chess Game State from an Image*
- [ ] Czyzewski 2017, *An Extremely Efficient Chess-board Detection for Non-trivial Photos*
- [ ] Mallasén Quintana et al. 2020, *LiveChess2FEN*
- [ ] Masouris & van Gemert 2023, *End-to-End Chess Recognition*
- [ ] Comparison matrix filled for all six
- [ ] Contradictions with our plan listed and discussed

**Done when:** the matrix is complete and every contradiction is either resolved or added
to [Open questions](#open-questions).

---

## M0 — Pi feasibility benchmark [P]

Speed does not depend on trained weights, so this can run before any training.

**Read first**
- [ ] LiveChess2FEN — pass 2: which backbones, how they measured, what hardware

**Build**
- [ ] Pi 5 set up with an isolated Python environment (record OS, Python, PyTorch versions)
- [ ] Benchmark script: untrained ConvNeXt-Tiny, ResNet-18, a MobileNet (V3) at 96×96
- [ ] Batch sizes 1, 4 and 64; warm-up runs excluded
- [ ] Record median and p95 latency, peak memory, model size
- [ ] Repeat for sustained runs (check for thermal throttling)

**Done when**
- [ ] Results table committed (environment + numbers)
- [ ] Decision recorded: can a full 64-square check fit the budget? Which backbones are deployment candidates?

---

## M1 — Camera rig and board geometry [R/N]

**Read if needed**
- [ ] Garrido-Jurado et al. 2014 (ArUco) — if marker detection is unreliable
- [ ] Zhang 2000 (camera calibration) — if lens distortion is visible

**Physical setup**
- [ ] Overhead camera mount, centred above the board
- [ ] Lens chosen (standard field of view, or wide + calibration)
- [ ] Markers with roles fixed to the board (IDs → corners), mounted so a fixed corner index is the board corner
- [ ] Frame offset measured (marker corner → playing-area corner)

**Software**
- [ ] Camera settings locked (exposure, white balance, focus)
- [ ] Undistortion (only if needed): intrinsic calibration, ideally with a ChArUco board
- [ ] Marker detection with sub-pixel corner refinement
- [ ] Homography from all 16 marker corners (`findHomography`)
- [ ] Median corners over ~30 startup frames, then lock
- [ ] Crop index ↔ chess square mapping (a1–h8) from marker IDs
- [ ] Outward crop margins (larger towards edges)
- [ ] Drift check: re-detect on stable frames, compare with locked corners

**Experiments**
- [ ] Camera height comparison (e.g. ~60 cm vs. ~90 cm): starting position + crowded middlegame
- [ ] Measure lean at edge/corner squares; confirm no piece covers another square's base

**Done when**
- [ ] Grid overlay images show lines on square edges across the whole board
- [ ] Squares labelled a1–h8 correctly in an overlay image
- [ ] A deliberate bump is detected by the drift check
- [ ] Camera height and margin size decided and recorded

---

## M2 — Change detection [N]

**Build**
- [ ] Motion gate (frame-level stillness; stable duration as a parameter)
- [ ] Reference crops stored at the last accepted position
- [ ] Per-square difference, vectorised (no Python loop over squares)
- [ ] Empty-square lighting fit: per-channel gain `a` and offset `b` from light and dark empty squares (centre patches, medians)
- [ ] Correction applied before differencing
- [ ] Adaptive threshold from empty-square residual noise (`median + k · spread`)
- [ ] Health signal: residual high in a region / everywhere → wait / full check

**Experiments**
- [ ] Static board, several hundred frames: per-square noise distribution
- [ ] Static board under lighting changes (lamp, curtain, shadow): with vs. without correction
- [ ] Small real moves: pawn next to king, dark piece on dark square, white piece on light square
- [ ] Choose `k` and stable duration from data

**Read during/after**
- [ ] Koray & Sümer 2016 — passes 1–2
- [ ] Piškorec et al. 2011 — passes 1–2
- [ ] Hack & Ramakrishnan 2014 (CVChess) — passes 1–2
- [ ] Piccardi 2004 (background subtraction review) — if needed
- [ ] Literature paragraph: change/move detection approaches + our decision

**Done when**
- [ ] With correction, the largest unmoved-square difference is clearly below the smallest real change
- [ ] Zero missed changes on the recorded test moves
- [ ] Global vs. spatial lighting correction decided

---

## M3 — Recording and automatic labelling [R/N]

**Read first (data decisions are expensive to redo)**
- [ ] Wölflein & Arandjelović 2021 — pass 2 (possibly 3): synthetic data, adapting to a new set, labelling
- [ ] Decide whether anything changes in how we record

**Build**
- [ ] Recorder: one stable frame per half-move, alongside a known PGN (PGN Mentor or own games)
- [ ] Storage layout: raw frames stored once, crops generated on demand
- [ ] PGN replay with python-chess → per-square labels
- [ ] Labellers: occupied, colour, type, piece (12 classes), all (13 classes)
- [ ] Automatic sync check: changed squares between frames must equal the move's source/destination
- [ ] Dataset manifest (sessions, games, frames, label scheme, code revision)
- [ ] Train / validation / test split **by recording session**, fixed before any training

**Experiments**
- [ ] Labelling scheme: Mulac's (start + destination) vs. all occupied squares per frame (decided later by training comparison)

**Done when**
- [ ] Manual audit of a sample (incl. captures, castling, en passant, promotion) has no label errors
- [ ] Splits fixed and recorded; test set untouched
- [ ] Data budget checked against free storage

---

## M4 — Teaching baselines [B] (optional)

- [ ] Threshold-based piece colour (Bakken & Bæck style)
- [ ] Simple occupancy method (e.g. difference from empty-square reference)
- [ ] Optional: small MLP / CNN to practise training (overfit a tiny subset first)
- [ ] Results on the fixed validation split: per-class recall, hard cases (white on light, black on dark)

**Done when**
- [ ] Baseline numbers recorded as the bar learned models must beat

---

## M5 — Reference models [R], then improvements [N]

**Read first**
- [ ] Wallbridge 2022 — pass 3 (methods and evaluation)
- [ ] Liu et al. 2022 (ConvNeXt), He et al. 2016 (ResNet) — pass 2
- [ ] Ruder 2017 (multitask overview), Kendall et al. 2018 (loss weighting) — pass 2
- [ ] Yosinski et al. 2014 (transfer learning) — pass 1–2

**Reference (comparison baseline)**
- [ ] Resolve: upstream revision, head wiring (code at HEAD uses ResNet-18 for the two-head model), input size, margins, normalisation, optimiser/schedule
- [ ] Occupancy model (ConvNeXt-Tiny)
- [ ] Type/colour model with two heads
- [ ] Report-style metrics on held-out sessions; deviations documented

**Our improvements (one change at a time, same split)**
- [ ] Lighting-normalised inputs vs. raw crops
- [ ] Outward-margin crops vs. plain grid
- [ ] Labelling scheme comparison (from M3)
- [ ] Smaller backbone candidates from M0
- [ ] Verification metrics: flag rate on correct boards, detection rate on swapped pieces, promotion accuracy

**Read during**
- [ ] Literature paragraph: recognition approaches + our decision

**Done when**
- [ ] Reference results and each improvement measured on the same held-out sessions, with run records

---

## M6 — Game tracking and PGN [N]

**Read first**
- [ ] Guo et al. 2017 (calibration) — pass 2, for verification thresholds
- [ ] Matuszek et al. 2011 (Gambit) — pass 1–2

**Build**
- [ ] Trusted board (python-chess `Board`) + vision observations
- [ ] Candidate scoring on changed squares with best-vs-second margin
- [ ] Two-frame confirmation
- [ ] Provisional moves (revisable until the next move fits)
- [ ] Full 64-square occupancy check (after each move or every N seconds — from M0 numbers)
- [ ] Desync search: depth 2–3 from the trusted position and 1–2 moves back (takebacks)
- [ ] Restore-the-board flow: show trusted board, highlight differing squares
- [ ] Piece verification after restore (flag squares where the expected piece is very unlikely)
- [ ] Promotion handled by piece model on the destination square
- [ ] PGN export with `{ inferred }` / `{ user-restored }` comments
- [ ] Minimal feedback: accepted / waiting / lost (LED, sound or screen)

**Fault-injection tests**
- [ ] Square covered while a move is made
- [ ] Two quick moves between stable frames
- [ ] Piece put down, then moved elsewhere (takeback)
- [ ] King-first castling
- [ ] Capture done by removing the captured piece first
- [ ] Promotion (incl. upside-down rook)
- [ ] Two pieces swapped after a restore
- [ ] Piece adjusted within its square

**Read during**
- [ ] Literature paragraph: game tracking and error recovery + our decision

**Done when**
- [ ] Zero silent errors across fault-injection tests
- [ ] Move accuracy, time to detect desync and recovery rate measured on full games

---

## M7 — Pi deployment and optimisation [P]

**Read if needed**
- [ ] Howard et al. 2019 (MobileNetV3), Jacob et al. 2018 (quantisation) — pass 2

**Build**
- [ ] Full pipeline on the Pi with Picamera2
- [ ] Per-stage timing (warp, lighting fit, diff, models, move check)
- [ ] End-to-end latency: motion stops → move accepted (provisional target ≤ 2 s, to validate)
- [ ] If needed: smaller backbone and/or quantisation, compared on the same validation data
- [ ] Reference models kept as the comparison point

**Done when**
- [ ] Full games recorded on the Pi with measured move accuracy, silent errors, latency (median, p95), memory and model size

---

## Write-up (continuous)

- [ ] Literature: board localisation (after R0)
- [ ] Literature: change / move detection (M2)
- [ ] Literature: recognition models (M5)
- [ ] Literature: game tracking and recovery (M6)
- [ ] Literature: embedded deployment (M0 / M7)
- [ ] Methods: our system design and the reasoning behind each decision
- [ ] Results: reference vs. our improvements, with measured evidence
- [ ] Limitations: one board/piece set, one camera setup, lighting covered

---

## Metrics

| Area | Metrics |
|---|---|
| Change detection | Missed changes (target 0), false-change rate, noise vs. smallest-change gap |
| Occupancy / pieces | Per-class recall, balanced accuracy, square accuracy, confusion matrix |
| Verification | Flag rate on correctly restored boards, detection rate on swapped pieces, promotion accuracy |
| Game recording | Move accuracy vs. true PGN, silent errors (target 0), time to detect desync, recovery rate |
| Pi | Per-stage and end-to-end latency (median, p95), peak memory, model size |

Every run records: hypothesis, code revision, data manifest and split, seed, configuration,
environment, metrics, checkpoint location and conclusion.

## Open questions

Decided by experiment, not assumption:

- [ ] Marker placement relative to the playing area; frame-offset calibration
- [ ] Camera height and lens; whether undistortion is needed
- [ ] Outward crop margin size
- [ ] Change threshold multiplier `k`; stable duration
- [ ] Global vs. spatial (gain map) lighting correction
- [ ] Labelling: Mulac's scheme vs. all occupied squares per frame
- [ ] Deployment backbone and quantisation
- [ ] Fallback: slight tilt or second angled camera — only if piece verification is too weak

---

## Reading list

**Reading method:** three passes (Keshav, *How to Read a Paper*). Pass 1 (5–10 min):
title, abstract, intro, headings, figures, conclusion. Pass 2 (~1 h): methods and results,
fill the one-page note. Pass 3: full reconstruction, only for papers we build on or compare against in depth.
Read with our pipeline questions in mind; check metric, split, data and what is not reported.

**Note template** (`literature/<name>.md`):

```markdown
# <Short name, year>
**Citation / link:**
**Problem and setup:** (camera, board, single photo vs. game)
**Pipeline:** localisation → segmentation → recognition → tracking
**Evidence:** dataset, split, metrics, key numbers, hardware
**Not reported / weaknesses:**
**For our design:** adopt / reject / test — and why
**Questions:**
```

### Tier 1 — complete systems

| Paper | Link |
|---|---|
| Wallbridge 2022, *Chessboard State Prediction with Multitask Learning* | local PDF; https://github.com/Mulac/chess-vision |
| Saurabh B / Bakken & Bæck 2019, *Convert a physical chessboard into a digital one* | https://bakkenbaeck.com/tech/chessvision |
| Wölflein & Arandjelović 2021, *Determining Chess Game State from an Image* | https://arxiv.org/abs/2104.14963 |
| Czyzewski 2017, *An Extremely Efficient Chess-board Detection for Non-trivial Photos* | https://arxiv.org/abs/1708.03898 |
| Mallasén Quintana et al. 2020, *LiveChess2FEN* | https://arxiv.org/abs/2012.06858 |
| Masouris & van Gemert 2023, *End-to-End Chess Recognition* | https://arxiv.org/abs/2310.04086 |

### Tier 2 — game tracking

| Paper | Link |
|---|---|
| Koray & Sümer 2016, *A Computer Vision System for Chess Game Tracking* | http://vision.fe.uni-lj.si/cvww2016/proceedings/papers/21.pdf |
| Piškorec et al. 2011, *Computer vision system for the chess game reconstruction* | https://matijapiskorec.github.io/static/pdf/Computer%20vision%20system%20for%20the%20chess%20game%20reconstruction.pdf |
| Hack & Ramakrishnan 2014, *CVChess* | https://cvgl.stanford.edu/teaching/cs231a_winter1415/prev/projects/chess.pdf |
| Chua, Le & Wong 2007, *Real-time tracking of board configuration and chess moves* | https://www.comp.nus.edu.sg/~cs4243/showcase/chess_vision/ |
| Matuszek et al. 2011, *Gambit* (ICRA) | https://rse-lab.cs.washington.edu/postscripts/chess-icra-11.pdf |
| Bowers 2014, *Robot Arm, Chess Computer Vision* | http://danielbowers.com/robot-chess-computer-vision/ |
| Optional classical background: Danner & Kafafy 2015; Ding 2016; Larregay et al. 2018; Orémuš (thesis) | via Mulac's `report/refs.bib` |

### Tier 3 — methods behind our decisions

| Topic | Paper |
|---|---|
| ArUco | Garrido-Jurado et al. 2014, *Automatic generation and detection of highly reliable fiducial markers under occlusion* |
| Calibration | Zhang 2000, *A flexible new technique for camera calibration* |
| Change detection | Piccardi 2004, *Background subtraction techniques: a review* |
| Multitask | Ruder 2017 (https://arxiv.org/abs/1706.05098); Kendall et al. 2018 (https://arxiv.org/abs/1705.07115) |
| Probability calibration | Guo et al. 2017 (https://arxiv.org/abs/1706.04599) |
| Transfer learning | Yosinski et al. 2014 (https://arxiv.org/abs/1411.1792) |
| Backbones | He et al. 2016 (ResNet); Liu et al. 2022 (ConvNeXt, https://arxiv.org/abs/2201.03545) |
| Embedded | Howard et al. 2019 (MobileNetV3, https://arxiv.org/abs/1905.02244); Jacob et al. 2018 (quantisation, https://arxiv.org/abs/1712.05877) |
