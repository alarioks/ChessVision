"""Register the verified Step 7 baseline as linked, immutable research records."""

import csv
import json
from pathlib import Path

import numpy as np

from chessvision.metrics import balanced_accuracy, confusion
from tools import research_trace as trace


ROOT = Path("results/step-7-baselines")


def main():
    baseline = json.loads((ROOT / "baselines.json").read_text())
    rows = list(csv.DictReader((ROOT / "scores.csv").open()))
    if len(rows) != baseline["squares"]:
        raise ValueError("Baseline score rows changed")
    threshold = baseline["threshold"]
    truth = np.array([int(row["truth"]) for row in rows], dtype=np.int64)
    occupied = (np.array([float(row["score"]) for row in rows]) > threshold).astype(np.int64)
    colour = np.array([int(row["colour"]) for row in rows], dtype=np.int64)
    occ_matrix = confusion((truth != 0).astype(np.int64), occupied, 2)
    joint_matrix = confusion(truth, np.where(occupied, colour + 1, 0), 3)
    if (occ_matrix.tolist() != baseline["occupancy"]["matrix"] or
            joint_matrix.tolist() != baseline["joint_three_class"]["matrix"] or
            balanced_accuracy(occ_matrix) != baseline["occupancy"]["balanced_accuracy"] or
            balanced_accuracy(joint_matrix) != baseline["joint_three_class"]["balanced_accuracy"]):
        raise ValueError("Baseline counts or metrics changed")
    sample_ids = list(dict.fromkeys(row["sample_id"] for row in rows))
    recording_ids = sorted({row["session"] for row in rows})
    experiment = trace.experiment(dict(hypothesis="Difference and brightness baselines set a measured reference",
                                       baseline="Empty square background and square brightness",
                                       changed_variable="Occupancy threshold",
                                       budget="One physical validation pass; 59 threshold candidates",
                                       selection_metric="Occupancy balanced accuracy on validation",
                                       recording_ids=recording_ids))
    run = trace.register_run(experiment["id"], baseline["release"],
                             ["python", "-m", "tools.eval_baselines",
                              "--release", "data/releases/physical-pilot-v1"],
                             launcher="standalone", seed=0,
                             config=dict(threshold=threshold, threshold_selection=baseline["threshold_selection"],
                                         scores_sha256=trace.file_hash(ROOT / "scores.csv"),
                                         baseline_result_sha256=trace.file_hash(ROOT / "baselines.json")),
                             dependency_locks=["research/baseline-requirements-locked.txt"],
                             deterministic=dict(sampling="all physical validation frames", augmentation=False),
                             tolerances=dict(confusion="exact", metrics_absolute=0),
                             output_paths=[str(ROOT / name) for name in ("scores.csv", "baselines.json", "baselines.md")],
                             producer_revision=baseline["code_revision"])
    occupancy = trace.register_evaluation(run["id"], occ_matrix, sample_ids,
                                           label_names=["empty", "occupied"])
    joint = trace.register_evaluation(run["id"], joint_matrix, sample_ids,
                                       label_names=["empty", "white", "black"],
                                       board_score=baseline["joint_three_class"]["board_accuracy"])
    report = trace.report([occupancy["id"], joint["id"]],
                          "Development baseline only: the occupancy threshold was chosen on the evaluated validation frames. Colour fails frequently for white pieces on light squares. No physical final test or piece-type score is claimed.")
    print(json.dumps(dict(experiment=experiment["id"], run=run["id"],
                          evaluations=[occupancy["id"], joint["id"]], report=report["record"]["id"],
                          reproduce=trace.reproduce(run["id"])), indent=2))


if __name__ == "__main__":
    main()
