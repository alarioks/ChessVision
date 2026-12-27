"""Read legacy recording formats on M1. Nothing here runs when browsing the catalog."""

from __future__ import annotations

from contextlib import contextmanager
import csv
from dataclasses import replace
import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

from tools.lab import catalog, library

MAX_FILE = 32 * 1024**2
# The board stayed in the final guided position during the Step 5.10 recording.
EDGE_POSITION = "6k1/r1Nn1ppp/nq1B2b1/4p3/4P1P1/Q2P1N1P/5P2/2R3K1"
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR"
AFTER_E4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR"


@contextmanager
def restored(path):
    """Temporary working tree and independent DVC cache, both on M1."""
    remote = subprocess.check_output(["dvc", "config", "remote.m1.url"], text=True).strip()
    if not Path(remote).is_absolute() or not Path(remote).is_dir():
        raise ValueError("Configure the local m1 DVC object store on M1.")
    library.STATE.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=library.STATE.parent, prefix="restore-") as tmp:
        pointer = Path(f"{path}.dvc")
        if pointer.is_symlink() or not pointer.is_file():
            raise ValueError("Missing DVC pointer.")
        (Path(tmp) / path.parent).mkdir(parents=True)
        shutil.copyfile(pointer, Path(tmp) / pointer)
        for args in (["init", "--no-scm"], ["remote", "add", "-d", "m1", remote],
                     ["pull", str(pointer)]):
            subprocess.run(["dvc", *args], check=True, cwd=tmp, timeout=1500)
        yield Path(tmp) / path


@contextmanager
def source(entry, request):
    # Reject invalid or stale jobs before any DVC work. A partial or modified
    # working tree fails verification rather than being overwritten by a pull.
    selection(entry.info, request)
    if request.get("fingerprint") != entry.info["fingerprint"]:
        raise ValueError("The recording inventory changed. Refresh the catalog and retry.")
    if entry.path.exists():
        yield entry
    else:
        with restored(entry.path) as folder:
            yield replace(entry, restored=folder)


def verified(entry, name):
    """Only read inventoried, regular files. Check each payload before it leaves M1."""
    if name not in entry.files or Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError("The selected file is missing from the recording inventory.")
    size, digest = entry.files[name]
    path = library.safe_file(entry.restored or entry.path, name)
    if not 0 < size <= MAX_FILE or path.stat().st_size != size:
        raise ValueError(f"Unexpected file size for {name}. Check the original on M1.")
    data = path.read_bytes()
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch for {name}. Check the original on M1.")
    return data


def read_csv(entry, name):
    return list(csv.DictReader(io.StringIO(verified(entry, name).decode())))


def read_json(entry, name):
    return json.loads(verified(entry, name))


