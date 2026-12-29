"""Validate source partitions and freeze metadata-only dataset releases on M1."""
import csv
from contextlib import nullcontext
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import re
import subprocess
import tempfile

import chess

from chessvision.config import CLASSES
from tools.lab import library
from tools.lab.recordings import restored

ROOT = Path("data/releases")
SOURCES = Path("data/sources")
PILOT = ROOT / "physical-pilot-v1"
RELEASE_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}")
SOURCE_ID = re.compile(r"synthetic-[a-z0-9_-]+-[0-9a-f]{16}")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pointer(path):
    data = Path(str(path) + ".dvc").read_text()
    match = re.search(r"md5: ([0-9a-f]{32}\.dir)", data)
    if not match:
        raise ValueError("Missing DVC directory ID")
    return match.group(1)


def inputs(synthetic, include_real=True):
    pilot = list(csv.DictReader((PILOT / "manifest.csv").open()))
    split = json.loads((PILOT / "split.json").read_text())
    sources = json.loads((PILOT / "sources.json").read_text())
    if set(split["train"]) & set(split["val"]) or set(split["train"] + split["val"]) != {r["sample_id"] for r in pilot}:
        raise ValueError("Physical pilot split changed")
    refs = [dict(id="physical-pilot-v1", dvc=pointer(PILOT),
                 manifest_sha256=digest(PILOT / "manifest.csv"), split_sha256=digest(PILOT / "split.json"))] if include_real else []
    rows = []
    for row in (pilot if include_real else []):
        if row["split"] not in ("train", "val") or row["sample_id"] not in split[row["split"]]:
            raise ValueError("Physical pilot assignment mismatch")
        if sources[row["session"]]["split"] != row["split"]:
            raise ValueError("Physical game split mismatch")
        rows.append(dict(sample_id="real/" + row["sample_id"], source="physical-pilot-v1",
                         kind="physical", original_split=row["split"], split=row["split"],
                         game_group=row["game_id"], path=row["path"], sha256=row["sha256"],
                         placement=row["fen"].split()[0], geometry_ref=row["geometry_ref"],
                         source_revision=row["collection_version"], lighting=row["lighting"],
                         camera_position=row["camera_position"]))
    for name in synthetic:
        if not SOURCE_ID.fullmatch(name):
            raise ValueError("Invalid synthetic source ID")
        folder = SOURCES / name
        if not Path(str(folder) + ".dvc").is_file():
            raise ValueError("Synthetic source has no DVC pointer")
        with (nullcontext(folder) if folder.is_dir() else restored(folder)) as local:
            data = library.read(local / "source.json")
            if data["kind"] != "synthetic" or data["classes"] != CLASSES:
                raise ValueError("Incompatible synthetic source")
            refs.append(dict(id=name, dvc=pointer(folder), index_sha256=digest(local / "source.json")))
            for sample in data["samples"]:
                original = sample["split"]
                if original not in ("train", "val", "test"):
                    raise ValueError("Synthetic source has a non-training split")
                rows.append(dict(sample_id="synthetic/" + name + "/" + sample["id"],
                                 source=name, kind="synthetic", original_split=original,
                                 split=original, game_group=sample["id"],
                                 path=str(folder / "images" / sample["file"]),
                                 sha256=sample["sha256"], placement=sample["placement"],
                                 geometry_ref=str(folder / "source.json") + "#" + sample["id"],
                                 source_revision=refs[-1]["dvc"], lighting="", camera_position=""))
    return rows, refs


def check(rows):
    ids, hashes, groups = set(), {}, {}
    counts = defaultdict(Counter)
    shared_openings = set()
    for row in rows:
        sid, split, sha = row["sample_id"], row["split"], row["sha256"]
        if sid in ids:
            raise ValueError("Duplicate sample ID")
        ids.add(sid)
        if split not in ("train", "val", "test", "new_set"):
            raise ValueError("Unknown split")
        if row["kind"] == "synthetic" and split != row["original_split"]:
            raise ValueError("Synthetic split changed")
        if row["kind"] == "physical" and split != row["original_split"]:
            raise ValueError("Physical pilot split changed")
        if sha in hashes and hashes[sha] != split:
            raise ValueError("Duplicate image across splits")
        hashes[sha] = split
        group = row["kind"] + "/" + row["game_group"]
        if group in groups and groups[group] != split:
            raise ValueError("Related game split across partitions")
        groups[group] = split
        board = chess.Board(row["placement"])
        counts[split].update("empty" if p is None else p.symbol() for p in
                             (board.piece_at(square) for square in chess.SQUARES))
        if row["kind"] == "physical":
            shared_openings.add(board.board_fen())
    return dict(samples=Counter(r["split"] for r in rows),
                classes={s:dict(c) for s,c in counts.items()},
                unique_images=len(hashes), physical_unique_positions=len(shared_openings))


