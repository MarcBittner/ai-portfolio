# Monitor-gated releases

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://monitor-gated-releases-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

An online marketplace sells live advice sessions by phone and chat. A bad release at the busiest
hour stops payments or calls. In this demo a release moves from dev to test to production only
while its monitors look healthy, and the old version comes back when they do not.

**Live demo: [monitor-gated-releases-demo.tanglement.dev](https://monitor-gated-releases-demo.tanglement.dev)**

The four services are invented, and the measurements are simulated.

![The release board after a rollback at evening peak](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/monitor-gated-releases/docs/main.webp)

## Try it

1. Press **Reset sample data**. With **checkout-payments** selected, type a name in **Approver**, leave **Traffic** on **Evening peak** and press **Promote to production**. It rolls back in minute 4, because failed requests pass the 2% limit. The same release had passed test.
2. Press "Build 4.8.1 with the fix", then **Promote to test**, then **Promote to production**. Production now shows 4.8.1.
3. Select **advisor-availability** and press **Promote to test**. It stops, because the monitors return no data. Press **Reinstall Datadog agent**, then **Promote to test** again.
4. Select **call-routing** and press **Promote to production**. It is refused: the database restore was last tested 47 days ago. Press **Record restore test** and promote again.
5. Press **Pipeline (Azure DevOps)** and **Monitors (Terraform)** to read the code files.

## What it does

| Part | What it does |
|---|---|
| Releases waiting | Four services with their version in dev, test and production |
| Selected service | Promote buttons, approver, traffic, and a chart for each of three monitors |
| Rollbacks and failed gates | What the monitor saw, and the version that was restored |
| Pipeline and monitor code | The two committed files, shown as text |

## Why it is built this way

- **Missing data fails a stage.** A dead monitoring agent looks like a quiet, healthy service, so both the board and `scripts/gate.py` treat silence as a failure. The script judges the monitors it finds: if one was deleted and the rest are fine, it passes.
- **A release that passed test can still be rolled back in production.** The faulty build has a connection pool that is too small, which shows only under heavy traffic. This depends on the hour: choose **Quiet morning** after a reset and the bad release gets through.
- **The board and the Terraform file share one list of services and limits.** A generator writes the 36 monitors, and a test fails when the committed file is out of date. It guards the file, not a live account where someone edits a monitor by hand.
- **Production asks for more than a passed test.** It needs an approver's name. Where a restore test is on record, that test must also be no more than 30 days old. Only call-routing has one here, so the other three services skip that check. The name is free text on the board, so it is a record and not a proof of identity.

![Failed requests climbing past the limit, minute by minute](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/monitor-gated-releases/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  A --> E[Promotion rules and simulated metrics]
  C[Service list and limits] --> E
  C --> G[Terraform generator] --> T[terraform/monitors.tf]
  P[azure-pipelines.yml] -->|after each deploy| S[scripts/gate.py]
  S -->|reads monitor state| D[Datadog API]
```

## Stack

| Layer | Choice |
|---|---|
| Board | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with an inline script |
| Monitors | Terraform for Datadog, written by `src/releasegate/emit.py` |
| Pipeline | Azure DevOps YAML that deploys with CodeDeploy |
| Tests | pytest, with a local stand-in for the monitor API |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/monitor-gated-releases
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
python -m releasegate   # http://localhost:8080
```

## Technical details

- **Watching:** each promotion on the board is checked for ten simulated minutes, against failed requests, p95 response time and healthy hosts. The result appears at once.
- **Pipeline file:** it builds, then goes through dev, test and prod. Each stage saves the current revision, deploys, runs the gate, and deploys the saved revision again if a step fails.
- **Gate script:** ten checks, a minute apart by default. A monitor may be OK or Warn. Another state, an unreadable API or no matching monitor ends with exit code 1.
- **Not proven here:** the pipeline has not been run in Azure DevOps, and the monitors have not been applied to an account.
- **Privacy:** there is no sign-in. Visitors share one board, including the names they type, until a reset or restart.
- **Tests:** the promotion rules, the API, the gate script, the generated file and the shape of the pipeline file.
- **Not included:** the four services and the servers they would run on.
