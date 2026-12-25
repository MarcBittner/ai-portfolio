# Claims

- "A retry does not charge twice." | src/cltrace/pipeline.py:79 | page: Run it showed replayed=true and one posting; tests test_replay_returns_same_order_without_second_event
- "A repeated idempotency key with the same order and amount returns that order, and the ledger skips an event id it has posted." | src/cltrace/pipeline.py:128 | page: duplicates_ignored 1
- "Both lists live in memory, so a restart or **Reset** forgets them." | src/cltrace/pipeline.py:54 | read reset()
- "A ledger outage does not stop the checkout." | src/cltrace/pipeline.py:77 | page: Ledger down + checkout was accepted, dead_lettered 1
- "A refund over 60 days is refused, and so is one of 500.00 or more with no approver or an empty one." | src/cltrace/pipeline.py:103 | page: the three refunds gave REG-3, REG-5, accepted
- "The caller supplies both the day count and the approver, and two smaller refunds avoid that check." | src/cltrace/pipeline.py:108 | two refunds of 49999 cents with no approver were both accepted
- "An edited audit entry is detected." | src/cltrace/pipeline.py:36 | page: Change the first entry reported entry 1
- "Removing the newest entries, or recomputing the hashes from an edited entry onwards, would pass." | src/cltrace/pipeline.py:36 | popped the last entry and verify() returned None; hashes are unkeyed
- "Only three rules on the panel are computed." | src/cltrace/pipeline.py:149 | read evidence(): REG-1, REG-3 and REG-5 are the constant True
- "Evidence | Pass or fail for six rules, plus orders, queue and ledger state" | src/cltrace/pipeline.py:146 | page lists REG-1, 2, 3, 5, 6, 7
- "The rules for disclosure, refund window and approver write their refusals to the audit trail." | src/cltrace/pipeline.py:84 | read every raise Rejected: REG-1, REG-3 and REG-5 add an entry first
- "Other refusals, such as refunding more than was charged, are not." | src/cltrace/pipeline.py:107 | REG-4 raises with no audit entry
- "It misses other wording, and \"log\" also matches \"login\"." | src/cltrace/review.py:17 | review("Remove the login page") gave block; "Stop using idempotency keys" gave ok

## Not run

- The Dockerfile was not built.
- The run commands were run in a copy of the folder on Python 3.13, not on 3.11.

## Pictures

Pending: docs/main.webp and docs/after.webp are linked and will be added by a script.

## Unsure

Nothing.