def empty_squares(fen):
    ranks = fen.split()[0].split("/")
    squares = "".join("." * int(c) if c.isdigit() else c for rank in reversed(ranks) for c in rank)
    if len(ranks) != 8 or len(squares) != 64:
        raise ValueError("Unexpected recorded position.")
    return ["abcdefgh"[i % 8] + str(i // 8 + 1) for i, piece in enumerate(squares) if piece == "."]


def edge_review():
    path = catalog.STEP5 / "readability_windows.csv"
    review = {"notes": "Step 5.13 reviewed windows from readability_windows.csv.", "intervals": []}
    if not catalog.valid_file(path):
        raise ValueError("The Step 5.13 review is missing from M1.")
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            label = row["label"]
            review["intervals"].append({"start": float(row["start_s"]), "end": float(row["end_s"]),
                                        "label": "unchanged" if label == "readable" else label,
                                        "condition": row["condition"], "squares": ""})
    return review


def selection(info, request):
    """API indices are zero based. Move numbers are one based, with position 0 before play."""
    kind, count = info.get("replay"), info.get("frames", 0)
    if not kind or not count:
        raise ValueError("This collection has no supported recording for reanalysis.")
    moves = kind in ("guided", "pair")
    first = request.get("first", int(moves))
    last = request.get("last", count - 1)
    default = None if kind == "edge" else info.get("reference") or 0
    reference = request.get("reference", default)
    if (type(first) is not int or type(last) is not int or not int(moves) <= first <= last < count):
        raise ValueError("Choose an ordered range within the recording.")
    if moves:
        reference = first - 1
    elif reference is None and kind == "edge":
        pass  # Use the historic reference nearest 2 s, resolved only after reading frames.csv.
    elif type(reference) is not int or not 0 <= reference < count:
        raise ValueError("Choose a valid reference frame.")
    return {"first": first, "last": last, "reference": reference}


def prepare(entry, request):
    """Return small replay metadata and the source names. Never buffer a recording."""
    info = entry.info
    bounds = selection(info, request)
    kind = info["replay"]
    meta = dict(info, **bounds, review={"intervals": [], "notes": ""}, move="", stopped_early=False)
    times = []
    if kind in ("lab", "timed", "guided"):
        meta["board"] = read_json(entry, "board.json")
        meta["image_size"] = read_json(entry, "intrinsics.json")["image_size"]
    if kind in ("lab", "timed", "edge"):
        rows = read_csv(entry, "frames.csv")
        files = [r["file"] for r in rows]
        if kind == "edge":
            times = [max(0., float(r["seconds"])) for r in rows]
            meta["image_size"] = read_json(entry, "session.json")["resolution"]
            meta.update(empty=empty_squares(EDGE_POSITION), review=edge_review())
            if meta["reference"] is None:
                meta["reference"] = min(range(len(times)), key=lambda i: abs(times[i] - 2))
        else:
            times = [float(r["elapsed_s"]) for r in rows]
            if any(int(r["frame"]) != i for i, r in enumerate(rows)):
                raise ValueError("The stored frame numbers are out of order.")
            if kind == "lab":
                capture = read_json(entry, "experiment.json")
                if capture["id"] != entry.key or capture["frames"] != len(files):
                    raise ValueError("Recording metadata does not match the catalog.")
                meta.update(empty=capture["empty"], stopped_early=capture["stopped_early"],
                            move=capture["move"], review=library.annotations(entry.key))
            else:
                meta["empty"] = empty_squares(START)
    elif kind == "guided":
        guide = read_json(entry, "guided.json")
        records, steps = guide["records"], guide["steps"]
        if (len(records) != len(steps) or not guide["finished"] or
                any(record["uci"] != step["uci"] for record, step in zip(records, steps))):
            raise ValueError("The guided move list is incomplete or inconsistent.")
        files = [guide["start"]] + [r["file"] for r in records]
        # This guided recorder predates the explicit warp-size fields. Revision
        # 533d0f5 used a 100 px square and 50 px border on the saved 900 px warp.
        meta["board"]["geometry"].setdefault("border_px", 50)
        meta["board"]["geometry"].setdefault("square_px", 100)
        meta["steps"] = steps
        meta["rebuild"] = [15]  # No new pre-move reference after the physical board rebuild.
    elif kind == "pair":
        files = ["before.png", "after.png"]
        meta["steps"] = [{"before": START, "after": AFTER_E4, "uci": "e2e4", "changed": [12, 28]}]
        meta["rebuild"] = []
    elif kind == "still":
        files = [f"still_{i:02d}.png" for i in range(info["frames"])]
        occupied = catalog.STILLS[entry.path.name][2].split()
        meta["empty"] = [file + str(8 - i) for i, rank in enumerate(occupied)
                         for file in "abcdefgh" if file not in rank]
    elif kind == "drift":
        rows = read_csv(entry, "camera.csv")
        files = [f"frame_{int(r['frame']):03d}.png" for r in rows]
        times = [float(r["elapsed_s"]) for r in rows]
    elif kind == "markers":
        if "start.png" in entry.files:
            files = ["start.png", "end.png"]
        elif "before.png" in entry.files:
            files = ["before.png", "after.png"]
        else:
            files = sorted(n for n in entry.files if n.startswith("frame_") and n.endswith(".png"))
    else:
        raise ValueError("Unsupported recording format.")
    if (len(files) != info["frames"] or len(set(files)) != len(files)
            or any(n not in entry.files or Path(n).suffix not in (".png", ".jpg") for n in files)):
        raise ValueError("The recorded frame list does not match the M1 inventory.")
    if times and (any(not math.isfinite(t) or t < 0 for t in times)
                  or any(b <= a for a, b in zip(times, times[1:]))):
        raise ValueError("Invalid recording timestamps.")
    if times:
        meta["times"] = times[meta["first"]:meta["last"] + 1]
    return meta, files


def indices(meta):
    """Send the reference once, even when it falls inside the selected range."""
    yield meta["reference"]
    for index in range(meta["first"], meta["last"] + 1):
        if index != meta["reference"]:
            yield index
