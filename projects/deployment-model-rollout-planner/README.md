# deployment-model-rollout-planner

An enterprise AI platform ships the same release to three kinds of installs: a shared multi-tenant cluster, dedicated single-tenant clusters, and clusters the customer runs (BYOC). The risks differ for each. A table lock that is fine in one customer's window is not fine on the shared database; an irreversible migration cannot go where the team cannot reach in; a customer cluster may be too old, or may not have granted a new permission or opened a new outbound host. This page takes the facts of one release and produces a go, window or hold per deployment model, in rollout order. A model proposes the plan; code re-derives each status from the facts and rejects a plan that does not match. Scheduling is simulated.

**Live:** https://deployment-model-rollout-planner.demo.tanglement.ai · all releases are made up.

## Try this (about three minutes)

1. **An ordinary service release.** Press "Run it": go everywhere, rolled out multi-tenant first, then single-tenant, then customer-hosted. Press "Schedule rollout (simulated)".
2. **A migration that locks a table.** Hold on the shared cluster; a per-customer window for single-tenant and customer-hosted installs.
3. **A new cloud permission and outbound host.** Go on the first two; hold for customer-hosted until the customer acts, with the checklist to send.
4. **Needs a newer Kubernetes than some customers run.** Versions are compared as numbers, so 1.30 is newer than 1.9.
5. **A migration the team cannot undo.** Hold everywhere.
6. **Bad plans.** Five wrong plans (a lock on the shared database, an irreversible change sent to customer clusters, customer prerequisites ignored, text-compared versions, the wrong order). Each is rejected with the reason.

## Why it is built this way

- The deployment model decides who can undo a change and who can block it. The plan has to say which, per model, not once for the release.
- A model gives a fluent plan that can miss one customer-side prerequisite. The statuses are small rules and are re-derived instead of trusted.
- A hold names its reason and the next action, so the plan is a to-do list for the release owner.

## Run it locally

```bash
cd projects/deployment-model-rollout-planner
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): multi-tenant holds on a locking migration or an irreversible change; single-tenant needs a window for a lock; customer-hosted also holds on an old cluster version, a new permission or a new outbound host.
- **Verifier:** the three statuses and the rollout order equal the recomputed values.
- **Shared model:** the plan comes from the shared gateway; the UI labels the tier that answered, and falls back to the computed plan when the reply is unusable.
