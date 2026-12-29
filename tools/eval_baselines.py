"""Evaluate Step 7 reference methods on the frozen physical validation games.

Run on M1, where the original source photos are restored. The occupancy
threshold is selected and reported on the *same* validation set; this is a
development baseline, not a held-out performance claim.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np

from chessvision.baselines import (colour_by_brightness, difference_scores,
                                   empty_reference, lighting_corrected)
from chessvision.labels import labels_for_fen
from chessvision.metrics import balanced_accuracy, board_accuracy, confusion, recall_per_class
from chessvision.squares import all_squares, warp
from tools.lab import games


RELEASE = Path("data/releases/physical-pilot-v1")
RESULTS = Path("results/step-7-baselines")
THRESHOLDS = tuple(range(4, 122, 2))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def image(row, session):
    path = Path(row["path"])
    if not path.is_file() or sha(path) != row["sha256"]:
        raise ValueError("Missing or changed source photo: " + row["sample_id"])
    frame = cv2.imread(str(path))
    lock = session.board_for_frame(int(row["frame"]))
    if frame is None or list(frame.shape[:2][::-1]) != lock["image_size"]:
        raise ValueError("Invalid frame or board lock: " + row["sample_id"])
    return all_squares(warp(frame, lock["H"]))


def evaluate(release=RELEASE):
    if not Path(str(release) + ".dvc").is_file():
        raise ValueError("Physical release DVC pointer missing")
    manifest = release / "manifest.csv"
    split_path = release / "split.json"
    metadata = json.loads((release / "release.json").read_text())
    if sha(manifest) != metadata["hashes"]["manifest.csv"] or sha(split_path) != metadata["hashes"]["split.json"]:
        raise ValueError("Frozen release metadata changed")
    split = json.loads(split_path.read_text())
    rows = list(csv.DictReader(manifest.open()))
    by_session = {}
    for row in rows:
        if row["ply"] == "0":
            by_session.setdefault(row["session"], row)
    selected = [row for row in rows if row["sample_id"] in set(split["val"])]
    if len(selected) != len(split["val"]) or any(row["split"] != "val" for row in selected):
        raise ValueError("Validation split and manifest disagree")
    sessions, templates = {}, {}
    records = []
    light_errors = []
    for row in selected:
        key = row["session"]
        if key not in sessions:
            sessions[key] = games.Session.load(key)
            start = by_session[key]
            start_tiles = image(start, sessions[key])
            templates[key] = start_tiles, empty_reference(start_tiles)
        start_tiles, reference = templates[key]
        now, error = lighting_corrected(start_tiles, image(row, sessions[key]))
        light_errors.append(error)
        scores = difference_scores(now, reference)
        classes = labels_for_fen(row["fen"])
        truth = np.where(classes == 0, 0, np.where(classes <= 6, 1, 2))
        for square in range(64):
            predicted_colour = colour_by_brightness(now[square], reference[square])
            records.append(dict(sample_id=row["sample_id"], session=key, split="val",
                                square=square, truth=int(truth[square]), score=float(scores[square]),
                                colour=predicted_colour, board_colour="light" if (square // 8 + square % 8) % 2 else "dark"))
    actual = np.array([r["truth"] for r in records], dtype=np.int64)
    values = np.array([r["score"] for r in records])
    occupancy_truth = (actual != 0).astype(np.int64)
    tuning = []
    for threshold in THRESHOLDS:
        matrix = confusion(occupancy_truth, (values > threshold).astype(np.int64), 2)
        tuning.append(dict(threshold=threshold, balanced_accuracy=balanced_accuracy(matrix),
                           matrix=matrix.tolist()))
    best = max(tuning, key=lambda item: (item["balanced_accuracy"], -item["threshold"]))
    predicted_occupied = values > best["threshold"]
    colour = np.array([r["colour"] for r in records], dtype=np.int64)
    joint = np.where(predicted_occupied, colour + 1, 0)
    occ_matrix = confusion(occupancy_truth, predicted_occupied.astype(np.int64), 2)
    colour_matrix = confusion(actual[actual != 0] - 1, colour[actual != 0], 2)
    joint_matrix = confusion(actual, joint, 3)
    frame_count = len(selected)
    truth_boards = actual.reshape(frame_count, 64)
    joint_boards = joint.reshape(frame_count, 64)
    hard = {}
    for name, side, board_colour in (("white_on_light", 1, "light"), ("black_on_dark", 2, "dark")):
        indices = np.array([i for i,r in enumerate(records) if r["truth"] == side and r["board_colour"] == board_colour])
        hard[name] = dict(count=len(indices), colour_correct=int(np.sum(colour[indices] == side - 1)),
                          joint_correct=int(np.sum(joint[indices] == side)))
    result = dict(schema=1, release=metadata["id"], source_dvc=Path(str(release) + ".dvc").read_text().strip(),
                  manifest_sha256=sha(manifest), split_sha256=sha(split_path),
                  code_revision=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                  frames=frame_count, squares=len(records), selection_set="val", evaluation_set="val",
                  threshold_selection="maximum occupancy balanced accuracy; smallest threshold on tie",
                  threshold=best["threshold"], tuning=tuning,
                  occupancy=dict(matrix=occ_matrix.tolist(), recall=recall_per_class(occ_matrix).tolist(),
                                 balanced_accuracy=balanced_accuracy(occ_matrix)),
                  colour_given_true_occupied=dict(matrix=colour_matrix.tolist(), recall=recall_per_class(colour_matrix).tolist(),
                                                  balanced_accuracy=balanced_accuracy(colour_matrix)),
                  joint_three_class=dict(matrix=joint_matrix.tolist(), recall=recall_per_class(joint_matrix).tolist(),
                                         balanced_accuracy=balanced_accuracy(joint_matrix),
                                         board_accuracy=board_accuracy(truth_boards, joint_boards)),
                  hard_cases=hard, lighting_fit_nonfinite=int(sum(not np.isfinite(x) for x in light_errors)),
                  limitations=["Threshold selected and scored on the same validation frames",
                               "Colour is also measured separately given true occupancy",
                               "No piece-type prediction or held-out physical test score"])
    return result, records


def write(result, records, destination=RESULTS):
    destination.mkdir(parents=True, exist_ok=True)
    with (destination / "scores.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    (destination / "baselines.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    def score(name):
        return result[name]["balanced_accuracy"]
    lines = ["# Step 7 physical validation baselines", "",
             f"Release `{result['release']}`; {result['frames']} validation frames and {result['squares']} squares.",
             "The occupancy threshold was chosen **on these same validation frames**. These are development scores, not held-out accuracy.", "",
             "| Measure | Result |", "| --- | ---: |",
             f"| Occupancy threshold | {result['threshold']} mean BGR levels |",
             f"| Occupancy balanced accuracy | {score('occupancy'):.3f} |",
             f"| Colour balanced accuracy, true occupied squares only | {score('colour_given_true_occupied'):.3f} |",
             f"| Joint empty/white/black balanced accuracy | {score('joint_three_class'):.3f} |",
             f"| Exact three-class board accuracy | {result['joint_three_class']['board_accuracy']:.3f} |", "",
             f"Occupancy confusion (true rows, predicted columns): `{result['occupancy']['matrix']}`.",
             f"Conditional colour confusion: `{result['colour_given_true_occupied']['matrix']}`.",
             f"Joint confusion: `{result['joint_three_class']['matrix']}`.", "",
             "| Hard case | Correct colour / true occupied | Correct joint class |",
             "| --- | ---: | ---: |"]
    for name, entry in result["hard_cases"].items():
        lines.append(f"| {name.replace('_', ' ')} | {entry['colour_correct']} / {entry['count']} | {entry['joint_correct']} / {entry['count']} |")
    lines += ["", f"Nonfinite lighting fits: {result['lighting_fit_nonfinite']} frames.",
              "The method uses the session's initial empty middle ranks and nearest same-colour square for occupied starting ranks. Lighting is fitted from board-corner pixels, without current-position labels. Colour uses a brightness mask closed morphologically against the known board shade.",
              "It cannot distinguish piece types. Perspective, shadows and white pieces on light or black pieces on dark squares remain limitations.",
              "The saved `scores.csv` contains per-square truth, score and colour prediction; `baselines.json` pins hashes, tuning candidates and confusion matrices."]
    (destination / "baselines.md").write_text("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=RELEASE)
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args()
    result, records = evaluate(args.release)
    write(result, records, args.results)
    print(json.dumps({key:result[key] for key in ("frames", "threshold", "occupancy", "colour_given_true_occupied", "joint_three_class", "hard_cases")}))


if __name__ == "__main__":
    main()
