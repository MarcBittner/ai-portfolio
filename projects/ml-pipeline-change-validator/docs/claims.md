# Claims checked for the README

- "Code decides the verdict." | src/mlpipe/gate.py:6 | pytest; live: each change shows a verdict before any model call
- "A model note is checked before it is shown." | src/mlpipe/llm.py:44 | tests/test_core.py test_check_note; live draft on the killed-worker run marked checked
- "A change can fail while the overall scores improve." | src/mlpipe/gate.py:24 | live drop rows: AUC 0.936 to 0.954, REJECT for older share
- "Finished steps are reused." | src/mlpipe/pipeline.py:22 | live killed then Re-run: prepare cached; pytest resume case
- "The gate says REJECT: AUC falls from 0.936 to 0.745." | src/mlpipe/gate.py:6 | live table
- "The overall scores improve, but the share of patients aged 55 and over falls from 41% to 33%, so the gate rejects it." | src/mlpipe/gate.py:24 | live reason line
- "once someone has re-run it, training succeeds until the app restarts" | src/mlpipe/pipeline.py:118 | read run(): an injected failure only happens when the step is not cached

- "AUC, accuracy and Brier score for all, under 55, and 55 and over" | src/mlpipe/pipeline.py:96 | live score table shows the three groups

## Not run
- serve with a gateway set: none available here; the live demo was used for the model note.

## Pictures
- pending

## Unsure
- none
