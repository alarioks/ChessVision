# Model research

Use this folder for your notebooks, model experiments and training code. Run
compute-intensive work on the M1, where the versioned datasets are stored.
You can choose TensorFlow, NumPy, PyTorch or other tools for your own work.
Install packages in an appropriate M1 environment after checking disk space.

The model training tools are:

| File | Purpose |
| --- | --- |
| `train.py` | Train a compiled Keras model supplied by your notebook |
| `tensorflow_data.py` | Load physical pilot crops as TensorFlow datasets |

Keep notebooks and source code in Git. Keep datasets in M1 DVC and large
checkpoints out of Git. Save experiment reports and figures in the relevant
`results/step-8-recognition/` folder. The existing `runs/` directory and
the occupancy checkpoint remain on M1.

The old PyTorch training code and its CLI have been removed. Existing PyTorch
checkpoints remain on M1 and cannot be loaded as Keras models.

## TensorFlow notebook workflow

Your notebook defines the architecture and calls `model.compile`. Set the
seed before building the model. For a notebook opened in `models/`, make the
project root importable:

```python
import sys
from pathlib import Path
project = Path.home() / "ChessVision"
sys.path.insert(0, str(project))

import tensorflow as tf
from models.tensorflow_data import physical_dataset
from models.train import train

tf.keras.utils.set_random_seed(7)  # Before creating your model.

train_data, train_info = physical_dataset(
    split="train", task="occupancy", batch_size=32,
    normalization="zero_one", augment=True, seed=7,
)
val_data, val_info = physical_dataset(
    split="val", task="occupancy", batch_size=32,
    normalization="zero_one", augment=False, seed=7,
)

# Build your Keras model and call model.compile(...) here.
# Ensure its input shape is (128, 96, 3) and its outputs, loss and labels agree.

# When ready to train:
# history, run_path = train(
#     model, train_data, val_data, epochs=3, seed=7,
#     metadata={"training_data": train_info, "validation_data": val_info},
# )
# print(run_path)
```

The loader requires TensorFlow, NumPy, OpenCV and python-chess. It loads the
physical pilot only. It uses the same `box3d` crops as the prior run, with
optional brightness and contrast augmentation, and produces channels-last
`(height, width, 3)` tensors. `zero_one` scales pixels to 0–1.
`imagenet` additionally applies the mean and standard deviation from the
PyTorch pilot. Choose preprocessing that matches your own architecture.
Tasks supported are `occupancy`, `all13` and `piece`. The piece task
selects occupied squares and returns a dictionary with `type` and `colour`
labels. Name your Keras output heads to match those keys. Piece types are
pawn, knight, bishop, rook, queen and king, numbered 0–5. Colour is 0 for
white and 1 for black. The Wölflein occupancy crop and synthetic data loader
remain open.

`train` saves a new folder under `runs/`, with `best.keras`,
`latest.keras`, `log.csv` and `run.json`. By default the best checkpoint
has the lowest validation loss. Set `monitor` and `mode` explicitly to use
another validation metric. The PyTorch pilot instead selected the highest
validation balanced accuracy. Provide dataset and preprocessing metadata as
above. This helper does not automatically record the notebook source or
integrate with Guild, and does not implement resume.
