# Step 4.15 migration log

## M4 local pilot

2026-12-22. Git base 2ff7cc0, pilot commit cc510f8. The M4 had 85 GiB free.
DVC 3.67.1 with SSH support runs under isolated Python 3.12.13.
All 17 files below passed SHA-256 checks against the catalog at import.

| Collection | Files | Source |
|---|---:|---|
| phone_tests | 3 | Phone photos imported via M4 |
| specs-30deg | 10 | Selected Pi diagnostic images, overlays and mosaics |
| tape-drift-20261222-183302 | 2 | Pi still pair |
| tape-nudge-20261222-183753 | 2 | Pi nudge pair |

Original content totals 69,482,320 bytes. The DVC cache and local pilot each
reported about 66 MiB. Both live on the M4 volume and share its failure risk.
The pilot remote is local to this clone at .storage/pilot. Keep this directory.
Capture revisions for historical data remain unknown. Tape timestamps come from
the Pi folder names. Git holds inventories and pointers, with local settings excluded.

DVC reported the cache and pilot in sync. A separate temporary clone of cc510f8
retrieved the tape-drift directory by ID. Both hashes matched. The phone tests
and tape-nudge directory remained absent. The restored Git tree was clean.

## Home network rollout

The M4 has a dedicated chessvision-infra tmux workspace with M4, M1, Pi and
transfers windows. Existing ULM sessions enabled key authorization. The new M1 and
Pi windows attach to remote chessvision sessions. On Pi use ~/.local/bin/tmux.
M1 runs DVC 3.67.1 from ~/ChessVision, separate from its older Desktop checkout.
Initial free space was 117 GiB on M1 and 41 GiB on Pi.

Catalog commit 980a7f9 is on all three hosts. The M1 store contains 11 collections,
101 file entries, 365,437,484 logical bytes. Pi phone and tape pairs matched the
Mac copies. M1 legacy photos are preserved separately. At migration time, the Pi's 75 mm
and 2.5 px settings are archived as a patch in data/experiments/pi-field-20261222.
This snapshot reflects migration time. The settings varied during the experiments.
The Pi field settings and Mac's experimental table-relative bump code are now
committed on infra/data-versioning; neither bump threshold is validated for use.

A clean Mac clone fetched only session 20261222-1756 from M1 and verified both hashes.
Reimporting the 66-file run verified it in place. A simulated partial file resumed
successfully on the M1 home volume. Two example ONNX files exercised Pi release
switching and rollback; the disposable release tree was moved to temporary storage.
Independent backup remains pending. Keep original copies.
