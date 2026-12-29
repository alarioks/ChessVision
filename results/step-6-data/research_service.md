# Step 6.10b · Isolated M1 research service

M1 runs Guild AI 0.9.0 and TensorBoard 2.20.0 in an isolated Python 3.11.18 environment. The project vision interpreter remains Python 3.14.8. Requirements are locked in `research/requirements-locked.txt`. DVC remains separate. The setup commands are in `research/README.md`.

Two named smoke jobs were submitted, with seed/scale 3/4 and 5/6. Guild completed both and logged metrics 12 and 30, using the isolated Python 3.11 interpreter. Jobs ran as distinct M1 user systemd units. Research health reported Guild and TensorBoard versions and available disk. The GUI on Training → Runs presents connectivity and durable job IDs. The M1 bridge rejects arbitrary operations and invalid flags before starting a process. Local Pi camera and previously saved M1 experiment views retain their existing routes.

Training recipes, actual model runs and charts are Step 8.4. TensorBoard's version command reported its reduced feature set because TensorFlow is not installed in this isolated environment. No model accuracy was measured.

## Completion checks · 2026-12-29

The M1 worker accepts only typed `health`, `list`, `detail` and named `start` operations. The available start operation is a bounded Guild infrastructure check. It validates the job ID, seed, scale, optional dataset release ID, sampling weights and stage order before any process starts. It launches a fixed argument list through an M1 user systemd unit. A repeated ID with the same settings returns the existing job; different settings are rejected. The GUI stores the pending ID, refreshes job state every 15 seconds, shows disk space and tool versions, and marks cached health and jobs stale when M1 is disconnected. Actual model recipes are scheduled for Step 8.4.

On M1, invalid operation, out-of-range seed, unknown release, invalid weights and malformed ID created no new job (count remained two). One valid request submitted twice created exactly one new job. After restarting the M1 publisher, its ID `research-0123456789abcdee` resolved through the Pi bridge as complete, metric 14, with child interpreter `/home/samarpan/ChessVision/.storage/research-venv/bin/python`. The two earlier independent Guild checks had metrics 12 and 30 under that same Python 3.11 environment.

During a deliberate M1 publisher disconnect, Pi status and cached experiment catalog returned HTTP 200; the research endpoint reported M1 unavailable. After reconnect, job detail and an archived experiment report loaded through the bridge (HTTP 200); a local guided session photo also loaded (HTTP 200). Both M1 and Pi test suites passed, 166 tests each. The M1 run reported one third-party Python deprecation warning.
