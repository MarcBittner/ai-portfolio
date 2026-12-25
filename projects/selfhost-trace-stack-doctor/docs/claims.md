# Claims

- "Code decides and the model only writes." | src/stackdoctor/engine.py:274 | local: /api/run for the three scenarios with no gateway gave all results
- "A log line is treated as a guess until something backs it." | src/stackdoctor/engine.py:168 | local: broken sample gave two confirmed, TOO_MANY_PARTS unconfirmed
- "The patch is audited as text." | src/stackdoctor/engine.py:155 | local: put allkeys-lru back, /api/validate gave not-ready
- "A model reply gets a digit check." | src/stackdoctor/llm.py:60 | llm.grounded read; pytest 26 passed, 1 skipped
- "The model needs 13 workers at today's peak and 6 are running." | src/stackdoctor/engine.py:200 | local /api/run grown: needed_now 13, running 6

## Not run

- The live address: the demo is switched off (404). Try it was run against a local server.
- Write with a real model: no gateway here; the template answer was seen.

## Pictures

- pending; there is no live address to take them from

## Unsure

- none
