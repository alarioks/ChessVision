"""Inspect, register and restore small physical or synthetic source collections on M1."""
import base64
from contextlib import nullcontext
from collections import Counter
import fcntl
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import chess
import cv2
import numpy as np

from chessvision.config import CLASSES, BORDER_PX, SQUARE_PX
from chessvision.labels import labels_for_fen
from tools import check_session, storage
from tools.lab import games, library, recordings

ROOT = Path("data/sources")
INBOX = Path(".storage/dataset-inbox")
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,95}")
LIMIT = 32 * 1024**2


def safe(root, name):
    p = root / name
    if (not isinstance(name, str) or Path(name).is_absolute() or ".." in Path(name).parts
            or p.resolve() != Path.cwd() / p or not p.is_file()):
        raise ValueError("Missing or unsafe source file")
    return p


def required(data, key):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ValueError("Missing or invalid " + key)
    return value


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_image(path):
    if not 0 < path.stat().st_size <= LIMIT:
        raise ValueError("Unsupported image size")
    image = cv2.imread(str(path))
    if image is None:
        raise ValueError("Corrupt image")
    return image


def position(row):
    if "fen" in row:
        board = chess.Board(row["fen"])
        if " " in row["fen"] and not board.is_valid():
            raise ValueError("Invalid FEN position")
    else:
        mapping = row.get("pieces")
        if not isinstance(mapping, dict):
            raise ValueError("Missing FEN or square-to-piece mapping")
        board = chess.Board(None)
        for square, symbol in mapping.items():
            if symbol not in CLASSES[1:]:
                raise ValueError("Unmapped piece class")
            board.set_piece_at(chess.parse_square(square), chess.Piece.from_symbol(symbol))
    if board.pawns & (chess.BB_RANK_1 | chess.BB_RANK_8):
        raise ValueError("Invalid placement: pawn on last rank")
    if any(len(board.pieces(chess.KING, side)) != 1 for side in (True, False)):
        raise ValueError("Invalid placement: expected two kings")
    return board.board_fen()


class ConflictingSource(ValueError):
    """Conflicting evidence makes choosing either row unsafe."""


def synthetic(key):
    folder = INBOX / key
    data = json.loads(safe(folder, "source.json").read_text())
    meta = {k:required(data, k) for k in ("name", "version", "origin", "license")}
    meta["annotations_sha256"] = sha(folder / "source.json")
    if data.get("generator"):
        meta["generator"] = data["generator"]
    if not isinstance(data.get("samples"), list):
        raise ValueError("Expected a samples list")
    rows, rejected, ids = [], [], set()
    images = {}
    for i, r in enumerate(data["samples"]):
        try:
            if not isinstance(r, dict):
                raise ValueError("Expected a sample record")
            if r.get("uncertain"):
                raise ValueError("Source marked sample uncertain")
            identity = required(r, "id")
            if identity in ids:
                raise ValueError("Duplicate sample ID")
            ids.add(identity)
            path = safe(folder, required(r,"file"))
            image = read_image(path)
            digest = sha(path)
            if digest != r.get("sha256"):
                raise ValueError("Image checksum mismatch")
            fen = position(r)
            split = required(r,"split")
            corners = r.get("corners")
            if corners is not None:
                points = np.array([corners[k] for k in ("a8","h8","h1","a1")], np.float32)
                h,w = image.shape[:2]
                if (points.shape != (4,2) or not np.isfinite(points).all() or
                        (points < 0).any() or (points > [w,h]).any() or
                        not cv2.isContourConvex(points) or abs(cv2.contourArea(points)) < 16):
                    raise ValueError("Invalid board corners")
            if digest in images:
                if images[digest] != (split, fen, corners):
                    raise ConflictingSource("Duplicate image has conflicting split, placement or corners")
                raise ValueError("Duplicate image")
            images[digest] = (split,fen,corners)
            rows.append(dict(id=identity, file=str(path.relative_to(folder)), sha256=digest,
                             split=split, placement=fen, corners=corners, camera=r.get("camera"),
                             flat_crop=bool(corners), projected_crop=False))
        except ConflictingSource:
            raise
        except (ValueError, TypeError, KeyError, OSError) as e:
            rejected.append(dict(index=i, reason=str(e)))
    return folder, meta, rows, rejected


