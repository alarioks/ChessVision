# Camera position and board locking

Physical measurements recorded: 305 mm overall width and depth, 38 mm squares
(304 mm playing span), 80 mm king height and 30 mm markers. All four markers
were confirmed flat and level with the playing surface, with gaps of about
5 mm. The model uses 5 mm for both axes at all four corners.

Keep the camera and board fixed through both positions and the still sequence at each angle.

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
| 30° (approximate) | 49 | 48 | 1.519963 | 1.524954 | pending | | Final crops: d8 crown touches top edge in both positions; e8 fits in starting position. |
| 45° | pending | | | | | | |

## December 23 field captures

| Pi folder under `data/setup/` | Four markers / 50 | Valid pairs / 49 | Locked difference | Per-frame difference |
|---|---:|---:|---:|---:|
| field-30deg-20261223-184653 | 45 | 40 | 1.65442 | 1.65335 |
| field-45deg-20261223-185007 | 35 | 26 | 1.85360 | 2.04408 |
| field-overhead-20261223-191039 | 50 | 49 | 1.51063 | 1.51355 |

The earlier 30-degree attempt lacks comparison.json and is excluded.
Overhead had the best marker visibility in these runs. Final angle selection
still needs crop inspection and any measured heights. The new raw captures
remain on the Pi pending DVC publication.

Empty-board runs under `data/experiments/`: `empty-board-20261223-182511`
averaged 2.58 warped px after correcting marker 3's orientation in software.
In `empty-board-20261223-182823`, marker 3 was physically corrected but marker
0 went undetected automatically. Manually assisted detection gave 2.84
warped px across 10 frames. Neither result is an automatic-detector pass.

The `move-e2-e4-20261223-191925` pair flagged e2 and e4 under both fixed and
updated alignment at a threshold of 5 intensity levels. Both also flagged
e5 incorrectly. This is one labeled move, not a threshold validation.

## Phone-photo grid checks (Step 4.7)

Replayed the same three originals in `data/phone_tests` using `detect_markers`
and `compute_homography`. Each value averages the 16 marker-corner errors
in warped pixels (100 px per square). The existing grid images predate this replay.

| View | Original geometry | Measured geometry |
|---|---:|---:|
| Overhead | 12.491 | 4.156 |
| 30° (approximate) | 12.699 | 4.066 |
| 45° (approximate) | 12.659 | 4.129 |
| Mean | 12.616 | 4.117 |

Changing the square size from 55 to 38 mm and the uniform marker gap from
10 to 5 mm reduced mean error by 67.4%. Marker sides remained 30 mm.
The grid spans 304 mm (8 x 38), distinct from the 305 mm overall board.
The 80 mm king height affects crops, not this calculation.

The residual exceeds the 1 px target. The phone photos cannot establish
a Pi lens error; the separate Pi replay follows.

## Pi photo replay: measured geometry

The M4 read the original Pi photos from `data/setup/specs-30deg/` over SSH
and ran `detect_markers` and `compute_homography` on each image separately.
The replay used 38 mm squares, 30 mm markers and an assumed uniform 5 mm gap.
These are single-image fits, not the original multi-frame lock or pose errors.

| Photo | Markers detected | Mean corner error (warped px) |
|---|---:|---:|
| starting.png | 4/4 | 4.401 |
| middlegame.png | 4/4 | 4.693 |
| Mean | | 4.547 |

Both exceed the 1 warped px target. Similar errors on phone and Pi photos
are consistent with a shared geometry discrepancy but do not establish its
cause. The reported gaps are approximate and the replay assumes the original
marker placement matched the measurements.

Next: test Pi lens distortion with ChArUco. The current homography fit uses
raw marker coordinates, so changing the lens profile alone cannot change this
metric. Compare raw and undistorted corner fits on these same images, and
assess pose and crop containment separately.

## Bump check

Pi session `20261222-1714` (estimated tilt 41.60 degrees, lock jitter 0.111 camera px, alarm threshold 1 camera px): all 600 still checks raised alarms; 0 skipped. After an unmeasured nudge, `moved=True` with mean displacement 9.842 camera px from the saved lock. The still test failed. The output did not record pre-nudge displacement magnitudes, so the change attributable to the nudge is unknown. Sensitivity to a 1 mm shift remains unverified.

Pi session `20261222-1731`: a separate one-frame startup check measured 0.325 camera px against a 1.000 px threshold. In the subsequent ten-minute run, all 352 observable still checks raised alarms and 248 checks were skipped. The post-nudge frame lacked at least one required marker (`moved=False`, displacement `None`), so the nudge outcome was unobservable. Neither run met the stillness target.

Follow-up visibility check: marker 0 was detected in 6/20 frames with the a8 rook in place and 20/20 after removing it. Markers 1-3 were each detected in 20/20 during the first sample.

With the rook off, session `20261222-1756` had 0.230 camera px lock jitter and a 1.000 camera px alarm threshold. A separate 20-second still check produced 20 alarms and zero skips. Mean corner displacement from the saved lock rose from 1.049 px at 1 s to 1.738 px at 20 s. The cause of the drift is unresolved.

