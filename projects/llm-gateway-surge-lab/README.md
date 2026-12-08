# LLM gateway surge lab

One gateway carries all of a company's model traffic. Agent features arrive and token volume goes up
ten times while a vendor is down. What breaks first, what does it cost, and which change fixes it?

This lab simulates one hour of that gateway and lets a model propose the fix. The model never decides:
the proposal is run in the simulator, checked against safety rules, and only a passing change can be
approved by a person. All vendors, prices and limits are invented.

Live: https://llm-gateway-surge-lab.demo.tanglement.ai

## Try it (about three minutes)

1. Click **10x agent surge + vendor outage**. Rejected tokens, queue depth and per-class latency turn red.
2. Click **Ask the model**. Read the change it proposes and the verdict. A rejected change goes back to
   the model with the reasons, up to three attempts. The label says which model answered; if none did,
   the rule planner answers and says so.
3. Click **Use the rule planner**, then **Approve**. The change is logged and rendered as router config.
4. Click **Try a risky change by hand** and then **Approve**. It is refused, with reasons.
5. Type your own what-if in plain English.
6. Read the evaluation table, including the case the keyword parser misses.

## Run it

```bash
pip install -e ".[dev]"
uvicorn gwlab.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn gwlab.api:app   # with a model
python -m gwlab.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **Code decides, the model suggests.** A routing change can take a product down. A suggestion is
  cheap; the simulator and the guard rules are what make it safe to act on.
- **Works with no model at all.** Every model step has a deterministic path, so tests and the
  evaluation give the same numbers every run.
- **Cost is part of the verdict.** A fix that raises cost per answered token past a limit is blocked.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `catalog.py`: 6 vendors, 50 models, three tiers, each with price, latency and a tokens-per-minute limit.
- `sim.py`: a fluid-flow model in one-minute steps over three traffic classes: cache, routing
  (cheapest, fastest, headroom), vendor rate limits, fallback, bounded queueing, shedding, and cost
  by team. It models token volume, not individual requests, so it says nothing about per-request
  routing overhead.
- `planner.py`: prompt, retry with the rejection reasons, strict JSON parsing, range validation, and the guard (no turning off fallback,
  no moving agent traffic to a weaker tier, breaches must drop, cost per answered token at most 1.6x).
- `scenario.py`: plain English to a scenario; values are clamped and a vendor the text never named is dropped.
- `export.py`: LiteLLM-style YAML for the approved policy. It is illustrative and has not been loaded
  into a running proxy.
- Model calls go through the shared gateway in `projects/llm-gateway` (`LLM_GATEWAY_URL`).
- The evaluation scores the offline paths. It does not score the live model.
