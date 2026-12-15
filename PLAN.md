# ChessVision — Project Plan

## Goal

Build a system that watches a real chess game through a camera and writes down the moves
as a PGN file. Everything runs on a Raspberry Pi 5 (8 GB): camera, recognition, move
tracking and PGN export. No laptop or cloud is needed while a game is being recorded.

We get there by studying how others solved this problem, comparing their approaches,
designing our own, and measuring every result ourselves.

## How to use this file

- Work through the steps **in order**. Each step has the same four parts:
  - **Purpose** — what the step is for and why it comes at this point.
  - **Read** — the papers needed for this step, with how deeply to read them.
  - **Do** — the tasks.
  - **Finished when** — the evidence that shows the step is done.
- Tick a box by changing `- [ ]` to `- [x]`.
- Next to each "Finished when" item, write the evidence: an image file, a number, or a
  file name.
- Never write down an accuracy or speed claim without having measured it.
- Tasks are numbered by step (4.6 = Step 4, task 6). Coding tasks list the file to create,
  what it does, its input and output, how it works, and how to check it. The "how" is the
  method, not finished code: you write the code, and ask about anything you don't
  understand.

Reading depths used below:

| Depth | Time | What you read |
|---|---|---|
| **Skim** | ~10 min | Title, abstract, introduction, headings, figures and tables, conclusion |
| **Read properly** | ~1 hour | The method and results; fill in a note from `literature/_template.md` |
| **Study in full** | Several hours | Every detail, plus the code if available |

