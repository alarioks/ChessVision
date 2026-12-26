# Step 5.7 · Two-minute still-board recording

24 December 2026 · Raspberry Pi 5 · 35 mm squares

**Updated alignment and whole-square scoring produced 164 false candidates
in 48 of 550 comparisons** with lighting correction enabled. All 164 were
on occupied squares. Each flag identifies a square for further inspection.
There were no moves in the recording.

![Score distributions and false candidates over time](change_still_live.png)

## Results

Each cell shows **square flags / frames with flags** before the motion
and hand checks. Each setting covers the same 35,200 square comparisons.

| Region | Lighting | Fixed lock | Updated | Filtered |
|---|---|---:|---:|---:|
| Whole | Raw | 584 / 344 | 116 / 29 | 104 / 29 |
| Whole | Corrected | 1,479 / 506 | 164 / 48 | 158 / 46 |
| Centre | Raw | 11,826 / 550 | 3,804 / 542 | 3,789 / 543 |
| Centre | Corrected | 13,033 / 550 | 6,664 / 550 | 6,657 / 550 |
| Base | Raw | 9,893 / 550 | 2,764 / 547 | 2,740 / 547 |
| Base | Corrected | 11,995 / 550 | 4,323 / 549 | 4,330 / 549 |

**The empty-square threshold underestimated variation on pieces.**
With updated alignment and correction, median whole-square scores were
1.68 on empty squares and 1.90 on occupied ones. For centre crops those
medians were 1.41 and 1.81. The median threshold fell from 2.21 for whole
squares to 1.86 for centres. The centre crop triggered on b7 in 548 of 550
comparisons.

**Most flags came early.** With updated, corrected whole squares, 105 of
164 flags occurred in the first 10 s (25 of 48 comparisons). The remaining
502 comparisons produced 59 flags across 23 frames. The early cause is
unresolved. Keep the early frames in the results and test a longer settling
period in a separate run.

**Lighting correction had mixed effects.** With updated alignment it
lowered the whole-square 95th percentile from 2.107 to 2.045 levels.
Applying the raw thresholds to the corrected scores still yielded 163
flags, close to 164 after recomputing them. The corrected frames all passed
the lighting check. Step 5.8 should compare controlled lighting changes
before selecting a correction policy.

**Marker filtering reduced the worst spike.** The maximum corrected
whole-square score was 6.36 with updated alignment and 2.90 with filtering.
Frames 35 and 204 had the largest mean corner shifts and together produced
seven flags with updated alignment and zero with filtering. The total
difference was small. Test the filter during real moves and disturbances
before choosing a default.

**After the gates**, 533 comparisons were clear. No arm was detected.
Corrected whole-square scoring with updated alignment produced 148 flags
on 46 of those frames (8.6%). The Pi and M1 agreed on every primary score,
lighting decision and flag. The [per-frame CSV](change_still_live.csv)
includes all 64 primary scores, candidate squares, timing and gate results.

## Capture

The starting position stayed in place throughout each run. The Pi acquired
a fresh 30-frame lock each time. All four board markers were detected
in every lock frame and in every saved PNG. The measured camera tilt was
16.2° from vertical. The playing area spanned 280 mm with 30 mm markers,
a 4 mm gap and a 65 mm king. The outer board dimension was unspecified.

| Recording | Requested duration | Saved frames | PNG data | Median sensor interval | Longest interval |
|---|---:|---:|---:|---:|---:|
| [Short check](../../storage/catalog/data/experiments/still-check-35mm-20261224-1458.json), every fifth read | 10 s | 23 | 119 MB | 441 ms | 504 ms |
| [Main run](../../storage/catalog/data/experiments/still-35mm-20261224-1459.json), every read | 120 s | 551 | 2.85 GB | 190 ms | 1,585 ms |

The main run saved 4.59 frames/s on average. Sensor timestamps increased
throughout and spanned 119.857 s. Four intervals exceeded the 0.5 s
continuity limit, ending at frames 218, 377, 516 and 535. Their durations
were approximately 1.58, 1.58, 0.82 and 1.14 s. The stillness detector
restarts its quiet period after each gap. Every saved frame can still
be compared with the initial position.

The first, middle and last board views show a blue cast. The recorded
main-run settings were 62,768 µs exposure, analogue gain 4.0 and colour
gains 1.28 and 3.20. The cause of the cast is unverified. Check a neutral
surface and the camera colour settings before comparing lighting conditions.

## Method

Use frame 0 as the reference throughout. Ranks 3–6 supply the 32 empty
squares. Compare all 64 aligned crops before applying the motion or
hand gate. Fixed uses the saved 30-frame lock. Updated fits all 16 marker
corners per image. Filtered takes a trailing median of up to five sets of
marker corners before fitting. Each method also aligns its own reference.

Lighting correction uses the centre medians of empty squares per BGR
channel. Flag a square above the empty-square median plus four times the
scaled median absolute deviation. Recompute this threshold separately
for each region and correction setting. Settings are provisional.
The [earlier replay](change_still.md) uses a different board, position,
camera setup and lighting. Keep the two experiments separate.

The Pi replay used OpenCV with four threads. The median time from decoded
image to the list of whole-square candidates was **71.57 ms** and p95 was
**74.02 ms**, including marker detection and updated alignment. Disk reads,
camera acquisition, stillness, hand checks and move inference are excluded.
The M1 transfer was running during this measurement.

Both machines used NumPy 2.5.5 and OpenCV 5.1.0. The capture checkout
was based on `533d0f5` with local changes. SHA-256 prefixes for the
recorder, camera module, configuration and scoring module were
`c61bd38f2a38`, `0730e453d93c`, `a2c235673ab7` and `12b92999b302`,
respectively. The catalog links identify the exact recordings and settings.
