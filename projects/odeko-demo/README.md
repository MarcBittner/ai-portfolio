# Paved road for cafe services

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that adds a service needs deployment files and scaling limits, and a wrong limit
often shows only at the morning rush. This demo writes those files from a short
description, replays a simulated rush against them and works out a pretend restore time.

There is no public demo. Run it on your own machine with the commands below.

The services and traffic are invented. This is an independent demo, not tied to any company or product.

![The simulated rush paging because the pod limit is too low](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/odeko-demo/docs/main.webp)

## Try it

1. On **1. Describe**, press **Generate repo** for the filled-in order-sync service.
2. Open **2. Generated repo**, pick `k8s/hpa.yaml` and press **Open as PR diff**.
3. Open **3. Pipeline, GitOps and rush** and press **Replay morning rush**. With at most 3 pods the burn rate is 59.56, the page fires and prod shows Degraded.
4. Press **Raise HPA max to 10, regenerate and replay**. The burn rate falls to 0.46 and nothing pages.
5. Press **Run restore drill** to see 16 minutes against a 20 minute target. Tick **Oversized snapshot** and run it again: it fails.

## Screens

| Screen | What it does |
|---|---|
| Describe | Takes a description or one of three presets and the pod limit |
| Generated repo | Shows 12 files and each one as a new-file diff |
| Pipeline, GitOps and rush | Stage timeline, Argo CD tiles, plan text, rush replay and restore drill |

## How the AI is kept honest

- **A model fills in fields, templates write the files.** The optional model returns values such as name, language and database. They go through the same clean-up as the rules parser. A wrong value still gives a wrong repo.
- **The rush reads the generated files.** The pod limits come from `hpa.yaml` and the objective from `slo.yaml`. The traffic shape and the capacity of a pod are assumed, not measured.
- **The same spec gives the same bytes.** The files come from plain string templates. They are examples that have never been applied to a cloud account.
- **Without a model, the guided path still works.** A rules parser reads the description, and the page says which parser ran. The pipeline view reads the text with the rules parser even after a model was used.

![The generated repo with one file open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/odeko-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  A --> P[Rules parser or model] --> S[Service spec]
  S --> T[Templates] --> F[Repo files]
  F --> R[Rush replay]
  S --> V[Pipeline view]
  A --> D[Restore drill]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, PyYAML |
| Page | One static HTML file with inline scripts |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/odeko-demo
pip install -e '.[dev]'
pytest -q
uvicorn odeko_paved_road.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Files.** Dockerfile, Kubernetes manifests with an autoscaler, Argo CD applications for dev, staging and prod, a Terraform file, a GitHub Actions workflow and `slo.yaml`.
- **Rush.** 180 one-minute steps with a bell-shaped peak and a short spike. Pods follow the load with a 2 minute lag, at 70% target use.
- **Burn rate.** The share of failed requests divided by the error budget. Above 1 pages.
- **Restore drill.** 4 minutes plus one minute per 10 GB of snapshot. No database is restored.
- **State.** The browser holds the generated files and sends them back for the rush and the diff.
- **Simulated.** Stage times, plan text, Argo CD tiles, rush and drill.
- **Known limits.** Each Terraform file declares its own network and cluster, so two services would clash. The access role names a namespace that the deployments do not use.
