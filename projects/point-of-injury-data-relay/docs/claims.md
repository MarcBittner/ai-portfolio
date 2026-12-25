# Claims and where they are checked

- "The link is down from minute 8 to minute 21." | src/relay/scenario.py:19 | DEFAULT_OUTAGE (480, 1260) seconds
- "ALPHA-1's device raises an alert at minute 13, and the hub learns of it at minute 21." | src/relay/scenario.py:51 | local run: device 13 min, hub 21 min
- "Reading 60 is rejected and ALPHA-1 shows \"NOT verified\"." | src/relay/scenario.py:40 | local run with the altered fault
- "Three casualties, one outage and a chosen fault" | src/relay/scenario.py:14 | local run
- "Three alert rules scored against a recall and false-alert gate" | src/relay/detect.py:13 | ./run.sh eval gate equivalent: two fail, one passes
- "The alert rules use no model." | src/relay/detect.py:1 | read
- "A model's figures are compared with the facts." | src/relay/handoff.py:51 | pytest test_handoff_rejects_model_output_with_invented_number
- "The hub checks delivered readings." | src/relay/hub.py:24 | local tamper run rejected reading 60
- "A repeated reading is not stored twice." | src/relay/hub.py:47 | local "last batch sent twice": 1 duplicate dropped
- "Requiring three readings in a row finds 3 of 12 compensating cases, and adding a heart-rate trend finds 9 of 12." | src/relay/detect.py:30 | python -m relay.cli gate: 3/12 and 9/12
- "the medic and records roles see five measurements, the evac role three." | src/relay/audit.py:10 | read ROLES
- "A scenario run returns each casualty's charts by name, and that is not logged." | src/relay/api.py:48 | read _public(); audit log after a run holds only ingest rows
- "the newest 20 runs are kept" | src/relay/api.py:18 | read MAX_RUNS

## Run
pytest -q 26 passed, ruff passed, python -m relay.cli gate passed. Try it steps walked on a local server with Chromium.

## Not run
- The live address: there is none (taken down).
- `./run.sh setup`, `./run.sh test`, `./run.sh eval gate` and `./run.sh serve` were not run as written; the same commands were run through a uv virtual environment.

## Pictures
pending

## Unsure
none
