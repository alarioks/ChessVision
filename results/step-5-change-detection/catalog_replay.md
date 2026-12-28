# Replaying archived experiments through the M1 catalog

27 December 2026 · Raspberry Pi 5 analysis · M1 Asahi storage

The catalog replay reproduced the earlier whole-square counts for four
stationary positions and all 49 ordinary guided moves. These are checks
against the same recordings and labels. They do not establish performance
on new games or complete the Step 5.13 physical trials.

## Reproduction

Open **Experiments → Supporting data** and choose each stationary clip.
Run **Reanalyze** with the full range, **Per frame** alignment, **Whole
square** and the prefilled reference. The original 38 mm setup, 30 mm
markers and 5 mm gap are used for these clips. The reference and frames
with missing markers are excluded from comparisons. The reference column
below uses the one-based number shown in the browser.

| Clip | Reference | Missing markers | Usable comparisons | Frames with flags | Square flags |
|---|---:|---:|---:|---:|---:|
| Specifications · 30° | 2 | 1 | 48 | 0 | 0 |
| Field · 30° | 1 | 5 | 44 | 32 | 51 |
| Field · 45° | 5 | 15 | 34 | 1 | 1 |
| Field · overhead | 1 | 0 | 49 | 0 | 0 |
| Total | | 21 | 175 | 33 | 52 |

The [original stationary study](change_still.md) records the occupied
squares used to derive each clip’s empty controls. The [wall drift
check](../step-4-board-geometry/drift/catalog_replay.md) uses a different
method because the wall has no board markers.

Open **Experiments → 50 guided moves → Reanalyze**. Choose moves 1–50,
**Per frame** and **Whole square**. The reference is the preceding active
position, using only squares empty both before and after each move. The
initial frame and 50 active frames came from the guided record. Withdrawn
takes were omitted. Move 15 spans the physical rebuild and was kept separate.
The lighting fit passed on all 49 ordinary comparisons. All expected changes
were flagged in 49, and 5 had exactly the expected set. This matches the
stable-control comparison in [the guided study](change_moves.md). The
separate e2–e4 pair flagged e2, e4 and e5.

## Storage and interruption checks

The verification used separate working directories and a separate DVC
remote. No test recording was added to the research collection.

- A 64-frame synthetic capture was reviewed, analyzed, published, checked
  with a fresh DVC restore and replayed. Results from all four tools and
  labels matched row for row. The same check passed after removing the Pi
  copy and setting the M1 working directory aside to exercise DVC recovery.
- Browsing loaded descriptors before any result body. A selected CSV or
  report loaded independently of the recording. A shared connection with
  bounded transfers passed 15 catalog refreshes during a large-frame replay.
- Disconnecting the M1 worker after 53 processed frames stopped the job.
  The previous reports remained visible on reconnection, with no partial
  version or image files left on the Pi. Stopping a replay in the browser
  and starting a new six-frame selection also succeeded.
