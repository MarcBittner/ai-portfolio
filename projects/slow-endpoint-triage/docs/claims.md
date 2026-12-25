# Claims

- "The first two make 121 queries, the third makes 1, and the grand total is the same." | src/triage/report.py:43 | live app, three stages: 121, 121, 1 and total 6,086,758.25
- "The commission total matches, with far fewer comparisons." | src/triage/rates.py:38 | live app: 717,994 and 90,000, total 423,362.02
- "The tests check query counts and comparison counts, not milliseconds." | tests/test_core.py:1 | pytest -q, 12 passed
- "Sending the key again returns the stored result without calling the gateway." | src/triage/payouts.py:53 | live app, Send the same request again: replayed, money moved 1 time
- "Stage 2 adds only the index, so its gain has one cause." | src/triage/report.py:45 | live app and read of run_stage
- "up to four attempts." | src/triage/payouts.py:41 | live app, never-accepted payout: 4 attempts
- "Data: 120 partners and 30,000 events, made in the server's memory at start." | src/triage/store.py:10 | live app heading

## Not run

The Try it steps ran on the live address and the tests locally.

## Pictures

Pending.

## Unsure

None.
