# Battery Site GPU Scheduler

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://battery-site-gpu-scheduler-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Some computer sites sit behind a business and share its power supply. A free graphics
processor (GPU) is no use if starting it would overload that supply later in the day. This
app places jobs against the power forecast and watches each site.

**Live demo: [battery-site-gpu-scheduler-demo.tanglement.dev](https://battery-site-gpu-scheduler-demo.tanglement.dev)**

The sites, machines, tenants and readings are all invented.

![A job placed by power forecast, with a refused site](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/battery-site-gpu-scheduler/docs/main.webp)

## Try it

1. Under **Place a job**, leave 16 GPUs for 6 hours and press **Place job**. The grocery has the most free GPUs and is refused, with the hour and the kilowatts. The machine shop is chosen.
2. On the **Cold storage warehouse** card press **Cut link**. An alert says the site is silent.
3. Press **Bring up Self-storage lot**. Two machines are quarantined. Press **Repair** on storage-n04, then the run button in its row, and it moves to the next gate.
4. On the **Neighbourhood grocery** card press **Pump fault**. A cooling alert appears with what to do.
5. Press **Verify an edited copy** and read where the chain breaks. **Reset** starts over.

## What it does

| Part of the page | What it shows |
|---|---|
| Place a job | A verdict and a reason for each site |
| Sites | Power by use against the limit, battery charge, a 12 hour chart and fault switches |
| Alerts | What is wrong, how urgent, and the next action |
| Jobs | Tenant, size, hours left, state, site and a note |
| Bring a new node into service | Five gates from inventory to joining the cluster |
| Audit trail | Recent actions in a chain of hashes |

## Why it is built this way

- **Power is checked for the whole run.** The planner steps each site forward hour by hour with the new job added, using the same function that runs the clock. Limit: it looks only as far as the new job's hours, so a short job can drain battery a longer one needs.
- **The battery keeps a reserve.** A fifth of its capacity is not drawn on to carry load. Limit: the share is a fixed number, not tuned to a real battery.
- **Jobs are shed in a set order.** When jobs are moved off a short site, batch jobs go before serving jobs, newest first. Limit: a job with no other site waits in the queue.
- **A new machine passes gates before taking work.** A failed gate quarantines it until someone repairs it. Limit: machines serving at the start are set as passed, and the checks are simulated.
- **The audit chain shows an edited entry.** Each later entry carries the hash of the one before. Limit: it is in memory and unsigned, so a cut end or rewritten chain would pass.

![Alerts and moved jobs after a site goes silent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/battery-site-gpu-scheduler/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Browser page] -->|JSON| A[Go HTTP server]
  A --> W[(Fleet per visitor, in memory)]
  W --> P[Planner]
  P --> M[Power model: building, compute, cooling, battery]
  W --> G[Gates for new machines]
  W --> L[Alert rules]
  L --> X[Rule file]
  W --> C[Audit chain]
  W --> Y[Metrics]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | one embedded HTML file with inline scripts and SVG |
| Monitoring output | text metrics and an alert rule file |
| Model | none |
| Tests | Go tests |

## Run it

Needs Go 1.22 or later.

```bash
cd projects/battery-site-gpu-scheduler
go test ./...
go run ./cmd/server     # port 8080 unless PORT is set
```

## Technical details

- **Power model:** the limit is 80% of the service rating. A busy 4-GPU node draws 2.8 kW and an idle one 0.5 kW. Cooling is a share of compute draw that rises above 18 °C outdoors.
- **Placement:** whole nodes, so two tenants do not share a machine. Among sites that fit, it prefers more spare battery and more power headroom.
- **Alerts:** names, urgency and actions also fill the file at `/prometheus-rules`. The server checks the conditions itself; no Prometheus server is run.
- **Sessions:** each visitor gets a copy tied to a cookie. The server keeps the newest 200, and a restart clears them.
- **Limits:** a job may ask for 1 to 64 GPUs and 1 to 24 hours, and a copy holds up to 40 jobs.
- **Not included:** no real hardware, network boot or cluster is contacted. There is no sign-in.
