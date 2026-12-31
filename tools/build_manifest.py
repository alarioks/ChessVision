"""Freeze a metadata-only physical pilot release from verified local DVC sources."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

import chess
import cv2

from chessvision.config import CLASSES
from chessvision.labels import labels_for_fen
from tools import check_session, storage
from tools.lab import games, library


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def build(dest, keys):
    if dest.exists() or len(keys) != len(set(keys)):
        raise ValueError("Use a new release directory and unique session IDs.")
    rows, sources, seen, groups = [], {}, {}, {}
    counts = defaultdict(Counter)
    pilot = {item["game_id"]: item for item, _, _ in games.pilots().values()}
    revision = subprocess.check_output(["git", "rev-parse", "HEAD:tools/build_manifest.py"], text=True).strip()
    if hashlib.sha1(b"blob " + str(len(code := Path(__file__).read_bytes())).encode() + b"\0" + code).hexdigest() != revision:
        raise ValueError("Commit the manifest builder before freezing.")
    for key in sorted(keys):
        session = games.Session.load(key)
        m, folder = session.meta, session.path
        session.check_files()
        source = library.read(Path("storage/catalog") / (str(folder) + ".json"))
        inventory = storage.inventory(folder)
        if not m["complete"] or inventory != source["files"]:
            raise ValueError(f"Incomplete session or catalog mismatch: {key}")
        item = pilot[m["game_id"]]
        if (m["split"], m["lighting"]) != (item["split"], item["lighting"]):
            raise ValueError(f"Pilot assignment mismatch: {key}")
        pointer = Path(str(folder) + ".dvc").read_text()
        version = re.search(r"md5: ([a-f0-9]{32}\.dir)", pointer).group(1)
        report = check_session.current(session)
        if (folder / "sync.json").exists() and not report:
            raise ValueError(f"Stale sync report: {key}")
        excluded = {r["frame"] for i, r in enumerate(report["rows"])
                    if report["reviews"].get(str(i), {}).get("choice") == "exclude"} if report else set()
        groups[m["game_id"]] = m["split"]
        sources[key] = dict(path=str(folder), version=version, game=m["file"], split=m["split"],
                            inputs={k:v[1] for k,v in inventory.items() if "/" not in k},
                            withdrawn=m["withdrawn"], skipped=[d["ply"] for d in m["decisions"] if not d["frames"]],
                            excluded=sorted(i for i in excluded if i is not None))
        for decision in m["decisions"]:
            ply = decision["ply"]
            step = session.steps[ply]
            board = chess.Board(step["fen"])
            labels = [CLASSES[int(x)] for x in labels_for_fen(step["fen"])]
            if labels != [p.symbol() if (p := board.piece_at(i)) else "empty" for i in chess.SQUARES]:
                raise ValueError("Class convention mismatch")
            for f in decision["frames"]:
                idx = f["frame"]
                if idx in excluded:
                    continue
                path = games.frame_path(folder, idx)
                digest = inventory[str(path.relative_to(folder))][1]
                if digest in seen and seen[digest] != m["split"]:
                    raise ValueError("Duplicate image across splits")
                seen[digest] = m["split"]
                image = cv2.imread(str(path))
                lock = session.board_for_frame(idx)
                if image is None or list(image.shape[:2][::-1]) != lock["image_size"]:
                    raise ValueError(f"Image decode or geometry size mismatch: {path}")
                geometry = "board.json"
                for n, entry in enumerate(m.get("relocks", [])):
                    if idx >= entry["first_frame"]:
                        geometry = f"session.json#/relocks/{n}/board"
                rows.append(dict(sample_id=f"{key}/{idx:04d}", source_kind="physical", collection_version=version,
                                 path=str(path), sha256=digest, session=key, game_id=m["game_id"], split=m["split"],
                                 frame=idx, ply=ply, uci=step["uci"], fen=step["fen"], orientation="a1-h8",
                                 labels=" ".join(labels), geometry_ref=f"{folder}/{geometry}", camera_position=m["position"],
                                 lighting=m["lighting"], chess_set=m["chess_set"], capture_revision=m["revision"],
                                 label_revision=revision, visibility_ref=""))
                counts[m["split"]].update(labels)
    if set(groups) != set(pilot) or any(set(counts[s]) != set(CLASSES) for s in ("train","val")):
        raise ValueError("Missing pilot game or class")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        out = Path(tmp) / "release"
        out.mkdir()
        with (out / "manifest.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
        write_json(out / "split.json", {s:[r["sample_id"] for r in rows if r["split"] == s] for s in counts})
        write_json(out / "sources.json", sources)
        write_json(out / "release.json", dict(id=dest.name, builder_blob=revision, classes=CLASSES,
                   class_counts=counts, frames=Counter(r["split"] for r in rows), unique_images=len(seen),
                   hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir())}))
        out.rename(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("sessions", nargs="+")
    args = parser.parse_args()
    build(args.destination, args.sessions)
