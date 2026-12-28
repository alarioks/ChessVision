"""Recheck the saved decisions on M1 with PYTHONPATH=. from the repo root."""
from concurrent.futures import ProcessPoolExecutor
import csv
from pathlib import Path

import cv2

from tools.lab import analysis, library


def verify(trial):
    cv2.setNumThreads(1)
    key = trial["recording"]
    folder = library.folder(key) / trial["version"]
    opts = library.read(folder / "analysis.json")["options"]
    rows = analysis.replay(library.capture(key), opts, lambda *_: None)
    with (folder / "scores.csv").open() as f:
        original = list(csv.DictReader(f))
    assert len(rows) == len(original)
    checks = ("markers", "aligned", "still", "lighting_ok", "edge_clear", "pilot_clear", "candidates")
    counts = dict.fromkeys(checks, 0)
    for old, new in zip(original, rows):
        assert new["frame"] == int(old["frame"])
        for field in checks:
            value = new.get(field)
            if isinstance(value, list):
                value = " ".join(value)
            if old[field] != ("" if value is None else str(value)):
                counts[field] += 1
    return dict(recording=key, mode=trial["mode"], frames=len(rows), **counts)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    with (root / "fresh_recordings.csv").open() as f:
        trials = list(csv.DictReader(f))
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(verify, trials))
    with (root / "fresh_verification.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, results[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
