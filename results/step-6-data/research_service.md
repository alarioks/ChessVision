# Step 6.10b · Isolated M1 research service

M1 runs Guild AI 0.9.0 and TensorBoard 2.20.0 in an isolated Python 3.11.18 environment. The project vision interpreter remains Python 3.14.8. Requirements are locked in `research/requirements-locked.txt`. DVC remains separate. The setup commands are in `research/README.md`.

Two named smoke jobs were submitted, with seed/scale 3/4 and 5/6. Guild completed both and logged metrics 12 and 30, using the isolated Python 3.11 interpreter. Jobs ran as distinct M1 user systemd units. Research health reported Guild and TensorBoard versions and available disk. The GUI on Training → Runs presents connectivity and durable job IDs. The M1 bridge rejects arbitrary operations and invalid flags before starting a process. Local Pi camera and previously saved M1 experiment views retain their existing routes.

Training recipes, actual model runs and charts are Step 8.4. TensorBoard's version command reported its reduced feature set because TensorFlow is not installed in this isolated environment. No model accuracy was measured.
