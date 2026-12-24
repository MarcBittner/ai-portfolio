# Hotfix hold check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hotfix-hold-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

An engineer on call fixes production by hand at night. Argo CD keeps the cluster equal to Git, so
that fix can vanish after seconds, or hours later. This app replays the command first, shows what
will undo it and when, and writes the runbook that lasts.

**Live demo: [hotfix-hold-check-demo.tanglement.dev](https://hotfix-hold-check-demo.tanglement.dev)**

All applications, incidents and registries are invented.

![A memory fix that lasts five seconds, and six ways to ship it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hotfix-hold-check/docs/screenshot.png)

## Try it

1. The page opens on **KubeContainerOOMKilled**. The verdict reads **This fix lasts 5 s**: self-heal puts the old memory limit back. The recommended plan is **Hold this one app, run it, merge it**.
2. Under **Ways to ship it**, press **Pause the app, run it, merge it**. The usual trick fails: at 03:12:05 the parent app `prod-root` switches auto-sync on again.
3. Untick **Allow skip-reconcile (alpha)**. The advice moves to pausing the parent, and names the price. Set **Emergency review takes** to 5 and press Enter: now the advice is **Merge it first**.
4. Open **TriageQueueAgeHigh**. The autoscaler takes 14 workers back to 8, and no order of steps helps. Press **Use this command instead** to raise the autoscaler limits, and a plan holds.
5. Open **CaseApiPoolExhausted**. The verdict reads **This fix lasts** 2 h 51 min. A change freeze protects it until 06:00, then Argo CD removes it while the running pods still look healthy.

## What it does

| Part | What it does |
|---|---|
| The fix | Takes real `kubectl` commands and says how long their effect lasts |
| Ways to ship it | Plays up to six runbooks over 24 hours and recommends one, with the reason |
| Runbook | Shows the exact commands. Edit them and press **Run this runbook** |
| The hotfix branch | The same change as a diff on your Git manifests |
| Emergency change record | Ticket text, with how long the cluster differs from Git |
| Check your own application | Paste your own objects and manifests, and set the timings |

## Why it is built this way

- **The merge rules are checked against the real ones.** Kubernetes merges some lists by key and replaces others whole. So an added variable stays, unreported. 200 generated cases carry the answers of the Argo CD 3.6.7 and Kubernetes libraries, and the tests must agree with all of them. The limit: they cover four kinds of object, client-side apply only.
- **Plans are played, not looked up.** One simulator runs the runbook against Argo CD, the autoscaler and sync windows. The limit: a rollout takes no time here, so add yours.
- **A plan holds only when it ends clean.** The fix must stay for 24 hours, be in Git, and leave auto-sync as it was. The limit: one later merge and one later release are played, at times you set.
- **The least invasive plan wins.** No pause beats pausing one app, and that beats pausing the parent. That order is a judgement, not an Argo CD rule.
- **The boundary policy comes before speed.** A fix that brings an image from an unlisted registry, drops a digest, weakens a container or writes a secret in plain text gets no recommendation. Older faults are not reported.

![Two plans that hold, the runbook, and what happens second by second](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hotfix-hold-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: React] -->|fix, manifests, timings| A[FastAPI]
  A --> P[Command and YAML readers]
  P --> M[Three-way merge]
  M --> S[24-hour simulator]
  W[Sync windows] --> S
  S --> R[Plan ranking and change record]
  P --> G[Git diff writer]
  G --> S
  P --> C[Boundary policy]
  C --> R
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| Engine and API | Python 3.11, FastAPI, Pydantic, PyYAML |
| Front end | React 19, TypeScript, Vite |
| Tests | pytest, Vitest, and a Go program that asks the real libraries |

## Run it

Needs Docker, or Python 3.11 and Node 22.

```bash
docker build -t hotfix-hold-check .
docker run -p 8080:8080 hotfix-hold-check
```

Tests, from this folder:

```bash
pip install -e ".[dev]" && pytest -q
cd web && npm ci && npm test
```

## Technical details

- **Privacy:** the server keeps nothing between requests and connects to no cluster. Secret objects are refused.
- **Commands read:** `kubectl` set image, set env, set resources, scale, patch, rollout undo, rollout restart, annotate, label and delete; `argocd app` set, sync, rollback and get --refresh; `git merge hotfix`, `git revert HEAD` and `wait`. Other commands, unknown flags and pipes are refused with a reason. So are common mistakes a cluster rejects, such as `memory=2GB`.
- **Assumed timings:** commands run 10 seconds apart, self-heal reacts after 5 seconds, Argo CD sees a merge within 3 minutes, the autoscaler acts after 15 seconds.
- **Not included:** ApplicationSets, sync waves and hooks, Helm or Kustomize rendering, jq rules beyond a plain path, and the time a rollout takes. The autoscaler wants the same replica count all day. Server-side apply uses the client-side rules, and the page says so.
- **Limits:** 80 kB for each manifest box, 40 commands for each runbook, no YAML aliases.
- **Refresh the library cases:** in `tests/oracle`, run `python make_cases.py 220 1 | go run . > cases.json`.
