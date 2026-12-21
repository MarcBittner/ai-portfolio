# payout-ledger-event-service

A small back end for trader payouts, in TypeScript on Node with PostgreSQL. It shows the parts that decide whether money moves correctly: an onboarding gate, one ledger entry pair per payout, safe behaviour when requests arrive at the same instant, delivery to a payment gateway that survives outages, and the metrics an on-call engineer would watch.

**Live:** https://payout-ledger-event-service.demo.tanglement.ai (made-up data, no sign-in; everything runs in memory).

## Try it in three minutes

1. **Onboarding.** Casey is still applying. Request a payout: refused. Advance onboarding twice, request again: now refused only for lack of balance.
2. **Same request twice.** Avery asks for $200 twice with one Idempotency-Key. The second answer is the first payout (`idempotent-replay: true`) and the ledger shows one pair of lines.
3. **Ten requests at once.** Blake holds $50 and ten $20 payouts arrive together. The safe path accepts two and stops. The naive path (check, then write) accepts all ten and overdraws the account.
4. **Outage.** Take the gateway down and dispatch. Retries back off (10 s, 20 s) and the payout is dead-lettered on the third failure. Bring the gateway back, replay, and it is paid once. Then lose one acknowledgement: the gateway sees the payout twice and pays it once.
5. **Metrics and checks.** Delivery success ratio against a 99% target, burn rate, outbox depth, a trace of every event, and four invariants over the ledger and the gateway.

## Why it is built this way

- The ledger is double entry and append only. A payout is two lines (trader, clearing) written in the same transaction as the payout row and its outbox row, so there is no state where money moved but no event exists.
- Idempotency is a unique key on (account, Idempotency-Key). The same key with a different amount is refused.
- The balance check and the write share one transaction. The naive path is kept in the demo on purpose so the race is visible rather than claimed.
- Delivery is at least once and the gateway call is keyed by payout id, so a redelivery after a lost acknowledgement does not pay twice.
- Failures are visible: every state change is a trace line, and the burn rate shows how fast the delivery error budget is being used.

## Run it

```bash
cd projects/payout-ledger-event-service
npm ci
npm test
npm start    # http://127.0.0.1:8080
```

## Technical details

- **Runtime.** Node 22 running TypeScript directly, no framework; `GET /health`. PostgreSQL is PGlite (in-process), so the demo needs no database server. The page is plain HTML and JavaScript; a React front end would call the same JSON routes.
- **Schema.** `src/db.ts`: accounts with a status check constraint, entries unique on (account, ref), payouts unique on (account_id, idem_key), outbox with a state check.
- **Dispatcher.** `src/service.ts` uses a logical clock so backoff (`2^attempt * 5` s) and the three-attempt dead letter can be shown in seconds. A production version would use SQS or a poller with `FOR UPDATE SKIP LOCKED`.
- **Race.** PGlite serialises transactions, which stands in for a row lock on the account; with a real pool the same code would `SELECT ... FOR UPDATE` the account row first.
- **Routes.** `/api/accounts`, `/api/payouts`, `/api/race`, `/api/gateway`, `/api/dispatch`, `/api/tick`, `/api/replay-dead`, `/api/outbox`, `/api/metrics`, `/api/trace`, `/api/checks`.
- **Tests.** `test/app.test.ts` covers the onboarding gate, idempotent replay and key reuse, safe vs naive race, outage with replay, and the lost acknowledgement.
- **Not covered.** Authentication, real KYC, real gateway, daily-limit accumulation across payouts (only a per-request cap).
