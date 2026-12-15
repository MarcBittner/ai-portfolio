# shadeform-demo: a marketplace control plane

A GPU marketplace in miniature, built as an illustration for Shadeform's founding-engineer role. One Go API and one console sit over five invented cloud providers and cover both halves of the product: customers compare offers, launch through a provider adapter that can fail and fall back, and ask for a reserved commitment; providers list idle capacity and recall it.

**All data is synthetic.** The providers (Cobaltline, Brackenfield, Quillmoor, Tessarae, Harrowgate), their prices, stock, outages and the customer's clusters are invented. Nothing here implies a partnership or real pricing, and no real cloud is contacted.

## Why this fits Shadeform

Shadeform lets teams find and rent GPUs from 30+ clouds through one platform, one bill, a console, a CLI and an MCP server, plus reserved commitments, burst capacity and spot monetisation for providers. The posting asks for orchestration and managed services on a distributed compute layer, new APIs and console experiences, across 20+ environments, in Go with Kubernetes and Nomad. This demo is that surface, small enough to read in an afternoon:

- the **marketplace API** normalises five providers with different offer shapes, regions, rate limits and failure modes into one `Offer` model;
- a **provider adapter** boundary where one job spec is scheduled through a Kubernetes adapter or a Nomad adapter (including the NVIDIA and AMD device names);
- a **launch state machine** that treats a provider outage or a 429 as ordinary and falls back to the next cheapest fit, recording why;
- a **quote fan-out**: one reserved request, five concurrent provider quote handlers, comparable results and typed declines;
- the **provider side**: list idle capacity, see it appear as spot, recall it, and watch a running instance get preempted.

## Try it in about three minutes

1. **Offers.** 42 offers (40 marketplace, 2 spot). Ask for 16 H100 SXM and press *Cheapest that fits*: two 8-GPU instances from the cheapest provider.
2. **Launch.** Press *Take down Brackenfield*, then launch that offer. The state machine shows requested, a 503, the fallback, provisioning, running. Switch the runtime to Nomad: the same job is rendered for both schedulers. The same call is shown as `curl` and as the CLI. Launch twice on Tessarae to hit its 1-per-window rate limit.
3. **Reserved commitment.** Run the three scenarios. Scenario 1 gets two quotes and three typed declines (one provider only has Ethernet there); scenario 3 shows that most providers cannot hold a 256-GPU block. A 6-month term is rejected: reservations need 12 or more.
4. **Provider side.** List capacity as a provider, see it in Offers as spot, launch on it, then recall it and see the instance preempted.
5. **My fleet.** The customer-side view (4 clusters, 144 GPUs, idle hours). Sell idle GPUs, refused for the on-site cluster with restricted data, then recall.

*Reset demo* restores the seed. Each visitor gets a private copy, kept in memory.

## Where AI is used, and where code decides

Nowhere in this demo is a model called. Ranking, fit, fallback, rate limiting, quote pricing and recall are deterministic Go with tests, so every decision on the screen can be reproduced.

## Technical details

Go standard library only (1.22 routing patterns), an embedded static console in plain JavaScript (no build step), in-memory state, one Docker image.

| Path | What it does |
|---|---|
| `internal/exchange` | Providers, offers, filters and cheapest-fit, launch state machine with fallback, Kubernetes and Nomad adapters, quote fan-out, spot listings and recall, the fleet tab |
| `internal/server` | HTTP API, one private store per visitor (cookie, capped at 300 sessions) |
| `cmd/marketplace/web` | The console |

API: `GET /api/offers`, `POST /api/fit`, `POST /api/launch`, `GET /api/instances`, `POST /api/providers/{id}/outage`, `POST /api/quotes`, `POST /api/quotes/{id}/accept`, `POST /api/providers/{id}/listings`, `POST /api/listings/{id}/recall`, `GET /api/fleet`, `POST /api/fleet/{id}/sell|recall`, `POST /api/reset`, `GET /health`.

Run the checks: `gofmt -l .`, `go vet ./...`, `go test -race ./...`

Run it: `go run ./cmd/marketplace` (port 8080, or `PORT`), or `docker build -t marketplace . && docker run -p 8080:8080 marketplace`. Health: `/health`.

## What is simulated

Provider APIs, boot times, stock, outages, quotes and prices are modelled in memory. The adapters render real Kubernetes `batch/v1` Job and Nomad batch job specs but nothing is submitted to a cluster. The `mkt` CLI line is the equivalent command shown for illustration; there is no such binary.
