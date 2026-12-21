# gpu-fleet-placement-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

You run inference on a mixed GPU fleet: RTX 5090 racks on-prem (k3s on EPYC SP5 hosts) next to H100 and spot A100 capacity in two clouds (Kubernetes). The job is to keep the cards busy, keep $ per GPU-hour down, and find the nodes that quietly cost throughput. This desk places eight inference services across the fleet by price, card memory, region and spot tolerance, shows what a spot reclaim does, and audits the Linux and GPU state of each node, with every fix proposed as an Ansible play plus a drain, gated by approval.

**Live:** https://gpu-fleet-placement-desk.demo.tanglement.ai

The fleet (22 nodes, 136 GPUs) and the workloads are synthetic, defined in `fleet.py`. No real system is touched.

## Try it (about three minutes)

1. **Placement** opens first. Services are placed by priority, then by the cheapest GPU-hour that fits the card memory, region and spot rule. The same workloads are placed by a spread-by-free-capacity baseline (the default scheduler's behaviour, price-blind) for comparison. Press **Manifest** on any service for its Deployment: GPU limits, node affinity on region and VRAM, spot tolerations only where allowed, rolling update with maxUnavailable 0.
2. **Fleet** lists every node with driver, kernel, ReBAR, P2P and disk. Six nodes are off the pin or unhealthy.
3. **Spot reclaim**: a cloud takes back its eu-west spot nodes. The sheet shows pods displaced, utilization before and after, and which replicas cannot be placed (the EU-pinned reranker has nowhere else to go).
4. **Node audit** lists planted faults: ReBAR off on one rack, PCIe peer-to-peer off across NUMA domains on another, driver drift, a full containerd store, two nodes on an old kernel. Each carries the evidence command output, the Ansible play and the drain/uncordon steps, and its blast radius.
5. The fleet-wide driver bump touches 100% of GPUs, so **Approve** is refused (limit 25%). **Approve canary batch** takes a batch within the limit. **Run simulated apply** is refused until a change is approved, then logs it.

## Why it is built this way

- **Code places and sizes; nothing is a guess.** Placement, utilization and cost come from a deterministic scheduler, so the numbers can be re-derived.
- **Spot only where the workload tolerates it.** Latency-sensitive services never land on spot; the batch tier fills what is left and is shed first.
- **Changes are gated.** The blast-radius limit is enforced on the server, not just the button; node changes are serial with drain and uncordon.

## Run it

```bash
pip install -e ".[dev]"
uvicorn gpufleet.api:app --port 8080
pytest -q
```
