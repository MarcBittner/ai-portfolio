# Claims

- "The model does not set the verdict." | src/paydesk/investigate.py:64 | live: model said processor degraded, the rules verdict stayed bad release
- "Summaries are checked for new digits." | src/paydesk/record.py:64 | read unsupported_numbers; live summary labelled numbers checked
- "Actions pass a fixed gate." | src/paydesk/gate.py:17 | live: failover blocked, rollback allowed, replay blocked
- "Audit entries are chained by hash." | src/paydesk/record.py:24 | live: chain showed hashes verify
- "A rollback needs the rules to blame a release without an irreversible migration, and a replay is refused if failed requests lack an idempotency key." | src/paydesk/gate.py:17 | live: replay blocked, 21 of 4521 without a key
- "Five seeded incidents." | src/paydesk/sim.py:60 | live
- "Alerts: burn rates of 14.4x over an hour and 5 minutes, 6x over 6 hours and 30 minutes, and 1x over 3 days and 6 hours." | src/paydesk/slo.py:28 | read POLICIES
- "Privacy: incident sessions live in memory, up to 200." | src/paydesk/api.py:18 | read api.py
- "it runs, and the 5-minute burn rate drops." | src/paydesk/gate.py:50 | live: 106.4x to 0.08x

## Not run

- `pip install -e ".[dev]"`, `uvicorn` as printed: dependencies installed with uv; pytest (14 passed) and eval ran with PYTHONPATH=src.

## Pictures

pending

## Unsure

none
