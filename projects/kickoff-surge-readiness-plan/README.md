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
and tells the head of cloud operations what will break, what to change, who does it and by when.

**Live demo: [kickoff-surge-readiness-plan-demo.tanglement.dev](https://kickoff-surge-readiness-plan-demo.tanglement.dev)**

All games, services and numbers are invented.

![The evening as the files stand, with the minutes when people are turned away in red](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kickoff-surge-readiness-plan/docs/screenshot.png)

## Try it

1. The page opens on **Not ready for Fri 5 Nov**. Three services turn people away for longer than their error budgets allow.
2. Press **Double everything**, the usual quick fix. It costs more, and `gate-scan` still fails: `ticket-checkout` holds the database connections that the gates need.
3. Press **Find the smallest plan**. Six changes appear, each with an owner, a deadline and what happens if you skip it.
4. Set **Today is** to Thursday. A quota increase can no longer land, so the plan pauses `highlight-render` instead. Press **Rule out** on that change to see who pays for it. On Friday not even the gates can be saved.
5. Press **Reset sample data**, find the plan again, then press **Apply to the files and check again**. The edited files are read from scratch, and the evening holds.

## What it does

| Part | What it does |
|---|---|
| Today is, Expected turnout | Set the decision day and the crowd. The advice follows both |
| What you could do | Compares three options by failing minutes, cluster cost and the turnout they survive |
| Evening chart | Pods needed against pods ready for each service, with the reason for each failure |
| What to change, and by when | The plan, with **Rule out** and **Allow again**, and the changes that are too late |
| The change to review | A diff of the real files, to copy, download or apply |
| Note for the leadership team | The decision in plain sentences |
| Use your own files | Paste or load all four files. Errors name the file, the reason and, where known, the line |

## Why it is built this way

- **It plays the evening instead of comparing averages.** Every 15 seconds it moves the autoscaler, the scheduler, new nodes, the vCPU quota and database connections. CPU cannot read above its limit, so the autoscaler cannot see the people it turns away. The playback includes that.
- **Shared limits are part of the answer.** More pods for one service can starve another of nodes or connections. The plan weighs both, and protects the higher priority class first.
- **A deadline is a rule, not a note.** Each kind of change has a lead time in `policy.yaml`. If it cannot land before the freeze, the planner may not use it.
- **Every change has to earn its place.** The planner removes each change in turn and plays the evening again. A change that makes no difference is dropped.
- **The output is checked.** The edited files are parsed again and must equal the plan, or they are not handed out.

![The plan on Thursday, with owners, deadlines and the cost of skipping each change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kickoff-surge-readiness-plan/docs/detail.png)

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
(cd web && npm ci && npm run build && npm test)
pip install -e ".[dev]"
pytest -q
python -m uvicorn surge.main:app --port 8080
```

## Technical details

- **Privacy:** the server keeps no session and writes no file. The last few answers stay in memory until newer ones replace them or the app restarts. The browser tab holds the working copy.
- **Files read:** Deployments, `autoscaling/v2` autoscalers on CPU, KEDA `ScaledObject` with cpu and cron triggers, PriorityClasses, one EKS node group, the standard vCPU quota, and RDS instances with `max_connections`. Terraform variables are not resolved.
- **Scheduled minimums** are written as a KEDA cron trigger, so the cluster needs KEDA.
- **Capacity numbers** come from `surge.plan/` annotations: what one pod carries, how long it takes to start, and its SLO. The plan is as good as those load tests.
- **Error budget:** the SLO over 28 days, in minutes, less what is already used. A minute is bad when under 99% of its demand is served.
- **Order of preference:** a quota increase comes before pausing work, because nobody notices it. The search is step by step, so it finds a small plan, not a proven minimum.
- **Tests:** hand-worked cases for demand curves, autoscaling, connections, quota and deadlines, plus files written and read back.
- **Limits:** one node group and one game day. Turned-away people do not retry in the model, pods are packed by CPU only, and scale-down policies are ignored. Cost covers the cluster's nodes, not databases or traffic. Four files of at most 60 kB each.
- **Not included:** sign-in, live metrics, a real cloud account.
