# node-pool-autoscaling-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

An autoscaling and capacity planner for Kubernetes node pools. It replays a day of traffic against your pools and workloads, finds what leaves pods waiting for a node or money sitting idle, proposes a fix, and replays the day again to show what the fix does. A person approves before a patch is produced.

**Live:** https://node-pool-autoscaling-planner.demo.tanglement.ai. The clusters are synthetic and nothing real is touched.

## Try it in three minutes

1. **Evening peak** is loaded. Pods wait for nodes as traffic ramps up. The findings say why: a pool maximum that is too low, nodes that boot slower than the ramp, a CPU request far above real use, and a disruption budget that stops scale-down. The plan removes the waiting and costs less.
2. Press **Explain with model** for the same result in two sentences.
3. Type your name and press **Approve and get patch**.
4. **Spot savings gone wrong**: a critical service runs only on spot nodes. The fix costs a little more, and the page says so.
5. **Healthy cluster**: no findings.
6. Edit the YAML and press **Analyze my YAML**.

## Why it is built this way

- Code decides, the model narrates. Packing, scaling and cost are plain tested functions. The model's text is shown only if every number in it appears in the computed facts.
- A fix is shown with its effect: the same day is replayed with the changes applied.
- The same check is a command line tool, so a team can run it in CI before merging a capacity change.
- Approval is tied to the exact plan reviewed.

## Run it

```bash
cd projects/node-pool-autoscaling-planner
pip install -e ".[dev]"
uvicorn nodeplan.api:app --port 8040      # open http://127.0.0.1:8040
nodeplan src/nodeplan/scenarios/evening-peak.yaml   # exit 1 when there are findings
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written summaries.

## Technical details

- **Input.** One YAML file: `pools` (vCPU, memory, hourly price, min, max, boot minutes, spare nodes, spot) and `workloads` (pool, CPU and memory request, p95 CPU use, requests per second one pod serves, replica bounds, disruption budget, 24 hourly traffic values). Bad input is a 422 naming the problem.
- **Simulation** (`sim.py`). 5-minute steps. Replicas follow traffic within their bounds. Pods are packed first-fit decreasing onto nodes with 0.5 vCPU and 2 GB held back. New nodes arrive after the boot delay; scale-down waits three quiet steps and stops entirely when a disruption budget allows no eviction.
- **Findings** (`plan.py`): request more than twice p95 use; `minAvailable` not below the minimum replica count; critical workload on a spot pool; peak above pool maximum; pods still waiting once the other fixes are in, solved by the smallest number of warm spare nodes that brings waiting to zero.
- **Limits.** One scheduler constraint (the pool) plus CPU and memory; no affinity, zones, daemonset detail or live cluster access. Prices are illustrative. Python, not Go.
