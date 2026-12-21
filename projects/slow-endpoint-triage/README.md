# slow-endpoint-triage

A reporting endpoint that is too slow, fixed in measured steps, with a payout call that stays correct when the caller retries. It is a small, ordinary web service: Python, FastAPI and SQLite, no AI, no framework tricks. The point is how the work is done: measure first, change one thing, measure again, and keep the business rules independent of the database.

**Live:** https://slow-endpoint-triage-demo.tanglement.dev. All partners, events and amounts are synthetic.

## Try this (about 3 minutes)

1. **Find the slow part.** Press the three stage buttons in order. Stage 1 asks the database one question per partner with no index. Stage 2 adds one index and keeps the same code. Stage 3 asks one grouped question. Time and query count are measured on the server for each call, and the totals are identical in every row.
2. **Pick the data structure.** Press the linear scan, then the sorted lookup. Both find the commission rate window for 30,000 events. Compare time and the number of comparisons.
3. **Make the payout safe to retry.** Send the payout: the gateway fails twice, the service retries with backoff and succeeds. Send the same request again: the stored result comes back and money does not move twice. The third button shows a payout that never succeeds ending in a dead-letter list instead of being lost.
4. **Keep the architecture changeable.** One button runs the same report logic against the SQLite store and a plain in-memory store and checks that the totals match.

## Why it is built this way

- **Measure, then change one thing.** Stage 2 isolates the index; stage 3 isolates the round trips. A fix with no before-and-after number is a guess.
- **Query count is tested, time is shown.** Tests assert 121 queries versus 1, which never flakes. Milliseconds depend on the machine, so they are displayed, not asserted.
- **Idempotency key on the write.** The result of a payout is stored under the caller's key before the response, so a retry after a timeout cannot pay twice. Failed attempts back off and, after the limit, land in a dead-letter list that a later retry can still complete.
- **Rules depend on a port.** `report.py`, `rates.py` and `payouts.py` know a small `PartnerStore` interface, not SQLite. A second adapter (`memory.py`) passes the same tests.

## Technical details

- Python 3.11, FastAPI, SQLite in memory seeded from a fixed random seed (120 partners, 30,000 events, 6 rate windows per partner).
- `GET /api/report/{naive|indexed|single}`, `GET /api/rates/{scan|bisect}`, `POST /api/payouts` (header `Idempotency-Key`), `POST /api/payouts/reset`, `GET /api/architecture`, `GET /health`.
- Backoff delays are recorded in the log but not actually waited, so the demo stays fast. The gateway is simulated.
- Run locally: `./run.sh setup && ./run.sh serve`, tests with `./run.sh test`, lint with `./run.sh lint`.
