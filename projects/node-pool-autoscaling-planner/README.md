# Node pool autoscaling planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://node-pool-autoscaling-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Teams that run Kubernetes pay for spare machines, and still leave programs waiting for one
when traffic climbs. This app replays a day of traffic on a described cluster, lists what
is wrong, proposes changes and replays the day with them.

**Live demo: [node-pool-autoscaling-planner.demo.tanglement.ai](https://node-pool-autoscaling-planner.demo.tanglement.ai)**

The clusters and prices are invented. No real cluster is touched.

![The evening peak replayed, today and with the plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/node-pool-autoscaling-planner/docs/main.webp)

## Try it

1. The page opens on **Evening peak**. Pods wait 1265 pod-minutes a day for a node. With the plan they wait 0, and node cost falls from $131.22 to $107.73 a day.
2. Press **Explain with model**. You get a short summary. This can take a minute.
3. Type in **Your name**, then press **Approve and get patch**. The changes appear as YAML.
4. Press **Spot savings gone wrong**: a critical service runs on spot nodes, and the fix costs more. Then press **Healthy cluster**, which has no findings.
5. Under **Cluster definition**, edit the YAML and press **Analyze my YAML**.

## What it does

| Part | What it does |
|---|---|
| Today and with the plan | Waiting pod-minutes, cost, peak nodes and estimated CPU use, per pool |
| 24 hours, per pool | Nodes needed today, nodes ready today, nodes ready with the plan |
| Findings | Each problem with its severity, the evidence for it and the fix |
| Approve | Takes a name and returns the patch |
| Cluster definition | Editable YAML |

It looks for five problems: a CPU request more than twice real use (p95), a
`minAvailable` not below the minimum replica count, a critical workload on spot nodes,
a peak above the pool maximum once those are changed, and waiting pods that up to 8 warm
spare nodes would clear.

## How the AI is kept honest

- **Code computes, the model rewords.** Findings, fixes, costs and the patch are Python with no model call. The model gets a paragraph of facts. Limit: the meaning of its reply is not checked.
- **A reply with an unlisted group of digits is replaced.** The app shows its own template instead. Limit: numbers in words or symbols, a listed number in the wrong place, or a new decimal built from listed digit groups get through.
- **It works with no model.** With no gateway set, or one that refuses the connection, the summary is a fixed template. Limit: a reply whose content is null, or a malformed gateway address, can make the request fail.
- **The fix is replayed, not just listed.** The same day is simulated again with the changes applied. Limit: waiting can remain. No more than 8 warm spare nodes are tried.
- **Approval names a plan.** The server refuses an empty or space-only name, a plan with no changes, and a plan code that no longer matches. Limit: the code covers the list of changes, not the YAML, and the name is not verified.

![Findings and the approved patch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/node-pool-autoscaling-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|YAML| A[FastAPI app]
  C[nodeplan command] --> P
  A --> P[plan.py: findings and patch]
  P --> S[sim.py: one day replay]
  A -->|facts| L[llm.py: check reply]
  L -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Input | YAML, validated with Pydantic |
| AI | Optional chat-completions gateway, called with the standard library |
| Tests | pytest on the simulation, findings, command, API, approval and reply check |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/node-pool-autoscaling-planner
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
nodeplan src/nodeplan/scenarios/evening-peak.yaml   # exits 1 when there are findings
uvicorn nodeplan.api:app --port 8040                # open http://127.0.0.1:8040
```

For model-written summaries, set `LLM_GATEWAY_URL` to a gateway that accepts
chat-completions requests. The request sends no key and no model name.

## Technical details

- **Input:** one YAML file with up to 8 pools and 30 workloads. Unknown keys are ignored, and traffic values are not range-checked.
- **Simulation:** 5-minute steps. Replicas follow hourly traffic within their bounds. Pods are packed onto nodes, largest CPU request first, with 0.5 vCPU and 2 GB held back on each. New nodes arrive after the boot time. A pool shrinks on the third quiet step in a row.
- **Command line:** `nodeplan` prints findings and the patch, and exits 1 when there are findings, so a pipeline can stop on them.
- **Privacy:** the app's code writes no YAML to disk. With a gateway set, **Explain with model** sends it the facts, including workload and pool names, and the first address in the `x-forwarded-for` header.
- **Scale-down rule:** if one workload's `minAvailable` is not below its minimum replicas, its pool does not shrink at any hour in the replay.
- **Spot rule:** a critical workload on spot nodes is reported only when an on-demand pool can hold one of its pods, at the CPU request after any change.
- **Not included:** affinity, zones, daemonsets, a live cluster.
