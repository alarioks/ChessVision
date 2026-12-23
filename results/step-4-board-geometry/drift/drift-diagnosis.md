# Step 4: why the bump alarm fired on a still board

Analysis: 2026-12-23. Board recordings: 2026-12-22. Wall recordings: 2026-12-23.

## Decision for Step 5: align before comparing squares

Close the search for a physical cause for now. Treat camera movement as an
operating condition. Keep a fixed **square grid**, not fixed **camera pixels**.
Use the current four board markers to map each usable frame onto that grid.
This is the baseline for the next experiments, not a deployed detector.

1. Keep the last accepted clear position as the reference. Align each new
   observation independently from the board markers, not from the pieces.
2. If markers are missing, alignment is inconsistent, the image is blurred,
   or a hand obscures the board, wait. Do not count a skip as an unchanged
   position. Keep the reference through the hand movement.
3. After the board is clear and steady, compare corresponding aligned squares
   against the last accepted position. Confirm a consistent change across
   multiple clear frames before treating it as a move candidate.
4. After a large or persistent geometry change, pause and re-establish the
   pose and piece crops. Reconcile with the last accepted position before
   replacing it. Do not turn a camera displacement into a move or reset away
   a move that happened during the interruption.

**Different question:** to tell whether the board slid relative to the table,
use the off-board reference experiment below. That is not required to align
the board for move detection. A camera shift can invalidate crops even if the
board did not slide. Do not use the old absolute bump alarm as a move trigger.

### What the wall recordings established

Both runs had 600 images over about 10 minutes. Tracking image features from
frame zero and fitting translation, rotation and uniform scale yielded these
endpoint shifts at image center (positive x right, y down):

| Pi folder under data/experiments | dx, dy (camera px) | Rotation (image coordinates) | Scale change |
|---|---:|---:|---:|
| drift-makeshift-20261223-125528 | -1.35, +4.07 | -0.1612 deg | -0.0345% |
| drift-rigid-20261223-133754 | +0.85, -4.20 | -0.1911 deg | +0.1791% |

Both endpoint magnitudes were about 4.29 px, not a maximum or a threshold.
Lens position, exposure and gain were constant within each run but differed
between runs. Location and support changed together. One run per setup at
one sample per second cannot establish vibration as the cause or measure
fast vibration. No further wall run is required for the alignment decision.

### Square-change replay

OpenCV 5.1.0. Compare a transform from the reference image alone with a fresh
four-marker transform for each image. Score each square by mean absolute
grayscale difference over its 100 by 100 warped pixels. A flag means score
at least 5 intensity levels, **not** 5 pixels of movement. No pieces changed
squares in these tests. Counts are square flags, not chess moves.

| Input | Fixed | Updated |
|---|---:|---:|
| Real tape-drift start/end | 6 | 0 |
| Real tape-nudge before/after | 60 | 4 |
| Real specs-30deg, 48 comparisons x 64 squares | 140 | 0 |
| Simulated makeshift endpoint on tape-drift start | 62 | 0 |
| Simulated floor endpoint on tape-drift start | 59 | 0 |

On Pi, still_00 lacked marker 0. Use still_01 as reference and compare each
of still_02 through still_49 to it. Fixed alignment flagged at least one
square in 42/48 comparisons; updated in 0/48. Mean scores were 3.144 and
2.299 respectively. At threshold 4, updated alignment still flagged 59
squares; at 6 both methods flagged none in this clip. Do not choose a
threshold on still frames alone. The comparisons share one reference.

The two simulated rows use a grayscale copy of the real start image,
rotated and scaled about image center, then translated using the wall
endpoint fits above (OpenCV getRotationMatrix2D takes the opposite angle
sign, then warpAffine with linear interpolation). They test geometric
shifts only, not blur, parallax or actual moves.

From the project root with the tape pairs present:

```sh
.venv/bin/python -m tools.compare_change_alignment
dir=results/step-4-board-geometry/tape-nudge-20261222-183753
.venv/bin/python -m tools.compare_change_alignment "$dir/before.png" "$dir/after.png" --threshold 5 --expected
```

Next: record labeled moves and no-move disturbances in Step 5. Compare both
methods on identical inputs. Count missed changed squares, extra flags,
skips and time to recover. The remaining four nudge flags are a reason to
test a re-lock policy. Neither move recall nor the Step 4 measured 1 mm
bump criterion has been demonstrated.

## Finding

The alarm measures movement in the camera image, not movement relative to the
table. In the still image pair, even the wall, floor and tape moved in the image.
ArUco errors alone cannot explain this. The evidence does not identify the
physical source (stand, lens, or another change in camera geometry), nor do
we have the frames needed to attribute every ten-minute alarm to one cause.

