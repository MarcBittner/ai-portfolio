# Claims checked for README.md

- "The awkward parts of a vendor link are in the demo." | src/readiness/ingest.py:23 | live log showed the renewed token and the 429 wait
- "A backup format change is absorbed." | src/readiness/ingest.py:49 | pytest test_schema_drift_gives_same_assets passed
- "A status comes with its reasons." | src/readiness/score.py:30 | live table listed reasons with scores 100, 75, 50 and 25
- "Order follows dependencies." | src/readiness/score.py:36 | pytest test_restore_order_respects_dependencies passed
- "the page takes no input from a visitor beyond the two buttons, and the app stores nothing." | src/readiness/api.py:22 | read of the two routes

## Not run

- Docker image build.

## Pictures

Pending.

## Unsure

None.
