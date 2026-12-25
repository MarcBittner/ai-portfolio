# Claims

- "The model has to be more accurate than the rules." | src/cutover/shadow.py:9 | live demo: 0.82 against 0.637, gate passed
- "Both score the same 1,500 invoices against a known answer." | src/cutover/shadow.py:20 | run(0) returned n 1500
- "Input past the drift limit holds the model back." | src/cutover/shadow.py:35 | live demo after the shift: fuel_idx PSI 12.583, decision hold, model 0.782 against rules 0.664
- "A slow model fails its gate." | src/cutover/shadow.py:37 | read the gate; live demo timed 3 us; a slow model was not tried
- "A rounding bug stops the rollout early." | src/cutover/cutover.py:36 | live demo: 10 mismatches at canary, run stopped
- "The limit: the bug is planted by the simulation, and the traffic percentages are labels; each stage that runs gets 500 writes." | src/cutover/cutover.py:23 | live demo: each row showed 500 writes
- "The seven items are a health endpoint, structured logs, a service level objective with an alert, trace propagation, a CI pipeline, canary deploys and contract tests." | src/cutover/standards.py:5 | live demo squad check
- "In the demo the model is held although it still beats the rules." | src/cutover/shadow.py:28 | live demo
- "The last command serves the page on port 8000." | src/cutover/api.py:36 | ran uvicorn cutover.api:app --port 8000 and fetched / and /health

## Not run

- none. Tests (7 passed) ran in a local environment; no Docker image was built.

## Pictures

pending

## Unsure

none
