# Cluster Patch Window Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cluster-patch-window-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A utility's control room runs on a small Kubernetes cluster that must be patched at night, one server at a
time, while the services stay up. This app plays the whole night in advance. It says which servers are safe
to patch, what stops the others, and which change would free them.

**Live demo: [cluster-patch-window-rehearsal-demo.tanglement.dev](https://cluster-patch-window-rehearsal-demo.tanglement.dev)**

The site, its services and its numbers are invented.

![The night as it would go: two drains hang and one service is down too long](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-patch-window-rehearsal/docs/screenshot.png)

## Try it

1. Read the banner: 5 of 8 nodes are safe, and the drain of `wrk-1` would hang at 01:37. The timeline shows it in red.
2. Under **What holds nodes back**, press **Get historian-db-2 Ready before the window**, then **Run 2 copies of iccp-link for the window**. The count goes to 6, then 7.
3. Press **Stop training-simulator for the window and drain cmp-2 before cmp-1**. The banner turns green: all 8 nodes fit.
4. Click `wrk-1` in the timeline. Under **During the window**, leave "wrk-1 did not come back" and press **Report and replan**. The app now says to leave `wrk-2` and `wrk-3` alone, and that the two `cmp` nodes can still go.
5. Press **Report and replan** again to bring `wrk-1` back at 02:30. The workers are free again, but the lost time costs `cmp-1` its place.

## What it does

| Part | What it does |
|---|---|
| Window settings | Opening and closing time, minutes per node, time kept free for recovery, drain timeout |
| Timeline | Drain, reboot and catch-up per node, and every service that pauses. Switch between the night as it is and the safe plan |
| What holds nodes back | The reason, the message `kubectl` would print, and changes that were rehearsed before they are offered |
| Node detail | The drain log, the latest safe start, and buttons to change the order |
| Services | The pause each service has, against the pause the control room agreed to |
| Runbook and message | The commands for the safe plan with their undo, and a plain note for the control room |
| Load your own cluster | Paste or choose the output of one `kubectl get` command |

## Why it is built this way

- **It is checked against a real control plane.** `tools/real_cluster.py` runs the site on Kubernetes 1.38 with pretended kubelets and records 18 drains. The tests require the same result, the same refused pods and the same budget numbers from the simulator.
- **The runbook was really typed.** Every command of one generated runbook ran against that cluster and exited 0. A test fails if the text changes.
- **No untested advice.** Each change is applied to a copy of the cluster and played through. Changes that do not help are listed with the reason.
- **One lucky placement is not enough.** The scheduler may put a pod on any of several nodes. The night is played with up to 12 placements, and a node is safe only if it passes in all of them.
- **A person's agreement is an input.** Change the **Agreed pause** of a service and the advice changes.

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
| Tests | pytest, Vitest, and recordings from a real Kubernetes 1.38 control plane |

## Run it

Needs Python 3.11 and Node 22, or Docker.

```bash
docker build -t patch-window . && docker run -p 8080:8080 patch-window

# or without Docker
pip install -e ".[dev]" && (cd web && npm ci && npm run build)
uvicorn patchwindow.main:app --port 8080
pytest -q

# on the command line, exit code 1 when a node does not fit
python -m patchwindow dump.yaml --start 01:00 --end 04:00
```

## Technical details

- **Privacy:** the server keeps nothing. Images, commands and environment values are dropped on upload. Names and labels stay in the browser tab and travel with each request.
- **Rules covered:** disruption budgets, unready pods, bare pods, slow shutdowns, etcd majority, taints, selectors, node and pod affinity, topology spread, host ports, local volumes, CPU and memory requests.
- **Start times** come from the pods' own status in the dump. Where there is none, two minutes are assumed.
- **Limits:** 3 MB, 60 nodes and 1,500 pods. Large clusters get fewer placements, and the page says so.
- **Not included:** pod preemption, volume attach limits, and any connection to a live cluster. During a real window, load a fresh dump instead of trusting the replay.
