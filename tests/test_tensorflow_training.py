"""Checks for notebook-defined Keras models and the physical data adapter."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    import numpy as np
    import tensorflow as tf
except ImportError:
    tf = None


@unittest.skipIf(tf is None, "TensorFlow is not installed")
class TensorFlowTrainingTest(unittest.TestCase):
    def setUp(self):
        from models.train import train
        self.train = train
        x = np.arange(32, dtype=np.float32).reshape(8, 4) / 32
        y = np.arange(8, dtype=np.int32) % 2
        self.data = tf.data.Dataset.from_tensor_slices((x, y)).batch(4)
        self.model = tf.keras.Sequential([
            tf.keras.Input(shape=(4,)),
            tf.keras.layers.Dense(1, activation="sigmoid"),
        ])
        self.model.compile(optimizer="adam", loss="binary_crossentropy")

    def test_saves_reloadable_checkpoints_and_history(self):
        with tempfile.TemporaryDirectory() as folder:
            history, run = self.train(
                self.model, self.data, self.data, epochs=2, run_dir=folder,
                metadata={"dataset": "test"}, verbose=0,
            )
            record = json.loads((run / "run.json").read_text())
            self.assertEqual(record["status"], "complete")
            self.assertEqual(len(history.epoch), 2)
            self.assertEqual(record["metadata"]["dataset"], "test")
            self.assertEqual(record["optimizer"]["class_name"], "Adam")
            self.assertTrue((run / "log.csv").is_file())
            self.assertTrue((run / "latest.keras").is_file())
            loaded = tf.keras.models.load_model(run / "best.keras")
            self.assertEqual(tuple(loaded(np.zeros((1, 4))).shape), (1, 1))

    def test_missing_monitor_records_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "not produced"):
                self.train(self.model, self.data, self.data, epochs=1,
                           run_dir=folder, monitor="val_missing", verbose=0)
            run = next(Path(folder).iterdir())
            self.assertEqual(json.loads((run / "run.json").read_text())["status"], "failed")

    def test_piece_task_two_output_model(self):
        inputs = tf.keras.Input(shape=(4,))
        outputs = {
            "type": tf.keras.layers.Dense(6, name="type")(inputs),
            "colour": tf.keras.layers.Dense(2, name="colour")(inputs),
        }
        model = tf.keras.Model(inputs, outputs)
        model.compile(
            optimizer="adam",
            loss={
                "type": tf.keras.losses.SparseCategoricalCrossentropy(from_logits=True),
                "colour": tf.keras.losses.SparseCategoricalCrossentropy(from_logits=True),
            },
        )
        x = np.zeros((8, 4), dtype=np.float32)
        labels = {"type": np.arange(8, dtype=np.int32) % 6,
                  "colour": np.arange(8, dtype=np.int32) % 2}
        data = tf.data.Dataset.from_tensor_slices((x, labels)).batch(4)
        with tempfile.TemporaryDirectory() as folder:
            history, run = self.train(model, data, data, epochs=1,
                                      run_dir=folder, verbose=0)
            self.assertIn("val_loss", history.history)
            loaded = tf.keras.models.load_model(run / "best.keras")
            self.assertEqual(set(loaded(x[:1])), {"type", "colour"})

    def test_geometry_supports_file_and_json_pointer(self):
        from models import tensorflow_data
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "board.json").write_text('{"rvec": [1, 2, 3]}')
            (root / "session.json").write_text('{"relocks": [{"board": {"rvec": [4, 5, 6]}}]}')
            with patch.object(tensorflow_data, "ROOT", root):
                self.assertEqual(tensorflow_data._geometry("board.json")["rvec"], [1, 2, 3])
                self.assertEqual(tensorflow_data._geometry("session.json#/relocks/0/board")["rvec"], [4, 5, 6])

    def test_validation_augmentation_is_rejected(self):
        from models.tensorflow_data import physical_dataset
        with self.assertRaisesRegex(ValueError, "only allowed for training"):
            physical_dataset(split="val", augment=True)


if __name__ == "__main__":
    unittest.main()
