# Step 7 traceability verification

The `physical-pilot-v1` validation release is linked to experiment
`cv-exp-a86e1b95efd9dfb1`, standalone run `cv-run-8f19c5bbcfaba324`,
occupancy evaluation `cv-eval-1eeae66240537db3`, joint evaluation
`cv-eval-bebb5eaa592863d1`, and report `cv-report-d4241bea3e8f494c`.
The records retain release and split hashes, source IDs, command, code revision,
environment lock hash, seed, status, output hashes and operator conclusion.

The M1 research catalog returned these records with no missing links. Regenerating
the report created linked child `cv-report-1ce47e4e05b2401d`; recomputing saved
evaluation metrics created linked child `cv-eval-6a6d5694ea905afc`. Their counts
and balanced accuracy matched their parents. A small synthetic record test cites
two runs in one comparison report, regenerates it exactly and rejects a modified
source evaluation. The existing Step 5 change report opened without migrating it.
The physical baseline was independently rerun on M1; confusion matrices and
metrics matched, and `scores.csv` was byte identical.

Step 7's Reproduce action resolves required inputs before a replay. Report and
saved-confusion recomputation work now. Model training replay and frozen-checkpoint
inference require the Step 8 trainer and evaluator. No model performance is claimed
from this baseline, and the final test set remains reserved.
