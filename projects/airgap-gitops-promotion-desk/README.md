# Air-gap GitOps Promotion Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://airgap-gitops-promotion-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5?logo=kubernetes&logoColor=white)](https://kubernetes.io/)

A platform team runs a satellite imagery service on clusters with internet access and at customer
sites with none. A release can pass testing and still fail at the disconnected site, because testing
quietly downloaded what the package forgot. This app finds those gaps.

**Live demo: [airgap-gitops-promotion-desk-demo.tanglement.dev](https://airgap-gitops-promotion-desk-demo.tanglement.dev)**

The company, the release, the clusters and the images are invented.

![Restricted production is held, with each failing check listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/airgap-gitops-promotion-desk/docs/main.webp)

## Try it

1. The page opens on **Restricted production**: held, 6 checks fail. One missing image is started by an operator, so it does not show up among the chart's own pods.
2. Press **Rebuild with fixes**. Three checks still fail: staging has not run the new build, the cluster was edited by hand, and there is no room for extra pods.
3. Open **Development** and press the "Promote to Development" button, then do the same for **Staging**.
4. Return to **Restricted production**. Press **Write the live change into Git**, then **Upgrade one pod at a time**. The verdict turns to "ready for 4.2 build 2", and you can promote.
5. Under **Check your own chart output**, delete an image line from **zarf.yaml** and press **Check package**. The report names the image and an object that starts it.

## What it does

| Part | What it does |
|---|---|
| Environments | Shows four clusters in promotion order and the build each one runs |
| Checks | Gives a pass, warn or block for each rule that applies to the environment, with the reason |
| Images | Lists what the chart starts, what starts it, and whether it is packaged and pinned by digest |
| Drift | Shows two sample differences between Git and the live production cluster, and what each means |
| Upgrade capacity | Compares the CPU that extra pods need with the free CPU on each node |
| Check your own chart output | Runs the package checks on manifests you paste |

## Why it is built this way

- **Package faults warn on connected clusters and block on disconnected ones.** The same missing image is harmless where there is internet, which is why it reaches the site unnoticed. Limit: this covers the four package checks. Drift, capacity and promotion order do not turn into warnings.
- **A rebuilt release starts again at Development.** The server refuses a promotion to a later environment until the environment before it runs the same build number. Limit: the browser holds the state and the server trusts it, so a forged request can skip a step.
- **Drift is a decision, not an automatic sync.** Reverting puts back the 8Gi memory limit that caused restarts, and the desk says so. Limit: the two drifted fields are fixed sample data, not read from a cluster.

![The image table, with one missing image that only an operator starts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/airgap-gitops-promotion-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page, holds the state] -->|view and act| A[Go server]
  A --> E[Promotion rules]
  E --> R[Rendered manifests and zarf.yaml for each build]
  E --> K[Package checks]
  E --> D[Sample drift and node capacity]
  B -->|your own YAML| K
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, `net/http` from the standard library |
| YAML | `gopkg.in/yaml.v3`, the one dependency |
| Page | One HTML file with plain script, embedded in the binary |
| Container | A static binary on a distroless image that runs as a non-root user |
| Tests | Go `testing` and `httptest` |

## Run it

Needs Go 1.22 or later. There are no keys and no database.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/airgap-gitops-promotion-desk
go test ./...
PORT=8080 go run .   # then open http://localhost:8080
```

## Technical details

- **Privacy:** the server stores no state and no pasted text. Reloading the page starts over.
- **API:** `POST /api/view`, `POST /api/act` and `POST /api/check`, plus `GET /health`. A promotion held by the checks answers 409 with the names of the failing checks.
- **Limits:** a JSON value over 64 KB is refused. The digest check looks for `@sha256:` in the name; it does not contact a registry.
- **Sync order:** a custom resource must sit in a later Argo CD sync wave than its definition, when both are top-level documents in the same text.
- **Data:** builds are in `release.go`, free CPU in `desk.go`.
- **Tests:** both builds, the promotion path, a skipped environment and bad API input.
- **Not included:** a connection to a real cluster or to Argo CD, building the Zarf archive, and sign-in.
