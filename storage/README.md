# ChessVision storage

Git versions code, reports, DVC pointers and SHA-256 inventories. DVC associates a
pointer with file contents. Its cache speeds up local reads. The M1 remote keeps
objects accessible to other machines. A separate disk is needed for a backup.
Each ID is a relative directory such as `data/sessions/20261222-1756`. Use a new ID
for every correction. Never ingest a folder while a recorder is writing to it.

```mermaid
flowchart LR
  Pi -->|rsync originals| M1
  M1 -->|DVC push| Store[M1 object store]
  Store -->|temporary restore when needed| M1
  M1 -->|catalog summaries and selected results| Pi
  M1 -->|reanalysis frames in memory| Pi
  Pi -->|new versioned reports| M1
  M1 -->|verified ONNX bundle| Pi
  GitHub <-->|code and pointers| M1
  GitHub <-->|code and pointers| M4
  GitHub -->|code| Pi
```

## Experiment catalog

The [browser workspace](../preview/README.md#browse-past-experiments) reads collection metadata from M1. An archive entry is identified by its lab ID or a stable hash of the DVC path. A hash of the complete file inventory identifies the exact source for each run. The Pi keeps the searchable index across restarts. Reading a report never starts a DVC restore.

An operator starts reanalysis explicitly. The M1 worker validates the requested range and the SHA-256 inventory before serving frames over SSH. A missing M1 working tree is restored to temporary storage on M1. Frame data on the Pi stays in memory. New results are checked and renamed into `results/step-<number>-<topic>/experiments/<id>/analysis-*/` on M1. The web app leaves Git publication to a separate review.

## Current home setup

Use ~/ChessVision on M1. The Desktop checkout is the older working copy.
In chessvision-infra the M1 and Pi windows attach to persistent remote sessions.
On Pi the tmux launcher is ~/.local/bin/tmux. The default DVC remote is m1.
See [migration status](migration.md) for the checks performed.

## Home network setup

Run commands from the repository root. Use the same Git revision on each host.
The M4 workspace is `tmux attach -t chessvision-infra` (inside tmux use
`tmux switch-client -t chessvision-infra`). The M1 and Pi windows start as local shells.
Use `ssh -t cv-m1 'tmux new-session -A -s chessvision'` or the equivalent with
`cv-pi`. Detach with Ctrl+B then D. A remote tmux session survives SSH loss.

Use per-host SSH keys. Set HostName, User and IdentityFile for cv-m1 and cv-pi
in the M4 SSH config. On M1 configure cv-pi with an M1 key. Verify host fingerprints
locally before authorizing keys. The Pi repository must be at ~/ChessVision.
Keep the M1 on Asahi Linux and awake for transfers. Capture can continue offline.

Check `df -h .`, `git status -sb`, `git rev-parse HEAD` and `du -sh data results`
on every machine. Save local configuration and code differences before updating.
Install rsync, tmux and Git on each host. M1 and M4 use isolated DVC:

```sh
uv tool install --python 3.12 'dvc[ssh]==3.67.1'
# M1 only, creates ~/chessvision-storage/dvc-store
python3 -m tools.storage configure m1
# M4 only, after cv-m1 reaches the M1 home directory
python3 -m tools.storage configure m4
```

Run configure once per clone. DVC stores addresses in ignored .dvc/config.local.
Check `dvc remote list`. Use `dvc remote modify --local m1 url URL` if the address changes.
The M4 pilot is a local rehearsal. Once connected, transfer the four pilot collections
from its cache with `dvc push -r m1` before sharing these pointers.

## Worked example

The tape experiment has two full-resolution frames. On M4 use the pilot while
the network rollout is pending. Once configured, omit `--remote pilot` to use M1.

```sh
python3 -m tools.storage list
id=results/step-4-board-geometry/tape-drift-20261222-183302
python3 -m tools.storage fetch "$id" --remote pilot
python3 -m tools.storage verify "$id"
open "$id/start.png" "$id/end.png"
```

Fetch verifies existing collections in place. In a clean checkout it runs a targeted
`dvc pull` then recomputes every SHA-256 digest. Repeat with
`results/step-4-board-geometry/tape-nudge-20261222-183753` to compare movement.
These are separate recordings. Keep findings and small tables in Git.

## Daily workflow

1. Develop on M4, review the changes, commit the relevant files and share the branch.
   Sync clean machines to the chosen revision. Record that revision and any local
   changes with the capture. Keep the resolved camera and geometry settings in the session.
2. On Pi, run the experiment in a fresh directory. For example, the existing camera
   setup command writes to `data/setup/specs-30deg`. Wait until capture finishes.
3. On M1, pull the complete directory over SSH. Replace the example ID and revision
   with those of the actual recording. Unknown historical fields default to unknown.

```sh
id=data/setup/specs-30deg
python3 -m tools.storage status
python3 -m tools.storage ingest "$id" --dry-run
python3 -m tools.storage ingest "$id"
python3 -m tools.storage publish "$id" --source pi --revision unknown
git diff --cached --stat
```

Ingest checks the source before and after rsync and verifies the local copy before
promotion. Transfers stage under .storage/incoming on the same filesystem. Reissue
the same command after disconnection. An identical import verifies in place.
On mismatch retain both copies, resolve the source ID and start a new import.
Publish runs `dvc add --no-relink` and a targeted `dvc push`, then stages metadata.
Review the staged paths before committing. Push Git metadata only after objects exist
on M1. On M4 fetch the Git revision and use `python3 -m tools.storage fetch "$id"`.

4. For a restore, clone into a separate directory, select the experiment's Git revision,
   configure its remote, fetch the ID and verify. Keep originals until a second disk
   holding the object store and Git metadata has passed a restore.

## Later stages

- Step 5 uses data/experiments/<name> for lossless sequences. Replay the same ID
  across change detection settings and commit the comparison table.
- Step 6 versions each session with PGN and frame mapping. Freeze manifests, hashes
  and game-grouped splits under data/releases/<id>. Keep final evaluation games separate.
- Steps 7-8 record release ID, revision, seed, config, environment, class order and
  metrics under runs/<id>. Publish selected completed runs. Regenerate disposable crops.
- Step 9 replays fixed games with named releases and records move errors and PGNs.
- Step 10 publishes models/<id> containing ONNX, class order and preprocessing settings.
  From M1 use `python3 -m tools.storage deploy models/<id> --dry-run`, then omit
  --dry-run to transfer and switch the Pi's models/current link. Use
  `python3 -m tools.storage rollback` to restore models/previous after a second release.
  Delivery verifies bytes. Validate model behavior separately before live use.
- Step 11 compares markerless and marker-based methods on the same stored sessions.

For storage estimates reserve up to three copies (workspace, cache, store) on M1.
The CLI budgets 20 GiB of free space on the working volume beyond this estimate.
Inspect all volumes separately if storage paths change. No automatic garbage collection.
