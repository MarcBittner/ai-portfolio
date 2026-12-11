# Payments SLO desk on Azure

Variant of `payments-error-budget-desk` for a payments platform that runs on Azure Container Apps and App Service.

An on-call desk for a card-payments platform. It tracks an SLO and error budget for each payment service, pages on burn rate, has a model investigate the incident, and only lets safe actions run after a named person approves them.

**Live:** https://payments-slo-desk-azure.demo.tanglement.ai

All services, telemetry and incidents are fictional. Every production action is simulated.


## Try it (about 3 minutes)

1. The page opens on *Authorization errors after a release*. Card authorization is paging; the other services are quiet.
2. Click **Run the investigation**. The rules give a verdict, the model gives its own, and the cited evidence lights up.
3. Click **Route authorizations to processor-b**. It is blocked, with the reason. Then click **Roll the Azure Container Apps revision back**: it runs, and the 5-minute burn rate drops.
4. Click **Write the postmortem** to get the timeline, follow-ups, a tamper-evident audit log and the SOC 2 and PCI DSS controls each entry supports.
5. Try the other incidents. A deploy near a processor outage is not blamed for it. Failed captures without an idempotency key cannot be replayed. A two-minute spike pages nobody.

## Why it fits a payments SRE role on Azure

Payment paths carry SLOs and burn-rate alerts (authorization, capture, payout); a bad Container Apps revision is rolled back behind a named approval; the postmortem emits the SOC 2 and PCI DSS evidence from the system itself instead of manual collection. Services and releases in the sample data are Azure Container Apps and App Service workloads; the alert rules in `deploy/rules.yaml` are plain Prometheus rules that Azure Monitor managed Prometheus accepts.

## Why it is built this way

A payment platform cannot let a model decide what to do to money movement. So code computes the burn rates, picks the verdict and holds the gate. The model adds a second reading that has to cite real evidence ids, and a summary whose numbers must match the computed facts. When the model disagrees or fails those checks, the page says so and the rules stand.

## Run it

```bash
pip install -e '.[dev]'
uvicorn paydesk.api:app --port 8080
pytest -q && python -m paydesk.evaluate
```

Without `LLM_GATEWAY_URL` it runs on the rules alone and says so on the page.

## Technical details

| Part | File |
|---|---|
| SLOs, multiwindow burn-rate alerts (14.4x over 1h and 5m, 6x over 6h and 30m, 1x over 3d and 6h), rule generation | `src/paydesk/slo.py` |
| Seeded three-day telemetry for five incident classes | `src/paydesk/sim.py` |
| Rules verdict, model prompt, reply validation | `src/paydesk/investigate.py` |
| Action gate and simulated execution | `src/paydesk/gate.py` |
| Hash-chained audit log, postmortem, control mapping | `src/paydesk/record.py` |
| Regression gate over 40 variants | `src/paydesk/evaluate.py` |

- `deploy/rules.yaml` is generated from the SLO definitions (a test keeps them in step) and passes `promtool check rules`. It expects a counter `payments_requests_total{service, outcome}`, for example from OpenTelemetry.
- Model calls go through an OpenAI-compatible gateway; the page shows which model and tier answered.
- The eval scores the rules and gate on synthetic variants written alongside them. It catches regressions; it says nothing about accuracy on real incidents.
- The control mapping is illustrative, not an audit opinion. Incident sessions live in memory.
