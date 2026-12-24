# Shared release window desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-release-window-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Several teams put changes into the same night. Each pipeline passed on its own, but nobody checked
the changes against each other. This desk reads the real files, finds an order that is safe, says
what has to wait, and works out how to back out when a step fails.

**Live demo: [shared-release-window-desk-demo.tanglement.dev](https://shared-release-window-desk-demo.tanglement.dev)**

All teams, clusters and changes are invented.

![Eight changes in the queue, with the steps that go wrong marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-release-window-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Eight pipelines are green, and five steps go wrong in the queued order. The first is **Upgrade AKS to 1.32**: its node drain hangs, and the lines that cause it are shown.
2. Press **Show the safe plan**. Five changes go and three wait, each with its reason. The upgrade now runs last.
3. Press **Start the window**, then **It failed** on the Payments API. The desk says what to take back and when that is done.
4. Press **Take it back and plan the rest**. The cluster upgrade is called off too, because it needed the Payments release to clear the drain.
5. Press **Back to planning** and set **Window minutes** to `150`. The metrics collector no longer fits and waits, because its priority is lower.

## Screens

| Screen | What it does |
|---|---|
| As queued | Every change in the order it was handed in, what goes wrong and the lines that prove it. Move, edit, add or remove changes |
| Safe plan | A timeline per cluster, the reason for the order, and what waits |
| Live clusters | The running state the changes are checked against. Paste your own |
| The window | One step at a time, with recovery after a failure and a record to copy for the handover |

## Why it is built this way

- **It reads the files, not a form.** Terraform plan JSON, CloudFormation change sets, Kubernetes manifests and SQL migrations are all turned into the same thing: what a change writes, creates and removes.
- **Order is searched, not guessed.** The desk builds the state of production after each set of changes and grows the plan one safe step at a time. It picks the most "must go" changes, then "should go", then "could wait", then the earliest finish. A test compares the result with trying every order.
- **The way back is part of the plan.** A step may start only if it can finish and be undone before the window closes. A step that would stop an earlier release from being rolled back waits, unless you switch off **Keep a way back for every release**.
- **Recovery uses the same rules.** After a failure it looks for the shortest safe undo order. If there is none, it says why and which other changes must stay in place for the repair.
- **What it cannot read is held.** A broken file or an unknown SQL statement never counts as safe.

![The safe plan, with the timeline and the changes that wait](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-release-window-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, holds the window] -->|whole window as JSON| A[FastAPI]
  A --> R[artefacts.py reads each file]
  R --> W[world.py: state after any set of changes, and the rules]
  W --> P[planner.py: safe order, holds, recovery]
  P -->|answer with file and line| B
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic, PyYAML |
| Page | TypeScript, React 18, Vite |
| Storage | None on the server. The window stays in the browser tab |
| Tests | pytest and Vitest |

## Run it

Needs Docker.

```bash
docker build -t shared-release-window-desk .
docker run -p 8080:8080 shared-release-window-desk
```

Then open `http://localhost:8080`.

## Technical details

- **What it checks:** disruption budgets that block a node drain, Kubernetes API versions the cluster does not serve, version skew, deleted resources and columns still in use, pod requests against node capacity, two pipelines writing one object, and saved Terraform plans that go stale.
- **Columns:** a workload declares the columns it reads in the annotation `release-window/db-columns`. Without it, a dropped column cannot be tied to a service.
- **Privacy:** pasted text is checked in memory and not stored on the server. Visitors do not see each other's windows.
- **Limits:** ten changes and five clusters per window, 200,000 characters per file. Capacity is a total per cluster, so it does not see how pods are packed onto nodes. Times are the ones you enter. During the window, steps that overlap are confirmed one by one.
- **Tests:** each rule has small cases worked out by hand, and the sample window is one of them.
- **Not included:** connections to a cluster, a cloud account or a pipeline. ARM templates are not read, and Helm charts must be rendered to manifests first. The desk applies nothing.
