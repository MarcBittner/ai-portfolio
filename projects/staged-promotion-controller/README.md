# Staged release rollout across many clusters

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://staged-promotion-controller-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A platform team has to get a new version of a service onto many server clusters without breaking
them all at once, and later show who approved what. This app moves a release from development to
staging to production in waves, halts on a failed health check, and keeps a record of the changes.

**Live demo: [staged-promotion-controller-demo.tanglement.dev](https://staged-promotion-controller-demo.tanglement.dev)**

The fleet and releases are invented, and the clusters are simulated.

![A production rollout halted by a failed health check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staged-promotion-controller/docs/main.webp)

## Try it

The demo is shared by all visitors, so start with **Reset fleet**.

1. With **Release** on v2.4.0 and **Acting as** on **release engineer**, press **Promote to prod**. It is refused, because the release is not verified in staging.
2. Press **Promote to dev** and wait for "Complete". Then press **Promote to staging** and wait again.
3. Press **Promote to prod**, then **Approve**. It is refused, because the person who asked cannot approve. Set **Acting as** to **on-call lead** and press **Approve**. The Asia and US waves succeed, two EU clusters turn Degraded, and the rollout is halted with the reason.
4. Press **Roll back**. Production returns to v2.3.0. To ship the fix, choose v2.4.1, act as **release engineer**, promote to dev, staging and prod as before, and approve as **on-call lead**.
5. Press **Hand-edit** on a production cluster. The change record shows the drift and the Git version being put back. **Download evidence for this release** saves the entries for the version chosen in **Release**.

## What it does

| Part | What it does |
|---|---|
| Promotions | Shows each rollout, its state and the reason, with approve and roll back buttons |
| Fleet | Each cluster's version in Git, version running and health, plus change freezes by region |
| Change record | The latest entries, a chain check and the evidence download |

## Why it is built this way

- **Small steps from observed state.** The controller compares what Git asks for with what is running, then takes one step. It reads that state from the database at each step.
- **Waves limit the damage.** Going forward, at most two clusters of a wave are given the new version at a time; **Roll back** reverts them together. After one fails its health check, no further cluster is given the new version.
- **The server enforces the gates.** A release needs to be healthy in the stage before when it is requested, the requester cannot approve it, and a stage holds one open rollout. The two roles are a menu, not a sign-in.
- **The record is chained.** Each entry carries a hash of the one before, so editing the text of an earlier entry, or removing it, shows on the page. Cutting off the newest entries does not show.

![The change record after a hand edit is reversed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staged-promotion-controller/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[HTTP API in Go]
  A --> D[(PostgreSQL)]
  Q[Work queue] --> C[Cluster and rollout reconcilers]
  C --> D
```

## Stack

| Part | Choice |
|---|---|
| Server | Go with the standard `net/http` package |
| Queue | The Kubernetes `client-go` rate-limited work queue |
| Data | PostgreSQL through `pgx` |
| Page | One HTML file with its script, built into the binary |

## Run it

Needs Go 1.22 or newer and a running PostgreSQL.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/staged-promotion-controller
createdb promo
export DATABASE_URL="postgresql:///promo"
go test ./...
go run ./cmd/server   # then open http://localhost:8080
```

## Technical details

**Simulation.** No real cluster or Git server is contacted. Health is a scripted rule: v2.4.0 fails in EU regions. **Manifest** shows an Argo CD `Application` text for a cluster; it is not applied.

**Container.** The image starts with a fresh database each time unless `DATABASE_URL` is set.

**Freeze and roll back.** A freeze holds clusters in that region that have not yet been changed. Rolling back needs no second approval. **Reset fleet** also clears the change record.

**Tests.** Go tests cover the gate rules, wave order, halt and freeze, the hash chain, and against a real database the halted rollout with rollback, drift repair and the API.

**What is not included.** No sign-in, real health probes or notifications.
