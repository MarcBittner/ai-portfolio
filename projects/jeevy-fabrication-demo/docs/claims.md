# Claims behind the README

App runs used the "Run it" commands on Python 3.13 with a local PostgreSQL 16 on another port, driven in a local Chromium.

- "A model is promoted only after the gate passes." | src/shopline/registry.py:152 | Trained on the default features: gate passed, promoted. `python3 -m pytest -q` passed, including the promotion of a blocked run being refused
- "Without the gas readings, the score fell from 0.796 to 0.649 and the model was blocked." | src/shopline/registry.py:112 | Unticked Shielding gas and trained: AUC 0.649 against 0.796, three gate checks failed
- "Training and test data do not share a job." | src/shopline/features.py:84 | Default split: "no job appears on both sides". Random split: "100 jobs appear on both sides", gate blocked
- "Samples sent twice are stored once." | src/shopline/ingest.py:23 | W-04 fault: 51 duplicates counted, no extra rows. Attempt to break it: sent seq 1 again with another current value, counted as a duplicate and not stored, which is the stated limit
- "Samples that break the data rules are set aside with a reason." | src/shopline/contract.py:58 | W-02 fault: 4 samples quarantined. Attempts to break it: device "NOT-A-STATION" with a date in 1900 was accepted, which is the stated limit; "NaN" as current was rejected
- "So did an unknown device name and a date in 1900." | src/shopline/contract.py:45 | Same run: "accepted": 1 for that sample
- "A drifting sensor is flagged, but it still misleads the model." | src/shopline/line.py:72 | W-07 fault: "Sensor drift", then live scores: 100% of its 2 joints flagged against 9% in history
- "The weld history and the two practice indexes on the data tab are the same for all visitors." | src/shopline/perf.py:66 | Read the code: the index is created on one shared table with no session in it
- "100 jobs and 1,506 welds." | src/shopline/seed.py:63 | Start page facts, and the dataset build: 1,499 labelled and 7 awaiting inspection
- "On 374 held-out welds, flagging the riskiest 20% found 62% of the defects, against 50% for the simple rules it replaced." | src/shopline/registry.py:67 | First training run on the page

## Not run

- The live address: this network refuses outside hosts. The Try it steps were done on a local run instead.
- The container image: no Docker daemon was available.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
