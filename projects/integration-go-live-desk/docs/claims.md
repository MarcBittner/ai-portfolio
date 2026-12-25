# Claims

- "Two versions run the same events." | src/igld/pipeline.py:52 | local run: duplicates with both policies
- "The hardened one checks the signature, drops repeated event ids, holds a shipment until its order exists and retries errors." | src/igld/pipeline.py:80 | local run of duplicates, tampered and erp-outage
- "An order is tried up to four times; a missing field is not retried." | src/igld/pipeline.py:47 | read _deliver, RETRY_BUDGET = 4; schema-drift showed ERP 422
- "The hardened run puts bad events and unmatched shipments in a dead-letter list with a reason." | src/igld/pipeline.py:101 | local run: tampered gave 2, schema-drift 4
- "It looks at the totals, the dead-letter list, the signature setting, the identity checks and staging." | src/igld/gate.py:53 | local run: NO-GO on expired case, GO on valid
- "Five checks, a decision and the role that owns each blocker" | src/igld/gate.py:53 | local run of the gate
- "replays ten orders through two versions of the middle layer" | src/igld/sim.py:80 | n = 10

## Run

pytest -q: 17 passed. Try it steps 1 to 5 run against a local copy with a headless browser.

## Not run

- No live address exists for this project.
- ./run.sh setup and test as printed: this machine has no ensurepip, so the venv was made with another tool.

## Pictures

Pending: docs/main.webp, docs/after.webp. There is no live address to take them from.

## Unsure

None.
