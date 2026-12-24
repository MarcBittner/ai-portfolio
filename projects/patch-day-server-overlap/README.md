# Patch day: how long must the old game servers stay up, and can Azure hold both?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://patch-day-server-overlap-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A patch for an online game reaches each store at a different hour. Until the last one has it, some players need the old game servers and some need the new ones. This app reads the release plan and the cluster files. It shows who would be thrown out of a match or left without a server, and what to change.

**Live demo: [patch-day-server-overlap-demo.tanglement.dev](https://patch-day-server-overlap-demo.tanglement.dev)**

The game, its players, its cluster and its prices are invented.

![The patch on hold: three problems and the day hour by hour](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patch-day-server-overlap/docs/screenshot.png)

## Try it

1. The page opens on **Hold the patch** with 3 problems. In the timeline, the red part of **Old servers** is the time when Switch players have nowhere to play. Press **Keep the old servers until** Wed 15:00.
2. In **Ways out of the shortage**, compare the rows. Raising the node limit to 50 still leaves 5,100 players waiting. Moving the console release costs no extra Azure limit. Press **Use this** on that row.
3. Press **Protect running matches from eviction**. That solves one problem and makes another: **The node update stops half way**.
4. Press **Pause node updates for this window**. The verdict turns to **Go**, on one condition: 303 more new servers must start before the PC release.
5. Press **Write the run sheet** for the order of the day, with the commands for those servers.

## What it does

| Part | What it does |
|---|---|
| Verdict and problems | Counts the players hit by each problem and offers changes to the files |
| The day, hour by hour | Stores, old servers and node updates above the servers in use and the limit |
| Ways out of the shortage | Works the whole day out again for each choice, with players waiting, nodes and cost |
| Check your own patch day | The same check on a pasted release plan, Agones fleets and Terraform |
| Run sheet | Times, commands and the point after which there is no way back |

## Why it is built this way

- **The last store decides, not the first.** Old servers may go when the last old client is refused. If both builds speak the same protocol, no overlap is needed and the app says so.
- **Running matches count too.** After a switch, old servers stay busy for up to one full match. The app assumes the longest match, so the peak is a cautious number.
- **A node is not empty space.** Servers per node are counted after what AKS reserves, daemonsets and the Agones sidecar. CPU, memory or the pod limit decides, whichever runs out first.
- **A node update needs time and room.** The app checks the drain wait, the extra nodes of `max_surge` and the length of the update window. Changing only the wait can move the failure, so the app offers that button only if the update then fits.
- **Terraform is not the only limit.** The pool can grow to `max_count` or to the Azure vCPU limit, whichever is lower. Raising one alone may not help.

![After three changes: the matches are protected, but the node update would stop half way](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patch-day-server-overlap/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: files, undo, timeline] -->|three files| A[FastAPI]
  A --> F[files.py: read and check]
  F --> S[sim.py: the day in five-minute steps]
  S --> P[plan.py: problems, choices, edits]
  P -->|edited files| F
  P --> R[Run sheet]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, uvicorn |
| Readers | `PyYAML` for the plan and the Agones fleets, `python-hcl2` for Terraform |
| Screen | HTML, CSS and JavaScript, with the timeline drawn as SVG |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/patch-day-server-overlap
pip install -e ".[dev]"
pytest -q
uvicorn patchday.main:app --port 8080
```

## Technical details

- **Privacy:** the server keeps no files. Your text stays in the browser tab and is sent with each check.
- **Model:** players follow the hourly curve in the plan. Old clients update at an even pace until they are refused. Matches are full. One region, one node pool.
- **Not modelled:** the minutes a new node takes to start (the app names the largest sudden jump instead), node start times inside an update, separate queues for each platform.
- **Sources of the rules:** AKS documentation for reserved CPU and memory and for the 30-minute drain default, Agones documentation for buffers and eviction. The sidecar's 30m CPU is taken from the Agones Helm default.
- **Read from Terraform:** the first node pool and the weekly or daily node update window. D, E and F sizes. Variables and modules are not followed.
- **Limits:** 60,000 characters per file, 8 platforms, a window of up to 96 hours.
- **Tests:** servers per node, the evening peak and the lockout are checked against numbers worked out by hand.
- **Not included:** a connection to Azure or a cluster, live player numbers, sign-in. The run sheet runs nothing.
