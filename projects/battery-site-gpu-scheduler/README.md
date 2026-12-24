# GPU scheduler for battery-backed compute sites

[![live demo](https://img.shields.io/badge/live-demo-brightgreen)](https://battery-site-gpu-scheduler-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Some GPU sites sit behind a business and share the power that business already has. A free
GPU is no use if starting it would push the building over its limit later that day. This app
places jobs against the power forecast, watches each site and brings new machines into
service.

**Live demo: https://battery-site-gpu-scheduler-demo.tanglement.dev**

The sites, machines, tenants and readings are all invented.

![A job placed by power forecast, with the site a GPU-count scheduler would have picked refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/battery-site-gpu-scheduler/docs/screenshot.png)

## Try it

1. Under **Place a job**, leave 16 GPUs for 6 hours and press **Place job**. The grocery has the most free GPUs and is refused, with the hour and the kilowatts. The machine shop is chosen.
2. On the **Cold storage warehouse** card press **Cut link**. **Alerts** pages that the site is silent, and **Jobs** shows its work moved, with the reason.
3. Press **Bring up Self-storage lot**. Two machines are quarantined: one fails secure boot, one fails its GPU stress test. Press **Repair** on storage-n04, then **Run attest**, and it moves on.
4. On the **Neighbourhood grocery** card press **Pump fault**. A cooling alert appears with what to do.
5. Under **Audit trail** press **Verify an edited copy**. The page names the entry where the chain breaks. **Reset** starts over.

## Screens

The app is one page.

| Part | What it does |
|---|---|
| Place a job | Judges each site and says why it was chosen or refused |
| Sites | Power by source against the limit, battery charge, 12 hour forecast, fault switches |
| Alerts | What is wrong, how urgent, and the next action |
| Jobs | Tenant, size, hours left, site, and why a job moved or waits |
| Bring a new node into service | Five gates from inventory to joining the cluster |
| Audit trail | The latest actions in a hash chain |

## Why it is built this way

- **Power is checked for the whole run.** The planner steps each site forward hour by hour with the new job added, using the same function that runs the clock. It trusts the invented load profile, so a real surge can still break a plan.
- **The battery keeps a reserve.** A fifth of its capacity is held back from scheduling. The figure is a fixed constant here, not tuned to a real battery.
- **Work is shed in a set order.** When a site goes over its limit, batch jobs move before serving jobs, newest first. A job with nowhere to go waits in the queue.
- **A machine earns its way in.** A failed gate quarantines it until someone repairs it. The checks themselves are simulated.
- **Alerts and rules share a table.** Names, urgency and actions for the alert list and the alert rule file at `/prometheus-rules` come from one place. The demo does not run a Prometheus server.

## Architecture

```mermaid
flowchart LR
  UI[Browser page] -->|JSON| API[Go HTTP server]
  API --> W[(Fleet per visitor, in memory)]
  W --> P[Planner]
  P --> F[Power model: building, compute, cooling, battery]
  W --> G[Provisioning gates]
  W --> A[Alert rules]
  W --> L[Hash-chained audit log]
  A --> M[Metrics and rule file]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | One HTML file with plain JavaScript and SVG, embedded in the binary |
| Monitoring output | Prometheus text format and alerting rules |
| Container | Two-stage build on Alpine |

## Run it

Needs Go 1.22 or later.

```bash
cd projects/battery-site-gpu-scheduler
go test ./...
PORT=8080 go run ./cmd/server
```

Then open http://localhost:8080.

## Technical details

- **Power model:** the limit is 80% of the service rating. A busy 4-GPU node draws 2.8 kW and an idle one 0.5 kW. Cooling is a share of compute draw that rises with outdoor temperature.
- **Placement:** whole nodes, so two tenants do not share a machine. Among sites that fit, it prefers more spare battery and more power headroom.
- **Sessions:** each visitor gets a private copy tied to a cookie, held in memory, at most 200. A restart clears them.
- **API:** `GET api/state`, `POST api/jobs`, `api/advance`, `api/inject`, `api/provision`, `api/bringup`, `api/repair`, `api/reset`, plus `GET api/audit/verify` and `GET metrics`.
- **Tests:** placement under the limit over a simulated day, gate failures, a lost site, audit tampering and session separation.
- **Not included:** no real hardware, management controller, network boot or Kubernetes cluster is contacted. There is no sign-in and no AI model.
