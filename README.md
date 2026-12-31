# ChessVision

ChessVision is a research-driven system for recording physical chess games as PGN. A web app on a Raspberry Pi 5 lets a player configure the board, watch the camera and recorded position, resolve uncertain observations, and download the game. Camera capture, model inference, move tracking and export run on the Pi itself.

## Architecture

```mermaid
flowchart TD
  Camera[Pi camera: locked exposure, white balance and focus] --> Geometry[Marker alignment and geometry health]
  Geometry --> Motion[Consecutive-frame motion and stillness]
  Geometry --> Crops[64 board squares and projected piece crops]
  State[Last accepted game position] --> Empty[Known empty lighting controls]
  Reference[Last accepted clear square images] --> Changes
  Empty --> Lighting[Lighting fit, correction and health]
  Crops --> Lighting
  Lighting --> Changes[Whole-square change scores and candidate squares]
  Motion --> Schedule[Schedule inspection after settling]
  Changes --> Schedule
  Edge[Edge-band evidence: advisory] --> Schedule
  Geometry --> Edge
  Schedule --> Recognition[Visibility, occupancy and piece models on candidates]
  Periodic[Periodic full-board consistency check] --> Recognition
  Recognition --> Decision[Legal proposals, uncertainty and fresh-frame confirmation]
  State --> Decision
  Decision -->|Confirmed move or verified unchanged position| Reference
  Decision -->|Confirmed move| State
  Decision -->|Uncertain or obstructed| Wait[Preserve accepted state and retry]
  Wait --> Schedule
  State --> PGN[Move history and PGN export]
  UI[Pi web app: setup, live view and manual recovery] --- State
  UI --- Geometry
  UI --- PGN
```

Two comparisons serve different purposes: consecutive frames measure motion; the current squares versus the last accepted clear images locate possible position changes. Stillness schedules inspection but cannot establish that a hand has left the board. Edge-band changes provide supporting evidence.

Lighting correction uses squares known to be empty. When a current position is verified, controls can be restricted to squares empty in both positions. Before verification, prior empty squares are provisional controls and their fit must be checked. Whole-square differences select crops for recognition. A model evaluates visibility as well as occupancy and piece identity; legal moves help score proposals. Uncertain observations preserve the accepted position and reference images. Acceptance requires fresh temporal evidence. Periodic whole-board checks address changes missed by candidate selection.

These are design hypotheses to evaluate on held-out games and obstructions. A photograph alone cannot establish turn, castling rights or en-passant rights; setup and move history supply that information.

## Experiment workspace

Inspect the physical board, record a named test, review individual frames and run selected vision tools in one browser tab. The Pi owns the camera and can capture, review and analyze local recordings offline. The M1 hosts the central experiment catalog, DVC recordings and versioned study results.

From the project root on the computer with the browser, run

```sh
sh preview/workspace.sh
```

Open [ChessVision](http://localhost:8096) and choose **Guide**. [Collect](http://localhost:8096/#collect) pairs a physical replay with a PGN. The operator checks the captured photo against the intended board before accepting it. [Experiments](http://localhost:8096/#experiments) holds timed recordings, review and reanalysis. [Reports](http://localhost:8096/#reports) opens study results on demand. The [workspace guide](preview/README.md) covers recording, publication, service setup and the research workflow.

```mermaid
flowchart LR
  UI[Browser via SSH] --> Pi[Pi camera and experiment service]
  Pi --> Live[Live inspection in memory]
  Pi -->|Start capture| Raw[PNG frames, timestamps and board lock]
  Raw --> Review[Manual visibility labels]
  Raw --> Replay[Selected analysis tools on Pi]
  Review --> Replay
  Replay --> Reports[Versioned scores, plots and reports]
  Raw -->|Publish| Store[M1 DVC store]
  Reports -->|Publish| Results[M1 step results]
  Store --> Verify[Independent restore and SHA-256 check]
  Results --> Verify
  Verify -->|User confirms| Cleanup[Remove verified Pi copy]
  Store --> Catalog[M1 catalog and SHA-256 inventories]
  Results --> Catalog
  Catalog -->|Small searchable index| Pi
  Results -->|Selected report only| Pi
  Store -->|Reanalyze selected frames| Memory[Pi memory]
  Memory --> Replay
  Replay -->|Save new archive version| Results
```

Open [Experiments](http://localhost:8096/#experiments) to search historical captures, supporting collections and study reports. Select a file to read it. **Reanalyze** streams the chosen frames and reference through Pi memory and saves a new version on M1. The Pi keeps a small searchable index when M1 is offline. Visibility labels stay independent of detector outputs and the game tracker controls move acceptance.

## Hardware and storage

- Raspberry Pi 5 (8 GB) with Camera Module 3 runs the complete application. Markers establish the playing grid; board dimensions and piece height define geometry.
- The M1 Asahi Linux environment holds datasets, training runs and the DVC object store. Training happens there; deployment ships a verified inference bundle to the Pi.
- The M4 is for editing and small lessons. Raw experiments and model weights stay out of Git. Completed captures are transferred to M1, versioned with DVC, verified and then removed from capture/editing machines.
- Git holds code, documentation, small reports, score tables and DVC pointers. Reports live under `results/step-<number>-<topic>/`. See the [storage guide](storage/README.md).

## Research practice

Study and compare published methods, then test each design decision against recorded evidence. See the [literature comparison](literature/matrix.md). Split by recording session or game before cropping or augmentation. Use validation for choices and reserve a final held-out test set. Distinguish reference models from the Pi deployment model, and measure inference latency and memory on the Pi. Record data identity, code revision, configuration, environment and evaluation results for each experiment.

OpenCV handles image geometry and pixel comparisons; python-chess supplies chess rules and PGN; TensorFlow supports the notebook training workflow. Models must be evaluated for the board, pieces and lighting conditions covered by the data.

Model research code and notebooks live in [models](models/README.md). Training
and dataset storage run on M1, and model deployment targets the Pi.
