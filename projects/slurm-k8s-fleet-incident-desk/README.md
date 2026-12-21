# slurm-k8s-fleet-incident-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

You run a Linux GPU fleet: training nodes under Slurm, inference nodes under Kubernetes. A job stalls, nodes drop into drain, a replica gets slow, a certificate is about to lapse. This desk takes each incident from the first symptom to a customer-ready update: it ranks the likely root causes from the signals on the node, proposes the fix as ordered commands, refuses any step that would take too much of a partition out of service, and writes the explanation a customer can read.

**Live:** https://slurm-k8s-fleet-incident-desk.demo.tanglement.ai

The fleet (18 nodes, 120 GPUs, two schedulers) and the five incidents are synthetic. Nothing real is touched and every command is only logged.

## Try it (about three minutes)

1. **Incidents** opens first. Five are listed with the most likely cause and its score.
2. Open **INC-101**, the stalled 34B training job. The evidence is raw output: an NCCL timeout, 41 InfiniBand link flaps in an hour, symbol errors. The ranking puts the flapping link first and a collective-library bug far behind, with the signals each one would need but does not have.
3. Press **Apply** on the drain step. It is refused: three nodes of the same partition are already stuck, so one more drain would take 50% of it out of service (limit 25%). Apply the first step (checkpoint-requeue) in order, then open **INC-102**.
4. **INC-102** is the cause of the queue delay: tasks in D state on an evicted Lustre mount. Apply remount, then resume. The **Fleet** tab shows the three nodes back.
5. Return to INC-101: the drain is now allowed. The **Customer update** at the bottom of each incident changes wording as the status moves from open to resolved.
6. **INC-103** (full container image store), **INC-104** (GPU memory row-remap failure, only one replica slow) and **INC-105** (kubelet certificates expiring with rotation off) follow the same path. INC-104's cordon is refused until INC-103 returns its node.

## Why it is built this way

- **Ranking is arithmetic, not a guess.** Each cause has weighted signals; the score is the share of its weight the incident shows. A cause that needs signals nobody saw cannot win.
- **Fixes are ordered and gated on the server.** A step needs its predecessors, and a step that removes nodes is refused above 25% of the partition out of service, including nodes other incidents already took.
- **No claim beyond the evidence.** Below 60% the customer update says the cause is still being confirmed.

## Run it

```bash
pip install -e ".[dev]"
uvicorn fleetdesk.api:app --port 8080
pytest -q
```

## Technical details

Python 3.11, FastAPI, one static page. `triage.py` holds the cause table and plans, `desk.py` the in-memory fleet state, gate and customer text, `incidents.py` the planted incidents. State resets with `POST /api/reset`. Tests: `pytest -q`.
