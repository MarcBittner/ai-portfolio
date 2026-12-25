# Fiber link drain controller

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fiber-link-drain-controller.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A network cable that gets slow without breaking hurts everyone who uses it, and no "it is
down" alarm goes off. This app watches a pretend network, moves traffic off a slow link
when the other routes can take it, and brings it back once the link behaves.

**Live demo: [fiber-link-drain-controller.demo.tanglement.ai](https://fiber-link-drain-controller.demo.tanglement.ai)**

The network, its operators and the probe data are invented. No real equipment is touched.

![A network map with one link drained and the audit trail beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fiber-link-drain-controller/docs/main.webp)

## Try it

1. The page opens on **1. A fiber link gets slow** and plays. After three bad probes the New York to London link is drained, and later restored. At the end a line compares the run with and without the controller.
2. Press **2. One bad probe**. The link is watched, then dismissed. No traffic moves.
3. Press **4. The only way in**. The controller refuses to drain the one link to Sao Paulo and records a page for a person.
4. Press **5. A second failure with no room left**. The second drain is refused, then happens once the first link returns. Press **Try to edit a record** to see the change detected.
5. Press **Write the note** for an incident note. A label names the source when the model endpoint reports one.

## What it does

| Part | What it does |
|---|---|
| Play | Replays a case one probe round at a time, with a slider to step through |
| Network map | Shows seven sites and the state of the links between them |
| Contributor | Heads the operator column of the link table, with latency, loss, traffic and state |
| Audit trail | Lists each change of a link's state, with its reason and a hash linking it to the one before |
| Incident note | A short note drafted from the trail |

## How the AI is kept honest

- **The model writes prose only.** Its one job is the incident note. The controller's decisions are made without it.
- **A draft needs real events and known figures.** It is thrown away if it cites no event, has an unknown event alone in brackets, like [E99], or has a run of digits that is not in the facts. One citation anywhere is enough, and the meaning is not checked.
- **A drain has to pass a check.** A detour must exist, add at most 60 ms of base latency, and keep its links within 80% of capacity, after rounding. The limit: traffic moved by earlier drains can be rerouted later without a new check, and a slow link that is not drained can carry a detour.
- **One bad probe on a healthy link moves no traffic.** A healthy link needs three bad probes in a row before a drain. A link already held for a person can drain on one bad probe once there is room. A restore needs four clean ones to start probation and four more to finish, and each failed probation doubles both waits, up to eight times as long.
- **An edit that leaves the old hash shows up.** Each record's hash covers its text and the hash before it. Anyone who recomputes hashes can rewrite from any record to the end unnoticed, and records cut from the end go unnoticed too.

With no model, an endpoint that does not answer or a rejected draft, the code's own summary is shown.

![The audit trail where a second drain was refused for lack of room](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fiber-link-drain-controller/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go server]
  P[Simulated probes] --> C[Controller]
  S --> P
  C --> A[Hash-linked audit trail]
  A --> S
  S -->|optional| M[Chat completions endpoint]
  M --> V[Citation and number check] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library |
| Page | One HTML file with inline styles and script, and an SVG map |
| Routing | Dijkstra over in-service links |
| Audit | A hash from `crypto/sha256`, shortened to 12 characters |
| AI | An optional chat completions endpoint |
| Tests | Go's built-in tests, plus an `eval` command over the five cases |

## Run it

Needs Go 1.22 or later.

```bash
go test ./...
go run ./cmd/linkdrain eval
go run ./cmd/linkdrain        # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` to the full base address, scheme included, of a chat completions endpoint that needs no API key and no model name. The app adds `/v1/chat/completions`.

## Technical details

- **Privacy:** a model request carries the case story, the link in focus, the audit records and the `X-Forwarded-For` header value. A model note that passes is kept in memory and shown to later visitors.
- **Data:** nine links between seven sites, with fixed loads and fault times. The same case gives the same run.
- **Policy:** a probe is bad above 1.25 times the link's usual latency or above 1% loss.
- **Not included:** real probes, a routing protocol, splitting traffic across routes, device configuration and sending a page to anyone.
