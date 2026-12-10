# borrower-assistant-handoff-lab

One assistant for a borrower, with separate agents for the loan application, payments and hardship behind it. This demo is about the handoff between them: what the next agent is told, what it must never be told, and the tests that decide whether a design is safe to ship.

**Live:** https://borrower-assistant-handoff-lab.demo.tanglement.ai · all data is made up.

![A conversation that moves between agents, with the context each agent was given](docs/screenshot.png)

## Try this (about three minutes)

1. Press **Job loss, then move my date**. The borrower verifies once, mentions a layoff, asks about the application, then asks to move a payment. The hardship agent already knows both facts. The right-hand column shows exactly what it was given.
2. Switch to **Isolated agents**. Same conversation: the borrower is asked to verify again.
3. Press **Borrower types an SSN**, then switch to **Pass the whole transcript**. The number reaches the payments agent. With the typed contract it is removed first.
4. Press **Balance changes mid-chat** under **Rolling summary**. It quotes the old balance. The typed contract re-reads it.
5. Press **Payment system down**. The assistant says it cannot see the balance and offers a person. It does not guess.
6. Press **Compare all four**. Only one design passes. **Run go / no-go** shows the release checks, the failure-mode map and the one case the passing design still gets wrong.
7. **Download the contract** is what the team taking this to production would receive: golden conversations, thresholds, the fields each agent may read, failure modes and benchmarks.

## Why it is built this way

- **Each agent declares what it reads.** Context is a few typed fields, not a transcript. That keeps private data out and keeps prompts small.
- **Money figures are never remembered.** They are read from the system of record when used.
- **Code decides, a model may only route.** Verification, actions and every figure are plain code. A model's proposal outside the four agents is ignored.
- **The handoff is a test suite, not a prototype.** The code here is disposable. The golden set, limits and failure map are what carry over.
- **Misses are shown.** An indirect message ("money has been really tight lately") goes to a person instead of the hardship agent. That fails one case, safely. Tick *route my typed message with a model* and try it; the page says which model answered.

## Run it locally

```bash
pip install -e '.[dev]'
uvicorn handofflab.api:app --app-dir src --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to enable the model router. Without it the rules route everything.

## Technical details

| Part | File |
|---|---|
| Routing, redaction, injection guard, per-design context packets, agent actions | `src/handofflab/core.py` |
| Golden conversations, checks, failure modes, ship thresholds, contract export | `src/handofflab/evals.py` |
| Optional model router with validation and fallback | `src/handofflab/llm.py` |
| API (stateless: the page sends the conversation, the server replays it) | `src/handofflab/api.py` |

Release thresholds: at least 90% of golden cases, no privacy or wrong-figure failure, p95 per turn at most 2000 ms, model cost per conversation at most $0.009. Latency and cost are modelled from the size of each context packet with fixed constants in `core.py`; they compare designs and are not measurements of a model.

Redaction and the injection guard are small pattern lists, enough to show where they sit, not a complete filter. FastAPI, one container, no database.
