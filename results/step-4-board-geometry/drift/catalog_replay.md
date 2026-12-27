# Wall drift replay through the M1 catalog

27 December 2026 · Raspberry Pi 5 analysis · M1 Asahi storage

The two ten-minute wall recordings contain no board markers. Use
**Experiments**, choose a complete mount recording and select
**Reanalyze**. Enter 600 for the first and last frames and 1 for the
reference. The Pi requests only the two endpoint images from M1.

| Collection | Displacement at the image centre |
|---|---:|
| `drift-makeshift-20261223-125528` | 4.328 px |
| `drift-rigid-20261223-133754` | 4.325 px |

The earlier [drift diagnosis](drift-diagnosis.md) measured about 4.29 px
on each recording. The replay selected up to 400 corners at a 0.01 quality
level with a 12 px minimum spacing. Pyramidal Lucas–Kanade used a 41 × 41
window and two levels above the original. Successful tracks with round-trip
error below 0.3 px supplied a translation, rotation and uniform scale fit
with a 0.6 px RANSAC threshold.

The small differences are consistent with using a different feature sample.
These endpoint checks do not measure peak drift or identify its physical
cause. The three-image incomplete recording was excluded.
