# Step 5.7 · Stationary-board replay

24 December 2026 · Four Step 4 clips · Raspberry Pi 5 and M1

**Whole-square scoring produced the fewest false candidates.** With
per-frame marker alignment and lighting correction, it flagged 52 of 11,200
square comparisons (0.46%). Those flags affected **33 of 175 frames
(18.9%)**. The same occupied square can trigger repeatedly, so the
frame count matters for recognition workload. A flag sends a square for
inspection. Move acceptance comes later.

![Histograms for all three regions and the e1 time series](change_still.png)

## Where the flags came from

Each clip provided 50 images. We used the first frame with all four markers
as the reference throughout each clip. Marker 0 was missing in all 21
skips. All 175 remaining comparisons passed the lighting check. The table
uses updated alignment, lighting correction and the whole square.

| Clip | Reference frame | Skips | Comparisons | Frames with flags | Square flags | 95th percentile score |
|---|---:|---:|---:|---:|---:|---:|
| Specs 30° | 01 | 1 | 48 | 0 | 0 | 4.68 |
| Field 30° | 00 | 5 | 44 | 32 | 51 | 5.39 |
| Field 45° | 04 | 15 | 34 | 1 | 1 | 3.91 |
| High view | 00 | 0 | 49 | 0 | 0 | 2.66 |

**Field 30° accounted for 51 of 52 flags.** They occurred on e1 (31),
e2 (18), c1 (1) and e5 (1). The remaining flag was f1 at 45°. Across
the four clips, 51 flags were on occupied squares. The empty-square noise
estimate therefore missed much of the variation on pieces.

In field 30°, e1 exceeded its threshold in every usable frame from 18 to
49. Compared with frame 00, frame 18 brightened by 4.30 BGR levels on
rank 1 and 0.04 on rank 8. Mean marker-corner displacement was 0.225
camera pixels. After the global correction, e1 still had a signed increase
of 6.41 levels and an absolute score of 7.09 against a threshold of 6.38.
The lighting fit error was only 1.09. A global fit can pass while a local
brightness change persists. The physical cause remains open.

## Matched comparisons

Every cell below gives **square flags / frames with at least one flag**.
Each column covers the same 175 frames. Fixed uses the reference transform.
Updated refits each frame. Median uses the coordinate-wise median of up to
five consecutive marker observations ending at the current frame, resetting
the history after a missing marker.

| Region | Lighting | Fixed | Updated | Median |
|---|---|---:|---:|---:|
| Whole | Raw | 46 / 28 | 57 / 29 | 58 / 31 |
| Whole | Corrected | 54 / 33 | 52 / 33 | 51 / 32 |
| Centre | Raw | 215 / 49 | 248 / 55 | 251 / 55 |
| Centre | Corrected | 246 / 48 | 274 / 57 | 275 / 57 |
| Base | Raw | 386 / 66 | 421 / 64 | 417 / 65 |
| Base | Corrected | 419 / 68 | 480 / 70 | 485 / 70 |

Lighting correction reduced the updated whole-square 95th percentile
from 4.38 to 4.14 levels. It also changed the adaptive threshold.
Applying each frame's raw threshold to its corrected scores gave **37
flags in 27 frames**. Recomputing the threshold on corrected empty squares
gave **52 in 33**. This accounts for the increase in affected frames even
as total flags fell from 57 to 52. The raw-threshold calculation is a
diagnostic comparison.

| Updated, corrected | Median score | 95th percentile | Maximum | Candidate count per frame, median / p95 / max |
|---|---:|---:|---:|---:|
| Whole | 2.32 | 4.14 | 7.64 | 0 / 2 / 3 |
| Centre | 2.25 | 5.14 | 13.40 | 0 / 6 / 7 |
| Base | 2.22 | 5.45 | 17.03 | 0 / 13 / 13 |

Use the high view and whole squares as the first comparison in the live
run. Keep all three regions for known moves. A quiet region can also miss
real changes. The clips have different positions and lighting, and adjacent
frames share the same reference. They cannot isolate the effect of camera
angle or establish move recall.

## Additional checks outside the totals

