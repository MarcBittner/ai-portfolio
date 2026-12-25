# A controller for managed databases on three clouds

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multicloud-database-service-controller.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A team that offers databases as a service has to create them on different clouds, keep them running when a machine dies, and undo risky changes made by hand. This app takes a request for a MariaDB database, checks it against platform rules, builds it step by step and repairs it.

**Live demo: [multicloud-database-service-controller.demo.tanglement.ai](https://multicloud-database-service-controller.demo.tanglement.ai)**

The cloud is simulated and all data is invented.

![A production database with its three nodes and the controller log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-database-service-controller/docs/main.webp)

## Try it

1. Under **New database**, set **Database nodes** to 1 and **Allowed networks (CIDR)** to 0.0.0.0/0, then press **Create database**. It is refused, with both reasons listed.
2. Put back 3 and 10.20.0.0/16 and press **Create database**. Press **Run until ready**: one primary and two standbys, each in its own zone. Look at the **Terraform** and **Kubernetes** tabs.
3. Press **Kill primary**, then **Run next step**. A standby is promoted and the log says no acknowledged writes were lost. **Run until ready** builds a replacement.
4. Press **Edit backup setting by hand**, then **Run until ready**. The controller puts the retention back.
5. Press **Cloud out of capacity**, then "Change size to large", then **Run until ready**. The state is Blocked. Press "Capacity restored" and **Run until ready**: the standbys are resized one at a time, then the primary after a planned switchover.

## What it does

| Part | What it does |
|---|---|
| New database | Takes name, environment, cloud, region, size, nodes, storage, backup days and allowed networks |
| Database services | Lists the databases with their state and ready nodes |
| Service actions | Runs one step or many, injects faults, changes size or asks for deletion |
| What the controller did | A log of recent actions and faults |
| Terraform and Kubernetes | Shows the files written for the request |
| API calls | Lists the write calls the page has sent since it loaded or was reset |

## Why it is built this way

- **A loop moves the cloud toward the request.** A step takes at most one action, so creating, replacing a dead node and resizing share one path. The limit: the page can fake a hand edit only to the backup days.
- **Most broken rules come back together.** The rule check returns them with their field names. The limit: a region is checked once the cloud is valid, a taken name is checked afterwards, and two halves of the internet listed side by side pass the network rule.
- **Promotion picks the standby with the highest transaction id.** The limit: with no ready standby, the controller says recent writes are at risk.
- **A retried create call can return the first database.** The caller sends the same `Idempotency-Key` and body again. The limit: a key is not always stored, and the page sends a new key on each press.

![The controller log after the primary was stopped](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-database-service-controller/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser or API client] -->|/v1| S[Go server]
  S --> V[spec: platform rules]
  S --> C[controller: one step at a time]
  C --> W[(Simulated cloud in memory)]
  S --> R[render: Terraform and Kubernetes text]
  R -.-> M[terraform/modules]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | One HTML file built into the program with `embed` |
| Output | A Terraform root file and a Kubernetes manifest with a `mariadb:11.4` image |
| Tests | Go tests for rules, failover, drift, capacity, resizing and the API |

## Run it

Needs Go 1.22 or newer.

```bash
go test ./...
go run .   # then open http://localhost:8080
```

`PORT` changes the port.

## Technical details

- **Rules:** 1 to 5 nodes, 20 to 4000 GB, 1 to 35 backup days. Production needs at least 3 nodes and 14 backup days. Disks can grow but not shrink.
- **Changes:** size, nodes, storage and backup days can change after creation, through `PATCH /v1/services/{id}`, until deletion is asked for.
- **Capacity:** while the cloud has no machines, new nodes and standby resizes wait.
- **Modules:** `terraform/modules` holds one folder each for AWS, Google Cloud and Azure. The app does not run Terraform or talk to a cluster.
- **State:** held in memory. Each browser gets a workspace, and the newest 300 are kept. API clients can name one with `X-Workspace`, with names cut at 64 bytes, and calls with neither share one. A workspace holds up to 12 databases.
- **Not included:** real cloud calls, real database processes, sign-in and stored state.
