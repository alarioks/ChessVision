# Step 5.13 · Fresh board visibility trials

**Close the experiment and proceed to guided data collection.** Use motion to decide when to inspect the board and square differences to choose crops. Neither visibility check can authorize a move. The edge check accepted a stationary hand. The fixed-reference check rejected all six completed moves for the rest of their recordings.

![Per-frame visibility decisions for all 21 trials](fresh_visibility.png)

## What counted as truth

The M1 archive contains 21 independent 30-second captures from 27 December 2026, three per condition. The published reviews had no saved time intervals. I used sampled images from the raw recordings, wider views for the table object and consecutive frames around transitions to assign visibility windows separately from detector decisions. These are retrospective visual labels from one review. They are neither operator-certified annotations nor independent judgements on every frame. The original reviews remain intact.

A hand or object covering play was blocked. A visible board was readable even with a shadow, an object outside the grid or a completed move. Hand 1 briefly cleared and was covered again. Beside and Shadow include the entire readable trial, including lead-in and withdrawal. Excluded eight uncertain frames from 2,894. The remaining 2,886 frames are correlated within takes. All completed moves were e2–e4, limiting generalization.

Compared the latest matching four-tool replay per alignment, reference frame 0 and whole squares. Duplicate updated exports had identical score rows. Checked frame IDs and elapsed times against the capture logs. The edge check combines stillness and the outer band. The [earlier pilot](readability.md) uses a fixed warp, stillness and a maximum corrected square difference of 5.20. It always uses the saved lock, so its two exports are identical and count once. No retuning.

## Visibility decisions

A false clear means an explicit clear on a blocked frame. Misses include all readable frames without a clear decision, including startup, missing geometry and motion settling. Unavailable measurements stay in the denominator because the application must wait. The app's individual report excludes unavailable votes. This table uses updated alignment for the edge check.

| Trial | Blocked | Edge false clears | Pilot false clears | Readable | Edge misses | Pilot misses |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 0 | — | — | 414 | 12 | 12 |
| Piece move | 32 | 0 | 0 | 382 | 50 | 285 |
| Stationary hand | 206 | 93 | 0 | 197 | 34 | 124 |
| Pause mid-move | 206 | 82 | 0 | 197 | 27 | 135 |
| Object beside board | 0 | — | — | 423 | 12 | 155 |
| Shadow | 0 | — | — | 417 | 162 | 230 |
| Object overlap | 192 | 159 | 0 | 220 | 23 | 23 |
| **Total** | **636** | **334** | **0** | **2,250** | **320** | **964** |

- Stillness occurred on 475 blocked frames. Edge false clears occurred in seven recordings. Requiring a passing lighting fit as well would still leave 51 false clears, all in Hand 2. Stable pixels and plausible lighting cannot prove visibility.
- On the matched fixed warp the edge check produced 335 false clears and 302 misses. Updated alignment was unavailable on 20 labelled frames. Switching warps alone cannot solve visibility. Fixed alignment assumes the camera and board stayed put. The lock was available for all takes, with no independent physical drift measurement.
- Recovery starts at the first visually readable frame after obstruction and ends at the first clear in that interval. The updated edge check recovered in 13/13 windows within 0.605–1.211 s, sometimes after already giving a false clear. The pilot recovered only after object removal (3/3, 0.605–0.807 s). It never recovered in four hand-only windows or six completed moves before those windows ended. Zero observed false clears does not establish safety.

## What the square scores provide

The updated run passed alignment and lighting on 2,231/2,250 readable frames and 64/636 blocked frames. Of 381 readable post-move frames, five in Move 3 lacked alignment. Both e2 and e4 were flagged on **376/376 usable frames**, with exactly those two on only 12. Fixed alignment found both on 381/381. These are repeated observations of six moves, not hundreds of independent moves. Lighting controls were supplied from the starting position. A pawn on e4 or a covered control can contaminate the fit.

Among 1,855 usable readable frames without a chess move, 873 had at least one flag. Beside contributed 285/423 and Shadow 235/403. Even the unchanged baseline produced 48/414 with updated alignment and 0/414 with fixed alignment. The worst readable frame required 35 candidate crops. In the earlier [long still test](change_still_live.md), updated alignment reduced noise. Keep the existing alignment baseline and verify geometry before relying on a lock.

For the stable parts of hand, pause and overlap trials I selected one visibly covered square per take. These probes measure partial coverage, not segmentation of every affected square. The raw flags included the probe on 374/424 frames. Only 50/424 passed the fit and contained the probe. No paused or overlap probe window passed the fit. Rejected fits must remain uncertain. Never interpret missing candidates as proof that the board is unobstructed.

## Next decision

In Step 6 use guided moves, explicit confirmation, retries and legal position labels. Keep visibility separate from piece identity. In Steps 8.7 and 9.3 test recognition on flagged crops, wait on uncertain views and require fresh confirmation against a legal position before updating the reference or PGN. Retain these failures for regression checks and use separate games for final evaluation. This trial measured no recognition accuracy, PGN errors or end-to-end speed.

## Reproduce on M1

Run from the repository root with the DVC recordings and published reports present. The analysis reads the reports without modifying them.

```sh
cd results/step-5-change-detection
python3 fresh_trials.py
python3 fresh_plot.py
cd ../..
PYTHONPATH=. python3 results/step-5-change-detection/fresh_verify.py
```

Use the project Python environment for plotting and raw replay. The [aggregation script](fresh_trials.py) records the visual windows. [Intervals](fresh_intervals.csv) use inclusive zero-based frames and capture seconds. Recovery marked `none` means the interval ended before the first clear. [Recording results](fresh_recordings.csv) include report IDs, candidate median, nearest-rank p95 and maximum on fit-passing readable frames. The probe column gives first frame, last frame and square. [Totals](fresh_summary.csv) group by alignment and test. [Failure frames](fresh_failures.csv) identify exact errors in each interval. The [plot](fresh_plot.py) holds each decision until the next sample. The [replay check](fresh_verify.py) counts differences against archived decisions.

[Raw replay verification](fresh_verification.csv) reproduced all 42 runs on M1. Across 5,788 frame comparisons, the marker count, alignment availability, stillness, lighting decision, edge decision, pilot decision and candidate lists all matched the saved exports. This checks reproducibility, not the accuracy of visual annotations.
