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

## Live inspection without models

Use the diagnostic web app to inspect alignment, motion, lighting correction, edge evidence and highlighted square changes. Confirm a clear reference manually and enter verified empty control squares. Keep those controls empty during a comparison. It does not infer pieces or record moves.

On the Pi, from the repository root:

```sh
ssh cv-pi
cd ~/ChessVision
sh preview/live.sh
```

From another terminal on your computer:

```sh
ssh -N -L 8096:127.0.0.1:8096 cv-pi
```

Open <http://localhost:8096>. Stop with `sh preview/live.sh stop` on the Pi. Only one camera application can run at a time; finish guided capture before starting this app. The launcher stops the normal preview camera. To return to normal preview, stop the live app, then run `sh preview/run.sh stop` and `sh preview/run.sh`. Live frames and references stay in RAM and are discarded when the app stops.

## Hardware and storage

- Raspberry Pi 5 (8 GB) with Camera Module 3 runs the complete application. Markers establish the playing grid; board dimensions and piece height define geometry.
- The M1 Asahi Linux environment holds datasets, training runs and the DVC object store. Training happens there; deployment ships a verified inference bundle to the Pi.
- The M4 is for editing and small lessons. Raw experiments and model weights stay out of Git. Completed captures are transferred to M1, versioned with DVC, verified and then removed from capture/editing machines.
- Git holds code, documentation, small reports, score tables and DVC pointers. Reports live under `results/step-<number>-<topic>/`. See the [storage guide](storage/README.md).

## Research practice

Study and compare published methods, then test each design decision against recorded evidence. See the [literature comparison](literature/matrix.md). Split by recording session or game before cropping or augmentation. Use validation for choices and reserve a final held-out test set. Distinguish reference models from the Pi deployment model, and measure inference latency and memory on the Pi. Record data identity, code revision, configuration, environment and evaluation results for each experiment.

OpenCV handles image geometry and pixel comparisons; python-chess supplies chess rules and PGN; PyTorch supports model training. Models must be evaluated for the board, pieces and lighting conditions covered by the data.
