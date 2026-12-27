# Koray & Sümer, 2016 · A Computer Vision System for Chess Game Tracking

Can Koray and Emre Sümer. 21st Computer Vision Winter Workshop, 2016. [Proceedings paper](https://vision.fe.uni-lj.si/cvww2016/proceedings/papers/21.pdf)

**Setup and method (§3).** An overhead RGB webcam feeds a MATLAB pipeline. It locates and rectifies the board, chooses exposure to improve colour separation, median-filters the image and increases saturation. It compares the mean Lab colour of each square's central 25 × 25 pixel crop against four reference colours learned at setup. These represent light and dark pieces and light and dark squares. The last accepted board supplies the reference for detecting a new event. The paper describes interpreting a snapshot once its global colour-change measure falls back below a threshold. Changes in occupancy and piece colour drive move-pattern rules for ordinary moves, captures, castling and en passant.

**Evidence (§4).** The authors detected 162 of 164 moves across three games under different lighting conditions. Both misses occurred when shadows made light pieces difficult to distinguish from light squares. They identify directional shadows, glare and substantial mid-game lighting changes as limitations. The paper gives no stationary-hand benchmark, latency distribution or held-out board split. Full piece-specific move validation was future work.

**For ChessVision.** Keep exposure stable during a reach and compare against the last trusted position. Our Step 5.8 side lamp and curtain results make local illumination a separate test condition. Treat the paper's threshold crossing as an event cue. The result does not establish that the resulting image is readable.
