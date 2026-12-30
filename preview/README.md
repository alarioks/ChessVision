# ChessVision workspace

From the project root on your Mac, run

```sh
sh preview/workspace.sh
```

At startup choose **1 (local network)** or **2 (Tailscale)**. To skip the menu,
use `sh preview/workspace.sh --local` or `sh preview/workspace.sh --tailscale`.
Local mode uses `cv-pi-lan` and `cv-m1-lan`; Tailscale mode uses `cv-pi` and
`cv-m1`. The M1 publisher uses its own `cv-pi` SSH configuration for the
connection from M1 to Pi.

Open [ChessVision](http://localhost:8096). Leave the tunnel terminal open. If an existing tunnel is already working, the command reuses it. The sidebar holds the navigation and **Guide**. On a narrow screen open the menu at the top left. Capture, confirmation and local review work with M1 offline. Connect M1 for historical results, reanalysis and publication.

## Record a live game

1. Set the physical board to the standard starting position. Enter the player
   names, confirm the starting position and select **Start game**. The digital
   board shows the trusted record.
2. **Set reference** captures a clear view and uses squares empty in the recorded
   position as lighting controls. The physical board must match the record.
3. With no models selected, enter legal moves manually using SAN (`Nf3`) or
   UCI (`g1f3`). The app rejects illegal moves. Pause, resume, undo and finish
   are available. A PGN is saved after each change in `data/live-game/games/`,
   and **Download PGN** retrieves the current game.
4. **Deployment** accepts ONNX models from this computer or from `models/`,
   `runs/` and Guild runs on M1. Specify the task, crop, input layout and
   preprocessing used for training. The app checks input and output shapes and
   keeps earlier versions on the Pi for selection. Keras models must be exported
   to ONNX first. The automatic path requires a visibility model and either an
   all13 model or an occupancy model plus a piece model.
5. After selecting models, start the game, set the reference and explicitly
   enable automatic recognition. The app compares the full board against legal
   positions and waits for two clear agreeing frames. It verifies lighting using
   squares empty before and after the candidate. Uncertainty holds the record.

Model scores, visibility detection, confidence thresholds and live performance
still require testing with the operator's trained models and real games.
Automatic results are experimental until those checks are complete. Manual
moves are marked in the PGN.

## Find a tool

| Area | What you can do |
|---|---|
| Workspace | Inspect the Pi feed under **Live inspection**. Follow a PGN in **Collect**. Use **Experiments** for timed clips, analysis, the M1 catalog and Trash. |
| Deployment | Add, select and reselect ONNX model versions for the Pi. |

Training and research use the operator's notebooks and Guild View on M1.

## Record a guided game

If the board or camera shifts, leave the pieces on their current squares and choose **Relock board** between captures. From a paused session use **Relock board and resume**. Show all four markers and hold still for 30 camera frames. Each accepted photo keeps the alignment used when it was taken.

1. Match the physical board to the configured measurements. The playing area excludes the border. In **Live inspection → Aligned board** check that a1 is at bottom left. Hold the board and camera fixed throughout one session.
2. Open [Collect → Guided replay](http://localhost:8096/#collect). Start with **train_01** in daylight. Set up the standard starting position. See the [six-game guide](../results/step-6-data/pilot_games.md) for the full order and special moves. Each game already has a lighting assignment and split. A ply is one player's move.
3. Set the session name, camera position and chess set. Leave **Photos per position** at one for the first check. Two or three photos form a burst with about a second between photos. Keep your hands clear throughout the burst.
4. Confirm setup and choose **Lock board**. The Pi takes 30 observations, saves the calibration and camera settings, and resets the old live reference. Check any highlighted middle-rank warnings. The check compares square centres with other squares of the same colour. It can miss a piece or flag a shadow.
5. At **Starting position**, choose **Capture position**. This freezes the exact full-resolution JPEG in memory. Inspect it beside the diagram. Open a photo to enlarge it. If a hand, blur or misplaced piece is visible, use **Retake** and correct the position. When every photo is correct, tick the confirmation and choose **Accept & continue**. This saves ply 0.
6. Play only the displayed move. Read the extra piece instructions for castling, en passant and promotion. Wait for **Still** or capture manually if movement detection stalls. Confirm each position as above. Motion and empty-square checks provide hints. The operator verifies the physical position.
7. **Undo** (`U`) reopens the previous decision. Arrange the board to match the diagram. The withdrawn photos stay in the history and leave the active CSV. **Skip** (`S`) records a missing photo for a move already played. Subsequent labels retain their original ply numbers. Setup cannot be skipped. **Pause** (`Q`) keeps accepted frames and discards unconfirmed photos. Resume from [Sessions](http://localhost:8096/#collect/sessions) with the same camera, calibration and board placement. Reopening the browser during recording also works.
8. After the last move use **Pause**. In **Collect → Sessions**, open the session and choose **Run sync check**. Inspect suspicious photos beside their intended boards. Review decisions are optional for archiving. For a retake, resume, undo back to the affected ply, restore the physical position and replay from there. Rerun the check after editing. Resume and choose **Finish session** when satisfied. This closes editing. Browse saved positions with the arrows or photo selector. Check skipped plies, assigned split and storage use. Confirm **Publish to M1** to archive the original session. M1 checks the files after a fresh DVC restore. The Pi keeps a receipt. **Remove Pi copy** is a separate, confirmed action that ends local photo review.

The check compares consecutive photos using squares empty in both expected positions to estimate lighting. A matching change cannot identify the piece. Review each photo during capture. Exclusions are stored in the session’s `sync.json` for downstream dataset builders. For a read-only CLI report on the host with the photos, use `python -m tools.check_session SESSION_ID` from the repo root. Exit code 1 indicates outstanding review.

Check the first physical game with the Step 6.5 sync review before collecting the other five. Until then, keep its Pi copy for review. Archiving a recording does not release it as a training dataset.

### Terminal recording

On the Pi, run from the repository root. Use the browser preview through the same tunnel.

```sh
.venv/bin/python -m tools.record_game --pgn games/train_01.pgn \
  --session "Daylight 01" --lighting daylight --position Fixed --set "35 mm board"
```

The command shares the workspace camera. If the service is stopped, running the command on the Pi starts a temporary loopback workspace for the duration of the command. Use `--samples 2` or `--samples 3` for bursts. Resume a paused game with `.venv/bin/python -m tools.record_game --resume <session-id>` using the ID in **Session details**. A different standard-start PGN can be supplied. A renamed pilot keeps its game ID and split. Other games start unassigned.

Each Pi session lives under `data/sessions/<id>/`. The journal in `session.json` tracks the game ID, camera position, lighting, split, chess set, skipped plies, withdrawn decisions and resumes. `game.pgn`, `board.json`, `intrinsics.json` and `camera.json` preserve the score and setup. In `frames.csv`, map `frame` to `frames/{frame:04d}.jpg` and `ply` to the position after the move. The time is UTC. JPEG quality is 95. Bursts repeat the same ply. Undo can leave gaps in the frame numbers. Only active CSV rows are candidates for downstream labels.

## Run a timed experiment

1. Set up any known chess position. Keep the board and camera fixed. Check that **Markers** reads **4 of 4** and **Motion** settles to **Still**. In **Aligned board**, verify that a1 is at bottom left.
2. Choose **New experiment**, name it `Baseline 01` and select **Baseline**. The test fixes the length at 30 seconds.
3. Select **Pick on board**. Tap several empty squares of **both colours** away from the action. For example, use `a3 b3 g3 h3 a6 b6 g6 h6` only if all eight are actually empty and will stay visible. Click **Use these squares**. Add notes about position and lighting. Confirm the checkbox.
4. Click **Start capture**. Keep your hands clear during the 30-frame lock, then leave everything alone until the countdown ends. The Pi saves automatically. **Stop early** keeps frames already saved. You can reopen the browser during recording.
5. In **Review**, play the clip once. If the board was clear and unchanged throughout, keep the prefilled first and last times, select **Readable · unchanged**, click **Add interval**, then **Save review**. If anything interfered, label just the portions you verified.
6. Choose **Go to analysis**. Leave all four tools selected and click **Run analysis**. Examine **Recording results**, expand the labeled interval and look for frames with false candidates. Click a spike on the graph to see that frame. Expand **All 64 square scores** for the spatial pattern.
7. Choose **Publish to M1**, then confirm the transfer on the Publish tab. Wait for **Verified on M1**. Finish all frame review and labeling before removal. **Open M1 results** shows the verified copy. Choose **Remove Pi copy** and confirm to free space. Reanalysis remains available from the catalog.

Use **Experiments** to search by name or filter by test. **Repeat test** copies the setup, suggests the next numbered name, and requires fresh confirmation. Every capture has its own ID. Return the pieces to the same starting position and check the controls before each repeat.

## Browse past experiments

1. Open [Experiments](http://localhost:8096/#experiments). Search by name, ID or folder, or filter by test. **Supporting data** includes setup, calibration, session and geometry collections. **Study reports** groups findings across captures by project step.
2. Select a collection to see its date, size, source information and available results. This reads the file list only. A study report can cover multiple recordings.
3. Select an individual report, plot, score table or JSON file to load it from M1. The CSV preview shows up to 50 rows and 64 columns. **Download** saves the full file to your browser. No recording is requested.
4. Choose **Reanalyze** on a supported recording. Select the tools and a frame or move range. Try a short range first. **Run reanalysis** starts a Pi job. Closing the tab leaves the job running. **Stop reanalysis** discards unfinished work.
5. Open the new version in the collection. Earlier versions remain available. A recording that still has a Pi copy opens in Review. Choose **Publish → Open M1 results** to see the archive versions.

Open an experiment and choose **Manage** to change its displayed name or move it to **Trash**. In **Experiments → Trash**, open the entry and choose **Restore experiment** to bring it back. Trash keeps the recording and results. Use **Remove Pi copy** on Publish to reclaim Pi space after archive verification. Manage uses the M1 connection to check for an archived copy.

For a quick check, open **50 guided moves** and select **Guided move findings**. To replay a subset, choose **Reanalyze**, enter moves 14–16 and leave **Per frame** alignment and **Whole square** scoring selected. Move 15 crosses a board rebuild and is excluded from the aggregate. Each ordinary comparison uses the preceding position and squares empty in both recorded positions.

| Recording | Available tools |
|---|---|
| Workspace captures and timed still, lighting or hand tests | Motion, square changes, edge activity and the experimental readability check |
| Guided moves and the e2–e4 pair | Square changes before and after each move |
| Stationary 38 mm setup clips | Square changes against the recorded clear reference, without timing estimates |
| Empty board and tape pairs | Marker visibility and displacement |
| Wall drift recordings | Image feature tracking with translation, rotation and scale |

The app labels incomplete captures and collections without a compatible tool. Their available reports remain readable. No raw frames are offered for browsing after removal.

## Step 5.13 tests

Run three independent takes of each guided test, for 21 clips. Keep the lighting consistent unless testing a shadow. Use the same position, orientation and move for comparable repetitions. Write changes in **Notes**. For the move tests enter both squares, for example `e2 e4` if that move is possible. Exclude both from the empty controls. The app validates coordinates but does not judge legality.

| Test | What to do during the 30 seconds | What to inspect |
| --- | --- | --- |
| Baseline | Leave the board untouched. | Spurious changes and blocked readable frames. |
| Piece move | Stay clear for 5 s. Move between 5 and 10 s. Withdraw and leave the new position alone. | Whether both endpoints are flagged and a genuine move fails the fixed-position check. |
| Stationary hand | Enter at 5 s. Hold over pieces from 10 to 20 s. Leave by 25 s. | Whether motion fades while squares stay hidden, and when the checks recover. |
| Pause mid-move | Pick up the piece from 5 to 10 s. Pause above the board until 20 s. Finish by 25 s. | A false clear during the pause versus the final readable position. |
| Object beside board | Place an object beside the grid from 5 to 10 s. Leave it until 20 s. Remove by 25 s. | A rim warning when the playing area remains visible. Record any accidental shadow. |
| Shadow | Cast a shadow from 5 to 10 s. Hold it until 20 s and withdraw by 25 s. Keep pieces visible. | Changes due to local lighting and the lighting fit. |
| Object overlap | Cover part of the grid from 5 to 10 s. Hold until 20 s. Remove by 25 s without moving pieces. | Flagged squares, false clears and recovery after the view clears. |

**Custom capture** accepts 5–120 whole seconds. Keep the first three seconds clear. Describe the action and timing in **Notes**. The on-screen prompts are instructions. Always label what the recording actually shows.

## Reading the interface

### Live inspection

- **Camera** shows the full view. **Aligned board** straightens the grid using the markers. Expand the image for a closer look. The resolution shown here is the preview resolution. Capture saves the camera's full 2304 × 1296 BGR frames as lossless PNGs.
- **Markers** counts the corner markers. **Alignment** is their fit error in straightened pixels. Setup requires all four markers and at most 5 pixels of error. If the board shifts, check placement and set a fresh reference.
- **Guide → Latest camera measurements → Reset camera** lets exposure, focus and white balance settle again. Use it after changing the room lighting if the view is too dark or washed out. It clears the live reference while keeping recordings and reviews intact.
- **Motion** compares consecutive views. Stillness means little movement. A hand can sit still over a piece.
- **Set reference** is optional for recording. It takes a new clear live image for continuous comparisons with the supplied empty controls. Each recording establishes its own reference from the first saved frame. Restarting the camera discards the live reference.
- **Lighting** checks whether one colour correction explains your empty squares. **Edge activity** measures a narrow band outside the grid. **Changed squares** lists candidates and the aligned view outlines them in orange. A candidate could be a piece, a shadow or an obstruction.

### Review

Use the slider, **Previous frame** and **Next frame**. **Aligned board** during replay uses the board lock saved at capture time. If the board moved, judge visibility in **Camera**. Mark the first frame with **Set start**, then the last with **Set end**. The endpoints are inclusive. Labels cannot overlap, even at a shared endpoint.

Select the visibility you can establish from those images. **Pick on board** uses the saved frame. Type or tap only squares you can identify. Click **Add interval** for each window, then **Save review**. Click an interval to jump to it. Remove and add again to change it.

| Label | Meaning |
| --- | --- |
| Readable · unchanged | Clear original position. Any flagged square counts toward false candidates. |
| Readable · move complete | The final position is visible. Blank squares use the planned endpoints. For an unexpected move enter all actual changed squares. |
| Readable · shadow | The pieces are still readable. Mark affected squares when identifiable. |
| Obstructed | A hand or object hides part of the board. Mark squares you can verify were hidden. |
| Uncertain | You cannot judge visibility reliably. These frames and unlabeled gaps are excluded from visibility error counts. |

Review before looking at scores. The planned timings, detector output and experimental labels are independent. A single recorded frame can be labeled by setting both endpoints to the same time.

### Analysis

The Pi replays the original images with their actual timestamps. Multiple runs can share the same recording. Select the run in **Frame results** to compare versions. A changed review requires another analysis before publication if earlier analysis results exist.

| Tool | What the project runs | How to read it |
| --- | --- | --- |
| Motion & stillness | `StillnessDetector.update` | Compares consecutive aligned images. A missing frame comparison or time gap over 0.5 s resets the replay timer. |
| Square changes | `fit_lighting`, `correct_lighting`, `change_scores`, `changed_squares` and `lighting_ok` | Measures each square against a chosen clear frame. The threshold comes from the empty controls. Unreliable lighting fits are excluded from candidate coverage. |
| Edge activity | `EdgeBand.update` | Compares a narrow rim with the reference. Select motion too to measure the stillness-plus-edge decision. The rim is never automatically relearned from these frames. |
| Readability pilot | `Agreement.score` and fixed-lock stillness | Measures the largest square difference on a 256 × 256 grayscale view. The experimental cutoff of 5.20 comes from [earlier footage](../results/step-5-change-detection/readability.md). A correct move can exceed it. |

In **Analysis settings**, start with **Update from all four markers** and **Whole square**. Updated alignment skips frames without usable markers. On a stationary board, run again with **Fixed at capture lock** for a matched comparison of the edge check and the fixed-position pilot, including frames with hidden markers. A shifted board invalidates this assumption. **Centre** and **Piece base** restrict the scoring area. **Use current frame** chooses a clear reference before the action.

For every reviewed window, coverage counts the expected squares flagged across usable frames. **All affected squares flagged** counts frames where the full expected set was found. A **false clear** passes an obstructed frame. A **missed readable frame** blocks a readable one. Recovery starts at the first reviewed readable frame after an obstruction. Missing measurements have no vote. Correlated frames from one clip do not establish accuracy on new games.

## Publish and manage storage

Publication is private to the M1. The publisher uses its existing SSH access to the Pi, verifies the raw files, pushes to the M1 DVC store, restores to a fresh cache and compares the SHA-256 inventory. It separately checks the reports. It stages the DVC pointer, catalog and applicable ignore rule on the M1 for Git review. It never commits or pushes to GitHub.

- Original recordings live under `data/experiments/<id>/` until you remove the verified Pi copy. They include PNGs, timestamps, camera and geometry metadata and the capture plan.
- Local analysis reports are published to `results/step-5-change-detection/experiments/<id>/` on M1. Archive reanalysis saves a new version on M1 in the corresponding step folder. Marker and camera drift studies use Step 4. Each `analysis-*/` contains the frozen review, `analysis.json`, `scores.csv`, `plot.svg` and `report.md`. UI frame numbers start at 1. CSV and JSON frame indices start at 0. Guided move numbers start at 1 in both.
- The Pi keeps verification receipts under `.storage/experiments/`. A failed transfer leaves the original intact. Reconnect and retry. Keep both copies if a conflict is reported. See the [storage guide](../storage/README.md) for the archive setup.
- M1 reads `storage/catalog/` inventories and DVC pointers. Historical report associations and supported capture formats live in `tools/lab/catalog.py` and `tools/lab/recordings.py`. The Pi keeps a summary index in `.storage/experiments/catalog-index.json`. It checks for updates when opening the library after 15 seconds or on **Refresh**. If M1 sleeps, the saved list remains searchable. Reports require M1.
- After **Remove Pi copy**, the Pi keeps the small capture setup and verification receipt. It removes the verified recording, local review and analysis files. An archive replay reads only the reference and selected frames into memory, checks their integrity and sends the new reports to M1. If the M1 working copy is absent, M1 temporarily restores the DVC collection in an isolated directory and cleans it up. The Pi never creates an archive checkout or DVC cache.
- Catalog, report and frame traffic share the publisher’s outbound SSH connection over owner-only Unix sockets. The user-facing HTTP server remains on Pi loopback. No SSH credentials are copied to the Pi.

## Start or stop the services separately

The launcher assumes `~/ChessVision` on both hosts, the configured SSH aliases, a Pi camera environment in `.venv`, the Pi calibration in `data/camera/intrinsics.json`, and an M1 with DVC, rsync and a configured local `m1` remote. The Pi service listens only on loopback. There is no separate sign-in. Keep the port private and access it through SSH.

```sh
ssh cv-pi 'cd ~/ChessVision && sh preview/live.sh'
ssh cv-m1 'cd ~/ChessVision && sh preview/publisher.sh'
ssh -N -L localhost:8096:127.0.0.1:8096 cv-pi
```

Closing the SSH tunnel leaves the user services running until stopped or rebooted. Rerun the launcher to reconnect. If the M1 was asleep, wake it and run the launcher again. For service logs use `journalctl --user -u chessvision-live -n 60` on the Pi or `journalctl --user -u chessvision-publisher -n 60` on the M1.

Finish any active job before stopping the services. Replace `stop` with `restart` after updating the code.

```sh
ssh cv-pi 'cd ~/ChessVision && sh preview/live.sh stop'
ssh cv-m1 'cd ~/ChessVision && sh preview/publisher.sh stop'
```

Only one app can own the camera. The older Step 5.9 command `tools.guided_moves` still runs separately. Finish that command before starting the workspace. Step 6 **Collect** shares the workspace feed. The workspace launcher stops the ordinary preview camera process. To switch back to the ordinary Docker preview, stop the workspace on the Pi, stop any existing ordinary preview with `sh preview/run.sh stop`, then run `sh preview/run.sh`. That launcher starts `tools.preview_camera` itself. The web workspace uses `tools.live_preview`.

## Import a dataset source on M1

Open **Datasets → Sources**. Choose **From guided recordings** to index a finished M1 session. The source records the original session pointer and frame IDs, including geometry after a relock. **Import synthetic** lists packages in `.storage/dataset-inbox/<source-id>/` on M1. Use lowercase letters, numbers, underscores and hyphens in the source ID. Review the dataset terms before staging a third-party collection. Keep original splits.

Each package contains images and a UTF-8 `source.json`. Supply `name`, `version`, `origin`, `license` and a `samples` list. For project renders also supply a `generator` object with revision, seed and scene settings. Each sample needs a unique `id`, relative image `file`, its `sha256`, original `split`, and either `fen` or `pieces` (a map such as e1 to K using FEN piece symbols). Optional `corners` are the outer playing-grid corners keyed by a8, h8, h1 and a1, with image coordinates [x,y]. Keep corner labels attached to their physical squares when rotating a board. Missing corners allow image and label inspection only. The synthetic adapter preserves optional camera metadata and currently supports flat crops only. Use `uncertain: true` to exclude a sample explicitly.

Select **Inspect source**, check the labelled preview and sample selector, then expand **Class counts and rejected samples**. Uppercase pieces are white, lowercase are black, and a dash denotes empty. **Register and verify on M1** stores accepted images and original annotations for synthetic sources, or a reference index for guided recordings. It pushes to M1 DVC and verifies an independent restore. Repeating the same import returns the same ID. Registered sources can be previewed below the selector. Dataset release and training are separate operations.

The two-position, project-generated orientation and capture example is an import fixture. Its split is `fixture`. To reproduce the staging package on M1, run `python -m tools.synthetic_import_example` once in the vision environment. The M1 publisher selects the worker interpreter via `CHESSVISION_DATASET_PYTHON` when configured.
