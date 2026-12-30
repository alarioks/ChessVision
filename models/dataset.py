"""Square crops from a frozen physical game release. Raw frames stay on M1."""

from collections import Counter, OrderedDict
import csv
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
import torch
from torch.utils.data import Dataset

from chessvision.config import CLASSES
from chessvision.labels import labels_for_fen
from chessvision.squares import box_crop, box_crop_transforms
from tools.lab.games import Session


IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class SquareDataset(Dataset):
    """One item is one target square; neighbouring pieces may appear in its crop."""

    def __init__(self, release="data/releases/physical-pilot-v1", *, split="train",
                 label_set="occupancy", crop_method="box3d", size=(96, 128),
                 augment=False, sampling="all", limit=None, verify_images=True):
        self.release = Path(release)
        if split not in ("train", "val", "test") or label_set not in ("occupancy", "piece", "all13"):
            raise ValueError("Invalid split or label set")
        if crop_method != "box3d":
            raise ValueError("Only the checked box3d crop is available for first training")
        if sampling not in ("all", "occupied") or (label_set == "piece" and sampling != "occupied"):
            raise ValueError("Piece training requires occupied-square sampling")
        if augment and split != "train":
            raise ValueError("Validation and test crops must not be augmented")
        if len(size) != 2 or min(size) < 32 or max(size) > 512:
            raise ValueError("Invalid crop size")
        self.split, self.label_set, self.size = split, label_set, tuple(size)
        self.augment, self.verify_images = augment, verify_images
        metadata = json.loads((self.release / "release.json").read_text())
        if not Path(str(self.release) + ".dvc").is_file():
            raise ValueError("Dataset release lacks its DVC pointer")
        for name in ("manifest.csv", "split.json"):
            if sha256(self.release / name) != metadata["hashes"][name]:
                raise ValueError("Frozen release file changed: " + name)
        groups = json.loads((self.release / "split.json").read_text())
        selected = set(groups.get(split, []))
        if not selected:
            raise ValueError("Selected split has no frames")
        self.rows = []
        self.items = []
        counts = Counter()
        with (self.release / "manifest.csv").open(newline="") as stream:
            for row in csv.DictReader(stream):
                if row["sample_id"] not in selected:
                    continue
                if row["split"] != split or row["source_kind"] != "physical":
                    raise ValueError("First training requires physical samples from the selected split")
                labels = labels_for_fen(row["fen"])
                if row["labels"].split() != [CLASSES[int(x)] for x in labels]:
                    raise ValueError("Manifest labels disagree with FEN: " + row["sample_id"])
                index = len(self.rows)
                self.rows.append(row)
                for square, value in enumerate(labels):
                    if sampling == "occupied" and value == 0:
                        continue
                    self.items.append((index, square, int(value)))
                    counts[CLASSES[int(value)]] += 1
        if len(self.rows) != len(selected):
            raise ValueError("Split samples missing or duplicated in manifest")
        if limit is not None:
            if type(limit) is not int or limit < 1:
                raise ValueError("Invalid item limit")
            self.items = self.items[:limit]
            counts = Counter(CLASSES[value] for _, _, value in self.items)
        self.counts = dict(counts)
        self.sessions = {}
        self.transforms = {}
        self.frames = OrderedDict()
        self.checked_images = set()

    def __len__(self):
        return len(self.items)

    def _image(self, row):
        path = Path(row["path"])
        key = row["sample_id"]
        if key not in self.frames:
            if not path.is_file() or (self.verify_images and key not in self.checked_images and
                                      sha256(path) != row["sha256"]):
                raise ValueError("Missing or changed image: " + key)
            self.checked_images.add(key)
            frame = cv2.imread(str(path), cv2.IMREAD_COLOR)
            if frame is None:
                raise ValueError("Unreadable image: " + key)
            self.frames[key] = frame
            if len(self.frames) > 2:
                self.frames.popitem(last=False)
        else:
            self.frames.move_to_end(key)
        return self.frames[key]

    def _transforms(self, row):
        key = (row["session"], row["geometry_ref"], self.size)
        if key not in self.transforms:
            if row["session"] not in self.sessions:
                self.sessions[row["session"]] = Session.load(row["session"])
            session = self.sessions[row["session"]]
            lock = session.board_for_frame(int(row["frame"]))
            camera = json.loads((session.path / "intrinsics.json").read_text())
            self.transforms[key] = (box_crop_transforms(lock["rvec"], lock["tvec"],
                                     camera["K"], camera["dist"], *self.size), camera["image_size"])
        return self.transforms[key]

    def __getitem__(self, index):
        row_index, square, value = self.items[index]
        row = self.rows[row_index]
        frame = self._image(row)
        transforms, dimensions = self._transforms(row)
        if list(frame.shape[:2][::-1]) != dimensions:
            raise ValueError("Image dimensions disagree with calibration")
        crop = box_crop(frame, transforms, square, *self.size)
        rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
        if self.augment:
            # Small photometric changes only for the first training check.
            gain = float(np.random.uniform(0.85, 1.15))
            offset = float(np.random.uniform(-12, 12))
            rgb = np.clip(rgb.astype(np.float32) * gain + offset, 0, 255).astype(np.uint8)
        image = torch.from_numpy(rgb.copy()).permute(2, 0, 1).float().div_(255)
        mean = image.new_tensor(IMAGENET_MEAN)[:, None, None]
        std = image.new_tensor(IMAGENET_STD)[:, None, None]
        image = (image - mean) / std
        if self.label_set == "occupancy":
            label = int(value != 0)
        elif self.label_set == "all13":
            label = value
        else:
            label = ((value - 1) % 6, (value - 1) // 6)
        return image, label

    def identity(self, index):
        row, square, value = self.items[index]
        return self.rows[row]["sample_id"], square, CLASSES[value]
