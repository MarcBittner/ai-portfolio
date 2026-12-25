# Cluster, Release and Billing Console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cluster-release-billing-console-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

A team that runs a database service for customers has to create their clusters, ship new
releases without breaking them, and bill what was used. This console shows all three on one page.

**Live demo: [cluster-release-billing-console-demo.tanglement.dev](https://cluster-release-billing-console-demo.tanglement.dev)**

Customers, clusters, releases and usage are invented. No cloud account is touched.

![Console with customer clusters and release stages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-release-billing-console/docs/main.webp)

## Try it

The numbers below are for a first visit.

1. Keep the name `launch-test` and cloud `aws`, choose region `eu-west-1`, press **Create cluster**, then **Advance reconcile** twice. The new row goes from provisioning to ready.
2. On release `fr-101`, press **to prod**: it is refused, because it never ran in pre-prod. Press **to pre-prod**: its checks fail. Then on `fr-100` press **to pre-prod** and **to prod**. Use **Roll back** on prod to return to `fr-099`.
3. Press **Send retry storm**: 250 events are sent, 50 recorded and 200 ignored as duplicates. Press **Deliver to provider**: the reconciliation rows read match.
4. Press **Provider down**, **Send retry storm**, then **Deliver to provider**. Delivery fails and the events stay queued. Press **Provider up** and deliver again: the quantities match.
5. Press **Send late event**. The usage is dated in closed November, and shows in the **Late adjustment** column of the December invoice.

## What it does

| Part of the page | What it does |
|---|---|
| Clusters | Create a cluster, resize a ready one, and watch state, queries per second, p99 latency and storage (simulated) |
| Release promotion | Shows what pre-prod and prod run, the check results, and buttons to promote or roll back |
| Usage billing | Sends metering events, delivers them to a stand-in billing provider, prices an invoice and compares quantities |
| Audit log | Lists the latest actions, such as cluster creation, promotion, rollback and delivery |

## Why it is built this way

- **A release is an application version and its configuration together.** The console calls the pair freight and promotes it by one id. The limit: in this demo the pair is two labels, and no configuration is applied to anything.
- **Prod needs a passing pre-prod result.** The server reads the check result stored for that release and takes no result from the browser. The limit: the error rate and latency of each release are fixed numbers in the code, not measurements, and rollback skips the gate.
- **A retried event is counted once.** The usage ledger is keyed on event id. The same id with different values is rejected. The limit: the ledger is in memory, so a restart forgets it.
- **A provider outage keeps events queued.** Delivery returns an error and leaves the queue as it was, and a later delivery sends it. The limit: the provider is a stand-in inside the same program.
- **Money is held as whole millionths of a dollar.** Each invoice line is a whole quantity times a whole rate, so the server does no rounding. The limit: a quantity is capped only by the 64-bit integer range, so an absurdly large one overflows, and the browser divides by a million to show dollars.

![Usage billing after a late event and a delivery](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-release-billing-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| S[Go HTTP server]
  S --> W[One world per session, in memory]
  W --> C[Clusters]
  W --> R[Releases and stages]
  W --> L[Usage ledger]
  L -->|delivery| P[Stand-in billing provider]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library |
| Page | One HTML file with its script, built into the binary |
| Storage | In memory |
| Container | Docker, distroless image, non-root user |

## Run it

Needs Go 1.22 or newer. The server listens on port 8080, or on `PORT`.

```bash
cd projects/cluster-release-billing-console
go test ./...
go run ./cmd/console
```

To use a container instead:

```bash
docker build -t cluster-release-billing-console .
docker run -p 8080:8080 cluster-release-billing-console
```

## Technical details

- **Privacy:** there is no sign-in. The page keeps a random session id in the browser and sends it with its requests. Whoever has that id sees that state.
- **Code:** `internal/cp/cluster.go` creates and reconciles clusters, `release.go` promotes and rolls back, and `meter.go` holds the ledger, delivery, invoice and comparison. `internal/server` is the HTTP API.
- **Cluster rules:** names are 3 to 24 lowercase letters, digits or dashes, starting with a letter. A tenant holds at most 4 clusters. A region must belong to the chosen cloud.
- **Comparison:** the ledger and the provider are compared by quantity per metric, summed over tenants. Amounts are not compared.
- **Events:** an event is rejected if it has no id, a quantity below one, an unknown metric, or a cluster that belongs to another tenant.
- **Limits:** state is lost on restart. The server holds 300 sessions; a new one beyond that clears them. A JSON object longer than 4096 bytes is refused.
- **Tests:** they cover retry storms, another tenant's event, a provider outage, a late event, the pre-prod gate, rollback, session separation and the wrong-cloud region.
- **Not included:** real cloud provisioning, sign-in and a database.
