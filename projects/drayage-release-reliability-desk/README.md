# Release and reliability desk for a container trucking platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drayage-release-reliability-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Dispatchers book loads, drivers send status and terminals say which boxes are ready, so a bad software
release stops real work. This page shows whether each waiting release is safe to ship and whether the
platform could recover from losing a region.

**Live demo: [drayage-release-reliability-desk-demo.tanglement.dev](https://drayage-release-reliability-desk-demo.tanglement.dev)**

All services, releases and traffic are invented, and the cluster is simulated.

![Main screen with uptime targets and the release queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drayage-release-reliability-desk/docs/main.webp)

## Try it

1. Press **Reset demo**. With **R-481** selected, press **Run release checks**. The image scan blocks it. Choose **R-482** and check it: a password written into its manifest blocks it.
2. Choose **R-483**, press **Run release checks**, then **Deploy canary**. It passes the checks, fails on canary traffic and rolls back. The load booking alert turns to page and an incident opens.
3. Check **R-484**: the feature is frozen because its service has spent its error budget. Check **R-485**, a reliability fix, then press **Deploy canary**. It ships and the burn rate falls.
4. Under **Incidents**, type a cause of at least 10 characters in **Cause and fix** and press **Close incident**.
5. Press **Run failover drill**. Set **Standby cluster** to "Scaled to zero (cheaper)" and **Database replica** to the lagging choice, run again, and both are missed.

## What it does

| Part | What it does |
|---|---|
| Uptime targets (SLOs) | Target, last 30 days, error budget left, burn rate and alert for three services |
| Release queue | Five releases with their checks and canary result |
| Incidents | Opened by a failed canary and closed with a note |
| Region failover drill | Compares recovery time and data at risk with their targets |
| Audit evidence | Lists checks, rollouts, incidents and drills, with a download |

## Why it is built this way

- **A release must pass its checks before it can deploy.** An unchecked or blocked release gets a refusal. Limit: the scan findings and canary numbers are sample data, not a real scanner or cluster.
- **A spent error budget freezes features, not reliability fixes.** So the freeze cannot block its own cure. Limit: "reliability fix" is a label on the release, and nothing checks what the change does.
- **The canary is judged by fixed limits.** Error rate may be at most twice the stable rate or 0.5%, whichever is higher, and p95 latency at most 1.25 times stable. Limit: there is no minimum number of requests, and the measurements are preset.
- **The policy and secrets checks read rendered manifests.** They read the committed Helm output rather than the values files. Limit: the secrets check looks only at main container variables with names containing PASSWORD, SECRET, TOKEN, KEY or CREDENTIAL, so a password called DB_PWD would pass.
- **Actions are recorded with a SOC 2 criterion.** Release checks, rollouts, closed incidents and drills are recorded. Limit: refused actions are not recorded, and a reset or restart clears the list.

![A failed canary, rolled back with an incident](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drayage-release-reliability-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Desk in memory]
  M[Rendered manifests] --> C[Release checks]
  P[Sample platform data] --> D
  D --> C --> K[Canary verdict]
  K --> I[Incidents and evidence]
  D --> F[Failover drill]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, PyYAML |
| Page | HTML and plain JavaScript |
| Metrics | A plain text feed at `/metrics` |
| Deploy files | Helm chart, Terraform, Argo CD, pipeline and alert rules in `deploy/` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/drayage-release-reliability-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn drayrel.app:app --port 8080
```

## Technical details

- **Checks:** the image scan blocks a finding marked `critical` or `high` that has a fix, so one without a fix passes. The policy check asks for two or more replicas, a pod-level non-root setting, and for each main container an image digest, resource limits and a readiness probe entry. Init containers are not read.
- **Alerts:** a service pages when its one hour burn rate is over 14.4 or its six hour rate is over 6. A service that is not paging is marked ticket when its six hour rate is over 1.
- **Drill:** the targets are 30 minutes to recover and 5 minutes of lost data, after rounding to a tenth of a minute. The standby choice changes one step time, and the replica choice changes the data-loss figure.
- **Privacy:** state is in memory and shared by all visitors, including incident notes, so type nothing private.
- **Manifests:** the app reads committed copies of the rendered output, which `deploy/render.sh` makes with Helm.
- **Tests:** they cover a failing case for each release check, rollback, incidents, drills, the API and matching alert thresholds. The test that renders again is skipped without Helm.
- **Not included:** a real cluster, scanner or traffic, sign-in and stored history.
