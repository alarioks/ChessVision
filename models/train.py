"""Train a notebook-defined Keras model and save a separate record for each run.

The notebook owns the architecture, compilation, input pipeline and data
splits. See models/README.md for a small example.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import random
import secrets
import time

import numpy as np
import tensorflow as tf


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def train(
    model,
    train_data,
    validation_data,
    *,
    epochs=3,
    seed=7,
    run_dir=None,
    metadata=None,
    monitor="val_loss",
    mode="min",
    callbacks=None,
    verbose=1,
):
    """Fit an already compiled Keras model.

    Data must be batched `tf.data.Dataset` objects yielding (inputs, labels)
    or (inputs, labels, sample_weights). The notebook selects model inputs,
    losses, optimizer, metrics, batch size, preprocessing and augmentation.

    Returns (history, run_path). The best full model is saved as best.keras,
    and the final full model is saved as latest.keras. Set the random seed
    before constructing the model if you want repeatable initialization.
    """
    if not isinstance(model, tf.keras.Model):
        raise TypeError("model must be a tf.keras.Model")
    if not getattr(model, "optimizer", None):
        raise ValueError("Compile the model with model.compile() before training.")
    if not isinstance(train_data, tf.data.Dataset) or not isinstance(validation_data, tf.data.Dataset):
        raise TypeError("train_data and validation_data must be batched tf.data.Dataset objects.")
    if type(epochs) is not int or epochs < 1:
        raise ValueError("epochs must be a positive integer.")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be a non-negative integer.")
    if not isinstance(monitor, str) or not monitor.startswith("val_"):
        raise ValueError("monitor must name a validation metric such as val_loss.")
    if mode not in ("min", "max"):
        raise ValueError("mode must be min or max.")
    if metadata is not None and not isinstance(metadata, dict):
        raise TypeError("metadata must be a dictionary.")
    # Reject values we cannot record before creating the run.
    json.dumps(metadata or {}, allow_nan=False)

    tf.keras.utils.set_random_seed(seed)
    random.seed(seed)
    np.random.seed(seed)
    run_id = datetime.now(timezone.utc).strftime("keras-%Y%m%d-%H%M%S-") + secrets.token_hex(4)
    root = Path(run_dir).expanduser() if run_dir is not None else PROJECT_ROOT / "runs"
    folder = root / run_id
    folder.mkdir(parents=True, exist_ok=False)
    record = {
        "id": run_id,
        "status": "running",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "framework": "tensorflow",
        "tensorflow_version": tf.__version__,
        "keras_version": tf.keras.__version__,
        "epochs_requested": epochs,
        "seed": seed,
        "monitor": monitor,
        "mode": mode,
        "model_name": model.name,
        "optimizer": tf.keras.optimizers.serialize(model.optimizer),
        "metadata": metadata or {},
    }
    _write_json(folder / "run.json", record)
    start = time.monotonic()

    class RequireMonitor(tf.keras.callbacks.Callback):
        def on_epoch_end(self, epoch, logs=None):
            if monitor not in (logs or {}):
                raise ValueError(f"Metric {monitor!r} was not produced. Available: {list(logs or {})}")
            if not np.isfinite(float(logs[monitor])):
                raise ValueError(f"Metric {monitor!r} is not finite at epoch {epoch + 1}.")

    csv_logger = tf.keras.callbacks.CSVLogger(str(folder / "log.csv"))
    run_callbacks = [
        RequireMonitor(),
        tf.keras.callbacks.ModelCheckpoint(
            str(folder / "best.keras"), monitor=monitor, mode=mode,
            save_best_only=True,
        ),
        csv_logger,
        *(callbacks or []),
    ]
    try:
        history = model.fit(
            train_data, validation_data=validation_data, epochs=epochs,
            callbacks=run_callbacks, verbose=verbose, shuffle=False,
        )
        model.save(folder / "latest.keras")
        values = [float(value) for value in history.history[monitor]]
        best_index = int(np.argmin(values) if mode == "min" else np.argmax(values))
        record.update(
            status="complete",
            epochs_completed=len(history.epoch),
            best_epoch=history.epoch[best_index] + 1,
            best_value=values[best_index],
        )
    except BaseException as error:
        record.update(status="interrupted" if isinstance(error, KeyboardInterrupt) else "failed",
                      error=str(error) or type(error).__name__)
        raise
    finally:
        csv_logger.on_train_end()
        record["elapsed_seconds"] = time.monotonic() - start
        _write_json(folder / "run.json", record)
    return history, folder
