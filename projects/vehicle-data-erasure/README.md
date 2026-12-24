# Erasing a driver's data and proving it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vehicle-data-erasure-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A car is sold, and the old owner's trips and voice commands are still spread across several
systems. This app erases them store by store, reads each store again, and then issues a receipt.

**Live demo: [vehicle-data-erasure-demo.tanglement.dev](https://vehicle-data-erasure-demo.tanglement.dev)**

All people, vehicles and data are invented.

![A completed erasure request, store by store](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vehicle-data-erasure/docs/main.webp)

## Try it

The demo has one data set for all visitors, so another person can change what you see.

1. Press **Reset sample data**. Leave Dana Ortiz selected, choose **Vehicle sold: erase previous owner** and press **Run request**. Each store gets a result and evidence, then a receipt appears.
2. Press **Reset sample data**. In the voice-transcripts row set **Behaviour** to **offline**, choose **Delete all my data** and press **Run request**. It waits, and the backup key is held.
3. Set that store back to **works** and press the request's retry button. The request completes.
4. Press **Reset sample data**, set phone-keys to **says done, keeps data**, and run a deletion. The re-read finds the record and the step fails.
5. Press **Load proposed design** and **Review design** to see four problems. Then press **Load corrected design** and review again.

## What it does

| Part | What it does |
|---|---|
| New privacy request | A sale, a deletion or a copy of one owner's data |
| Data stores | Readable records for each owner, retention, and a switch that breaks a store |
| Design review for a new data store | Checks a proposed store against five rules |
| Audit log | Shows recent activity |

## Why it is built this way

- **A store's success is checked by reading it.** After a delete the app counts the records again. A store that kept data fails the step. The stores here are lists in memory.
- **Destroying a key erases the backup.** Backup records are encrypted with a key for each owner and vehicle, and are left in place. Without the key the app cannot open them.
- **The key goes last.** It is destroyed after the other stores in the same request are verified. Another request for that owner can destroy it sooner.
- **Some records are kept for a stated reason.** Charging bills and safety events lose the owner and vehicle. Their text is not changed.

![A request waiting while one store is offline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vehicle-data-erasure/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[Go JSON API]
  A --> R[Request runner]
  R --> S[(Data stores)]
  R --> K[Keys per owner and vehicle]
  S -->|read again| R
  R -->|all verified| H[Receipt hash]
  A --> V[Design review]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Go with `net/http` |
| Encryption | AES in GCM mode, from the Go standard library |
| Page | One HTML file embedded in the binary |
| Data | In memory |
| Tests | Go tests for the request flows, the rules and HTTP status codes |

## Run it

Needs Go 1.22 or newer.

```bash
cd projects/vehicle-data-erasure
go test ./...
go run .   # http://localhost:8080
```

## Technical details

- **Coverage:** a sale covers one owner on one vehicle. A deletion or copy matches records by owner.
- **Rules:** fields need a class. A store needs a retention period. Location and sensitive data need per-owner encryption and at most 365 days. De-identifying needs a written reason.
- **Receipt:** a SHA-256 hash of the request and each store's result line. It is not a signature.
- **Limits:** 40 requests until a reset, and data is lost on restart.
- **Not included:** real databases, a key service, sign in.