def guided(key, restored=None):
    original = library.session(key)
    session = games.Session.load(key, restored=restored)
    if not session.meta["complete"]:
        raise ValueError("Finish and archive this session first")
    session.check_files()
    folder = session.path
    inventory = library.read(storage.CATALOG / f"{original}.json")["files"]
    if storage.inventory(folder) != inventory:
        raise ValueError("Guided recording differs from the archived inventory")
    pointer = safe(original.parent, original.name + ".dvc")
    meta = dict(name=session.meta["name"], version=sha(pointer), origin=str(original),
                license="Owner collection", game_id=session.meta["game_id"], kind="physical")
    rows, rejected = [], []
    report = check_session.current(session)
    if (folder / "sync.json").exists() and not report:
        raise ValueError("Stale sync review")
    excluded = {r["frame"] for i,r in enumerate(report["rows"])
                if report["reviews"].get(str(i),{}).get("choice")=="exclude"} if report else set()
    for d in session.meta["decisions"]:
        if not d["frames"]:
            rejected.append(dict(ply=d["ply"], reason="Skipped position"))
        for f in d["frames"]:
            idx = f["frame"]
            if idx in excluded:
                rejected.append(dict(frame=idx, reason="Operator exclusion"))
                continue
            path = games.frame_path(folder,idx)
            name = str(path.relative_to(folder))
            lock = session.board_for_frame(idx)
            b,e = BORDER_PX, BORDER_PX+8*SQUARE_PX
            pts = np.float32([[[b,b],[e,b],[e,e],[b,e]]])
            corners = cv2.perspectiveTransform(pts,np.linalg.inv(np.asarray(lock["H"])))[0].tolist()
            rows.append(dict(id=f"{key}/{idx:04d}", file=name, sha256=inventory[name][1],
                             split=session.meta["split"], ply=d["ply"], placement=session.steps[d["ply"]]["fen"].split()[0],
                             corners=dict(zip(("a8","h8","h1","a1"),corners)), flat_crop=True, projected_crop=True,
                             camera="intrinsics.json", frame=idx))
    return folder, meta, rows, rejected


