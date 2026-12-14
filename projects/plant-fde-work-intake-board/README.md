# plant-fde-work-intake-board

Site teams in a manufacturing company report problems in their own words. This board turns each report into a scored, staffed piece of digital work, then checks later whether the shipped fix delivered what was promised.

**Live:** https://plant-fde-work-intake-board.demo.tanglement.ai (three invented plants, three invented engineers; no real data).

## Try this (about 3 minutes)

1. Press **Triage 8 reports**. Each report is read into a loss type, hours lost per week and the systems involved, then ranked. Open "why this score" on any row to see the arithmetic and the checks that must pass before go-live.
2. Look at who got what. An engineer embedded at the same site is preferred; when the skill sits at another plant the row says **travels**. One item is left **unstaffed** because no engineer has the skill and the free weeks.
3. Look at the two rows below the ranking. A "replace the whole plant scheduling system" report is sent back to be split into one process per item. A cafeteria sign is routed away as not a digital problem.
4. Write your own report in section 2 and press **Read it**. A model may read the fields; code accepts them only if they are valid, otherwise the rules answer and the page says so.
5. Press **Check shipped solutions**. One fix delivered 94% of the predicted gain, one has only 3 weeks of data so it gets no verdict yet, and one delivered 30% and is flagged as missed.
6. Press **Show evaluation**: 20 labelled reports scored per class, with a pass/fail gate.

## Why it is built this way

- Forward deployed engineers get more requests than they can serve. The useful decision is which request first, and that decision has to be explainable to the site that was not picked.
- Priority is 50% impact (hours lost, capped at 15 a week), 30% feasibility (is the data already digital, how many systems are touched) and 20% fit with a fixed list of plant priorities. Every number is shown.
- Scope and missing baselines are refused rather than guessed: whole-plant asks are split, and an item with no measured loss waits for one week of measurement.
- Engineering standards are part of the output: each ranked item lists its go-live gates, and anything touching a plant system adds a change-control sign-off.
- A promised gain is a claim. After four weeks the board compares the last three weeks to the baseline and says on track, partial or missed; before that it says too early.
- Not knowing is an answer. The model never sets a score or an assignment.

## Technical details

- Python 3.11, FastAPI, one static page. `src/fdeboard/`: `extract.py` (rules and the validator for model output), `score.py`, `plan.py` (ranking, capacity-aware assignment, gates), `metrics.py`, `llm.py` (shared gateway client), `evaluate.py`.
- The model fills five fields (loss, hours_per_week, systems, data_source_digital, scope). Unknown keys, an unknown loss type, hours outside 0 to 200 or a system not on the list reject the whole reply.
- Allocation is greedy in priority order, filtered by skill and free weeks, preferring the engineer at the item's own site.
- No database; state is built at start. `GET /health` returns 200.
- Tests: `pytest -q` covers extraction, validation, scoring, capacity, travel, verdicts, model fallback and the API.
