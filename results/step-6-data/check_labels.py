"""Replay the Step 5.9 guide on M1 to check label and crop indexing."""
from collections import Counter

import chess
import cv2
import numpy as np

from chessvision.board import compute_homography, detect_markers
from chessvision.config import CLASSES, square_box_px
from chessvision.labels import colour, labels_for_fen, occupancy, piece_type
from chessvision.squares import all_squares, warp
from tools import storage
from tools.lab import catalog, recordings


def check(entry, request):
    meta, files = recordings.prepare(entry, request)
    board = chess.Board()
    counts = np.zeros(len(CLASSES), dtype=np.int64)
    changes = Counter()
    for ply, filename in enumerate(files):
        if ply:
            step = meta["steps"][ply - 1]
            assert board.fen() == step["before"], ply
            board.push_uci(step["uci"])
            assert board.fen() == step["after"], ply

        labels = labels_for_fen(board.fen())
        if ply:
            changed = np.flatnonzero(labels != previous).tolist()
            assert changed == step["changed"], ply
            changes[len(changed)] += 1
        previous = labels
        counts += np.bincount(labels, minlength=len(CLASSES))

        data = recordings.verified(entry, filename)
        frame = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
        transform, _ = compute_homography(detect_markers(frame))
        aligned = warp(frame, transform)
        crops = all_squares(aligned)
        pieces = board.piece_map()
        for i, label in enumerate(labels):
            assert CLASSES[label] == (pieces[i].symbol() if i in pieces else "empty"), (ply, i)
            left, top, right, bottom = square_box_px(i)
            assert np.array_equal(crops[i], aligned[top:bottom, left:right]), (ply, i)
        ordered = [pieces[i] for i in sorted(pieces)]
        assert np.flatnonzero(occupancy(labels)).tolist() == sorted(pieces), ply
        assert colour(labels).tolist() == [int(p.color == chess.BLACK) for p in ordered], ply
        assert piece_type(labels).tolist() == [p.piece_type - 1 for p in ordered], ply

    print(f"{len(files)} frames, {counts.sum()} labels, {counts[1:].sum()} occupied")
    print("Class counts", dict(zip(CLASSES, counts.tolist())))
    print("Moves by number of changed squares", dict(changes))


if __name__ == "__main__":
    record = storage.CATALOG / "data/experiments/moves-35mm-20261224-163633.json"
    entry = catalog.from_record(record)
    request = {"fingerprint": entry.info["fingerprint"]}
    with recordings.source(entry, request) as source:
        check(source, request)
