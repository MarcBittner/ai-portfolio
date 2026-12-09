# cloud-error-budget-release-desk

![Cloud service error budget release desk](docs/screenshot.png)

A cloud platform team turns reliability into a release decision. This page takes one multi-tenant service's SLO and a month of incidents, planned maintenance included. A model proposes the error budget, how much the unplanned downtime consumed, what remains and whether releases ship, slow down or freeze. Code recomputes the budget in seconds from the SLO and the window, excludes planned maintenance, applies the posture policy, and rejects any proposal that disagrees. Setting the posture is simulated.

**Live:** https://cloud-error-budget-release-desk.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Document API.** Press "Run it": the 30-minute database upgrade is planned and excluded; three unplanned outages (45 minutes) exceed the 43-minute budget: freeze.
2. **Signing service.** A tighter target and two outages: the budget is spent, freeze.
3. **Search index.** One short incident against a loose target: ship.
4. **Only maintenance.** Nothing unplanned, so no change.
5. **Bad proposals.** Five wrong postures (maintenance counted, wrong budget, ship on a spent budget, slow when frozen, freeze on a quiet month). Each is rejected with the reason.

## Why it is built this way

- An error budget turns reliability and delivery speed into one number that engineering, product and leadership can all read.
- The posture is policy, so code decides it; the model supplies the explanation and the next steps.
- Every plan step ties a platform action (alert, flag, postmortem) to the budget it protects.

## Run it locally

```bash
cd projects/cloud-error-budget-release-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Budget:** days x 86400 x (1,000,000 - SLO ppm) / 1,000,000 seconds, rounded down.
- **Posture:** freeze if consumed >= budget; slow if 50 percent or less remains; otherwise ship.
- **Verifier:** budget, consumed seconds, remaining percent and action equal the recomputed values.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
