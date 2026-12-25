# Start sandboxes for AI agents from a warm pool

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sandbox-warm-pool-scheduler.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

An agent waiting for a sandbox is time wasted, and a sandbox of one customer must not reach
another's. This app simulates a scheduler that starts sandboxes from a pool kept warm, shows
where the time goes, and checks which paths are open.

**Live demo: [sandbox-warm-pool-scheduler.demo.tanglement.ai](https://sandbox-warm-pool-scheduler.demo.tanglement.ai)**

The hosts, tenants and timings are invented. No virtual machine is started.

![Four hosts, the warm pools and a start result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sandbox-warm-pool-scheduler/docs/main.webp)

## Try it

1. The page sends the line "browser for acme allow pypi.org" on load. Press **Start** to send it again. The first press starts from the warm pool in 70 ms, and the trace says where.
2. Press **Burst of 10 linux**. The warm ones go first and the rest boot cold. Press **Advance 20 s** and burst again to see the pool refilled.
3. Press **Fail host**. The table shows where each running sandbox of that host went. After two bursts, some may find no room.
4. Press **Check all tenant pairs**. Then clear the **isolation control on** box and check again: the same check now reports leaks.
5. Tick the box again. In a running sandbox's row, press **pypi.org** or **metadata**. Then press **windows for acme (refused)**.

## What it does

| Part | What it does |
|---|---|
| One-line request | Turns a line into a sandbox type, a tenant and allowed hosts |
| Load and failures | Sends a burst, advances the clock, fails a host |
| Isolation | Probes each pair of sandboxes from different tenants |
| Cluster | Hosts, cached images and pool levels |
| Running sandboxes | Where each runs, with probe buttons |
| Eval | Fixed scenarios, each with pass or fail |

## How the AI is kept honest

- **Code decides, the model writes a note.** Placing, limits and recovery are fixed code. A note with a run of digits 0 to 9 that the page's facts lack is replaced by a template. The limit: meaning is not checked, and a note can be wrong.
- **Pools are topped up after a start and when the clock moves.** The controller fills each pool towards its target while hosts have room. The limit: if a failed host held only warm sandboxes, the pools are not refilled at once.
- **The tenant boundary is probed.** Rules in code answer each probe, and clearing the box shows the check can fail. The limit: there is no real network.
- **A request for an unknown sandbox type is refused.** So is a line with neither "for" nor "tenant", and the page shows the reason. The limit: a second known type or tenant in one line is not reported.

A note that came from the template is labelled as one.

![A burst with warm hits and cold starts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sandbox-warm-pool-scheduler/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> S[Go server]
  S --> P[Line parser]
  P --> C[Simulated cluster, one per page load]
  C --> R[Pool controller]
  R --> C
  S -->|facts| M[Chat completions endpoint, optional]
  M --> K[Number check] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library |
| Page | HTML with a plain script |
| Cluster | A simulation with a virtual clock |
| AI | An optional chat completions endpoint |

## Run it

Needs Go 1.23 or later.

```bash
go test -race ./...
go run . eval          # exits 1 if a scenario fails
go run .               # http://localhost:8080 by default
```

To use a model, set `LLM_GATEWAY_URL` to the base address of a chat completions endpoint that needs no API key and no model name. The app adds `/v1/chat/completions`. Without it, the note comes from the template.

## Technical details

- **Privacy:** a note request carries the facts the page sends and your network address.
- **Data:** state is held in memory. The server keeps at most 300 clusters and drops the oldest.
- **Timings:** pulling an image runs at 250 MB/s, claiming takes 30 ms and attaching the network 40 ms. Boot takes 1.8, 2.6 or 3.4 s by type.
- **Rules:** four hosts of 16 CPU in two zones. A host that has the image is preferred, then the one with most free CPU. A tenant may run 6 sandboxes. A line may allow 5 hosts.
- **Tests:** the eval, the parser, pool refill, capacity counting, isolation on and off, a failed host, concurrent starts, the number check and the HTTP flow.
- **Not included:** real virtual machines, real network rules, sign-in and storage.
