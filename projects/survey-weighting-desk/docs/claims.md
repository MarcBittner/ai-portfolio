# Claims

Run on a local copy, Python 3.11 and Node 22. pytest: 19 passed. Vitest: 2 passed.

- "One trait is adjusted at a time." | src/surveyweight/rake.py:26 | pytest, test_raking_hits_every_target_and_keeps_mean_weight_one; app with cap 5: each group on the chart equals its population share
- "It repeats over the chosen traits until each group is within 0.05 points of the population, or 100 passes are done." | src/surveyweight/rake.py:45 | tolerance 0.0005 read in the code; the method note of the cap 5 run says 3 passes
- "No single person can speak for a crowd." | src/surveyweight/rake.py:39 | pytest, test_every_weight_stays_inside_the_cap with caps 1, 1.3 and 5; app with cap 1.3: weights 0.82 to 1.30
- "Above half a point, the screen says by how much." | web/src/view.ts:9 | app with cap 1.3: "still off by 12.3 points"
- "Weighting has a price, and it is shown." | src/surveyweight/rake.py:62 | app: effective sample 827 with cap 5, 1139 with cap 1.3
- "With cap 5, 1,200 answers are worth 827, and the margin is worked out from 827." | src/surveyweight/app.py:70 | app: 827, margin 3.4%, the same as 1.96 * sqrt(0.509 * 0.491 / 827)
- "The method note comes from the saved run." | src/surveyweight/app.py:138 | note downloaded for run 1 after run 2 was made: it gives 50.9%, 827 and 0.27 to 3.85, as on the screen
- "Limit: only the newest 50 runs are kept, and the note goes with its run." | src/surveyweight/app.py:115 | pytest, test_old_runs_are_dropped
- "50.9% have heard of the program, against a raw total of 58.5%." | src/surveyweight/survey.py:24 | seen in the app
- "A warning says one group is still off by 12.3 points." | web/src/view.ts:10 | seen in the app
- "Pick up to four traits and how far one person's weight may go" | src/surveyweight/survey.py:5 | counted on the page

## Not run

- The live address: this network refuses it. The Try it steps were done in a browser on a local copy.
- The container: no Docker daemon here. The sentence about storage was read in `Dockerfile`.

## Pictures

- Pending: `docs/main.webp` (cap 5) and `docs/after.webp` (cap 1.3, query open).

## Unsure

- Nothing left.
