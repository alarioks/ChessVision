"""Standalone first training command on M1: python -m tools.train --config FILE."""

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import random
from secrets import token_hex
import subprocess
import sys
import time
from urllib.parse import urlparse

import numpy as np
import torch
import torchvision
import cv2
import chess
from torch import nn
from torch.utils.data import DataLoader, Sampler

from chessvision.config import CLASSES
from chessvision.dataset import SquareDataset, sha256
from chessvision.metrics import balanced_accuracy, confusion
from chessvision.models import square_model
from torchvision import models


DEFAULTS = dict(release="data/releases/physical-pilot-v1", task="occupancy",
                model="debug_cnn", pretrained=False, crop_method="box3d", size=[96, 128],
                augment=False, sampling="all", train_limit=None, val_limit=None,
                epochs=1, batch_size=32, lr=0.001, weight_decay=0.01, seed=7,
                num_threads=4)


class FrameBatchSampler(Sampler):
    """Shuffle frame order while reading nearby squares together from the same JPEG."""

    def __init__(self, dataset, batch_size, *, shuffle, seed):
        self.groups = {}
        for index, (row, _, _) in enumerate(dataset.items):
            self.groups.setdefault(row, []).append(index)
        self.batch_size, self.shuffle, self.seed = batch_size, shuffle, seed

    def __iter__(self):
        keys = list(self.groups)
        if self.shuffle:
            random.Random(self.seed).shuffle(keys)
            self.seed += 1
        for key in keys:
            indices = self.groups[key][:]
            if self.shuffle:
                random.shuffle(indices)
            for first in range(0, len(indices), self.batch_size):
                yield indices[first:first + self.batch_size]

    def __len__(self):
        return sum((len(group) + self.batch_size - 1) // self.batch_size
                   for group in self.groups.values())


def resolve(path):
    supplied = json.loads(Path(path).read_text())
    unknown = supplied.keys() - DEFAULTS.keys()
    if unknown:
        raise ValueError("Unknown configuration keys: " + ", ".join(sorted(unknown)))
    config = dict(DEFAULTS, **supplied)
    if (config["task"] not in ("occupancy", "piece", "all13") or
            config["model"] not in ("debug_cnn", "resnet18", "mobilenet_v3_small", "convnext_tiny") or
            config["epochs"] < 1 or config["batch_size"] < 1 or config["lr"] <= 0 or
            config["num_threads"] < 1):
        raise ValueError("Invalid training configuration")
    if config["task"] == "piece":
        config["sampling"] = "occupied"
    return config


def prediction(outputs, task):
    if task == "piece":
        return outputs[0].argmax(1) + 6 * outputs[1].argmax(1)
    return outputs.argmax(1)


def targets(labels, task, device):
    if task == "piece":
        return labels[0].to(device), labels[1].to(device)
    return labels.to(device)


def loss_for(outputs, labels, task):
    if task == "piece":
        return nn.functional.cross_entropy(outputs[0], labels[0]) + nn.functional.cross_entropy(outputs[1], labels[1])
    return nn.functional.cross_entropy(outputs, labels)


def epoch(model, loader, task, *, optimizer=None, scheduler=None):
    training = optimizer is not None
    model.train(training)
    losses, actual, predicted = [], [], []
    context = torch.enable_grad() if training else torch.no_grad()
    with context:
        for image, label in loader:
            image = image.to("cpu")
            label = targets(label, task, "cpu")
            if training:
                optimizer.zero_grad(set_to_none=True)
            output = model(image)
            loss = loss_for(output, label, task)
            if training:
                loss.backward()
                optimizer.step()
                scheduler.step()
            truth = label[0] + 6 * label[1] if task == "piece" else label
            actual.extend(truth.tolist())
            predicted.extend(prediction(output, task).tolist())
            losses.append((float(loss.detach()), len(image)))
    class_count = {"occupancy": 2, "piece": 12, "all13": 13}[task]
    matrix = confusion(np.asarray(actual), np.asarray(predicted), class_count)
    return dict(loss=sum(value * count for value, count in losses) / len(actual),
                accuracy=float(np.mean(np.asarray(actual) == predicted)),
                balanced_accuracy=float(balanced_accuracy(matrix)), confusion=matrix.tolist(),
                samples=len(actual))


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def source_weights(config):
    if not config["pretrained"]:
        return None
    choices = dict(resnet18=models.ResNet18_Weights.DEFAULT,
                   mobilenet_v3_small=models.MobileNet_V3_Small_Weights.DEFAULT,
                   convnext_tiny=models.ConvNeXt_Tiny_Weights.DEFAULT)
    if config["model"] not in choices:
        raise ValueError("Diagnostic model has no pretrained weights")
    value = choices[config["model"]]
    path = Path(torch.hub.get_dir()) / "checkpoints" / Path(urlparse(value.url).path).name
    if not path.is_file():
        raise ValueError("Pretrained weights are not in the M1 cache")
    return dict(name=str(value), url=value.url, sha256=sha256(path))


