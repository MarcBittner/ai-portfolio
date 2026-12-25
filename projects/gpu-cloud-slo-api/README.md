# GPU Cloud SLO API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-cloud-slo-api-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

Whoever runs a cloud of graphics processors gets warnings from servers, cards and network gear
all day, and most never hurt a customer. This app shows which warnings come before customers
lose work, lets you count only those against service targets, and says when a person should be called.

**Live demo: [gpu-cloud-slo-api-demo.tanglement.dev](https://gpu-cloud-slo-api-demo.tanglement.dev)**

The machines, warnings and failures are invented: a simulator builds 30 days of them.

![Three service level cards and the paging comparison](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-cloud-slo-api/docs/main.webp)

## Try it

1. Open the page. Each warning counts as bad time, so the three cards read "budget spent". Paging on budget burn sends 252 pages, 200 of them with no user impact.
2. Press **Keep only signals that predict user impact**. The cards read "within budget", and burn paging drops to 46 pages, none without impact. It counts 48 of 55 failures as paged, down from 54.
3. Under **Signals**, tick **System pod restarting**. It was followed by user impact 1 % of the time. Watch the **Node ready to run jobs** card change.
4. Under **Diagnose**, press **Show evidence** on the first row to see what fired on that machine around the failure.
5. Under **API for platform administrators**, press **Prometheus rules** to see alert rules for your choice.

## What it does

| Part | What it does |
|---|---|
| SLO cards | Share of good time, error budget left and an editable target for node, GPU and fabric |
| Paging, last 30 days | Compares a page on each warning with a page on budget burn |
| Signals | 12 warnings with how often each came with user impact, and a tick box to count each |
| Diagnose | The 55 failures, and any warnings found around each |
| API for platform administrators | Reliability state, alert rules and metrics for the definition on screen |

## Why it is built this way

- **A warning is recommended by what followed it, not by how severe it sounds.** It qualifies when half or more of its firings, as a rounded percentage, overlap a failure of the same kind on the same machine, or end less than an hour before one. A coincidence counts too, and the data is simulated.
- **A burn page needs a long window and a short window to burn together.** The pairs are 1 hour with 5 minutes, and 6 hours with 30 minutes. For one group and one card, burn pages less than an hour apart are merged into one.
- **Paging is judged per group of eight machines.** One broken machine counts for more there than across the 32. The cards still show shares for the whole cluster.
- **The definition travels in the request.** The server stores no settings, so two definitions can be compared side by side. A reload of the page goes back to counting each warning.

![One warning added back, with the signals table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-cloud-slo-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Seeded simulator] --> E[Signal scores, budgets, burn pages]
  B[Browser page] -->|query string| A[Go HTTP API]
  A --> E
  A --> R[Alert rules, metrics text, OpenAPI document]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Data | In memory, from a fixed seed |
| Page | One embedded HTML file with inline script |
| Container | Docker, on a distroless base image |

## Run it

Needs Go 1.22 or later. No database is required.

```bash
go test ./...
go run .
```

Then open http://localhost:8080, or the port you set in `PORT`.

## Technical details

| Request | Returns |
|---|---|
| `GET /api/v1/reliability` | Service levels, error budgets and paging quality |
| `GET /api/v1/slos`, `/signals`, `/alerts`, `/incidents`, `/incidents/{id}` | The parts on their own |
| `GET /api/v1/rules` | Rules for Prometheus, built from the chosen warnings |
| `GET /metrics` | Service level state in Prometheus text format |
| `GET /openapi.json` | The API description |

- **Parameters:** `signals`, `target_node`, `target_gpu`, `target_fabric`, `fast_burn`, `slow_burn`. On `/api/v1/reliability`, `signals=nope` or `target_gpu=100`, sent alone, gets a 400. A misspelled parameter name is ignored.
- **Data:** 32 nodes, five-minute steps, and 55 failures of which 3 get no warning by design.
- **Privacy:** there is no sign-in, and nothing about a visitor is stored.
- **Tests:** which warnings are recommended, that the choice restores budgets and cuts noise, paging that needs both windows, and the API's answers and refusals.
- **Not included:** live collection from these sources and storage. The alert rules expect a metric named `platform_signal_firing` and have not been loaded into a Prometheus server.
