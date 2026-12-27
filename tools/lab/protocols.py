"""Named Step 5.13 instructions and validated, operator-supplied annotations."""

from __future__ import annotations

from datetime import datetime
import math
import re
from secrets import token_hex
import subprocess

from chessvision.config import square_index, square_name


TESTS = {
    "baseline": ("Baseline", "Measure camera noise while nothing changes.", [
        (30, "Leave the board completely untouched.")]),
    "move": ("Piece move", "Check whether both ends of a move are highlighted.", [
        (5, "Keep the board clear."), (10, "Make the move and withdraw your hand."),
        (30, "Leave the new position untouched.")]),
    "hand": ("Stationary hand", "See whether covered squares stay flagged when your hand stops moving.", [
        (5, "Keep the board clear."), (10, "Bring your hand over the pieces."),
        (20, "Hold your hand still. Leave every piece in place."),
        (25, "Remove your hand."), (30, "Keep the board clear.")]),
    "pause": ("Pause mid-move", "Compare a pause while holding a piece with the completed move.", [
        (5, "Keep the board clear."), (10, "Pick up the piece."),
        (20, "Pause with the piece in your hand above the board."),
        (25, "Finish the move and withdraw your hand."), (30, "Leave the new position untouched.")]),
    "beside": ("Object beside board", "Test a change at the rim while the playing area stays readable.", [
        (5, "Keep the board clear."), (10, "Put an object beside the board. Avoid shadows."),
        (20, "Leave the object in place with your hands clear."),
        (25, "Remove the object."), (30, "Keep the board clear.")]),
    "shadow": ("Shadow", "See how a local shadow affects visible squares.", [
        (5, "Keep the board clear."), (10, "Cast a shadow without hiding the pieces."),
        (20, "Keep the shadow still and the pieces visible."),
        (25, "Remove the shadow."), (30, "Keep the board clear.")]),
    "overlap": ("Object overlap", "Check what happens when an object hides part of the board.", [
        (5, "Keep the board clear."), (10, "Cover part of the playing area without moving pieces."),
        (20, "Leave the object still."), (25, "Remove the object."),
        (30, "Keep the board clear.")]),
    "custom": ("Custom capture", "Choose a duration and describe your own test in Notes.", []),
}
TOOLS = {
    "motion": ("Motion & stillness", "Compare consecutive frames."),
    "squares": ("Square changes", "Compare with the reference after lighting correction."),
    "edge": ("Edge activity", "Check the area around the board."),
    "pilot": ("Readability pilot", "Check a fixed position. A real move can also fail."),
}
LABELS = {
    "unchanged": "Readable · unchanged",
    "move": "Readable · move complete",
    "shadow": "Readable · shadow",
    "obstructed": "Obstructed",
    "uncertain": "Uncertain",
}


def text(value, limit=2000):
    if not isinstance(value, str) or len(value) > limit or "\x00" in value:
        raise ValueError(f"Enter text up to {limit} characters.")
    return value.strip()


def squares(value):
    tokens = text(value, 512).lower().replace(",", " ").split()
    return [square_name(i) for i in sorted({square_index(name) for name in tokens})]


def empty_indices(value):
    indices = [square_index(s) for s in squares(value)]
    if len({(i // 8 + i % 8) % 2 for i in indices}) < 2:
        raise ValueError("Include empty squares of both colours, such as a3 and b3.")
    return indices


def revision():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def setup(body):
    name = text(body.get("name"), 80)
    if not name or not name.isprintable():
        raise ValueError("Give the experiment a name on one line.")
    kind = text(body.get("test"), 24)
    if kind not in TESTS:
        raise ValueError("Select a test.")
    if body.get("confirmed") is not True:
        raise ValueError("Confirm that the board is clear and the lighting controls are empty.")
    empty = [square_name(i) for i in empty_indices(body.get("empty"))]
    move = text(body.get("move", ""), 16).lower() if kind in ("move", "pause") else ""
    if kind in ("move", "pause"):
        move = re.sub(r"[\s→-]", "", move)
        if not re.fullmatch(r"[a-h][1-8][a-h][1-8]", move) or move[:2] == move[2:]:
            raise ValueError("Use two distinct squares, for example e2 e4.")
        if move[:2] in empty or move[2:] in empty:
            raise ValueError("Remove the move squares from the empty controls.")
    seconds = body.get("seconds") if kind == "custom" else 30
    if type(seconds) is not int or not 5 <= seconds <= 120:
        raise ValueError("Choose a whole number of seconds from 5 to 120.")
    steps = TESTS[kind][2] or [(3, "Keep the board clear."), (seconds, "Perform your test.")]
    return {
        "id": f"lab-{datetime.now():%Y%m%d-%H%M%S}-{token_hex(4)}",
        "name": name, "test": kind, "seconds": seconds, "empty": empty, "move": move,
        "notes": text(body.get("notes", "")), "steps": steps, "revision": revision(),
    }


def review(body, times):
    intervals = body.get("intervals")
    if not isinstance(intervals, list) or len(intervals) > 100:
        raise ValueError("Use at most 100 intervals per recording.")
    reviewed = []
    for interval in intervals:
        if not isinstance(interval, dict) or text(interval.get("label")) not in LABELS:
            raise ValueError("Choose a visibility label for every interval.")
        start, end = interval.get("start"), interval.get("end")
        if not all(type(t) in (float, int) and 0 <= t <= 121 and math.isfinite(t) for t in (start, end)):
            raise ValueError("Use seconds from this recording.")
        if end < start or not any(start <= t <= end for t in times):
            raise ValueError("Each interval must contain at least one captured frame.")
        affected = squares(interval.get("squares", ""))
        label = text(interval["label"])
        if label == "unchanged" and affected:
            raise ValueError("Leave affected squares blank for an unchanged position.")
        reviewed.append({"start": start, "end": end, "label": label, "squares": " ".join(affected)})
    reviewed.sort(key=lambda x: x["start"])
    if any(a["end"] >= b["start"] for a, b in zip(reviewed, reviewed[1:])):
        raise ValueError("Intervals include both endpoints. Adjust the times so they do not overlap.")
    return {"notes": text(body.get("notes", "")), "intervals": reviewed}


def analysis_options(body, count):
    selected = body.get("tools")
    if not isinstance(selected, list) or not selected or not all(
            isinstance(tool, str) and tool in TOOLS for tool in selected):
        raise ValueError("Choose one or more available analysis tools.")
    ref = body.get("reference", 0)
    if type(ref) is not int or not 0 <= ref < count:
        raise ValueError("Choose a reference frame from this capture.")
    align, region = body.get("alignment", "updated"), body.get("region", "whole")
    if align not in ("fixed", "updated") or region not in ("whole", "centre", "base"):
        raise ValueError("Invalid board alignment or scoring region.")
    return {"tools": [t for t in TOOLS if t in selected], "reference": ref,
            "alignment": align, "region": region}
