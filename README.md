# ChessVision

A staged implementation of Calum Wallbridge's 2022 report, *Chessboard State Prediction with Multitask Learning*. The purpose is to understand each component, reproduce the approach, and then test improvements.

Current stage: board segmentation fundamentals. Square-boundary calculation and cropping are implemented for synthetic images represented as Python lists. Real-image loading and perspective correction are next. No vision model has been implemented or trained yet.

## Hardware and storage decisions

- Main environment and dataset location: the M1 running Fedora Asahi Remix 44, with approximately 73 GB free, 7.3 GiB total RAM, and Python 3.14.8 reported by the owner. Dependency installation and training speed remain to be verified.
- The current M4 Mac has 16 GB RAM but only about 14 GiB available. Use it for editing and tiny dependency-free lessons. Do not put ML environments, datasets, pretrained weights, or training caches here by default.
- Raspberry Pi 5, 8 GB: the final application MUST perform camera capture, model inference, move tracking and PGN export locally on the Pi. A Mac must not be required at runtime. Full-model latency is unknown until measured; any interim Mac inference is only a development step.
- Begin with CPU experiments on the M1. Do not assume PyTorch's macOS MPS acceleration works under Asahi Linux. Larger training is a later measured decision, not an excuse to fill the M4.
- Initial proposed data budget: 1 GB on the M1, with a separate measured budget for dependencies and checkpoints. Record snapshots rather than long videos. Store raw frames once and generate crops as needed.

No packages, datasets, or model weights are needed for the first lesson.

## Start here

From the project directory:

```sh
python3 lessons/01_evaluation.py
python3 lessons/01_square_bounds.py
python3 lessons/02_crop_pixels.py
```

The lesson uses deliberately constructed predictions, not a trained model. It demonstrates why square accuracy, balanced accuracy, and exact-board accuracy answer different questions.

The pipeline we will build:

```text
RGB frame -> board corners -> perspective correction -> 64 square crops
          -> occupancy / piece predictions -> piece placement
          -> stable observations + legal moves -> PGN game
```

A photograph gives piece placement. Full FEN also requires information such as whose turn it is and castling rights, which a single photograph cannot generally establish. PGN records a sequence of moves.

## Implementation and learning sequence

| Stage | Working result | Concepts and tools | Completion check |
| --- | --- | --- | --- |
| 1 | Evaluate known and deliberately wrong boards | Class imbalance, recall, square vs board accuracy | Explain why a high square score can still fail |
| 2 | One photo becomes 64 correctly named crops | OpenCV, coordinates, homography, ArUco markers | Visually verify orientation and square boundaries |
| 3 | A short recorded game becomes labelled examples | python-chess, PGN, manifests, generators | Manually audit frames and labels, including captures |
| 4 | Simple baseline and small MLP | Tensors, logits, cross-entropy, gradients, optimization | Overfit a tiny training subset; evaluate held-out sessions |
| 5 | CNN and pretrained model comparison | Convolutions, transfer learning, freezing, regularization | Compare on the same fixed validation split |
| 6 | Report-style ConvNeXt system | Occupancy model, shared type/colour features, multitask losses | Verify head shapes and loss against upstream code; run ablations |
| 7 | Live game produces PGN | Motion gating, temporal memory, legal transitions | Correctly record ordinary moves, captures, castling and promotion |
| 8 | Pi deployment and improvements | Profiling, model size, latency, domain shift | Measure accuracy and latency on the actual camera and Pi |

At each stage: explain the idea, implement a small piece, inspect its behavior, then change one thing and compare. Questions and tool tangents are welcome; end each tangent by connecting it to the current stage. Python and basic ML knowledge are assumed.

## Reading the report critically

The source report is *Chessboard State Prediction with Multitask Learning*, especially sections 2.1, 2.2 and 2.3. The PDF is not distributed in this repository. The original repository is https://github.com/Mulac/chess-vision . It is a reference implementation; we have not audited its source or reproduced its results yet.

The report uses ArUco markers for board localization and RGB images for recognition, despite using a RealSense RGB-D camera. Depth is not a requirement for the initial reproduction. Its final system has two ConvNeXt bases: an occupancy model and a type/colour model with two heads. Exact head combination and loss wiring need source inspection: concatenating six type logits and two colour logits alone does not produce twelve piece-class logits.

Reproduction details to resolve before training: upstream revision, model variant, input dimensions, crop margins, normalization, pretrained weights, head wiring, optimizer/scheduler settings, data splits, and checkpoint availability. Record deviations explicitly. A smaller learning baseline is not a reproduction of the final model.

Section 3.1 describes balanced accuracy as average per-class recall, but its printed equation 3.2 differs from that definition. Our lesson uses average per-class recall.

## Experiments and tools

Introduce each tool when it solves a problem we can see:

- OpenCV: read images, detect markers, warp the board, inspect crops and motion.
- PyTorch: build models, calculate gradients, train and run inference.
- TensorBoard: inspect loss curves, accuracy and model errors. Start with local logs. See https://www.tensorflow.org/tensorboard/get_started .
- Guild AI: record experiment settings and compare runs after the training script works. Use the original project at https://github.com/guildai/guildai and its linked documentation; do not assume the old guild.ai domain still describes this tool. Compatibility must be checked before installation.
- Neptune: study its experiment-tracking role, but do not integrate its hosted service. It shut down in March 2026: https://support.neptune.ai/en/articles/13925165-service-shutdown-overview .
- MATLAB: optional comparison for calibration/image processing. It appears in the report's literature review and is not required by this implementation.
- Git and dataset manifests: version code, configurations and data identities. Keep image files and weights outside Git. Add object storage only when the project actually needs it.

Each real run should record a hypothesis, code revision, data manifest and split, seed, configuration, environment, metrics, checkpoint location and conclusion. Checkpoint retention must be explicit; do not automatically delete previous experiments.

Split by recording session/game before creating crops or augmentations; nearby video frames are too similar to scatter across training and test sets. Fit any learned preprocessing on training data only and reuse it unchanged on validation/test data. Use validation for choices and keep a final test set untouched. With one chess set, claims concern that set; a different board/piece set is needed to evaluate broader generalization.

Measure per-class recall, square accuracy, exact-board accuracy, game-recording correctness, latency and model size. Report unsupported classes when a split lacks examples. Improvements should change one factor at a time, for example crop margin, lighting augmentation, shared heads or model size.

## Next checkpoint

Pi deployment is a design constraint from the first trained model. Use Picamera2 for the camera module and pass RGB frames to the vision pipeline. Benchmark complete 64-square inference, preprocessing, peak memory and sustained latency on the Pi early. A provisional target is a recognized stable position within two seconds after motion stops; this is a target to validate, not a performance claim or a requirement for fast blitz play. If the full reproduction misses it, compare a smaller backbone and quantization against the same validation data while preserving the reproduction as a reference. Training happens separately; the Pi needs the trained weights and runtime, not the training dataset.

References: [official Pi camera software documentation](https://www.raspberrypi.com/documentation/accessories/camera-software.html) and [PyTorch CPU inference on Raspberry Pi](https://docs.pytorch.org/tutorials/intermediate/realtime_rpi.html). MobileNet throughput in that tutorial is not a benchmark for our two-model, 64-square workload.

Set up an isolated NumPy/OpenCV environment on Asahi and load a real board photograph. The next visual milestone is that photograph transformed into 64 verified crops, using manual corners initially if the marker setup is not ready; this is an explicit stepping stone toward the report's ArUco approach.
