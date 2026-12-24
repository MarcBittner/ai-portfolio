# Kickoff surge readiness plan

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://kickoff-surge-readiness-plan-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Thousands of school games kick off at the same minute, and streaming and ticketing must carry them all.
This app reads the team's own Kubernetes, Terraform and policy files, plays the evening through before it happens,
and tells the head of cloud operations what will break, what to change and by when.

**Live demo: [kickoff-surge-readiness-plan-demo.tanglement.dev](https://kickoff-surge-readiness-plan-demo.tanglement.dev)**

All data is invented.

![The evening as the files stand, with the minutes when people are turned away in red](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kickoff-surge-readiness-plan/docs/screenshot.png)

## Try it

1. The page opens on **Not ready for Fri 5 Nov**. Three services turn people away for longer than their error budgets allow.
2. Press **Double everything**. It costs more, and `gate-scan` still fails for 20 minutes: `ticket-checkout` holds the database connections that the gates need.
3. Press **Find the smallest plan**. Six changes appear, each with who makes it, when it must start and what happens if you skip it.
4. Set **Today is** to Thursday. A quota increase can no longer land, so the plan pauses `highlight-render` instead. Press **Rule out** on that change and `stream-packager` breaks its budget. On Friday it is too late to save the gates.
5. Press **Reset sample data**, find the plan again and press **Apply to the files and check again**. The edited files are read from scratch: ready, with 6 failing minutes that the error budget covers.

## What it does

| Part | What it does |
|---|---|
| Today is, Expected turnout | The decision day and the crowd. The advice follows both |
| What you could do | Three options: failing minutes, cost and the turnout they survive |
| Pods needed, Pods ready | A strip for each service, failing minutes in red, and the reason |
| What to change, and by when | The plan, with **Rule out** and **Allow again**, and the changes that are too late |
| The change to review | A diff to copy, download or apply |
| Note for the leadership team | The decision in plain sentences |
| Use your own files | Paste or load your files. Errors give the reason, and the line where known |

## Why it is built this way

- **It plays a model of the evening, not averages.** In steps of 15 seconds it moves the autoscaler, the scheduler, new nodes, the vCPU quota and database connections. CPU cannot read above its limit, so the autoscaler does not see the people it turns away..
- **Shared limits are part of the answer.** More pods for one service can starve another of nodes or connections. The plan protects the higher priority class first. It knows nodes and `max_connections`, not other shared limits.
- **A deadline is a rule, not a note.** Each kind of change has a lead time in `policy.yaml`. If it cannot land before the freeze, the planner may not use it. It skips weekends, not public holidays.
- **Every change has to earn its place.** The planner removes each change in turn and plays the evening again. If nothing gets worse, the change is dropped. Some matter only with the headroom, and the table says so.
- **The output is checked.** The edited files are parsed again. Pods, pools, nodes, quota and connections must equal the plan, or no file is handed out. Nothing is checked against a cluster.

![The plan on Thursday: six changes with owner, deadline and what skipping each one does](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kickoff-surge-readiness-plan/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|four files, day, turnout| A[FastAPI]
  A --> R[read.py: YAML, HCL, CSV]
  R --> S[simulate.py: the evening in 15 s steps]
  R --> P[plan.py: search, deadlines, pruning]
  P <--> S
  P --> W[render.py: edit files, read back, diff]
  W --> B
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| File formats | PyYAML, python-hcl2 |
| Screen | React 18, TypeScript, Vite, hand-drawn SVG |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/kickoff-surge-readiness-plan
cd web
npm ci
npm run build
npm test
cd ..
pip install -e ".[dev]"
pytest -q
python -m uvicorn surge.main:app --port 8080
```

## Technical details

- **Privacy:** the server writes no file. The last few answers stay in memory. The browser tab keeps your copy.
- **Files read:** Deployments, `autoscaling/v2` autoscalers on CPU, KEDA `ScaledObject`, PriorityClasses, one EKS node group, the vCPU quota, and RDS `max_connections`. Terraform variables are not resolved.
- **Scheduled minimums** are KEDA cron triggers: the cluster needs KEDA.
- **Capacity numbers** come from `surge.plan/` annotations.
- **Error budget:** the SLO over 28 days, in minutes, less what is already used. A minute is bad when under 99% of its demand is served.
- **Order of preference:** a quota increase comes before pausing work, even where pausing is cheaper. The search is step by step: a small plan, not a proven minimum.
- **Tests:** cases worked out by hand for each limit and deadline.
- **Limits:** one node group and one game day. Turned-away people do not retry. Pods are packed by CPU only. Cost covers nodes only. Four files, at most 60 kB each.
- **Not included:** sign-in, live metrics, a real cloud account.
