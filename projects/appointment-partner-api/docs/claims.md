# Claims

- "The review grants what is both asked for and needed." | src/partner_api/review.py:63 | a fake model picking all six permissions for a request of sales:read granted only sales:read; tests/test_core.py rejects "admin:all"
- "Permissions are checked as fields are resolved." | src/partner_api/graph.py:159 | tests with aliases and fragments deny clients.contact:read; a cancel with only appointments:write returned startsAt, service and status (the stated limit)
- "Query cost is estimated before the query runs." | src/partner_api/graph.py:155 | the nested query cost 7551 and was refused on the live page; a __schema query cost 0 (the stated limit)
- "A query sees one business's data." | src/partner_api/api.py:102 | cancelling the other business's appointment gave "not found"; installing and querying as revenue-board at harbor with no credential gave ok (the stated limit)
- "The check names where the chain breaks." | src/partner_api/events.py:74 | the live page showed "chain broken at row 4"; rewriting all hashes after an edit verified clean (the stated limit)

## Not run

Every Try it step was run on the live address with a headless browser and the model box unticked. run.sh setup and test were run from a copy; serve was started there on another port and /health answered.

## Pictures

Pending.

## Unsure

Nothing kept.
