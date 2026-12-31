# Steps 6.9 and 6.10a · Combined pilot release

Release `real-chesscog-v1` lives under `data/releases/` on M1, with DVC pointer in Git. It references the physical pilot release and the complete Wölflein synthetic source. The release contains metadata and source IDs. Original images stay in their existing M1 DVC collections.

| Source | Train | Validation | Test |
| --- | ---: | ---: | ---: |
| Physical pilot, seven sessions, six games | 300 | 106 | 0 |
| Wölflein renders | 4,400 | 146 | 342 |
| Combined | 4,700 | 252 | 342 |

The splitter preserves the pilot's assigned games, including both physical plays of train_01 in training. It preserves all three author-provided synthetic splits. The checker rejects duplicate image hashes across partitions, a game divided between partitions, changed author partitions and duplicate sample IDs. There were zero missing labels and zero repeated image hashes in this release. Real validation IDs remain the same as the first pilot. The draft reports three physical coverage gaps: no test games, room light only in training, and one camera position and chess set.

The GUI at Datasets → Releases shows registered sources, sample and class counts, duplicate checks, storage estimate and parent changes. A named release pins both source DVC directory IDs, manifest and split hashes, label recipe and code revision. M1 pushed the release to DVC and compared all files in a fresh independent restore. Its pointer has directory ID `ba64fa0fbeed41a10a03ab9754978c20.dir`.

The Wölflein source is credited to Georg Wölflein and Ognjen Arandjelović under CC BY 4.0. Its 4,888 original images and annotations passed importer checks and a fresh source restore. The benchmark has not measured model accuracy or synthetic-to-real transfer.

## Step 6.10a completion checks · 2026-12-29

The M1 registry now also has `real-only-v1` (406 photos, DVC ID `96ef1cf5db7eaf30c9b34af47db639bb.dir`) and `chesscog-only-v1` (4,888 renders, DVC ID `2d9cb180e00f41eaea663b1ad4803c1f.dir`). All three release folders were pulled through separate temporary DVC caches on M1. Their manifest and split hashes matched `release.json`, sample IDs matched the saved splits, and sample FEN placements decoded. The source images remain in their own versioned collections; only DVC pointers and release metadata are in Git.

The draft GUI now shows counts by source and split, full split membership IDs, class coverage, duplicate and missing-label checks, storage estimate, pinned source IDs and parent changes. A correction is a child release with a corrected sample FEN; an isolated M1 test froze and restored such a child while its unmodified parent still resolved. That test used a deliberately false label in a temporary DVC workspace and was not published to the real registry. A deliberately changed split was rejected. Freeze rechecks source index hashes and synthetic image hashes immediately before writing the release. The M1 crop cache uses source SHA-256, board corners, square, size and preprocessing revision as its key, with a 2 GiB cap. Deleting and rebuilding one real and one synthetic crop produced the same keys and PNG hashes: `b44b993846d21a7280313404dd66b4b389617548922a406f6664d68ca31938ab` and `f1267836ad402df1850ae6d02c7079b0d18cc4ad300114fcfcb99ff6b57ea201`.

Sampling weights and stage order are stored as run settings, separate from the dataset release. Stochastic training augmentation is reserved for the training recipe in Step 8.4; release manifests and cached crops are deterministic. The M4 has only 324 KiB in `data/` and no raw JPEG or PNG dataset files. No DVC garbage collection was run.
