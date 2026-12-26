# Platform cold start desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-cold-start-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5?logo=kubernetes&logoColor=white)](https://kubernetes.io/)

A platform team runs the registry, service discovery, routing and egress that all other services stand on. After a full blackout these can wait for each other for ever. This app reads the Kubernetes manifests, shows the loops, and tells the lead what to change, who can do it and which project stops.

**Live demo: [platform-cold-start-desk-demo.tanglement.dev](https://platform-cold-start-desk-demo.tanglement.dev)**

The platform, the team and the costs are invented.

![Three of fifteen services start after a blackout, with the call for this week next to it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-cold-start-desk/docs/screenshot.png)

## Try it

1. Read the red verdict: 3 of 15 services start. Press **Show what holds it**. Each link names its line in the files.
2. Cut the links by hand. In loop 1, choose the button that pulls the registry's image from `boot.example.net`, then the two that let `registry` and `security` start without the checker. A new loop appears: the moved image now needs the egress gateway, which needs the checker.
3. Press **Use the advised changes**. All 15 services come back in 6.7 minutes. Orange in the chart is time lost between two tries.
4. Under **Your team and your rules**, raise the paged nights from 2 to 4. The advice pauses another project, because one tired engineer may now help.
5. Under **Take it with you**, press **Download platform.yaml** and **Copy the note**.

## What it does

| Part | What it does |
|---|---|
| The start, minute by minute | Plays the start from empty machines and shows what each service waits for |
| What holds it | The loops, line by line, and the changes that can cut a link |
| This week | The changes, who does them, which project is held or paused, and what is given up |
| Your team and your rules | Skills, free days, paged nights, cost of a delay, and the kinds of change you accept |
| Take it with you | A note for your leadership, a diff and the changed manifests |
| Your own files | Paste, edit or choose your own manifests |

## Why it is built this way

- **The loops come from the manifests, not from a wiki.** The app reads checkers that must approve pods, image addresses, the proxy of the nodes, secret volumes, disks, devices and init containers. The limit: a call inside a program is only listed, and you tick it if the program cannot start without the answer.
- **Waiting costs more than the wait.** Kubernetes doubles the gap between tries, so a service can miss the moment its partner is up. The app plays those gaps. The limit: start times are your numbers.
- **The cheap way out has a price tag.** To let all pods pass when the signature checker is down saves 2.5 days, but then whoever stops the checker can run any image. The app rules it out until you allow it, and shows what that rule costs. The limit: it does not rate the risk.
- **The changed files are read again.** The app edits the text, reads it as new, and compares the start times with the plan. The limit: this proves the files match the plan. Only a rehearsal on an empty cluster proves the start.
- **The rules were held against a real control plane.** `tests/cluster_check.py` applies the sample to a throwaway Kubernetes 1.31 cluster. It created pods for the same 4 of 15 services as the app says, and accepted the changed files. The limit: this covers approvals and their retry gap. Image pulls and mounts follow the documented behaviour.

![The start with the advised changes, all services back in under seven minutes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-cold-start-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> F[files.py: manifests with line numbers]
  F --> R[rules.py: what each pod needs to start]
  R --> C[clock.py: start times and loops]
  C --> X[fixes.py: search for changes, edit the text]
  X --> S[staff.py: people and projects]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Vite |
| API and rules | Python 3.11, FastAPI, Pydantic, PyYAML |
| Tests | pytest, Vitest, ruff, and a separate check on a real control plane |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/platform-cold-start-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn coldstart.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server has no database and writes no file. A reload starts again with the sample.
- **Input:** up to 80 Deployments, StatefulSets and DaemonSets in 400 KB of YAML. Helm templates must be rendered first.
- **Search:** cheapest sets first. With too many sets to try, it takes one that works and says so.
- **Staffing:** one person does a change alone, within one week, in an area they know.
- **Taken as given:** the cluster's API and its saved objects are back, and service addresses are routed on each machine. Steps done by hand, such as unsealing a secret store, are not seen.
- **Not included:** a connection to a cluster, applying the changes, and sign-in. No model is used.
