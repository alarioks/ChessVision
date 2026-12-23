# Step 4: board geometry

| Experiment | Results |
|---|---|
| Printable targets | [Board markers](print-targets/markers_a4_300dpi.png) and [ChArUco calibration sheet](print-targets/charuco_a4_300dpi.png) |
| Synthetic geometry | [Marker accuracy](synthetic/synthetic_marker_accuracy.md) and [grid](synthetic/grid_synthetic.png) |
| Lesson photo | [Grid overlay](lesson/grid_lesson.png) |
| Phone camera angles | [Overhead](phone-grid/grid_overhead.png), [30 degrees](phone-grid/grid_30deg.png), [45 degrees](phone-grid/grid_45deg.png) |
| Pi camera setup | [Position, crops and lock results](camera-setup/camera_setup.md) |
| Drift and change detection | [Alignment decision](drift/drift-diagnosis.md), [marker readings](drift/marker-drift-20261222-182343.csv), [stillness readings](drift/stillness-20261222-181031.csv) |

## DVC collections

The full-resolution [setup diagnostics](specs-30deg.dvc), [still pair](tape-drift-20261222-183302.dvc)
and [nudge pair](tape-nudge-20261222-183753.dvc) retain their original collection IDs.
The links above point to the records. To retrieve a collection, use its repository-relative
path without the .dvc extension, for example:

```sh
python3 -m tools.storage fetch results/step-4-board-geometry/specs-30deg
```
