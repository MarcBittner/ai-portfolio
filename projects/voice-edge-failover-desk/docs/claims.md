# Claims checked for the README

- "Quality is computed." | src/vedge/model.py:38 | live fleet table; pytest
- "A plain rule blocks risky options." | src/vedge/plan.py:66 | live: drain alone blocked at 106.7%; move 40% passed with the breach remaining
- "Options run on a copy." | src/vedge/plan.py:25 | code read; pytest
- "The model only words the note." | src/vedge/llm.py:36 | llm.grounded accepted "The change is now applied." and rejected "Traffic has been moved."
- "of 3.92, under the target of 4.0" | src/vedge/model.py:13 | live first incident
- "blocked at 106.7% of capacity" | src/vedge/plan.py:66 | live first incident
- "90 dropped calls for each server it takes down" | src/vedge/plan.py:7 | code read; restart of two showed 180

## Not run
- Dockerfile build: not run (no image builds in this batch).

## Pictures
- Pending: added later by script.

## Numbers in Try it
- "US-East shows a call quality score (MOS) of 3.92, under the target of 4.0." | src/vedge/model.py:56 | live first incident
- "Draining the two bad servers alone is blocked at 106.7% of capacity." | src/vedge/plan.py:66 | live first incident
