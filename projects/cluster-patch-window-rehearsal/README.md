# Cluster Patch Window Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cluster-patch-window-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A utility's control room runs on a small Kubernetes cluster. It is patched at night, server by server,
while the services stay up. This app plays that night in advance. It says which servers are safe to patch,
what stops the others, and which change would free them.

**Live demo: [cluster-patch-window-rehearsal-demo.tanglement.dev](https://cluster-patch-window-rehearsal-demo.tanglement.dev)**

The site, its services and its numbers are invented.

![The night as it would go: two drains hang and one service is down too long](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-patch-window-rehearsal/docs/screenshot.png)

## Try it

1. Read the banner: 5 of 8 nodes are safe, and the drain of `wrk-1` would hang at 01:37. Press **See what holds these nodes back, and fix it**.
2. Press **Get historian-db-2 Ready before the window**, then **Run 2 copies of iccp-link for the window**. The count goes from 5 to 6, then to 7.
3. Press **Stop training-simulator for the window and drain cmp-2 before cmp-1**. The banner turns green: all 8 nodes fit.
4. Press **Now rehearse losing a node** in the banner. Leave the choice on `wrk-1`, given up at 02:10, and press **Report and replan**. The app now says: leave `wrk-2` and `wrk-3` alone, the two `cmp` nodes can still go.
5. Press **Report and replan** again to bring `wrk-1` back at 02:30. The workers are free again, but `cmp-1` no longer fits.

## What it does

| Part | What it does |
|---|---|
| Window settings | Opening and closing time, minutes per node, time kept free for recovery, drain timeout |
| Timeline | Drain, reboot and catch-up per node, and the services that pause. Switch between the night as it is and the safe plan |
| What holds nodes back | The reason, the message `kubectl` would print, and rehearsed changes |
| Node detail | The drain log, the latest safe start, and buttons to change the order |
| Services | The pause each service has, against the pause the control room agreed to |
| Runbook and message | The commands to type for the safe plan, with their undo, and a plain note for the control room |
| Load your own cluster | Paste or choose the output of one `kubectl get` command |

## Why it is built this way

- **Drain results are checked against a real control plane, reboots are not.** `tools/real_cluster.py` runs the site on Kubernetes, release 1.38.0, and records 18 drains. The simulator must give the same outcome, the same pods still refused at the end and the same budget numbers. The kubelets are pretended.
- **One generated runbook was run for real, without a patch.** Its 39 commands ran against that cluster in order and exited 0. A test fails if the text changes.
- **Advice is rehearsed before it is offered, in up to 4 placements.** Each change is applied to a copy of the cluster and played through. Changes that do not help are listed too. When time runs out, the page says so.
- **One lucky placement is not enough, so up to 12 are played.** A node is safe only if it passes in each of them. That is a sample, not a proof.
- **The agreed pause is a person's input, not a guess about the site.** Set the **Agreed pause** of `power-flow` to 20 and `cmp-1` is free.

![The new plan after a node was lost during the window](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-patch-window-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  K[kubectl get output] --> C[cluster.py: keep scheduling fields only]
  C --> B[Browser tab holds the reduced cluster]
  B -->|cluster, changes, window log| A[advise.py: safe nodes and tested changes]
  A --> D[drain.py: evictions, budgets, clock]
  D --> S[scheduler.py: where a pod may run]
  A --> R[runbook.py: commands and message]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, PyYAML |
| Browser | TypeScript, React 18, Vite |
| Tests | pytest, Vitest, and recordings from Kubernetes |

## Run it

Needs Python 3.11 and Node 22, or Docker.

```bash
cd projects/cluster-patch-window-rehearsal
docker build -t patch-window . && docker run -p 8080:8080 patch-window

# or without Docker
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm run build && cd ..
pytest -q
uvicorn patchwindow.main:app --port 8080

# exit code 1 when a node does not fit, as here
python -m patchwindow src/patchwindow/sample.yaml --start 01:00 --end 04:00
```

## Technical details

- **Privacy:** the server stores nothing of your cluster. It drops images, commands and environment values on upload. Names and labels stay in the browser tab and travel with requests.
- **Rules covered:** disruption budgets, unready pods, bare pods, slow shutdowns, etcd majority, taints, selectors, node and pod affinity, topology spread, host ports, local volumes, CPU and memory requests.
- **Start times** come from the pods' own status in the dump. Where there is none, two minutes are assumed.
- **Limits:** 3 MB, 60 nodes and 1,500 pods. Large clusters get fewer placements.
- **Your own cluster** starts with an agreed pause of 5 minutes for each service.
- **Not included:** what the software inside a service does when it moves, pod preemption, volume attach limits, and any connection to a live cluster. During a real window, load a fresh dump.
