# Team SLO rollout planner

One reliability standard has to reach many engineering teams that run differently. Given a team's database, dependencies, alerting and on-call load, this planner works out what availability target the stack can honestly support, the burn-rate alert that matches the SLO window, and which rollout wave the team belongs in. A model proposes the plan and code checks the arithmetic. Teams and numbers are invented.

Live: https://team-slo-rollout-planner.demo.tanglement.ai

## Try it (about three minutes)

1. Click **Payments team: wants 99.99 on single-AZ**. The stack ceiling (platform x database x dependency) is 99.35%, so the ask is impossible, alerts are threshold-only and the team is paged 14 times a week.
2. Click **Ask the model**. The label names the model and its tier; a plan that breaks a rule is shown as blocked with each reason, after one retry. If the gateway is unreachable the rule planner answers and says so.
3. Click **Use the rule planner**, read the checks and the before and after, then **Approve** to get the SLO and burn-rate alert definition.
4. Click **Try a risky change by hand**: it keeps 99.99, keeps threshold alerts and puts a noisy team in wave 1. **Approve** is refused.
5. Compare **Investor portal** (no alerting yet, wave 2) with **Reporting team** (already compliant, wave 1).
6. Click **Run evaluation** for the per-class table.

## Run it

```bash
pip install -e ".[dev]"
uvicorn slorollout.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn slorollout.api:app   # with a model
python -m slorollout.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **The arithmetic is code.** Ceiling, error-budget minutes and the page threshold (2% of the budget in one hour: 3.4x for 7 days, 13.4x for 28, 14.4x for 30) are computed, never recalled by the model.
- **The plan adapts to the team.** A team already paged more than 7 times a week goes in the last wave, because adding alerts to a noisy rotation makes it worse.
- **No quiet loosening.** A plan may not lower the target below what the stack supports just to make the checks pass.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: five database profiles, a platform and dependency availability product, burn-rate math, the guard (target within ceiling and not loosened, burn-rate alerting, threshold matches the window, noisy teams in wave 3) and the SLO and alert renderer.
- The rendered SLO and alert text is illustrative; it has not been loaded into a monitoring system. The small CPU fallback model often fails these checks; that is shown, not hidden.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