def train(config, command):
    if not torch.cuda.is_available():
        device = "cpu"
    else:
        # M1 is CPU research hardware; avoid accidentally changing the comparison.
        device = "cpu"
    torch.set_num_threads(config["num_threads"])
    torch.manual_seed(config["seed"])
    np.random.seed(config["seed"])
    random.seed(config["seed"])
    release = Path(config["release"])
    train_set = SquareDataset(release, split="train", label_set=config["task"],
                              crop_method=config["crop_method"], size=config["size"],
                              augment=config["augment"], sampling=config["sampling"],
                              limit=config["train_limit"])
    val_set = SquareDataset(release, split="val", label_set=config["task"],
                            crop_method=config["crop_method"], size=config["size"],
                            sampling=config["sampling"], limit=config["val_limit"])
    loaders = [DataLoader(dataset, batch_sampler=FrameBatchSampler(dataset, config["batch_size"],
               shuffle=shuffle, seed=config["seed"]), num_workers=0)
               for dataset, shuffle in ((train_set, True), (val_set, False))]
    model = square_model(config["model"], task=config["task"], pretrained=config["pretrained"]).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=config["lr"], weight_decay=config["weight_decay"])
    scheduler = torch.optim.lr_scheduler.OneCycleLR(optimizer, max_lr=config["lr"],
                                                     epochs=config["epochs"], steps_per_epoch=len(loaders[0]))
    run_id = datetime.now(timezone.utc).strftime("run-%Y%m%d-%H%M%S-") + token_hex(4)
    folder = Path("runs") / run_id
    folder.mkdir(parents=True, exist_ok=False)
    identity = dict(id=run_id, status="running", task=config["task"], model=config["model"],
                    config=config, command=command, release_id=release.name,
                    release_dvc_sha256=sha256(Path(str(release) + ".dvc")),
                    manifest_sha256=sha256(release / "manifest.csv"),
                    split_sha256=sha256(release / "split.json"),
                    code_revision=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                    working_tree=subprocess.check_output(["git", "status", "--porcelain"], text=True).splitlines(),
                    starting_weights=source_weights(config),
                    requirements_sha256=sha256("research/train-requirements-locked.txt"),
                    environment=dict(python=sys.version.split()[0], executable=sys.executable,
                        torch=torch.__version__, torchvision=torchvision.__version__,
                        cv2=cv2.__version__, chess=chess.__version__, numpy=np.__version__),
                    device=device, class_order=CLASSES,
                    train_counts=train_set.counts, val_counts=val_set.counts)
    save_json(folder / "run.json", identity)
    save_json(folder / "resolved_config.json", config)
    best, best_epoch = -1, None
    start = time.monotonic()
    try:
        with (folder / "log.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["epoch", "train_loss", "train_accuracy",
                        "train_balanced_accuracy", "val_loss", "val_accuracy",
                        "val_balanced_accuracy", "seconds", "lr"])
            writer.writeheader()
            for number in range(1, config["epochs"] + 1):
                tick = time.monotonic()
                train_result = epoch(model, loaders[0], config["task"], optimizer=optimizer, scheduler=scheduler)
                val_result = epoch(model, loaders[1], config["task"])
                record = dict(epoch=number, train_loss=train_result["loss"],
                              train_accuracy=train_result["accuracy"],
                              train_balanced_accuracy=train_result["balanced_accuracy"],
                              val_loss=val_result["loss"], val_accuracy=val_result["accuracy"],
                              val_balanced_accuracy=val_result["balanced_accuracy"],
                              seconds=time.monotonic()-tick, lr=optimizer.param_groups[0]["lr"])
                writer.writerow(record)
                stream.flush()
                if val_result["balanced_accuracy"] > best:
                    best, best_epoch = val_result["balanced_accuracy"], number
                    torch.save(dict(model=model.state_dict(), config=config, epoch=number,
                                    validation=val_result, run_id=run_id), folder / "best.pt")
                torch.save(dict(model=model.state_dict(), optimizer=optimizer.state_dict(),
                                scheduler=scheduler.state_dict(), epoch=number, config=config,
                                torch_rng=torch.get_rng_state(), numpy_rng=np.random.get_state(),
                                python_rng=random.getstate()), folder / "latest.pt")
                save_json(folder / "metrics.json", dict(best_epoch=best_epoch, best_balanced_accuracy=best,
                           latest_train=train_result, latest_val=val_result, latest_epoch=number))
                print(run_id, record, flush=True)
        identity.update(status="complete", elapsed_seconds=time.monotonic()-start,
                        best_epoch=best_epoch, best_balanced_accuracy=best)
    except KeyboardInterrupt:
        identity.update(status="interrupted", elapsed_seconds=time.monotonic()-start,
                        error="Stopped by operator")
        raise
    except Exception as error:
        identity.update(status="failed", elapsed_seconds=time.monotonic()-start, error=str(error))
        raise
    finally:
        save_json(folder / "run.json", identity)
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    config = resolve(args.config)
    print(train(config, ["python", "-m", "tools.train", "--config", args.config]))


if __name__ == "__main__":
    main()
