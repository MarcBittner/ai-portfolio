# Search node autoscaler

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://search-node-autoscaler.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A search service slows down when too many people search at once, and idle machines cost
money. This app plays through busy and quiet hours on a pretend search cluster, adds or
removes machines, and writes down why at each step.

**Live demo: [search-node-autoscaler.demo.tanglement.ai](https://search-node-autoscaler.demo.tanglement.ai)**

The cluster, the traffic and the prices are invented. Nothing touches a real system.

![Load, latency and node count during a sudden spike](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/search-node-autoscaler/docs/main.webp)

## Try it

1. The page opens on **Flash spike**: load jumps from 600 to 2400 queries per second at minute 20. The table shows 6 nodes added at once.
2. In the minute 20 row, press **Explain**. A model rewrites the reason for a teammate. A label says whether a model wrote it.
3. Press **Night lull**. The cluster shrinks from 8 nodes to 3, one node at a time.
4. Press **Disconnected site**: the hardware is fixed at 4 nodes. The table shows "blocked" and says what would help. Then press **Review this run**.
5. Change a value such as **Max nodes**, press **Run the controller**, and read the new resource further down. **Run the cases** checks the controller against answers worked out by hand.

## What it does

| Part | What it does |
|---|---|
| Pick a situation | Four load traces, and a policy you can edit |
| What happened | Minutes over target, worst latency, node counts, cost and a chart |
| Every decision, with the rule and the numbers | A table of actions with the rule that fired, and an explain button per row |
| The resource the operator reconciles | The policy written as a `SearchCluster` custom resource, for reading only |
| Check the controller | Seven hand-worked cases, run on demand |

## How the AI is kept honest

- **Code decides, the model only words it.** The controller computes each action from the load, the policy and the size of the data. The model is asked afterwards, to explain one decision or to review a run. The limit: the model's wording can still misread a decision.
- **A new number means the text is dropped.** Each run of digits in a reply is looked up in the facts the model was given, and a reply with a missing one is replaced with a template. A number with a comma is read as two, so it can pass in parts. Numbers written as words, and real figures used wrongly, pass too.
- **The review must repeat the verdict.** A model review is kept only if it contains the controller's sentence about minutes over target. The rest of the review is checked for new figures only.
- **It works without a model.** With no endpoint set, an endpoint that does not answer or a rejected reply, a fixed text is shown and labelled as not from the model.

It adds the nodes its formula asks for in one step, up to the cap, and counts nodes still warming up. With a latency target of several hundred ms that formula can ask for too few. It removes one node at a time, after a calm window and a cooldown. It does not drain below a floor set by the policy minimum, the number of shard copies and the disk limit.

![A fixed four node site where the controller reports it is blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/search-node-autoscaler/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go server]
  T[Fixed load traces] --> C[Control loop]
  S --> C --> D[Decisions, cost, resource text]
  S -->|optional| M[Chat completions endpoint]
  M --> V[Number check] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library, serving the page and a JSON API |
| Page | One HTML file with inline styles and script, and a hand-drawn SVG chart |
| Latency model | p95 = base / (1 - utilisation), with a ceiling near full load |
| AI | An optional chat completions endpoint |
| Tests | Go's built-in tests, plus an `eval` command for the hand-worked cases |

## Run it

Needs Go 1.22 or later.

```bash
go test ./...
go run . eval   # the hand-worked cases
go run .        # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` to the full base address, scheme included, of a chat completions endpoint that needs no API key and no model name. The app adds `/v1/chat/completions`.

## Technical details

- **Privacy:** there are no accounts and runs are not saved. A model request carries the simulated facts and, in an `x-visitor-id` header, the first `X-Forwarded-For` value.
- **Data:** one index of 6 primary shards with 1 replica, 30 GB each, on one node type. Load is a fixed trace per minute.
- **Policy limits:** the server turns down values outside set ranges, for example more than 40 nodes or a latency target under 60 ms.
- **Warm-up:** a new node restores shards from an object-store snapshot before it serves.
- **Tests:** the arithmetic, scale-down spacing, the number check and the API.
- **Not included:** a live metric feed, shard placement inside nodes, query fan-out, and applying the resource to a real cluster.
