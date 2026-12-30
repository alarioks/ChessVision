# Model research

Use this folder for your notebooks, model experiments and training code. Run
compute-intensive work on the M1, where the versioned datasets are stored.
You can choose TensorFlow, NumPy, PyTorch or other tools for your own work.
Install packages in an appropriate M1 environment after checking disk space.

The existing PyTorch pilot is retained as a reference:

| File | Purpose |
| --- | --- |
| `dataset.py` | Read the physical pilot release and create square crops |
| `architectures.py` | Create the pilot model architectures |
| `train.py` | Run the existing standalone training loop |
| `evaluate.py` | Score its saved checkpoints on validation |
| `show_samples.py` | Display training crop examples |
| `configs/` | Settings for the existing pilot runs |
| `train-requirements-locked.txt` | Dependencies used by the PyTorch pilot |

The former `tools.*` commands and `chessvision.dataset` and
`chessvision.models` imports remain available for existing workflows. The
root `configs` path and the former requirements path point here.

Keep notebooks and source code in Git. Keep datasets in M1 DVC and large
checkpoints out of Git. Save experiment reports and figures in the relevant
`results/step-8-recognition/` folder. The existing `runs/` directory and
the occupancy checkpoint remain on M1.
