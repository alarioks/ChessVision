# Experiment archive and cleanup — 2026-12-26

M1 is the archive host: `/home/samarpan/ChessVision` holds the working data,
and `/home/samarpan/chessvision-storage/dvc-store` holds DVC objects.
Code, DVC pointers, SHA-256 inventories and reports are versioned in Git.

## Verification

- Inventoried 34 Pi collections: 5,986 files, 7,899,618,657 logical bytes.
- Compared existing M1 copies with their sources; copied missing collections,
  checked SHA-256 inventories, and published through DVC.
- Restored **all 39 catalogued collections (6,010 files)** into a separate,
  newly initialized DVC workspace with an independent cache. Every restored
  collection matched its SHA-256 inventory. The final pass also included all
  newly archived material.
- Verified the four M4 raw collections against restored M1 copies. Also copied
  and verified all objects from the M4 DVC cache and former pilot store against
  the M1 object store before removing the local caches.
- Rehashed each Pi source immediately before deletion. The archive retains the
  exact recovery captures; they were not merged into the corrected 50-move run.

See [storage_verification.json](storage_verification.json) for collection paths,
counts, sizes and catalog hashes. These byte totals include duplicate copies;
they are not a measurement of deduplicated disk-space savings.

## Newly preserved material

- Step 5.10: `data/experiments/edge-band-20261224-194856` — 3,416 files, including
  frames, capture timing and session/cue metadata.
- Withdrawn move captures: `data/experiments/pi-archive-20261226-ChessVision-recovery`.
- Pi scratch replays and outputs: `data/experiments/pi-archive-20261226-cv510-X3PkYC`
  and `data/experiments/pi-archive-20261226-cv-next`.
- Loose session CSVs and the board-reconstruction diagram:
  `data/experiments/pi-loose-artifacts-20261226`.
- Camera diagnostic and calibration snapshot: `data/experiments/pi-archive-20261226-camera`.
- Tape recordings at their original Pi session paths, alongside their existing
  report-folder archives.

## Cleanup

Removed the verified Pi raw capture collections, withdrawn-capture folder and
scratch experiment folders. Kept `data/camera/intrinsics.json` on the Pi because
it is runtime calibration. Raw recordings are no longer retained in the M4
checkout: removed its four materialized DVC collections, DVC cache and pilot
object store (208,449,712 logical bytes across those copies).

Reports, plots, small score tables, source files, DVC pointers and inventories
remain on the editing/capture machines according to the repository convention.
The live inspection app continues to keep only transient frames in RAM; it does
not write recordings. The finished guided-capture service was stopped before
archiving so it could not modify the dataset.

To restore a collection **on M1**, from `~/ChessVision`:

```sh
python3 -m tools.storage fetch data/experiments/edge-band-20261224-194856
python3 -m tools.storage verify data/experiments/edge-band-20261224-194856
```

The earlier storage blocker in `live_integration.md` is resolved by this migration.
