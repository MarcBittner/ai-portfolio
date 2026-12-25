# Claims

- "A committed result is not recomputed." | src/batch_review/pipeline.py:180 | local: run again processed 0
- "With guardrails on, a reply is checked." | src/batch_review/guardrails.py:36 | pytest 16 passed
- "With guardrails on, the main model's positive labels get a second opinion." | src/batch_review/pipeline.py:118 | local trace: second opinion agrees (hot)
- "Of 46 documents, 44 are committed and 2 land in the dead letters." | src/batch_review/corpus.py:1 | local run on flaky

## Not run

- No live address answers, so Try it was done on port 8140 here. The live model button was not run against a gateway.

## Pictures

pending
