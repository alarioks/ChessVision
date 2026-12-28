# Step 5 · Change-detection settings after fresh validation

| Setting | Provisional decision |
|---|---|
| Square region | Whole square. It ranked every true change above every untouched square in 49/49 comparisons without a rebuild. Centre managed 48/49 and base 47/49. |
| Adaptive threshold k | Keep 4 as the comparison baseline. Extra candidates remain common. |
| Motion threshold s and duration T | Keep 3 intensity levels and 0.5 s for waiting until motion settles. These values cannot establish that the squares are readable. |
| Edge threshold e and reference update | Keep 8 and 3 s for reproducing the baseline. No validated edge settings can declare the board clear. |
| Alignment | Prefer updated marker alignment on clear frames with all four markers. Treat missing markers as unknown geometry when no verified lock is available. The fixed-lock replay is a diagnostic baseline. |
| Lighting | Keep the global per-channel fit as a baseline for uniform changes. Shadows and gradients need further work. Empty-before-and-after is an offline benchmark until we can identify reliable controls at runtime. |

## Edge threshold check

This [sweep](edge_band_threshold_sweep.csv) reapplies thresholds to recorded
fixed-alignment scores and holds stillness and the reference fixed. The
original reference never updated. At 4, zero of the sampled hover and
fingertip frames passed, and the object still blocked all 180 frames.
The lowest score on a still frame with the harmless object was 25.09.
The highest score on a still hover frame was 6.60. A threshold high enough
to accept the object directly also accepts the stationary hand. This test
does not simulate reference updates at each threshold. The baseline never
recovered within the 18-second window. A lower threshold alone has no
demonstrated recovery benefit.

## Measurements supporting the decision

- In [5.7](change_still_live.md), whole-square corrected scoring produced
  1,479 false candidates under fixed alignment and 164 under updated alignment
  on the same 550 comparisons, before motion and hand checks.
- In [5.8](change_lighting.md), all nine sampled open-curtain frames passed the
  lighting check with 88 false candidates in total. Side lighting increased
  error after correction and all 21 sampled frames were rejected.
- In [5.9](change_moves.md), all 102 expected squares on the 49 ordinary
  comparisons exceeded the adaptive threshold before rejection with whole
  squares. The before-only lighting gate skipped 8 comparisons, dropping
  18 expected changes and leaving 123 extra candidates on accepted frames.
  Median, p95 and maximum candidate crops were 5, 10 and 15. The offline
  stable-empty fit skipped zero, produced 150 extras, and had candidate
  counts of 5, 9.6 and 13. Move 15 spans a rebuild and is reported separately.
- Prior Pi measurements were 21.98 ms median and 22.09 ms p95 for updated
  whole-square scoring in the 5.6 pair replay, and 0.916 ms median and
  0.973 ms p95 for the synthetic band-update benchmark. These separate
  measurements do not establish end-to-end timing on 5.9 or 5.10.

## Decision after Step 5.13

The [21 fresh trials](fresh_readability.md) rule out both checks for automatic
acceptance. The edge check passed 334 blocked frames. The fixed-position
check passed zero but rejected every completed move. Keep the settings above
in [config.py](../../chessvision/config.py) as comparison defaults. Retain
the band width of 5% of the board span, a quiet threshold of 3, maximum fit
error of 5 and maximum flagged control fraction of 0.20. These tests left
the edge reference frozen. Global lighting correction alone is insufficient.
Use guided Step 6 labels and require separate recognition and tracking tests
before permitting automatic updates.
