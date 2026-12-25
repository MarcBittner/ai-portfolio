# Claims

- "The release test runs the same answer code as your own questions." | src/golive/evals.py:28 | evals.run and POST /ask both call answer() with the engagement settings
- "Refusals are tested too." | src/golive/evals.py:49 | read the pass rule; farm at score 0.5 failed with 4/4 answers and 2/3 refusals
- "A model's sentence is compared with the passage." | src/golive/retrieval.py:74 | grounded() returned True for a sentence with "not" added, False for "age 60"
- "Go-live needs more than a passing test." | src/golive/api.py:65 | pytest test_go_live_needs_every_check passed; followed step 3 in the local page
- "The limit: a pass covers the listed questions only, and At what age can a non-resident get the old age pension? still gets the resident rule." | src/golive/retrieval.py:81 | the second reader asked it at scores 0.5, 1.5 and 3: answered from Circular 4 of 2026
- "This desk works through three examples: pension questions, pest advice and clinic stock." | src/golive/data.py:24 | the local page shows three engagement cards

## Not run

- The live address: this session's network refuses the host. The Try it steps were done on a local run.
- A real model gateway: grounded() was run directly.
- The Dockerfile was not built.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing.
