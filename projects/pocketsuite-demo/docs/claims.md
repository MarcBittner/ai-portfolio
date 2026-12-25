# Claims and where they are checked

- "Press **Tap again with a new key** and it is refused." | src/pocketsuite_demo/engine.py:250 | local run: 409 deposit_already_paid
- "The first business scores 45 and is released, the second scores 55 and is held." | src/pocketsuite_demo/risk.py:62 | GET /api/merchants/1/risk and /2/risk on fresh data: 45 release, 55 hold
- "A score of 50 or more holds a payout." | src/pocketsuite_demo/risk.py:11 | read HOLD_AT; 55 held, 45 released
- "A repeated key returns the first answer." | src/pocketsuite_demo/engine.py:232 | Double-tap Pay locally: one response, second marked replayed
- "Corrections are new entries." | src/pocketsuite_demo/engine.py:57 | DELETE FROM journal raised "ledger is append-only"; the app only calls INSERT on ledger tables
- "Early refunds and disputes are parked." | src/pocketsuite_demo/engine.py:342 | "Refund before charge" and "Dispute before charge" locally: deferred_out_of_order then applied
- "The note words the decision." | src/pocketsuite_demo/risk.py:99 | read assess(): score computed before the note
- "A score with its reasons, payout, what-if inputs and appointment reminders" | src/pocketsuite_demo/api.py:176 | "Run reminder job" on fresh data: 2 sent, then 2 suppressed
- "The deposit is a quarter of the price." | src/pocketsuite_demo/engine.py:16 | read DEPOSIT_PCT
- "visitors to one server share the data" | src/pocketsuite_demo/api.py:28 | read; one engine per process
- "An entry is checked to balance before it is written." | src/pocketsuite_demo/engine.py:119 | read post()

- "In the schedule, press **Cancel** on appointment 41, which starts in 23.5 hours." | src/pocketsuite_demo/engine.py:203 | pressed Cancel on 41 locally: "cancelled 23.5h before start", deposit kept
- "Cancel 42, in 25.5 hours, and it is refunded." | src/pocketsuite_demo/engine.py:204 | pressed Cancel on 42 locally: refunded

## Run
pytest -q 45 passed, ruff passed. Try it steps walked on a local server with Chromium.

## Not run
- The live address: there is none (not live).
- `pip install -e ".[dev]"` was run as `uv pip install -e '.[dev]'` in a fresh virtual environment.

## Pictures
pending

## Unsure
none
