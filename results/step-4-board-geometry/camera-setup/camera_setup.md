# Camera position and board locking

Physical measurements recorded: 305 mm overall width and depth, 38 mm squares
(304 mm playing span), 80 mm king height and 30 mm markers. All four markers
were confirmed flat and level with the playing surface, with gaps of about
5 mm. The model uses 5 mm for both axes at all four corners.

**Decision:** [advance to Step 5.1](../README.md#field-decision-2026-12-23).
Use the measured dimensions, the specification lens profile and the high
view as a starting point for **square changes**. The original photos are
usable for this analysis. They do not certify every piece crop.

## Initial Pi measurements (historical)

From the project root, run the following commands. Each capture uses a new directory under `data/` and saves the original images, two overlays, two crop mosaics, the lock, the active lens profile, and the 50-frame comparison.

```sh
python -m tools.camera_setup data/setup/specs-overhead
python -m tools.camera_setup data/setup/specs-30deg
python -m tools.camera_setup data/setup/specs-45deg
```

For each angle, record the marker visibility count out of 50 and the number of valid consecutive pairs out of 49 from `comparison.json`. Differences are mean absolute changes in BGR intensity across the warped image. Compare the same pairs in both columns. If no valid pairs exist, repeat the capture. Inspect the overlays and mosaics for both chess positions.

| Position | Four markers / 50 | Pairs / 49 | Locked difference | Per-frame difference | Warp / pose error (px) | Measured / estimated height (mm) | Pieces clipped or obscured (starting / middlegame) |
|---|---|---|---|---|---|---|---|
| specs-30deg (original lock) | 49 | 48 | 1.519963 | 1.524954 | 12.392 / 17.269 | not recorded / 606 | Final crops: d8 crown touches top edge in both positions; e8 fits in starting position. |

Replaying this older lock with the measured layout gave 4.427 warped px,
6.258 camera px pose error and an estimated height of 426 mm. These are
not the newer `field-30deg` recording or the two single-photo results below.

## December 23 field captures

| Pi folder under `data/setup/` | Four markers / 50 | Valid pairs / 49 | Locked difference | Per-frame difference |
|---|---:|---:|---:|---:|
| field-30deg-20261223-184653 | 45 | 40 | 1.65442 | 1.65335 |
| field-45deg-20261223-185007 | 35 | 26 | 1.85360 | 2.04408 |
| field-overhead-20261223-191039 | 50 | 49 | 1.51063 | 1.51355 |

The earlier incomplete 30-degree attempt lacks comparison.json and is
excluded. The table preserves the original comparison.json values, not a
recalculation. The originals remain on the Pi. All three complete runs,
the three calibration sets, both empty-board runs and the e2-e4 pair are
verified in the M1 DVC store. The partial `field-30deg-20261223-184615`
and `drift-rigid-20261223-133740` attempts are catalogued as incomplete.

### Why the error did not go away

The three locks above still used the **old Pi geometry**. Replaying the
saved `board.json` median corners with 55 mm squares, 30 mm markers and
10 mm gaps reproduced all three errors. Changing the M4 configuration did
not change the Pi or rewrite existing locks. Below, only the target geometry
changes; the detected corners are identical. Each value is the mean distance
of 16 corners from the ideal drawing after fitting one perspective transform.

| Run | Original 55/10 | 38/10 | Measured 38/5 | 38/5 + trial lens correction |
|---|---:|---:|---:|---:|
| 30 degrees | 15.266 | 2.981 | 2.901 | 2.938 |
| 45 degrees | 15.493 | 3.092 | 2.940 | 3.061 |
| High (folder named overhead) | 15.286 | 2.761 | 2.647 | 2.826 |

Columns are square/gap in mm, errors in **warped pixels**. Mean across
the three locks fell from 15.348 to 2.829 (81.6%). At 100 px per 38 mm
square, 2.83 px is about 1.08 mm **on the drawing**. It does not mean
the board moved 1.08 mm or that each square is misplaced by that much.
King height affects 3D crops, not this fit.

One transform must fit all 16 corners. It cannot turn four independently
skewed or curved marker images into four perfect, parallel squares at once.
Accurate side lengths and gaps do not specify each corner exactly:

- After straightening, the apparent rotations of markers 0 and 1 were
  -2.95/+2.03, -3.55/+2.12 and -3.39/+1.67 degrees in the same run order.
  A 3 degree rotation alone moves the corner of a 30 mm marker about
  2.9 warped px. These angles describe the images, not measured paper angles.
- On the three starting photos the middle of marker 0's lower black edge
  bowed about 1.9, 1.8 and 1.9 **camera** px from the line through the two
  outer portions. This was measured from the grayscale white-to-black
  transition along normals to the edge, comparing the middle 40-60% with
  bands around 15% and 85%. The same opposing rotations persisted with
  no corner refinement and with contour refinement.
- Trying 4 or 6 mm instead of 5 mm changed each lock's mean error by
  at most 0.13 warped px. Using 305/8 mm per square changed it by less
  than 0.06 px. Neither explains the remaining error.

There is repeatable mismatch between the image and the ideal layout. These
photos cannot uniquely separate paper shape, placement, optical distortion
and systematic corner detection bias. They do not warrant changing the
measured dimensions to minimize a score.

### What the grid and crops actually show

Recomputed the pose and 96 x 128 crops from the same saved median corners
with the specification profile, 38 mm squares and 80 mm king. Heights and
tilts are estimates, not independent measurements. The last column counts
projected 3D volumes entirely within the source image (including the 10%
height allowance). It does not measure whether pieces obscure one another.

| Run | Tilt from vertical | Estimated height | Pose error, camera px | Volumes in frame |
|---|---:|---:|---:|---:|
| 30 degrees | 30.16 deg | 374 mm | 6.66 | 48/64 |
| 45 degrees | 45.34 deg | 386 mm | 3.52 | 64/64 |
| High | 26.31 deg | 412 mm | 6.08 | 53/64 |

The 30-degree starting photo cuts off the tops at d8 and e8. In the
high view e8 reaches beyond the frame and d8 is tight. No crop transform
can recover a missing top. The 45-degree view leaves room but has more
overlap between ranks and lost marker 0 in 15/50 stills and the middlegame
photo. Neither a true vertical view nor a fully verified recording setup
can be claimed. For future piece recordings, prefer the high view with
more space above rank 8. Check framing before collecting training data.

### Empty board and one labeled move

Empty-board runs under `data/experiments/`: `empty-board-20261223-182511`
averaged 2.58 warped px after correcting marker 3's orientation in software.
In `empty-board-20261223-182823`, marker 3 was physically corrected but marker
0 went undetected automatically. Manually assisted detection gave 2.84
warped px across 10 frames. Neither result is an automatic-detector pass.

To check the playing grid separately, start at the 49 expected internal
intersections in the red channel of the marker warp. Refine with
`cornerSubPix` (15 px radius), keeping alternating light/dark quadrants
with contrast above 22 levels at offsets of 13 px. Across 10 frames per
run, 38-41 and 40-41 crossings per frame passed. Their mean distances to
the grid were 3.10 and 2.99 warped px, respectively. This is a local
estimate on visible crossings, not independent ground truth for all 64
squares. Glare and the board fold complicate corner detection.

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

The current homography fit uses raw marker coordinates, so changing the
lens profile alone cannot change this metric. See the [lens trial](#conditional-lens-calibration)
for the separate test with undistorted coordinates.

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

Use the high view for the first replay. Compare a fixed warp with a refreshed
board-marker warp on the same images. No table marks or stationary
background are part of the design. The fixed-coordinate bump alarm is not a
move detector. See [drift and alignment results](../drift/drift-diagnosis.md).

The earlier `--table-roi` experiment measured a8 relative to tape. It was
a diagnostic only, not a required part of setup or game recording.

Mac replay using the ArUco centre and tape patch measured 0.18 px for the still pair and 2.80 px for the nudge pair. Repeating the nudge endpoint exercised the event latch. The two photos per pair do not measure a ten-minute live false-alarm rate or sensitivity to a measured 1 mm nudge.

## Conditional lens calibration

Three Pi calibration attempts yielded RMS errors of 0.676 px (25 usable
views), 0.699 px (24), and 0.674 px (25, live capture at the original board
focus). None passed the 0.5 px gate or improved the original board-photo
marker fit in an offline undistortion check. Keep the specification profile
provisionally. The third run is `data/calibration/live-20261223-173603`.

Refitting that third trial in memory gave 0.6742 camera px RMS. Applying
`undistortPoints` to the original `specs-30deg` marker detections changed
4.401 to 4.520 and 4.693 to 4.792 warped px. It also worsened all three
December 23 marker fits above. Focus settings were not identical across
the three angles. This result rejects the trial profile for this use, not
the possibility of distortion. The 0.5 px gate is a project target for
ChArUco camera calibration, not a square-alignment or motion threshold.

Historical procedure: print [the ChArUco sheet](../print-targets/charuco_a4_300dpi.png)
on A4 at actual size and mount it flat. Seven squares should span 175 mm.

```sh
python -m tools.calibrate_camera capture data/calibration/views
python -m tools.calibrate_camera fit data/calibration/views
```

The default fit writes the active intrinsics only on reaching RMS below
0.5 px. The original profile remains in each prior experiment folder. No
additional calibration run is required for the Step 5 replay.

### Replay provenance

OpenCV 5.1.0 on Pi; checkout observed during replay: `635e6e2` with local
camera/live-preview work. M4: `6262822`. These are replay revisions, not
proof of capture revisions. The measured M4 dimensions were applied in
memory on the Pi. The input PNGs, camera profiles, saved locks and Pi
checkout were not overwritten during replay. The Pi checkout was later
synced to the measured values (38 mm squares, 5 mm gaps, 80 mm king).
Recompute geometry from saved
corners or images rather than reusing a transform from an earlier layout.
