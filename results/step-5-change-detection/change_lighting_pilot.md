# Step 5.8 · Lighting pilot on saved frames

24 December 2026 · M1 replay of the [35 mm still board](change_still_live.md)

Uniform dimming was reversible in this simulation. A single correction could
not recover a board lit differently on opposite sides. The lighting check
rejected every simulated gradient and shadow frame. Physical tests remain open.

![Raw and corrected differences across three regions](change_lighting_pilot.png)

## White marker check

For each detected marker, straighten its image to 120 × 120 pixels and sample
the white code cells at least five pixels inside their edges. Take the median
of each RGB channel within each marker, then across the four markers.

The first frame measured RGB (178, 248, 255). Across 10 sampled frames
spanning the recording, the median marker blue/red ratio ranged from 1.42
to 1.45. The short check also measured 1.43. In the first main frame,
the median fraction of sampled pixels at maximum blue was 66%.
This confirms a persistent cast in the files. The earlier board's white
cells were heavily clipped too, so they cannot establish a neutral baseline.
The cause remains unknown. Comparing frames against an already blue reference
cannot recover clipped detail or calibrate absolute colour.

[Per-marker measurements and frame IDs](change_lighting_cast.csv)

## Simulated changes

Use frame 0 as reference. Sample frames 50 through 550 every 25 frames.
Estimate alignment separately for each frame. Apply the same multiplier to
all channels after warping, rounding to the nearest 8-bit value. Coordinates
start at the top left of the 800 × 800 playing area.

- Control keeps the recorded pixels.
- Uniform dimming multiplies by 0.75.
- Side gradient increases linearly from 0.60 on the left to 1.00 on the right.
- Local shadow subtracts a Gaussian from unity, with peak 0.40 at (200, 205)
  and standard deviation 105 pixels on each axis.

The starting position stays unchanged, so all 32 squares on ranks 3–6
are empty in both images. Use these for the per-channel fit and adaptive
threshold. Each row averages 21 × 64 square scores before rejection.
The last two columns use the whole square.

| Condition | Whole raw → corrected | Centre | Base | Whole flags raw → corrected | Accepted frames |
|---|---:|---:|---:|---:|---:|
| Control | 1.83 → 1.79 | 1.65 → 1.62 | 1.62 → 1.59 | 0 → 2 | 21/21 |
| Uniform dimming | 30.34 → 1.83 | 29.72 → 1.66 | 29.53 → 1.63 | 0 → 2 | 21/21 |
| Side gradient | 23.96 → 14.32 | 23.53 → 14.13 | 23.35 → 14.13 | 0 → 0 | 0/21 |
| Local shadow | 5.66 → 6.93 | 5.05 → 6.55 | 4.74 → 6.38 | 383 → 188 | 0/21 |

A broad shift can raise the adaptive threshold enough to hide large errors.
That explains why zero flags alone cannot establish good alignment or lighting.
With a local shadow, applying the same adjustment everywhere increased average
error even as flag counts fell. Keep the rejection check for the live tests.
These frames contain no moves and cannot measure move recall.

[Per-frame scores, flags and acceptance](change_lighting_pilot.csv)

## Next recording

Keep the starting position and four markers visible. Check colour and clipping
before locking the camera. Record a baseline, toggle the lamp, then restore
it. Repeat separately for curtains, a partial shadow and a low side lamp.
