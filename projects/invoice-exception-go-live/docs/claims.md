# Claims

- "Amounts come from the invoice figures and the order, receipt and contract records, not from the note's text." | src/golive/engine.py:21 | pytest -q; live INV-4104 and INV-4103
- "The note must be read correctly in at least 90% of 16 cases with no unsafe payment." | src/golive/evals.py:7 | live run: 93%, 0 unsafe
- "Changing the reader on the page withdraws the launch." | src/golive/app.py:88 | live: status went to not launched
- "On an invoice not already paid, a price above the contract, a payment over $5,000 and a note labelled as a bank change are held." | src/golive/engine.py:50 | pytest -q; live INV-4103
- "An unclear invoice is held unless it was already paid." | src/golive/readers.py:67 | pytest -q (model outage)
- "each later entry holds the hash of the one before." | src/golive/audit.py:13 | live: Chain intact
- "In the exception queue, press Run agent on INV-4104: it is cleared automatically at $2,680.00, with the contract clause it used." | src/golive/data.py:1 | live run
- "Counts since the last reset and the audit trail" | src/golive/app.py:62 | live page

## Run

pytest -q: 8 passed. Try it steps 1 to 5 run on the live address with a headless browser.

## Not run

- uvicorn on port 8080 was not run here; tests use the test client.

## Pictures

Pending, added by script: docs/main.webp, docs/after.webp. The old docs/screenshot.png is not linked.

## Unsure

None.
