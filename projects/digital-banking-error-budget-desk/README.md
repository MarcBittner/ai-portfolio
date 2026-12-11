# Digital banking error budget desk

An SRE manager's desk for a cloud-native digital banking platform that serves credit unions. It tracks an SLO and error budget for each member service (transfers and bill pay, mobile deposit, core posting, member alerts), pages on burn rate, has a model investigate the incident, and only lets safe actions run after a named incident commander approves them. The postmortem comes out with the audit log and the SOC 2, PCI DSS and recovery controls each step supports.

**Live:** https://digital-banking-error-budget-desk.demo.tanglement.ai

All services, members, telemetry and incidents are fictional. Every production action is simulated.

![The desk after a rollback](docs/screenshot.png)

## Try it (about 3 minutes)

1. The page opens on *Transfer errors after a release*. funds-transfer is paging; the other member services are quiet.
2. Click **Run the investigation**. The rules give a verdict, the model gives its own, and the cited evidence lights up.
3. Click **Route member transfers to transfer-rail-b**. It is blocked, with the reason. Then click **Roll the EKS deployment back**: it runs, and the 5-minute burn rate drops.
4. Click **Write the postmortem** to get the timeline, follow-ups, a tamper-evident audit log and the controls each entry supports, ready for senior leadership or an auditor.
5. Try the other incidents. A deploy near a transfer-rail outage is not blamed for it. Failed mobile deposits without an idempotency key cannot be replayed, because that could move a member's money twice. A two-minute spike pages nobody.

## Why this fits a Manager, Site Reliability Engineering role

- **Uptime, SLA compliance and error budgets for senior leadership:** each member service has an objective, a 30-day budget and multiwindow burn-rate alerts; the board is the report.
- **Incident command:** the desk separates finding the cause from deciding what to change. Actions need a named approver, and the gate says why an unsafe one is refused.
- **Policy compliance and audit readiness:** every step lands in a hash-chained log mapped to SOC 2, PCI DSS and recovery controls, so the postmortem doubles as audit evidence.
- **AWS and automation:** Prometheus rules are generated from the SLOs, loaded into Amazon Managed Prometheus with Terraform, and an Argo Rollouts canary on EKS aborts a release that burns budget at paging speed.

## Why it is built this way

A bank cannot let a model decide what to do to member money movement. So code computes the burn rates, picks the verdict and holds the gate. The model adds a second reading that has to cite real evidence ids, and a summary whose numbers must match the computed facts. When the model disagrees or fails those checks, the page says so and the rules stand.

This is a banking variant of [payments-error-budget-desk](../payments-error-budget-desk), which keeps its card-payments data.

## Run it

```bash
pip install -e '.[dev]'
uvicorn bankdesk.api:app --port 8080
pytest -q && python -m bankdesk.evaluate
```

Without `LLM_GATEWAY_URL` it runs on the rules alone and says so on the page.

## Technical details

| Part | File |
|---|---|
| SLOs, multiwindow burn-rate alerts (14.4x over 1h and 5m, 6x over 6h and 30m, 1x over 3d and 6h), rule generation | `src/bankdesk/slo.py` |
| Seeded three-day telemetry for five incident classes | `src/bankdesk/sim.py` |
| Rules verdict, model prompt, reply validation | `src/bankdesk/investigate.py` |
| Action gate and simulated execution | `src/bankdesk/gate.py` |
| Hash-chained audit log, postmortem, control mapping | `src/bankdesk/record.py` |
| Regression gate over 40 variants | `src/bankdesk/evaluate.py` |

- `deploy/rules.yaml` is generated from the SLO definitions (a test keeps them in step) and passes `promtool check rules`. It expects a counter `banking_requests_total{service, outcome}`, for example from OpenTelemetry.
- `deploy/terraform` loads those rules into Amazon Managed Prometheus (`terraform validate` passes; it has not been applied). `deploy/k8s/canary.yaml` is an Argo Rollouts canary that aborts on burn rate; it has not been run on a cluster.
- Model calls go through an OpenAI-compatible gateway; the page shows which model and tier answered.
- The eval scores the rules and gate on synthetic variants written alongside them. It catches regressions; it says nothing about accuracy on real incidents.
- The control mapping is illustrative, not an audit opinion. Incident sessions live in memory.