In chessvision/board.py, lock takes median marker corners over a short burst.
check_bump detects four markers again, measures the distance from each of the
16 original corners, and averages those distances. A uniform two-pixel shift
is scored as two pixels even if the board stayed fixed to the table.
Every check above the limit counts again. A missing marker skips the check.
The 13 px warp-fitting error is not an input to this calculation.

## Evidence

The original stillness-20261222-181031.csv contains 600 measurements. Mean
displacement was 0.667 px in minute 1, 1.693 in minute 6 and 1.869 in minute
10. Minutes 6-8 each had a standard deviation below 0.02 px around a persistent
offset. A fixed reference explains repeated alarms without repeated bumps.
539 checks exceeded 1 px with the camera open continuously. Raising the limit
to 2.5 would have suppressed all of them, but a separate fresh run at that
limit logged 298 alarms and peaked at 4.105 px. Neither reopening the camera
nor missed detections are necessary for this failure.

In tape-drift-20261222-183302/start.png versus end.png, independently tracked
features moved down by a median 0.66 px on the tape, 0.59 on the board,
0.67 on the floor and 0.84 on the wall. The right table region shifted about
0.41 px right and 0.39 down. A single translation is only an approximation.

## Offline test of a correction

Predict where stationary marker corners should appear from motion of the
surroundings alone. Then measure distances from the predictions instead of
the original pixel coordinates. No marker motion is used to fit the correction.

Mean of 16 corner distances in camera pixels, relative to first usable image:

| Input | Raw | Affine correction | Projective correction |
|---|---:|---:|---:|
| tape-drift start to end (120 s) | 0.653 | 0.219 | 0.184 |
| tape-nudge-20261222-183753 before to after | 6.068 | 6.432 | 6.464 |
| data/setup/specs-30deg, median of 48 comparisons | 0.687 | 0.281 | 0.284 |
| Same 48 comparisons, maximum | 0.737 | 0.358 | 0.421 |

The nudge was unmeasured. Its four corners moved differently, so these
all-marker numbers are not the earlier marker-0-only table result. The short
still examples were already below 1 px; this is evidence of reduced error,
not proof of fewer false alarms in the long trial.

Method: OpenCV 4.11 on Mac for pairs, 5.1 on Pi for the 50 saved PNGs.
Read color, convert BGR to gray, detect with chessvision.board.detect_markers.
Pi still_00 lacked ID 0; use still_01 as fixed reference for still_02 through
still_49. Mask out the convex hull of the 16 reference corners plus a 120 px
margin (erode the allowed mask with a 241 by 241 square). Use goodFeaturesToTrack
outside it (1400 maximum, quality 0.002, spacing 22, block size 9). Track
directly from reference to each target with pyramidal Lucas-Kanade (31 by 31,
max level 2); keep successful tracks both ways with round-trip error below
0.1 px. Fit estimateAffine2D or findHomography with RANSAC threshold 0.35 px.
Transform reference corners and average residual lengths. A separate manual
background mask and grayscale PNG decode gave 0.174 still and 6.495 nudge
with projective correction. These are exploratory settings, not validated limits.

## Separate follow-up: physical bump detection

1. Keep the initial lock. Use several stationary textured table areas around
   the board, not pieces, markers, hands or a moving background. Start with
   an affine fit (shift, rotation, scale and shear). It did well across both
   setups without the extra freedom of a projective fit.
2. Reject poorly distributed, inconsistent or missing tracks as unobservable.
   If the camera view changes materially, request a new geometry lock even if
   the board did not move on the table. Correcting an alarm does not fix crops.
3. Measure residual movement at all four markers. Require several consecutive
   valid readings over a tested limit and latch one event until re-lock.
   Debouncing alone cannot remove sustained drift. Don't continually move the
   baseline: that can hide a real slow slide.
4. Record a fresh 600-second still trial and measured 1 mm translations in
   several directions plus a rotation. Save synchronized raw and corrected
   distances, background fit quality, skips, representative frames and actual
   per-frame camera metadata. Target zero still alarms with all 600 checks
   observable and detection of measured nudges. Validate on a separate run.

PiCamera starts with continuous focus for two seconds, then requests manual
focus, exposure and white balance. camera.json stores requested settings, not
continuous sensor observations. To isolate the physical cause, compare a rigid
support with the original stand using the same fixed focus, framing and warm-up;
then vary focus startup only. Log lens position and temperature if available.
An offset across camera restarts is possible, but the continuous run rules out
restarts as the sole cause. Further cause isolation is optional, not a gate
for Step 5. No production settings changed in this investigation.
