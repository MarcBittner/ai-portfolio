# Claims

- "There are 60 rows with mixed formats." | src/royalty_ledger/legacy.py:45 | live page: total 60
- "The first run inserts 58 and quarantines two unreadable rows." | src/royalty_ledger/service.py:68 | live page Run sync
- "The second reports 58 unchanged." | src/royalty_ledger/service.py:68 | live page Run sync again
- "Reconcile names four changed rows, two new ones and one orphan." | src/royalty_ledger/legacy.py:72 | live page Reconcile
- "The second allocation creates no new run." | src/royalty_ledger/service.py:182 | live page: new_runs 0
- "The sync compares checksums." | src/royalty_ledger/service.py:63 | read checksum() and sync()
- "Split money is rounded by largest remainder." | src/royalty_ledger/service.py:111 | read largest_remainder(); live page every run adds_up true
- "Stale statements are marked." | src/royalty_ledger/service.py:182 | pytest test_new_input_makes_a_new_run_and_marks_the_old_one_stale
- "The limit: an owner under $1.00 is marked held, and nothing carries it to a later period." | src/royalty_ledger/service.py:147 | read _classify and allocate
- "After an allocation, six replies are checked against the schema definitions with a small validator in `contracts.py`." | src/royalty_ledger/views.py:155 | live page Run contract check: six valid
- "The limit: a row that breaks after it was migrated is quarantined but still paid on its old values." | src/royalty_ledger/service.py:77 | second reader: U0002 set to n/a after a sync was still paid

## Not run

- The Dockerfile was not built, PostgreSQL was not used and the Terraform was not applied. The tests were run with Python 3.13, not 3.11.

## Pictures

- Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
