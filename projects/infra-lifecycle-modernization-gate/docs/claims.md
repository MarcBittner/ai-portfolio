# Claims

- "The model picks from a fixed list of actions." | src/ilmg/planner.py:30 | parse("Do NOT power-off-old-hosts-now. rm -rf /") returned only that id
- "The code pulls known action ids out of the reply, up to eight, and drops the other words." | src/ilmg/planner.py:31 | read parse(); probe above
- "A model plan is used only if it passes the gate and reaches the goal." | src/ilmg/planner.py:42 | stubbed model: a refused first plan, a good second one, source "model"
- "After a refused or unfinished plan it gets one more try, with the last plan and a reason." | src/ilmg/planner.py:37 | the second prompt carried the refusal reason
- "Approval runs the gate again." | src/ilmg/api.py:70 | 403 with no name, 409 for the tempting plan and an empty plan, 200 for a partial safe plan
- "A plan with a refused step in its first ten lines is turned down, and so is an empty name." | src/ilmg/engine.py:65 | ten safe lines plus two banned ones: 200, ten checked, twelve stored
- "Each tempting plan is stopped at the start of its own situation." | src/ilmg/evaluate.py:18 | evaluate: all four stopped; power-off-old-hosts-now passed in eol-os
- "Four to pick from: the legacy app, an old operating system, three overlapping clusters, and hardware past vendor support." | src/ilmg/domain.py:58 | listed on the page
- "keeps the last 200" | src/ilmg/api.py:81 | read the trim
- "The app accepts up to twelve, and writes the unchecked ones into the audit entry too." | src/ilmg/api.py:19 | thirteen lines gave 422; twelve were stored

## Not run

- The live address: this session's network refuses it, so the steps were done in Chromium on a local copy. The repository lists this demo as taken down.
- With a real model: none was available. Model replies were stubbed.

## Pictures

- `main.webp` and `after.webp` are pending.

## Unsure

- That the live address serves this code.
