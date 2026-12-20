# Camera position and board locking

Physical measurements are pending. Use the measured board dimensions and king height. Keep the camera and board fixed through both positions and the still sequence at each angle.

## Pi measurements

From the project root, run the following commands. Each capture uses a new directory under `data/` and saves the original images, two overlays, two crop mosaics, the lock, the active lens profile, and the 50-frame comparison.

```sh
python -m tools.camera_setup data/setup/specs-overhead
python -m tools.camera_setup data/setup/specs-30deg
python -m tools.camera_setup data/setup/specs-45deg
```

For each angle, record the marker visibility count out of 50 and the number of valid consecutive pairs out of 49 from `comparison.json`. Differences are mean absolute changes in BGR intensity across the warped image. Compare the same pairs in both columns. If no valid pairs exist, repeat the capture. Inspect the overlays and mosaics for both chess positions.

| Position | Four markers / 50 | Pairs / 49 | Locked difference | Per-frame difference | Warp / pose error (px) | Measured / estimated height (mm) | Pieces clipped or obscured (starting / middlegame) |
|---|---|---|---|---|---|---|---|
| Overhead | pending | | | | | | |
| 30° | pending | | | | | | |
| 45° | pending | | | | | | |

## Bump check

With the last setup still in place, run `python -m tools.check_bump data/setup/specs-45deg/board.json`. Record still alarms, skipped checks and displacement after a measured 1 mm nudge. The targets are zero still alarms with all 600 checks observable and a detected nudge.

## Decision for recording

Pending physical evidence. Choose the angle(s) using marker visibility, crop fit and occluded squares. Record whether the locked warp reduced frame-to-frame differences.

## Conditional lens calibration

Print `charuco_a4_300dpi.png` on A4 at actual size and mount it flat. Seven squares should span 175 mm. If boxes miss pieces near the edges or errors stay well above 1 px, check the board measurements and marker placement, then test calibration. Use 15–25 distinct Pi images with the target tilted and distributed across the frame, keeping focus and resolution consistent with the board sessions.

```sh
python -m tools.calibrate_camera capture data/calibration/views
python -m tools.calibrate_camera fit data/calibration/views
```

The fit writes the active intrinsics on reaching RMS below 0.5 px. The original profile remains in each prior experiment folder. Repeat the three captures using new directory names and the same camera positions. Record how crop fit, pose error and height agreement changed before choosing a profile. If the specifications already meet the targets, record calibration as unnecessary.
