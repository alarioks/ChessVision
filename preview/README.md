# Run a ChessVision experiment

**Try one baseline first.** From the project root on your Mac, run

```sh
sh preview/workspace.sh
```

Open [ChessVision](http://localhost:8096). Leave the tunnel terminal open. If an existing tunnel is already working, the command reuses it. **Guide** in the top right explains each stage. The Pi can capture and analyze local recordings with M1 offline. Connect M1 for historical results, reanalysis and publication.

## First run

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

Only one app can own the camera. Finish the separate guided-move capture before starting this workspace. The workspace launcher stops the ordinary preview camera process. To switch back to the ordinary Docker preview, stop the workspace on the Pi, stop any existing ordinary preview with `sh preview/run.sh stop`, then run `sh preview/run.sh`. That launcher starts `tools.preview_camera` itself. The web workspace uses `tools.live_preview` instead.
