"""Experiment IDs, immutable captures, and small, versioned analysis reports."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
from secrets import token_hex

from tools.storage import target


RESULTS = Path("results/step-5-change-detection/experiments")
STATE = Path(".storage/experiments")
RUN_ID = re.compile(r"lab-\d{8}-\d{6}-[0-9a-f]{8}")
SESSION_ID = re.compile(r"game-\d{8}-\d{6}-[0-9a-f]{8}")
VERSION = re.compile(r"analysis-\d{8}-\d{6}-\d{6}")
DISPLAY_ID = re.compile(r"(?:lab-\d{8}-\d{6}-[0-9a-f]{8}|arc-[0-9a-f]{24})")
EXPORTS = {"analysis.json", "scores.csv", "report.md", "review.json", "plot.svg"}


def checked_id(value):
    if not isinstance(value, str) or not RUN_ID.fullmatch(value):
        raise ValueError("Invalid experiment ID.")
    return value


def raw(key):
    return target(f"data/experiments/{checked_id(key)}")


def session(key):
    if not isinstance(key, str) or not SESSION_ID.fullmatch(key):
        raise ValueError("Invalid guided session ID.")
    return target(f"data/sessions/{key}")


def folder(key):
    path = RESULTS / checked_id(key)
    if path.resolve() != Path.cwd() / path:
        raise ValueError("Unexpected link in the experiment folder.")
    return path


def safe_file(parent, name):
    path = parent / name
    if path.resolve() != Path.cwd() / path or not path.is_file():
        raise FileNotFoundError("That file is unavailable.")
    return path


def read(path):
    if path.is_symlink():
        raise ValueError("Unexpected link in the experiment.")
    return json.loads(path.read_text())


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}-{token_hex(4)}.tmp")
    try:
        temp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def display_path(key):
    if not isinstance(key, str) or not DISPLAY_ID.fullmatch(key):
        raise ValueError("This entry cannot be managed.")
    path = STATE / "display" / f"{key}.json"
    if path.resolve() != Path.cwd() / path:
        raise ValueError("Unexpected link in the experiment settings.")
    return path


def display(key):
    path = display_path(key)
    return read(path) if path.is_file() else {}


def checked_name(value):
    if not isinstance(value, str) or any(c in value for c in "\r\n"):
        raise ValueError("Enter an experiment name on one line.")
    value = value.strip()
    if not 1 <= len(value) <= 80 or not value.isprintable():
        raise ValueError("Enter an experiment name of 1–80 characters on one line.")
    return value


def change_display(key, changes):
    settings = dict(display(key), **changes)
    save(display_path(key), settings)
    return settings


def with_display(info, settings):
    return dict(info, name=settings.get("name", info["name"]), renamed="name" in settings,
                trashed=settings.get("trashed", False))


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def frame_file(key, index):
    if type(index) is not int or index < 0:
        raise ValueError("Invalid frame number.")
    return safe_file(raw(key), f"frames/frame_{index:06d}.png")


def index_recording(key):
    source = raw(key)
    meta = read(source / "experiment.json")
    times, size = [], 0
    with safe_file(source, "frames.csv").open(newline="") as f:
        for i, row in enumerate(csv.DictReader(f)):
            frame = frame_file(key, i)
            stamp = float(row["elapsed_s"])
            if (int(row["frame"]) != i or row["file"] != frame.relative_to(source).as_posix()
                    or not math.isfinite(stamp) or stamp < 0 or (times and stamp <= times[-1])):
                raise ValueError("Frame order or timestamps are invalid.")
            times.append(stamp)
            size += frame.stat().st_size
    if not times or len(times) != meta["frames"] or key != meta["id"]:
        raise ValueError("Incomplete capture. The original files were preserved.")
    meta.update(times=times, bytes=size)
    if not (folder(key) / "capture.json").exists():
        save(folder(key) / "capture.json", meta)
    return meta


def capture(key):
    path = folder(key) / "capture.json"
    if not path.exists() and (raw(key) / "experiment.json").is_file():
        return index_recording(key)
    return read(path)


def versions(key):
    return sorted((p.name for p in folder(key).glob("analysis-*")
                   if VERSION.fullmatch(p.name) and not p.is_symlink()
                   and (p / "analysis.json").is_file()), reverse=True)


def export_file(key, version, name):
    if not VERSION.fullmatch(version) or name not in EXPORTS:
        raise ValueError("Unknown report.")
    return safe_file(folder(key) / version, name)


def annotations(key):
    path = folder(key) / "review.json"
    return read(path) if path.exists() else {"notes": "", "intervals": []}


def receipt_path(key):
    return STATE / f"{checked_id(key)}.json"


def describe(key, *, detail=False):
    meta = capture(key)
    history = versions(key)
    review = annotations(key)
    receipt = read(receipt_path(key)) if receipt_path(key).is_file() else None
    latest = history[0] if history else None
    stale = bool(latest and read(export_file(key, latest, "review.json")) != review)
    local = raw(key).is_dir()
    published = bool(receipt and ((not local and receipt.get("released_at")) or
                                 (receipt["analysis"] == latest and receipt["review"] == digest(review))))
    info = dict(meta, local=local, latest=latest, stale=stale, published=published)
    if detail:
        info.update(history=history, review=review, receipt=receipt)
    else:
        del info["times"], info["steps"], info["notes"], info["empty"]
    return with_display(info, display(key))


def experiments():
    # A restart between the atomic recording rename and indexing is recoverable.
    names = {p.parent.name for p in RESULTS.glob("lab-*/capture.json")}
    names.update(p.parent.name for p in Path("data/experiments").glob("lab-*/experiment.json"))
    items, errors = [], []
    for key in sorted(names, reverse=True):
        if not RUN_ID.fullmatch(key):
            continue
        try:
            items.append(describe(key))
        except (OSError, ValueError, KeyError, TypeError):
            errors.append(key)
    return {"items": sorted(items, key=lambda r: r["captured_at"], reverse=True),
            "unavailable": errors}


def new_version():
    return datetime.now(timezone.utc).strftime("analysis-%Y%m%d-%H%M%S-%f")
