# Wölflein & Arandjelović (2021) · Recognizing a chess position

Georg Wölflein and Ognjen Arandjelović, [Determining Chess Game State From an Image](https://doi.org/10.3390/jimaging7060094), *Journal of Imaging* 7(6), 94. References below follow the [local paper](../papers/stage-2-main/Wolflein-Arandjelovic-2021-Determining-Chess-Game-State-from-an-Image.pdf).

**Decision for ChessVision.** Save original frames with the position, orientation and calibration. They let us try different ways of cropping a piece without replaying the game. The strongest lesson for our recorder is to separate where a piece stands, what it is and whether the camera can see it.

## What one image can tell us

The paper reconstructs piece placement from a single photograph. It does not track a game. Even a perfect picture cannot tell whether a king has previously moved and lost castling rights. We can preserve the full game state by starting from a known position and applying confirmed legal moves. PGN provides the moves. FEN records the state after each half-move, called a ply.

## Where the examples came from (§3)

The authors sampled 2% of positions from 2,851 games played by Magnus Carlsen. Deduplication left 4,888 positions. They rendered one view per position using a 3D chess set on a wooden table. They randomized rotations about each piece's vertical axis and added normally distributed shifts away from square centers. Cameras were 45–60° to the board plane. Lighting alternated between randomly oriented spotlights and simulated flash. Labels included FEN, four board corner coordinates and additional piece boxes.

| Unit | Count | Meaning |
|---|---:|---|
| Rendered boards | 4,888 | 4,400 training, 146 validation, 342 test, about 90/3/7% |
| All square crops | 312,832 | 64 per board, derived from the board count |
| Empty | 207,939 | About two thirds of the squares |
| Occupied | 104,893 | Includes 27,076 black pawns and 3,133 black queens |

The paper describes splitting distinct positions. It does not establish that games were disjoint. Nearby positions can differ on just two squares. A random split of their crops would give the model almost identical views in training and testing. Repeated starting positions and shared openings also deserve separate reporting.

## How the image becomes labels (§4.1–4.3, Figures 2–8)

1. **Find the playing grid.** Detect edges on grayscale images with Canny and lines with Hough. Group similar lines, intersect the two directions and sample four crossings to propose a perspective transformation. RANSAC favors transformations that align many crossings to a regular lattice despite missing or spurious lines. Refine the boundaries to eight squares per direction. Each estimated corner had to be within 1% of image width of the labelled corner. We already have marker-based geometry. Keep a separate orientation check because a regular grid alone cannot name a1.
2. **Find the occupied bases.** A tall box above an empty square may contain the rook behind it. An occupancy CNN first examines the warped square with nearby context. Figure 6 increases both dimensions by 50%. For a 100-pixel square, that means 150 pixels across, adding 25 on either side if centered. Resizing for the network happens afterwards. Every evaluated occupancy architecture did better with context. ResNet reached 99.96% validation accuracy with context versus 99.90% tightly cropped. The best custom CNN reached 99.71% with context.
3. **Identify the occupant.** A flat crop can omit the top of a king or queen. Use taller crops for distant pieces and vary width with horizontal position. Mirror crops from the left half so the target base consistently appears at lower left. That location cue tells the model which of several visible pieces to name. The classifier predicts one of 12 combinations of color and type. InceptionV3 led on rendered validation at 100%, compared with 99.91% for ResNet and 96.94% for the better custom CNN. These are component results. An occupied square missed upstream never reaches this classifier.

### The training recipe

The six custom occupancy networks used RGB crops of 50 or 100 pixels per side. The best custom configuration used 100 pixels, three convolutions, three pooling operations and three fully connected layers. The paper used Adam, cross-entropy, batch size 128, learning rate 0.001 and three epochs for custom occupancy models. It also evaluated ImageNet-pretrained AlexNet, VGG and ResNet, adding InceptionV3 for identity.

| Pretrained network | Train the new output layer with earlier layers frozen at 0.001 | Train all layers at 0.0001 |
|---|---:|---:|
| Occupancy on renders | 1 epoch | 2 epochs |
| Identity on renders | 2 epochs | 4 epochs |
| Adapt occupancy to the physical set | 100 passes | 100 passes |
| Adapt identity to the physical set | 100 passes | 150 passes |

The adaptation schedule repeatedly sees very few examples. Treat it as a reference for comparison. Select our training duration on validation sessions and measure latency on the Pi.

## How two photos helped (§4.4 and §5.4)

They started with networks trained on thousands of rendered boards. For a new physical set, they photographed the standard starting position from each player's side. Knowing the arrangement and orientation supplies 128 occupancy labels and 64 identity labels automatically. Those 64 include 16 black pawns but only two black kings. A knight also looks different when turned around. Two images give limited diversity.

For identity training they varied brightness, contrast, hue, saturation, size and translation. They identified shear as the most helpful transformation. It slants the upper piece while preserving the target base near the lower left, approximating viewpoint changes. Arbitrary shifts or flips can put a neighbor at the target location. Inspect transformed samples visually. Keep validation and test crops unchanged.

The physical test used 27 manually labelled photos after moves from one game on that same set, photographed from the current player's side. These are correlated views. The experiment also changed both the render domain and the set, so it cannot isolate the cost of either change.

| Physical experiment | Mean incorrect squares per board | Completely correct boards |
|---|---:|---:|
| Render-trained model before adaptation | 9.33 | 0% |
| Adapted without augmentation | 2.30 | About 44% |
| Adapted with augmentation | 0.11 | 24/27 (88.89%) |

Each remaining error affected one square. The paper reports a 0.17% square error rate after adaptation. Two starting photos were used for adaptation of an existing model. They give no estimate of how much data we need to train from scratch.

## How to interpret the headline results (§5, Tables 1–3 and Figures 11–12)

On 342 held-out renders, the paper reports 99.71% corner detection, 99.92% occupancy accuracy and 99.99% piece classification accuracy. The complete system had 0.23% square error and averaged 0.15 wrong squares per board. It got **321/342 boards exactly right** (93.86%) and 99.71% within one square. The largest confusion involved empty squares. Of three reported piece identity errors, two confused knights and bishops and one confused a pawn and rook.

An invalid-position warning caught all three wrong physical predictions, but only one of 21 wrong rendered boards. A plausible board may still be wrong. Compare against legal successors of the last trusted state, include the unchanged position and wait if evidence is ambiguous.

Mean processing times were 2.11 ± 0.64 seconds on an Intel i5-6500 CPU and 0.35 ± 0.06 seconds with a GTX 1060. Localization ran on the CPU in both trials. These are desktop timings for one board. Measure Pi capture, geometry, crop extraction, batch inference and confirmation delay separately.

## What changes for our next steps

| Step | Action | Failure this addresses |
|---|---|---|
| 6.2 | Use python-chess to derive 64 labels in a1–h8 index order. Save all FEN fields. Test castling, en passant, captures and promotions. | A photograph cannot reconstruct history. A capture changes identity on a destination that stays occupied. |
| 6.3–6.5 | Replay known games. Confirm frame 0 and each intended move visually. Keep retakes linked to the same ply. Compare before/after identities on all 64 squares. Flag discrepancies for review. | A skipped move can corrupt all subsequent labels. A flag on an extra square may be a shadow. |
| 6.6–6.10 | Keep full-resolution originals, geometry, camera settings, set, lighting, game, session and timestamps. Group repeated games and sessions before cropping. Freeze our approximate 70/15/15 split. Reserve separate development and final continuous games and a new-set evaluation. | Leakage and loss of the evidence needed to recrop or diagnose mistakes. |
| 7 | Measure simple occupancy and color baselines by lighting, board region and class. Report empty false positives, missed occupants, per-class recall and exact boards. | Empty squares and pawns dominate counts. |
| 8 | Compare tight versus contextual occupancy and our projected 3D crops versus their anchor rule independently. Compare two stages with one 13-class model. Keep identical splits. | Missed occupancy prevents identity checks. Neighbors can dominate tall crops. |
| 8.7–8.10 | Annotate visibility separately. Test two starting photos against 4–10 varied calibration photos disjoint from test games. Measure before and after, including the original set. | Overfitting to the new set and losing accuracy on the old one. |
| 9 | Compare candidate recognition against full-board checks. Confirm a legal successor on fresh evidence. Track wrong commits, missed moves, recovery time and exact PGN. | A still obstruction can look like a stable change. |

**Concrete example.** After e2–e4, index 12 becomes empty and index 28 becomes a white pawn. If a hand covers e4, the recorded chess identity stays a white pawn once the move is confirmed. The image may be unsuitable for identity training. Keep a separate visibility label. If the piece is still being carried, defer the post-move label entirely.

Our [Step 5.13 measurements](../results/step-5-change-detection/fresh_readability.md) justify a guided pilot before mass recording. Both endpoints were flagged in 376 usable frames but only 12 had exactly those two flags. The fixed-position check rejected all 381 post-move frames. Use the detector to suggest when and where to inspect. Verify the physical move before accepting a label. The paper does not validate hand handling, live PGN tracking or our Pi deployment.
