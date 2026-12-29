"""Evaluate a frozen best checkpoint on the run's unchanged validation release."""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

from chessvision.dataset import SquareDataset, sha256
from chessvision.metrics import balanced_accuracy, confusion, recall_per_class
from chessvision.models import square_model
from tools.train import FrameBatchSampler


def measure(rows, classes):
    matrix = confusion(np.asarray([x["truth"] for x in rows]),
                       np.asarray([x["prediction"] for x in rows]), classes)
    recalls = recall_per_class(matrix)
    return dict(samples=len(rows), confusion=matrix.tolist(),
                recall=[None if np.isnan(value) else float(value) for value in recalls],
                missing_classes=[i for i, value in enumerate(recalls) if np.isnan(value)],
                balanced_accuracy=float(balanced_accuracy(matrix)),
                accuracy=float(np.mean([x["truth"] == x["prediction"] for x in rows])))


def evaluate(run_folder, *, split="val"):
    if split != "val":
        raise ValueError("The first evaluator only opens validation; final test stays reserved")
    folder = Path(run_folder)
    run = json.loads((folder / "run.json").read_text())
    if run["status"] != "complete":
        raise ValueError("Run has not completed")
    config = run["config"]
    release = Path(config["release"])
    if (sha256(Path(str(release) + ".dvc")) != run["release_dvc_sha256"] or
            sha256(release / "manifest.csv") != run["manifest_sha256"] or
            sha256(release / "split.json") != run["split_sha256"]):
        raise ValueError("Dataset release differs from the run")
    dataset = SquareDataset(release, split=split, label_set=config["task"],
                            crop_method=config["crop_method"], size=config["size"],
                            sampling=config["sampling"])
    loader = DataLoader(dataset, batch_sampler=FrameBatchSampler(dataset, config["batch_size"],
                        shuffle=False, seed=config["seed"]), num_workers=0)
    checkpoint = torch.load(folder / "best.pt", map_location="cpu", weights_only=False)
    if checkpoint["run_id"] != run["id"] or checkpoint["config"] != config:
        raise ValueError("Checkpoint does not match run")
    model = square_model(config["model"], task=config["task"], pretrained=False)
    model.load_state_dict(checkpoint["model"])
    torch.set_num_threads(config["num_threads"])
    model.eval()
    rows = []
    with torch.no_grad():
        ordered = FrameBatchSampler(dataset, config["batch_size"], shuffle=False, seed=config["seed"])
        for batch_indices, (images, labels) in zip(ordered, loader):
            logits = model(images)
            if config["task"] == "piece":
                type_prob, colour_prob = (torch.softmax(part, 1) for part in logits)
                scores = (colour_prob[:, :, None] * type_prob[:, None, :]).reshape(len(images), 12)
                truth = labels[0] + 6 * labels[1]
            else:
                scores = torch.softmax(logits, 1)
                truth = labels
            confidence, predictions = scores.max(1)
            truth_confidence = scores.gather(1, truth[:, None]).squeeze(1)
            for offset, (item, true, pred, score) in enumerate(zip(
                    batch_indices, truth.tolist(), predictions.tolist(), confidence.tolist())):
                row_number, square, _ = dataset.items[item]
                source = dataset.rows[row_number]
                rows.append(dict(sample_id=source["sample_id"], square=square,
                                 truth=true, prediction=pred, confidence=score,
                                 truth_confidence=float(truth_confidence[offset]),
                                 lighting=source["lighting"],
                                 camera_position=source["camera_position"]))
    classes = {"occupancy": 2, "piece": 12, "all13": 13}[config["task"]]
    overall = measure(rows, classes)
    by_frame = defaultdict(list)
    for row in rows:
        by_frame[row["sample_id"]].append(row)
    overall["board_accuracy"] = (float(np.mean([len(group) == 64 and all(
        item["truth"] == item["prediction"] for item in group) for group in by_frame.values()]))
        if config["task"] != "piece" else None)
    conditions = {}
    for key in ("lighting", "camera_position"):
        names = sorted({row[key] for row in rows})
        conditions[key] = {name: measure([row for row in rows if row[key] == name], classes)
                           for name in names}
    errors = sorted((row for row in rows if row["truth"] != row["prediction"]),
                    key=lambda row: row["truth_confidence"])
    hard = {}
    if config["task"] in ("piece", "all13"):
        white = 0 if config["task"] == "piece" else 1
        black = 6 if config["task"] == "piece" else 7
        for name, side, shade in (("white_on_light", white, 1), ("black_on_dark", black, 0)):
            group = [row for row in rows if side <= row["truth"] < side + 6 and
                     (row["square"] // 8 + row["square"] % 8) % 2 == shade]
            hard[name] = dict(count=len(group), correct=sum(
                row["truth"] == row["prediction"] for row in group))
    result = dict(run_id=run["id"], checkpoint_sha256=sha256(folder / "best.pt"),
                  release_id=run["release_id"], split=split, task=config["task"],
                  best_epoch=checkpoint["epoch"], overall=overall,
                  by_condition=conditions, hard_cases=hard, highest_loss_errors=errors[:30])
    output = Path("results/step-8-recognition") / run["id"]
    output.mkdir(parents=True, exist_ok=True)
    (output / "eval_val.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    with (output / "scores_val.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    parser.add_argument("--split", default="val")
    args = parser.parse_args()
    result = evaluate(args.run, split=args.split)
    print(json.dumps(dict(run_id=result["run_id"], overall=result["overall"]), indent=2))


if __name__ == "__main__":
    main()