def preview(folder, row):
    image = read_image(safe(folder,row["file"]))
    if row["corners"]:
        points = np.float32([row["corners"][k] for k in ("a8","h8","h1","a1")])
        H = cv2.getPerspectiveTransform(points,np.float32([[0,0],[480,0],[480,480],[0,480]]))
        image = cv2.warpPerspective(image,H,(480,480))
        board = chess.Board(row["placement"])
        for sq in chess.SQUARES:
            x,y = 60*(sq%8),60*(7-sq//8)
            symbol = board.piece_at(sq)
            text = chess.square_name(sq)+" "+(symbol.symbol() if symbol else "-")
            cv2.putText(image,text,(x+2,y+14),0,.4,(0,0,0),3)
            cv2.putText(image,text,(x+2,y+14),0,.4,(255,255,255),1)
    else:
        h,w=image.shape[:2]
        image=cv2.resize(image,(max(1,int(w*480/max(h,w))),max(1,int(h*480/max(h,w)))))
    return base64.b64encode(cv2.imencode(".jpg",image)[1]).decode()


def handle(request):
    action = request["action"]
    if action in ("release-list", "release-draft", "release-freeze"):
        from tools import make_split
        if action == "release-list":
            return dict(releases=[p.stem for p in make_split.ROOT.glob("*.dvc")],
                        synthetic=[p.stem for p in make_split.SOURCES.glob("synthetic-*.dvc")])
        selected = request.get("synthetic", [])
        if action == "release-draft":
            return make_split.draft(selected, request.get("parent"), request.get("include_real", True), request.get("corrections"))[1]
        return make_split.freeze(request.get("name"), selected, request.get("fingerprint"),
                                 request.get("parent"), request.get("include_real", True), request.get("corrections"))
    if action == "registered":
        name = request.get("key")
        if not isinstance(name,str) or not re.fullmatch(r"(physical|synthetic)-[a-z0-9_-]+-[0-9a-f]{16}",name):
            raise ValueError("Invalid registered source ID")
        dest = ROOT / name
        with (nullcontext(dest) if dest.is_dir() else recordings.restored(dest)) as local:
            data = library.read(local/"source.json")
            ix = request.get("index",0)
            if type(ix)!=int or not 0<=ix<len(data["samples"]):
                raise ValueError("Invalid sample index")
            row=data["samples"][ix]
            folder=local/"images" if data["kind"]=="synthetic" else library.session(data["key"])
            with (nullcontext(folder) if folder.is_dir() else recordings.restored(folder)) as photos:
                if sha(safe(photos,row["file"]))!=row["sha256"]:
                    raise ValueError("Registered image checksum mismatch")
                return dict(metadata=data["metadata"],sample=row,preview=preview(photos,row),
                            index=ix,samples=len(data["samples"]),rejected_count=len(data["rejected"]))
    if action == "list":
        return dict(synthetic=sorted(p.parent.name for p in INBOX.glob("*/source.json")),
                    physical=sorted(p.stem for p in games.ROOT.glob("game-*.dvc")
                                    if library.SESSION_ID.fullmatch(p.stem)),
                    registered=sorted(p.stem for p in ROOT.glob("*.dvc")),
                    free_gib=shutil.disk_usage(".").free//1024**3)
    key, kind = request["key"],request["kind"]
    if not ID.fullmatch(key) or kind not in ("physical","synthetic"):
        raise ValueError("Invalid source selection")
    if action not in ("inspect","register"):
        raise ValueError("Unknown source action")
    if kind == "physical":
        original = library.session(key)
        with (nullcontext(original) if original.exists() else recordings.restored(original)) as folder:
            return import_source(request, kind, key, guided(key, restored=folder))
    return import_source(request, kind, key, synthetic(key))


def import_source(request, kind, key, prepared):
    action = request["action"]
    folder,meta,rows,rejected = prepared
    content = dict(kind=kind, key=key, metadata=meta, samples=rows, rejected=rejected, classes=CLASSES)
    if not rows:
        raise ValueError("No usable samples: "+str(rejected[:3]))
    fingerprint = library.digest(content)
    dest = ROOT / (kind+"-"+key+"-"+fingerprint[:16])
    counts=Counter()
    for row in rows:
        counts.update(CLASSES[int(i)] for i in labels_for_fen(row["placement"]))
    ix = request.get("index",0)
    if type(ix)!=int or not 0<=ix<len(rows):
        raise ValueError("Invalid sample index")
    info = dict(id=dest.name, fingerprint=fingerprint, metadata=meta, samples=len(rows),
                counts=counts, rejected=rejected[:100], rejected_count=len(rejected),
                splits=Counter(r["split"] for r in rows), sample=rows[ix], index=ix)
    if action=="inspect":
        info["preview"]=preview(folder,rows[ix])
        return info
    if request.get("fingerprint")!=fingerprint:
        raise ValueError("Source changed. Inspect again before registering.")
    ROOT.mkdir(parents=True,exist_ok=True)
    with Path(".storage/dataset-register.lock").open("a") as stream:
        fcntl.flock(stream,fcntl.LOCK_EX)
        if not dest.exists():
            needed=sum((folder / r["file"]).stat().st_size for r in rows) if kind=="synthetic" else 0
            if shutil.disk_usage(ROOT).free < 4*needed + 128*1024**2:
                raise ValueError("Insufficient M1 space for staging and restore")
            with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                stage=Path(tmp)/"source"
                library.save(stage/"source.json",content)
                if kind=="synthetic":
                    for row in rows:
                        src=safe(folder,row["file"])
                        target=stage/"images"/row["file"]
                        target.parent.mkdir(parents=True,exist_ok=True)
                        shutil.copyfile(src,target)
                        if sha(target)!=row["sha256"]:
                            raise ValueError("Image changed during import")
                    shutil.copyfile(folder/"source.json",stage/"original-annotations.json")
                    if sha(stage/"original-annotations.json") != meta["annotations_sha256"]:
                        raise ValueError("Annotations changed during import")
                stage.rename(dest)
        if library.read(dest/"source.json")!=content:
            raise ValueError("Existing source differs; preserve it for inspection")
        pointer=str(dest)+".dvc"
        if not Path(pointer).exists():
            subprocess.run(["dvc","add",str(dest)],check=True,stdout=subprocess.DEVNULL)
        subprocess.run(["dvc","push","-r","m1",pointer],check=True,stdout=subprocess.DEVNULL)
        with recordings.restored(dest) as restored:
            if storage.inventory(restored)!=storage.inventory(dest):
                raise ValueError("Restored source failed verification")
    return dict(id=dest.name, verified=True, samples=len(rows))


if __name__ == "__main__":
    import sys
    try:
        print(json.dumps(handle(json.load(sys.stdin))))
    except Exception as exc:
        print(json.dumps({"error":str(exc)[:400]}))
        sys.exit(1)
