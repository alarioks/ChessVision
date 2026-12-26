# Step 5.13 · Board-area readability replay

On the saved 5.10 footage, the board-area check reduced false clears from
173 to 0 across 210 frames in three visually obstructed intervals. Both
checks missed 192 of 574 frames labelled readable. The new check still
blocked after the hand left the rim object.

## Method

I reviewed timestamped images to select readable and obstructed intervals.
The corner-rest pose and the shadow interval remain uncertain. Frames
outside the selected intervals are unlabelled. These are window labels
from sampled visual review. The frames are correlated observations from
one recording.

Compare the existing fixed-alignment stillness and edge-band gate with
the same stillness decision followed by a board-area check. Warp the
playing area to 256 × 256 grayscale, and estimate a single gain and offset
from median intensities of the two colours of known empty squares. Measure
the mean absolute difference for each of the 64 squares against the
hands-clear reference near 2 s. Use the highest square score to decide.
The cutoff is the maximum during the 2–7 s baseline plus 3 intensity
levels, giving 5.20. The 3-level margin is a provisional choice. The
reference and alignment stay fixed for this experiment.

| Interval | Truth | Frames | Edge gate clear | Board check clear |
|---|---|---:|---:|---:|
| Baseline | Readable | 50 | 50 | 50 |
| Centre hover | Obstructed | 70 | 33 | 0 |
| After centre hover | Readable | 106 | 101 | 101 |
| Spare piece on rim | Readable | 90 | 90 | 90 |
| Box alongside board | Readable | 109 | 109 | 109 |
| Fingertips over upper-left squares | Obstructed | 80 | 80 | 0 |
| Fingertips over top edge | Obstructed | 60 | 60 | 0 |
| After fingertips | Readable | 32 | 32 | 32 |
| Box on rim after withdrawal | Readable | 187 | 0 | 0 |

Both checks first returned clear about 0.54 s after the first visually
confirmed readable frame following the centre hover. Both were already
clear at the first confirmed frame after the top-edge fingertips. The
edge gate had also accepted every sampled frame during that fingertip
hold. Neither recovered in the roughly 19 s observed after the final
object placement. The prototype's maximum square difference stayed near
30 levels in that window. Timing is relative to inspected frames and
does not establish the exact withdrawal time.

The additional check took 1.28 ms median and 2.00 ms p95 on the Pi during
replay. This excludes image decoding, marker detection, stillness and
capture. Both checks blocked throughout the shadow interval. Recovery
under lighting and rim changes remains unresolved.

## Next test

This prototype measures board agreement with a fixed position. A correctly
played move can also exceed the cutoff. Before using this approach during
play, test whether the differences are explained by a legal move and
whether the required squares are visible. Include clean moves, a paused
hand, a shadow and a rim object in fresh recordings. Keep the current
production code and settings until the comparison supports a change.

[Window labels](readability_windows.csv) · [Per-frame scores](readability_scores.csv) · [Replay script](readability_replay.py)
