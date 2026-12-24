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

**No table marks.** A camera shift and a board slide can give the same
relative view. For recording, the question is whether we can still compare
the same squares, not which object moved. A large perspective change can
invalidate piece crops even if the board did not slide. Do not use the old
absolute bump alarm as a move trigger.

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

An additional check tracked independent features on the left, middle and
right of the image. A pure translation would give the same shift everywhere.
The left and right instead moved by different amounts, and the rotation
accumulated over several minutes:

| Run | Left / middle / right, vertical shift at 599 s (camera px) | Rotation at 60 / 300 / 599 s (deg) |
|---|---:|---:|
| Makeshift | +6.20 / +3.60 / +1.71 | -0.021 / -0.094 / -0.158 |
| Rigid | -2.79 / -4.30 / -6.87 | -0.025 / -0.098 / -0.187 |

This second fit uses a different feature sample from the whole-image fit.
Track from frame 0 every 10 frames plus frame 599 with pyramidal
Lucas-Kanade, 41 x 41 window, two pyramid levels above the original.
Keep successful tracks with forward/backward error under 0.3 px. Report
median regional shifts and fit a common rotation, translation and scale
with RANSAC (0.6 px). The wall has no board markers. **The image moves
even without ArUco.** The fixed lock interprets that slow movement as a
new alarm every second it remains over the threshold. We cannot identify
the physical source from image motion alone.

For example, [Handel's camera warm-up study](https://www.jstage.jst.go.jp/article/ipsjtcva/1/0/1_0_12/_article/-char/en)
measured image shifts related to thermal expansion in other cameras.
That makes warm-up plausible, not a diagnosis of this Pi. Slow support
movement also remains possible. Neither explanation requires a chess move.

### Replay with the measured geometry

These counts supersede the original replay below for the current 38 mm
square, 30 mm marker and 5 mm gap. Use the [geometry audit](../camera-setup/camera_setup.md#why-the-error-did-not-go-away)
for the difference between a fit to the ideal marker layout and movement
from one frame to the next.

OpenCV 5.1.0. Warp grayscale frames to the same grid. Flag a square if
the mean absolute intensity difference is at least 5 levels, not 5 px.
For each 50-frame clip, compare every later usable frame to the **first
usable still**, not the preceding frame. Fixed uses the reference transform
for both; updated refits the candidate using board markers only. Count
missing markers as skips and report total square flags, not alarm events.

| Still input | Comparisons | Skips | Fixed flags | Updated flags |
|---|---:|---:|---:|---:|
| Tape-drift pair (no tape used for alignment) | 1 | 0 | 6 | 0 |
| Tape-nudge pair, no piece changes | 1 | 0 | 59 | 3 |
| specs-30deg | 48 | 1 | 133 | 0 |
| field-30deg | 44 | 5 | 177 | 174 |
| field-45deg | 34 | 15 | 0 | 8 |
| field-overhead | 49 | 0 | 0 | 0 |

For the high view, the **absolute** fit to ideal marker corners was
2.657 warped px on average (standard deviation 0.005 across 50 frames).
The **relative** distance between corresponding aligned marker corners
and the first frame averaged just 0.056 warped px across 49 comparisons.
The same markers contribute to fitting and measuring alignment, so this
is repeatability, not independent grid accuracy. A constant bias can be
large compared with its frame-to-frame change.

Updated alignment is not always quieter. At 30 degrees, still_18 versus
still_00 brightened rank 1 by 4.76 levels on average but rank 8 by only
0.16. The aligned a1 score was 6.05, mostly a signed increase of 5.78.
Geometry cannot fix a brightness change. At 45 degrees, updating added
eight flags over four comparisons. All 20 skips across those two clips
were missing ID 0. Evaluate lighting and alignment confidence in Step 5.

In the only labeled move pair, `move-e2-e4-20261223-191925`, updated
alignment scored e2 = 21.04, e4 = 23.39 and e5 = 5.97. Both approaches
found the two expected squares but also flagged e5. Do not set the final
threshold from one move. A large nudge still produced false flags, so
test recovery against the last accepted position separately.

### Original square-change replay (55 mm squares, 10 mm gap)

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

To repeat the real pairs from the project root with the tape pairs present
and the **current** config, expect the measured-geometry counts above:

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

## Scope of the physical bump experiment

The background test above helped diagnose shared movement. It is not a
deployment requirement: a tournament table need not have a static textured
background. Without an independent reference we cannot attribute motion to
one object, but we can still check whether the board is usable in the image.

PiCamera starts with continuous focus for two seconds, then requests manual
focus, exposure and white balance. camera.json stores requested settings, not
continuous sensor observations. The wall runs also include per-frame
`camera.csv` logs. There are no temperature or support-motion measurements.
An offset across camera restarts is possible, but the continuous run rules
out restarts as the sole cause. No production settings changed.
