"""Check recorded positions against the PGN. Run from the repository root."""
import argparse
import json
from pathlib import Path

import chess
import cv2
import numpy as np

from chessvision import config
from chessvision.board import check_bump
from chessvision.change import compare_squares
from chessvision.labels import labels_for_fen
from chessvision.squares import all_squares, warp
from tools.lab import games, library


def signature(session):
    parts = [session.meta["game_id"], session.meta["decisions"], session.original_board]
    return library.digest(parts + session.meta.get("relocks", []))


def photo(session, frame):
    board = session.board_for_frame(frame)
    image = cv2.imread(str(games.frame_path(session.path, frame)))
    if image is None or list(image.shape[:2][::-1]) != board["image_size"]:
        return None, "Missing photo or incorrect resolution"
    moved, drift = check_bump(image, board)
    geometry = board["geometry"]
    if (moved or drift is None or board["homography_error_warp_px"] > 5
            or geometry["square_px"] != config.SQUARE_PX or geometry["border_px"] != config.BORDER_PX):
        return None, "Uncertain board geometry"
    return all_squares(warp(image, board["H"])), ""


def differences(before, after, previous, current):
    empty = np.flatnonzero((before == 0) & (after == 0))
    expected = {chess.square_name(int(i)) for i in np.flatnonzero(before != after)}
    result = compare_squares(previous, current, empty)
    seen = set(result["candidates"])
    issues = []
    for title, squares in (("Missing", expected - seen), ("Extra", seen - expected)):
        if squares:
            issues.append(title + " " + ", ".join(sorted(squares)))
    if not result["lighting_ok"]:
        issues.append("Uncertain lighting")
    return issues


def blocking(issue):
    """Only a missing expected change or invalid capture needs sync review.

    Extra changed squares and a failed lighting fit are detector diagnostics,
    not evidence that the saved PGN label is wrong.
    """
    return not (issue.startswith("Extra ") or issue == "Uncertain lighting"
                or issue == "Verify starting position")


def run(session, progress=None, *, save=True):
    decisions = session.meta["decisions"]
    if not decisions:
        raise ValueError("Capture the starting position first.")
    if save and games.receipt_path(session.meta["id"]).exists():
        raise ValueError("This published session is read-only.")
    if ([d["ply"] for d in decisions] != list(range(len(decisions)))
            or session.csv_text(decisions, session.steps) != (session.path / "frames.csv").read_text()):
        raise ValueError("The PGN, session journal and frame labels disagree.")
    rows = []
    previous = before = None
    for d in decisions:
        ply = d["ply"]
        after = labels_for_fen(session.steps[ply]["fen"])
        if not d["frames"]:
            rows.append(dict(ply=ply, frame=None, issues=["Skipped position"]))
            previous = None
        for f in d["frames"]:
            current, problem = photo(session, f["frame"])
            issues = [problem] if problem else []
            diagnostics = []
            if current is not None and previous is not None:
                for finding in differences(before, after, previous, current):
                    (issues if blocking(finding) else diagnostics).append(finding)
            elif rows:
                issues.append("No reliable preceding photo")
            else:
                diagnostics.append("Verify starting position")
            rows.append(dict(ply=ply, frame=f["frame"], issues=issues,
                             diagnostics=diagnostics))
            previous, before = current, after
        if progress:
            progress("Checking ply " + str(ply), ply + 1, len(decisions))
    report = dict(signature=signature(session), rows=rows, created=games.now(), reviews={})
    path = session.path / "sync.json"
    if path.exists():
        old = library.read(path)
        if old["signature"] == report["signature"] and old["rows"] == rows:
            report["reviews"] = old["reviews"]
    if save:
        library.save(path, report)
    return report


def current(session):
    path = session.path / "sync.json"
    if path.exists():
        report = library.read(path)
        if report["signature"] == signature(session):
            return report


def require_review(session):
    report = current(session)
    if not report or any(any(blocking(issue) for issue in r["issues"])
                         and str(i) not in report["reviews"] for i, r in enumerate(report["rows"])):
        raise ValueError("Run the sync check and resolve flagged photos before publishing.")


def review(session, body):
    path = session.path / "sync.json"
    report = library.read(path)
    if (games.receipt_path(session.meta["id"]).exists() or report["signature"] != signature(session)
            or body.get("version") != library.digest(report)):
        raise ValueError("Session or review changed. Run the check or refresh.")
    index, choice, note = body.get("row"), body.get("choice"), body.get("note")
    if (type(index) is not int or not 0 <= index < len(report["rows"])
            or choice not in ("retain", "exclude") or not isinstance(note, str) or not 0 < len(note.strip()) <= 500
            or (choice == "retain" and report["rows"][index]["frame"] is None)):
        raise ValueError("Choose an existing photo to retain, or exclude the entry, and explain why.")
    report["reviews"][str(index)] = dict(choice=choice, note=note.strip(), time=games.now())
    library.save(path, report)
    return {"saved": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", help="Guided session ID or data/sessions/<id>")
    args = parser.parse_args()
    session = games.Session.load(Path(args.session).name)
    result = run(session, save=False)
    print(json.dumps(result, indent=2))
    return int(any(row["issues"] and str(i) not in result["reviews"] for i, row in enumerate(result["rows"])))


if __name__ == "__main__":
    raise SystemExit(main())
