# Claims

- "Fields, lookups and targets are listed in one catalog file, and the engine reads them." | src/flowconsole/catalog.py:11 | read catalog.py and engine.py
- "An unknown lookup code and a value a transform rejects are reported against the field." | src/flowconsole/engine.py:53 | live: SKU and date failures
- "Each flow keeps the key of each success: order id, order reference or, for tracking, the file name." | src/flowconsole/engine.py:149 | live: rerun marked duplicate; pytest -q
- "A mapping can name upper, trim, money in cents, ISO date or whole number." | src/flowconsole/engine.py:44 | read TRANSFORMS
- "if one row of a tracking file fails, no row is delivered." | src/flowconsole/engine.py:149 | read the run loop: output is set after all rows map
- "A log of runs, with status and detail" | src/flowconsole/api.py:74 | live page
- "one test currently fails." | tests/test_core.py:50 | pytest -q: 1 failed, 13 passed

## Run

pytest -q: 1 failed, 13 passed. Try it steps 1 to 5 run on the live address with a headless browser.

## Not run

- uvicorn on port 8000 was not run here; tests use the test client.

## Pictures

Pending, added by script: docs/main.webp, docs/after.webp.

## Unsure

None.