More on reading at the end of this file: [How to read a paper](#how-to-read-a-paper).

---

## What we are building

What happens during a game:

1. **Camera:** a camera looks down at the board, either straight overhead or from the side
   at an angle. Its exposure, colour balance and focus are fixed, so the image only changes
   when something on the board changes.
2. **Find the board:** four ArUco markers (printed square codes) sit at the board's corners.
   At start-up they are detected and used to compute a *homography*: the transform that turns
   the camera image into a flat, top-down view of the board. This transform is then kept
   fixed for the whole game, so the same square is always cut out at exactly the same place.
3. **Cut out 64 squares:** the top-down board is split into 64 square images, used to
   detect change. For recognising pieces, a second kind of crop is used: the system knows
   where the camera is relative to the board, so it can calculate where a piece standing on
   each square appears in the image and cut out a crop containing the whole piece. The
   marker IDs tell us which corner is a1, so every image is named correctly (a1 … h8).
4. **Wait until the board is clear and still:** nothing is analysed while anything moves, or
   while an arm is reaching in. An arm can't reach a square without crossing the board's
   edge in the image, so a narrow band just outside the playing area is watched as well.
5. **Find which squares changed:** each square is compared with how it looked after the last
   accepted move. Empty squares (we know which ones are empty from the game so far) are used
   to measure and cancel out lighting changes.
6. **Check the changed squares:** only those few squares go through the neural networks
   (is the square occupied, and by which piece).
7. **Match a legal move:** the system finds the legal chess move that best explains the
   change and adds it to the game.
8. **Safety check:** every so often, all 64 squares are checked for occupancy against the
   game record. If they disagree, the system searches for missed moves. If it still can't
   explain the board, it asks the player to set the pieces back to the last known position
   (shown on a screen), checks that they did it correctly, and has them replay the missing
   moves one at a time. Moves are never guessed.
   Occupancy can't see two pieces swapped, so piece identities are also checked whenever
   the reference images are retaken without a tracked move: at start-up, after a promotion,
   after restoring the board and after re-locking.
9. **PGN:** the game is saved as PGN. Moves the system had to infer are marked with a comment.

## Decisions so far

| Topic | Decision | Why |
|---|---|---|
| Finding the board | ArUco markers, each marker ID assigned to a specific board corner (same idea as Mulac's project). Markers are stuck to the board, so the board can't slide relative to them | Fast and precise, and tells us which way round the board is. Accepted cost: the board must carry markers |
| Board finding without markers | Later extension (Step 11): rough grid with Wölflein's line method, refined to sub-pixel with `cornerSubPix`, orientation from the starting position, bump check by aligning the board's outer frame. Measured against the marker grid | Lets the system work on normal boards; published methods are only precise to ~1% of image width, so a refinement stage is needed |
| Keeping the board position stable | Compute the transform from all 16 marker corners, averaged over ~30 start-up frames, then keep it fixed | Unchanged squares then give identical images, which change detection depends on |
| Camera or board bumped | Re-check marker positions on still frames; if they moved by more than ~1 pixel, recompute and re-check the whole board | Mulac's project never notices this |
| Camera position | Any position where all four markers are readable: overhead or from the side at an angle | A camera straight above the board is hard to mount in practice; angled views also show piece shapes better (Masouris & van Gemert, Wölflein) |
| Camera position relative to the board | Calculated every session from the 16 marker corners (OpenCV `solvePnP`), using the camera's lens values: published specs first, a proper lens calibration only if crops come out wrong | Needed to know where a standing piece appears in the image; costs well under 1 ms per session |
| Camera settings | Exposure, colour balance and focus fixed | Automatic settings change the whole image and make every square look changed |
| Cutting squares for change detection | Plain grid on the flat top-down board, comparing each square's base area | The base is where a piece stands and is hidden least by other pieces |
| Cutting squares for the models | 3D box crop: an invisible box as wide as the square and as tall as the king (+10%) stands on each square; its 8 corners are projected into the camera image; a rectangle around them, lined up with the piece's upright direction, is warped from the original image to a fixed size (e.g. 96×128) | Contains the whole piece from any camera position; piece upright with its base at the bottom; same size everywhere on the board. The 64 warp matrices are computed once per session, so each crop costs a fraction of a millisecond. Wölflein's hand-tuned crop rule is the comparison in Step 8 |
| Detecting change | Compare each square with its image after the last accepted move; use a low threshold | Missing a change is costly; a false alarm is cheap because the models check it |
| Lighting (change detection) | Empty squares measure the current lighting; one correction for the whole board, and the threshold, come from them. If the "no move" candidate explains all changed squares (only the light changed), the references for those squares are retaken | Works when the room lighting changes; threshold follows the actual noise level; a lasting shadow stops causing checks after one look. Whether areas need their own correction is tested in Step 5 |
| Lighting (recognition) | Models made robust by training data: recordings under varied lighting (daylight, low side lamp, overhead light, dim) plus lighting augmentation; accuracy reported per lighting condition | Glare and shadows on raised pieces can't be measured from flat empty squares (Wallbridge's reflection errors); Wölflein gets robustness from varied lighting and colour augmentation |
| Which squares go through the models | Only the changed squares; all 64 at start-up, every so often, and after problems | Much less work for the Pi; the models' answer is checked against the chess rules |
| Inference engine | Measure both PyTorch and ONNX Runtime on the Pi (Step 3); use whichever is faster for the same outputs | The Pi 5 has no usable GPU, so LiveChess2FEN's GPU speed-ups don't carry over; ONNX Runtime is often faster on ARM CPUs |
| Time budget (target 2 s from hand leaving to move accepted) | Stillness wait ~0.5 s (waiting, not computing); warp + change detection < 50 ms; models on 2–4 changed squares < 300 ms; move matching < 50 ms; second-frame confirmation = time to the next still frame; full 64-square check runs in the background and is not counted. Judged on the slowest 5% of moves, not the median | Turns "fast enough" into numbers each stage can be measured against (Steps 3, 5, 10). To be revised after Step 3 |
| If the Pi CPU is too slow | First a smaller model, ONNX Runtime, quantisation; a Pi AI accelerator board (Hailo AI HAT+) only if all of those fail the budget | Keeps everything on the Pi without extra hardware unless measurements force it |
| Piece colour | Learned by the model, as Mulac does; a simple brightness method (like Bakken & Bæck) as comparison | Labels come for free from the PGN; the comparison shows whether learning is needed |
| Square colour | Worked out from the square's position | We already know where a1 is |
| Board clear before analysing | Board still for `T` seconds **and** no change in a narrow band just outside the playing area (the edge band). If the band changes but then stays still for ~3 s while no square changes (captured pieces put down, a clock moved, a shadow), it becomes the new band reference | A resting hand makes the board look still (Wallbridge lost a game by accepting a move too early); an arm always crosses the board's edge in the image. Costs ~1 ms per frame |
| Accepting a move | Score every legal move against the model's predictions; accept only a clear winner seen in two still frames; a move stays revisable until the next one, including when the same piece moves again before the opponent replies | Mulac only accepts an exact match and gets stuck on small errors |
| Noticing a wrong record | Full 64-square occupancy check against the game record, plus (1) every changed square that the chosen move doesn't explain must match the record's expected piece in the piece model, otherwise the move is not accepted; (2) identity checks with the piece model whenever reference images are retaken without a tracked move (start-up, promotion, after restoring, after re-locking) | Every move empties its starting square, so occupancy catches missed moves and almost every wrong move. It can't see swapped pieces or a misread promotion; during play change detection sees a swap and rule (1) catches it; at the four "chain-breaking" moments only an identity check can (Masouris notes trackers miss swaps; Piškorec missed one) |
| Promotion piece | Decided by the piece model, leaning towards a queen when unsure; an unsure promotion gets a `{ promotion piece uncertain }` comment | Underpromotions are rare (LiveChess2FEN assumes a queen); the comment keeps the uncertainty visible |
| Impossible piece counts | A check that claims an impossible piece set (e.g. a third white bishop with no promotion in the game, more than 8 pawns, two kings) is treated as a model error, not a real change | The game record says which pieces can exist (a light version of Czyzewski's plausibility filter, no chess engine needed) |
| Recovering | Fill in missed moves automatically only if the sequence is unique by a clear margin, every affected square matches the expected piece in the piece model, and it is at most 2 half-moves long (marked `{ inferred }`); also consider a taken-back move. Otherwise **replay mode**: the player sets up the last trusted position (checked piece by piece) and replays the missing moves one at a time | Never invents moves: everything longer or ambiguous is replayed and actually seen (LiveChess2FEN found rule-based corrections can make results worse). Needs no buttons or keyboard |
| Telling the player | If no move is decided within ~5 s of the board becoming clear, show "unsure: <squares>" instead of waiting silently | Wallbridge's worst move took 76 s with no feedback |
| Piece recognition's job | Mainly confirm the piece we expect is there, and recognise promotions | Pieces look similar from above; confirming is easier than guessing from scratch |
| PGN output | Comments such as `{ inferred }` on uncertain moves | The output shows where the system was unsure |
| Chess sets supported | Trained on our main set; a new set is handled by quick fine-tuning on photos of its starting position (labels are free because the starting position is known). Accuracy on other sets is only claimed if measured on a set kept completely out of training | Piece shapes differ between sets (Masouris & van Gemert's single-set limitation); Wölflein adapts to a new set with two starting-position photos |

## Done so far

- [x] Evaluation lesson: square accuracy vs. balanced accuracy vs. whole-board accuracy (`lessons/01_evaluation.py`)
- [x] Square boundaries and cropping (`lessons/01_square_bounds.py`, `lessons/02_crop_pixels.py`)
- [x] Load a real board photo (`lessons/03_load_image.py`)
- [x] Manual perspective warp (`lessons/04_manual_warp.py`)
- [x] ArUco detection and warp (`lessons/05_aruco_warp.py`)
- [x] 64 square crops from the warped board (`lessons/06_crop_warped_board.py`)
- [x] Compared Mulac's project with Bakken & Bæck (board finding, models, colour, data, tracking)
- [x] Agreed the system design above

---

## Project layout and conventions

From Step 3 on, real system code goes in a Python package, not in `lessons/`. Lessons
stay as they are: small learning exercises. If you want to try an idea first, do it in a
new lesson file, then move the finished function into the package.

```text
ChessVision/
├── chessvision/          the system itself (importable: `from chessvision import board`)
│   ├── config.py         constants: marker IDs and sizes, warp size, class list, paths
│   ├── camera.py         camera capture with fixed settings (Step 4)
│   ├── board.py          marker detection, homography, locking, bump check (Step 4)
│   ├── squares.py        cut the warped board into named square images (Step 4)
│   ├── change.py         stillness, references, lighting correction, change scores (Step 5)
│   ├── labels.py         PGN → label for every square in every frame (Step 6)
│   ├── baselines.py      simple non-neural methods (Step 7)
│   ├── dataset.py        PyTorch Dataset that serves square images + labels (Step 8)
│   ├── models.py         model builders (Step 8)
│   ├── metrics.py        recall per class, balanced accuracy, confusion table (Step 7)
│   ├── tracker.py        game state, move scoring, missed-move search, recovery (Step 9)
│   ├── pgn_export.py     write the PGN with comments (Step 9)
│   └── app.py            the live program that runs on the Pi (Step 10)
├── tools/                command-line scripts that use the package
├── tests/                pytest tests (`python -m pytest`)
├── results/              small result tables and plots, committed to Git
├── data/                 recordings and labels (ignored by Git)
├── runs/                 training runs: logs, metrics, model files (ignored by Git)
└── lessons/              learning exercises (01–06 done)
```

Conventions used everywhere:

- **Square numbering:** python-chess numbering, `a1 = 0, b1 = 1, … h1 = 7, a2 = 8, … h8 = 63`.
  So `file = index % 8`, `rank = index // 8`. (Lesson 06 numbered crops row by row from the
  top-left of the image; the package uses chess numbering instead.)
- **Square classes (13):** `0 = empty`, `1–6 = white pawn, knight, bishop, rook, queen, king`,
  `7–12 = the same for black`. Defined once in `config.py`.
- **Warped board image:** 100 pixels per square plus a 50-pixel border on every side
  (spare room), so 900 × 900 pixels. White at the bottom. Square with file `f` and rank `r`
  starts at `x = 50 + 100·f`, `y = 50 + 100·(7 − r)`.
- **Board coordinates in millimetres:** the physical board plane, origin at the a1 corner
  of the playing area, x towards h1, y towards a8. Marker corner positions are measured in
  these units.
- **Recording sessions:** one folder per session, `data/sessions/<YYYYMMDD-HHMM>/`. A session
  is one sitting with one camera position: it has its own `board.json` (locked transform).
- **Environments:** the M1 (Asahi) for development, recording analysis and training; the Pi
  for camera work and speed tests. Each has its own virtual environment (`.venv/`, ignored
  by Git). Write the package versions in `results/environment.md`.

---

## Step 1 — Tidy the repo and set up notes

**Purpose:** Keep images and data out of Git and set up a place for reading notes, so later
steps start clean.

**Read:** nothing.

**Do**
- [x] `.gitignore` covers images, crops, data, runs and checkpoints
- [x] Delete the old unpadded crop files in `lessons/crops/`
- [x] Update the storage figure in `AGENTS.md` (~137 GB free on the Asahi machine)
- [x] Create `literature/` with `_template.md` (note template) and `matrix.md` (comparison table)

**Finished when**
- [x] `git status` shows no image files
- [x] `lessons/crops/` holds exactly 64 crops with zero-padded names

---

## Step 2 — Skim the main papers

**Purpose:** Get the big picture of how others record chess games from images before
building more. The main question while reading: does anything here contradict our design?

**Read** (all **skim**):
- [x] Wölflein & Arandjelović 2021, *Determining Chess Game State from an Image* — https://arxiv.org/abs/2104.14963
- [x] Mallasén Quintana et al. 2020, *LiveChess2FEN* — https://arxiv.org/abs/2012.06858
- [x] Masouris & van Gemert 2023, *End-to-End Chess Recognition* — https://arxiv.org/abs/2310.04086
- [x] Czyzewski 2017, *An Extremely Efficient Chess-board Detection for Non-trivial Photos* — https://arxiv.org/abs/1708.03898
- [x] Wallbridge 2022, *Chessboard State Prediction with Multitask Learning* (Mulac's project) — local PDF; code at https://github.com/Mulac/chess-vision
- [x] Bakken & Bæck 2019, *Convert a physical chessboard into a digital one* — https://bakkenbaeck.com/tech/chessvision

**Do**
- [x] Fill one row per paper in `literature/matrix.md`
- [x] List anything that challenges our design at the bottom of the matrix
- [x] Discuss the contradictions one at a time. For each, write under it in the matrix
      either "→ resolved: what changed in PLAN.md" or "→ open question, answered in Step N"
- [x] Update the decisions table and the steps below to match

**Finished when**
- [x] All six rows are filled ("not stated" where a paper doesn't say)
- [x] Every contradiction is either resolved or added to [Questions still open](#questions-still-open) (all 9 resolved; see `literature/matrix.md`)

---

## Step 3 — Measure model speed on the Pi

**Purpose:** Find out early whether the Pi is fast enough for the neural networks we plan to
use. Speed does not depend on training, so untrained models give real timing numbers.
The result tells us which models are realistic and how often we can afford a full
64-square check.

**Read**
- [ ] LiveChess2FEN (from Step 2) — **read properly**: which models they ran on a small
      board computer, how they measured speed, and what they did to make it faster

**Do**

- [ ] **3.1 Pi environment**
  - Install Raspberry Pi OS (64-bit). Create `.venv` with `python3 -m venv --system-site-packages .venv`
    (the system packages give you Picamera2, which is installed with `apt`, not `pip`).
  - Install `torch`, `torchvision` (CPU builds), `onnx`, `onnxruntime`, `numpy`,
    `opencv-python`, `python-chess`, `pytest`.
  - Write OS version, Python version, package versions, Pi cooling (fan/heatsink) and power
    supply in `results/environment.md`.

- [ ] **3.2 Timing script** — `tools/bench_pi_speed.py`
  - **What it does:** measures how long each candidate model takes to process a batch of
    square images on the Pi's CPU, in two inference engines: plain PyTorch and ONNX Runtime
    (an engine built only for running trained models, often faster than PyTorch on ARM CPUs).
  - **Input:** command-line options: model names, batch sizes, number of CPU threads,
    input sizes, test duration. No real images: a random tensor of shape
    `(batch, 3, height, width)` takes the same time as a real one. Input sizes 96×96
    (Mulac's) and 96×128 (our 3D box crop, a third more pixels).
  - **Models:** `convnext_tiny` (Mulac's choice), `resnet18`, `mobilenet_v3_small`,
    `mobilenet_v3_large`, all from `torchvision.models` with `weights=None` (untrained;
    nothing to download). Replace the last layer so each outputs 13 classes.
  - **How:**
    1. `torch.set_num_threads(n)`, `model.eval()`, run inside `torch.inference_mode()`.
    2. Warm up: 10 runs, not timed (the first runs are slow while memory is set up).
    3. Time each run with `time.perf_counter()` for at least 30 seconds per setting.
    4. Batch sizes 1, 4 and 64 (64 = a full-board check). Threads 1, 2 and 4. Both input sizes.
    5. **ONNX Runtime:** export each model once with `torch.onnx.export` (a dynamic batch
       dimension, so one file serves all batch sizes) to a temporary `.onnx` file. Load it
       with `onnxruntime.InferenceSession`, setting `intra_op_num_threads` to the same thread
       count, and time `session.run` exactly as in steps 2–4, with the same input as a NumPy
       array. Check once that both engines give the same outputs (`np.allclose` with a small
       tolerance), so the export is correct.
  - **Output:** one CSV row per setting in `results/pi_speed.csv`: engine, model, input size, batch, threads,
    number of runs, median ms, 95th-percentile ms (the slowest 5% start here), max ms,
    ms per square, parameter count, model file size (save the `state_dict` to a temporary
    file and measure it), peak memory (`resource.getrusage(RUSAGE_SELF).ru_maxrss`, in KB
    on Linux; run each model in a separate process so the numbers don't mix).
  - **Check:** run it on the M1 first with a short duration; numbers should be sensible
    (bigger batch → more total time, less time per square).

- [ ] **3.3 Heat test** — option `--soak 300` in the same script
  - **What it does:** runs the slowest useful setting for 5 minutes and logs the CPU
    temperature (`/sys/class/thermal/thermal_zone0/temp`, in thousandths of a degree) and
    whether the Pi slowed itself down (`vcgencmd get_throttled`) every 10 seconds.
  - **Output:** `results/pi_soak.csv` with time, temperature, throttled flag and the
    median run time over each 10-second window.
  - **Check:** plot run time against time. If it climbs, the Pi is throttling: improve cooling
    before trusting any number.

- [ ] **3.4 Results summary** — `results/pi_speed.md`
  - A table built from the CSV, plus a short decision: how long a full 64-square check takes
    with each model, which models are worth training, which engine to use, and how many
    threads.
  - **Compare with the time budget** (decisions table): can each model check 2–4 changed
    squares within 300 ms (slowest 5%, not just the median)? Mark each model "fits",
    "fits only with ONNX Runtime" or "too slow".

**Finished when**
- [ ] `results/pi_speed.csv`, `results/pi_soak.csv` and `results/pi_speed.md` committed
- [ ] Written decision: can the Pi check all 64 squares quickly enough? Which models and which engine go to Step 8? Does the time budget need changing?

---

## Step 4 — Camera stand and fixed board position

**Purpose:** Build the physical setup and make sure every square image always shows the same
physical square, named correctly. Everything recorded later depends on this setup, so it
must be right before any data is captured.

**Read**
- [ ] Garrido-Jurado et al. 2014, *Automatic generation and detection of highly reliable
      fiducial markers under occlusion* (the ArUco paper) — **skim**; read properly if
      marker detection is unreliable
- [ ] Zhang 2000, *A flexible new technique for camera calibration* — **skim** before 4.8
      (explains the camera matrix `K`); read properly if 4.4 is needed

**Do — hardware**
- [ ] **4.1 Stand and camera:** mount the Pi camera on a stand that can be fixed at
      different heights and angles. Note the camera model and lens (standard or wide).
- [ ] **4.1b Measure the pieces and squares:** square size in mm and the king's height in mm
      (the tallest piece). Write them into `config.py` as `SQUARE_MM` and `KING_HEIGHT_MM`.
- [ ] **4.2 Markers:** print four `DICT_4X4_50` markers (IDs 0–3) at a known size, e.g. 30 mm.
      Fix them outside the playing area, clockwise from the top-left as seen from White's
      side: ID 0 next to a8, ID 1 next to h8, ID 2 next to h1, ID 3 next to a1 (the same
      layout as `lessons/chessboard-aruco.png`), all rotated the same way relative to the board.
- [ ] **4.3 Measure the board:** with a ruler, measure the playing-area size and the position
      of every marker corner in board millimetres (origin at the a1 corner of the playing
      area). Write them into `chessvision/config.py` as `MARKER_CORNERS_MM = {id: 4×2 array}`,
      corners in the order OpenCV returns them (top-left, top-right, bottom-right,
      bottom-left of the printed marker).

**Do — software**

- [ ] **4.4 Lens values** — `data/camera/intrinsics.json`
  - **First, from the published specs (no calibration):** focal length in pixels =
    lens focal length ÷ pixel size, scaled to the capture resolution. Example, Pi Camera
    Module 3 (standard lens): 4.74 mm ÷ 0.0014 mm ≈ 3390 px at full width (4608 px); at
    2304 px wide it is half that. Image centre = middle of the frame; distortion = zero.
    Write `K` (3×3: focal length on the diagonal, centre in the last column) and zero
    distortion to `intrinsics.json`.
  - **Only if the box check in 4.8 shows boxes that don't fit** (typically near the image
    edges, or with a wide lens): do the proper calibration below.

- [ ] **4.4b Lens calibration (only if needed)** — `tools/calibrate_camera.py`
  - **What it does:** measures the camera's lens properties (focal length, centre, distortion)
    once per camera and lens, so straight lines can be made straight again.
  - **Input:** 15–25 photos of a printed ChArUco board (a checkerboard with markers in the
    white squares) held at different positions and angles.
  - **How:** detect the board in each photo with `cv2.aruco.CharucoDetector`, collect the
    matching 3D board points and 2D image points, then `cv2.calibrateCamera`.
  - **Output:** `data/camera/intrinsics.json` with the camera matrix `K`, distortion
    coefficients, image size and RMS reprojection error (the average distance in pixels
    between where the corners were found and where the calibrated model puts them).
  - **Check:** RMS below ~0.5 px. Undistort a photo of the chessboard with `cv2.undistort`:
    board edges should be straight lines.
  - **Decision:** compare 4.6's error and the 4.8 box check with and without the
    calibrated values; keep them only if they clearly help. Redo calibration only if the
    camera, lens, focus or resolution changes.

- [ ] **4.5 Camera with fixed settings** — `chessvision/camera.py`
  - **What it does:** opens the Pi camera, lets it adjust automatically for ~2 seconds, then
    freezes exposure, gain, colour balance and focus at those values.
  - **How:** Picamera2. Read the automatic values from `capture_metadata()` (`ExposureTime`,
    `AnalogueGain`, `ColourGains`, `LensPosition`), then `set_controls` with `AeEnable=False`,
    `AwbEnable=False`, the read values and manual focus.
  - **Output:** a function `capture() → H×W×3 uint8 BGR image`, plus the frozen settings
    saved into the session folder. On the M1 a fallback reads from a webcam or image folder,
    so the rest of the code can be tested without a Pi.
  - **Check:** capture 100 frames of a still board; the mean brightness should not drift.

- [ ] **4.6 Marker detection and homography** — `chessvision/board.py`
  - **What it does:** finds the four markers and computes the homography from the board
    plane (mm) to the warped image (pixels), using all 16 marker corners.
  - **Input:** one camera image (undistorted if 4.4 says so), `MARKER_CORNERS_MM`.
  - **How:**
    1. `cv2.aruco.ArucoDetector` with `cornerRefinementMethod = CORNER_REFINE_SUBPIX`
       (corner positions to a fraction of a pixel).
    2. Require IDs 0–3 exactly once each; otherwise return "not found".
    3. Image points: the 16 detected corners. Board points: the same 16 corners in mm,
       converted to warped-image pixels (`50 + mm × pixels_per_mm`, y flipped so a8 is at the top).
    4. `cv2.findHomography(image_points, warped_points)` (plain least squares; no RANSAC
       needed with 16 good points).
    5. Reprojection error: map the 16 image points through the homography and take the
       mean distance to their target positions.
  - **Output:** `H` (3×3), the 16 detected corners, the reprojection error in pixels.
  - **Check:** draw the 8×8 grid on the warped image (`tools/show_board.py`); lines should sit
    on the square edges everywhere. Error well under 1 px.
  - **Test:** `tests/test_board.py` — warp a synthetic board image with a known homography,
    run detection, check the recovered `H` matches.

- [ ] **4.7 Lock the board position** — `board.lock(frames) → board.json`
  - **What it does:** makes the transform stable across the whole session.
  - **How:** detect corners in ~30 consecutive frames, take the **median** of each corner's
    position (the median ignores a few bad frames), compute `H` once from the medians.
  - **Also compute the camera position** from the same median corners:
    `cv2.solvePnP(corners_mm_3d, corners_px, K, distortion)`, where `corners_mm_3d` are the
    16 marker corners in board millimetres with height 0. It returns the camera's rotation
    (`rvec`) and position (`tvec`) relative to the board. Check: `cv2.projectPoints` the 16
    corners back into the image; they should land within ~1 px of the detected corners.
    From `rvec`/`tvec`, also calculate the camera height (mm) and tilt (degrees from
    vertical) — useful to log which camera position every session used.
  - **Output:** `data/sessions/<id>/board.json` with `H`, `rvec`, `tvec`, camera height and
    tilt, the median corners, the per-corner spread across the 30 frames, both reprojection
    errors and the time.
  - **Check:** the spread is the jitter you'd get without locking. Write it down: it explains
    why locking matters for Step 5.

- [ ] **4.8 Square images** — `chessvision/squares.py`
  - **What it does:** two kinds of square image: flat top-down squares for change detection,
    and 3D box crops for the models.
  - **Functions:**
    - `warp(image, H) → 900×900×3` (`cv2.warpPerspective`).
    - `all_squares(warped) → array (64, 100, 100, 3)` in chess numbering, without a Python
      loop over squares (reshape the 800 × 800 centre to `(8, 100, 8, 100, 3)`, swap axes,
      reverse the rank order so index 0 is a1).
    - `box_crop_transforms(rvec, tvec, K, distortion) → 64 warp matrices` — run **once per
      session**. For each square:
      1. The box's 8 corners in board mm: the square's 4 corners at height 0 and at height
         `KING_HEIGHT_MM × 1.1`.
      2. Project them into the camera image with `cv2.projectPoints` → 8 pixel positions.
      3. The piece's upright direction in the image: from the projected square centre at
         height 0 to the projected centre at the top height.
      4. A rectangle around the 8 points, lined up with that upright direction (the
         rectangle's "down" side is where the square's base is).
      5. `cv2.getPerspectiveTransform` from the rectangle's 4 corners to the output crop
         (e.g. 96 wide × 128 high, padded so pieces keep their proportions).
    - `box_crop(image, transforms, square) → 128×96×3` — one `cv2.warpPerspective` from the
      **original camera image** (not the warped board). If lens distortion is used,
      precompute a `cv2.remap` lookup table per square instead.
  - **Check:**
    - `tools/show_board.py --names` writes a1–h8 on the warped image; every name must be on
      the right square when compared with the real board.
    - `tools/show_board.py --boxes` draws all 64 projected boxes on the camera image of a
      full starting position: every piece must sit inside its own box. If boxes are off,
      do 4.4b.
    - Save a grid of 64 box crops: every piece upright, base at the bottom.

- [ ] **4.9 Bump check** — `board.check_bump(image, locked) → (moved: bool, distance_px)`
  - **What it does:** notices that the board or camera has moved.
  - **How:** detect the markers in the new image, compute the mean distance between the 16
    corners and the locked corners. More than ~1 px (choose from the spread in 4.7) → moved.
    If a marker is hidden (e.g. by a hand), skip the check rather than reporting a bump.
  - **Output:** the flag and distance; the live system later re-locks and runs a full check.
  - **Check:** nudge the board by about 1 mm; it must be detected. Leave it still for 10
    minutes; it must never fire.

**Experiments** (write results in `results/camera_setup.md`)
- [ ] **4.10 Box crops at different camera positions:** overhead, ~30° and ~45° from
      vertical. At each, photograph the starting position and a crowded middlegame and run
      the `--boxes` check. Write down for each position: do all boxes contain their pieces,
      are the markers still detected reliably, and which squares are badly hidden behind
      tall pieces.
- [ ] **4.11 Locked vs. per-frame transform:** compute the per-pixel difference between 50
      warped frames of a still board, once with the locked `H` and once recomputing `H`
      every frame. The locked version should be clearly quieter.

**Finished when**
- [ ] A grid drawn on the warped image lines up with the square edges everywhere (save the image)
- [ ] An image with a1–h8 written on the squares shows every name in the right place
- [ ] A 1 mm bump is detected; no false bump in 10 still minutes
- [ ] Box check passes at every tested camera position (images saved); lens specs or calibration choice written down in `results/camera_setup.md`
- [ ] `tests/test_board.py` passes

---

## Step 5 — Detect which squares changed

**Purpose:** Reliably tell which squares changed after a move, even when the room lighting
changes. This is the core of our design: the models only look at changed squares, so a
missed change means a missed move.

**Do**

- [ ] **5.1 Recording tool for experiments** — `tools/record_still.py`
  - Saves every frame (or every n-th) for a set time into `data/experiments/<name>/`
    as PNG (lossless, so compression doesn't add fake changes), with the locked `board.json`.
  - Used by all the experiments below.

- [ ] **5.2 Stillness check** — `chessvision/change.py: StillnessDetector`
  - **What it does:** decides when the board has stopped moving (no hand, no rolling piece).
  - **Input:** consecutive warped frames.
  - **How:** shrink each warped frame to e.g. 112 × 112 grayscale, compute the mean absolute
    difference to the previous frame. The board is "still" once this stays below a
    threshold `s` for `T` seconds in a row.
  - **Output:** `still: bool` for each frame.
  - **Check:** on a recording with hands moving, plot the motion value over time with the
    still periods marked.

- [ ] **5.2b Edge band** — `chessvision/change.py: EdgeBand`
  - **What it does:** tells whether an arm is reaching over the board, even when nothing moves
    (a resting hand). An arm runs from the player's body, outside the board, to the hand, so
    in the image it must cross the board's outline; this holds from any camera angle.
  - **Set-up (once per session):** from the locked board, take the outline of the playing
    area in the camera image and make a band just outside it (e.g. the region between the
    outline and a copy enlarged by ~5% of the board width). Store it as a mask on a shrunken
    grayscale camera frame (e.g. 320 × 180), shared with the stillness check.
  - **Per frame:** mean absolute difference between the band pixels and the band reference,
    after correcting overall brightness (divide by the ratio of the band's median now vs.
    in the reference). Above a threshold `e` → `arm_present = True`.
  - **Reference update rule:** if the band has changed but stays still (frame-to-frame) for
    ~3 s **and** no square on the board has changed, take the current band as the new
    reference. Handles captured pieces put beside the board, a moved clock, or a shadow;
    a real arm is never perfectly still that long.
  - **Output:** `arm_present: bool` per frame. The board counts as clear only when
    `still and not arm_present`.
  - **Check:** on a recording, plot the band value over time alongside the motion value;
    mark when hands enter and leave. Measure the time per frame (target ~1 ms on the Pi).

- [ ] **5.3 Reference images** — `change.py: References`
  - After every accepted move, store the 64 square images from that still frame
    (array `(64, 100, 100, 3)`). These are what the next frame is compared with.

- [ ] **5.4 Lighting correction** — `change.py: fit_lighting(ref, now, empty_squares)`
  - **What it does:** measures how the light changed since the reference was taken, using
    squares we know are empty (from the game record), and undoes that change.
  - **Model:** for each colour channel, `now ≈ a · ref + b` (`a` = brightness scaling,
    `b` = offset).
  - **How:**
    1. For every empty square, take the median of the centre region in the reference and
       in the current frame, per channel.
    2. Fit `a` and `b` per channel by least squares over those empty squares
       (`np.polyfit(x, y, 1)`). Both light and dark empty squares are needed, otherwise the
       slope can't be measured.
    3. Corrected current image: `(now − b) / a`.
  - **Output:** `a`, `b` (3 values each), the fit error, and the corrected 64 squares.

- [ ] **5.5 Change scores** — `change.py: change_scores(ref, now_corrected) → (64,)`
  - **What it does:** gives every square a number for how much it changed.
  - **How:** mean absolute difference between reference and corrected current image over
    a region of each square, for all 64 at once (NumPy on the `(64, …)` arrays, no loop).
    Which region (whole square, centre only, base area) is chosen by experiment 5.9.
  - **Output:** 64 scores.

- [ ] **5.6 Threshold** — `change.py: threshold(scores, empty_squares, k)`
  - **What it does:** decides which scores count as "changed", based on the current noise.
  - **How:** take the scores of empty squares (excluding any that clearly changed). Noise
    level = their median; spread = median absolute deviation × 1.4826 (makes it comparable
    to a standard deviation). Threshold = median + `k` × spread.
  - **Output:** list of changed squares.

- [ ] **5.7 Warning signal** — `change.py: lighting_ok(...) → bool`
  - If the lighting fit error is large, or many empty squares are above threshold even after
    correction, the frame can't be trusted: wait, or run a full 64-square check.

**Experiments** (results and plots in `results/change_detection.md`)
- [ ] **5.8 Noise of a still board:** record a still board for a few hundred frames; plot
      the distribution of change scores for unchanged squares.
- [ ] **5.9 Lighting changes:** same with lamp on/off, curtain, a person's shadow — with and
      without correction, and for whole-square vs. centre vs. base region.
- [ ] **5.10 Real moves:** record ~50 real moves including the hard cases (pawn next to a king,
      dark piece on a dark square, white piece on a light square, captures, castling).
      For each, the score of the moved squares vs. the highest score of untouched squares.
- [ ] **5.10b Resting hand and band changes:** record a hand resting on the board edge and
      over squares for 10 s, captured pieces being put beside the board, a clock being moved,
      and someone's shadow falling across the band. Check the board is never "clear" while
      a hand is present, and that band changes are absorbed within ~3 s once still.
- [ ] **5.11 Choose** `k`, `s`, `T`, the band threshold `e` and the band update time from these recordings.

**Read** (after the experiments, so you can compare with your own results; **skim**, then **read properly** if useful):
- [ ] Koray & Sümer 2016, *A Computer Vision System for Chess Game Tracking* — http://vision.fe.uni-lj.si/cvww2016/proceedings/papers/21.pdf
- [ ] Piškorec et al. 2011, *Computer vision system for the chess game reconstruction* — https://matijapiskorec.github.io/static/pdf/Computer%20vision%20system%20for%20the%20chess%20game%20reconstruction.pdf
- [ ] Hack & Ramakrishnan 2014, *CVChess* — https://cvgl.stanford.edu/teaching/cs231a_winter1415/prev/projects/chess.pdf
- [ ] Piccardi 2004, *Background subtraction techniques: a review* — only if our change detection struggles

**Finished when**
- [ ] With correction, the biggest change on an untouched square is clearly smaller than the smallest real change (plot saved)
- [ ] No real change is missed in the recorded test moves
- [ ] Decided whether one lighting correction for the whole board is enough, or whether different areas need their own
- [ ] `tests/test_change.py`: a synthetic brightness change is fully corrected; a synthetic "piece" is detected

---

## Step 6 — Record games and label squares automatically

**Purpose:** Build the training data. A person replays a known game on the board and the
system saves a picture after every move. Replaying the same game's PGN in python-chess tells
us what is on every square in every picture, so no one labels images by hand. Recording
takes hours and is hard to redo, so read first.

**Read**
- [ ] Wölflein & Arandjelović 2021 (from Step 2) — **read properly**, possibly **study in
      full**: how they built training data (including computer-generated images) and
      adapted to a new chess set
- [ ] Decide whether this changes how we record

**Do**

- [ ] **6.1 Guided recorder** — `tools/record_game.py --pgn games/x.pgn`
  - **What it does:** guides a person through replaying a game and saves one frame per position.
  - **How:**
    1. Lock the board (4.7). Check the starting position is set up.
    2. Show the next move on screen (e.g. "12. Nf3").
    3. Wait for the person to make it and for the board to be still (5.2).
    4. Save the frame, then show the next move. Keys: "undo last frame", "skip", "quit".
    5. Optionally save 2–3 frames per position a second apart (small variations for free).
  - **Output:** `data/sessions/<id>/frames/0000.jpg, 0001.jpg, …` (frame 0 = start position;
    JPEG quality 95 — check the file size and storage), `game.pgn`, `board.json`,
    `camera.json` (frozen settings), and `frames.csv` with columns
    `frame, ply, move_uci, fen, time`.
  - Games: from PGN Mentor or our own; include games with castling on both sides, en passant
    and promotions.
  - **Lighting variety:** record sessions under several conditions — daylight, a low lamp
    to one side, overhead room light, dim light — and note the condition for each session
    (it goes into the manifest). Every lighting condition should appear in training, and
    validation and test should also contain each one.

- [ ] **6.2 Labels from the PGN** — `chessvision/labels.py`
  - **What it does:** gives the 13-class label of every square in every frame.
  - **Input:** a FEN (from `frames.csv`).
  - **How:** `chess.Board(fen)`; for each square 0–63, `piece_at(square)` → class index
    (`config.py` mapping). Derived label sets from the same 64 labels: occupied/empty,
    colour (occupied squares only), piece type (occupied squares only).
  - **Output:** `labels_for_fen(fen) → np.array of 64 ints`.
  - **Test:** `tests/test_labels.py` with positions after castling, en passant and promotion.

- [ ] **6.3 Sync check** — `tools/check_session.py <session>`
  - **What it does:** catches frames that don't match their move (a frame saved too early,
    a move made wrongly, a skipped move).
  - **How:** for consecutive frames, run change detection (Step 5); the changed squares must
    equal the squares the move affects (2 normally, 3 for en passant, 4 for castling).
  - **Output:** a list of suspicious frames to look at by eye; fix or delete them.

- [ ] **6.4 Manifest** — `tools/build_manifest.py` → `data/manifest.csv`
  - One row per frame: session, game id, frame file, ply, FEN, camera position, chess set,
    lighting notes, code version (git commit).

- [ ] **6.5 Split** — `tools/make_split.py` → `data/split.json`
  - Assigns whole **sessions** to train / validation / test (e.g. 70 / 15 / 15), with a fixed
    random seed. All replays of the same game go to the same set, so the test set has
    neither the same sessions nor the same positions as training. Made once, before any training.
  - **Second chess set (if available):** all its sessions go to a separate `new_set` group
    that is never used for training or for choosing settings. Only its starting-position
    photos (task 8.10) may be used, for fine-tuning.

- [ ] **6.6 Test games for offline replay** — `tools/record_test_game.py`
  - **What it does:** records full games as frame sequences, so the whole system can be
    re-run later on exactly the same games.
  - **How:** lock the board as usual, then save frames continuously at ~2–5 frames per
    second (including hands, pauses and motion) at a moderate resolution, with timestamps.
    The players play normally; afterwards, write the true PGN (from a scoresheet or by
    replaying the game on the screen).
  - **Output:** `data/test_games/<id>/frames/*.jpg`, `frames.csv` (frame, time),
    `game.pgn`, `board.json`, `camera.json`, plus camera position, lighting and chess set
    in the manifest.
  - **The set:** at least 20 games across the camera positions and lighting conditions,
    recorded in separate sessions that are never used for training or for choosing
    settings. Include some games with deliberate faults (Step 9 list), marked as such.
  - **Storage:** roughly 0.5–1 GB per game; measure one game first and adjust frame rate
    or resolution.

**Finished when**
- [ ] A hand-checked sample (including captures, castling, en passant, promotion) has no wrong labels
- [ ] `check_session.py` reports nothing unexplained on every session
- [ ] The split is fixed and committed; the test set has not been used
- [ ] Storage use checked against free space (write it in `results/data_summary.md` with counts per set)

---

## Step 7 — Simple first methods (optional)

**Purpose:** Build very simple methods first. They show how hard the problem really is and
set a minimum score the neural networks must beat. Skip this step if you prefer to go
straight to Step 8.

**Do**
- [ ] **7.1 Metrics** — `chessvision/metrics.py` (needed by Step 8 anyway; reuse lesson 01)
  - `confusion(y_true, y_pred, n_classes)`, `recall_per_class`, `balanced_accuracy`
    (average of the per-class recalls), `board_accuracy` (share of frames with all 64 right).
- [ ] **7.2 Occupancy from difference** — `baselines.py: occupied_by_difference`
  - Compare each square with an image of the same square when empty (from the start
    position or a session's empty-board photo), after lighting correction. Above a
    threshold → occupied. Threshold chosen on the validation set.
- [ ] **7.3 Colour from brightness** — `baselines.py: colour_by_brightness`
  - Bakken & Bæck style: threshold the square image, clean it up with morphological closing,
    compare the piece's brightness with the known square colour.
- [ ] **7.4 Evaluate** — `tools/eval_baselines.py` on the validation set
- [ ] Optional: a small neural network to practise training (first make it memorise a tiny training set)

**Finished when**
- [ ] `results/baselines.md`: recall per class, balanced accuracy, and the hard cases (white on light squares, black on dark squares)

---

## Step 8 — Train the recognition models

**Purpose:** Train the networks that say whether a square is occupied and which piece is on
it. First train Mulac's models as a comparison point, then test our own changes one at a
time against them.

**Read**
- [ ] Wallbridge 2022 — **study in full** (methods and evaluation)
- [ ] Liu et al. 2022, *A ConvNet for the 2020s* (ConvNeXt) — https://arxiv.org/abs/2201.03545 — **read properly**
- [ ] He et al. 2016, *Deep Residual Learning for Image Recognition* (ResNet) — **read properly**
- [ ] Ruder 2017, *An Overview of Multi-Task Learning in Deep Neural Networks* — https://arxiv.org/abs/1706.05098 — **read properly**
- [ ] Kendall et al. 2018, *Multi-Task Learning Using Uncertainty to Weigh Losses* — https://arxiv.org/abs/1705.07115 — **skim**
- [ ] Yosinski et al. 2014, *How transferable are features in deep neural networks?* — https://arxiv.org/abs/1411.1792 — **skim**

**Do — building blocks**

- [ ] **8.1 Dataset** — `chessvision/dataset.py: SquareDataset`
  - **What it does:** serves one square image and its labels at a time to PyTorch.
  - **Input:** `manifest.csv`, `split.json`, which split, label set, crop method (3D box or
    Wölflein heuristic), lighting
    correction on/off.
  - **How:** builds a list of (frame, square) pairs. On `__getitem__`: load the frame
    (cache recently used frames), cut the 3D box crop using the session's `board.json`,
    convert to a float tensor `(3, 128, 96)` normalised with ImageNet mean/std, apply
    augmentation for training only:
    - **Lighting** (as Wölflein): random brightness, contrast, saturation and hue changes
      (`torchvision.transforms.ColorJitter`); random gamma; uneven brightness (multiply by a
      gentle gradient across the crop); occasional small bright spots to imitate glare;
      occasional soft dark patch to imitate a shadow.
    - **Geometry:** small shifts, scaling and rotation (a few degrees).
    - Look at a grid of augmented samples to check they still look like real photos.
  - **Output:** `(image tensor, label)` — label is an int for single-output models or a
    dict `{"type": …, "colour": …}` for the two-output model.
  - **Check:** save a grid of 64 random samples with their labels written on them and look at it.

- [ ] **8.2 Models** — `chessvision/models.py`
  - `occupancy_model(name)` → 2 outputs; `piece_model(name)` → shared backbone with two
    heads, piece type (6) and colour (2); `square_model(name)` → 13 outputs (comparison).
  - `name` is one of the models kept after Step 3. Start from ImageNet weights (download
    on the M1 only; check free space first).

- [ ] **8.3 Training script** — `tools/train.py --config configs/<name>.json`
  - **What it does:** trains one model with one configuration and records everything.
  - **How:** AdamW optimiser, OneCycle learning-rate schedule, cross-entropy loss (sum of
    both heads for the piece model; colour and type only on occupied squares). After each
    epoch evaluate on validation; keep the model with the best validation balanced accuracy.
  - **Output:** `runs/<date>-<name>/` with `config.json`, git commit, `log.csv` (loss and
    metrics per epoch), `best.pt`, `metrics.json`. One line per run in `results/runs.md`.
  - **Check:** first train on 64 images and confirm it reaches ~100% (it can memorise);
    if not, there is a bug.

- [ ] **8.4 Evaluation script** — `tools/evaluate.py <run> --split val`
  - Uses `metrics.py`: recall per class, balanced accuracy, confusion table (saved as an
    image), board accuracy, and the hard cases. The test split is used only once, at the end.
  - Also reports every metric **separately per lighting condition** (from the manifest), so a
    weakness under, e.g., a low side lamp is visible instead of hidden in the average.

**Do — Mulac's models as a comparison**
- [ ] **8.5 Check the details first:** which code version matches the report; the report
      describes two ConvNeXt models, but the current code builds the colour/type model on
      ResNet-18. Also input size (96), margins, normalisation, optimiser (AdamW, learning
      rate 5e-5), schedule (OneCycle), epochs (40), batch size (4), labelling.
- [ ] **8.6 Occupancy model** (ConvNeXt-Tiny) — `configs/mulac_occupancy.json`
- [ ] **8.7 Piece model** with two outputs, piece type and colour — `configs/mulac_piece.json`
- [ ] **8.8 Measure** with the report's metrics on held-out sessions; write every difference
      from the report in `results/mulac_comparison.md`

**Do — our changes (one at a time, same data split, one config file each)**
- [ ] Lighting-corrected square images vs. raw images
- [ ] 3D box crops vs. Wölflein's crop rule (taller boxes further back, wider at the sides,
      left half mirrored), implemented on the same frames. Compare king vs. queen and bishop
      vs. pawn, separately for each camera position
- [ ] Mulac's labelling (start position + each move's end square) vs. labelling every occupied square in every frame
- [ ] Smaller models chosen in Step 3
- [ ] **8.9 Confirmation tests** — `tools/confirm_tests.py`: how often a correctly set-up
      board gets wrongly flagged; how often two swapped pieces are caught; how often
      promotions are recognised

**Do — adapting to a new chess set**
- [ ] **8.10 Fine-tuning on the starting position** — `tools/finetune_new_set.py`
  - **What it does:** adapts the trained models to a chess set they have never seen, using
    only photos of that set's starting position.
  - **Input:** the trained models from Step 8; 4–10 photos of the new set's starting position
    (different camera positions and lighting, both sides of the board); `board.json` per photo.
  - **How:**
    1. Label every square from the starting-position FEN (no hand labelling): 32 piece crops
       and 32 empty crops per photo.
    2. Strong augmentation (brightness, contrast, colour, small shifts and rotations), since
       there are few images.
    3. Stage 1: freeze the backbone and train only the output heads (learning rate ~1e-3).
       Stage 2: unfreeze everything and train briefly with a 10× smaller learning rate
       (Wölflein's two-stage scheme).
    4. Runs on the M1; the Pi only receives the new model file.
  - **Output:** `runs/<date>-finetune-<set>/` like any training run.
  - **Check:** measured on the `new_set` sessions (never used for training): accuracy
    **before** fine-tuning (does it transfer at all?) and **after**. Also re-check the main
    set's validation accuracy to make sure fine-tuning did not break it.
  - **Requires** a second chess set. Without one, build the script and test it by holding out
    one camera position or lighting condition of the main set instead, and note that this is
    not a true new-set test.
- [ ] **8.11 (later) Learning during play:** every confirmed move labels its squares. Save
      those crops from real games as extra fine-tuning data for the set in use. Only crops
      from moves confirmed with high confidence, so mistakes don't train the model.

**Finished when**
- [ ] Mulac-style results and each of our changes measured on the same held-out sessions, each run in `results/runs.md` (see [How we measure success](#how-we-measure-success))

---

## Step 9 — Turn moves into a PGN, with error recovery

**Purpose:** Combine everything into a system that follows a whole game and never records a
wrong move without warning.

**Read**
- [ ] Guo et al. 2017, *On Calibration of Modern Neural Networks* — https://arxiv.org/abs/1706.04599 — **read properly**: model probabilities are often over-confident, which matters for deciding when to flag a square
- [ ] Matuszek et al. 2011, *Gambit: An autonomous chess-playing robotic system* — https://rse-lab.cs.washington.edu/postscripts/chess-icra-11.pdf — **skim**

**Do**

- [ ] **9.1 Simulator first** — `tools/simulate_game.py`
  - **What it does:** produces fake observations from a PGN, so the tracker can be built
    and tested without a camera.
  - **Output per position:** which squares "changed" (with some misses and false alarms at
    chosen rates) and fake model probabilities for those squares (mostly right, sometimes
    wrong). Options to inject faults: skipped still frame, hidden square, taken-back move.

- [ ] **9.2 Game record** — `chessvision/tracker.py: GameTracker`
  - Holds a python-chess `Board` (the trusted game) separately from the latest observation.
  - States: `waiting_for_still → checking → provisional move → confirmed`, plus `lost`
    and `restoring`.

- [ ] **9.3 Move scoring** — `tracker.py: score_moves(board, changed, probs)`
  - **Input:** the trusted board, the changed squares, the model's 13-class probabilities
    for those squares.
  - **How:** for every legal move (and "no move"), work out what each changed square should
    contain after it. Score = sum over changed squares of `log P(expected class)`; a move
    that changes a square the detector did *not* flag gets a penalty. Python-chess handles
    castling, en passant and promotion (`board.push(move)` then `piece_at`).
  - **Output:** moves sorted by score.
  - **Unexplained changed squares:** a changed square that the move does not touch is
    expected to still hold what the record says. It is checked with the **piece model**
    (13 classes), not just occupancy: a swapped queen and bishop are both still occupied,
    so occupancy alone would miss it. If `P(expected piece)` is low on such a square, the
    move does not fit.
  - **Accept a move only if:** best score − second-best ≥ margin, **and** the best move
    explains **every** changed square (`P(expected)` above a minimum on each, chosen with
    Guo's calibration in mind), **and** the same move wins on two still frames. Otherwise
    wait; if no move explains every changed square, the tracker is lost → 9.6.
  - **Only the light changed:** if "no move" wins and explains every changed square (the
    models still see the expected pieces), accept "no move" and retake the references for
    those squares, so a lasting shadow doesn't trigger a check on every frame.
  - **Test:** in the simulator, "Nf3 while the queen on d3 and bishop on e2 get swapped"
    must not be accepted as Nf3.

- [ ] **9.4 Provisional moves:** a newly accepted move can still be replaced:
  - **Same piece moved again** (e.g. rook put on f1, then slid to e1, before the opponent
    moves): if new changes appear after a move was accepted and before the opponent's move
    is seen, score again from the position **before** the accepted move. If another move
    (Re1) fits clearly better than the accepted one (Rf1), replace it.
  - **Next move made:** when scoring the opponent's move, also score pairs (other first move,
    second move) and switch if a pair fits clearly better.
  - A move becomes final once a later move has been confirmed after it.

- [ ] **9.5 Full occupancy check** — `tracker.py: occupancy_check(probs_64)`
  - Run the occupancy model on all 64 squares (after every move or every few seconds,
    depending on Step 3); compare with the trusted board's occupied squares.
  - Mismatch → missed-move search (9.6).

- [ ] **9.6 Missed-move search** — `tracker.py: search_missed(board, observed_occupancy)`
  - Try all sequences of 1–2 half-moves from the trusted board, and also from 1 move back
    (a taken-back move). Keep sequences whose final occupancy matches what is seen.
  - For each remaining sequence, check **every** square it affects with the piece model
    (expected piece, not just occupancy); rank by fit.
  - **Fill in automatically only if** exactly one sequence passes and beats the next by a
    clear margin. Apply it with `{ inferred }` comments.
  - **Otherwise** (several fit, none fit, or more than 2 half-moves would be needed) →
    replay mode (9.7). Never guess.
  - **Test:** simulator cases with 1, 2 and 3 missed half-moves, and with two sequences
    reaching the same occupancy (e.g. a knight via d2 or via f3): only the unique 1–2
    half-move cases may be filled in.

- [ ] **9.7 Restore and replay mode** — `tracker.py` + screen output
  - **Show** the last trusted position (e.g. `chess.svg.board` in a browser, or a text board)
    with the squares that differ highlighted ("should be X, looks like Y").
  - **Restore:** wait until occupancy matches, then run the identity check (9.7b) on all
    pieces. Mark the next move `{ restored }`.
  - **Replay:** if moves were missed and not filled in by 9.6, ask the player to replay the
    missing moves one at a time, pausing after each. They are tracked normally (9.3), so
    every recorded move is one that was actually seen.
  - **Test:** in the simulator, a 3-half-move gap ends in replay mode and the final PGN
    equals the true game.

- [ ] **9.7b Identity checks at chain-breaking moments** — `tracker.py: identity_check(squares)`
  - **Why:** during normal play, a piece's identity is carried by the tracked move (the
    knight on f3 is the knight that left g1). At four moments a piece appears without a
    tracked move, and the new reference images could lock in a mistake.
  - **When:** start-up (all 32 pieces against the starting position — catches set-up
    mistakes such as king and queen swapped), after a promotion (the new piece), after
    restoring the board (all pieces), after re-locking after a bump (all pieces).
  - **How:** for each square, box crop → piece model → `P(piece the record expects)`. Flag
    squares where it is low and another piece is clearly more likely. Apply the
    impossible-piece-count rule to filter out model errors.
  - **Output:** a list of flagged squares with "should be X, looks like Y" shown to the
    player; the game does not continue until they match (or the player confirms the record
    is right).
  - **Promotion:** the piece model decides the new piece, leaning towards a queen when
    unsure; if unsure, add `{ promotion piece uncertain }` to the PGN.

- [ ] **9.8 PGN export** — `chessvision/pgn_export.py`
  - Build a `chess.pgn.Game` from the confirmed moves with comments, headers (date,
    event, "Recorded by ChessVision"), save to `data/games/<date>.pgn` after every move
    (so nothing is lost if the program stops).

- [ ] **9.9 Feedback:** move accepted / waiting / lost (light, sound or screen)
  - **Time limit:** if no move is decided within ~5 s of the board becoming clear (still,
    edge band quiet), show "unsure: <squares that don't fit>" so the player knows the
    system is waiting and where to look.

- [ ] **9.10 Tests** — `tests/test_tracker.py` with the simulator: a clean game reproduces
      the PGN exactly; every injected fault either recovers or warns.

- [ ] **9.11 Offline replay** — `tools/replay_game.py <test_game>` and `tools/eval_games.py`
  - **What it does:** runs the full pipeline (stillness and edge band → change detection →
    models → tracker → PGN) on a recorded test game (6.6) on the M1, as if it were live.
  - **Output per game:** the produced PGN, a log of every decision (accepted, waited, lost,
    restored, replayed, inferred) with times, and a comparison with the true PGN.
  - **`eval_games.py`** runs all test games and writes `results/tracking.md` with the
    measures from [How we measure success](#how-we-measure-success), each with a 95%
    interval (Wilson interval for proportions, e.g. 18/20 games ≈ 70–97%).
  - Every code change to Steps 5–9 is compared on the same games before it is kept.
  - **Note:** games needing restore or replay can't be fully re-run offline (the player's
    reaction isn't in the recording); for those, check that the system **warned** at the
    right moment instead of recording a wrong move.

**Test on the real board by making problems on purpose**
- [ ] Cover a square while a move is made
- [ ] Make two moves quickly, without a still frame between them
- [ ] Put a piece down, then move it somewhere else
- [ ] Castle by moving the king first
- [ ] Capture by removing the captured piece first
- [ ] Promote, including with an upside-down rook as a queen
- [ ] Swap two pieces while restoring the board
- [ ] Set up with king and queen swapped before the game
- [ ] Make a move while knocking two other pieces over and putting them back swapped
- [ ] Promote to a knight
- [ ] Nudge a piece within its square
- [ ] Rest a hand on the board for 10 seconds while thinking
- [ ] Put a piece down, pause 2 seconds, then move it to another square (same turn)
- [ ] Put captured pieces down beside the board, inside the edge band

**Finished when**
- [ ] No test produces a wrong move without a warning
- [ ] On the ≥ 20 test games (offline replay): the main measure and the others in [How we measure success](#how-we-measure-success), each with a 95% interval (`results/tracking.md`)

---

## Step 10 — Run everything on the Pi and speed it up

**Purpose:** Run the complete system on the Pi with its camera and make it fast enough for
real games. Target to test: a move is recognised within 2 seconds after the hand leaves the
board.

**Read** (only if the system is too slow):
- [ ] Howard et al. 2019, *Searching for MobileNetV3* — https://arxiv.org/abs/1905.02244 — **read properly**
- [ ] Jacob et al. 2018, *Quantization and Training of Neural Networks for Efficient Integer-Arithmetic-Only Inference* — https://arxiv.org/abs/1712.05877 — **read properly**

**Do**
- [ ] **10.1 Live program** — `chessvision/app.py` (`python -m chessvision.app`)
  - Loop: capture → (bump check every few seconds) → warp → stillness → change detection →
    models on changed squares → tracker → PGN. Start-up: lock the board, full 64-square
    check of the starting position.
  - Copy only the trained model files the Pi needs; no training code or data on the Pi.
- [ ] **10.2 Timing per stage:** log `time.perf_counter()` around each stage to
      `runs/live/<session>/timing.csv`; compare every stage with its time budget
      (decisions table), median and slowest 5%
- [ ] **10.3 Move latency:** time from "board became still" to "move accepted"
- [ ] **10.4 If too slow:** smaller model, fewer threads competing, or quantisation (weights
      stored as 8-bit integers, e.g. via ONNX Runtime) — always re-measured on the same
      validation data, against the full Step 8 model

**Finished when**
- [ ] Full games played live on the Pi, with the main measure, unwarned wrong moves, restores/replays per game, time per move (median and slowest 5%), memory and model size (`results/pi_system.md`); offline replay results on the same code for comparison

---

## Step 11 — Board finding without markers

**Purpose:** Make the system work on a normal board with no markers, with about the same
precision (~1 px) and a start-up of a few seconds. It comes last because the marker system
then serves as the correct answer: with markers still on the board, the markerless result
can be measured against the marker grid on exactly the same frames.

Board finding only runs once per session, so it may take a few seconds, and the player
confirms the drawn grid on screen. Published methods are far less precise than we need:
Wölflein counts a corner as correct within 1% of the image width (~19 px on a 1920 px
image); we need ~1 px. So a rough method is followed by a precise refinement stage.

**Read**
- [ ] Wölflein & Arandjelović 2021, §4.1 board localisation — **study in full**, with the
      chesscog code (https://github.com/georg-wolflein/chesscog)
- [ ] LiveChess2FEN board detection (§4–5) — **read properly**: the fallback method and how they sped it up
- [ ] Czyzewski 2017 — **read properly** if the fallback is needed
- [ ] Duda & Frese 2018, *Accurate Detection and Localization of Checkerboard Corners for
      Calibration* (the method behind OpenCV's `findChessboardCornersSB`) — **skim**, for 11.6
- [ ] Evangelidis & Psarakis 2008, *Parametric Image Alignment Using Enhanced Correlation
      Coefficient Maximization* (the method behind `cv2.findTransformECC`) — **skim**, for 11.5

**Do** — new module `chessvision/board_markerless.py`, returning the same `board.json`
contents as the marker version so nothing downstream changes.

- [ ] **11.1 Rough board finding** — `find_board_rough(image) → H_rough`
  - **What it does:** finds the board's grid approximately, with no markers.
  - **How (Wölflein's method):**
    1. Grayscale, Canny edge detection.
    2. Hough line transform; split lines into two groups by angle (roughly "horizontal" and
       "vertical" in the image); merge near-duplicate lines.
    3. Intersect every line of one group with every line of the other → candidate grid points.
    4. RANSAC: pick 4 points forming a rectangle of grid cells, compute a homography to a
       unit grid, count how many other points land near whole-number grid positions; keep
       the best; then work out which 9×9 block of lines is the actual board.
  - **Output:** a rough homography, or "not found".
  - Tune the thresholds (Canny, Hough, merge distance) on our own images.
  - **Fallback if it fails too often on our setup:** LiveChess2FEN's board detector.

- [ ] **11.2 Precise refinement** — `refine_grid(image, H_rough) → H, error`
  - **What it does:** turns a rough grid (up to ~19 px off) into a precise one (< 1 px).
  - **How:**
    1. Use `H_rough` to predict where all 81 grid intersections should be in the image.
    2. Refine each with `cv2.cornerSubPix` in a small window around the prediction.
       Skip intersections hidden by pieces (no clear corner found).
    3. Fit the homography again from the refined points, with RANSAC so points that disagree
       are ignored (`cv2.findHomography(..., cv2.RANSAC)`).
    4. Repeat 1–3 once more with the new homography.
  - **Output:** the precise homography, the number of points used, the reprojection error.

- [ ] **11.3 Which way round** — `orientation_from_start(image, H) → rotation`
  - **What it does:** works out which corner is a1, since a board without markers looks the
    same rotated by 90°, 180° or 270°.
  - **How:** with the starting position set up, ranks 1–2 hold white pieces and ranks 7–8
    black. For each of the 4 rotations, compare the brightness of the piece squares on the
    two sides (or use the occupancy and colour models); pick the rotation that fits. Also
    check that ranks 3–6 are empty. Show the result on screen for the player to confirm.

- [ ] **11.4 Camera position** — `cv2.solvePnP` on the refined grid points, whose positions in
      mm are known from `SQUARE_MM`. Same output as with markers, so the 3D box crops work unchanged.

- [ ] **11.5 Bump check without markers** — `check_bump_frame(image, reference) → (moved, shift_px)`
  - **What it does:** notices that the board or camera moved, without markers.
  - **How:** at lock time, save a reference image of the board's outer frame (the wooden
    border where pieces never stand) as a mask. Later, align the current frame to it with
    `cv2.findTransformECC` (translation or affine model) over that mask only; the size of
    the estimated shift is the movement. Skip the check while a hand is over the frame.
  - **Check:** catches the same 1 mm nudge as the marker bump check (4.9); no false bumps in
    10 still minutes.

- [ ] **11.6 Empty-board start-up (compare with 11.1 + 11.2)** — `find_board_empty(image)`
  - If the player starts with an empty board, `cv2.findChessboardCornersSB(gray, (7, 7))`
    finds all 49 inner corners to a fraction of a pixel in one call. Orientation then comes
    from 11.3 once the pieces are set up. Costs the player one extra step.

- [ ] **11.7 Evaluation** — `tools/eval_markerless.py`
  - **Input:** recorded sessions where the markers are still on the board (Step 4/6 data).
  - **How:** for every tested frame, compare the 81 grid points from the markerless method
    with those from the marker method (the correct answer).
  - **Output** in `results/markerless.md`, separately per camera position and lighting:
    success rate, average and worst grid-point error (px), orientation correct (yes/no),
    start-up time on the Pi, and bump-check results. For 11.1 + 11.2 and for 11.6.

**Finished when**
- [ ] Average grid error < ~1 px against the marker grid at every tested camera position
- [ ] Success rate and failure cases written down; the player can always confirm or retry
- [ ] Start-up within a few seconds on the Pi (measured)
- [ ] Frame-based bump check catches the 1 mm nudge with no false alarms
- [ ] A full game recorded on a board without markers

---

## How we measure success

**Main measure — does the system work?** The share of test games recorded with **zero wrong
moves without a warning**. Then, in order: the share of games whose final PGN exactly equals
the true game; restores and replays per game; time per move (median and slowest 5%).
Square and move accuracy are for diagnosing problems, not for judging the system.

These game measures are reported on a fixed set of ≥ 20 held-out test games (6.6), re-run
offline for every version (9.11), each with a 95% interval. A small number of games can look
much better or worse than reality: 4 of 5 correct could mean anything from about 40% to 95%.

| Step | What we measure |
|---|---|
| 5 — change detection | Missed changes (target: zero), false alarms, gap between noise and the smallest real change |
| 7–8 — recognition | Recall for each class, balanced accuracy (average recall over classes), square accuracy, confusion table |
| 8 — confirming pieces | Wrong flags on correctly set-up boards, swapped pieces caught, promotions recognised |
| 9 — game recording | **Main measure** above; games with exactly correct PGN; restores and replays per game; moves correct compared with the true PGN; wrong moves without warning (target: zero); time to notice a problem; moves filled in by `{ inferred }` that were wrong (target: zero) |
| 3 and 10 — Pi | Time per stage and per move (median and slowest 5%), peak memory, model size |
| 11 — markerless | Grid-point error vs. the marker grid (average and worst, px), success rate, orientation correct, start-up time, bump detection |

Every training or test run records: what we expected, code version, data manifest and
split, random seed, settings, environment, results, where the model file is saved, and
what we concluded.

## Questions still open

- [ ] Where exactly the markers sit relative to the playing area — answered in Step 4
- [ ] Whether the published lens values are good enough or calibration is needed — Step 4
- [ ] Which camera positions the training recordings must cover — Steps 4 and 6
- [ ] Change threshold `k`, how long the board must be still, and the edge-band threshold and width — Step 5
- [ ] One lighting correction for the whole board, or per area — Step 5
- [ ] Mulac's labelling vs. labelling every occupied square — Step 8
- [ ] Which model and whether to quantise for the Pi — Steps 3 and 10
- [ ] Wölflein's line method or LiveChess2FEN's detector for rough markerless board finding; empty-board start-up or not — Step 11
- [ ] Do we have a second chess set to keep out of training as a true new-set test? — before Step 6 recordings
- [ ] How many starting-position photos are enough to fine-tune for a new set — Step 8
- [ ] Whether a second camera is needed for squares hidden behind tall pieces — only if Step 9 shows hidden squares cause problems

---

## How to read a paper

- **Read with questions.** For every paper ask: How do they find the board? Where is the
  camera? How do they recognise pieces and colour? Do they follow a game over time? Where
  do their labels come from? How do they split training and test data? What hardware, and
  how fast?
- **Check the numbers.** Which metric (per square looks much better than per board)? Which
  split (random frames from the same game inflate results; splitting by game is honest)?
  What data (one board, computer-generated images, real photos)? What is *not* reported?
- **Compare on the same topic.** Read papers about the same part of the system together;
  differences stand out side by side.
- **Follow references.** A good paper's reference list leads to older work; "Cited by" on
  Google Scholar leads to newer work.
- **Record what you find.** Every paper gets one row in `literature/matrix.md`. Papers you
  read properly or study in full also get their own note: copy `literature/_template.md`
  to a new file (for example `literature/livechess2fen-2020.md`) and fill it in.

## Optional background reading

Not needed by any step; useful for a fuller picture of earlier work:

- Danner & Kafafy 2015, *Visual Chess Recognition*
- Ding 2016, *ChessVision: Chess Board and Piece Recognition*
- Larregay et al. 2018, *Design and implementation of a computer vision system for an autonomous chess-playing robot*
- Orémuš, *Chess Position Recognition from a Photo* (master's thesis) — https://is.muni.cz/th/meean/Master_Thesis.pdf
- Chua, Le & Wong 2007, *Real-time tracking of board configuration and chess moves* — https://www.comp.nus.edu.sg/~cs4243/showcase/chess_vision/
- Bowers 2014, *Robot Arm, Chess Computer Vision* — http://danielbowers.com/robot-chess-computer-vision/
