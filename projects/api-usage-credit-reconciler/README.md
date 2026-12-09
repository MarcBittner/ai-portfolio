# api-usage-credit-reconciler

![API usage and credit reconciler](docs/screenshot.png)

A metered API turns requests into credits, and customers dispute the bill. This page reconciles one account's usage window against what the billing job charged. A model proposes which events are retried duplicates, which are failed requests that should not be billed, the expected total and the credit-back amount. Code recomputes all of it from the rate card (with the price in force at each event's time), the idempotency keys and the status codes, in integer micro-credits, and rejects any proposal that disagrees. Posting the credit memo is simulated.

**Live:** https://api-usage-credit-reconciler.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Client retries billed twice.** Press "Run it": two later events reuse an idempotency key and are charged again; the memo is the difference between the billed and the recomputed total.
2. **GPU timeouts billed.** Two requests returned 503 and were charged anyway.
3. **New rate on old usage.** The price rose at timestamp 100 but the whole window was billed at the new price.
4. **Everything matches.** No memo is proposed.
5. **Bad proposals.** Five wrong reconciliations (off by one micro-credit, the wrong event flagged, failures billed, the latest rate, an invented event id). Each is rejected with the reason.

## Why it is built this way

- Billing is integer arithmetic with a defined rounding rule, so it is computed by code and only explained by the model.
- The three causes shown are the usual ones: a retry without an idempotency key, a failure that still reached the meter, and a price change applied retroactively.
- Each memo names the platform fix that stops the next one (unique constraint, ingestion filter, replay test).

## Run it locally

```bash
cd projects/api-usage-credit-reconciler
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Cost:** round-half-up(units x rate at the event timestamp / 1000) micro-credits per event; the rate card has effective-dated prices.
- **Rules:** the first event per idempotency key counts, later ones are duplicates; first-seen events with status 5xx cost nothing; adjustment is billed minus expected.
- **Verifier:** referenced ids exist, duplicate and non-billable lists, expected total and adjustment each equal the recomputed value.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
