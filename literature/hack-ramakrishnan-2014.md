# Hack & Ramakrishnan, 2014 · CVChess

Jay Hack and Prithvi Ramakrishnan. *CVChess: Computer Vision Chess Analytics*. Stanford CS231A project report, listed as 2014 in the project plan. [Archived report](https://web.stanford.edu/class/archive/cs/cs231a/cs231a.1246/prev_projects_2015/chess.pdf)

**Setup and method (§4).** A laptop webcam views the board obliquely. The authors use Hough-based board localization and a homography, then learn four board and piece colours by k-means at setup. Before-and-after images produce two 64-square heatmaps for increases and decreases in the moving side's colour. Expected maps for candidate moves allow evidence to spill onto squares behind the source and destination. The report describes cosine-based comparison but leaves the selection convention ambiguous by saying to minimize cosine similarity.

**Evidence (§5).** Homography estimation succeeded on 21/25 favourable images and 7/15 difficult images. Two of five games had no reported incorrect move. The first incorrect move in the other games was at half-move 18, 59 or 40. Neither the timing of post-move image selection nor performance on stationary hands is established in the report. The occlusion model addresses pieces projecting into neighbouring squares.

**For ChessVision.** In the saved e2–e4 replay, the pawn's top appeared in e5. Compare a source/destination-only score against one that also accounts for expected spillover using our camera geometry. Measure unintended PGN commits and time to the first wrong move. Require adequate visual evidence before committing even when one legal candidate ranks above the others.
