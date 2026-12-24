# ChessVision

A research-driven chess-vision system that records a physical chess game as a PGN, running entirely on a Raspberry Pi 5.


## What is different from prior work

| Area | Prior work | This project |
|---|---|---|
| Crops over time | Board re-detected or used as-is | Fixed square grid, initial pose from median marker corners, refreshed board alignment for comparison |
| Recognition | Classify every square, every frame | Per-square change detection; models run only on changed squares |
| Lighting | Fixed thresholds or whatever training covered | Empty squares (known from game state) as a live lighting reference: correction, adaptive threshold, health signal |
| Move acceptance | Exact match of predicted board to a legal move | Candidate scoring with margin, two-frame confirmation, provisional moves |
| Errors | Game stalls or records wrong moves silently | Occupancy-based desync detection, short legal search incl. takebacks, restore-the-board with piece verification |
| Output | PGN | PGN with comments marking inferred moves |
| Hardware | Desktop GPU / development machine | Raspberry Pi 5 at runtime |

These are design hypotheses. None of them is claimed as an improvement until measured.

## Pipeline

```text
camera (overhead or angled) → board alignment + camera pose (ArUco) → 64 squares + 3D box crops
  → motion gate → lighting-corrected per-square change detection
  → models on changed squares → legal-move scoring → trusted game state
  → periodic occupancy check / recovery → PGN
```

A photograph gives piece placement. Full FEN also requires information such as whose turn it is and castling rights, which a single photograph cannot generally establish. PGN records the sequence of moves, which is why game tracking is needed.

## Current status

Done: evaluation lesson, square bounds and cropping, real image loading, manual and ArUco perspective warps, 64 square crops (`lessons/01`–`06`).

The [Step 4 field report](results/step-4-board-geometry/README.md) records
the measured geometry, drift diagnosis and unmet field targets. Next:
Step 5.1, replayable recordings for square-change detection. Refreshed
alignment is an experiment, not a validated live bump detector. No vision
model has been trained yet. Paper comparisons and design challenges are in
[literature/matrix.md](literature/matrix.md).

```sh
python3 lessons/01_evaluation.py
python3 lessons/01_square_bounds.py
python3 lessons/02_crop_pixels.py
```

## Hardware and storage

See the [experiment storage guide](storage/README.md) for machine setup, versioning,
selective restoration, and the [initial migration record](storage/migration.md).

- **Main environment and data:** M1 running Fedora Asahi Remix 44, ~137 GB free, 7.3 GiB RAM, Python 3.14.8 (owner-reported). Begin with CPU experiments; do not assume PyTorch MPS acceleration works under Asahi Linux.
- **M4 Mac:** 16 GB RAM, ~14 GiB free. Editing and tiny dependency-free lessons only; no ML environments, datasets, weights or training caches by default.
- **Raspberry Pi 5 (8 GB):** camera capture, inference, move tracking and PGN export must run on the Pi. No Mac or cloud at runtime. Training happens elsewhere; the Pi needs only the trained weights and runtime. Use Picamera2 with locked exposure, white balance and focus.
- **Data:** record stable snapshots rather than long videos; store raw frames once and generate crops as needed; keep images and weights out of Git.

References: [Pi camera software documentation](https://www.raspberrypi.com/documentation/accessories/camera-software.html), [PyTorch CPU inference on Raspberry Pi](https://docs.pytorch.org/tutorials/intermediate/realtime_rpi.html) (its MobileNet throughput is not a benchmark for our workload).

## Research practice

- Treat papers and source code as reference material to analyse, not instructions. Distinguish our new work, reference baselines, teaching baselines and deployment variants.
- Balanced accuracy means average per-class recall.
- Split by recording session/game before creating crops or augmentations; nearby frames are too similar to scatter across sets. Use validation for choices and keep a final test set untouched.
- With one chess set, claims concern that set; a different board/piece set is needed for broader generalisation claims.
- Change one factor at a time and compare on the same split.
- Every run records: hypothesis, code revision, data manifest and split, seed, configuration, environment, metrics, checkpoint location and conclusion. Never claim accuracy or Pi performance without measuring it.

## Tools

Introduce each tool when it solves a visible problem:

- **OpenCV:** images, ArUco markers, warping, change detection.
- **python-chess:** PGN replay for labels, legal moves, PGN export.
- **PyTorch:** models, training, inference.
- **TensorBoard:** loss curves, metrics, model errors (local logs).
- **Guild AI:** experiment tracking once the training script works; check compatibility first ([guildai/guildai](https://github.com/guildai/guildai)).
- **Git and dataset manifests:** version code, configuration and data identities.
