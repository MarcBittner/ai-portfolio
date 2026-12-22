# slow-endpoint-triage

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://slow-endpoint-triage-demo.tanglement.dev

![the same report timed at three stages of a fix](docs/screenshot.png)

A partner commission report has become too slow, and the payment step that follows it must never pay twice. This demo fixes the report one measured step at a time and shows a payment that survives failures. All partners, events and amounts are invented.

## Try it
1. Press **Stage 1: query per partner, no index**, **Stage 2: add the index** and **Stage 3: one grouped query**. Time and query count fall; the grand total stays the same.
2. Press **Linear scan**, then **Sorted lookup (bisect)**. The same commission total takes far fewer comparisons.
3. Press **Reset ledger**, **Send payout (gateway fails twice, then works)**, then **Send the same request again**. Money moves once and the stored result comes back.
4. Press **Send a payout the gateway never accepts**. After four tries it lands in a dead-letter list instead of being lost.
5. Press **Compare SQLite store and in-memory store**. The totals match.

## Why it is built this way
- **Measure, then change one thing,** so each gain has a known cause.
- **Tests assert query counts, not milliseconds,** because counts do not depend on the machine.
- **The payment result is stored under the caller's key,** so a retry after a timeout cannot pay twice.
- **Business rules depend on a small storage interface, not on SQL,** so the database can be swapped.

## Technical details
- Python 3.11, FastAPI, SQLite in memory, seeded with 120 partners and 30,000 events from a fixed seed.
- `report.py`, `rates.py` and `payouts.py` hold the rules; `store.py` (SQLite) and `memory.py` (lists) implement the storage interface; `api.py` is HTTP only.
- Tests cover the three stages, both lookups, payment retries and both stores.
- Not included: a real payment gateway (it is simulated), sign-in, a database that keeps data.

```sh
docker build -t slow-endpoint-triage . && docker run -p 8080:8080 slow-endpoint-triage
```
