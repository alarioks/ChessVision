"""Chess identity targets in the same a1–h8 order as squares.all_squares.

The FEN describes the position, independently of what the camera can see.
Pair the colour and type targets with crops[np.flatnonzero(labels)].
"""

import chess
import numpy as np

from chessvision.config import CLASSES


_CLASS_ID = {symbol: i for i, symbol in enumerate(CLASSES)}
_TYPES_PER_COLOUR = len(chess.PIECE_TYPES)


def labels_for_fen(fen: str) -> np.ndarray:
    """Return 64 class IDs from a FEN or its piece-placement field alone."""
    if not isinstance(fen, str):
        # chess.Board(None) would silently produce an empty board.
        raise ValueError("Expected a FEN string")
    board = chess.Board(fen)
    labels = np.zeros(64, dtype=np.int64)
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is not None:
            labels[square] = _CLASS_ID[piece.symbol()]
    return labels


def _checked(labels: np.ndarray) -> np.ndarray:
    labels = np.asarray(labels)
    if labels.shape != (64,) or not np.issubdtype(labels.dtype, np.integer):
        raise ValueError("Expected 64 integer square labels")
    if np.any(labels < 0) or np.any(labels >= len(CLASSES)):
        raise ValueError("Unknown square class ID")
    return labels.astype(np.int64, copy=False)


def occupancy(labels: np.ndarray) -> np.ndarray:
    """Return one target per square, 0 for empty and 1 for occupied."""
    return (_checked(labels) != 0).astype(np.int64)


def _pieces(labels: np.ndarray) -> np.ndarray:
    # Dropping the empty class leaves two equal blocks, white then black.
    labels = _checked(labels)
    return labels[labels != 0] - 1


def colour(labels: np.ndarray) -> np.ndarray:
    """Return 0 for white or 1 for black, in occupied-square order."""
    return _pieces(labels) // _TYPES_PER_COLOUR


def piece_type(labels: np.ndarray) -> np.ndarray:
    """Return 0–5 for pawn, knight, bishop, rook, queen, king on occupied squares."""
    return _pieces(labels) % _TYPES_PER_COLOUR
