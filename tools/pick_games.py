"""Select six standard games for the Step 6 pilot from PGN or zipped PGN files."""

import argparse
import csv
from dataclasses import dataclass
import hashlib
import io
from pathlib import Path
from typing import Iterable, Iterator, Optional, TextIO
from zipfile import BadZipFile, ZipFile

import chess
import chess.pgn


# Fill the rarest slots first. Record in filename order, starting with a simple game.
PILOT = [
    ("train_04", "room", {"white_ep", "underpromotion"}),
    ("val_02", "side_lamp", {"white_short", "black_short", "queen", "black_ep"}),
    ("train_03", "room", {"white_long", "black_short", "queen"}),
    ("train_02", "side_lamp", {"white_short", "black_long", "black_ep"}),
    ("val_01", "daylight", {"white_long", "black_long"}),
    ("train_01", "daylight", {"white_short", "black_short"}),
]


def game_id(moves: Iterable[chess.Move]) -> str:
    """The same main line has one split even after renaming or annotation."""
    line = " ".join(move.uci() for move in moves)
    return hashlib.sha256(line.encode("ascii")).hexdigest()


@dataclass
class Candidate:
    headers: dict[str, str]
    moves: tuple[chess.Move, ...]
    captures: int
    features: set[str]

    @property
    def game_id(self) -> str:
        return game_id(self.moves)

    def placements(self) -> Iterator[str]:
        """Ignore clocks, turn and rights since the camera only sees placement."""
        board = chess.Board()
        for move in self.moves:
            board.push(move)
            yield board.board_fen()

    def pgn(self) -> str:
        game = chess.pgn.Game(headers=self.headers)
        game.add_line(self.moves)
        return game.accept(chess.pgn.StringExporter(comments=False, variations=False)) + "\n"


def analyse(game: chess.pgn.Game) -> Optional[Candidate]:
    """Inspect moves on the board before pushing them, including en passant."""
    if (game.errors or game.headers.get("Variant", "Standard") != "Standard"
            or game.headers.get("Result") not in ("1-0", "0-1", "1/2-1/2")
            or game.board().fen() != chess.STARTING_FEN):
        return None
    moves = tuple(game.mainline_moves())
    if not 40 <= len(moves) <= 80:
        return None

    board = chess.Board()
    features = set()
    captures = 0
    for move in moves:
        if not board.is_legal(move):
            return None
        side = "white" if board.turn else "black"
        captures += board.is_capture(move)
        if board.is_castling(move):
            wing = "short" if board.is_kingside_castling(move) else "long"
            features.add(f"{side}_{wing}")
        if board.is_en_passant(move):
            features.add(f"{side}_ep")
        if move.promotion:
            # Only promote to a piece already available in the capture tray.
            limit = 1 if move.promotion == chess.QUEEN else 2
            if len(board.pieces(move.promotion, board.turn)) >= limit:
                return None
            features.add("queen" if move.promotion == chess.QUEEN else "underpromotion")
        board.push(move)

    if captures < 12:
        return None
    outcome = board.outcome()
    if outcome is not None and outcome.result() != game.headers["Result"]:
        return None
    tags = ("Event", "Site", "Date", "Round", "White", "Black", "Result",
            "UTCDate", "ECO", "Opening", "GameURL")
    headers = {key: game.headers[key] for key in tags if key in game.headers}
    return Candidate(headers, moves, captures, features)


def read_games(stream: TextIO) -> Iterator[chess.pgn.Game]:
    while (game := chess.pgn.read_game(stream)) is not None:
        yield game


def read_collection(path: Path) -> Iterator[chess.pgn.Game]:
    """Stream plain PGNs or members of a ZIP without unpacking it on disk."""
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive:
            for name in sorted(archive.namelist()):
                if name.lower().endswith(".pgn"):
                    with archive.open(name) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig") as text:
                        yield from read_games(text)
    else:
        with path.open(encoding="utf-8-sig") as text:
            yield from read_games(text)


def collect(sources: Iterable[Path]) -> list[Candidate]:
    pool = {}
    for path in sorted(sources):
        count = 0
        for game in read_collection(path):
            count += 1
            candidate = analyse(game)
            if candidate is not None:
                pool.setdefault(candidate.game_id, candidate)
        print(f"{path.name}: {count} records, {len(pool)} distinct candidates so far", flush=True)
    return list(pool.values())


def select(pool: list[Candidate]) -> dict[str, Candidate]:
    """Greedily fill the pilot without sharing post-move placements across splits."""
    chosen = {}
    # Every session starts here. Reject lines that revisit setup during play.
    used = {"train": {chess.STARTING_BOARD_FEN}, "val": {chess.STARTING_BOARD_FEN}}
    for slot, _, required in PILOT:
        split = slot.split("_")[0]
        other = "val" if split == "train" else "train"
        starts = {g.moves[0] for g in chosen.values()}
        openings = {g.moves[:4] for g in chosen.values()}

        def rank(g):
            # Avoid extra special moves. Vary the first move and first two full
            # moves, then prefer about 50 plies, more captures and a stable tie-break.
            return (len(g.features - required), g.moves[0] in starts, g.moves[:4] in openings,
                    abs(len(g.moves) - 50), -g.captures, g.game_id)

        eligible = (g for g in pool if required <= g.features)
        for game in sorted(eligible, key=rank):
            if any(game.moves == g.moves for g in chosen.values()):
                continue
            positions = set(game.placements())
            if positions.isdisjoint(used[other]):
                chosen[slot] = game
                used[split].update(positions)
                break
        else:
            raise ValueError(f"No compatible game for {slot} ({sorted(required)}). Add more PGNs.")
    return chosen


def write_pilot(chosen: dict[str, Candidate], output: Path) -> None:
    # Never mix a new selection into a directory already used for recording.
    output.mkdir(parents=True, exist_ok=False)
    with (output / "pilot.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["file", "split", "lighting", "game_id", "plies", "captures", "features"])
        for slot, lighting, _ in sorted(PILOT):
            game = chosen[slot]
            name = f"{slot}.pgn"
            with (output / name).open("x", encoding="utf-8", newline="\n") as pgn:
                pgn.write(game.pgn())
            writer.writerow([name, slot.split("_")[0], lighting, game.game_id, len(game.moves),
                             game.captures, " ".join(sorted(game.features))])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", type=Path, help="UTF-8 PGN files or ZIP archives")
    parser.add_argument("--output", type=Path, default=Path("games"),
                        help="New directory for the PGNs and pilot.csv (default: games)")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new --output directory to preserve the existing games.")
    try:
        chosen = select(collect(args.sources))
        write_pilot(chosen, args.output)
    except (OSError, ValueError, BadZipFile) as error:
        parser.error(str(error))
    print(f"Saved {len(chosen)} games and assignments in {args.output}")


if __name__ == "__main__":
    main()
