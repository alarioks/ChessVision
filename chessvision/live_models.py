"""User-selected ONNX models and their preprocessing contract on the Pi."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading

import numpy as np
import cv2

MAX_MODEL_BYTES = 64 * 1024 * 1024
ROLES = ("occupancy", "piece", "visibility", "all13")


class LiveModels:
    def __init__(self, root=Path(".storage/live-models")):
        self.root = Path(root)
        self.lock = threading.RLock()
        self.active = {}
        self.sessions = {}
        path = self.root / "active.json"
        if path.is_file():
            record = json.loads(path.read_text())
            if isinstance(record, dict):
                self.active = record

    def status(self):
        with self.lock:
            return {role: self.active.get(role) for role in ROLES}

    def versions(self):
        with self.lock:
            folder = self.root / "entries"
            entries = []
            if folder.is_dir():
                for path in sorted(folder.glob("*.json")):
                    try:
                        entry = json.loads(path.read_text())
                        if entry.get("role") in ROLES and (self.root / "versions" / entry.get("file", "")).is_file():
                            entries.append(entry)
                    except (ValueError, OSError, TypeError):
                        continue
            return entries

    def _save_active(self):
        self.root.mkdir(parents=True, exist_ok=True)
        fd, state_temp = tempfile.mkstemp(prefix=".active-", dir=self.root)
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump(self.active, stream, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(state_temp, self.root / "active.json")
        finally:
            if os.path.exists(state_temp):
                os.unlink(state_temp)

    def predict(self, role, images):
        """Return probabilities for crops in RGB uint8, checking the contract."""
        import onnxruntime as ort
        with self.lock:
            entry = self.active.get(role)
            if not entry:
                raise ValueError(f"No {role} model selected.")
            key = entry["sha256"]
            if key not in self.sessions:
                path = self.root / "versions" / entry["file"]
                if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != key:
                    raise ValueError("Selected model is missing or has changed.")
                options = ort.SessionOptions()
                options.intra_op_num_threads = 2
                self.sessions[key] = ort.InferenceSession(str(path), sess_options=options,
                                                          providers=["CPUExecutionProvider"])
            session = self.sessions[key]
            data = np.asarray([cv2.resize(image, (entry["width"], entry["height"])) for image in images], dtype=np.float32)
            norm = entry["normalization"]
            if norm != "raw":
                data /= 255.0
                if norm == "minus_one_one":
                    data = data * 2.0 - 1.0
                elif norm == "imagenet":
                    data = (data - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
            data = data.astype(np.float32)
            if entry["layout"] == "NCHW":
                data = data.transpose(0, 3, 1, 2)
            fixed = session.get_inputs()[0].shape[0]
            chunk = fixed if isinstance(fixed, int) and fixed > 0 else len(data)
            pieces = None
            for start in range(0, len(data), chunk):
                batch = data[start:start+chunk]
                real = len(batch)
                if real < chunk:
                    batch = np.concatenate((batch, np.repeat(batch[-1:], chunk-real, axis=0)))
                output = session.run(None, {session.get_inputs()[0].name: batch})
                reshaped = [np.asarray(o, dtype=np.float64).reshape(len(batch), -1)[:real] for o in output]
                if pieces is None:
                    pieces = [[] for _ in reshaped]
                for target, part in zip(pieces, reshaped):
                    target.append(part)
            scores = [np.concatenate(part) for part in pieces]
            def probability(values):
                if not np.isfinite(values).all():
                    raise ValueError("Model returned non-finite scores.")
                if entry["output"] == "logits":
                    if values.shape[1] == 1:
                        values = 1 / (1 + np.exp(-np.clip(values, -50, 50)))
                    else:
                        ex = np.exp(values - values.max(axis=1, keepdims=True))
                        values = ex / ex.sum(axis=1, keepdims=True)
                if (values < 0).any() or (values > 1).any():
                    raise ValueError("Model scores do not match the selected output type.")
                if values.shape[1] > 1 and not np.allclose(values.sum(axis=1), 1, atol=.01):
                    raise ValueError("Class probabilities must sum to one.")
                return values
            scores = [probability(part) for part in scores]
            if role in ("occupancy", "visibility") and scores[0].shape[1] == 1:
                scores[0] = np.concatenate((1-scores[0], scores[0]), axis=1)
            if role == "piece" and len(scores) == 2:
                type_scores, colour_scores = scores
                return (colour_scores[:, :, None] * type_scores[:, None, :]).reshape(-1, 12)
            return scores[0]

    def activate(self, role, digest):
        if role not in ROLES or not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("Invalid model version.")
        with self.lock:
            path = self.root / "entries" / (role + "-" + digest + ".json")
            if not path.is_file():
                raise ValueError("Model version not found.")
            entry = self._validate(json.loads(path.read_text()))
            model = self.root / "versions" / (digest + ".onnx")
            if (entry.get("role") != role or entry.get("sha256") != digest or
                    entry.get("file") != model.name or not model.is_file() or
                    hashlib.sha256(model.read_bytes()).hexdigest() != digest):
                raise ValueError("The saved model is missing or has changed.")
            old = dict(self.active)
            self.active[role] = entry
            try:
                self._save_active()
            except Exception:
                self.active = old
                raise
            return entry

    @staticmethod
    def _validate(config):
        if config.get("role") not in ROLES:
            raise ValueError("Choose a supported model type.")
        if config.get("layout") not in ("NHWC", "NCHW"):
            raise ValueError("Choose the model input layout.")
        if config.get("normalization") not in ("zero_one", "minus_one_one", "imagenet", "raw"):
            raise ValueError("Choose the model preprocessing.")
        if config.get("crop") not in ("box3d", "flat"):
            raise ValueError("Choose the crop used during training.")
        if config.get("output") not in ("probabilities", "logits"):
            raise ValueError("Choose whether the model returns probabilities or logits.")
        for name in ("width", "height"):
            if type(config.get(name)) is not int or not 32 <= config[name] <= 512:
                raise ValueError("Model dimensions must be between 32 and 512 pixels.")
        label = config.get("name", "").strip()
        if not label or len(label) > 80 or not label.isprintable():
            raise ValueError("Give this model version a name of up to 80 characters.")
        return dict(config, name=label)

    def install(self, config, data):
        config = self._validate(config)
        if not isinstance(data, bytes) or not 0 < len(data) <= MAX_MODEL_BYTES:
            raise ValueError("The model must be a nonempty ONNX file up to 64 MiB.")
        import onnxruntime as ort
        digest = hashlib.sha256(data).hexdigest()
        with self.lock:
            folder = self.root / "versions"
            folder.mkdir(parents=True, exist_ok=True)
            fd, temporary = tempfile.mkstemp(prefix=".model-", suffix=".onnx", dir=folder)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
                options = ort.SessionOptions()
                options.intra_op_num_threads = 2
                try:
                    session = ort.InferenceSession(temporary, sess_options=options,
                                                   providers=["CPUExecutionProvider"])
                except Exception as exc:
                    raise ValueError("The Pi could not load this ONNX model.") from exc
                inputs = session.get_inputs()
                if len(inputs) != 1 or inputs[0].type != "tensor(float)":
                    raise ValueError("Model needs one float32 image input.")
                h, w = config["height"], config["width"]
                shape = (1, h, w, 3) if config["layout"] == "NHWC" else (1, 3, h, w)
                try:
                    outputs = session.run(None, {inputs[0].name: np.zeros(shape, dtype=np.float32)})
                except Exception as exc:
                    raise ValueError("Model input does not match the selected dimensions and layout.") from exc
                sizes = [np.asarray(output).size for output in outputs]
                expected = {"occupancy": [[1], [2]], "visibility": [[1], [2]],
                            "piece": [[12], [6, 2]], "all13": [[13]]}[config["role"]]
                if sizes not in expected or any(not np.isfinite(output).all() for output in outputs):
                    raise ValueError(f"Unexpected model outputs {sizes}; expected {expected}.")
                destination = folder / (digest + ".onnx")
                os.replace(temporary, destination)
                entry = dict(config, sha256=digest, bytes=len(data), file=destination.name)
                entries = self.root / "entries"
                entries.mkdir(exist_ok=True)
                entry_path = entries / (config["role"] + "-" + digest + ".json")
                entry_path.write_text(json.dumps(entry, indent=2) + "\n")
                old = dict(self.active)
                self.active[config["role"]] = entry
                try:
                    self._save_active()
                except Exception:
                    self.active = old
                    raise
                return entry
            finally:
                if os.path.exists(temporary):
                    os.unlink(temporary)
