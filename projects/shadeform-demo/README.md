# GPU marketplace control plane

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Teams that rent graphics processors have to compare prices across cloud providers, and cope
when a provider fails. This app is a small model of a marketplace that does both, and lets a
provider rent out idle machines and take them back.

There is no live demo for this project. Run it on your own machine with the commands below.

All providers, prices, stock, outages and clusters are invented. No real cloud is contacted.

![The Offers tab with the cheapest fit for 16 GPUs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shadeform-demo/docs/main.webp)

## Try it

1. On **1. Offers**, leave the GPU at H100 SXM and the count at 16, then press **Cheapest that fits**. The first row is two 8-GPU instances from Brackenfield at $38.24 per hour.
2. Press **Launch this** on that row, then **Take down Brackenfield**, then **Launch**. The timeline shows a 503 error, a fallback to a cheaper spot offer, then a running job.
3. Open **3. Reserved commitment and provider side**. Press "1. Training block, US East", then **Request quotes**. Two providers quote and three decline, each with a reason.
4. On the same tab choose Harrowgate and region us-east in the listing form, then press **List capacity**. On **2. Launch**, pick the new offer and launch it. Go back and press **Recall** on your listing. On **2. Launch**, the instance now shows preempted.
5. On **My fleet**, press **Sell idle GPUs** on the on-site cluster, denver-onsite. It is refused because that cluster holds restricted data. **Reset demo** restores the starting data.

## Screens

| Screen | What it does |
|---|---|
| 1. Offers | Filters and sorts offers, and ranks single offers that can supply a number of GPUs |
| 2. Launch | Launches a job, can take a provider down, and shows the attempts, with job files when a launch succeeds |
| 3. Reserved commitment and provider side | Asks providers for long-term quotes, and lists or recalls spare capacity |
| My fleet | A customer's own clusters, with idle GPUs that can be listed for rent |

## Why it is built this way

- **A failed provider is a normal case.** With "Fall back" ticked, an outage, a rate limit or an empty stock moves the job on to the next cheapest offer from an untried provider with the same GPU and enough GPUs per instance, until one accepts or none is left. It may land in a different region. With the box clear, the launch stops at the first failure.
- **One job, two schedulers.** After a successful launch, the job fields are written out as a Kubernetes Job and as a Nomad job file, with the NVIDIA or AMD device name chosen from the GPU model. The files are only shown on screen. Nothing is sent to a cluster.
- **Quote replies are comparable.** Each provider handler runs concurrently and returns either a price with a lead time or a reason for declining. Terms under 12 months or over 60 months are refused.
- **Restricted clusters stay on site.** The sell action refuses a cluster marked as holding restricted data. This rule is a single flag in the invented data.

![A launch that failed over to another provider](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shadeform-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[HTTP API in Go]
  S --> M[(In-memory store per visitor)]
  M --> L[Launch with fallback]
  M --> Q[Quote handlers, one per provider]
  L --> A[Kubernetes or Nomad job text]
```

## Stack

| Part | Choice |
|---|---|
| Server | Go standard library |
| Page | HTML and JavaScript, built into the binary |
| Data | In memory, one private copy per visitor |
| Packaging | One Dockerfile |

## Run it

Needs Go 1.22 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/shadeform-demo
go test ./...
go run ./cmd/marketplace   # then open http://localhost:8080
```

Set `PORT` to use another port.

## Technical details

**Data.** A fixed seed of providers, offers, spot listings and clusters lives in `internal/exchange/seed.go`. Each visitor gets a private copy, tracked by a cookie that expires after 6 hours. The copy is kept in memory and lost on restart. The server holds 300 sessions and drops the least recently used one to make room.

**Limits.** Accepted launches are counted against each provider's rate limit until you press **Start a new rate window** or **Reset demo**, or your session ends. Launch times in the timeline are fixed figures, not measured. A quote price starts from the provider's lowest matching offer, spot listings left out, and takes off a discount set by the provider's own factor and the term, counted up to 36 months. Accepting a quote records the choice and does not reserve stock.

**What is not included.** No sign-in, billing or real provider adapters. The page shows a sample command line for a launch, but no command line tool is included. No AI model is called.

**Tests.** `go test ./...` covers the store and the HTTP API.
