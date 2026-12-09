# ai-tooling-roi-review

![AI tooling ROI review](docs/screenshot.png)

Leading an engineering org through AI adoption means measuring where coding agents earn their keep and retiring the rest. This page reviews one quarter of measurements per workflow: cycle time, escaped defects and AI cost per change, each against a baseline. A model proposes keep, trial or retire for each workflow. Code recomputes the percent changes and applies the stated rule, and rejects any proposal that disagrees. Publishing the decision is simulated.

**Live:** https://ai-tooling-roi-review.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Quarterly review, five workflows.** Press "Run it": agent-written migrations are faster but raised escaped defects, and ticket-to-PR drafts cost $55 a change, so both are retired.
2. **Pricing pipeline team.** One workflow is a clear keep; the other gained too little and stays on trial.
3. **Only clear wins.** Nothing to change.
4. **Bad proposals.** Five wrong decisions (defects ignored, cost ignored, a wrong percent, a missing workflow, a small gain kept). Each is rejected with the reason.

## Why it is built this way

- The rule is written down and applied the same way to every workflow, so an engineer can argue with the rule instead of the verdict.
- Speed alone is never enough: defects and cost are checked first.
- The output is a short written update, which fits a remote, async team.

## Run it locally

```bash
cd projects/ai-tooling-roi-review
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rule:** retire if escaped defects rose more than 10 percent or cost per change exceeds $40; keep if cycle time fell 15 percent or more; else trial.
- **Arithmetic:** integer percent, rounded toward minus infinity ((after - before) * 100 / before).
- **Verifier:** all workflows covered, cycle-time changes and each decision equal the recomputed values.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
