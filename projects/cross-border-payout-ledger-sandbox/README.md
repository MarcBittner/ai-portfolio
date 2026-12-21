# cross-border-payout-ledger-sandbox

A small payments backend you can poke at: quote a cross-border payment in AED, EUR, USD or SGD, pay it out through a REST API that is safe to retry, break the banking partner on purpose, and check that the ledger still balances and the daily reconciliation still agrees.

**Live:** https://cross-border-payout-ledger-sandbox-demo.tanglement.ai  (fictional money, in-memory state)

## Try this (about 3 minutes)

1. **Quote.** AED to EUR, 10000.00. Rate, fee and the amount the supplier receives are fixed for 60 seconds.
2. **Pay out.** Partner behaviour `ok`, the pre-filled key, press *POST /v1/payouts*. Press *Send the same request again*: same payout id, header `Idempotent-Replay: true`, no second payment. Press *Same key, different body*: a 422, because a key may not be reused for another request.
3. **Break the partner.** Pick `timeout_then_ok` (the bank accepted the payment, then timed out: the retry carries the same reference, so it pays once), `partial_fill` (60% paid on the primary route, the rest on the secondary), `primary_outage` (fail over), `total_outage` (the payout fails and the hold is reversed).
4. **Ledger.** *Show ledger*: every transaction balances per currency and the trial balance is 0 for AED, EUR, USD and SGD. *Reverse* posts a reversing transaction; nothing is edited.
5. **Webhooks.** Set the receiver to "down for two attempts", run a payout, show deliveries: 503, 503, then 200 on the third attempt, and the receiver processes each event once. "Stale secret" ends in a dead letter with 401s.
6. **Reconcile.** Run the day against the partner statements: no breaks. Then the statement that is 1.00 short: one break, with the difference. Run it again: same result, no duplicate break.

## Why it is built this way

- **Money is integers.** Amounts are minor units, never floats on the ledger; a transaction that does not balance in each currency is refused.
- **The ledger only appends.** A correction is a reversing transaction that points at the original.
- **Retries are safe because every step has a stable reference.** The payout carries one reference per route, so a retry after a timeout cannot pay twice. The API key is stored with a fingerprint of the request.
- **Failure paths are the product.** Timeouts, partial fills, one partner down and both down each end in a defined state.
- **The clock is simulated**, so retry timelines (0 s, 60 s, 6 min, 36 min) are instant and reproducible.

## Run locally

```bash
cd projects/cross-border-payout-ledger-sandbox
pip install -e '.[dev]' && pytest -q
PYTHONPATH=src uvicorn payout_ledger.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page with no build step. Container listens on `$PORT`, `GET /health`, no disk writes, a few MB of memory.
- API: `POST /v1/quotes`, `POST /v1/payouts` (required `Idempotency-Key`), `GET /v1/payouts/{id}`, `GET /v1/ledger`, `POST /v1/ledger/reverse/{txn}`, `GET /v1/webhooks`, `POST /v1/webhooks/receiver`, `POST /v1/reconciliation`, `POST /v1/sandbox/reset`. The `Api-Version` header selects the response shape (`2026-11-01` returns `amount_paid`; `2026-12-01` returns `paid_minor` and `target_minor`).
- `ledger.py`: signed integer entries per (account, currency); `post` checks the per-currency sum is zero; `reverse` is idempotent.
- `partners.py`: each bank behind an adapter with one `pay(reference, amount)` method; paid amounts are keyed by reference. Scenarios are modes of the same adapter, the way a real partner change is a config change.
- `webhooks.py`: `t=<ts>,v1=<hmac-sha256 of "ts.body">`, 300 s tolerance, constant-time compare, four attempts with backoff, receiver dedupes by event id.
- `service.py`: quote, hold, route loop (3 attempts per route, failover), settlement, refund of the unfilled share, reconciliation keyed by day.
- Live card rates are not used: the rate table is fixed and the USDC leg is a label on the route, not a chain call.
