# First bell connection gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://first-bell-connection-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A web filter for schools is slow on Monday morning, so an engineer lets it start more servers.
Each new server takes connections from a database that other services share, and those fail instead.
This check reads the real configuration files, replays the morning, and says whether the change may ship.

**Live demo: [first-bell-connection-gate-demo.tanglement.dev](https://first-bell-connection-gate-demo.tanglement.dev)**

The services, files and traffic are invented.

![The change is held: the database runs out of connections at 08:39](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/first-bell-connection-gate/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. A pull request raises `maxReplicas` from 14 to 30. The answer is **Hold**: connections run out at 08:39, `classroom-api` answers 400 of 700 requests a second, and `overnight-risk-digest` does not run.
2. Press **Compare the four fixes**. Only **Put a pooler in front** may ship without a condition. Capping the autoscaler leaves the filter short of processor time, and raising the limit is still 10 connections short.
3. The change is live and it is 08:52. Press **Shrink the pool at once**. The rollout hangs, because new pods wait for connections that the old pods hold.
4. Press **Cap first, then the pooler**. The cap frees connections, the rollout goes through, and everybody is served from 08:57.
5. In **Put a pooler in front**, press **Apply to the files**. The answer turns to **Ship**. Set **Traffic** to 150% and it is held again.

## What it does

| Part | What it does |
|---|---|
| The change under review | Changed lines, answer, and who pays |
| Database connections | Who holds them through the morning, and how many are asked for but not there |
| Before school: which fix may ship? | Four fixes, each written into the files and replayed |
| If it is already live: what do you do first? | The fixes as timed steps, and what each plan loses |
| The sum behind it | Pods times connections, against the limit |
| The files, and yours | Edit them or check your own |
| Comment for the pull request | The answer as Markdown |

## Why it is built this way

- **Two limits are checked together.** Too many connections and others are refused. Too few pods and requests wait. A fix must pass both. The limit: time per request is a fixed input.
- **The autoscaler and the rollout follow the Kubernetes rules.** The replay uses the published CPU formula, its tolerance, the step limits, `maxSurge` and `maxUnavailable`. So a rollout can hang here too. The limit: it replays CPU targets only, and it assumes free nodes.
- **A fix is a change to your file.** The value is replaced in place, so comments and order stay. The limit: the value must stand in the file itself.
- **It gives no answer when a file is unclear.** A missing profile, a secret as pool size or a second metric gives **No answer** with the reason. The limit: settings under other names than `DB_POOL_SIZE` need `connections_per_pod` in the profile.

![Cap first, then the pooler: the order that recovers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/first-bell-connection-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page holds the files] --> A[main.py: FastAPI]
  C[Pipeline: python -m bellgate] --> G
  A --> G[gate.py: hold, condition or ship]
  G --> F[files.py: manifests, Terraform, traffic]
  G --> L[budget.py: the sum]
  G --> R[replay.py and autoscaler.py: the morning]
  G --> X[fixes.py: edits to the files]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| File formats | PyYAML for Kubernetes manifests, python-hcl2 for Terraform |
| Page | React 18, TypeScript, Vite |
| Tests | pytest, Vitest, ruff |
| Container | Docker, one process, no database |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/first-bell-connection-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn bellgate.main:app --port 8080
```

Then open http://localhost:8080. In a pipeline, run `python -m bellgate DIR --base DIR`. It exits with 1 on a hold and 2 when files cannot be read.

## Technical details

- **Privacy:** files go to the server for the check and are not stored. The browser tab holds them.
- **Limits:** up to 40 files and 200 KB. The export covers up to 6 hours. One Cloud SQL primary, Deployments and CronJobs. Helm charts must be rendered first.
- **Assumptions:** a pod opens its whole pool at the start. A refused pod asks again every 15 seconds, while a real one can wait 5 minutes. So real recovery is slower.
- **Data:** the time a request needs comes from `profile.yaml`, which you fill from traces and a profiler.
- **Tests:** the expected numbers were worked out by hand from the sample files. Broken and hostile files are covered.
- **Left out:** node scaling, read replicas, and a database that slows under load. The files do not hold those numbers.
- **Main choice:** a replay, not only a sum. A sum cannot show a rollout that hangs.
- **At ten times the size:** read traffic from the monitoring system and check each database on its own.
- **Personal data:** none is needed, only service names and totals per second.
