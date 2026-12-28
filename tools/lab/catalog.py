"""M1 catalog. Listing reads inventories and small descriptors only, never recordings."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import logging
from pathlib import Path
import re

from tools import storage
from tools.lab import library

STEP3 = Path("results/step-3-pi-benchmark")
STEP4 = Path("results/step-4-board-geometry")
STEP5 = library.RESULTS.parent
STEP6 = Path("results/step-6-data")
ARCHIVE_ID = re.compile(r"arc-[0-9a-f]{24}")
EXTENSIONS = {".md", ".png", ".svg", ".csv", ".json"}
# Group shared historical reports by the original study. A collection can
# participate in multiple studies. No match is inferred from similar dates.
DRIFT = STEP4 / "drift/drift-diagnosis.md"
SETUP = STEP4 / "camera-setup/camera_setup.md"
STILL = [STEP5 / ("change_still" + ext) for ext in (".md", ".png", ".csv")]
CANDIDATES = ["candidate_experiments.md", "candidate_workload.csv",
              "flag_count_sweep.csv", "legal_ranking.csv"]
EDGE = ["edge_band.md", "readability.md", "edge_band_scores.csv", "edge_band_threshold_sweep.csv",
        "readability_windows.csv", "readability_scores.csv", *CANDIDATES]
# Step 5.7 lists occupied files rank 8 through rank 1 and the first clear reference.
STILLS = {
    "specs-30deg": ("Specifications · 30°", 1, "acdefh abcdeg cfh e be cfh acdeg acdefh"),
    "field-30deg-20261223-184653": ("Field · 30°", 0, "acdegh abcdeh g f acfg acde abefh acegh"),
    "field-45deg-20261223-185007": ("Field · 45°", 4, "abdefh abfgh ef bcd ce f abdfgh abcdefh"),
    "field-overhead-20261223-191039": ("Field · overhead", 0, "adefh abcefgh adh f e acfgh abdgh acdeh"),
}
MOVES = ["moves-35mm-20261224-163633.csv", "change_moves.md", "change_moves.png", "change_moves_audit.png", "change_moves.csv",
         "change_moves_scores.csv", "change_moves_residuals.csv", *CANDIDATES]
STUDIES = {
    "still-35mm-20261224-1459": ("Still board · 2 minutes", "Baseline", "timed",
        ["change_still_live.md", "change_still_live.png", "change_still_live.csv",
         "change_lighting_pilot.md", "change_lighting_pilot.png", "change_lighting_pilot.csv",
         "change_lighting_cast.csv"]),
    "still-check-35mm-20261224-1458": ("Still board · short check", "Baseline", "timed",
        ["change_still_live.md", "change_lighting_cast.csv"]),
    "edge-band-20261224-194856": ("Hands, shadows and rim objects", "Obstruction", "edge", EDGE),
    "moves-35mm-20261224-163633": ("50 guided moves", "Piece moves", "guided", MOVES),
    "move-e2-e4-20261223-191925": ("Pawn move · e2 → e4", "Piece moves", "pair",
        ["change_e2e4.md", "change_e2e4.png", "change_e2e4.csv"]),
    "pi-archive-20261226-cv-next": ("Candidate workload files", "Supporting files", "", CANDIDATES),
    "pi-archive-20261226-cv510-X3PkYC": ("Hand test replay files", "Supporting files", "", EDGE),
    "pi-archive-20261226-ChessVision-recovery": ("Guided move retakes", "Recovery", "",
        ["change_moves.md", "moves-restore-14.png"]),
    "m1-legacy": ("Earlier M1 camera checks", "Camera checks", "", []),
    "pi-archive-20261226-camera": ("Pi camera checks", "Camera checks", "", []),
}
for key, title in {
    "lamp-35mm-20261224-160716": "Lamp on and off",
    "shadow-35mm-20261224-160821": "Partial shadow",
    "curtain-35mm-20261224-160958": "Curtain open and closed",
    "side-35mm-20261224-161115": "Lamp on the black side",
}.items():
    STUDIES[key] = (title, "Lighting", "timed", [
        "change_lighting.md", "change_lighting.png", "change_lighting_regions.png",
        f"{key}.csv", f"{key}-squares.csv", "change_lighting_summary.csv", "change_lighting_camera.csv"])
# Study reports without a single underlying DVC collection.
REPORTS = {
    "report-pi": ("Pi inference benchmarks", STEP3),
    "report-board": ("Board geometry and alignment", STEP4),
    "report-change": ("Change detection and readability", STEP5),
    "report-data": ("Training data and guided replay", STEP6),
}


def checked(key):
    if not isinstance(key, str) or not (ARCHIVE_ID.fullmatch(key) or library.RUN_ID.fullmatch(key)
                                       or key in REPORTS):
        raise ValueError("Invalid catalog entry.")
    return key


def short_id(name):
    return hashlib.sha256(name.encode()).hexdigest()[:24]


def identity(path):
    if path.parent == Path("data/experiments") and library.RUN_ID.fullmatch(path.name):
        return path.name
    return "arc-" + short_id(str(path))


def describe_path(path):
    """Return title, test, replay format and the original report associations."""
    name = path.name
    if path.parent == Path("data/experiments"):
        if name in STUDIES:
            title, test, replay, reports = STUDIES[name]
            return title, test, replay, [STEP5 / item for item in reports]
        if name in ("drift-makeshift-20261223-125528", "drift-rigid-20261223-133740",
                    "drift-rigid-20261223-133754"):
            mount = "Makeshift" if "makeshift" in name else "Rigid"
            return mount + " mount · drift", "Camera drift", "drift", [
                DRIFT, STEP4 / "drift/catalog_replay.md", *STILL]
        if name in ("empty-board-20261223-182511", "empty-board-20261223-182823"):
            return "Empty board · " + name[-6:-4] + "h" + name[-4:-2], "Marker visibility", "markers", STILL
        if name in ("pi-field-20261222", "pi-loose-artifacts-20261226"):
            return ("Field checks" if name.startswith("pi-field") else "Earlier Pi measurements",
                    "Camera drift", "", [DRIFT, *sorted((STEP4 / "drift").glob("*.csv")), *STILL])
    if path.parent == Path("data/setup"):
        if name in STILLS:
            return STILLS[name][0], "Stationary board", "still", [*STILL, SETUP]
        return name.replace("-", " ").title(), "Board setup", "", [SETUP]
    if path.parent == Path("data/calibration"):
        return "Calibration · " + name, "Calibration", "", [SETUP]
    if path == Path("data/phone_tests"):
        return "Phone camera views", "Camera checks", "", [STEP4 / "README.md",
                *sorted((STEP4 / "phone-grid").glob("*.png"))]
    if name in ("tape-drift-20261222-183302", "tape-nudge-20261222-183753"):
        title = "Tape · " + ("drift" if "drift" in name else "nudge")
        if path.parent == STEP4:
            return title + " · outputs", "Geometry files", "", [DRIFT, *STILL]
        return title, "Camera drift", "markers", [DRIFT, *STILL]
    if path.parent == Path("data/sessions"):
        if library.SESSION_ID.fullmatch(name):
            return "Guided replay · " + name, "Guided replay", "", [STEP6 / "pilot_games.md"]
        return "Board lock · " + name, "Session", "", [STEP4 / "README.md"]
    if path.parent == Path("data/releases") and name == "lichess-broadcast-2023-q4":
        return "Lichess broadcasts · Oct–Dec 2023", "PGN source", "", [STEP6 / "pilot_games.md"]
    if path.parent == STEP4:
        return "Projected piece crops", "Geometry files", "", [SETUP]
    return name, "Other", "", []


def result_folder(key, replay):
    root = STEP4 if replay in ("markers", "drift") else STEP5
    return root / "experiments" / checked(key)


def valid_file(path):
    return (not path.is_absolute() and ".." not in path.parts and path.suffix in EXTENSIONS
            and path.resolve() == Path.cwd() / path and path.is_file() and not path.is_symlink())


def historical_results(root):
    # Never glob into raw DVC directories, archived photographs or run stores.
    paths = sorted(root.glob("*.md"))
    if root == STEP3:
        paths += [root.parent / "environment.md"]
    if root == STEP4:
        paths += [SETUP, *sorted((root / "drift").glob("*.md")),
                  *sorted((root / "print-targets").glob("*.png")),
                  STEP4 / "synthetic/synthetic_marker_accuracy.md",
                  *sorted((root / "drift").glob("*.csv")), *sorted((root / "phone-grid").glob("*.png")),
                  *sorted((root / "synthetic").glob("*.png")), root / "lesson/grid_lesson.png"]
    for ext in ("*.csv", "*.png", "*.json"):
        paths += sorted(root.glob(ext))
    return paths


def recorded_date(name, captured_at):
    if captured_at and captured_at != "unknown":
        return captured_at
    if name.startswith(("pi-archive-", "pi-loose-")):
        return None
    match = re.search(r"(20\d\d)(\d\d)(\d\d)(?:-(\d\d)(\d\d)(\d\d)?)?", name)
    if not match:
        return None
    year, month, day, hour, minute, second = match.groups()
    date = f"{year}-{month}-{day}"
    if hour:
        date += f"T{hour}:{minute}:{second or '00'}"
    return date


@dataclass
class Entry:
    info: dict
    files: dict
    reports: list[Path]
    restored: Path | None = None

    @property
    def key(self):
        return self.info["id"]

    @property
    def path(self):
        return Path(self.info["path"])

    @property
    def results(self):
        return result_folder(self.key, self.info["replay"])

    def derived(self):
        """Explicit historical outputs only. Never expose input images as results."""
        for name in self.files:
            if self.path.name in ("pi-archive-20261226-cv-next", "pi-archive-20261226-cv510-X3PkYC"):
                if re.fullmatch(r"[a-z_]+\.csv", name):
                    yield self.path / name
            elif self.path.parent == Path("data/setup") or self.path == STEP4 / "specs-30deg":
                if (name == "comparison.json" or
                        re.fullmatch(r"(?:original/|65mm/|final/)?(?:starting|middlegame)_"
                                     r"(?:boxes|crops)(?:_65mm|_final)?\.png", name)):
                    yield self.path / name

    def artifacts(self):
        """A file must be in a known report association or an immutable app version."""
        items = {}
        sources = [(p, "") for p in self.reports]
        sources.extend((p, "Derived files") for p in self.derived())
        if self.info["replay"]:
            if library.RUN_ID.fullmatch(self.key):
                sources.append((self.results / "review.json", ""))
            for run in sorted(self.results.glob("analysis-*"), reverse=True):
                if not library.VERSION.fullmatch(run.name) or not valid_file(run / "analysis.json"):
                    continue
                sources.extend((run / name, run.name) for name in
                               ("report.md", "plot.svg", "scores.csv", "analysis.json", "review.json"))
        for path, version in sources:
            if valid_file(path):
                file_id = short_id(str(path))
                items[file_id] = (path, {"id": file_id, "name": path.name, "version": version,
                                         "bytes": path.stat().st_size})
        return items

    def detail(self):
        return dict(self.info, reports=[info for _, info in self.artifacts().values()])


def from_record(record):
    data = library.read(record)
    path = storage.target(data["path"])
    if record != storage.CATALOG / f"{path}.json" or record.resolve() != Path.cwd() / record:
        raise ValueError("Collection and catalog path disagree.")
    pointer = Path(f"{path}.dvc")
    files = data["files"]
    if not files or not isinstance(files, dict) or not pointer.is_file() or pointer.is_symlink():
        raise ValueError("Missing DVC pointer or inventory.")
    key = identity(path)
    name, test, replay, reports = describe_path(path)
    group = "experiment" if path.parent == Path("data/experiments") else "support"
    status = data.get("status", "imported")
    frames = sum(n.lower().endswith((".png", ".jpg", ".jpeg")) for n in files)
    test_key = None
    if library.RUN_ID.fullmatch(key):
        meta_file = library.folder(key) / "capture.json"
        if valid_file(meta_file):
            meta = library.read(meta_file)
            if meta["id"] != key:
                raise ValueError("Mismatched capture metadata.")
            name, test_key = meta["name"], meta["test"]
            test, frames, replay = test_key, meta["frames"], "lab"
        else:
            status = "pending"
    if replay == "guided":
        frames = 51  # Initial position plus 50 active moves. Validate against guided.json on replay.
    if replay == "still":
        frames = sum(bool(re.fullmatch(r"still_\d\d\.png", n)) for n in files)
    if status == "incomplete":
        replay = ""
    return Entry(library.with_display({
        "id": key, "path": str(path), "group": group, "name": name,
        "test": test_key, "category": test, "captured_at": recorded_date(path.name, data.get("captured_at")),
        "files": len(files), "bytes": sum(size for size, _ in files.values()), "frames": frames,
        "replay": replay, "reference": STILLS[path.name][1] if replay == "still" else None,
        "status": status, "revision": data.get("capture_revision", "unknown"),
        "fingerprint": library.digest(files), "archived": True,
    }, library.display(key)), files, reports)


def report_entry(key):
    title, root = REPORTS[key]
    return Entry({"id": key, "name": title, "category": "Study reports", "test": None,
                  "group": "reports", "archived": True, "status": "reports", "replay": "",
                  "path": str(root), "captured_at": None}, {}, historical_results(root))


def entries():
    items, unavailable = [], []
    for record in sorted(storage.CATALOG.rglob("*.json")):
        try:
            entry = from_record(record)
            items.append(dict(entry.info, report_count=len(entry.artifacts())))
        except (OSError, TypeError, KeyError, ValueError):
            logging.exception("Unreadable catalog entry %s", record)
            unavailable.append(record.stem)
    return {"items": items, "unavailable": unavailable,
            "reports": [report_entry(key).info for key in REPORTS]}


def lookup(key):
    checked(key)
    if key in REPORTS:
        return report_entry(key)
    for record in storage.CATALOG.rglob("*.json"):
        path = record.relative_to(storage.CATALOG).with_suffix("")
        if identity(path) == key:
            return from_record(record)
    raise ValueError("This collection is no longer in the M1 catalog. Refresh the library.")
