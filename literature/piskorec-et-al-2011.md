# Piškorec et al., 2011 · Computer vision system for the chess game reconstruction

Matija Piškorec, Nino Antulov-Fantulin, Jura Ćurić, Ognjen Dragoljević, Vedran Ivanac and Luka Karlović. MIPRO 2011, pp. 870–876. [Author's PDF](https://matijapiskorec.github.io/static/pdf/Computer%20vision%20system%20for%20the%20chess%20game%20reconstruction.pdf)

**Setup and method (§II).** Two synchronized cameras observe a custom red-and-green board. The top view supplies square occupancy. The side view supplies segmented piece images for an SVM. Previously recognized pieces can persist in memory when a newly placed piece hides them. The method makes no use of chess move legality.

**Static images (§II.A).** Once motion subsides, keep an anchor frame and compare subsequent frames against it. After enough quiet frames, emit a frame from the middle of the interval. Anchoring can expose slow cumulative movement that consecutive-frame differences would miss. The authors explicitly identify a stationary hand as a false-static case. Hand-colour segmentation and board-feature visibility are suggested extensions.

**Evidence (§III).** In a sequence of 63 events, most of which were not legal chess moves, the authors report 63/63 for square occupancy, 57/63 for piece classification, and 53/63 for overall reconstruction. Reconstruction was 42/44 in the subset without piece overlap. These are event counts from a limited sequence. The paper supplies no hand-specific error rate or Pi timing.

**For ChessVision.** Compare anchored and consecutive-frame stillness on the same clips, with duration measured in seconds. Keep the last accepted position while the view is uncertain. Our 5.10 stationary-hand failure matches their warning. An anchor can improve motion detection while a separate readability check is still needed before committing a move.
