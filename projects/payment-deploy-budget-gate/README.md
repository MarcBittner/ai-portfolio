# Payment deploy budget gate

A release gate for payment services. Before a deploy runs, it reads the service's 30-day error budget. When the budget is spent, the deploy is paused. When it is nearly spent, only a staged rollout that can be rolled back gets through. An on-call desk below the gate handles the case where the budget is already burning.

**Live:** https://payment-deploy-budget-gate.demo.tanglement.ai

All services, releases, telemetry and incidents are fictional. Every production action is simulated.

![The gate pausing a release](docs/screenshot.png)

## Try it (about 3 minutes)

1. The page opens on a new feature for card authorization with its error budget spent: **PAUSE**, with the guardrail that failed.
2. Click **Reliability fix, budget spent**. The fix is the one change allowed through, as a canary only.
3. Click **Rolling update, budget nearly gone**. It is paused until the rollout is staged.
4. Click **Routine release, healthy budget**: **SHIP**. Then **Explain this to the app team** to have a model write the note.
5. In the on-call desk, run the investigation on the bad release, try the failover (blocked, with the reason), roll back, and write the postmortem.

## Why it is built this way

Application teams own their releases, so the guardrails have to be few, readable and automatic. The policy is four rules in one file, and the same function answers the page and the CI step: a paused release exits 1 and the deploy job never starts. A model never decides. It writes the explanation, and code throws the draft away if it adds a number or contradicts the verdict.

## Run it

```bash
pip install -e '.[dev]'
uvicorn deploygate.api:app --port 8080
python -m deploygate.deploys spent-feature   # exits 1
pytest -q && python -m deploygate.evaluate
```

Without `LLM_GATEWAY_URL` it runs on the rules alone and says so on the page.

## Technical details

| Part | File |
|---|---|
| Deploy gate: budget math, four guardrails, CI exit code, checked team note | `src/deploygate/deploys.py` |
| Pipeline step for application teams (an example, not run here) | `deploy/ci-gate.yml` |
| SLOs, multiwindow burn-rate alerts (14.4x over 1h and 5m, 6x over 6h and 30m, 1x over 3d and 6h), rule generation | `src/deploygate/slo.py` |
| Seeded three-day telemetry for five incident classes | `src/deploygate/sim.py` |
| Rules verdict, model prompt, reply validation | `src/deploygate/investigate.py` |
| Action gate and simulated execution | `src/deploygate/gate.py` |
| Hash-chained audit log, postmortem, control mapping | `src/deploygate/record.py` |
| Regression gate over 40 variants | `src/deploygate/evaluate.py` |

- `deploy/rules.yaml` is generated from the SLO definitions (a test keeps them in step) and passes `promtool check rules`. It expects a counter `payments_requests_total{service, outcome}`, for example from OpenTelemetry.
- `deploy/terraform` loads those rules into Amazon Managed Prometheus (`terraform validate` passes; it has not been applied). `deploy/k8s/canary.yaml` is an Argo Rollouts canary that aborts on burn rate; it has not been run on a cluster.
- Model calls go through an OpenAI-compatible gateway; the page shows which model and tier answered.
- The eval scores the rules and gate on synthetic variants written alongside them. It catches regressions; it says nothing about accuracy on real incidents.
- The control mapping is illustrative, not an audit opinion. Incident sessions live in memory.
