# Physical pilot v1

M1 DVC release `data/releases/physical-pilot-v1`. Both physical replays of train_01 are separate sessions in the same training group.

| Split | Games | Sessions | Photos | Square labels | Daylight | Side lamp | Room |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Training | 4 | 5 | 300 | 19,200 | 102 | 71 | 127 |
| Validation | 2 | 2 | 106 | 6,784 | 44 | 62 | 0 |

**Files.** The release contains manifest.csv (one row per accepted photo), split.json (immutable sample assignments), sources.json (session DVC versions, input hashes, withdrawn decisions and exclusions), and release.json (class order, counts and file hashes). Original photos remain in their source DVC collections. The manifest records each photo’s SHA-256, PGN position, 64 class labels in a1–h8 order, acquisition metadata and per-frame geometry reference. Visibility is unannotated. The [release summary](physical-pilot-v1.json) and [sample assignments](split.json) are also in Git.

**Checks.** Matched seven source inventories against their verified archive records, decoded 406 images, checked capture dimensions against the applicable lock and compared the frame journal with the CSV. Found 406 distinct image hashes. Excluded 15 withdrawn decisions from active samples. No skipped plies or explicit photo exclusions. Independently replayed the seven PGNs and verified every FEN and all 25,984 serialized square labels. All 13 classes occur in each split. The starting board is the only shared piece placement between training and validation. The pilot uses one fixed camera position and one chess set. Room light occurs only in training. Final evaluation games are deferred.

**Visual spot check.** Inspected eight labeled tile views per session (56 views total). Used the middle ply, or the final ply for the session with a relock. Compared a1, e1, a2, d4, e5, h7, e8 and the move destination against their labels. Occupancy and side were consistent in this sample. Shadows, perspective and partial views of taller pieces limit identification in individual flat crops. This sample does not independently certify the physical piece type on every square. Labels throughout the release derive from PGN and operator confirmation.

**Restore.** Pushed the four release files to the M1 DVC remote. Pulled the release and all seven source pointers into an empty workspace with its own cache. All 471 restored files matched the original inventories by size and SHA-256. The DVC directory ID is `13bb5656b033f924861a81efe3c07b80.dir`.

From the repository root on M1:

```sh
dvc pull -r m1 data/releases/physical-pilot-v1.dvc
```

To restore the photos, pull each source pointer listed by path in sources.json (append `.dvc`). To reproduce the manifest, run `python -m tools.build_manifest NEW_DIRECTORY SESSION_ID ...` with the seven source keys, using the committed builder and original source snapshots.
