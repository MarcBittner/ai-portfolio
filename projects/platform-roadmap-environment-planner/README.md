# platform-roadmap-environment-planner

A platform engineering manager has one quarter, a fixed team and a product that ships three ways: shared multi-tenant SaaS, enterprise single-tenant installs, and a government cloud. This page plans that quarter. It starts from the team's real capacity (on-call time comes off the top, engineers who just joined count for half), decides for each platform investment whether to build it, buy it or hand it back to the one product team that uses it, orders the work by dependency, and shows what happens to every shipped item in each environment. Nothing is staffed that does not fit, and nothing ships to the government cloud that has no path there.

**Live:** see the demo link in the application. All data is made up.

## Try this (about three minutes)

1. **A steady quarter, seven engineers.** Read the ranked list: the golden-path template and data-model linter come first, then the tenant configuration service and the model gateway fill the rest. The one-team report export is handed back; feature flags are a cheap purchase that waits for next quarter.
2. **A government-cloud commitment lands.** The model gateway comes off the roadmap (no approved hosted endpoint yet) and the deploy pipeline moves in as a variant that needs an air-gapped artifact mirror. The matrix shows which environment holds or ships differently, and why.
3. **Two engineers still ramping.** The same roadmap shrinks. The team notes say who should not be handed the deploy pipeline.
4. **A rough on-call quarter.** Doubled on-call tax; the plan loses scope and says to fix the top paging causes first.
5. **Plans a hurried manager might approve.** Five wrong plans (every engineer counted as senior, a gateway promised to the government cloud, deploy pipeline before its template, a product team's service staffed centrally, last quarter's capacity in an incident quarter). Each is rejected with the reason.

## Why it is built this way

- A roadmap is only honest if capacity is. On-call and ramp are explicit numbers, so a plan cannot quietly assume a full team.
- The build, buy or leave call is a small set of rules a lead can argue with, not a score nobody can explain.
- Environment is a property of each item, not of the release. A hold in one environment is named with its reason, so it becomes a conversation with the customer team instead of a surprise.
- The planner proposes and the checker recomputes: a plan from anywhere is accepted only if it fits capacity, respects dependencies and has a path into every committed environment.

## Run it locally

```bash
cd projects/platform-roadmap-environment-planner
pip install -e ".[dev]"
PYTHONPATH=src uvicorn roadmap.api:app --port 8080
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State-free; 128 MB container, `GET /health`, `$PORT`.
- **Capacity** (`domain.py`): `(senior + new × 0.5) × (1 − 0.15 × on-call load)` engineer-quarters.
- **Call** (`engine.decision`): one user team and not a differentiator → leave; commodity with a purchase cost under 60% of build → buy; otherwise build.
- **Plan** (`engine.plan`): greedy by value per engineer-quarter (customer pull, toil saved, reliability), pulling dependencies in first; government-cloud blockers are removed, variants add cost.
- **Check** (`engine.check`): unknown item, product-team item, government-cloud blocker, unmet dependency order, over capacity each raise a reason.
- **No model is called.** Every number comes from the rules above.
