# Expense card reconciliation SLO board

An expense card API can answer every request and still leave the books wrong. This board treats "every card transaction reaches the ledger, at the same amount, within 15 minutes" as a service level objective with its own error budget, next to the usual availability ones. When it burns too fast it pages, a model investigates, and only a safe fix runs, after a named person approves it.

**Live:** https://expense-reconciliation-slo-board.demo.tanglement.ai

All services, transactions, telemetry and incidents are fictional. Every production action is simulated.

![The board paging on a reconciliation backlog](docs/screenshot.png)

## Try it (about 3 minutes)

1. The page opens on *Card transactions stop matching the ledger*. Card authorization is quiet; reconciliation is paging, and the check lists the transactions missing from the ledger.
2. Click **Run the investigation**. The rules give a verdict, the model gives its own, the cited evidence lights up and the next `gcloud` and `kubectl` commands are listed.
3. Click **Roll the Helm release back on GKE**. It is blocked, with the reason. Then click **Restart the matcher and let Pub/Sub redeliver**: it runs, and the reconciliation check comes back clean.
4. Click **Write the postmortem** for the timeline, follow-ups and a tamper-evident audit log.
5. Try the other incidents. A deploy near a processor outage is not blamed for it. Failed requests without an idempotency key cannot be replayed. A two-minute spike pages nobody.

## Why it is built this way

For software that moves money, uptime is not the whole promise: finance needs the ledger to agree with the card network. Making that agreement an indicator means a silent backlog pages someone the same way an error spike does.

A model should not decide what happens to money. Code computes the burn rates, picks the verdict and holds the gate. The model adds a second reading that has to cite real evidence ids, and a summary whose numbers must match the computed facts. When it disagrees or fails those checks, the page says so and the rules stand.

## Run it

```bash
pip install -e '.[dev]'
uvicorn reconboard.api:app --port 8080
pytest -q && python -m reconboard.evaluate
```

Without `LLM_GATEWAY_URL` it runs on the rules alone and says so on the page.

## Technical details

| Part | File |
|---|---|
| SLIs, SLOs, multiwindow burn-rate alerts (14.4x over 1h and 5m, 6x over 6h and 30m, 1x over 3d and 6h), rule generation | `src/reconboard/slo.py` |
| Reconciliation check: missing, wrong amount, posted twice, with a 15-minute grace window | `src/reconboard/recon.py` |
| Seeded three-day telemetry for six incident classes | `src/reconboard/sim.py` |
| Rules verdict, model prompt, reply validation, on-call commands | `src/reconboard/investigate.py` |
| Action gate and simulated execution | `src/reconboard/gate.py` |
| Hash-chained audit log, postmortem, control mapping | `src/reconboard/record.py` |
| Regression gate over 48 variants | `src/reconboard/evaluate.py` |

Google Cloud files. None of them has been applied to a real project or cluster.

- `deploy/rules.yaml`: a Managed Service for Prometheus `Rules` resource generated from the SLO definitions (a test keeps them in step). It expects a counter `payments_requests_total{service, outcome}`.
- `deploy/terraform`: Cloud Monitoring services, 30-day SLOs, fast-burn alert policies and a PagerDuty channel (`terraform validate` passes).
- `deploy/helm/reconciliation-matcher`: the matcher on GKE with a liveness probe and a `PodMonitoring` resource (`helm lint` passes).

Limits:

- The reconciliation table is a one-hour sample of synthetic transactions. The burn rates come from the simulated request counts, not from that sample.
- Model calls go through an OpenAI-compatible gateway; the page shows which model and tier answered.
- The eval scores the rules and gate on synthetic variants written alongside them. It catches regressions; it says nothing about accuracy on real incidents.
- The control mapping is illustrative, not an audit opinion. Incident sessions live in memory.
