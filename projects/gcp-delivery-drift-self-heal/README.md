# Platform desk: ship safely, catch drift, heal what breaks

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gcp-delivery-drift-self-heal.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small team runs a data and AI product on Google Cloud. A bad release, a setting changed by
hand or a stalled job can wake someone at night. This app plays out how a platform could
catch each one.

**Live demo: [gcp-delivery-drift-self-heal.demo.tanglement.ai](https://gcp-delivery-drift-self-heal.demo.tanglement.ai)**

The platform and its signals are invented. The app is a simulation and touches no cloud account.

![A release stopped at its gate and sent back to the previous version](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gcp-delivery-drift-self-heal/docs/main.webp)

## Try it

1. On **1 · Ship**, press `bad-release`. For `ingest-api` the canary, a trial on 10% of traffic, fails with 6.4% errors. A rollback row follows.
2. Press `failing-test`. For `ingest-api` the stages after the test are skipped, the build included.
3. Open **2 · Infrastructure as code** and press `security-slip`. The public access setting and the database recovery setting show as high risk, and an unknown bucket is left for a person.
4. Open **3 · Detect and self-heal**. Press **Orders pipeline stops loading**: it fixes itself and nobody is paged.
5. Press **The AI agent's search tool is failing**. The fix does not work, the first on-call does not answer, and the second takes it 13 minutes after detection.

## Screens

| Screen | What it does |
|---|---|
| Ship | Plays a release of one of five services through its stages and shows its pipeline file |
| Infrastructure as code | Compares the described setup with a live snapshot, plans a fix and renders `prod` or `staging` |
| Detect and self-heal | Draws an hour of a signal, lists the steps that follow an alert, and lists who can deploy what |

## Why it is built this way

- **A failing gate skips the promotion.** A failed test or a failed last gate skips the stages after it. A failed last gate also adds a rollback step. The limit: the chosen change type fixes the result, so no real traffic is measured.
- **A resource with an unknown name is kept.** The plan creates or updates the names the code describes and leaves other names for a person. The limit: resources are matched by name and not by type, only listed settings are compared, and a setting added by hand is dropped on apply without being reported.
- **A fix that does not work pages a person.** For a fix marked as working, the app checks a short window of the signal after it. A fix marked as not working pages without that check. The limit: the signals are generated, and each scenario says whether its fix works.
- **One-person services are listed.** The coverage table marks `field-app`, which one person can deploy and which has no runbook. The limit: the names come from a list written in the code.

![A failed automatic fix passed up to the second person on call](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gcp-delivery-drift-self-heal/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[Service and resource lists] --> A
  A --> P[Release simulation]
  A --> I[Drift plan and rendered code]
  A --> O[Signals, alerts and escalation]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | One static HTML file with plain inline scripting |
| State | No database, no model |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/gcp-delivery-drift-self-heal
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn platformops.api:app --port 8086
```

Then open http://localhost:8086.

## Technical details

- **Releases:** three kinds of service, a Cloud Run service, a web console and a mobile app, each with its own stages and rollback line.
- **Pipeline files:** rendered text in the form of a GitHub Actions workflow. The app does not run them.
- **Infrastructure code:** Terraform-style text for Cloud Run, BigQuery, Firestore, Cloud Storage and Vertex AI Search, rendered from one list. It is not applied, and has not been checked with Terraform.
- **Environments:** `staging` adds the prefix `stg-` and scales maximum instances to a quarter, rounded down and at least 1.
- **Alerts:** a rule fires when its threshold is passed for 3 minutes. The pager has three levels: primary, secondary and engineering manager.
- **Data:** the snapshot of what is live and the hour of signals are generated in code, so a run repeats.
- **Not included:** reading Cloud Monitoring or Google APIs, real deploys, sign-in and real paging.
