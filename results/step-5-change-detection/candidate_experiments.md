# Candidate move ranking and recognition workload

## Legal ranking

For each recorded position, enumerate all legal moves from the supplied
previous FEN. Assign each move the sum of the whole-square change scores on
its expected changed squares divided by the square root of their count.
This ranks moves by cosine similarity to a binary expected-change map
(the omitted observation norm is common to every candidate). Use the known
recorded move only to score the ranking. No fitted parameters were selected.

The correct move ranked first on 49/49 uninterrupted comparisons with the
before-only lighting fit. The stable-empty fit also ranked all 49 first.
Move 15, which spans a rebuild, ranked correctly under both fits too, but
remains a separate confounded observation. This is teacher-forced evaluation
with the correct prior position at every step. It does not test accumulated
tracking errors, no-move rejection, promotion ambiguity or hidden hands.
Eight of the before-only ordinary comparisons were rejected by the lighting
gate even though ranking was correct. A winner among legal moves is not
sufficient evidence to commit a move.

## Disturbance size

Reused the existing adaptive flags and independent visibility-window labels.
Among 173 obstructed frames that passed stillness, only 31 had more than eight
flags. The same rule delayed 10/49 genuine move endpoints and 271/569 readable
still frames. At four flags, it delayed 91/173 obstructed frames but also
28/49 moves. No tested count cutoff isolated the obstruction cases.

This tests flag count only. Connected-area shape and per-square obstruction
coverage remain untested because the 5.10 score CSV stores flag counts,
without square indices. Adaptive thresholds can also conceal broad changes.
The move and obstruction recordings have different image resolutions.

## Workload

Without caching, one candidate batch per ordinary move endpoint would contain
346 crops over 49 endpoints, versus 3,136 full-board crops. That is 89.0%
fewer crops, with median five and maximum 32. Restricting to the 41 endpoints
accepted by the old lighting gate gives 207 versus 2,624 crops (92.1% fewer),
but discards eight real observations. On the sampled still obstruction frames,
there would still be 914 crop evaluations across 173 frames.

These are crop counts from stored observations. They do not measure model
runtime, batching, temporal retries, audits, identity-stage inference or
cache savings. The median count of five does not establish five calls per
move. A prospective scheduler and recognition model need end-to-end tests.

## Decision

Use legal ranking as a candidate proposal experiment. Keep a no-move and
uncertain outcome in the future tracker. Treat flag count as weak scheduling
evidence. Candidate crops offer a measurable opportunity to reduce recognition
work, with actual speed and reliability pending model evaluation.

[Executable experiment](candidate_experiments.py) · [All rankings](legal_ranking.csv)
· [Count thresholds](flag_count_sweep.csv) · [Crop workload](candidate_workload.csv)

Run the script with the four source CSVs in its working directory and the
saved guided.json as its argument. It uses python-chess on the Pi.
