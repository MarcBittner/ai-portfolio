# Claims

- "Sources are translated into one order shape." | src/procsync/connectors/mapping.py:43 | live: a procure-to-pay sample and an ERP sample both posted
- "Resending the same revision posts nothing new." | src/procsync/pipeline.py:40 | live: second Send order read Duplicate, document count unchanged
- "The order is saved before the ERP is called." | src/procsync/pipeline.py:92 | live: ERP down, order waited, Retry ERP post posted it
- "The database separates customers." | src/procsync/schema.sql:44 | live: the other customer's order answered 404; tests passed
- "The request uses your customer's key and answers 404." | src/procsync/pipeline.py:119 | live: answer 404 shown
- "Three attempts fail and the order waits." | src/procsync/pipeline.py:13 | live: three failed attempts listed
- "Four sample messages per customer, editable, and four ERP behaviours" | src/procsync/seed.py:59 | live: both lists had four entries

## Not run
No Try it step was skipped. The Run it block was run in a fresh copy against an embedded PostgreSQL, with the virtual environment made by uv because this machine has no ensurepip.

## Pictures
Pending.

## Unsure
None.
