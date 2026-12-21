# gpu-node-pool-drain-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

You patch kernels, GPU drivers and container storage on a mixed GPU fleet: RTX 5090 racks on-prem (k3s on EPYC SP5 hosts) next to H100 and spot A100 nodes in two clouds (Kubernetes). Every patch means cordon and drain, and a careless batch takes a model service below its PodDisruptionBudget. This planner takes a maintenance scope, shows what one big drain would break, and splits the nodes into waves that keep every service inside its budget, with the cordon/drain commands for each wave and the Linux findings (ReBAR, PCIe P2P, driver and kernel drift, full containerd store) that trigger the work.

**Live:** https://gpu-node-pool-drain-planner.demo.tanglement.ai

The fleet (22 nodes, 136 GPUs) and the workloads are synthetic, defined in `fleet.py`. No real system is touched.

## Try it (about three minutes)

1. **Rolling drain** opens first. Pick a scope (nodes with open findings, the H100 pool, all on-prem racks). The page says whether draining them all at once is safe, which service drops below its PodDisruptionBudget if not (the H100 pool takes chat-70b to zero), and the waves that stay inside every budget, each with its cordon and drain commands.
2. **Placement**. Services are placed by priority, then by the cheapest GPU-hour that fits the card memory, region and spot rule. The same workloads are placed by a spread-by-free-capacity baseline (the default scheduler's behaviour, price-blind) for comparison. Press **Manifest** on any service for its Deployment: GPU limits, node affinity on region and VRAM, spot tolerations only where allowed, rolling update with maxUnavailable 0.
3. **Fleet** lists every node with driver, kernel, ReBAR, P2P and disk. Six nodes are off the pin or unhealthy.
4. **Spot reclaim**: a cloud takes back its eu-west spot nodes. The sheet shows pods displaced, utilization before and after, and which replicas cannot be placed (the EU-pinned reranker has nowhere else to go).
5. **Node audit** lists planted faults: ReBAR off on one rack, PCIe peer-to-peer off across NUMA domains on another, driver drift, a full containerd store, two nodes on an old kernel. Each carries the evidence command output, the Ansible play and the drain/uncordon steps, and its blast radius.
6. The fleet-wide driver bump touches 100% of GPUs, so **Approve** is refused (limit 25%). **Approve canary batch** takes a batch within the limit. **Run simulated apply** is refused until a change is approved, then logs it.

## Why it is built this way

- **Code places and sizes; nothing is a guess.** Placement, utilization and cost come from a deterministic scheduler, so the numbers can be re-derived.
- **Spot only where the workload tolerates it.** Latency-sensitive services never land on spot; the batch tier fills what is left and is shed first.
- **Changes are gated.** The blast-radius limit is enforced on the server, not just the button; node changes are serial with drain and uncordon.

## Run it

```bash
pip install -e ".[dev]"
uvicorn drainplan.api:app --port 8080
pytest -q
```

## Technical details

Python 3.11, FastAPI, a single static page. `drain.py` re-places all services with the chosen nodes marked draining and compares each service's surviving replicas with its `minAvailable` (75% of replicas, none for the overnight batch tier). `plan_waves` grows a wave node by node while every budget still holds, capped at three nodes. Tests: `pytest -q`.