A paired-reference check found a 2.685 camera px offset between the saved lock and a fresh median reference. At four successive checks about 5 s apart, mean displacements (saved / fresh, camera px) were 2.767 / 0.274, 2.683 / 0.282, 2.635 / 0.350, and 2.564 / 0.411. The same frames exceeded the 1 px threshold against the saved lock and stayed below it against the fresh reference. The source of the offset and ten-minute stability with a fresh reference remain unverified.

With the camera kept open and the a8 rook removed, the mean corner displacement from a fresh median reference was 0.239 camera px before the nudge and 3.036 camera px afterward. At the 1.000 px threshold the alarm changed from false to true. The physical nudge was unmeasured. This short trial leaves ten-minute stillness and sensitivity to a measured 1 mm shift unverified.

Continuous-camera stillness test (`data/sessions/stillness-20261222-181031.csv` on the Pi): with the a8 rook off, all 30 reference frames and all 600 checks had all four markers. At a fixed 1.000 camera px threshold, 539/600 still checks raised alarms (89.8%). There were 5 alarms in minute 1, 54 in minute 2, and 60 in each remaining minute. Keeping the camera open did not resolve the persistent displacement. Its physical cause is undetermined.

Two-minute still run (`marker-drift-20261222-182343.csv`): all four markers were visible in 120/120 checks. Averaging the four logged mean corner distances gave 3 alarms above 1 px; the maximum was 1.114 px at 30 s. Across frames, the per-frame mean translation accounted for 87.1% of the summed squared marker-centre displacement. This describes common motion in the image; the physical cause remains unresolved.

Table-reference comparison (`tape-drift-20261222-183302`, two frames 120 s apart): subpixel correlation of grayscale patches gave start-to-end shifts (right, down) of (-0.18, +0.66) camera px for the tape and (-0.28, +0.60) for the a8 marker. Their relative displacement was about 0.12 px. Smaller patches and reversing the match gave similar estimates. The table and nearby board marker shared most of their observed shift; these endpoints do not identify the cause or capture motion between frames.

Deliberate unmeasured nudge (`tape-nudge-20261222-183753`): matched patches shifted (-0.38, +0.27) camera px for the table tape and (-3.02, -0.82) for a8 (right, down). Subtracting the tape shift gave a relative displacement of 2.85 px, compared with 0.12 px for the still pair. Smaller patches and reverse matching agreed. This comparison covers one still pair and one nudge of unknown physical size.

Fresh ten-minute trial at the experimental 2.500 camera px threshold, with the camera kept open: 298 alarms, 0 skipped, 600 checked. Peak still displacement was 4.105 px. The unmeasured nudge registered 10.479 px and triggered an alarm. The stillness target failed on fresh data despite zero alarms when replaying the earlier still recording at 2.5 px.

## Decision for recording

Use the tested 30° setup and specification lens profile as the provisional recording baseline. Its locked and per-frame still differences were nearly identical. A normal a8 rook can obscure marker 0. The original crop test used a 75 mm estimate and barely contained the d8 crown. Crop fit with the measured 80 mm height, overhead and 45° full crop comparisons, and the final lens decision remain open.

The optional field command `python -m tools.check_bump --table-roi 474 572 75 62` uses the tape coordinates from the saved 2304 x 1296 view. After reframing, choose a fresh patch entirely on the tape. The command requires visible marker 0 at startup. It measures local movement at a8 relative to the tape, skips missing observations, and latches one event after three consecutive shifts above 1 px. This local measurement may miss a rotation about a8; absolute camera alignment is a separate check.

Mac replay using the ArUco centre and tape patch measured 0.18 px for the still pair and 2.80 px for the nudge pair. Repeating the nudge endpoint exercised the event latch. The two photos per pair do not measure a ten-minute live false-alarm rate or sensitivity to a measured 1 mm nudge.

## Conditional lens calibration

Three Pi calibration attempts yielded RMS errors of 0.676 px (25 usable
views), 0.699 px (24), and 0.674 px (25, live capture at the original board
focus). None passed the 0.5 px gate or improved the original board-photo
marker fit in an offline undistortion check. Keep the specification profile
provisionally. The third run is `data/calibration/live-20261223-173603`.

Print [the ChArUco sheet](../print-targets/charuco_a4_300dpi.png) on A4 at actual size and mount it flat. Seven squares should span 175 mm. If boxes miss pieces near the edges or errors stay well above 1 px, check the board measurements and marker placement, then test calibration. Use 15–25 distinct Pi images with the target tilted and distributed across the frame, keeping focus and resolution consistent with the board sessions.

```sh
python -m tools.calibrate_camera capture data/calibration/views
python -m tools.calibrate_camera fit data/calibration/views
```

The fit writes the active intrinsics on reaching RMS below 0.5 px. The original profile remains in each prior experiment folder. Repeat the three captures using new directory names and the same camera positions. Record how crop fit, pose error and height agreement changed before choosing a profile. If the specifications already meet the targets, record calibration as unnecessary.
