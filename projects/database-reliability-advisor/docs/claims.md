# Claims

- "**Code picks the cause.**" | src/dbra/agent.py:231 | ran all six types at 1000 seeds each: each cause matched its label
- "**A model index must pass a plan analysis.**" | src/dbra/narrate.py:96 | faked replies: single column, no column, bad JSON rejected; a spare column was accepted
- "**A model summary is checked before it is shown.**" | src/dbra/narrate.py:36 | faked replies: an unknown figure rejected; "eleven thousand times worse" kept
- "**A change waits for a decision.**" | src/dbra/api.py:121 | tests/test_api.py: second approve returns 409
- "Scores for 48 generated incidents, eight of each type" | src/dbra/evaluate.py:12 | live Eval tab
- "A table scores the six incident types." | src/dbra/fleet.py:102 | live Eval tab
- "the last 200 investigations are kept in memory." | src/dbra/api.py:20 | read in code
- "each query in a cell is JSON you can edit" | src/dbra/static/index.html:121 | live page

## Not run

- Rerun edited call was not pressed in the browser; the endpoint was tried.

## Pictures

- docs/main.webp and docs/after.webp: pending, made later by a script.

## Unsure

- None.
