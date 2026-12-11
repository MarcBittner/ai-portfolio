# Property platform SLO rollout planner

A shared reliability standard has to reach every shifted-left team behind a property management platform: rent payments, the tenant portal, maintenance requests and owner statements. Given a team's datastore (Aurora or RDS MySQL, ElastiCache), weakest dependency, alerting and on-call load, this planner works out what availability SLO the stack can honestly support, the burn-rate alert that matches the SLO window, and which rollout wave the team belongs in. A model proposes the plan and code checks the arithmetic. Teams and numbers are invented.

Live: https://property-platform-slo-rollout.demo.tanglement.ai

A property-management variant of [team-slo-rollout-planner](../team-slo-rollout-planner), which keeps working unchanged.

## Try it (about three minutes)

1. Click **Rent payments: wants 99.99 on single-AZ MySQL**. The stack ceiling (platform x datastore x dependency) is 99.35%, so the ask is impossible, alerts are threshold-only and the team is paged 14 times a week.
2. Click **Ask the model**. The label names the model and its tier; a plan that breaks a rule is shown as blocked with each reason, after one retry. If the gateway is unreachable the rule planner answers and says so.
3. Click **Use the rule planner**, read the checks and the before and after, then **Approve** to get the SLO and burn-rate alert definition the team can own.
4. Click **Try a risky change by hand**: it keeps 99.99, keeps threshold alerts and puts a noisy team in wave 1. **Approve** is refused.
5. Compare **Tenant portal** (no alerting yet, wave 2), **Maintenance requests** (noisy on-call, last wave) and **Owner statements** (already compliant, wave 1).
6. Click **Run evaluation** for the per-class table.

## Why this fits a shared-infrastructure SRE role

The job is to give every product team a plan for monitoring, alerting and SLOs, then teach them to run it themselves. This tool does that part in code: it tells a team what its MySQL-on-AWS stack can actually deliver, writes the SLO and burn-rate alert it can own, refuses plans that quietly loosen a target or page a rotation that is already overloaded, and sequences the rollout so the noisiest on-call teams are fixed before they get new pages.

## Run it

```bash
pip install -e ".[dev]"
uvicorn propslo.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn propslo.api:app   # with a model
python -m propslo.evaluate                # per-class scores, exit 1 on regression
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
