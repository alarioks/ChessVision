"""Physical pilot crops for TensorFlow, generated from the recorded board poses."""

import csv
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
import tensorflow as tf

from chessvision.squares import box_crop, box_crop_transforms, tight_crop_transforms
from chessvision.labels import labels_for_fen


ROOT = Path(__file__).resolve().parent.parent
CLASSES = ["empty", "P", "N", "B", "R", "Q", "K", "p", "n", "b", "r", "q", "k"]
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _geometry(reference):
    name, _, pointer = reference.partition("#")
    value = json.loads((ROOT / name).read_text())
    for part in pointer.strip("/").split("/") if pointer else ():
        part = part.replace("~1", "/").replace("~0", "~")
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def physical_dataset(
    *,
    release="data/releases/physical-pilot-v1",
    split="train",
    task="occupancy",
    crop_method="box3d",
    size=(96, 128),
    batch_size=32,
    augment=False,
    normalization="zero_one",
    seed=7,
    limit=None,
):
    """Return a batched dataset and summary for the physical pilot release.

    Images have shape (height, width, 3). Labels are integers for occupancy
    (0 empty, 1 occupied) or all13 (see CLASSES). For piece, occupied
    squares return labels keyed by type (0–5) and colour (0 white, 1 black).
    Crops use box3d by default; tight uses only the target board-plane square.
    `size` is (width, height).
    """
    if split not in ("train", "val", "test") or task not in ("occupancy", "piece", "all13"):
        raise ValueError("Unsupported split or task.")
    if crop_method not in ("box3d", "tight"):
        raise ValueError("crop_method must be box3d or tight.")
    if augment and split != "train":
        raise ValueError("Augmentation is only allowed for training.")
    if normalization not in ("zero_one", "imagenet"):
        raise ValueError("normalization must be zero_one or imagenet.")
    if len(size) != 2 or min(size) < 32 or max(size) > 512:
        raise ValueError("size must be (width, height), each between 32 and 512.")
    if type(batch_size) is not int or batch_size < 1:
        raise ValueError("batch_size must be positive.")
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("limit must be a positive number of square crops.")

    release_path = ROOT / release
    meta = json.loads((release_path / "release.json").read_text())
    for name in ("manifest.csv", "split.json"):
        if _sha256(release_path / name) != meta["hashes"][name]:
            raise ValueError(f"Frozen release file changed: {name}")
    if not Path(str(release_path) + ".dvc").is_file():
        raise ValueError("Dataset release lacks its DVC pointer.")
    groups = json.loads((release_path / "split.json").read_text())
    selected = set(groups.get(split, []))
    if not selected:
        raise ValueError(f"No frames in split: {split}")
    with (release_path / "manifest.csv").open(newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["sample_id"] in selected]
    if len(rows) != len(selected) or len({r["sample_id"] for r in rows}) != len(selected):
        raise ValueError("Split has missing or duplicated photos.")
    if any(row["split"] != split or row["source_kind"] != "physical" for row in rows):
        raise ValueError("This loader requires physical images from the selected split.")
    items = []
    for row in rows:
        labels = row["labels"].split()
        if len(labels) != 64 or any(label not in CLASSES for label in labels):
            raise ValueError(f"Invalid labels for {row['sample_id']}")
        if labels != [CLASSES[int(value)] for value in labels_for_fen(row["fen"])]:
            raise ValueError(f"Labels disagree with FEN: {row['sample_id']}")
        items.extend((row, square, CLASSES.index(label)) for square, label in enumerate(labels)
                     if task != "piece" or label != "empty")
    if limit is not None:
        items = items[:limit]
    if not items:
        raise ValueError("The selected split has no examples for this task.")
    counts = {name: sum(item[2] == i for item in items) for i, name in enumerate(CLASSES)}
    width, height = size

    def generate():
        previous_image, frame = None, None
        transforms = {}
        checked = set()
        for row, square, label in items:
            image_path = ROOT / row["path"]
            if row["sample_id"] != previous_image:
                if row["sample_id"] not in checked and _sha256(image_path) != row["sha256"]:
                    raise ValueError(f"Image changed: {row['sample_id']}")
                checked.add(row["sample_id"])
                frame = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
                if frame is None:
                    raise ValueError(f"Cannot read image: {image_path}")
                previous_image = row["sample_id"]
            key = (row["session"], row["geometry_ref"])
            if key not in transforms:
                geometry = _geometry(row["geometry_ref"])
                camera = json.loads((ROOT / "data/sessions" / row["session"] / "intrinsics.json").read_text())
                if crop_method == "box3d":
                    matrices = box_crop_transforms(geometry["rvec"], geometry["tvec"],
                                                   camera["K"], camera["dist"], width, height)
                else:
                    matrices = tight_crop_transforms(geometry["H"], width, height)
                transforms[key] = (matrices, camera["image_size"])
            matrix, dimensions = transforms[key]
            if list(frame.shape[:2][::-1]) != dimensions:
                raise ValueError(f"Image dimensions disagree with calibration: {row['sample_id']}")
            rgb = cv2.cvtColor(box_crop(frame, matrix, square, width, height), cv2.COLOR_BGR2RGB)
            if augment:
                gain = np.random.uniform(0.85, 1.15)
                offset = np.random.uniform(-12, 12)
                rgb = np.clip(rgb.astype(np.float32) * gain + offset, 0, 255).astype(np.uint8)
            image = rgb.astype(np.float32) / 255.0
            if normalization == "imagenet":
                image = (image - MEAN) / STD
            if task == "piece":
                target = {"type": np.int32((label - 1) % 6),
                          "colour": np.int32((label - 1) // 6)}
            else:
                target = np.int32(label != 0 if task == "occupancy" else label)
            yield image, target

    labels_spec = ({"type": tf.TensorSpec(shape=(), dtype=tf.int32),
                    "colour": tf.TensorSpec(shape=(), dtype=tf.int32)}
                   if task == "piece" else tf.TensorSpec(shape=(), dtype=tf.int32))
    dataset = tf.data.Dataset.from_generator(
        generate,
        output_signature=(
            tf.TensorSpec(shape=(height, width, 3), dtype=tf.float32),
            labels_spec,
        ),
    )
    dataset = dataset.apply(tf.data.experimental.assert_cardinality(len(items)))
    if split == "train":
        dataset = dataset.shuffle(min(len(items), 64), seed=seed, reshuffle_each_iteration=True)
    dataset = dataset.batch(batch_size)
    summary = dict(release=str(release), split=split, task=task, photos=len(rows),
                   samples=len(items), class_counts=counts, size=list(size),
                   crop_method=crop_method, normalization=normalization, augment=augment,
                   batch_size=batch_size, seed=seed,
                   manifest_sha256=meta["hashes"]["manifest.csv"],
                   split_sha256=meta["hashes"]["split.json"])
    return dataset, summary
