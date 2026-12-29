"""Stage Wölflein and Arandjelović's OSF render dataset on M1 for Datasets → Sources."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile
import zipfile

import chess

from tools.dataset_sources import INBOX

ORIGIN = "https://osf.io/xf3ka/"
CACHE = Path(".storage/chesscog-osf")
# Checksums from the OSF file records, https://api.osf.io/v2/nodes/xf3ka/files/osfstorage/
FILES = {
    "train.z01": ("np56u", "f133f56059bdf2be5f6a33db4c14d11525c5f8c6dd91c46bf93e2c73dda771f5"),
    "train.zip": ("z5vgm", "f3a13eb4753f5c0d00f6691747efa9e07ef072a82ba5da16e9e668cb346ac7c4"),
    "val.zip": ("ydtcs", "b26e2747b8016a3fa8ad16e4567e00d9d6237c8e229c445de9b8ea3c761b9f54"),
    "test.zip": ("7p69s", "d6b2a56d66673f13854d43b3ee3d078438b25074b014ec7604479f97bd000711"),
}


def checksum(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024**2), b""):
            h.update(block)
    return h.hexdigest()


def archive_file(name):
    file_id, expected = FILES[name]
    path = CACHE / name
    if not path.exists():
        tmp = path.with_suffix(path.suffix + ".download")
        subprocess.run(["curl", "-fLsS", "--retry", "3", "-o", str(tmp),
                        f"https://osf.io/download/{file_id}/"], check=True)
        if checksum(tmp) != expected:
            raise ValueError(f"OSF checksum mismatch: {tmp}")
        tmp.replace(path)
    elif checksum(path) != expected:
        raise ValueError(f"OSF checksum mismatch: {path}")
    return path


def annotation(label):
    board = chess.Board(label["fen"])
    expected = {chess.square_name(s): p.symbol() for s, p in board.piece_map().items()}
    pieces = {p["square"]: p["piece"] for p in label["pieces"]}
    if pieces != expected or len(pieces) != len(label["pieces"]):
        raise ValueError("Piece boxes disagree with FEN")
    points = sorted(label["corners"], key=lambda point: point[1])
    if len(points) != 4 or type(label["white_turn"]) is not bool:
        raise ValueError("Invalid corner or viewpoint metadata")
    clockwise = sorted(points[:2]) + sorted(points[2:], reverse=True)
    names = ("a8", "h8", "h1", "a1") if label["white_turn"] else ("h1", "a1", "a8", "h8")
    return dict(zip(names, clockwise))


def stage(splits, limit):
    key = "chesscog-osf-" + "-".join(splits) + ("-all" if limit is None else f"-{limit}")
    dest = INBOX / key
    if dest.exists():
        raise ValueError(f"Already staged: {dest}. Inspect it in Datasets.")
    CACHE.mkdir(parents=True, exist_ok=True)
    INBOX.mkdir(parents=True, exist_ok=True)
    samples = []
    with tempfile.TemporaryDirectory(dir=INBOX) as tmp:
        root = Path(tmp) / "package"
        root.mkdir()
        for split in splits:
            path = archive_file(split + ".zip")
            if split == "train":
                archive_file("train.z01")
                path = Path(tmp) / "train-joined.zip"
                subprocess.run(["zip", "-q", "-s", "0", str(CACHE / "train.zip"),
                                "--out", str(path)], check=True)
            with zipfile.ZipFile(path) as archive:
                paths = sorted(n for n in archive.namelist() if re.fullmatch(split + r"/[0-9]+\.json", n))
                if not paths:
                    raise ValueError(f"No annotated boards found in {path}")
                if limit and len(paths) > limit:
                    paths = [paths[i * len(paths) // limit] for i in range(limit)]
                for name in paths:
                    label = json.loads(archive.read(name))
                    identifier = PurePosixPath(name).with_suffix("").as_posix()
                    filename = identifier + ".png"
                    image = archive.read(filename)
                    out = root / filename
                    out.parent.mkdir(exist_ok=True)
                    out.write_bytes(image)
                    samples.append(dict(id=identifier, file=filename, split=split, fen=label["fen"],
                                        sha256=hashlib.sha256(image).hexdigest(), corners=annotation(label),
                                        camera=label["camera"], original_annotation=label))
        data = dict(name="Chesscog · rendered game states", version="OSF 2021",
                    origin=ORIGIN, license="CC BY 4.0 · Georg Wölflein and Ognjen Arandjelović",
                    license_url="https://creativecommons.org/licenses/by/4.0/",
                    adaptation="Original PNGs; normalized corner names and square labels.",
                    archive_sha256={k:v[1] for k,v in FILES.items() if k.split(".")[0] in splits},
                    samples=samples)
        (root / "source.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
        root.rename(dest)
    print(f"Staged {len(samples)} boards in {dest}. Open Datasets → Sources → Import synthetic.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--splits", nargs="+", choices=["train","val","test"], default=["train","val","test"])
    parser.add_argument("--limit-per-split", type=int)
    args = parser.parse_args()
    if args.limit_per_split is not None and args.limit_per_split < 1:
        parser.error("The limit must be positive")
    stage(list(dict.fromkeys(args.splits)), args.limit_per_split)
