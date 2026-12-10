# Orbit data freshness desk

A reliability desk for a radar network that tracks objects in orbit. If radar data arrives late, a collision warning is late too. So each pipeline stage gets a freshness SLO and an error budget, the desk pages on burn rate, a model investigates, and a fix only runs after code says it is safe and a named person approves it.

**Live:** https://orbit-data-freshness-slo.demo.tanglement.ai

All sites, services, telemetry and incidents are fictional. Every production action is simulated.

![The desk after a rollback](docs/screenshot.png)

## Try it (about 3 minutes)

1. The page opens on *Orbit updates go stale after a release*. Orbit determination is paging; the other stages are quiet.
2. Click **Run the investigation**. The rules give a verdict, the model gives its own, and the cited evidence lights up.
3. Click **Move radar-site-2 to its backup link**. It is blocked, with the reason. Then click **Roll the EKS deployment back**: it runs, and the 5-minute burn rate drops.
4. Click **Write the postmortem** to get the timeline, follow-ups, a tamper-evident audit log and the NIST 800-53 controls each entry supports.
5. Try the other incidents. A deploy next to a failing site link is not blamed for it. After a breakup event floods the pipeline, late observations without an id cannot be replayed, because one radar return counted twice would skew an orbit. A two-minute spike pages nobody.

## Why it is built this way

A model should not decide what happens to a pipeline that other people steer satellites by. So code computes the burn rates, picks the verdict and holds the gate. The model adds a second reading that has to cite real evidence ids, and a summary whose numbers must match the computed facts. When the model disagrees or fails those checks, the page says so and the rules stand.

## Run it

```bash
pip install -e '.[dev]'
uvicorn orbitslo.api:app --port 8080
pytest -q && python -m orbitslo.evaluate
```

Without `LLM_GATEWAY_URL` it runs on the rules alone and says so on the page.

## Technical details

| Part | File |
|---|---|
| Freshness SLOs, multiwindow burn-rate alerts (14.4x over 1h and 5m, 6x over 6h and 30m, 1x over 3d and 6h), rule generation | `src/orbitslo/slo.py` |
| Seeded three-day telemetry for five incident classes | `src/orbitslo/sim.py` |
| Rules verdict, model prompt, reply validation | `src/orbitslo/investigate.py` |
| Action gate and simulated execution | `src/orbitslo/gate.py` |
| Hash-chained audit log, postmortem, control mapping | `src/orbitslo/record.py` |
| Regression gate over 40 variants | `src/orbitslo/evaluate.py` |

- `deploy/rules.yaml` is generated from the SLO definitions (a test keeps them in step). It expects a counter `pipeline_events_total{service, outcome}`, with `outcome="late"` for anything past its freshness target.
- `deploy/terraform` loads those rules into Amazon Managed Prometheus; it has not been applied. `deploy/k8s/canary.yaml` is an Argo Rollouts canary that aborts on burn rate; it has not been run on a cluster.
- Model calls go through an OpenAI-compatible gateway; the page shows which model and tier answered.
- The eval scores the rules and gate on synthetic variants written alongside them. It catches regressions; it says nothing about accuracy on real incidents.
- The control mapping is illustrative, not an assessment. Incident sessions live in memory.
