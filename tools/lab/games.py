"""Turn a game score into position instructions and durable guided-session labels."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from functools import lru_cache
import io
from pathlib import Path
from secrets import token_hex
import shutil
import tempfile

import chess
import chess.pgn
import chess.svg
import numpy as np

from chessvision import config
from chessvision.labels import labels_for_fen
from chessvision.squares import all_squares, warp
from tools import record_still
from tools.lab import catalog, library, protocols
from tools.pick_games import game_id


GAMES = Path(__file__).resolve().parents[2] / "games"
ROOT = Path("data/sessions")
RECEIPTS = library.STATE / "guided"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def measurements():
    return dict(square_mm=config.SQUARE_MM, king_height_mm=config.KING_HEIGHT_MM,
                marker_mm=config.MARKER_MM, marker_gap_mm=config.MARKER_GAP_MM,
                markers=config.MARKER_LAYOUT, square_px=config.SQUARE_PX,
                border_px=config.BORDER_PX, board_total_mm=config.BOARD_TOTAL_MM,
                marker_corners_mm={k: v.tolist() for k, v in config.MARKER_CORNERS_MM.items()})


def instructions(source):
    """Check the main line once. Always associate a photo with the position AFTER its move."""
    stream = io.StringIO(source.lstrip("\ufeff"))
    game = chess.pgn.read_game(stream)
    if (not game or game.errors or game.headers.get("Variant", "Standard") != "Standard"
            or game.board().fen() != chess.STARTING_FEN or chess.pgn.read_game(stream)):
        raise ValueError("Choose one legal, standard chess game from the starting position.")
    moves = list(game.mainline_moves())
    if not 1 <= len(moves) <= 600:
        raise ValueError("Choose a game with 1–600 plies.")
    board = chess.Board()
    steps = [dict(ply=0, san="Starting position", uci="", fen=board.fen(), changed=[],
                  instruction="Set up all 32 pieces. Check that a1 is at bottom left in the aligned view.")]
    for ply, move in enumerate(moves, 1):
        if board.is_game_over() or not board.is_legal(move):
            raise ValueError(f"Illegal move at ply {ply}.")
        san = board.variation_san([move])
        side = "White" if board.turn else "Black"
        start, end = chess.square_name(move.from_square), chess.square_name(move.to_square)
        piece = chess.piece_name(board.piece_type_at(move.from_square))
        text = f"{side} {piece} from {start} to {end}."
        if board.is_castling(move):
            a, b = ("h", "f") if board.is_kingside_castling(move) else ("a", "d")
            text += f" Move the rook from {a}{start[1]} to {b}{start[1]}."
        elif board.is_en_passant(move):
            text += f" En passant. Remove the pawn on {end[0]}{start[1]}."
        elif board.is_capture(move):
            text += f" Capture the {chess.piece_name(board.piece_type_at(move.to_square))} on {end}."
        if move.promotion:
            text += f" Replace the pawn on {end} with a {side.lower()} {chess.piece_name(move.promotion)}."
        before = labels_for_fen(board.fen())
        board.push(move)
        changed = np.flatnonzero(before != labels_for_fen(board.fen()))
        steps.append(dict(ply=ply, san=san, uci=move.uci(), fen=board.fen(),
                          changed=[chess.square_name(int(i)) for i in changed], instruction=text))
    return game_id(moves), steps


@lru_cache(maxsize=1)
def pilots():
    """Only committed, hash-checked PGNs can be requested by filename."""
    data = {}
    with (GAMES / "pilot.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = row["file"]
            path = GAMES / name
            if path.resolve().parent != GAMES or path.suffix != ".pgn":
                raise ValueError("Invalid game in pilot.csv.")
            source = path.read_text(encoding="utf-8")
            digest, steps = instructions(source)
            if digest != row["game_id"] or len(steps) - 1 != int(row["plies"]):
                raise ValueError(f"{name} differs from the assigned pilot game.")
            opening = chess.pgn.read_headers(io.StringIO(source)).get("Opening", "Standard")
            item = dict(file=name, game_id=digest, split=row["split"], lighting=row["lighting"],
                        plies=len(steps) - 1, captures=int(row["captures"]), opening=opening.split(":")[0])
            data[name] = item, source, steps
    return data


def field(value, title):
    if not isinstance(value, str) or not value.isprintable() or not 1 <= len(value.strip()) <= 80:
        raise ValueError(f"Enter {title} on one line, up to 80 characters.")
    return value.strip()


def prepare(body):
    if body.get("confirmed") is not True:
        raise ValueError("Confirm the physical starting position first.")
    count = body.get("samples", 1)
    if type(count) is not int or count not in (1, 2, 3):
        raise ValueError("Choose one, two or three photos per position.")
    if "pgn" in body:
        # CLI uploads text, never a filesystem path. Assign renamed pilots by move hash.
        source = protocols.text(body["pgn"], 48000) + "\n"
        digest, steps = instructions(source)
        match = next((item for item, _, _ in pilots().values() if item["game_id"] == digest), None)
        info = match or dict(file="game.pgn", game_id=digest, split="unassigned",
                             lighting=field(body.get("lighting"), "the lighting"), plies=len(steps)-1)
    else:
        item = pilots().get(body.get("file"))
        if not item:
            raise ValueError("Select a game from the pilot list.")
        info, source, steps = item
    if body.get("lighting", info["lighting"]) != info["lighting"]:
        raise ValueError(f"This pilot is assigned to {info['lighting']} lighting.")
    key = datetime.now(timezone.utc).strftime("game-%Y%m%d-%H%M%S-") + token_hex(4)
    meta = dict(info, id=key, name=field(body.get("name"), "a session name"),
                position=field(body.get("position"), "the camera position"),
                chess_set=field(body.get("set"), "the chess set"), samples=count,
                revision=protocols.revision(), decisions=[], withdrawn=[], complete=False)
    return meta, source, steps


def check_middle(image, lock):
    """Flag unusual centre crops against same-colour peers. This cannot prove emptiness."""
    crops = all_squares(warp(image, lock["H"]))[16:48, 20:80, 20:80].astype(np.float32)
    suspect = []
    for parity in (0, 1):
        indices = [i for i in range(32) if (i // 8 + i % 8) % 2 == parity]
        group = crops[indices]
        baseline = np.median(group, axis=0)
        scores = np.abs(group - baseline).mean(axis=(1, 2, 3))
        middle = np.median(scores)
        # Conservative prompt only. Lighting and parallax can also produce outliers.
        threshold = max(18, middle + 4 * np.median(np.abs(scores - middle)))
        suspect.extend(chess.square_name(i + 16) for i, s in zip(indices, scores) if s > threshold)
    return sorted(suspect)


def position_svg(step):
    return chess.svg.board(chess.Board(step["fen"]), size=440,
                           fill={chess.parse_square(s): "#81cdb2" for s in step["changed"]},
                           colors={"square light": "#f0f4ef", "square dark": "#98aba9",
                                   "margin": "#ffffff", "coord": "#374657"}).encode()


def receipt_path(key):
    library.session(key)
    return RECEIPTS / (key + ".json")


def summary(meta):
    item = {k: v for k, v in meta.items() if k not in ("decisions", "withdrawn", "resumes", "relocks")}
    item["archive_id"] = catalog.identity(library.session(meta["id"]))
    item.update(processed=len(meta["decisions"]), frames=sum(len(d["frames"]) for d in meta["decisions"]),
                skipped=[d["ply"] for d in meta["decisions"] if not d["frames"]],
                retakes=len(meta["withdrawn"]))
    return item


def listing():
    items, unavailable = {}, []
    for path in RECEIPTS.glob("game-*.json"):
        if library.SESSION_ID.fullmatch(path.stem):
            items[path.stem] = dict(library.read(path)["summary"], published=True, local=False)
    for folder in ROOT.glob("game-*"):
        if not library.SESSION_ID.fullmatch(folder.name):
            continue
        try:
            meta = library.read(library.session(folder.name) / "session.json")
            items[folder.name] = dict(summary(meta), published=folder.name in items, local=True)
        except (ValueError, KeyError, OSError):
            unavailable.append(folder.name)
    return dict(games=[row for row, _, _ in pilots().values()],
                sessions=sorted(items.values(), key=lambda m: m["captured_at"], reverse=True),
                unavailable=unavailable)


def frame_path(folder, index):
    path = folder / "frames" / f"{index:04d}.jpg"
    if path.resolve() != Path.cwd() / path:
        raise ValueError("Unexpected image path.")
    return path


class Session:
    """The journal is authoritative. Rebuild the CSV from active decisions after every edit."""

    def __init__(self, meta, steps, board):
        self.meta, self.steps, self.original_board = meta, steps, board
        self.path = library.session(meta["id"])

    @classmethod
    def create(cls, prepared, board, intrinsics, settings):
        meta, source, steps = prepared
        key = meta["id"]
        path = library.session(key)
        if path.exists() or receipt_path(key).exists() or Path(f"{path}.dvc").exists():
            raise ValueError("Session already exists. Start a new session.")
        meta = dict(meta, captured_at=now(), resumes=[])
        board.update(time=meta["captured_at"], geometry=measurements(), image_size=intrinsics["image_size"])
        ROOT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT, prefix=".setup-") as temp:
            dest = Path(temp) / key
            (dest / "frames").mkdir(parents=True)
            (dest / "game.pgn").write_text(source, encoding="utf-8")
            for name, value in (("session", meta), ("board", board), ("camera", settings),
                                ("intrinsics", intrinsics)):
                library.save(dest / (name + ".json"), value)
            cls.write_csv(dest, [], steps)
            dest.rename(path)
        return cls(meta, steps, board)

    @classmethod
    def load(cls, key, *, restored=None):
        original = library.session(key)
        path = restored or original
        meta = library.read(path / "session.json")
        digest, steps = instructions((path / "game.pgn").read_text(encoding="utf-8"))
        if meta["id"] != key or digest != meta["game_id"] or len(steps) != meta["plies"] + 1:
            raise ValueError("The session and PGN disagree. Preserve the files for review.")
        session = cls(meta, steps, library.read(path / "board.json"))
        session.path = path
        return session

    def board_for_frame(self, frame):
        for entry in reversed(self.meta.get("relocks", [])):
            if frame >= entry["first_frame"]:
                return entry["board"]
        return self.original_board

    @property
    def board(self):
        return self.board_for_frame(self.meta.get("next_frame", 0))

    @property
    def ply(self):
        return len(self.meta["decisions"])

    def describe(self):
        return dict(summary(self.meta), local=True, published=receipt_path(self.meta["id"]).exists(),
                    decisions=self.meta["decisions"], steps=self.steps,
                    bytes=sum(p.stat().st_size for p in self.path.rglob("*") if p.is_file()))

    @staticmethod
    def csv_text(decisions, steps):
        stream = io.StringIO()
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["frame", "ply", "move_uci", "fen", "time"])
        for decision in decisions:
            step = steps[decision["ply"]]
            for photo in decision["frames"]:
                writer.writerow([photo["frame"], step["ply"], step["uci"], step["fen"], photo["time"]])
        return stream.getvalue()

    @classmethod
    def write_csv(cls, folder, decisions, steps):
        temp = folder / ".frames.csv.tmp"
        with temp.open("w", encoding="utf-8", newline="") as stream:
            stream.write(cls.csv_text(decisions, steps))
        temp.replace(folder / "frames.csv")

    def check_files(self):
        """An inventory of a broken session could still pass a byte-for-byte restore."""
        decisions = self.meta["decisions"]
        if (self.ply != len(self.steps) or not decisions[0]["frames"]
                or [d["ply"] for d in decisions] != list(range(self.ply))
                or self.csv_text(decisions, self.steps) != (self.path / "frames.csv").read_text()):
            raise ValueError("The session journal and frame labels disagree. Preserve this session for review.")
        for name in ("board.json", "intrinsics.json", "camera.json"):
            library.read(self.path / name)
        for decision in decisions + self.meta["withdrawn"]:
            for photo in decision["frames"]:
                target = frame_path(self.path, photo["frame"])
                if not target.is_file() or target.stat().st_size != photo["bytes"]:
                    raise ValueError(f"Photo {photo['frame']} is missing or incomplete. Kept the Pi copy.")

    def commit(self, **changes):
        if self.meta["complete"]:
            raise ValueError("This session is already finished.")
        updated = dict(self.meta, **changes)
        self.write_csv(self.path, updated["decisions"], self.steps)
        try:
            library.save(self.path / "session.json", updated)
        except OSError:
            self.write_csv(self.path, self.meta["decisions"], self.steps)
            raise
        self.meta = updated

    def decide(self, images):
        if self.ply >= len(self.steps) or not images and self.ply == 0:
            raise ValueError("Capture the starting position first or finish the game.")
        if images and len(images) != self.meta["samples"]:
            raise ValueError("Wait for all photos before accepting.")
        if shutil.disk_usage(self.path).free < record_still.RESERVE_BYTES + sum(len(b) for _, b in images) + 1048576:
            raise ValueError("Free some Pi storage before saving a position.")
        photos = []
        index = self.meta.get("next_frame", 0)
        for timestamp, data in images:
            # Never overwrite a withdrawn image or an orphan left by an interrupted write.
            while frame_path(self.path, index).exists():
                index += 1
            path = frame_path(self.path, index)
            with path.open("xb") as stream:
                stream.write(data)
            photos.append(dict(frame=index, time=timestamp, bytes=len(data)))
            index += 1
        decision = dict(ply=self.ply, frames=photos)
        self.commit(decisions=[*self.meta["decisions"], decision], next_frame=index)

    def undo(self):
        if not self.ply:
            raise ValueError("There is no previous decision.")
        decisions = self.meta["decisions"]
        self.commit(decisions=decisions[:-1], withdrawn=[*self.meta["withdrawn"], decisions[-1]])

    def finish(self):
        if self.ply != len(self.steps):
            raise ValueError("Record or explicitly skip every move before finishing.")
        self.check_files()
        self.commit(complete=True, finished_at=now())
