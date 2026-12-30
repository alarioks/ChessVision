"""Persist a manually confirmed chess game on the Pi.

Automatic observation never changes this record without an explicit,
verified recognition result. A user can record a legal move manually while
recognition models are unavailable.
"""

from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
from secrets import token_hex
import tempfile
import threading

import chess
import chess.pgn
import numpy as np

CLASSES = ["empty", "P", "N", "B", "R", "Q", "K", "p", "n", "b", "r", "q", "k"]
CLASS_INDEX = {name: index for index, name in enumerate(CLASSES)}


class LiveGame:
    def __init__(self, root=Path("data/live-game")):
        self.root = Path(root)
        self.lock = threading.RLock()
        self.record = None
        self.board = chess.Board()
        self.pending = None
        self.verified_fen = None
        self.generation = 0
        state = self.root / "current.json"
        if state.exists():
            self._load(json.loads(state.read_text()))

    def _load(self, record):
        if record.get("version") != 1 or record.get("state") not in ("active", "paused", "finished"):
            raise ValueError("Saved game has an unsupported format.")
        board = chess.Board(record["initial_fen"])
        for entry in record["moves"]:
            move = chess.Move.from_uci(entry["uci"])
            if move not in board.legal_moves:
                raise ValueError("Saved game contains an illegal move.")
            board.push(move)
        self.record, self.board = record, board

    def _write(self):
        self.root.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(prefix=".game-", dir=self.root)
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump(self.record, stream, indent=2, allow_nan=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.root / "current.json")
            games = self.root / "games"
            games.mkdir(exist_ok=True)
            pgn_fd, pgn_tmp = tempfile.mkstemp(prefix=".pgn-", dir=games)
            try:
                with os.fdopen(pgn_fd, "w") as stream:
                    stream.write(self.pgn())
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(pgn_tmp, games / (self.record["id"] + ".pgn"))
            finally:
                if os.path.exists(pgn_tmp):
                    os.unlink(pgn_tmp)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)

    def status(self):
        with self.lock:
            if self.record is None:
                return {"state": "idle", "fen": chess.STARTING_FEN, "moves": [], "turn": "white",
                        "generation": self.generation}
            return {"state": self.record["state"], "fen": self.board.fen(),
                    "turn": "white" if self.board.turn else "black",
                    "moves": list(self.record["moves"]),
                    "started": self.record["started"], "headers": dict(self.record["headers"]),
                    "result": self.board.result() if self.board.is_game_over() else "*",
                    "generation": self.generation}

    def start(self, headers, confirmed):
        if confirmed is not True:
            raise ValueError("Confirm that the physical board is in the starting position.")
        if not isinstance(headers, dict):
            raise ValueError("Invalid game details.")
        fields = {}
        for key in ("White", "Black", "Event"):
            value = headers.get(key, "")
            if not isinstance(value, str) or len(value) > 80 or any(ord(c) < 32 for c in value):
                raise ValueError("Game details must be single-line text up to 80 characters.")
            fields[key] = value.strip() or "?"
        with self.lock:
            if self.record and self.record["state"] != "finished":
                raise ValueError("Finish the current game before starting another.")
            self.board = chess.Board()
            self.record = {"version": 1, "id": token_hex(12), "state": "active", "initial_fen": self.board.fen(),
                           "started": datetime.now(timezone.utc).isoformat(),
                           "headers": fields, "moves": []}
            self._write()
            return self.status()

    def action(self, action, body):
        with self.lock:
            self.pending = None
            self.verified_fen = None
            self.generation += 1
            if action == "start":
                return self.start(body.get("headers", {}), body.get("confirmed"))
            if self.record is None:
                raise ValueError("Start a game first.")
            if action == "move":
                if self.record["state"] != "active":
                    raise ValueError("Resume the game before recording a move.")
                value = body.get("move")
                if not isinstance(value, str) or not 2 <= len(value) <= 12:
                    raise ValueError("Enter a legal move, such as e4 or e2e4.")
                try:
                    move = self.board.parse_san(value.strip())
                except ValueError:
                    try:
                        move = self.board.parse_uci(value.strip())
                    except ValueError as exc:
                        raise ValueError("That move is not legal in the current position.") from exc
                san = self.board.san(move)
                self.board.push(move)
                self.record["moves"].append({"san": san, "uci": move.uci(), "source": "manual"})
            elif action == "undo":
                if self.record["state"] == "finished" or not self.record["moves"]:
                    raise ValueError("There is no move available to undo.")
                self.board.pop()
                self.record["moves"].pop()
            elif action == "pause":
                if self.record["state"] != "active":
                    raise ValueError("The game is not active.")
                self.record["state"] = "paused"
            elif action == "resume":
                if self.record["state"] != "paused":
                    raise ValueError("The game is not paused.")
                self.record["state"] = "active"
            elif action == "finish":
                if self.record["state"] == "finished":
                    raise ValueError("The game is already finished.")
                self.record["state"] = "finished"
            else:
                raise ValueError("Unknown game action.")
            self._write()
            return self.status()

    def invalidate(self):
        with self.lock:
            self.pending = None
            self.verified_fen = None
            self.generation += 1

    def cancel_pending(self):
        with self.lock:
            self.pending = None

    def observe(self, probabilities, readable, observation_id, expected_fen, expected_generation,
                proposal_check=None):
        """Score every legal move and require two independent matching frames."""
        with self.lock:
            if self.record is None or self.record["state"] != "active":
                self.pending = None
                return {"state": "waiting", "reason": "Start or resume a game."}
            if self.board.fen() != expected_fen or self.generation != expected_generation:
                self.pending = None
                return {"state": "waiting", "reason": "Game changed during inspection."}
            probs = np.asarray(probabilities, dtype=float)
            clear = np.asarray(readable, dtype=float)
            if (probs.shape != (64, 13) or clear.shape != (64,) or not np.isfinite(probs).all()
                    or not np.isfinite(clear).all() or (probs < 0).any()
                    or (probs > 1).any() or (clear < 0).any() or (clear > 1).any()
                    or not np.allclose(probs.sum(axis=1), 1, atol=.02)):
                self.pending = None
                raise ValueError("Invalid recognition probabilities.")
            if (clear < .9).any():
                self.pending = None
                return {"state": "waiting", "reason": "The board is not fully readable."}
            choices = [(None, self.board.copy(stack=False))]
            for move in self.board.legal_moves:
                next_board = self.board.copy(stack=False)
                next_board.push(move)
                choices.append((move, next_board))
            scored = []
            rows = np.arange(64)
            for move, position in choices:
                labels = [CLASS_INDEX[position.piece_at(i).symbol() if position.piece_at(i) else "empty"]
                          for i in range(64)]
                selected = probs[rows, labels]
                score = float(np.log(np.maximum(selected, 1e-12)).sum())
                scored.append((score, float(selected.min()), move))
            scored.sort(key=lambda item: item[0], reverse=True)
            score, least, move = scored[0]
            gap = score - scored[1][0] if len(scored) > 1 else 1e9
            if least < .8 or gap < 3:
                self.pending = None
                return {"state": "uncertain", "reason": "Position or move is uncertain.",
                        "minimum_confidence": least, "margin": gap}
            if proposal_check is not None:
                proposed = self.board.copy(stack=False)
                if move is not None:
                    proposed.push(move)
                if not proposal_check(self.board, proposed):
                    self.pending = None
                    return {"state": "waiting", "reason": "Lighting is uncertain for the proposed position."}
            if self.verified_fen != expected_fen:
                if move is not None:
                    self.pending = None
                    return {"state": "uncertain", "reason": "Restore the recorded position before automatic tracking."}
                if self.pending is None or self.pending["move"] != "verify" or self.pending["id"] == observation_id:
                    self.pending = {"move": "verify", "id": observation_id}
                    return {"state": "confirming", "reason": "Checking the recorded position on a second frame."}
                self.pending = None
                self.verified_fen = expected_fen
                return {"state": "verified", "reason": "Recorded position confirmed."}
            if move is None:
                self.pending = None
                return {"state": "unchanged", "reason": "Position matches the game record."}
            uci = move.uci()
            if self.pending is None or self.pending["move"] != uci or self.pending["id"] == observation_id:
                self.pending = {"move": uci, "id": observation_id}
                return {"state": "confirming", "reason": "Waiting for a second clear frame.",
                        "candidate": self.board.san(move)}
            san = self.board.san(move)
            self.board.push(move)
            self.record["moves"].append({"san": san, "uci": uci, "source": "automatic"})
            self.pending = None
            self.verified_fen = self.board.fen()
            self.generation += 1
            self._write()
            return {"state": "accepted", "move": san}

    def pgn(self):
        with self.lock:
            if self.record is None:
                raise ValueError("Start a game first.")
            game = chess.pgn.Game()
            for key, value in self.record["headers"].items():
                game.headers[key] = value
            game.headers["Date"] = self.record["started"][:10].replace("-", ".")
            game.headers["Annotator"] = "ChessVision"
            game.headers["Result"] = self.board.result() if self.board.is_game_over() else "*"
            node = game
            for entry in self.record["moves"]:
                node = node.add_variation(chess.Move.from_uci(entry["uci"]))
                if entry.get("source") == "manual":
                    node.comment = "Manually recorded"
            return str(game) + "\n"
