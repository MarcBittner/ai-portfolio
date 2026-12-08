# infra-strategy-advisor

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A workbench for the person who decides what a platform organisation does next. It holds one invented fleet: six Kubernetes clusters in three regions, twelve tenant teams. Code works out each team's error budget, what each cost lever is worth in dollars a month, which clusters are close to end of support and in what order to upgrade them, and which teams still use static keys or shared roles. You move three weights (cost, reliability, security) and the roadmap re-ranks. A language model then drafts the recommendation paragraph of the design document, and the page only keeps it if every sentence cites a fact and every number matches the cited fact. A second tab is the on-call side: an agent tests seven possible causes against raw signals, cites its evidence, and proposes a fix that waits for the right approver.

**Live:** https://infra-strategy-advisor.demo.tanglement.ai. The fleet, tenants and incidents are invented.

## Try it in three minutes

1. **Fleet** opens first. Two tenants, edge-gateway and search-index, are past their 30-day error budget, so the upgrade waves for their clusters are held, while the two clusters close to end of support go first. The cost table prices right-sizing, spot and a commitment top-up.
2. **Roadmap**: press **Finance-led** (right-sizing rises to the top), then **Security-led** (workload identity does). The commitment top-up never goes ahead of right-sizing and spot, because it is sized on what is left after them.
3. Press **Draft the design doc**. The model writes the recommendation. The page says which tier answered, and whether the reply passed the check or was rejected and the template shown.
4. **Incident diagnosis**: pick the first starred case, press **Investigate**, click an evidence chip to see the raw signal or log line. Press **Propose**, then approve as `platform-oncall`.
5. Pick the starred *oidc_trust* case, propose, and approve as `platform-oncall`: it is refused, because an identity change needs `security-oncall`. Approve as `security-oncall` and the **Approvals** tab shows the audit trail.
6. Press **Model second opinion** on any case: the model picks a cause from a closed list and the page shows whether it agrees with the tested one. **Eval** shows the offline numbers.

## Why it is built this way

- Code decides, the model narrates. Budgets, dollars, waves, findings, ranking and diagnoses are small tested functions. The model's paragraph is accepted only if each sentence cites a listed fact id and states only numbers that fact contains; its cause pick must be one of a closed list.
- Strategy is a ranked trade-off, not a list: value per week of effort, weighted by what the reader cares about, with dependencies enforced (a commitment waits for sizing).
- Reliability gates change. A cluster that holds a tenant with no error budget left is held in the upgrade plan.
- Risky actions are proposed, approved by the named on-call and logged. Capacity changes above the account cap and identity changes approved by the wrong rota are refused.
- The demo works with no model at all. The tests and the eval never call one.

## Run it

```
pip install -e ".[dev]"
PYTHONPATH=src uvicorn stratadv.api:app --port 8080
pytest -q && ruff check src tests
PYTHONPATH=src python -m stratadv.evaluate        # add --write to refresh eval-report.md
```

Set `LLM_GATEWAY_URL` to turn the model on; leave it unset for the deterministic path.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. Approval queue and audit log are in memory and clear on restart. Container: non-root, listens on `$PORT`, `GET /health`, 192 MB.
- **Fleet** (`fleet.py`): 6 clusters (stage, DR, four prod) with versions and days to end of support, 12 tenants with tier, SLO target, measured availability, CPU requested and p95 used, monthly cost, on-demand share, spot suitability and identity mode.
- **Budgets** (`analysis.py`): 30-day window; budget minutes = (100 - SLO) % of the window; remaining % from measured availability; `frozen` at or below 0, `watch` below 25%, `no_slo` when none is set.
- **Cost:** right-sizing brings requests to p95 / 0.65 and realises 80% of the excess cost; spot moves half of the remaining on-demand spend of tier 2-3 spot-safe tenants at a 65% discount; the commitment top-up buys up to 70% of steady on-demand at a 28% discount. Rates are synthetic. Totals use `math.fsum`.
- **Upgrades:** one minor version per step toward 1.31; order is non-held first, then stage, DR, prod, then fewest tier-1 tenants, then nearest end of support. Clusters with an exhausted budget go last as `hold`.
- **Identity:** static keys (high above 90 days), shared roles within a cluster, wildcard actions; each finding carries points.
- **Roadmap** (`roadmap.py`): six initiatives with dollars, reliability points, security points and effort weeks; each axis is normalised to 0-100, weighted, and divided by weeks. `commit` is moved after `rightsize` and `spot` when it would rank earlier.
- **Design-doc check** (`llm.py`): `check_cited` splits the reply into sentences; each needs a `[F<n>]` that exists, and every number outside the citation must appear in the cited fact. A failed reply is replaced by the template and the page shows why.
- **Diagnosis** (`triage.py`): 14 seeded incidents (7 classes, 2 variants each) over autoscaler ceiling, fail-closed admission webhook, workload-identity trust mismatch, DNS and connection tracking, a disruption budget blocking drain, a CPU-unlimited neighbour, and expected upgrade maintenance. Exactly one hypothesis must hold, otherwise the result is "unknown: escalate".
- **Model use:** all calls go through the shared gateway chain (cached, hosted free models, small CPU model, offline text); the page labels the tier that answered and shows when a reply was rejected.
- **Eval** (`evaluate.py`): diagnosis per class, five roadmap invariants, and the citation checker against eight corrupted drafts plus the template. `eval-report.md` is the committed output; the gate fails the process on any miss.
- **Limits:** the fleet is static and invented; nothing contacts a cluster or a cloud account; approvals are simulated dry runs.
