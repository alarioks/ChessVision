# Step 6.7a · Source import verification

| Source | Samples | DVC contents | Original split |
| --- | ---: | --- | --- |
| [Guided daylight recording](../../data/sources/physical-game-20261228-221016-c25580cc-442ec72ae3b4e37a.dvc) | 51 | One reference index, 39,683 bytes. Photos stay in the original M1 session. | train |
| [Project-generated diagrams](../../data/sources/synthetic-orientation-capture-v1-f7ac658252aab35f.dvc) | 2 | Two PNGs, original annotation file and normalized index, 73,632 bytes. | fixture |

The physical session includes a relock. Each preview uses the lock applicable to the frame number. All seven published physical sessions are selectable. Registration is separate from the frozen physical pilot and leaves its training and validation assignments intact.

The synthetic sample starts after e4 and d5. White then captures on d5 and the second image is rotated by 180 degrees. Tests checked the a1 white rook, h8 black rook, the white pawn on e4 before capture, e4 empty afterwards and the white pawn on d5. Normalizing both images by their labelled corners recovered the same pixel pattern on the unchanged back rank. Missing corners disable flat crops. Synthetic projected crops are currently unavailable.

Corrupt image data, checksum mismatch, invalid placement, unmapped piece, duplicate image and explicitly uncertain sample each produced a reason. Conflicting splits for the same image block import. Inspecting each collection, selecting the rotated sample and registering twice through the deployed GUI produced one source ID per collection. Both passed independent DVC restores. In a temporary M1 workspace containing only pointers and the physical catalog entry, inspection restored the guided session on demand. Both registered previews loaded there without the staging package. Desktop and mobile Chrome checks reopened both registered sources.

The two synthetic images validate the import process. Their lettered pieces and fixture split are unsuitable for a recognition benchmark. A representative synthetic training collection still needs to be selected, its terms reviewed and its annotations staged in the documented format before the Step 8.7a comparison.
