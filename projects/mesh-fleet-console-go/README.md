# mesh-fleet-console-go

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A small control plane for a mesh network and the customer console built on top of it. A Go service exposes a versioned REST API for peers, links and routes. A browser console uses only that API: it draws the topology, adds peers, takes them up and down, finds the lowest-latency route and shows what a failure does. A last panel turns a plain-language product requirement into an API, console and test checklist, with the questions product and design still have to answer.

**Live:** see the link in the repository list. All data is synthetic; nothing touches a real network.

## Try it in three minutes

1. **Services and APIs.** Press *Add peer* twice with the same key. The second call returns the first peer instead of creating a duplicate, and the API log shows `Idempotent-Replay: true`. Change the name but keep the key and the API refuses with 409.
2. **Customer-facing feature.** Take `lab-edge` down, then ask for a route `hq-gateway` to `branch-sf`. The route moves to a longer path and says what it cost in milliseconds. Take down `hq-gateway` and `warehouse-gw` as well and the console shows a partition banner.
3. **Requirement to software.** Press *Make plan* on the sample requirement. You get the endpoints to add, the console changes, the tests to write first, and the open questions.

## Why it is built this way

- The console has no private back door. Everything it shows comes from `/api/v1`, so a customer integration sees the same data.
- Writes that a client may retry carry an `Idempotency-Key`. A replay returns the original result; the same key with a different body is a conflict.
- Routing explains itself: a missing path says whether an end is down or no live links connect the peers.
- The requirement planner is rule-based on purpose, so the same text always gives the same checklist and the checklist can be tested. It says so when nothing matches instead of inventing a plan.
- Each browser gets its own copy of the network (200 at most), so one visitor cannot change another's demo.

## Run it

```bash
cd projects/mesh-fleet-console-go
go test ./...
PORT=8080 go run ./cmd/server      # open http://127.0.0.1:8080
```

## Technical details

- **Stack:** Go 1.22 standard library only (`net/http` method routing, `embed`), one static page, no database. State is in memory. Container: multi-stage build, non-root, 128 MB, `GET /health`.
- **API:** `GET /api/v1/network`, `GET /api/v1/events`, `GET /api/v1/route?from=&to=`, `POST /api/v1/peers` (name 2-31 chars, `Idempotency-Key` header, 201 or 200 on replay, 409 on conflict, 422 on bad input), `POST /api/v1/peers/{id}/state`, `POST /api/v1/requirements`, `POST /api/v1/reset`. Bodies are limited to 8 KB; sessions are chosen by the `X-Session` header.
- **Routing:** Dijkstra over links whose two ends are both up, ties broken by peer id. Partitions are connected components of live peers.
- **Tests:** `internal/mesh` covers idempotency, validation, rerouting, partition counting and the planner; `cmd/server` covers status codes, replay headers and session isolation.
