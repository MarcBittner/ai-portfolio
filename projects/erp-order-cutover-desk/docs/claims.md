# Claims

- "The signature is checked before the body is read as JSON." | src/cutdesk/core.py:83 | read receive(); live page forged call gave 401
- "A repeat of a synced event is answered from memory." | src/cutdesk/core.py:94 | live page: repeat returned duplicate true with the same reference
- "Retries are bounded, then the order is parked." | src/cutdesk/core.py:105 | live page: ERP down gave 202 dead-letter
- "Go-live follows what was seen." | src/cutdesk/core.py:135 | live page: gates passed one by one
- "The limit: a parked event sent again can sync and is then sent again by replay, with the same ERP reference, and both source systems share one set of ids." | src/cutdesk/core.py:115 | sent event x from storefront then oms: second marked duplicate; second reader ran park, resend, replay
- "A quantity given as a word, or a body that is a JSON list, ends in a 500." | src/cutdesk/core.py:44 | posted signed quantity "two" and body [1]: 500 for each
- "A total given as the text nan is accepted and then breaks the order list." | src/cutdesk/core.py:45 | second reader: 200, then /api/orders 500

## Not run

- The Dockerfile was not built. The tests were run with Python 3.13, not 3.11.

## Pictures

- Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