def draft(synthetic, parent=None, include_real=True, corrections=None):
    if type(include_real) is not bool or not isinstance(synthetic, list) or len(synthetic) != len(set(synthetic)):
        raise ValueError("Choose each source once")
    rows, refs = inputs(synthetic, include_real)
    if not rows:
        raise ValueError("Choose a source")
    corrections = corrections or {}
    if not isinstance(corrections, dict) or len(corrections) > 100:
        raise ValueError("Invalid corrections")
    for row in rows:
        if row["sample_id"] in corrections:
            corrected = corrections[row["sample_id"]]
            if not isinstance(corrected, str) or not chess.Board(corrected).is_valid():
                raise ValueError("Invalid corrected position")
            row["placement"] = chess.Board(corrected).board_fen()
    if set(corrections) - {r["sample_id"] for r in rows}:
        raise ValueError("Unknown correction sample")
    report = check(rows)
    report["sources"] = refs
    report["manifest_hash"] = library.digest([rows, refs])
    report["source_ids"] = synthetic
    report["include_real"] = include_real
    report["corrections"] = corrections
    report["source_counts"] = {source: dict(Counter(r["split"] for r in rows if r["source"] == source))
                               for source in sorted({r["source"] for r in rows})}
    report["split_membership"] = {split: [r["sample_id"] for r in rows if r["split"] == split]
                                   for split in ("train", "val", "test")}
    report["missing_labels"] = 0
    report["duplicate_images"] = len(rows) - report["unique_images"]
    report["storage_bytes"] = sum(len(json.dumps(r)) for r in rows)
    report["pilot_gaps"] = ["No physical test games", "Room light only in training",
                            "One physical camera position and chess set"]
    if parent:
        if not isinstance(parent, str) or not RELEASE_ID.fullmatch(parent):
            raise ValueError("Invalid parent release")
        previous = ROOT / parent
        if not Path(str(previous) + ".dvc").is_file():
            raise ValueError("Unknown parent release")
        with (nullcontext(previous) if previous.is_dir() else restored(previous)) as folder:
            prior = library.read(folder / "release.json")
        before = {source["id"]:source["dvc"] for source in prior.get("sources", [])}
        after = {source["id"]:source["dvc"] for source in refs}
        report["changes"] = dict(corrected_labels=sorted(k for k in corrections if prior.get("corrections", {}).get(k) != corrections[k]),
                                 added=sorted(after.keys()-before.keys()),
                                 removed=sorted(before.keys()-after.keys()),
                                 revised=sorted(k for k in before.keys() & after.keys()
                                                if before[k] != after[k]))
    return rows, report


def freeze(name, synthetic, fingerprint, parent=None, include_real=True, corrections=None):
    if not isinstance(name, str) or not RELEASE_ID.fullmatch(name):
        raise ValueError("Use a short release ID with lowercase letters, numbers or hyphens")
    destination = ROOT / name
    if destination.exists() or Path(str(destination) + ".dvc").exists():
        raise ValueError("Release ID already exists")
    rows, report = draft(synthetic, parent, include_real, corrections)
    if report["manifest_hash"] != fingerprint:
        raise ValueError("Draft changed. Inspect again")
    for source in report["sources"]:
        if source["id"] == "physical-pilot-v1":
            expected = source["manifest_sha256"]
            if digest(PILOT / "manifest.csv") != expected:
                raise ValueError("Physical manifest changed")
            continue
        folder = SOURCES / source["id"]
        with (nullcontext(folder) if folder.is_dir() else restored(folder)) as local:
            if digest(local / "source.json") != source["index_sha256"]:
                raise ValueError("Source index changed")
            catalog = library.read(local / "source.json")
            for sample in catalog["samples"]:
                image = local / "images" / sample["file"]
                if digest(image) != sample["sha256"]:
                    raise ValueError("Source image changed")
    if parent is not None and not (isinstance(parent, str) and RELEASE_ID.fullmatch(parent)
                                    and Path(str(ROOT / parent) + ".dvc").exists()):
        raise ValueError("Unknown parent release")
    report.update(id=name, parent=parent, code_revision=subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True).strip(),
        label_recipe="python-chess FEN placement; a1 through h8; classes in chessvision.config")
    ROOT.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        folder = Path(tmp) / "release"
        folder.mkdir()
        with (folder / "manifest.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        (folder / "split.json").write_text(json.dumps(
            {split:[r["sample_id"] for r in rows if r["split"] == split]
             for split in ("train", "val", "test")}, sort_keys=True) + "\n")
        report["file_hashes"] = {p.name:digest(p) for p in folder.iterdir()}
        (folder / "release.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        folder.rename(destination)
    pointer_path = str(destination) + ".dvc"
    subprocess.run(["dvc", "add", str(destination)], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["dvc", "push", "-r", "m1", pointer_path], check=True, stdout=subprocess.DEVNULL)
    with restored(destination) as copy:
        for p in destination.iterdir():
            if digest(copy / p.name) != digest(p):
                raise ValueError("Fresh DVC restore differs")
    return report
