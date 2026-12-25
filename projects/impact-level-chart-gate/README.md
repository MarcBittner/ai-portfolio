# Release gate for three impact levels

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://impact-level-chart-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![Pydantic](https://img.shields.io/badge/Pydantic-e92063)
![Helm](https://img.shields.io/badge/Helm-0f1689)

A team releases one mapping platform to three government cloud levels, IL2, IL4 and IL5, and the higher levels have stricter rules. This app shows what would stop a change at each level before it moves up. It also estimates what each level costs to run.

**Live demo: [impact-level-chart-gate-demo.tanglement.dev](https://impact-level-chart-gate-demo.tanglement.dev)**

All data, images and prices are invented.

![Release path for the three levels with gate findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/impact-level-chart-gate/docs/main.webp)

## Try it

1. Press **Reset sample data**. Under **Proposed change** pick **Debug shortcut: privileged map server** and press **Render and check**. All three levels are blocked, with findings HARD-01 and HARD-02.
2. Pick **Hotfix image with a tag and no digest** and press **Render and check**. IL2 passes with warnings. IL4 and IL5 are blocked.
3. Pick **Map server 11.4.0 upgrade**, press **Render and check**, then "Promote to IL4". It is refused. Press "Deploy to IL2", "Promote to IL4" and "Promote to IL5": each level now runs r2.
4. Press "Roll back IL5". IL5 returns to the baseline release, and the pipeline log records it.
5. Under **Impact level** keep IL2 and press "Apply suggested sizing to IL2". The IL2 monthly estimate falls from $713 to $450. **Download workload spec (CSV)** saves the sheet for that level.

## What it does

| Part | What it does |
|---|---|
| Change request | Offers six sample changes as Helm values, which you can edit before checking |
| Release path | Shows what each level runs, with buttons to deploy, promote and roll back |
| Gate findings | Lists each finding with its level, rule, object and fix, and shows the rendered manifests |
| Cloud usage profile and tagging | Compares requested CPU and memory with sample use, estimates a monthly cost and shows the cost tags |
| Pipeline log | Lists the newest 30 releases, resizes and rollbacks since the last reset |

## Why it is built this way

- **The checks read the output of `helm template`.** The app renders the chart with the base values, the level file, the level's sizing and your override, then runs 16 rules on the result. Limit: they are themed hardening checks, not a STIG scan.
- **A rule blocks or warns by level.** Read-only root filesystem, image digest, mounted service account token, default-deny network policy and two replicas warn on IL2 and block on IL4 and IL5. The other 11 block on all three. The container checks cover Deployments, StatefulSets and DaemonSets, and do not read init containers. Limit: the level list is written in the code, and the screen cannot change it.
- **A deploy to a higher level needs the override already running one level below.** IL4 is compared with IL2, and IL5 with IL4, and then the gate runs again. An override that is only comments or `{}` counts as empty, and spaces at the ends are ignored. Limit: it compares the override text, not the rendered output, and a rollback skips both checks.
- **The shipped chart takes passwords by reference.** It renders ExternalSecret objects that point at the store named for the level, and the gate rejects another store name. Limit: the plain text check looks only at variable names such as PASSWORD or TOKEN, so a value under DB_PWD passes.

![Gate findings for a change that fails on the higher levels](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/impact-level-chart-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[One HTML page] --> API[FastAPI]
  API --> Helm[helm template]
  Chart[Chart and level values] --> Helm
  Helm --> Rules[16 rules]
  Rules --> History[Release history in memory]
  Helm --> Usage[Cost estimate and CSV]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Web | FastAPI, Pydantic |
| Rendering | Helm 3, PyYAML |
| Page | One HTML file, no build step |
| Storage | None, history is held in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Helm 3 on your path.

```bash
cd projects/impact-level-chart-gate
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn chartgate.app:app --port 8080
```

Then open port 8080 on your machine in a browser. The container image downloads Helm 3.16.4 and checks its checksum.

## Technical details

- **Privacy:** there is no sign-in. Release history is shared by visitors, so another person can deploy or reset while you look. It is cleared on restart.
- **Limits:** the override is turned down above 4000 characters, with YAML anchors or aliases, or when it parses to something other than a mapping or nothing. Some odd values, such as a replica count that is not a number, get a server error.
- **Cost:** the unit rates, and the p95 use figures for the three shipped workloads, are invented constants. Suggested sizing is that use plus 30 percent, rounded up.
- **Data:** `charts/gis-platform` holds the chart, a base values file and one file per level.
- **Tests:** they call the API, and most of them run the real `helm` program, so they fail without it.
- **Not included:** a real cluster, a real secret store, image scanning, sign-in or live cost data. A deploy or rollback only records the release.
