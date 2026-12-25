# Explain why a service landed on a cluster

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multicluster-placement-explainer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

When a platform runs many Kubernetes clusters in two clouds, developers ask why their service
landed there and not elsewhere. This app picks clusters for a service and gives a reason for
each cluster.

**Live demo: [multicluster-placement-explainer.demo.tanglement.ai](https://multicluster-placement-explainer.demo.tanglement.ai)**

The clusters, services and numbers are invented. No real cluster is touched.

![A verdict for each cluster, with scores](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicluster-placement-explainer/docs/main.webp)

## Try it

1. The page opens on **comment-api**, placed on three clusters. One cluster scores second best and is passed over because it shares a region with the winner.
2. Press **Why not here?** on a cluster. A small model rewords the reason.
3. Pick **ads-billing**, then **eu-messages**, and see which clusters drop out and why.
4. Pick **feed-ranker at 4x size (does not fit)**. The page lists a change it tried that would make it fit.
5. Choose a cluster under "Drain a cluster" and press **Simulate drain**. Then press **Run the cases**.

## What it does

| Part | What it does |
|---|---|
| Pick a service | Four samples and a larger one, with values you can edit |
| The decision, cluster by cluster | Chosen, fits or ruled out, with a score or the blocking rule |
| Drain a cluster | Places the four samples with and without one cluster |
| Check the checker | Six cases with expected answers written in code |

## How the AI is kept honest

- **Code decides, the model rewords.** Filters and scores are fixed code, and the model gets the facts code wrote about the decision and one cluster. The limit: its wording can be vague or wrong.
- **Numbers and cluster names are checked.** A reply with a run of digits 0 to 9 that the facts lack is replaced by a template, with the reason shown. Cluster names starting EKS or GKE are compared too. The limit: meaning is not checked, and a wrong cluster name can still pass.
- **A rejected cluster carries its rule.** Health, data residency, card data, Kubernetes version, zones, latency, GPU, CPU and memory are the filters.
- **A suggested change has been tried.** The planner runs again with that change and lists it only if the service is then placed. The limit: it changes one thing at a time.

Without a model, or when it stays busy, the template answers and says so.

![Changes that would make a large service fit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicluster-placement-explainer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> S[Go server]
  S --> P[Filters and scores]
  P --> D[Verdict per cluster]
  S -->|facts| M[Chat completions endpoint, optional]
  M --> C[Number and name check] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library |
| Page | HTML with a plain script |
| Fleet | A list of invented clusters in code |
| AI | An optional chat completions endpoint |

## Run it

Needs Go 1.22 or later.

```bash
go test ./...
go run . eval
go run .          # http://localhost:8080 by default
```

To use a model, set `LLM_GATEWAY_URL` to the base address of a chat completions endpoint that needs no API key and no model name. The app adds `/v1/chat/completions`.

## Technical details

- **Sizing:** when a service asks for two or more clusters, each copy is sized so that the others still hold the requested replicas if one is lost. With one cluster there is no cover.
- **Scores:** latency 40 points, headroom 25, cost 20, datastore locality 15. CPU and memory stay at or under an 80% ceiling.
- **Spread:** clusters in different regions are picked first.
- **Privacy:** a model request carries the verdict's facts, including the service name you typed, and your network address when a proxy passes one.
- **Limits:** a decision uses current usage and reserves nothing, except in the drain view. Scoring weights are fixed, and packing pods onto nodes is not modelled. When too few clusters qualify, those that do still read "Chosen with".
- **Tests:** the eval cases, a reason for each cluster, loss of one cluster, the CPU ceiling, suggested changes, drain, input checks and the model fallback.
- **Not included:** real clusters, sign-in and storage.
