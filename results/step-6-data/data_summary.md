# Step 6 pilot data summary · 2026-12-29

The frozen physical pilot contains seven separate plays of six games. Both plays of `train_01` are in training. The Wölflein/Chesscog source retains its author-provided train, validation and test partitions. A **crop count** below means one possible square crop per labelled frame (64 each), not a stored image file. Deterministic crops are built on demand; only two sample crops are currently cached on M1.

| Source and set | Frames | Labelled square crops |
| --- | ---: | ---: |
| Physical training | 300 | 19,200 |
| Physical validation | 106 | 6,784 |
| Synthetic training | 4,400 | 281,600 |
| Synthetic validation | 146 | 9,344 |
| Synthetic author test | 342 | 21,888 |
| Total unique source frames | 5,294 | 338,816 |

The combined release refers to those same 5,294 source frames and does not duplicate images. Its training set has 4,700 frames, validation 252 and author test 342. Physical final evaluation games have **not** been collected; no physical test frame is in training or validation.

## Camera and lighting coverage

| Source, camera and light | Training frames / crops | Validation frames / crops | Test frames / crops |
| --- | ---: | ---: | ---: |
| Physical, fixed camera, daylight | 102 / 6,528 | 44 / 2,816 | 0 |
| Physical, fixed camera, side lamp | 71 / 4,544 | 62 / 3,968 | 0 |
| Physical, fixed camera, room light | 127 / 8,128 | 0 | 0 |
| Synthetic, generated camera poses, light unlabelled | 4,400 / 281,600 | 146 / 9,344 | 342 / 21,888 |

The physical pilot uses one camera position and one chess set. The 4,888 synthetic images each carry a camera location; all 4,888 locations are distinct. Their recorded angles span 45°–59° (15 integer angles, about 294–347 images per angle). The synthetic source has no per-image lighting condition, so it cannot be counted by daylight, lamp or room light. Room light has no physical validation sample. The planned dim light, extra camera positions and unseen chess sets remain coverage gaps.

## Storage snapshot

On M1, `df -h` reported 177 GiB total, 96 GiB used and 81 GiB available on `/home`. The DVC remote occupied about 29 GiB; the current source working trees occupied about 7.0 GiB for synthetic data and 409 MiB for sessions. Release folders occupied 6.4 MiB, and the bounded crop cache 32 KiB. DVC cache and worktrees can share objects, so these `du` figures should not be summed as unique storage.

The Pi reported 58 GiB total, 18 GiB used and 38 GiB available; its `data/` tree occupied 3.0 GiB at this snapshot. The M4's project `data/` tree held 324 KiB of metadata and no raw JPEG or PNG dataset files. Raw source images and versioned release objects remain on M1 DVC.

## Release record

The split and DVC release pointers are committed in Git: `physical-pilot-v1`, `real-only-v1`, `chesscog-only-v1` and `real-chesscog-v1`. Each M1 release has a manifest, split assignments, source IDs and hashes. Isolated DVC restores verified the three source selection releases. The physical pilot independently replayed every accepted PGN position and checked all 25,984 square labels against it; this is a label generation check, not a substitute for the visual audit below.

## Physical visual and sync audit

[The 50 selected frame IDs, FENs and image hashes](visual_audit_50.csv) include all seven starts, all 14 castling frames, all three en passant frames, all three promotions and 23 ordinary positions. The camera board and the recorded position were compared side by side for every selected frame. No visible mismatch was found in this sample. Piece shape, shadow and perspective can still make a particular class hard to distinguish in a single image.

The refreshed `check_session.py` run covered all 406 accepted physical frames across all seven sessions. It found no missing expected move square, skipped position, missing photo or uncertain board geometry. It retained 368 extra changed-square findings and one uncertain lighting fit as **detector diagnostics**, plus seven reminders that the starting board was checked during capture. Those diagnostics do not by themselves indicate a wrong label. The 50-frame visual audit includes every starting position. No issue requiring a sync review remained. This does not certify the 356 frames outside the visual sample against physical ground truth.

| Session suffix | Frames checked | Extra-square diagnostics | Lighting diagnostics | Sync-review blockers |
| --- | ---: | ---: | ---: | ---: |
| `c25580cc` | 51 | 48 | 0 | 0 |
| `ca5dbcfb` | 51 | 49 | 1 | 0 |
| `1bd3d206` | 71 | 63 | 0 | 0 |
| `08d10e2a` | 61 | 56 | 0 | 0 |
| `3386332a` | 66 | 57 | 0 | 0 |
| `9232fccc` | 44 | 37 | 0 | 0 |
| `26054190` | 62 | 58 | 0 | 0 |
