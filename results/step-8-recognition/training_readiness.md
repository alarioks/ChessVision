# Step 8 training handoff

> Historical handoff. The PyTorch training code and commands described below
> were removed. See `models/README.md` for the current TensorFlow workflow.

The first standalone M1 training path is prepared. The frozen
`physical-pilot-v1` release contains 300 training frames (19,200 squares)
and 106 validation frames (6,784 squares) from separate physical plays.
The final test split is not used. M1 has a dedicated Python 3.11 environment
at `.storage/train-venv`; its package versions are pinned in
`research/train-requirements-locked.txt`. The Guild 3.11 environment remains
separate. `tools/show_samples.py` wrote plain, augmented and diagnostic grids;
their labels and projected target-square overlays were visually checked.

The 64-image memorization check reached 100% training accuracy. A short
pretrained MobileNetV3 Small pilot and a full-data timing pass ran on M1.
The full-data epoch took about two minutes on the M1 CPU. All assistant-created
training runs and evaluation outputs were **removed at the owner's request**.
The saved sample grids are preparation artifacts. There is no retained model
checkpoint or reported model performance.

## Training order

| Order | Model | Training targets | Purpose and requirements |
| --- | --- | --- | --- |
| 0 | Debug CNN occupancy | 64 squares, 2 classes | Pipeline check only; random initialization, no augmentation, must memorize all 64. Completed as a preparation check. |
| 1 | MobileNetV3 Small occupancy | All 64 squares per training frame, 2 classes | First owner-run physical-data pilot; ImageNet weights, 96×128 box3d crops, fixed release/split. Run config: `configs/full_occupancy_mobilenet.json`. |
| 2 | MobileNetV3 Small piece | Occupied squares, shared 6-type and 2-colour heads | Run after inspecting occupancy errors. Same release and crop; never judge full-board performance from true-occupied crops alone. Config: `configs/full_piece_mobilenet.json`. |
| 3 | Mulac reference pair | Occupancy, then type and colour | Check the exact code/report model version and recipe first; the report and current code differ on the piece backbone. Compare under the same split and budget. |
| 4 | Direct 13-class model | All squares, 13 labels | Compare with the two-stage system on the same validation frames. |
| 5 | Controlled variants | Real, synthetic and mixed data; crop and augmentation variants | Change one factor at a time, repeat finalists with matched seeds, evaluate on fixed validation games, then open reserved test data only for frozen finalists. |

## Owner command

On M1, in `~/ChessVision`, run:

```sh
.storage/train-venv/bin/python -m tools.train --config configs/full_occupancy_mobilenet.json
```

The command prints a unique `runs/<run-id>` path. `run.json` records inputs
and status; `log.csv` shows epoch progress; `best.pt` is the earliest checkpoint
with the best validation balanced accuracy. After it finishes, run:

```sh
.storage/train-venv/bin/python -m tools.evaluate runs/<run-id> --split val
```

The evaluator writes `eval_val.json` and `scores_val.csv` under
`results/step-8-recognition/<run-id>/`. The first config runs three epochs
over the entire physical training split; it is a pilot recipe, not a frozen
final model.

## Work still open for controlled training comparisons

Step 8.1's model/paper review; Step 8.2's synthetic source adapter, alternate
crops and fuller augmentation; Step 8.4a–c's Guild, TensorBoard, durable GUI
queue, resume and sweeps; Step 8.5's complete two-stage board evaluation and
error review; Step 8.6's faithful Mulac reference. Those are needed before
comparing and selecting reference models. The first owner-run occupancy pilot
can start now from the standalone command above.
