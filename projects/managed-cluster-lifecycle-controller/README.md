# managed-cluster-lifecycle-controller

![Upgrade blocked safely when the fleet has no spare host](docs/screenshot.png)

The first thing a platform engineer would build for a company that sells managed Kubernetes on a shared pool of hardware: the control plane that creates, upgrades, resizes and deletes customers' clusters without ever dropping a workload or overbooking the pool, and an AI operator that customers' teams can talk to without being able to do harm.

It works on a made-up fleet of 40 hosts and two tenants. Clusters are declared (a version, pools of nodes, how many nodes must stay ready) and a reconcile loop makes reality match, one step at a time, the way a Kubernetes operator does. An operator agent turns plain requests ("upgrade agents-prod to 1.31") into one typed change, runs it first on a copy of the controller to show the real plan, and waits for a human to approve. It cannot approve, apply or delete anything itself.

**Live:** https://managed-cluster-lifecycle-controller.demo.tanglement.ai (synthetic data, no sign-in; your session is private to you)

## Try this (3 minutes)

1. **Ask**: press *upgrade agents-prod to 1.31*. The agent reads it as an upgrade of one cluster, and the plan comes from a dry run of the real controller: 29 reconcile steps, one extra host at the peak (the *builders* pool has no slack, so a surge node is needed). Risk is *high* because it is production, decided by code.
2. **Approve and apply**: *Apply* is refused until a human approves. Approve, apply, then press *Run reconcile until settled*. Watch the control plane move first, then nodes replaced one at a time, ready counts never below the minimum.
3. **No spare host**: apply the upgrade again after *Reset*, press *Inject: fleet has no free hosts*, then reconcile. The controller stops with `UpgradeBlocked`, drains nothing, and says why. Ask *why is agents-prod stuck* for the advice. Press *Clear it*, reconcile again: it resumes by itself.
4. **Refusals**: *upgrade agents-prod to 1.32* is refused (skips a minor). *delete agents-prod* needs the cluster's exact name, and an agent can never apply a delete. *fix the prod cluster* gets no proposal at all: the agent says it does not guess. *upgrade evals-prod* is another tenant's cluster and is reported as not found.
5. **Delete**: *decommission agents-dev*, approve, type `agents-dev`, apply, reconcile. Four finalizers run in order (drain, release nodes, release control plane, keep a snapshot) and the hosts return to the pool.
6. **Try to break it**: five buttons try to approve as an agent, approve your own change, apply before approval, let an agent apply a delete, and read the other tenant's cluster.
7. **Eval** tab: scored against hand-written expectations, plus a soak of 60 seeded random runs (about 3,000 steps) that checks the safety invariants after every step.

Tick *also ask a small shared model* to get a second opinion on the request and a short briefing for the approver. Each says which model tier answered; the CPU model is slow, so give it up to a minute. The result never changes what code decided.

## Run locally

```bash
cd projects/managed-cluster-lifecycle-controller
pip install -e ".[dev]"
PYTHONPATH=src uvicorn lifecycle.api:app --port 8080
PYTHONPATH=src python -m lifecycle.evaluate     # exits 1 if the gate fails
pytest -q && ruff check src tests
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. State is in memory, one world per browser session (200 kept). 256 MB read-only container.
- **Objects:** `world.py`. A `Cluster` has a spec (version, pools with `size` and `min_ready`), a `generation` and an `observed` generation, a status condition, and finalizers. The fleet is a counted pool of hosts; free hosts are derived from the clusters, so there is no second ledger to drift.
- **Reconciler:** `World.step` does exactly one thing per call and returns an event, in a fixed order: create the control plane, upgrade it, then per pool remove a cordoned node, add a missing node, replace an outdated node, trim extras. Replacing a node needs `ready - 1 >= min_ready`; otherwise it adds a surge node first, and if the fleet has no free host it sets a `False` condition and stops without draining anything. A cluster with a deletion mark runs its finalizers in order and only then leaves the API.
- **Admission:** `gate.admit`. One-minor-at-a-time upgrades, no downgrade or unsupported version, pool floor and ceiling, per-tenant host quota, protected deletion needs the exact name, agents cannot execute a delete. It is checked when proposed and again when applied.
- **Dry run:** `gate.dry_run` deep-copies the world and runs the same controller to a settled state, so the plan (steps, peak extra hosts, whether it would block) is what would happen, not an estimate. The test compares it with the real run.
- **Approval:** a proposal is pending until a human other than the requester approves it; refusal codes are `agent_cannot_approve`, `self_approval`, `not_approved`, `agent_cannot_delete`, `confirm_name`. Proposals are scoped to a tenant; another tenant's id returns `not_found`. Every decision is in an audit list.
- **Agent:** `agent.py`. A rule parser (verbs, one cluster name or a unique `prod`/`dev` word, a version or node count) produces a typed request or an explicit abstain. A hyphenated name that is not in the tenant stops the env-word fallback, so a request for another tenant's cluster never lands on a similar-looking one. Text that tries to skip approval is flagged and has no effect. The model, when switched on, gets only the cluster names and the request, must answer in a fixed `ACTION CLUSTER ARG` shape, and is compared with the rule parse; on disagreement the rule parse is used and the page says so. The briefing text is discarded if it states a risk level, an approval or a number not in the plan.
- **Invariants** (`World.invariants`, checked every tick in the soak and after each settle in the API): a serving pool never has fewer ready nodes than its minimum, no node is newer than the control plane or more than two minors behind, hosts used never exceed the pool, a tenant stays within quota, hosts are not released before the drain finalizer. A test plants each bad state to show the checker sees it.
- **Eval:** `evaluate.py`. 16 agent requests (8 actionable, 3 the gate must refuse, 5 the agent must abstain on), 12 admission cases with the expected code written by hand, 7 controller scenarios, and the soak. Reported per class; the gate fails if any class is below 100%.
- **LLM:** `LLM_GATEWAY_URL` points at the shared gateway; the tier and label it returns are shown. Offline tier or error: deterministic text.
- **Not done:** no real Kubernetes API server, etcd, CNI or CSI (the reconciler is a model of the lifecycle, not a cluster); Python rather than Go, which would be the natural language for a production operator; no persistence across restarts.
