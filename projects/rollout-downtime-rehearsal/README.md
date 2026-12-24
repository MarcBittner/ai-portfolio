# Rollout Downtime Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rollout-downtime-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A platform team approves small changes to how services are deployed. Some of them drop customer
requests, and nobody sees it until the busy morning. This app plays the deploy second by second
before it happens, says ship, wait or do not merge, and writes the fix into the manifest.

**Live demo: [rollout-downtime-rehearsal-demo.tanglement.dev](https://rollout-downtime-rehearsal-demo.tanglement.dev)**

All services, traffic and pull requests are invented.

![A version bump that would drop 102,472 requests at 08:00](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rollout-downtime-rehearsal/docs/screenshot.png)

## Try it

1. Open **Bump load-board-api to 4.18.0** (#412). It only changes the image, yet at 08:00 it drops 102,472 requests: Git says 4 replicas, the autoscaler runs 13, and the sync stops nine of them.
2. Press **See why and fix it**, then **Apply fix** on *The sync overwrites the autoscaler*. The loss falls to 12,813. Then press **Apply all** 3 fixes and read the change in the **Diff**.
3. 7,000 still fail. The pods being replaced run the old template, so no fix in this change reaches them. Press **02** under *Deploy at*: 210 fail, within the limit of 300. Ship it then.
4. Go back to **08** and press **The one after it**. The next deploy drops nothing in the rush hour.
5. Press **Returns errors**. A bad version costs 40,320 requests before the rollback. **Apply fix** makes the rollout wait for the alert: 8,400.

## What it does

| Part | What it does |
|---|---|
| Open pull requests | Five changes with a decision for the chosen hour. They cover an autoscaler, a liveness probe, database connections, long requests, and one that is fine |
| Deploy at | Rehearses the 24 hours of a day and marks the ones where the change fits |
| What happens | Capacity, traffic, failed requests and every pod on one time axis |
| Why, and what to change | Each cause with its arithmetic, a fix, and what that fix saves on its own |
| What if the new version is broken? | A version that stays unready or returns errors, with or without automatic rollback |
| Edit manifests | Paste or open your own Deployment, HorizontalPodAutoscaler and Argo CD Application |
| Service facts | Boot time, load, connections and traffic. Boot and warm-up can be read from a startup log |

## Why it is built this way

- **The rollout steps match a recorded control plane.** `tools/record_rollouts.py` drove Kubernetes 1.32 through 17 rollouts, one event at a time. The tests replay those events and expect the same ReplicaSet sizes. Probe timing, traffic and shutdown are a model, not a recording.
- **Old and new pods follow different templates.** A preStop hook added today protects the next deploy, not this one. The app rehearses both. It cannot help the first deploy, so it says that the hour is what is left.
- **A fix is measured by a second rehearsal.** It is applied to a copy and played again, and the number next to it is the difference. Savings of single fixes overlap, so they do not add up.
- **Pods that shut down still hold connections.** Kubernetes does not count them in `maxSurge`. The rehearsal does count their PostgreSQL connections, and assumes a full pool per pod.
- **Fixes edit your text in place.** Comments and order stay, except inside a block that a fix replaces. The result is parsed again and refused unless it equals the old manifest plus the edit.

![The fixed change with a broken version and its rollback](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rollout-downtime-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|manifests, facts, hour| A[FastAPI]
  A --> M[Manifest reader]
  M --> S[Second by second simulator]
  C[Deployment controller rules] --> S
  S --> D[Findings and decision]
  D -->|edits| Y[YAML editor] --> M
  R[Recorded control plane events] -.->|tests| C
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic, PyYAML |
| Front end | TypeScript, React 18, Vite, hand-drawn SVG |
| Tests | pytest, Vitest, ruff |

## Run it

Needs Docker.

```bash
docker build -t rollout-downtime-rehearsal .
docker run --rm -p 8080:8080 rollout-downtime-rehearsal
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server keeps nothing between requests. Your manifest stays in your browser tab, also after a reload, so visitors do not see each other's work. **Reset sample data** starts over.
- **What is modelled:** probe timing, `maxSurge` and `maxUnavailable` rounding, `minReadySeconds`, the progress deadline, Recreate, restart back-off, autoscaler steps, endpoint delay, preStop, grace period, cold pods and database connections.
- **What is simplified:** traffic is constant within an hour and shared evenly. Requests above a pod's capacity count as failed instead of queueing. The autoscaler sees at most 100% CPU per pod. Node capacity is part of the *Schedule and pull* time. Only the first container is read.
- **Limits:** one Deployment at a time, up to 60 replicas and one hour, plain YAML without aliases or Helm templates. A rehearsal that needs more than 15 seconds is refused with a reason. The answer is as good as the service facts you give it.
- **Tests:** rollouts worked out by hand, the recorded control plane events, YAML edits, wrong input and the numbers in *Try it*.
- **Not included:** a connection to a cluster, Git or a monitoring tool, sign-in, and saved work.
