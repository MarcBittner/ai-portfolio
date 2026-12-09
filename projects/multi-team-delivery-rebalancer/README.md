# Multi-team delivery rebalancer

Three engineering teams owe a quarter of milestones. Their capacity, a cross-team API dependency and the QA window decide whether the release date holds. This tool finds what breaks, a model proposes how to rebalance people and scope, and code checks the arithmetic before a director approves. Teams and numbers are invented.

Live: https://multi-team-delivery-rebalancer.demo.tanglement.ai

## Try it (about three minutes)

1. Click **Overloaded API team, late dependency**. The platform team is over capacity, the API lands two weeks after Integrations needs it, and QA is a week short.
2. Click **Ask the model**. The label names the model and tier. A plan that lends more than a team has, cuts a team that has buffer, or leaves the dependency late is blocked with the reasons and retried once. If no model answers the rule planner does and says so.
3. Click **Use the rule planner**, read the before and after loads, then **Approve** to get the quarter plan.
4. Click **Try a risky change by hand** (lends 30 weeks, cuts 20, pulls QA in 5 weeks): refused.
5. Open **Everything fits**: nothing to change.
6. Click **Run evaluation**.

## Run it

```bash
pip install -e ".[dev]"
uvicorn rebalance.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn rebalance.api:app   # with a model
python -m rebalance.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **Capacity and dates are arithmetic, not judgement.** Loads, buffers and the dependency slip are computed; the model only chooses where to move work.
- **Moves are bounded.** A lender must stay under 90% loaded, a scope cut is at most 30% of a team's work and only from a team without buffer, QA can start at most 2 weeks early.
- **The dependency rule is a stated assumption:** every 2 engineer-weeks cut from the platform team pulls its milestone one week earlier.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: per-team load and buffer, dependency slip, QA window, the move guard, a greedy rule planner and the plan renderer.
- Units are engineer-weeks over a 13-week quarter; this is a planning model, not a scheduler.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
