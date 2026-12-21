# Checkout to ledger, with the compliance evidence

A small shopping back end split into checkout, payments and ledger services joined by an at-least-once queue, with a live panel that shows which regulatory rules still hold after each failure. Built in Python on FastAPI.

**Live demo:** https://checkout-ledger-compliance-trace-demo.tanglement.ai (all data is made up)

## What it shows

- **Money services that survive retries.** A retried checkout returns the first answer; a charge event delivered twice is posted to the ledger once.
- **Failures you can recover from.** If the ledger is down the customer is still charged and the event goes to a dead-letter list; replaying it brings the ledger back in line and reconciliation says so.
- **Rules written down and checked.** REG-1 disclosure before charge, REG-2 balanced postings, REG-3 refund window, REG-5 second approver on large refunds, REG-6 orders match the ledger, REG-7 the audit trail is unbroken. Every refusal is itself audited.
- **A design review that teaches.** Describe a change in a sentence and get a verdict plus the reason and the safer alternative for each finding.

## Try it (about 3 minutes)

1. Press the five "Run" buttons in order and read the evidence panel after each.
2. Step 2 is the one to watch: REG-6 fails while the ledger is down and passes after the replay.
3. In step 5 change the text to "Add a retry budget metric" and review again; the verdict becomes ok.

## Technical details

- Python 3.11, FastAPI, pydantic, one container, in-memory state, about 128 MB.
- `pipeline.py`: services, queue, dead letters, ledger, reconciliation, hash-chained audit. `review.py`: the review rules. `api.py`: endpoints; a refused rule becomes HTTP 422 with `rule` and `message`.
- Endpoints: `GET /health`, `GET /api/state`, `POST /api/checkout` (header `Idempotency-Key`), `/api/refund`, `/api/flags`, `/api/deliver`, `/api/replay-dead`, `GET /api/evidence`, `/api/tamper`, `/api/review`, `/api/reset`.
- A production version would use SQS and a relational ledger with a unique constraint on the event id; the in-memory dedupe set stands in for that constraint.
- Run: `./run.sh setup && ./run.sh serve`. Tests: `./run.sh test`.
