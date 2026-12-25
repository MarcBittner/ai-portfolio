# Claims

- "Readings are keyed by device and timestamp." | src/iotlab/store.py:16 | pytest -q; live walk step 8
- "The dead-letter list gets the topic and the error, and with ordinary readings a non-empty list raises an alarm." | src/iotlab/monitoring.py:14 | pytest -q; live walk steps 9 to 11
- "The review checks a Lambda and log group for each route and matching thresholds for four alarms." | src/iotlab/infra.py:28 | pytest -q (drift); live /infra/review
- "Read the first five: a controller is registered, a repeat is refused with 409, a bad id with 400, a watering run is accepted with 202, and zone 9 is refused with 422." | src/iotlab/scenario.py:13 | live walk

## Run

pytest -q: 10 passed. Try it steps 1 to 5 run on the live address with a headless browser.

## Not run

- uvicorn on port 8000 was not run here; tests use the test client.
- terraform was not run.

## Pictures

Pending, added by script: docs/main.webp, docs/after.webp.

## Unsure

None.
