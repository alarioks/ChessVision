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

## Remote rollout pending

The M4 has a dedicated chessvision-infra tmux workspace with M4, M1, Pi and
transfers windows. The M1 and Pi windows are local shells until login succeeds.
The M4 key is generated and cv-pi uses the previously known address.
The Pi hostname failed DNS resolution twice and the M1 login is unknown.
No remote inventory, authorization, migration or independent backup has been verified.

On connection, compare the Pi's 75 mm crop setting and experimental bump threshold
with the M4 source. Preserve local edits, including the separate table-relative
experiment. Reconcile these on a separate commit before syncing machines.
Inventory the Pi's original 50-frame runs, settings, calibration and session files
before importing. Keep local views and raw runs under distinct collection IDs.
Verify the M1 copy from a clean checkout, interrupted-transfer recovery,
duplicate ingestion, a disposable model rollout and rollback before retiring sources.
