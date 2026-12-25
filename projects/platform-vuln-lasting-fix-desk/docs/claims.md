# Claims and where they are checked

- "Four sets of findings from scans, advisories, a penetration test and on-call pages" | src/gate/domain.py:51 | listed CASES; four cases on the live page
- "Each case and bad proposal checked against the expected outcome" | src/gate/evaluate.py:14 | python -m gate.evaluate: 9/9
- "Recent approve and reject decisions" | src/gate/api.py:109 | approved on the live page, a row appeared
- "The model must match the code." | src/gate/domain.py:114 | tests/test_engine.py; live "Ask the model first" answer with a wrong f1 fix was rejected
- "The plan is written by code." | src/gate/domain.py:121 | engine.check with extra fields: plan unchanged
- "A failed proposal is set aside." | src/gate/engine.py:63 | engine.run with a stubbed model reply "nonsense": fallback label; with content None: TypeError (stated as the limit)
- "A quiet week proposes nothing." | src/gate/engine.py:40 | live "Nothing urgent and nothing repeating": "No change proposed"
- "When each finding is P4 and needs only a patch, no plan is made." | src/gate/domain.py:89 | same live case
- "The audit list is shared by visitors to one server." | src/gate/api.py:18 | read; one module-level list
- "The audit view shows the last 50 decisions." | src/gate/api.py:111 | read

## Run
pytest -q and ruff passed, python -m gate.evaluate 9/9, uvicorn answered /health. Try it steps walked on the live address with Chromium.

## Not run
- `pip install -e ".[dev]"` was run as `uv pip install -e '.[dev]'` in a fresh virtual environment.

## Pictures
pending

## Unsure
none
