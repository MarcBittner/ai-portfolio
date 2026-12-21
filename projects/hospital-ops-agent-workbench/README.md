# hospital-ops-agent-workbench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A workbench for building and tuning an AI operations assistant inside a hospital. Staff send a plain-language request about a discharge that is stuck, a new referral, or an unused operating-room block. The assistant picks a workflow, runs it step by step against the hospital's systems, and either finishes the job or hands it to a person with the reason. The page also shows how the assistant is tested, compared and monitored after it goes live.

**Live:** https://hospital-ops-agent-workbench.demo.tanglement.ai. Every patient, bed and slot is made up.

## Try this (about three minutes)

1. Press **C1** ("medically cleared but nothing is arranged"). The assistant finds the patient, confirms clearance and payer authorization, holds a skilled-nursing bed, notices no ride is booked and requests a wheelchair van. Read the step table.
2. Press **C3** (payer has not answered) and **C5** (referral denied by the payer): it stops and escalates, saying why. Press **C10** (cafeteria menu): it falls back instead of guessing.
3. Switch rules to **v1 (first release)** and press **C8** ("send P-104 over to the heart clinic") or **C11**: the first release does not know these phrasings and falls back.
4. Press **Run regression**: v1 against the tuned v2 rules on 12 labelled requests (v1 gets 10, v2 all 12), with what v2 fixed and any regression.
5. Press **Refresh** under Monitoring to see which requests fell back, which is where the next round of tuning starts. **Show document** prints the conversation logic generated from the workflow definitions.

## Why it is built this way

- **Workflows are data.** Each use case is a small state graph: a tool per state, an edge for success and one for failure. The engine only walks the graph, and a validator rejects unknown tools or edges to nowhere.
- **Tools are typed and narrow.** Census lookup, authorization check, bed hold, ride, clinic slot, OR block. Code decides; nothing the model says changes a booking.
- **The model words, the code decides.** One summary sentence may come from a model through a shared gateway; it is dropped for the code's own text if it contains a number that is not in the steps. The page says which one you are reading.
- **Breakdowns are visible.** Unmatched requests go to fallback and show up in monitoring; failures escalate with a reason; a step limit stops loops.
- **Tuning is measured.** Rule changes are compared against labelled requests (intent, outcome, wrong fallbacks, regressions) before they ship.

## Run it

```bash
pip install -e ".[dev]"
uvicorn opsbench.api:app --port 8080
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn opsbench.api:app --port 8080
pytest
```

## Technical details

FastAPI and Pydantic, single page UI, no database (monitoring is an in-memory ring of 200 runs). `engine.py` holds tools, workflow graphs, keyword rules per version and the walker; `evaluate.py` the A/B; `llm.py` one non-raising call to the gateway with labelled tiers. Container: Python 3.11 slim, non-root, `GET /health`, `$PORT`.
