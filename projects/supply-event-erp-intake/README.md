# Supply event to ERP intake

[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![Live demo](https://img.shields.io/badge/Live%20demo-open-2ea44f)](https://supply-event-erp-intake-demo.tanglement.ai)

A hospital supply room reports what it uses and restocks. Those events have to reach the hospital's ERP exactly once, even when they arrive twice, late, out of order or half-filled, and even when the ERP is down.

**Live demo:** https://supply-event-erp-intake-demo.tanglement.ai (all data is made up)

## What it does

| Step | What happens |
|---|---|
| 1. Check the contract | Each event is checked against a versioned schema. A bad one is held, not dropped, and says which field is wrong. |
| 2. Put it in order | Events are numbered per item and room. Seq 3 waits until seq 2 arrives. |
| 3. Post once | The event id is the idempotency key, so the ERP sees one transaction per event however often it is sent or retried. |
| 4. Retry | A failed post is retried with the same key. After 5 failures the event goes to a dead-letter list for an operator to replay. |
| 5. Show it | The dashboard counts events by state, names the failure reasons, compares the events with the ERP, and every event has a step-by-step trace. |

Callers sign in as a service and get a signed token with scopes. The supply-room service can write events, the analytics service can only read, and only the ops console can switch the ERP off or replay events.

## Try the live demo

1. **Send event 1.** It goes to the ERP and the dashboard shows one transaction.
2. **Send it again.** Same id: the answer says duplicate and the ERP still has one transaction.
3. **Same id, other quantity.** Rejected with 409, because one id cannot mean two things.
4. **Send seq 3 before seq 2.** It waits. **Send seq 2** and both post, in order.
5. **Send incomplete event**, with no location. It is held with the field named. **Fix the location** completes it and posts it.
6. **ERP down**, **Send event**, **Run retry pass** a few times: attempts climb, the failure reason is on the dashboard. **ERP back**, **Run retry pass**: it posts once.
7. **Lose next ERP reply**, send an event. The ERP saved it but never answered, so the dashboard shows events and ERP out of step. **Run retry pass** resends with the same key; the ERP does not post it twice, and the two match again.
8. **Send as read-only analytics**. Refused with 403.

Click any event row to see its trace.

## Why it is built this way

- The event id is the only thing that decides "same transaction". Retries and replays reuse it, so recovery is always safe.
- A lost reply is the case that creates duplicates in practice: the sender cannot tell "not saved" from "saved, no answer". The ERP here deduplicates on the key, and the dashboard counts duplicates so a regression shows.
- Held events are kept with their reason instead of being rejected, so support can correct and release them.
- The contract is served at `/contract` as JSON Schema so another team can generate clients from it.

## Technical details

- Python 3.11, FastAPI, Pydantic 2. State is in memory and the ERP is simulated (`erp.py`); there is no database to run.
- `contract.py` event schema and validation; `pipeline.py` ordering, posting, retry, dead letter, trace and dashboard; `auth.py` HS256 service tokens with scopes (`events:write`, `events:read`, `ops:admin`), standing in for an OIDC identity provider; `api.py` routes.
- Demo client secrets are public on purpose (`GET /auth/clients`) so the sign-in can be tried.
- Tests: `pytest` in `tests/test_flow.py` cover duplicates, id clash, out-of-order release, incomplete events, reused seq, outage retry, lost reply, dead letter and replay, trace, scopes, token tamper and expiry.
- Run: `pip install -e .[dev] && pytest`, then `uvicorn sei.api:app` (set `PYTHONPATH=src`).
- Endpoints: `POST /auth/token`, `POST /v1/events`, `PATCH /v1/events/{id}`, `GET /v1/events`, `GET /v1/events/{id}/trace`, `GET /v1/dashboard`, `POST /v1/ops/{retry,erp,reset}`, `POST /v1/ops/replay/{id}`, `GET /health`.
