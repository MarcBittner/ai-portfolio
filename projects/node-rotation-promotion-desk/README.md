# node-rotation-promotion-desk

Patching the nodes under a Kubernetes cluster means replacing every one of them while the service stays up. This app shows what would break that before you start, proves the rotation on a self-managed staging cluster, and promotes the same Git change to production on EKS only when it passes.

**Live:** https://node-rotation-promotion-desk.demo.tanglement.ai (synthetic clusters, no sign-in, nothing real is touched)

![A promotion blocked because production has problems staging cannot show](docs/screenshot.png)

## Try this (about three minutes)

1. **Force-drain staging.** The shortcut: kill every pod on a node at once. The page lists which services went down and for how long.
2. **Rotate staging properly.** Add a node, cordon the old one, evict pods one at a time through the disruption budget. Better, but one service has a single replica and another has no readiness probe.
3. **Fix what staging showed.** The fixes go into the Git change and the rotation is clean.
4. **Try to promote.** Blocked: production has a disruption budget that would hang the drain, and replacement nodes can start in the wrong zone for its volumes. Staging could not show either.
5. **Fix production's problems.** The change gets a new id, staging proves that id again, and the promotion goes through.

Then tick *someone hand-edited production* and promote again (blocked as drift), press **Brief the approver** for a model-written summary, or paste your own cluster under **Check your own cluster**.

## Why it is built this way

- **Code decides, the model narrates.** Findings, the rotation and the gate are plain tested functions. The model only summarizes them for the approver, and a reply stating a number that is not in the facts is thrown away. The page says which model answered.
- **What staging proved is what production gets.** The change has one content id. Edit anything and staging has to run again.
- **Staging is not production.** The gate runs production's own preflight, because node counts, budgets and zones differ.
- **Nobody approves their own change,** and a cluster that no longer matches Git is not synced over.

## Run it

```bash
cd projects/node-rotation-promotion-desk
pip install -e '.[dev]'
uvicorn noderot.api:app --port 8080
pytest -q
```

## Technical details

- Python, FastAPI, one static page. No database; every request is computed from `src/noderot/envs/platform.yaml` (a shared base plus per-environment overrides).
- `engine.py`: preflight findings, the planned rotation (surge, cordon, evict within the disruption budget, terminate), the force-drain comparison, and the five-check promotion gate. Node boot is modelled as 120 seconds; scheduling uses CPU requests, zone-bound volumes and spreading by workload.
- The cluster, the Argo CD sync and the drift are simulated. It does not talk to a Kubernetes API.
- `evaluate.py`: hand-labelled clusters with the findings and outcome each should produce (`GET /api/eval`).
- Model calls go to the shared [llm-gateway](../llm-gateway); without it the brief is a template and says so.
