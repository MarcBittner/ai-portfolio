# Claims and where they are checked

- "Nine candidates come down to five real problems." | src/pod_health/static/index.html:42 | live page: "9 raised, 5 real"
- "Two sentences are rejected and the one with a citation passes." | src/pod_health/data.py:91 | review.check("tomas", UNFAIR_SAMPLE) gave False, False, True
- "The risks come from code." | src/pod_health/risk.py:30 | read scan() and verify(); no model call
- "The summary is checked for ids and numbers." | src/pod_health/memo.py:86 | read validate(); ./run.sh eval memo checks 4/4
- "Review paragraphs are checked for citations." | src/pod_health/review.py:27 | live "Check an unfair draft"; eval review checks 8/8
- "A part with no tag such as [E5], or with another engineer's tag, is rejected." | src/pod_health/review.py:33 | same
- "The release decision is computed." | src/pod_health/evalgate.py:33 | read decide(); live v4 hold, v5 ship, v6 keep_current
- "Sending needs the manager role." | src/pod_health/desk.py:32 | live "Try sending as a pod member": refused
- "Raises candidates by thresholds, then drops some that the records explain" | src/pod_health/risk.py:56 | live scans


## Run
pytest -q 24 passed, ruff passed, python -m pod_health.evaluate passed. Try it steps walked on the live address with Chromium.

## Not run
- `./run.sh setup` was not run; the same install was done with `uv pip install -e '.[dev]'`, and the eval and tests were run as python modules.
- `./run.sh serve` was not run; the steps were walked on the live address.

## Pictures
pending

## Unsure
none
