# pe-portfolio-ai-opportunity-ranker

![Portfolio company AI opportunity ranker](docs/screenshot.png)

An applied AI practice for private equity firms starts by choosing the first thing to build in a portfolio company. This page ranks candidate processes from discovery sessions with finance and operations: hours per month, a loaded rate, how much is automatable and the build cost. A model proposes which opportunities are gated (data not ready, or security review still open) and the payback order. Code recomputes annual savings and payback in whole dollars and months, and rejects any proposal that disagrees. Sharing the shortlist is simulated.

**Live:** https://pe-portfolio-ai-opportunity-ranker.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Distribution company.** Press "Run it": the forecast waits on data, the quote assistant on a security review, and the other three are ranked by payback.
2. **Services company.** All three pass the gates and are ranked.
3. **Nothing ready yet.** No build is proposed; the first step is data readiness.
4. **Bad proposals.** Five wrong shortlists (a gated item ranked, ordered by savings, the automatable share ignored, payback rounded down, an invented process). Each is rejected with the reason.

## Why it is built this way

- A shortlist the client's finance team can recompute on a napkin is trusted; one it cannot is not.
- Security and data readiness are gates, not scores, so an exciting idea cannot jump the queue.
- The plan names an owner, a measure agreed up front and what the client team keeps afterwards.

## Run it locally

```bash
cd projects/pe-portfolio-ai-opportunity-ranker
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Savings:** hours x 12 x rate x automatable percent / 100, rounded down, in dollars a year.
- **Payback:** build cost x 12 / annual savings, rounded up, in months; ties break on higher savings.
- **Verifier:** ids exist, the gated set, the order and the first-ranked savings and payback equal the recomputed values.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
