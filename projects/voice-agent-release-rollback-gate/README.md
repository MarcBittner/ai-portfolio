# voice-agent-release-rollback-gate

![Voice agent release gate with automatic rollback](docs/screenshot.png)

A voice AI agent is released to a small share of calls first. This gate reads the stage report (latency, completion, handoff to a person, tool errors) and decides: promote to the next stage, hold, or roll back. A model proposes the decision; code recomputes it from the SLO limits and refuses any proposal that disagrees. Approving shows the Helm, Terraform and flag steps. Nothing is executed.

**Live:** https://voice-agent-release-rollback-gate.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Prompt update.** The first case is open. Press "Run it": latency is over its limit, so the gate says rollback and lists the steps. Press "Approve (simulated)" and read the audit table.
2. **Healthy canary.** The gate promotes 5% to 25%, one rung of the ladder.
3. **Too few calls.** The numbers look bad but 90 calls are too few; the only allowed answer is hold.
4. **Ask the model first.** The shared small model proposes; code checks it. A wrong or malformed answer is rejected with the reason and the deterministic answer is shown.
5. **Bad proposals.** Five hand-made wrong answers (promote through a breach, skip the ladder, invent a metric). Each is rejected.

## Why it is built this way

- The verdict is arithmetic, so code owns it. A model can write the reason but cannot override a breach.
- A stage with fewer than 400 calls cannot be judged either way; the gate refuses to roll back or promote on noise.
- Rollback is the cheap path (flag off, previous Helm revision, canary weight 0), so it is listed first and always available.

## Run it locally

```bash
cd projects/voice-agent-release-rollback-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **SLOs:** p95 turn latency at most 15% over baseline; completion rate at most 2 points under; handoff rate at most 3 points over; tool error rate at most 1 point over. Defined in `domain.py` as data.
- **Verifier:** decision enum, sample size, cited metrics exist, decision equals the recomputed one, cited breaches equal the real breaches, next stage follows the 1/5/25/50/100 ladder.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
