# Step 5.9 · Saved e2–e4 replay

![Before, after and corrected difference down the e-file](change_e2e4.png)

Read left to right for before, after and absolute BGR difference averaged
across channels, amplified 4× and clipped for display. Rows run from e5 at
the top through e4, e3 and e2. The projected pawn top crosses the e4/e5
boundary. The bottom fifth of e5 accounts for 56% of its corrected difference.
The dark patch extending into e3 is consistent with a cast shadow.

## Repeat the grayscale baseline from the Mac

This uses a temporary copy of the 38 mm board configuration. The current
35 mm configuration stays in place.

```sh
ssh cv-m1 'bash -s' <<'REPLAY'
set -e
cd ~/ChessVision
pair="$PWD/data/experiments/move-e2-e4-20261223-191925"
tmp=$(mktemp -d)
git archive 533d0f5 chessvision tools | tar -x -C "$tmp"
cd "$tmp"
~/Desktop/Programming/ChessVision/.venv/bin/python -m tools.compare_change_alignment "$pair/before.png" "$pair/after.png" --threshold 5 --expected e2 e4
REPLAY
```

Updated alignment at threshold 5 found e2 (21.03), e4 (23.39) and e5
(5.97). Fixed alignment also flagged those three squares.

## Step 5 colour comparison

[All 384 scores](change_e2e4.csv) cover two lighting fits, three regions and
64 squares. Use per-frame alignment and k = 4. Both runs estimate noise on
the 32 initially empty squares. Fit once on those squares and once on the
31 that remained empty. The second fit uses the known move for evaluation.
Mean absolute centre-median residual on those 31 fell from 0.706 to 0.670,
and median from 0.597 to 0.591. Both fits were usable and passed the lighting
check in each region. All six comparisons found both true changes and one
extra square.

| Region, 31-square fit | e2 | e4 | Strongest untouched | Separation |
|---|---:|---:|---|---:|
| Whole | 20.17 | 22.34 | e5, 6.63 | 13.54 |
| Centre | 37.43 | 33.95 | e3, 5.57 | 28.38 |
| Base | 41.76 | 39.94 | e3, 6.29 | 33.65 |

Separation is the smaller true score minus the largest untouched score.
Repeat on labelled moves before choosing a region or threshold.
