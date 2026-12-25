# Claims

- "**The file is checked before payments are written.** It checks the width of non-blank records, the routing number check digit and transaction code of payments, duplicate trace numbers, and the last batch control record's count, hash and credit total." | src/plg/nacha.py:60 | tampered file on the live demo: rejected; a file with broken header and file control records: accepted
- "**A retry of an accepted file does not pay again.** The same key with the same file returns the first batch, and a changed file under that key is a conflict." | src/plg/ledger.py:61 | same key twice: replay; changed file: conflict; same file, new key: IntegrityError, still 3 payments
- "**Payment steps post balanced legs.** Money moves between employer funding, in transit and employee paid." | src/plg/ledger.py:11 | tests/test_core.py illegal transitions pass; settle and return on the live demo
- "**The checks can fail.** With a payment pending, each damage button changes a copy of the database so that a check fails." | src/plg/ledger.py:155 | three buttons on the live demo each failed a check; with all three payments settled the status damage passed

## Not run

- `python3 -m venv .venv`: ensurepip is missing on this machine, so the environment was made with `uv venv`; the other lines of the block ran.
- The `git clone` line: a copy of the checked-out folder was used.

## Pictures

pending

## Unsure

none
