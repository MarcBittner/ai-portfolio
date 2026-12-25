# GraphQL and Kafka Load Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://graphql-kafka-load-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

A loan service answers offer requests and emails each applicant through a queue. A team wants to
know where it breaks under load before customers do. This app simulates the load, takes a proposed
fix from a model or from fixed rules, and judges the fix with the same test.

**Live demo: [graphql-kafka-load-review.demo.tanglement.ai](https://graphql-kafka-load-review.demo.tanglement.ai)**

The service, its traffic and all figures are invented. No real broker, gateway or email sender runs.

![A failing load test with its charts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/graphql-kafka-load-review/docs/main.webp)

## Try it

1. Keep **Rate-drop email spike** selected and press **Run load test**. All four checks fail.
2. Press **Just add consumers**. The queue drains, but response time and errors still fail.
3. Press **Use rules advisor**. The same load now passes, with each change's cost and rollback listed.
4. Under **Change control**, type "oncall-engineer" in the approver box and press **Approve change**. It is refused. Put back platform-director and approve: you get a log entry and Helm values.
5. Choose **One partner floods one partition**, run the test, then press **Just add consumers**. The queue still fails.

## What it does

| Part | What it does |
|---|---|
| Run the load test | Charts response time, errors and queue lag for one of three scenarios |
| Propose a change | Asks a model, uses the rules advisor, or just adds consumers |
| The proposal | Lists each change with its gain, cost and rollback, and the new test result |
| Change control | Takes an approver name, with an optional proposer, then tests the change again |
| Eval | Checks that the starting setups fail, more consumers alone fails and the rules fix passes |

## How the AI is kept honest

- **A model picks from a fixed list of changes.** The server checks each name and value it reads against the list. One bad one rejects the whole set, and the rules answer with a label saying why. The choice within the list is the model's, and costs such as stale offers are not judged.
- **The load test judges the proposal.** Approval runs it again on the server from the changes sent. It checks four limits in a simulation, nothing about a real system.
- **The approver's name must differ from the proposer's.** Outer spaces are trimmed and simple differences of case are ignored. Both are typed text with no sign-in, so one person can use two names.

![A proposal judged by the same load test](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/graphql-kafka-load-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Go HTTP server]
  A --> S[Load simulation]
  A -. optional .-> G[Model gateway]
  A --> R[Change list, rules and approval]
  R --> S
  R --> L[Hash chained log in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | One embedded HTML file with inline script |
| Log | `crypto/sha256` chain, in memory |
| Container | Docker, on a distroless base image |

## Run it

Needs Go 1.22 or later. No database is required.

```bash
go test ./...
go run ./cmd/loadreview eval
go run ./cmd/loadreview
```

Then open http://localhost:8080, or the port you set in `PORT`.

## Technical details

- **Model:** set `LLM_GATEWAY_URL` to a chat completions gateway that needs no key and picks the model itself. Without it the rules advisor answers and says it is not a model.
- **Privacy:** with a gateway set, the server sends it the test facts and a visitor id. Names on approved changes are kept in the log, which other visitors can read.
- **Simulation:** one-second steps over 150 seconds, with eight lenders per request. The response time figure is derived from the median path, not sampled.
- **Limits:** p95 response time 400 ms, errors 1 %, peak lag 2000 records, lag left at end 200.
- **Log:** up to 200 entries, lost on restart. Someone able to rewrite it could recompute the hashes.
- **Tests:** the eval gate, the change list, approval rules, the labels for who answered, a busy gateway and the simulation.
- **Not included:** a real broker or gateway, sign-in and storage.
