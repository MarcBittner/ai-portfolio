# Payment and scheduling replay desk

A medical practice platform takes bookings, cancellations, copays and refunds as events. They arrive twice, out of order, and sometimes in a new shape because a payment processor changed its API. This demo shows how to keep every practice's books equal to the money that really moved, and how to repair them safely when they drift.

**Live demo:** https://practice-event-replay-desk.demo.tanglement.ai (all data is made up, no sign-in)

![The replay desk comparing a naive and a safe consumer](docs/screenshot.png)

## Try it in three minutes

1. **Compare two consumers.** The page opens with one morning at a three-office dental group, processed twice. The naive consumer double-posts retried payments, loses a refund that arrived early, and posts the new payload shape as $0 without an error. The safe consumer sets aside what it cannot read.
2. **Read the dead letters.** Press *Ask the model how to read it*. The model proposes which field holds the amount. Code runs that proposal against the booked copays and accepts or rejects it. *Try a wrong mapping* shows a rejection: dollars read as cents.
3. **Replay.** An accepted mapping produces a change plan: business impact, validation, rollout order, rollback, the test to add and the tradeoff. Approve it. The books match, and a second replay changes nothing.
4. **Eval.** Eight labelled mappings and three properties of the pipeline, run with no model.

One visit was charged after it was cancelled. The books agree with the processor, so no replay can fix it: it is listed for a person to decide.

## Why it is built this way

- **The model proposes, code decides.** A wrong field mapping posts wrong money, so a proposal is only used if it matches data the model never saw.
- **Replay has to be boring.** Every posting is keyed by payment reference, so running the same events again is harmless. That is what makes a rollback and a retry safe.
- **Late is better than wrong.** An unreadable event goes to a dead-letter queue and counts against the on-time target. It is never guessed at.
- **Service levels in the terms the business uses.** Wrong ledger lines and dollars mis-stated sit beside the latency target.

## Run it

```
pip install -e .[dev]
uvicorn practicedesk.api:app --app-dir src --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to use a model. Without it the page says the mapping came from fixed rules.

## Technical details

| Part | How |
|---|---|
| Duplicate delivery | Dedupe on event id |
| Retry under a new event id | Second key: (event type, payment reference) |
| Out-of-order events | Per-appointment sequence number; early events are held, then released |
| Unreadable payload | Dead-lettered; the appointment's sequence does not advance past it |
| Mapping check | Closed grammar (dot path, multiply 1 or 100), then compared with the booked copay on every dead letter |
| Reconciliation | Net ledger balance per appointment against the processor's settlement file |
| Model | Shared gateway; the tier that answered is shown, and a rejected or missing answer falls back to fixed rules, labelled |

Code: `src/practicedesk/` (`day.py` synthetic events, `pipeline.py` consumers and reconciliation, `mapping.py` proposal and check, `plan.py` change plan, `evaluate.py` eval, `api.py` FastAPI).

Limits: state is rebuilt in memory on each request; there is no real broker or database. In production the same keys would be unique constraints in Postgres and the events would come from Kafka or Pub/Sub, partitioned by appointment so order holds within one partition.