- **Two-minute endpoints.** On `tape-drift-20261222-183302`, the corrected
  whole-square 95th percentile fell from 5.59 with fixed alignment to 4.00
  with updated alignment. Neither endpoint comparison flagged a square.
  Only start and end images survive.
- **Deliberate nudge.** On `tape-nudge-20261222-183753`, the corresponding
  values were 18.38 and 5.17, with zero and one flags respectively. The
  fixed transform also raised the noise estimate. A small flag count alone
  cannot verify alignment. Both pairs used ranks 3–6 and a8 as empty.
- **Empty board.** For `empty-board-20261223-182511`, cycling marker 3's
  four corners forward one position corrected its known orientation error.
  The nine subsequent comparisons produced one whole-square flag with
  updated alignment and lighting correction. All ten images in
  `empty-board-20261223-182823` lacked automatic detection of marker 0.
- **Ten-minute evidence.** Rechecking the 600 recorded marker displacements
  gave a mean of 0.667 camera px in minute 1 and 1.869 in minute 10.
  The two 600-image wall runs each showed roughly 4.29 px of endpoint
  drift. These measurements explain why a continuous board recording still
  matters. Neither source provides per-square scores over ten minutes.
  [Marker data](../step-4-board-geometry/drift/stillness-20261222-181031.csv)
  · [Wall analysis](../step-4-board-geometry/drift/drift-diagnosis.md)

## Reproduction and checks

The [per-frame CSV](change_still.csv) contains one row per scored
combination, plus one row per reference or skipped image. Filter to one
alignment, region and lighting setting before counting frames. Scores
appear in a1–h8 order. Blank fit errors identify the raw comparison.
The histogram uses 0.25-level bins and a logarithmic count axis.

The positions were manually labelled from piece bases in the first
aligned view. Each string below lists **occupied files by rank, from
rank 8 to rank 1**. The other 32 squares supplied the lighting and noise
measurements. All 64 were scored. Each entry links to the catalog used
to verify the source PNGs.

| Clip | Occupied files by rank |
|---|---|
| [Specs 30°](../../storage/catalog/data/setup/specs-30deg.json) | `acdefh abcdeg cfh e be cfh acdeg acdefh` |
| [Field 30°](../../storage/catalog/data/setup/field-30deg-20261223-184653.json) | `acdegh abcdeh g f acfg acde abefh acegh` |
| [Field 45°](../../storage/catalog/data/setup/field-45deg-20261223-185007.json) | `abdefh abfgh ef bcd ce f abdfgh abcdefh` |
| [High view](../../storage/catalog/data/setup/field-overhead-20261223-191039.json) | `adefh abcefgh adh f e acfgh abdgh acdeh` |

Used the measured 38 mm squares, 30 mm markers and 5 mm gap. The regions
were the whole 100 × 100 crop, central 60 × 60 and centred disk of radius
25 px. Used the current BGR fit, threshold of median + 4 × 1.4826 × MAD,
maximum fit error 5 and maximum flagged empty fraction 20%. Each variant
estimated its own threshold. The stills lack capture timestamps, so the
replay used frame order and the recorded still condition. Motion duration,
hand clearance and live throughput require a separate recording.

The M1 and Pi reproduced all eight [Step 4 grayscale flag totals](../step-4-board-geometry/drift/drift-diagnosis.md#replay-with-the-measured-geometry).
Their Step 5 replay results matched exactly across 3,150 comparisons of
method and frame, including 201,600 scores. Both used NumPy 2.5.5 and
OpenCV 5.1.0. Local revision `533d0f5` plus the working copy of
[`change.py`](../../chessvision/change.py) with SHA-256
`12b92999b3026a949360c1f8eb535548ebdae94b4d35262d00ad40c7156cc450`.

**Pi 5 timing.** A separate single-pass replay with four OpenCV threads
reproduced every updated, corrected whole-square score and flag. Across
175 usable comparisons, median / p95 was 44.39 / 47.28 ms for marker
detection through cropping, 23.56 / 23.99 ms for correction through
candidate selection, and **68.09 / 70.77 ms** overall. Timing began with
decoded BGR frames and excluded camera capture, disk reads, recognition
and move tracking.
