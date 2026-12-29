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
