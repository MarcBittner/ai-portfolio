# Claims

- "A repeated event is not counted twice." | src/supplyledger/ledger.py:51 | ran State().run with each fault on and off
- "A replaced block's events are kept." | src/supplyledger/ledger.py:45 | read ingest(); pytest (9 passed)
- "Late data is added and labelled." | src/supplyledger/ledger.py:49 | GET /v2/supply on the live address
- "Each run is checked against the generator." | src/supplyledger/ledger.py:89 | read build() and reconcile()
- "With only late events left, the naive difference is zero." | src/supplyledger/ledger.py:81 | ran flags (0,0,1): naive diff 0 on the three chains
- "Four checks on balances, holders and repeated ids" | src/supplyledger/ledger.py:101 | read quality_tests

## Not run
none: the Try it steps were walked on the live address.

## Pictures
pending

## Unsure
none
