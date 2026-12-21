# devops-roadmap-reliability-desk

An engineering manager who leads DevOps, Database Engineering and Cloud Security Engineering owns one team, one quarter and three jobs at once: set the roadmap and technical direction across all three disciplines while balancing strategic work with on-call and operations; improve developer experience through CI/CD, GitOps, infrastructure as code, environment management and deployment automation; and keep production running through monitoring, alerting, on-call coverage, incident response, post-incident follow-through and disaster-recovery readiness.

This page is a working desk for that job, set in a made-up therapy platform. Pick a quarter, and it plans the roadmap from real capacity (on-call tax and the operations reserve come off the top, new hires count half, each discipline gets a funded initiative, commitments are met, and DR or audit rules apply when they land). It then walks a change through the delivery path the funded plan buys, and shows the reliability desk: on-call rotation coverage, page volume, incident timelines, action items with owners and dates, and whether a backup restore and failover drill make the DR target.

**Live:** see the demo link in the application. All data is made up.

## Try this (about three minutes)

1. **A steady quarter across the three disciplines.** The plan commits 7.80 of 7.85 strategic engineer-quarters and funds all three disciplines: the golden-path service template, CI pipeline speed, GitOps delivery, secret rotation, cloud posture scanning, IAM least privilege and restore drills. The report export is handed back to its product team; page-noise reduction and migration safety wait for next quarter.
2. **Walk a schema migration through the delivery path.** Pull-request checks pass on the golden path and Argo CD promotes to staging, but the migration gate, the SLO smoke gate and the DR sync check are manual. Each manual step names the roadmap item that closes it.
3. **A compliance audit lands.** Compliance evidence automation is committed and pulls IAM least privilege in first; it fits because the plan drops lower-ranked work.
4. **A disaster-recovery readiness target lands.** Restore drills are committed, the DR region adds a variant cost to GitOps delivery, and the session-recording archive has no path into DR so it comes off the roadmap.
5. **A rough on-call quarter.** On-call tax doubles and the operations reserve grows; the paging fixes and the on-call program come first, which closes four of the six operating gaps on the reliability desk but still leaves the two action items with no owner.
6. **Four engineers still ramping.** New hires count for half, so the roadmap shrinks to what the team can honestly deliver.
7. **Draft the operating brief.** The rule-written brief uses the computed numbers. Tick the box to word it with the shared model; a model draft that invents a number, drops a discipline, or promises compliance or zero downtime is rejected and the rule-written brief is shown with the reason.
8. **Plans a hurried manager might approve.** Seven wrong plans (all-DevOps, over capacity, GitOps before its dependency, an audit without evidence automation, a DR commitment with an archive that has no DR path, staffing one product team's database, an incident quarter without paging fixes) are each rejected with the reason.

## Why it is built this way

- **Capacity is honest before the roadmap is.** On-call cost and an operations reserve are subtracted first, new hires count half, and the plan cannot spend more than what is left. The split between strategic work and operations is shown on the first screen.
- **All three disciplines are owned.** A plan that funds nothing for Database Engineering or Cloud Security Engineering is rejected, and the matrix shows each funded item's status in development, staging, production and DR with its gate or variant reason.
- **Commitments change the plan, not the story.** An audit or DR commitment is checked explicitly; under a DR commitment, anything with no path into DR is removed and items that need a separate DR copy pay for it.
- **Developer experience is shown as a change path.** CI checks, migration gate, Terraform plan, GitOps sync, SLO smoke gate, production promotion, migration completion and DR sync are walked for a chosen change; what is manual is named, with the item that would automate it.
- **Post-incident follow-through is not just a promise.** Actions carry owners, due dates and state; an action with no owner stays an operating gap whatever the tools do, and an action closes only when its roadmap item ships.
- **The model only words the brief.** Numbers come from the plan and the reliability desk; code checks the model text for invented numbers, missing disciplines, forbidden compliance or zero-downtime claims and length.

## Run locally

```bash
cd projects/devops-roadmap-reliability-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn devops_desk.api:app --port 8080
pytest -q
```

Without `LLM_GATEWAY_URL` the brief is rule-written and says so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State-free; small container, `GET /health`, `$PORT`.
- **Capacity** (`domain.py`): `gross = senior + 0.5 × new`; `on_call = gross × 0.15 × on_call_load`; `operations_reserve = 1.5 × (1 + 0.5 × (on_call_load − 1))`; `strategic = gross − on_call − operations_reserve`.
- **Plan** (`engine.py`): required commitment items and their dependency closure first, then one funded initiative per discipline, then greedy by value per engineer-quarter (`(toil/6 + 2×reliability + 2.5×security) / effort`). Build, buy or leave-to-product call per item (`leave` for a one-team non-differentiator; `buy` when integration cost plus purchase cost is under 60% of build).
- **Check** (`engine.py`): unknown item, product-team work, DR-blocked item, missing commitment item, dependency order, over capacity and a missing discipline each reject the plan with a reason.
- **Environments** (`engine.py`): production gates from each item; DR statuses depend on the DR commitment (`hold`, `ship with a DR variant`, `not ready`, `ship`).
- **Reliability desk** (`ops.py`): rotation coverage (on-call program cross-trains a gap), page volume and causes (tuning to target), SLO error budget, DR readiness (restore age ≤ 90 days, measured RPO ≤ 15 min, measured RTO ≤ 60 min, failover drill), incident timelines and action follow-through.
- **Delivery path and DORA** (`ops.py`): eight gate steps for the chosen change, verdict `fully automated` or `partly manual`, and deploy frequency, lead time, change-failure rate and MTTR before and after the funded items.
- **Brief** (`narrative.py`, `llm.py`): rule-written brief; optional shared model call; validator checks 40–180 words, all three disciplines named, every number computed by the desk, and no forbidden claims; falls back to the rule-written text and labels the source.
- **Tests:** `pytest -q` (39 tests: capacity, decisions, costs, plan invariants per scenario, DR and environment rules, every bad plan rejected, scorecard moves, DORA, delivery path, brief validator and fallback, API). projects-ci runs `ruff check src tests` and `pytest -q`.
