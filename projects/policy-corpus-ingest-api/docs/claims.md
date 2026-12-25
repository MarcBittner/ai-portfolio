# Claims and where they are checked

- "Reads three layouts and drops repeats" | src/policyflow/parsers.py:85 | live "Ingest all three": three layouts, one duplicate
- "Code pulls out facts, a model writes the summary and picks a topic" | src/policyflow/enrich.py:119 | live "Enrich all notices"
- "Code extracts the facts." | src/policyflow/enrich.py:48 | read extract_facts()
- "A model summary is checked." | src/policyflow/enrich.py:100 | live run: a summary rejected for a scaled amount
- "The topic is checked against keywords." | src/policyflow/enrich.py:146 | live run: a model topic rejected
- "An answer needs a citation." | src/policyflow/ask.py:33 | read ask(); pytest citation check
- "Repeats are matched on text." | src/policyflow/parsers.py:17 | pytest hash normalisation
- "Loading the page clears the shared collection, so one visitor can clear another's." | src/policyflow/static/index.html:49 | read init(): it posts /api/reset

## Run
pytest -q 12 passed, ruff passed, gunicorn answered /health and /api/infra locally. Try it steps walked on the live address with Chromium.

## Not run
- `pip install -e ".[dev]"` was run as `uv pip install -e '.[dev]'` in a fresh virtual environment.

## Pictures
pending

## Unsure
none
