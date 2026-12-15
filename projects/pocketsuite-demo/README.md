# pocketsuite-demo

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Deposit to payout for a solo pro, with money that never double-posts. A mobile dog groomer takes a 25% deposit at booking, a cancellation fee applies inside 24 hours, and a payout is held or released by a score you can read. Python and FastAPI; synthetic data with invented names and prices.

## Try this

1. **Booking and deposit.** Book a groom, pick the new appointment and press Double-tap Pay. Both taps return the same payment id: one charge, one ledger entry. Press "Tap again with a new key": refused, still one charge. Then cancel appointment 41 (23.5 hours out): the deposit is kept as the fee. Cancel 42 (25.5 hours out): refunded.
2. **Webhook chaos.** Send "Refund before charge", "Dispute before charge" and "Duplicate x3". Each event is signed and logged; early ones are parked and applied after the charge, duplicates change nothing, the trial balance stays balanced. Reconciliation shows one gap: a charge on the processor statement whose webhook never arrived. Press Repair: an adjusting entry cites the statement line, no row is edited. Deliver the late webhook afterwards and nothing changes.
3. **Risk and payout.** Two pros side by side. Mara scores 45 (disputes, refunds, a young account) and releases. Teodoro scores 55 because seven charges landed in a morning against two a day underwritten: held, with the reasons and a plain-English note. Run payout twice for Mara and only one payout posts. The what-if boxes re-score with other inputs; the same inputs always give the same score. The reminder job texts tomorrow's appointments once; the second run shows suppressed duplicates.

## Design

- Integer cents, double-entry ledger (`journal`, `journal_lines`), balanced at post time, update and delete blocked by triggers. Corrections are new rows.
- `Idempotency-Key` on Pay: the first response is stored and replayed; the same key with another appointment is a 422; a new key for an already-paid appointment is a 409.
- Webhooks: HMAC-signed body, event id dedupe, an order guard (refund or dispute before the charge is parked and replayed after it), amount check.
- Reconciliation compares the ledger to a simulated processor statement leg by leg and repairs with `adjustment` entries.
- Risk: velocity, dispute ratio, refund rate and account age score in tiers; `HOLD_AT = 50` decides. The note writer is a template here; a model may reword the note and has no path to change the decision (tested).
- SQLite in memory stands in for Postgres (the SQL is portable). Reset with the button or `POST /api/reset`. Nothing is sent anywhere; the webhook key in `engine.py` is a published demo constant.

## Why this fits pocketsuite

PocketSuite's pros collect deposits, enforce cancellation policies and get paid out, and the lead generalist role owns the payments edge: Stripe integration, fraud scoring, merchant underwriting and real-time messaging, behind a Python API. This demo is that edge in miniature: the failure modes that cost a solo pro real money (a double-tap, a replayed or reordered webhook, a missing charge, an unexplained held payout) and the controls that stop them. Built from earlier work on idempotent ledgers, outbox and reconciliation patterns, ported to Python and a Postgres-shaped schema.

## Run

```
pip install -e ".[dev]"
uvicorn pocketsuite_demo.api:app --port 8080     # UI at /, health at /health
pytest -q
```
