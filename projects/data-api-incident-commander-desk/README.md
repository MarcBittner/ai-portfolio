# data-api-incident-commander-desk

A developer-facing REST API sits in front of customers' own Postgres databases. When it breaks, the first ten minutes decide how much damage is done: how bad is it, what do we do first, how often do we tell customers, who do we page. This page takes the few signals an on-call engineer has at that point (affected path, 5xx rate, customers affected, last deploy, share of errors from one tenant) and produces an incident plan. A model proposes severity, first action, update cadence and the page list; code re-derives all four from written incident rules and rejects a proposal that downgrades an outage, mispages, or investigates before rolling back a fresh deploy. Opening the incident is simulated.

**Live:** https://data-api-incident-commander-desk.demo.tanglement.ai · all signals are made up.

## Try this (about three minutes)

1. **Token validation fails after a deploy.** Press "Run it": sev1, roll back first (the deploy was 12 minutes ago), update every 15 minutes, page the auth on-call, the incident commander and the comms lead. Press "Open the incident (simulated)".
2. **One tenant is hammering the API.** Sev2 and the first action is to rate-limit that tenant, not the whole API.
3. **Schema cache refresh is slow.** Sev3, one on-call, an update every two hours.
4. **A low error rate across many customers.** Sev2 because 55 customers are affected, even though the rate is low.
5. **Bad proposals.** Five wrong plans (an auth outage called sev2, investigating before the rollback, the wrong on-call, throttling everyone for one tenant, a two-hour cadence on a sev2). Each is rejected with the reason.

## Why it is built this way

- Severity, first action and cadence are agreed in advance so the incident commander is not negotiating them at 3 a.m. The rules are plain code, so they can be reviewed and changed like any other change.
- The model writes the plan; it never decides it. A plausible wrong severity is caught by the same check that catches a typo.
- The plan always ends in a blameless review with owners and dates, and opens a support-request queue for affected customers against the response SLO.

## Run it locally

```bash
cd projects/data-api-incident-commander-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): sev1 = auth path at 5% 5xx or more, or 100+ customers at 5%; sev2 = 2% or more, or 20+ customers; else sev3. Rollback when the last deploy was within 30 minutes; else rate-limit a tenant causing 80% or more of errors; else scale and investigate. Cadence 15/30/120 minutes.
- **Verifier:** severity, first action, cadence and the page list all equal the re-derived values.
- **Shared model:** the plan comes from the shared gateway; the UI labels the tier that answered, and falls back to the rule-derived plan when the reply is unusable.
