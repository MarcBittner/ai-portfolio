# Claims checked against the code

- "Its answer counts only if it gives a listed letter, as "pick=B" or alone on a line." | src/msr/draft.py:13 | GET /api/check guard cases
- "Code matches some shapes, such as S07, R104, "Ms Green" or a plain number, and rejects a draft with a match the facts lack, or with a listed promise word." | src/msr/draft.py:15 | guard cases; tests/test_api.py
- "A move that is not one of the code's legal moves at that point is refused, though legal moves not shown on screen are accepted." | src/msr/engine.py:1 | tests and self test "an illegal move is refused on replay"
- "It moves one section at a time, so it does not search swaps of two sections." | src/msr/engine.py:1 | code read of _step

## Numbers
- "Three problems open and 534 of 576 course requests are seated." | src/msr/data.py:1 | local page walk
- "Suggest and apply twice more, until there are no conflicts and 568 are seated." | src/msr/data.py:1 | local page walk
- "The best six are then re-ranked by where a greedy repair ends, and up to five are shown." | src/msr/engine.py:1 | code read of options()
- "**Comparison:** taking the first choice each time leaves fewer requests unmet than taking the listed move that comes first by period and room, in four of the six disruptions, and the same in two." | src/msr/engine.py:1 | Check the checks tab

## Not run
- `pip install -e '.[dev]'` was not run as written; packages were installed with uv into a venv, then `pytest -q` (18 passed) and `uvicorn` were run.
- No model endpoint was configured, so the model's pick and a drafted notice were not seen.
- There is no live address; Try it was walked on a local server.

## Pictures
pending

## Unsure
none
