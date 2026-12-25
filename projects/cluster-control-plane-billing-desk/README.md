# Database Cluster Control Desk

[![Live demo: not deployed](https://img.shields.io/badge/live_demo-not_deployed-lightgrey)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

A team that sells a hosted database has to create customers' clusters, ship new versions
without breaking them, and bill for what was used. This small app shows those three jobs on
one page.

**Live demo: [not deployed](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/cluster-control-plane-billing-desk)**, so run it on your own machine with the commands below.

The clusters, releases and prices are invented. No cloud account or payment service is touched.

![Clusters, release stages and a usage invoice on one page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-control-plane-billing-desk/docs/main.webp)

## Try it

1. Under **Clusters**, press **Create cluster**, then press it again: the same cluster comes back. Change the size in the list and press it once more: the request is rejected as a conflict.
2. Press **Advance 1 hour**. The new cluster is running.
3. Under **Release promotion**, on the row for `f-3`, press **preprod**, advance two hours, then press **prod**. It is refused on the error rate. Press **Roll back** on the preprod row.
4. Do the same with `f-2`. After two hours it goes to prod.
5. Under **Usage billing**, press **Replay last batch** and **Send orphan event**. The counts change and the invoice total does not.

## What it does

| Part | What it does |
|---|---|
| Clusters | Create a cluster, resize a running one, watch its status |
| Release promotion | Move an app version and config revision from preprod to prod, or roll a stage back |
| Usage billing | Turns hourly compute and storage events into an invoice |
| Activity | A log of what happened, newest first |

## Why it is built this way

- **A retried create does not make a second cluster.** The create call needs a key. The same key and request returns the first cluster, and after a successful create the same key with a different name, region or size is rejected. The limit: keys live in memory and are lost on restart, on **Reset demo** or when the session is dropped.
- **A promotion to prod has to pass a gate.** The release must be the one in preprod, with two simulated hours counted and an error rate of 1% or less. The limit: each release carries a fixed error rate, a rollback does not go through the gate, and a release that preprod rolls back to counts as soaked already.
- **A repeated usage event is billed once.** Each event has an id. Once an event is accepted, a later well-formed one for a known cluster with that id is counted as a duplicate. An event for an unknown cluster is rejected. The limit: the events API sets no cap of its own on a positive quantity.
- **Money is kept in whole micro-dollars.** The invoice is rebuilt from accepted events, so totals do not drift with rounding. The limit: absurdly large quantities overflow the total.

![A refused promotion and a reconciled invoice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-control-plane-billing-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON API| S[Go server]
  S --> P[One simulated control plane per session]
  P --> C[Clusters]
  P --> R[Promotion gate]
  P --> U[Usage events and invoice]
```

## Stack

| Layer | Choice |
|---|---|
| App | Go 1.22, standard library `net/http` |
| Page | One HTML file with an inline script, embedded in the binary |
| Data | In memory, seeded with two clusters |
| Tests | Go tests in `internal/cp` and `cmd/server` |
| Container | Docker on Alpine, non-root user |

## Run it

Needs Go 1.22 or newer.

```bash
cd projects/cluster-control-plane-billing-desk
go test ./...
PORT=8080 go run ./cmd/server      # then open http://127.0.0.1:8080
```

## Technical details

- **Clusters:** three regions and three sizes of one, three or six nodes. Names are 3 to 32 lowercase letters, digits or dashes, with no dash at either end. A plane holds at most 12 clusters. A resize is refused unless the cluster is running.
- **Billing:** compute costs $0.40 per node-hour and storage $0.0002 per GB-hour, with 100 GB per node. **Advance 1 hour** emits events for clusters that were running during that hour.
- **Sessions:** the page keeps an id in session storage, and the server keeps a copy of the data for it. It keeps up to 200 copies; one more drops the id that has held its place longest, and Reset demo does not renew that place. Calls with no id share one copy.
- **Privacy:** there is no login, and state is held in memory.
- **API:** routes are under `/api/v1`, and `GET /health` reports that the server is up.
- **Not included:** real clusters, a promotion tool, a payment service and a database.
