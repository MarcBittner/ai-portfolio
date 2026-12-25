# Claims

- "Code decides what may be created." | src/demoenv/env.py:47 | pytest; live: GPU request refused without approver; probe: approver equal to the user refused, "x" accepted.
- "Model picks are held to the library." | src/demoenv/assist.py:82 | probe: opening "We guarantee you will save ninety percent." accepted; test with an unknown id and a digit passed.
- "No match means no new plan." | src/demoenv/assist.py:93 | probe: unrelated note with a model pick returned a plan; live unrelated note showed the no-match message.
- "Each environment has a delete time." | src/demoenv/env.py:159 | live: created, moved clock 4 hours, log showed "expired".
- "Eight capabilities, each with a script, sample workload and fallback recording name" | src/demoenv/library.py:24 | counted 8 entries; live library cards.
- "Eval: the phrase matcher gets 15 of 18 labelled notes right, and tests require at least 75%." | src/demoenv/evals.py:7 | python -m demoenv.evals printed 15/18.
- "Limits: notes over 600 characters are refused." | src/demoenv/api.py:14 | read of MAX_MODEL_CALLS and NotesIn.

## Not run

- The `LLM_GATEWAY_URL` route was not run locally. It answered on the live demo.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
