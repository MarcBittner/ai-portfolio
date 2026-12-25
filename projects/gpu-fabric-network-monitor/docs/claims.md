# Claims

- "Causes come from pass or fail checks." | src/gfnm/agent.py:251 | investigated the six scenarios with no model
- "A proposed fix waits for approval." | src/gfnm/actions.py:68 | execute before approval returned 409; approve returned a simulated result
- "A model summary is checked for names and numbers." | src/gfnm/api.py:84 | stubbed replies: "LF-2 is fine, no action needed." passed; "Call 999 about LF-2" and "hello" were rejected
- "The conclusion carries evidence." | src/gfnm/agent.py:349 | gfnm.evaluate: evidence_resolves 1.000; clicked a chip
- "Unclear data can end in escalation." | src/gfnm/agent.py:325 | gfnm.evaluate: stress 10 correct, 14 escalated, 0 confident wrong
- "Press 5. Show the eval for scores on 48 generated incidents and a heavy-noise set." | src/gfnm/evaluate.py:14 | pressed it: 48 incidents, 24 heavy-noise cases
- "Six scenarios: telemetry charts, cost, steps, evidence, causes and actions" | src/gfnm/generate.py:155 | ran all six
- "The limit: in the heavy-noise eval, 14 of 24 cases ended this way." | src/gfnm/evaluate.py:105 | gfnm.evaluate: 14 escalated of 24
- "The result is no action and 0 GPU-hours lost." | src/gfnm/agent.py:179 | ran step 4: 0 GPU-hours, no action

## Not run

- The live address: this session's network refuses the host. The Try it steps were done on a local run.
- A real model gateway: the model path was run with a stubbed reply.
- `./run.sh serve`: the app was run with uvicorn directly on another port.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing.
