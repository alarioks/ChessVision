import csv
import io
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import chess
import chess.pgn
import numpy as np
import pytest

from chessvision.labels import labels_for_fen
from tools.pick_games import analyse, collect, select, write_pilot


GAMES = Path(__file__).resolve().parents[1] / "games"


def test_pilot_is_replayable_with_one_set_and_disjoint_after_setup():
    with (GAMES / "pilot.csv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert Counter(r["split"] for r in rows) == {"train": 4, "val": 2}
    assert Counter(r["lighting"] for r in rows) == {"daylight": 2, "side_lamp": 2, "room": 2}
    assert len({r["game_id"] for r in rows}) == 6
    assert len({r["file"] for r in rows}) == 6

    positions = {"train": set(), "val": set()}
    coverage = set()
    for row in rows:
        assert row["file"].startswith(row["split"] + "_")
        with (GAMES / row["file"]).open(encoding="utf-8") as stream:
            game = chess.pgn.read_game(stream)
            assert chess.pgn.read_game(stream) is None
        assert not game.errors and game.board().fen() == chess.STARTING_FEN
        candidate = analyse(game)
        assert candidate.game_id == row["game_id"]
        assert 40 <= len(candidate.moves) == int(row["plies"]) <= 80
        assert candidate.captures == int(row["captures"]) >= 12
        assert candidate.features == set(row["features"].split())
        if row["split"] == "train":
            coverage.update(candidate.features)

        board = game.board()
        before = labels_for_fen(board.fen())
        for move in game.mainline_moves():
            assert move in board.legal_moves
            expected = 4 if board.is_castling(move) else 3 if board.is_en_passant(move) else 2
            board.push(move)
            after = labels_for_fen(board.fen())
            assert np.count_nonzero(after != before) == expected
            before = after
            positions[row["split"]].add(board.board_fen())
            for side in chess.COLORS:
                for kind, maximum in enumerate([8, 2, 2, 2, 1, 1], start=1):
                    assert len(board.pieces(kind, side)) <= maximum
    assert chess.STARTING_BOARD_FEN not in positions["train"] | positions["val"]
    assert positions["train"].isdisjoint(positions["val"])
    assert {"white_short", "black_short", "white_long", "black_long",
            "white_ep", "black_ep", "queen", "underpromotion"} <= coverage


def test_zip_and_plain_pgn_have_the_same_id_despite_header_and_comment_changes(tmp_path):
    path = GAMES / "train_01.pgn"
    plain, = collect([path])
    game = chess.pgn.read_game(io.StringIO(path.read_text(encoding="utf-8")))
    game.headers["Event"] = "Renamed"
    game.next().comment = "annotation"
    archive = tmp_path / "collection.zip"
    with ZipFile(archive, "w") as z:
        z.writestr("games/renamed.pgn", str(game))
    annotated, = collect([archive])
    assert annotated.game_id == plain.game_id
    assert "annotation" not in annotated.pgn()
    assert len(collect([path, archive])) == 1


def test_selection_reproduces_pilot_without_overwriting(tmp_path):
    chosen = select(collect(GAMES.glob("*.pgn")))
    output = tmp_path / "pilot"
    write_pilot(chosen, output)
    for path in sorted(GAMES.glob("*.pgn")) + [GAMES / "pilot.csv"]:
        assert path.read_bytes() == (output / path.name).read_bytes()
    with pytest.raises(FileExistsError):
        write_pilot(chosen, output)


def test_promotion_requires_a_piece_from_the_capture_tray():
    with (GAMES / "train_04.pgn").open(encoding="utf-8") as stream:
        game = chess.pgn.read_game(stream)
    # White still has the original queen at move 32. A second queen would
    # be legal here, but only the knight from the recorded move is needed.
    moves = list(game.mainline_moves())
    assert moves[62].uci() == "g7f8n"
    alternative = chess.pgn.Game(headers=game.headers)
    alternative.add_line(moves[:62] + [chess.Move.from_uci("g7f8q")])
    assert len(alternative.end().board().pieces(chess.QUEEN, chess.WHITE)) == 2
    assert analyse(alternative) is None
    assert analyse(game) is not None


def test_reject_incomplete_or_invalid_input():
    with (GAMES / "train_01.pgn").open(encoding="utf-8") as stream:
        game = chess.pgn.read_game(stream)
    game.headers["Result"] = "*"
    assert analyse(game) is None
    game.headers["Result"] = "1-0"
    game.errors.append(ValueError("bad move"))
    assert analyse(game) is None
    with pytest.raises(ValueError, match="No compatible game"):
        select([])
