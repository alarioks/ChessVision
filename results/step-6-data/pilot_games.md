# Step 6.3 · Six games for the recording pilot

**Start with [train_01](../../games/train_01.pgn) in daylight** when the
guided recorder is ready. Check that first session against its moves before
recording the other five. Use a separate session per game, keep the camera
angle fixed and keep captured pieces nearby. One standard set is enough.

## Recording order

A ply is one player's move. Capture the initial board at ply 0, then the
finished position after each ply. The special moves below use the same ply
numbers as the frames when you save one photo per position.

| Game | Light | Opening | Plies | Captures | Castling by ply | Other special moves |
|---|---|---|---:|---:|---|---|
| [train_01](../../games/train_01.pgn) | Daylight | Nimzo-Larsen | 50 | 16 | 8 Black short, 11 White short | — |
| [train_02](../../games/train_02.pgn) | Side lamp | English | 70 | 16 | 17 White short, 24 Black long | 38 en passant |
| [train_03](../../games/train_03.pgn) | Room | Sicilian Kan | 60 | 14 | 18 Black short, 23 White long | 52 Black promotes to queen |
| [train_04](../../games/train_04.pgn) | Room | Ruy Lopez | 65 | 16 | 11 White short, 22 Black short | 57 en passant, 63 White promotes to knight |
| [val_01](../../games/val_01.pgn) | Daylight | Anglo-Indian | 43 | 15 | 23 White long, 26 Black long | — |
| [val_02](../../games/val_02.pgn) | Side lamp | Bogo-Indian | 61 | 12 | 18 Black short, 29 White short | 48 en passant, 59 White promotes to queen |

### Moves that need extra care

- **Castling** moves two pieces in one ply. On rank 1 for White or 8 for
  Black, move the king from e to g and the rook from h to f for short
  castling. For long castling, move the king from e to c and the rook from
  a to d. Confirm the frame only after both pieces are in place.
- **train_02, ply 38** (`19...exf3`) and **val_02, ply 48** (`24...exf3`).
  Move Black's pawn from e4 to f3 and remove White's pawn from **f4**.
- **train_03, ply 52** (`26...bxa1=Q+`). Remove White's queen from a1.
  Replace Black's b2 pawn with the black queen on a1. White captured that
  queen on the preceding move.
- **train_04, ply 57** (`29.fxg6+`). Move White's pawn from f5 to g6 and
  remove Black's pawn from **g5**.
- **train_04, ply 63** (`32.gxf8=N+`). Remove the black rook from f8 and
  White's pawn from g7. Put a captured **white knight** on f8.
- **val_02, ply 59** (`30.b8=Q+`). Remove White's pawn from b7. Put the
  white queen on b8. Black just captured it on f8.

## What the pilot covers

The six main lines contain **349 plies, 89 captures, 12 castles, three
en passant captures and three promotions**. Capture totals include en passant
and captures on promotion. The training games alone cover short and long
castling for each colour, en passant for each colour, queen promotion and
knight underpromotion. Replaying the [label function](../../chessvision/labels.py)
confirmed that castling changes four square identities, en passant changes
three, and every other ply in these games changes two.

These counts assume one accepted photo per position, including setup.
They describe the PGNs. Physical placement, image quality and visibility
still need to be checked during recording.

| Split | Games | Plies | Planned frames | Square labels | Occupied squares |
|---|---:|---:|---:|---:|---:|
| Training | 4 | 245 | 249 | 15,936 | 6,452 |
| Development validation | 2 | 104 | 106 | 6,784 | 2,746 |
| Total | 6 | 349 | 355 | 22,720 | 9,198 |

Both splits contain all 13 classes. The starting board is their only shared
piece placement. Keep setup frames for alignment and report comparisons on
post-move frames. Keep all retakes and repeat sessions of a game in the same
split using its [pilot.csv](../../games/pilot.csv) game ID.

Compare training on games 01–02 with training on all four, using the same
two validation games. Adding games 03–04 also introduces room lighting, so
the comparison cannot isolate the effect of sample count. Room lighting and
underpromotion have no validation example. Reserve fresh games for final testing.

## Source and reproduction

M1 scanned 48,193 records from the October–December 2023
[Lichess broadcast archives](https://database.lichess.org/broadcast/),
released under [CC0](https://database.lichess.org/). The
[selector](../../tools/pick_games.py) kept 13,692 distinct legal main lines
from the standard start with a recorded result, 40–80 plies, at least 12
captures and enough captured pieces for promotion. One source record produced
an illegal `0-0` warning and was excluded. The six exported scores and
results match their source games, linked by each PGN's `GameURL` header.

The game ID is the SHA-256 digest of the UCI moves joined by single spaces.
The selector fills rare combinations first, favours varied openings and
checks piece placements across splits independently of clocks and turn.
The [source inventory](../../storage/catalog/data/releases/lichess-broadcast-2023-q4.json)
pins all three ZIPs by size and SHA-256. The archives live in M1's DVC store.

Run the checks from the repository root with the project environment active.
The first command needs only the committed games. Run the remaining commands
on M1 with DVC configured and the Python `chess` library at 1.11.2.

```sh
python -m pytest -q tests/test_labels.py tests/test_pick_games.py
source_id=data/releases/lichess-broadcast-2023-q4
python -m tools.storage fetch "$source_id" --remote m1
scratch=$(mktemp -d)
python -m tools.pick_games "$source_id"/*.pgn.zip --output "$scratch/games"
diff -ru games "$scratch/games"
```

An empty diff confirms the same PGNs and assignments. The selector requires
a new output directory to protect previously assigned games.
