# Ship a release at midday without users seeing errors

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://midday-release-rehearsal.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Ansible](https://img.shields.io/badge/Ansible-2.18-EE0000?logo=ansible&logoColor=white)](https://docs.ansible.com/)
[![Prometheus 3.5](https://img.shields.io/badge/Prometheus-3.5-E6522C?logo=prometheus&logoColor=white)](https://prometheus.io/)

A team wants to put a new version of its service live while people are using it. This app updates
eight small servers a few at a time, stops when the new version misbehaves, puts the old one back,
and says how many requests failed.

**Live demo: [midday-release-rehearsal.demo.tanglement.ai](https://midday-release-rehearsal.demo.tanglement.ai)**

The servers, visitors and faults are made up.

![A release stopped at the first batch, with the fleet, the errors and the evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/midday-rolling-release-rehearsal/docs/screenshot.png)

## Try it

1. Keep **1 order in 4 fails, server says it is fine** and press **Roll out**. Two boxes turn to 2.4. The answer is **No. Stopped at batch 1 of 4**, and 2 servers are rolled back. Below are the alert, the playbook task and the log line.
2. Press **Compare with all at once**. Failed requests appear side by side. With all eight at once, there are thousands.
3. Choose **Nothing is wrong** and press **Roll out**: **Yes. All 8 servers run 2.4**. Press it again: **Nothing changed**.
4. Choose **Memory slowly grows**, set **Watch each batch for** to **3 s** and press **Roll out**. It ships, then the memory alert fires. With **15 s** it stops at batch 1.

A run takes one to two minutes. **Take the tour** guides you in four steps.

## What it does

| Part | What it does |
|---|---|
| Your release and plan | Picks the fault, batch size, drain wait, watch time and failure limit |
| Fleet | Eight boxes with version and whether each is serving, live |
| Charts | Failed requests and slow orders, second by second |
| Evidence | The alert, the failed task, a log line, and the counts from two sources |
| Compare | The same release with all eight at once |
| Reset sample data | Puts your fleet back to release 2.3 |

## Who runs it this way

- Ansible batches updates with [`serial`](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html) and aborts with [`max_fail_percentage`](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html).
- A [Prometheus alerting rule](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) with `for` fires only after the condition has held.
- AWS DevOps Guidance advises [automatic rollback for failed deployments](https://docs.aws.amazon.com/wellarchitected/latest/devops-guidance/dl.ads.2-implement-automatic-rollbacks-for-failed-deployments.html).
- The Google SRE Workbook [compares the new version with the old one](https://sre.google/workbook/canarying-releases/) on part of the traffic.

## Why it is built this way

- **A healthy check is not enough.** A Prometheus rule compares the error rate of the new version with the old one over the same 3 seconds.
- **Too little traffic is not a pass.** The gate needs 80 requests on the new version while it watches, and otherwise says it cannot tell.
- **Stopping a server can cut people off.** It first leaves the balancer and finishes its requests. With **0 s**, requests fail and the page says so.
- **The way back is its own playbook.** `rollback.yml` restores servers that are out of service first, so capacity does not drop further. It also repairs a run that was broken off.
- **Every count is checked twice.** The page counts the balancer's request log and shows Prometheus' totals beside it.

![The comparison of all at once with the chosen plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/midday-rolling-release-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> L[lab.py]
  L --> P[ansible-playbook]
  L --> T[Balancer and traffic]
  T --> S[8 server processes]
  P --> T
  P --> S
  M[Prometheus] --> T
  M --> S
  P -->|may the batch stay?| M
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS, JavaScript and SVG |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Rollout | ansible-core 2.18 with local connection and small modules of our own |
| Monitoring | Prometheus 3.5 with two alert rules |
| Balancer | A small one of our own, in Python |
| Tests | pytest with real playbook runs, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Linux, Python 3.11 and a Prometheus 3.5 binary.

```bash
cd projects/midday-rolling-release-rehearsal
python3.11 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
export PROMETHEUS_BIN=/path/to/prometheus
pytest
python -m rollout
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the browser keeps a random id so your fleet stays yours. The server holds it in memory until a restart.
- **Limits:** one rehearsal runs at a time for all visitors. A playbook run is stopped after 420 s. Highest memory seen on the demo server: 280 MiB, sampled during runs, under a 512 MiB limit and 0.75 CPU.
- **Data:** all traffic and faults are made up, at 160 requests a second.
- **Tests:** real runs cover each fault, draining, the minimum of 4 serving, rollback, a broken-off run and running twice.
- **Assumptions:** releases are files on a server, and old and new can serve side by side.
- **Left out:** a real AWS account, Kubernetes, sign-in, and playbooks or commands typed by a visitor.
- **Main choice:** a real Ansible run against real processes. Not taken: a scripted animation of a rollout.
- **At ten times the size:** a managed load balancer, Prometheus finding targets by itself, and more parallel Ansible workers.
- **People's data:** none is collected, so no duties arise.
- **In AWS:** [infra/main.tf](infra/main.tf) shows the same eight servers behind a load balancer. It has never been applied or validated.
