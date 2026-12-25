# Claims

- "Press Run release gates. Both fail: 120 drives are on both sides, and batch-07 agrees 72%." | src/drivedata/store.py:39 | pressed on the live page: 120 drives on both sides, batch-07 agrees 72%
- "Two gates test whether the result can be trusted. No drive may be in both training and safety test data, and each label batch in them must agree at least 95% with an auto-labeller. Limit: the gates only report, and the auto-labeller is a word rule over the clip text." | src/drivedata/store.py:16 | both gates failed at start and passed after the rebuild on the live page; rebuild() registers a model whether or not they pass
- "Dataset versions are Lance table versions. Reading an old version checks out that table version. Limit: a reset drops the version history the app shows, and adding or rebuilding with 20 training versions resets first." | src/drivedata/api.py:51 | 21 adds in a row ended at version 3, so the history had reset
- "A bad batch is traced forward. The trace gives the number of drives, the dataset versions holding its clips and the models trained or tested on them. Limit: the button traces batch-07, the one planted; other batches go through /lineage." | src/drivedata/store.py:139 | pressed Trace on the live page; tests check the drives against the planted batch
- "The rebuild splits by drive. Clips from one drive share road, light and weather, so they stay on one side. Limit: clips added by hand afterwards are not checked, and can make a gate fail again." | src/drivedata/store.py:33 | after rebuild, adding three safety-test clips to training turned the first gate to FAIL with 1 drive on both sides

## Not run
- This session could not reach a live address. A second reader called the API routes on a local copy, without clicking the page.
- `docker build`: not printed, not run.
- Try it: run on the live address.

## Pictures
pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
none
