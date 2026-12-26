# Step 5.8 · Physical lighting changes

24 December 2026 · Raspberry Pi 5 capture · M1 replay · 35 mm squares

**Lighting correction reduced average error in three of four selected windows and increased it under side lighting.
A lower score did not ensure a reliable move candidate.** Every accepted
whole-square frame in the partial-shadow and open-curtain windows still
flagged at least one unchanged square.

![Raw and corrected scores by region](change_lighting_regions.png)

## What the lighting check let through

Each row uses the indicated seconds within one run. Scores are means over
all 64 whole squares before rejection, in 8-bit channel levels. The last
two columns count flags on frames accepted by the lighting check. Each
square can contribute one flag per frame.

| Condition | Seconds | Raw → corrected | Accepted | Empty flags | Occupied flags |
|---|---:|---:|---:|---:|---:|
| Lamp off | 19–33 | 19.00 → 13.86 | 0/19 | 0 | 0 |
| Partial shadow | 17–31 | 14.39 → 7.52 | 13/16 | 9 | 167 |
| Curtain open | 34–42 | 30.83 → 9.85 | 9/9 | 6 | 82 |
| Lamp on Black’s side | 16–37 | 18.53 → 21.12 | 0/21 | 0 | 0 |

![Whole-square scores and flags across all frames](change_lighting.png)

- **Lamp off.** The average fit error was 8.19, above the limit of 5.
  Zero raw flags concealed a large change across the board. After the lamp
  returned, all 25 comparisons from 39 s onward passed, with 723 corrected
  flags versus 197 raw. Of the corrected flags, 670 were on pieces.
- **Partial shadow.** The fit uses the median residual on empty squares.
  A local shadow can leave enough of them unaffected to pass. The late
  window remained different from the initial view. Treat it as a recovery
  attempt, without assuming the original lighting was restored.
- **Curtain open.** The average difference fell by 68%. Around 6.7% of the
  playing area's individual channel samples reached 255. Correction cannot
  recover texture lost to clipping. All nine comparisons passed with 88 flags.
- **Black-side lamp.** The pieces cast long shadows across adjacent squares.
  A single gain and offset per channel cannot model the shape of each shadow.

## Method and limits

All four markers were detected on all 289 frames. Mean corner displacement
from the reference stayed below 0.83 camera pixels in every frame.
Four separate recordings kept the pieces in their starting position.
PiCamera locked exposure, gain, white balance and focus separately for each
run. Compare each frame to that run's first frame after independently
aligning from the four markers. Ranks 3–6 stayed empty in both images.
Fit lighting there and score whole squares, central 60 × 60 crops and
radius-25 disks. Recalculate the adaptive threshold for each score set.
Apply the existing lighting check to corrected scores. The flags precede
motion checks and chess rules. No moves were attempted.

The analysis windows were selected after inspecting the brightness trace
and action timing. Transitions remain in the timelines and frame files.
The four runs are single examples. Keep thresholds provisional and test
real moves in Step 5.9 before tuning. Check occupied-square errors separately.

## Data

[Window summary for all regions](change_lighting_summary.csv) · [Earlier simulation](change_lighting_pilot.md) · [Pre-lock camera check](change_lighting_camera.csv)

The camera check sampled white marker cells using the pilot method.
Median RGB at 2 seconds was (148, 224.5, 255) and at 10 seconds was
(149.5, 225, 255), before locking. The cast persisted after lock. Its
cause is unresolved.

- [lamp-35mm-20261224-160716](../../storage/catalog/data/experiments/lamp-35mm-20261224-160716.json) · [Frame scores](lamp-35mm-20261224-160716.csv) · [Corrected square scores](lamp-35mm-20261224-160716-squares.csv)
- [shadow-35mm-20261224-160821](../../storage/catalog/data/experiments/shadow-35mm-20261224-160821.json) · [Frame scores](shadow-35mm-20261224-160821.csv) · [Corrected square scores](shadow-35mm-20261224-160821-squares.csv)
- [curtain-35mm-20261224-160958](../../storage/catalog/data/experiments/curtain-35mm-20261224-160958.json) · [Frame scores](curtain-35mm-20261224-160958.csv) · [Corrected square scores](curtain-35mm-20261224-160958-squares.csv)
- [side-35mm-20261224-161115](../../storage/catalog/data/experiments/side-35mm-20261224-161115.json) · [Frame scores](side-35mm-20261224-161115.csv) · [Corrected square scores](side-35mm-20261224-161115-squares.csv)
