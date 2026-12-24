# Step 4: board geometry

## Field decision, 2026-12-23

**Proceed to Step 5.1 with the existing recordings.** No more wall tests,
marker-gap adjustments or calibration captures are needed for this decision.
The investigation is complete; the original field targets did not all pass.

| Question | What the existing images showed | Decision |
|---|---|---|
| Why did the alarm keep firing? | Features on the wall shifted and rotated slowly without a board. The alarm kept comparing each frame with the same old camera coordinates. | Align to the board markers before comparing squares. No table marks. |
| Why did accurate measurements leave an error? | The three Pi locks used 55 mm squares and a 10 mm gap. Replaying the same corners with 38 mm and 5 mm reduced mean error from 15.35 to 2.83 warped px. Individual marker edges and orientations still differ from the ideal layout. | Use the measured geometry. Do not treat the residual as a movement threshold. |
| Does it matter for recording? | In the best visibility run, the marker fit averaged 2.657 warped px but the aligned corners differed from the reference by only 0.056 warped px on average. There were no false square flags in 49 comparisons. Other runs had skips and false flags. | Use the high view as the first change-detection example, not as an approved piece-recognition setup. |

**Still unproven:** a measured 1 mm bump with zero false alarms in 10 minutes,
1 px geometry accuracy, full piece containment and reliable move detection.
Keep the last accepted position when alignment is unreliable. Re-establish
geometry after a large shift, then check for a move before accepting a new
position. This is the policy to test, not a claim about the live code.

## Evidence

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
